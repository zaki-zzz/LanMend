"""Measure two-input zsync over loopback with a locally supplied control file."""
import argparse
from hashlib import shake_256
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from join_rsync import SIZE, SOURCE, STARTS, damage, digest
else:
    from .join_rsync import SIZE, SOURCE, STARTS, damage, digest


def requested(header):
    if not header:
        return 0, SIZE
    match = re.fullmatch(r"bytes=(\d+)-(\d*)", header)
    if not match:
        raise ValueError("expected a single byte range")
    lo = int(match[1])
    hi = min(SIZE, int(match[2])+1) if match[2] else SIZE
    if not 0 <= lo < hi <= SIZE:
        raise ValueError("bad range")
    return lo, hi


class Target(BaseHTTPRequestHandler):
    """Only a fixed byte string. No directory access, no request logging."""
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path != "/fixture":
            self.server.failed = True
            return self.send_error(404)
        header = self.headers.get("Range")
        try:
            start, end = requested(header)
        except ValueError:
            self.server.failed = True
            return self.send_error(416)
        self.send_response(206 if header else 200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end-start))
        if header:
            self.send_header("Content-Range", f"bytes {start}-{end-1}/{SIZE}")
        self.end_headers()
        self.wfile.write(self.server.data[start:end])
        self.server.payload += end-start
        self.server.requests += 1


def command(cwd, *args):
    return subprocess.run(args, check=True, env={"PATH": os.environ["PATH"], "LC_ALL": "C"},
                          cwd=cwd, capture_output=True, timeout=45).stdout


def metadata(header, url, block):
    def field(name):
        values = [line[len(name):] for line in header if line.startswith(name)]
        if len(values) != 1:
            raise ValueError("expected one control field " + name.decode("ascii"))
        return values[0].decode("ascii")

    lengths = field(b"Hash-Lengths: ")
    if (field(b"Blocksize: ") != str(block) or field(b"URL: ") != url
            or not re.fullmatch(r"[1-9]\d*,[1-9]\d*,[1-9]\d*", lengths)):
        raise ValueError("unexpected control file")
    return dict(block=block, hash_lengths=lengths)


def measure(src, cwd, files, order, sizes, expected, *, block=None):
    # Preserve the original 4 KiB receipt format for older comparisons.
    size = 4096 if block is None else block
    if type(size) is not int or size not in (1024, 4096):
        raise ValueError("unsupported control block size")
    root = src.parent
    control = root/"local.zsync"
    source = src.read_bytes()
    if digest(src) != expected:
        raise ValueError("wrong zsync source")
    before = [digest(files[k], sizes[k]) for k in order]
    with HTTPServer(("127.0.0.1", 0), Target) as server:
        server.payload, server.requests, server.failed = 0, 0, False
        server.data = source
        url = f"http://127.0.0.1:{server.server_port}/fixture"
        command(root, "zsyncmake", "-u", url, "-b", str(size), "-o", control.name, src.name)
        info = control.read_bytes().partition(b"\n\n")[0].splitlines()
        details = metadata(info, url, size)
        thread = Thread(target=server.serve_forever, args=(0.05,), daemon=True)
        thread.start()
        try:
            command(cwd, "zsync", "-i", str(files[order[0]]), "-i", str(files[order[1]]),
                    "-o", "out", str(control))
        finally:
            server.shutdown()
            thread.join()
    after = [digest(files[k], sizes[k]) for k in order]
    if server.failed or before != after or digest(cwd/"out") != expected or digest(src) != expected:
        raise ValueError("zsync trial failed")
    return dict(donors=before, after=after, output_sha256=expected,
                control=control.stat().st_size, payload=server.payload,
                requests=server.requests, **(details if block is not None else {}))


def run(*, shifted=False):
    version = command(None, "dpkg-query", "-W", "-f=${Version}", "zsync").decode("ascii")
    source = shake_256(b"LanMend join v1").digest(SIZE)
    cases = {}
    with TemporaryDirectory() as directory:
        root = Path(directory)
        src = root/"target.bin"
        src.write_bytes(source)
        prefix = b"X"*37 if shifted else b""
        sizes = {"a": SIZE, "b": SIZE+len(prefix)}
        for case, first in STARTS.items():
            for order in ("ab", "ba"):
                name = case+"_"+order
                cwd = root/name
                cwd.mkdir()
                files = {"a": cwd/"a", "b": cwd/"b"}
                files["a"].write_bytes(damage(source, 0))
                files["b"].write_bytes(prefix + damage(source, first))
                cases[name] = measure(src, cwd, files, order, sizes, SOURCE)
    return dict(schema="lanmend-offset-zsync/1" if shifted else 1,
                version=version, source_sha256=SOURCE, page=4096, cases=cases)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shifted", action="store_true", help="prepend 37 X bytes to B")
    parser.add_argument("--out", required=True, type=Path)
    opts = parser.parse_args()
    data = run(shifted=opts.shifted)
    with opts.out.open("x", encoding="utf-8", newline="\n") as f:
        print(json.dumps(data, sort_keys=True, indent=2), file=f)
    for key, entry in data["cases"].items():
        print(key, entry["payload"], entry["control"], entry["requests"])
