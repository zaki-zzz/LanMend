"""Linux controls for the damaged copies in the page search trial."""
import argparse
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import bridge_trial, join_rsync, join_zsync
    from bridge_report import verify, require, read, same, SIZE
else:
    from . import bridge_trial, join_rsync, join_zsync
    from .bridge_report import verify, require, read, same, SIZE


def key(n, h, kind, order):
    return f"{n}-{h}-{kind}-{order}"


def measure():
    version = re.match(r"rsync\s+version\s+([0-9.]+)\b", join_rsync.rsync("--version"))
    require(version is not None, "rsync version")
    zv = join_zsync.command(None, "dpkg-query", "-W", "-f=${Version}", "zsync")
    cases = {}
    with TemporaryDirectory() as name:
        root = Path(name).resolve()
        src, a, b = (root / k / "fixture.bin" for k in ("target", "a", "b"))
        for path in (src, a, b):
            path.parent.mkdir()
        files = {"a": a, "b": b}
        for n, h, kind, raw, left, right in bridge_trial.inputs():
            src.write_bytes(raw)
            a.write_bytes(left)
            b.write_bytes(right)
            expected = join_rsync.digest(src)
            sizes = {"a": len(left), "b": len(right)}
            for order in ("ab", "ba"):
                k = key(n, h, kind, order)
                cwd = root / k
                cwd.mkdir()
                donors = [files[x] for x in order]
                lengths = [sizes[x] for x in order]
                hashes = join_rsync.donor_hashes(donors, lengths)
                runs = {block: join_rsync.measure(src, donors, hashes, block, lengths,
                                                  expected=expected)
                        for block in join_rsync.BLOCKS}
                z = join_zsync.measure(src, cwd, files, order, sizes, expected)
                cases[k] = dict(rsync=runs, zsync=z, donors=hashes)
    return dict(schema=1, rsync=version[1], zsync=zv.decode("ascii"), cases=cases)


def check(cli, data):
    verify(cli)
    same(data["schema"], 1, "schema")
    for tool in ("rsync", "zsync"):
        require(type(data[tool]) is str and re.fullmatch(r"\d[\w.+:~-]{0,48}", data[tool]),
                "tool version")
    result = {}
    for t in cli["targets"]:
        for case in t["cases"]:
            for order in ("ab", "ba"):
                k = key(t["n"], case["prefix"], case["kind"], order)
                expected = [t["donor_a"], case["donor_b"]]
                if order == "ba":
                    expected.reverse()
                record = data["cases"][k]
                z, r = record["zsync"], record["rsync"]
                for hashes in (record["donors"], z["donors"], z["after"]):
                    same(hashes, expected, "donor mismatch")
                require(z["output_sha256"] == t["sha256"], "zsync output")
                require(all(type(z[f]) is int and z[f] >= 0 for f in ("control", "payload", "requests"))
                        and z["control"] > 0 and bool(z["payload"]) == bool(z["requests"]),
                        "zsync counters")
                require(set(r) == set(join_rsync.BLOCKS), "rsync settings")
                for row in r.values():
                    require(type(row["literal"]) is int and 0 <= row["literal"] <= SIZE,
                            "rsync literals")
                    same(row, dict(literal=row["literal"], matched=SIZE-row["literal"],
                                   output_sha256=t["sha256"]), "rsync result")
                result[k] = [case[order][1][0], z["payload"], z["control"],
                             *[r[b]["literal"] for b in ("default", "1024", "4096")]]
    require(set(result) == set(data["cases"]), "case list")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cli", type=Path)
    files = parser.add_mutually_exclusive_group(required=True)
    files.add_argument("--out", type=Path)
    files.add_argument("--replay", type=Path)
    args = parser.parse_args()
    cli = read(args.cli)
    verify(cli)
    if args.out and (args.out.exists() or args.out.is_symlink()):
        parser.error("provide a fresh output")
    controls = read(args.replay) if args.replay else measure()
    compared = check(cli, controls)
    print("Case | CLI | zsync HTTP | control | rsync default / 1 KiB / 4 KiB")
    for name, row in compared.items():
        print(name, *row)
    if args.out:
        with args.out.open("x", encoding="utf-8", newline="\n") as out:
            print(json.dumps(controls, sort_keys=True, allow_nan=False, separators=(",", ":")), file=out)
