"""Run with python -B checks/test_rescue_pack.py. All fixtures are synthetic."""

from base64 import b64decode
from hashlib import sha256
import json
from pathlib import Path
from random import Random
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from rescue import pack


class PackTests(unittest.TestCase):
    def test_record_and_bytewise_parity(self):
        for length in (1048576, 1048576 + 257):
            with self.subTest(length=length):
                data = Random(369).randbytes(length)
                record = pack.make_record(data)
                self.assertEqual(list(record), ["version", "size", "sha256", "hashes", "parity"])
                self.assertEqual(record["version"], 1)
                self.assertEqual(record["size"], length)
                self.assertEqual(record["sha256"], sha256(data).hexdigest())
                hashes = b"".join(sha256(data[i:i+16384]).digest()
                                  for i in range(0, length, 16384))
                self.assertEqual(b64decode(record["hashes"], validate=True), hashes)
                # Fold each byte by its absolute position, independent of pack's integers.
                expected = bytearray(98304)
                for offset, byte in enumerate(data):
                    expected[offset % 98304] ^= byte
                self.assertEqual(b64decode(record["parity"], validate=True), expected)

    def test_size_bounds(self):
        with self.assertRaises(ValueError):
            pack.make_record(bytes(1048575))
        pack._check_size(268435456)
        with self.assertRaises(ValueError):
            pack._check_size(268435457)

    def test_template_data_stays_inert(self):
        data = {"label": "</template><div>"}
        value = pack.render(pack.MARKER, data)
        self.assertNotIn("<", value)
        self.assertEqual(json.loads(value), data)

    def test_exactly_one_marker(self):
        for invalid in ("empty", "__LANMEND_RECORD__ __LANMEND_RECORD__"):
            with self.assertRaises(ValueError):
                pack.render(invalid, {})

    def test_cli_template_digest_and_exclusive_output(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            script = root / "pack.py"
            shutil.copyfile(pack.__file__, script)
            template = root / "viewer.in.html"
            template.write_bytes("修复\r\n__LANMEND_RECORD__\r\n".encode())
            src = root / "private sample.bin"
            src.write_bytes(Random(17).randbytes(1048599))
            out = root / "result.html"
            record = pack.make_record(src.read_bytes())

            def invoke(*options):
                return subprocess.run([sys.executable, "-B", script, src, out, *options],
                                      capture_output=True, timeout=30)

            for invalid in ("0" * 64, "X", "A" * 64):
                self.assertNotEqual(invoke("--expect", invalid).returncode, 0)
                self.assertFalse(out.exists())
            result = invoke("--expect", record["sha256"])
            self.assertEqual(result.returncode, 0, result.stderr)
            page = out.read_bytes()
            payload = json.dumps(record, separators=(",", ":"))
            self.assertEqual(page, f"修复\n{payload}\n".encode())
            self.assertNotIn(src.name.encode(), page)
            self.assertNotIn(str(root).encode(), page)
            out.write_bytes(b"preserve this content")
            self.assertNotEqual(invoke().returncode, 0)
            self.assertEqual(out.read_bytes(), b"preserve this content")


if __name__ == "__main__":
    unittest.main()
