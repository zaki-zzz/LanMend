"""Measure local rsync delta bytes against only the stopped receiver's donor.bin."""
import argparse
from hashlib import sha256, shake_128
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory


BLOCK = 4 << 20
TAIL = 65537
SIZE = 32 * BLOCK + TAIL
SOURCE = "438c1085c2399bcd023cc2480b6574077b3b2b829696191d798c502b24204094"


def digest(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size != SIZE:
        raise ValueError("expected a regular handoff file of the specified size")
    h = sha256()
    with path.open("rb") as f:
        for piece in iter(lambda: f.read(BLOCK), b""):
            h.update(piece)
    return h.hexdigest()


def generate(path):
    with path.open("xb") as f:
        for i in range(33):
            length = TAIL if i == 32 else BLOCK
            f.write(shake_128(i.to_bytes(4, "little")).digest(length))
    if digest(path) != SOURCE:
        raise ValueError("fixture generator mismatch")


def counts(log):
    def read(label):
        values = [s for s in log.splitlines() if s.startswith(label + ":")]
        if len(values) != 1:
            raise ValueError("expected exactly one " + label)
        match = re.fullmatch(label + r": ([0-9]+|[0-9]{1,3}(?:,[0-9]{3})+) bytes", values[0])
        if not match:
            raise ValueError("invalid " + label)
        return int(match[1].replace(",", ""))

    literal, matched = read("Literal data"), read("Matched data")
    if literal + matched != SIZE:
        raise ValueError("rsync byte accounting mismatch")
    return literal, matched


def rsync(*args):
    return subprocess.check_output(["rsync", *args], text=True, timeout=120,
                                   env=dict(os.environ, LC_ALL="C"))


def run(folder):
    donor = folder.resolve(strict=True) / "donor.bin"
    before = digest(donor)
    version = re.match(r"rsync\s+version\s+([0-9]+\.[0-9]+\.[0-9]+)\b", rsync("--version"))
    if not version:
        raise ValueError("unknown rsync version")
    with TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        src, dst = root / donor.name, root / "empty"
        dst.mkdir()
        generate(src)
        # rsync looks up the source basename within the alternate directory.
        # Force local deltas, even when donor size and mtime match the target.
        log = rsync("--stats", "--no-whole-file", "--ignore-times",
                    "--copy-dest=" + str(donor.parent), "--", src, dst)
        literal, matched = counts(log)
        output = digest(dst / src.name)
        after = digest(donor)
        if output != SOURCE or before != after:
            raise ValueError("reconstruction failed or donor changed")
        return dict(schema="lanmend-orphan-rsync/1", version=version[1],
                    source_sha256=SOURCE, donor_sha256=before, after_sha256=after,
                    output_sha256=output, literal=literal, matched=matched)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.folder)
    with args.out.open("x", encoding="utf-8", newline="\n") as out:
        print(json.dumps(result, sort_keys=True, indent=2), file=out)
