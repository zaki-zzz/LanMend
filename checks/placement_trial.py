"""Compare complementary damage placements using fresh CLI and zsync runs."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import bridge_trial, join_trial, join_zsync
    from anchor_trial import compact
    from join_trial import PAGE, SIZE, require, sha
else:
    from . import bridge_trial, join_trial, join_zsync
    from .anchor_trial import compact
    from .join_trial import PAGE, SIZE, require, sha


PATTERNS = {"run": (0, 1, 2, 3), "pairs": (0, 1, 4, 5), "single": (0, 2, 4, 6)}


def inputs():
    for n, prefix, kind, raw, left, right in bridge_trial.inputs():
        if prefix != 65536 or kind != "plain":
            continue
        require(len(raw) == len(left) == SIZE and len(right) == SIZE + prefix,
                "unexpected target or donor size")
        for pattern, pages in PATTERNS.items():
            a, b = bytearray(left), bytearray(right)
            # Flip both donors together to move damage without touching the
            # header, or any of the later chunk-start mutations in B.
            for p in set(PATTERNS["run"]) ^ set(pages):
                pos = p * PAGE + 17
                a[pos] ^= 1
                b[prefix + pos] ^= 1
            yield n, pattern, raw, {"a": a, "b": b}


def measure(cli, raw, copies, order, block):
    expected = sha256(raw).hexdigest()
    donors = [sha256(copies[x]).hexdigest() for x in order]
    with TemporaryDirectory() as name:
        root = Path(name).resolve()
        src = root / "fixture.bin"
        src.write_bytes(raw)
        files = {x: root / x for x in copies}
        for key, path in files.items():
            path.write_bytes(copies[key])
        seeds = [files[x] for x in order]
        require(sha(src) == expected and [sha(p) for p in seeds] == donors, "input mismatch")
        if block is None:
            row = join_trial.measure(cli, src, seeds, expected)
        else:
            cwd = root / "receiver"
            cwd.mkdir()
            sizes = {x: len(data) for x, data in copies.items()}
            row = join_zsync.measure(src, cwd, files, order, sizes, expected, block=block)
            require(row["block"] == block and re.fullmatch(r"\d+,\d+,\d+", row["hash_lengths"]),
                    "unexpected zsync control metadata")
            require(type(row["control"]) is int and row["control"] > 0
                    and type(row["payload"]) is int and row["payload"] >= 0
                    and type(row["requests"]) is int and row["requests"] >= 0
                    and (row["requests"] == 0) == (row["payload"] == 0),
                    "inconsistent zsync counters")
        require(row["donors"] == row["after"] == donors and row["output_sha256"] == expected,
                "wrong input order or result digest")
        require(sha(src) == expected and [sha(p) for p in seeds] == donors, "input changed")
        return compact(row) if block is None else row


def run(cli):
    build = sha(cli)
    version = join_zsync.command(None, "dpkg-query", "-W", "-f=${Version}", "zsync").decode("ascii")
    cases = {}
    for n, pattern, raw, copies in inputs():
        for order in ("ab", "ba"):
            key = f"{n}-{pattern}-{order}"
            require(key not in cases, "duplicate case")
            result = measure(cli, raw, copies, order, None)
            runs = {str(block): measure(cli, raw, copies, order, block)
                    for block in (1024, 4096)}
            donors = [sha256(copies[x]).hexdigest() for x in order]
            cases[key] = dict(donors=donors, cli=result, zsync=runs)
            print(key, "file bytes", result[0], "zsync bodies",
                  runs["1024"]["payload"], runs["4096"]["payload"], flush=True)
    require(set(cases) == {f"{n}-{kind}-{order}" for n in (1, 5, 6)
                            for kind in PATTERNS for order in ("ab", "ba")}, "incomplete trial")
    require(sha(cli) == build, "binary changed")
    return dict(schema=1, build=build, zsync=version, cases=cases)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cli", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if args.out.exists() or args.out.is_symlink():
        parser.error("expected a fresh path")
    result = run(args.cli.resolve(strict=True))
    with args.out.open("x", encoding="utf-8", newline="\n") as f:
        print(json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False), file=f)
