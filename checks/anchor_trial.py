"""Measure a crossed header matrix with verified fine-mode TLS transfers."""
import argparse
from hashlib import sha256, shake_256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from join_trial import SIZE, damaged, measure, require, sha
else:
    from .join_trial import SIZE, damaged, measure, require, sha


def compact(row):
    # measure() already checked the donor hashes before and after execution,
    # exact-limit receipt, rejection path and final output on disk.
    plan = row["plan"]
    return [row["actual"]["Received"], *plan["Copies"], plan["MapBytes"],
            row["refused_cap"], row["output_sha256"]]


def run(old, new):
    builds = [sha(old), sha(new)]
    require(builds[0] != builds[1], "two different CLIs required")
    targets = []
    with TemporaryDirectory() as tmp:
        src, a, b = (Path(tmp).resolve()/n for n in ("target", "a", "b"))
        for n in range(1, 5):
            raw = shake_256(f"LanMend offset holdout {n}".encode("ascii")).digest(SIZE)
            src.write_bytes(raw)
            a.write_bytes(damaged(raw, range(4)))
            basis = damaged(raw, range(4, 8))
            digest = sha256(raw).hexdigest()
            cases = []
            target = dict(n=n, sha256=digest, donor_a=sha(a), cases=cases)
            targets.append(target)
            for h in (0, 1, 4095, 4096, 4097, 65536, 108783, 108784, 1048576, 4194303, 4194304, 4194305):
                b.write_bytes(shake_256(b"LanMend header v1").digest(h) + basis)
                case = dict(prefix=h, donor_b=sha(b))
                cases.append(case)
                for order, seeds in (("ab", [a, b]), ("ba", [b, a])):
                    donors = [target["donor_a"], case["donor_b"]]
                    if order == "ba":
                        donors.reverse()
                    rows = []
                    for cli in (old, new):
                        row = measure(cli, src, seeds, digest)
                        require(row["donors"] == donors, "wrong input for build")
                        rows.append(compact(row))
                    case[order] = rows
                print(f"Target {n}/4, header {h} bytes complete", flush=True)
    require([sha(old), sha(new)] == builds, "binary changed")
    return dict(schema=1, builds=builds, targets=targets)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("old", type=Path)
    parser.add_argument("new", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists() or args.out.is_symlink():
        parser.error("expected a fresh path")
    report = run(args.old.resolve(strict=True), args.new.resolve(strict=True))
    with args.out.open("x", encoding="utf-8", newline="\n") as f:
        print(json.dumps(report, sort_keys=True, separators=(",", ":"), allow_nan=False), file=f)
