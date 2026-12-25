"""Build or verify the small static download fixture, with no external data."""
import argparse
from hashlib import shake_256, sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "lab"
SIZE = 65536


def files():
    data = shake_256(b"LanMend / public recovery fixture / v1").digest(16 * SIZE)
    hashes = []
    for index in range(16):
        block = data[index * SIZE:(index + 1) * SIZE]
        hashes.append(sha256(block).hexdigest())
        yield ROOT / "blocks" / f"{index:02}.bin", block
    spec = dict(size=SIZE, hashes=hashes, sha256=sha256(data).hexdigest())
    yield ROOT / "sample.js", ("const sample = " + json.dumps(spec, indent=2) + ";\n").encode()


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--build", action="store_true")
    args = cli.parse_args()
    for path, data in files():
        if args.build:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(data)
        actual = path.read_bytes()
        if path.suffix == ".js":
            actual = actual.replace(b"\r\n", b"\n")
        if actual != data:
            raise ValueError(path.name)
    print("Verified 16 x 64 KiB and SHA-256 manifest")
