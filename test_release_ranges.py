"""Live loopback checks. Only the zsync executables are replaced here."""
from email import policy
from email.parser import BytesParser
from hashlib import sha256
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import shutil
import gzip
from unittest.mock import patch
from urllib.parse import urlsplit

from checks import release_ranges


class ReleaseRanges(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cwd = self.root / "receiver"
        self.cwd.mkdir()
        self.raw = bytes(range(256)) * 16384
        self.src = self.root / "fixture.bin"
        self.src.write_bytes(self.raw)
        self.files = {k: self.root / k for k in "ab"}
        self.files["a"].write_bytes(self.raw)
        self.files["b"].write_bytes(b"X"*65536 + self.raw[:1 << 20])
        self.sizes = {"a": 4 << 20, "b": (1 << 20) + 65536}
        self.digest = sha256(self.raw).hexdigest()

    def measure(self, client):
        def command(path, exe, *args):
            if exe == "zsyncmake":
                self.assertEqual(args[-2:], ("-Z", self.src.name))
                self.url = urlsplit(args[1])
                self.assertEqual(self.url.hostname, "127.0.0.1")
                self.control = (f"URL: {args[1]}\nBlocksize: {args[3]}\n"
                                "Hash-Lengths: 2,2,4\n\n").encode() + b"control"
                (path / args[5]).write_bytes(self.control)
            else:
                self.assertEqual(exe, "zsync")
                self.assertEqual(args[:4], ("-i", str(self.files["b"]), "-i", str(self.files["a"])))
                (path / "out").write_bytes(client())
        with patch.object(release_ranges.zsync, "command", side_effect=command):
            return release_ranges.measure(self.src, self.cwd, self.files, "ba",
                                          self.sizes, self.digest, block=4096)

    def get(self, requested, status=206):
        conn = HTTPConnection(self.url.hostname, self.url.port, timeout=3)
        try:
            headers = {} if requested is None else {"Range": requested}
            conn.request("GET", self.url.path, headers=headers)
            response = conn.getresponse()
            body = response.read()
            self.assertEqual(response.status, status)
            self.assertEqual(len(body), int(response.getheader("Content-Length")))
            return response.headers, body
        finally:
            conn.close()

    @unittest.skipUnless(shutil.which("zsyncmake") and shutil.which("zsync"), "Linux zsync required")
    def test_truncated_gzip_bytes(self):
        from hashlib import shake_256
        size = len(self.raw)
        data = gzip.compress(shake_256(b"opaque").digest(size + 4096), mtime=0)[:size]
        self.assertEqual(len(data), size)
        with self.assertRaises(EOFError):
            gzip.decompress(data)
        self.src.write_bytes(data)
        for file in self.files.values():
            file.write_bytes(data)
        row = release_ranges.measure(self.src, self.cwd, self.files, "ab",
                                     dict(a=size, b=size), sha256(data).hexdigest(), block=4096)
        self.assertEqual(row["ranges"], [])
        self.assertEqual((self.cwd / "out").read_bytes(), data)

    def test_single_and_multipart(self):
        def client():
            headers, body = self.get("bytes=4096-8191")
            self.assertEqual(headers["Content-Range"], "bytes 4096-8191/4194304")
            self.assertEqual(body, self.raw[4096:8192])
            headers, body = self.get("bytes=8192-12287, 0-15,4194300-")
            self.assertTrue(body.startswith(b"\r\n--"))
            self.assertGreater(len(body), 4096 + 16 + 4)
            mime = BytesParser(policy=policy.default).parsebytes(
                b"Content-Type: " + headers["Content-Type"].encode() + b"\r\n\r\n" + body)
            self.assertEqual(mime.get_content_type(), "multipart/byteranges")
            self.assertEqual([(part["Content-Range"], part.get_payload(decode=True))
                              for part in mime.iter_parts()],
                             [("bytes 8192-12287/4194304", self.raw[8192:12288]),
                              ("bytes 0-15/4194304", self.raw[:16]),
                              ("bytes 4194300-4194303/4194304", self.raw[-4:])])
            return self.raw
        row = self.measure(client)
        self.assertEqual(row["requests"], 2)
        self.assertEqual(row["ranges"], [[4096, 8192], [8192, 12288], [0, 16], [4194300, 4194304]])
        self.assertEqual(row["payload"], 8212)
        self.assertEqual(row["control"], len(self.control))
        self.assertEqual(row["block"], 4096)
        self.assertEqual(row["hash_lengths"], "2,2,4")
        self.assertEqual(row["output_sha256"], self.digest)
        self.assertEqual(row["donors"], [sha256(self.files["b"].read_bytes()).hexdigest(), self.digest])
        self.assertEqual(row["donors"], row["after"])

    def test_no_requests(self):
        row = self.measure(lambda: self.raw)
        self.assertEqual((row["ranges"], row["requests"], row["payload"]), ([], 0, 0))
        self.assertGreater(row["control"], 0)

    def test_full_response(self):
        row = self.measure(lambda: self.get(None, 200)[1])
        self.assertEqual(row["ranges"], [[0, 4194304]])
        self.assertEqual(row["payload"], 4194304)

    def test_bad_range_fails_trial_even_with_correct_output(self):
        def client():
            self.get("bytes=0-3,4194304-", 416)
            return self.raw
        with self.assertRaises(ValueError):
            self.measure(client)

    def test_donor_change_fails_trial(self):
        def client():
            self.files["a"].write_bytes(b"!" + self.raw[1:])
            return self.raw
        with self.assertRaises(ValueError):
            self.measure(client)

    def test_wrong_digest_fails_trial(self):
        with self.assertRaises(ValueError):
            self.measure(lambda: self.raw[::-1])
