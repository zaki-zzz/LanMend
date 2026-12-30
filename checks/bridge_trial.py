"""Measure two fine-mode CLIs when one copy has no intact neighbouring chunk."""
import argparse
from hashlib import sha256, shake_256
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from anchor_trial import compact
    from join_trial import SIZE, damaged, measure, require, sha
    from orphan_replay import GEAR, cuts
else:
    from .anchor_trial import compact
    from .join_trial import SIZE, damaged, measure, require, sha
    from .orphan_replay import GEAR, cuts


def inputs():
    text = GEAR.read_text(encoding="utf-8").partition("var table [256]uint64")[2]
    gear = [int(v, 16) & 0xfffff for v in re.findall(r"0x[0-9a-fA-F]+", text.split("}")[0])]
    require(len(gear) == 256, "gear table")
    for n in (1, 5, 6):
        raw = shake_256(f"LanMend offset holdout {n}".encode("ascii")).digest(SIZE)
        layout = list(cuts(raw, gear))
        a = damaged(raw, range(4))
        for h, kind in ((0, "plain"), (65536, "plain"), (131072, "plain"),
                        (131073, "plain"), (65536, "shared"), (65536, "trailing")):
            b = damaged(raw, range(3 if kind == "shared" else 4, 8))
            for start, _ in layout[1:]:
                b[start] ^= 1
            if kind == "trailing":
                b.extend(b"X" * 211)
            yield n, h, kind, raw, a, shake_256(b"LanMend header v1").digest(h) + b


def run(old, new):
    builds = [sha(old), sha(new)]
    require(builds[0] != builds[1], "two different CLIs required")
    targets = []
    with TemporaryDirectory() as tmp:
        src, a, b = (Path(tmp).resolve()/name for name in ("target", "a", "b"))
        for n, h, kind, raw, left, right in inputs():
            src.write_bytes(raw)
            a.write_bytes(left)
            b.write_bytes(right)
            digest = sha256(raw).hexdigest()
            if not targets or targets[-1]["n"] != n:
                targets.append(dict(n=n, sha256=digest, donor_a=sha(a), cases=[]))
            target = targets[-1]
            case = dict(prefix=h, kind=kind, donor_b=sha(b))
            target["cases"].append(case)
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
            print(f"Target {n}, header {h}, {kind} complete", flush=True)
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
