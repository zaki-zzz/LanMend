"""Replay both CLI measurements from the fixed target and two donor masks."""
import argparse
from functools import lru_cache
from hashlib import sha256, shake_256
import json
from pathlib import Path
import re
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from orphan_replay import GEAR, cuts, digest, read, same
else:
    from .orphan_replay import GEAR, cuts, digest, read, same

SIZE = 4194304
PAGE = 4096
MUTATIONS = {"complementary": (4, 5, 6, 7), "shared": (3, 4, 5, 6), "identical": (0, 1, 2, 3)}


def require(flag, reason):
    if not flag:
        raise ValueError("page join: "+reason)


@lru_cache(maxsize=1)
def fixture():
    source = shake_256(b"LanMend join v1").digest(SIZE)
    text = GEAR.read_text(encoding="utf-8").partition("var table [256]uint64")[2]
    gear = [int(v, 16) & 0xfffff for v in re.findall(r"0x[0-9a-fA-F]+", text.split("}")[0])]
    require(len(gear) == 256, "gear table")
    layout = list(cuts(source, gear))
    end = layout[0][1]
    # All changes precede FastCDC's minimum cut, and the second
    # complete chunk remains available at the same offset in both copies.
    require(len(layout) >= 2 and end >= 8*PAGE, "anchor")
    maps = 36*len(layout) + 32*((end+PAGE-1)//PAGE)
    copies = {}
    for key, pages in MUTATIONS.items():
        b = bytearray(source)
        for k in pages:
            b[PAGE*k+17] ^= 1
        require(list(cuts(b, gear)) == layout, "alignment changed")
        bad = {i for i in range(0, SIZE, PAGE) if source[i:i+PAGE] != b[i:i+PAGE]}
        require(len(bad) == 4, "page changes")
        copies[key] = (sha256(b).hexdigest(), bad)
    return sha256(source).hexdigest(), copies, maps


def expected(digest_old, digest_new):
    target, copies, maps = fixture()
    require(digest(digest_old) and digest(digest_new) and digest_old != digest_new, "two builds required")
    report = dict(schema=1, source_sha256=target)
    for mode, binary in (("old", digest_old), ("new", digest_new)):
        cases = {}
        for key, right in copies.items():
            left = copies["identical"]
            for order, (x, y) in (("ab", (left, right)), ("ba", (right, left))):
                damaged = x[1] if mode == "old" else x[1] & y[1]
                needed = len(damaged)*PAGE
                credit = [SIZE-len(x[1])*PAGE, (len(x[1])-len(damaged))*PAGE]
                actual = dict(Sum=target, Received=needed, Reused=SIZE-needed)
                donors = [x[0], y[0]]
                cases[key+"_"+order] = dict(donors=donors, after=donors,
                    plan=dict(**actual, Copies=credit, Checkpoint=0, MapBytes=maps),
                    refused_cap=needed-1 if needed else None, limit=needed, actual=actual,
                    output_sha256=target)
        report[mode] = dict(binary_sha256=binary, cases=cases)
    return report


def verify(data):
    ref = expected(data["old"]["binary_sha256"], data["new"]["binary_sha256"])
    same(data, ref, "two-build receipt differs")
    return dict(maps=fixture()[2], bytes_by_case={
        k: [data[m]["cases"][k]["limit"] for m in ("old", "new")]
        for k in data["old"]["cases"]})


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("receipt", type=Path, nargs="?", default=Path(__file__).with_name("join-win.json"))
    args = p.parse_args()
    report = verify(read(args.receipt))
    print("Two local copies | file bytes | old -> joined")
    for k, (a,b) in sorted(report["bytes_by_case"].items()):
        print(k, a, "->", b)
    print("Map bytes per scan for each arm", report["maps"])
    print("Offline numerical replay. Does not initiate a transfer.")


if __name__ == "__main__":
    main()
