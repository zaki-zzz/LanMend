"""Measure Linux rsync with two same-name alternate copies per fresh destination.

Only the order of --copy-dest directories and the delta block size change
within a case. Literal and matched counts refer to file content. The receipt
contains no local paths, filenames or terminal output.
"""
import argparse
from hashlib import sha256, shake_256
import json
from pathlib import Path
import platform
import re
import sys
from tempfile import TemporaryDirectory

if __package__:
    from .orphan_rsync import rsync
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from orphan_rsync import rsync


SIZE = 4 << 20
SOURCE = "229fa4ced094a0eedc8756abf4467ac155f43bc856079b7d8756e60a7c3a04be"
BLOCKS = ("default", "4096", "1024")
STARTS = {"complementary": 4, "shared": 3, "identical": 0}


def digest(path, size=SIZE):
    if path.is_symlink() or not path.is_file() or path.stat().st_size != size:
        raise ValueError("expected a regular file of the declared size")
    return sha256(path.read_bytes()).hexdigest()


def donor_hashes(donors, sizes):
    return [digest(path, size) for path, size in zip(donors, sizes, strict=True)]


def damage(source, first):
    copy = bytearray(source)
    for page in range(first, first + 4):
        copy[4096 * page + 17] ^= 1
    return copy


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


def measure(src, donors, hashes, block, sizes=(SIZE, SIZE), *, expected=SOURCE):
    if (block not in BLOCKS or len(donors) != 2 or len({p.parent for p in (src, *donors)}) != 3
            or any(d.name != src.name for d in donors)):
        raise ValueError("invalid alternate copies or block option")
    if digest(src) != expected or donor_hashes(donors, sizes) != hashes:
        raise ValueError("unexpected input before rsync")
    extra = [] if block == "default" else ["--block-size=" + block]
    with TemporaryDirectory(dir=src.parent.parent) as directory:
        dst = Path(directory)
        stats = rsync("--stats", "--no-whole-file", "--ignore-times", *extra,
                      *("--copy-dest=" + str(d.parent) for d in donors), "--", src, dst)
        literal, matched = counts(stats)
        output = digest(dst / src.name)
        if output != expected or digest(src) != expected or donor_hashes(donors, sizes) != hashes:
            raise ValueError("output differs or an input changed")
    return dict(literal=literal, matched=matched, output_sha256=output)


def run(*, shifted=False):
    if platform.system() != "Linux":
        raise ValueError("Linux rsync required")
    version = re.match(r"rsync\s+version\s+([0-9]+\.[0-9]+\.[0-9]+)\b", rsync("--version"))
    if not version:
        raise ValueError("unknown rsync version")
    raw = shake_256(b"LanMend join v1").digest(SIZE)
    cases = {}
    with TemporaryDirectory() as folder:
        root = Path(folder).resolve()
        src, a, b = (root / kind / "sample.bin" for kind in ("source", "a", "b"))
        for path in (src, a, b):
            path.parent.mkdir()
        src.write_bytes(raw)
        a.write_bytes(damage(raw, 0))
        prefix = b"X"*37 if shifted else b""
        for case, start in STARTS.items():
            b.write_bytes(prefix + damage(raw, start))
            for order, donors in (("ab", (a, b)), ("ba", (b, a))):
                sizes = [SIZE + len(prefix) if d == b else SIZE for d in donors]
                before = donor_hashes(donors, sizes)
                runs = {block: measure(src, donors, before, block, sizes) for block in BLOCKS}
                cases[case + "_" + order] = dict(
                    donors=before, after=donor_hashes(donors, sizes), runs=runs)
    return dict(schema="lanmend-offset-rsync/1" if shifted else "lanmend-join-rsync/1",
                os="linux", version=version[1],
                size=SIZE, source_sha256=SOURCE, cases=cases)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shifted", action="store_true", help="prepend 37 X bytes to B")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    if args.out.exists() or args.out.is_symlink():
        parser.error("output already exists")
    report = run(shifted=args.shifted)
    with args.out.open("x", encoding="utf-8", newline="\n") as f:
        print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False), file=f)
    print("Case / block option / literal bytes / matched bytes")
    for name, case in report["cases"].items():
        for block, row in case["runs"].items():
            print(name, block, row["literal"], row["matched"])


if __name__ == "__main__":
    main()
