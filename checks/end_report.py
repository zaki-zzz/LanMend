"""Replay fine-mode receipts with a bounded window and an EOF-relative fallback.

从合成副本推算窗口匹配与文件尾对齐位置，复核两版命令行的逐页回执。
"""
import argparse
from copy import deepcopy
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import re
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from checks import bridge_report as old
from checks import bridge_controls, shared_page_archive
from checks.bridge_trial import inputs
from checks.join_report import PAGE, require
from checks.orphan_replay import GEAR, cuts, digest, read, same


def locate(left, right, end):
    """Find the first chunk's shift for fixtures where A owns its middle page."""
    centre = end // PAGE // 2 * PAGE
    needle = left[centre:centre + PAGE]
    lo, hi = max(0, centre - old.RADIUS), centre + old.RADIUS + PAGE
    pos = right.find(needle, lo, hi)
    if pos >= 0:
        # An ambiguous window blocks fallback, including overlapping matches.
        return pos - centre if right.rfind(needle, lo, hi) == pos else None

    # These fixtures use A's first chunk at offset zero. A negative shift
    # would put the start of the candidate before the beginning of B.
    shift = len(right) - len(left)
    if shift <= old.RADIUS or shift + end > len(right):
        return None
    chunk = right[shift:shift + end]
    if chunk.find(needle) == chunk.rfind(needle) == centre:
        return shift
    return None


@lru_cache(maxsize=1)
def _expected():
    # Keep the historical replay cached by bridge_report intact.
    targets = [deepcopy(old.target(n)) for n in old.TARGETS]
    text = GEAR.read_text(encoding="utf-8").partition("var table [256]uint64")[2]
    gear = [int(v, 16) & 0xfffff for v in re.findall(r"0x[0-9a-fA-F]+", text.split("}")[0])]
    require(len(gear) == 256, "gear table")
    cases = ((sample, case) for sample in targets for case in sample["cases"])
    for (sample, case), fixture in zip(cases, inputs(), strict=True):
        n, header, kind, raw, left, right = fixture
        require((n, header, kind) == (sample["n"], case["prefix"], case["kind"]),
                "trial order changed")
        require(sha256(raw).hexdigest() == sample["sha256"] and
                sha256(left).hexdigest() == sample["donor_a"] and
                sha256(right).hexdigest() == case["donor_b"], "trial inputs changed")
        _, end = next(cuts(raw, gear))
        pages = ((i, min(i + PAGE, end)) for i in range(0, end, PAGE))
        missing = [(a, b) for a, b in pages if raw[a:b] != left[a:b]]
        centre = end // PAGE // 2 * PAGE
        require(left[centre:centre + PAGE] == raw[centre:centre + PAGE], "unverified key page")
        shift = locate(left, right, end)
        require(shift == header, "unexpected alignment")
        for order in ("ab", "ba"):
            before = case[order][1]
            # Compare the bytes of every missing page, including shared damage.
            after = old.receipts(raw, missing, right, shift, before[3], sample["sha256"], order)[1]
            case[order] = [before, after]
    return targets


def verify(data):
    builds = data.get("builds") if isinstance(data, dict) else None
    require(type(builds) is list and len(builds) == 2 and all(map(digest, builds))
            and builds[0] != builds[1], "two different CLI digests required")
    targets = _expected()
    same(data, dict(schema=1, builds=builds, targets=targets), "EOF-relative receipt differs")
    rows = [old.summarize(sample["cases"]) for sample in targets]
    outside = next(c for c in targets[0]["cases"] if c["prefix"] == old.RADIUS + 1)
    before, after = outside["ab"]
    return dict(baseline=before[0], observed=after[0], by_target=rows,
                improved=sum(r["improved"] for r in rows), tied=sum(r["tied"] for r in rows),
                worse=sum(r["worse"] for r in rows))


def compare_controls(data, rows):
    """Join verified controls by fixture and donor order, leaving prior rows intact."""
    verify(data)
    compared = {}
    for sample in data["targets"]:
        for case in sample["cases"]:
            for order in ("ab", "ba"):
                label = bridge_controls.key(sample["n"], case["prefix"], case["kind"], order)
                before, after = case[order]
                require(label in rows and rows[label][0] == before[0], "different window baseline")
                compared[label] = [after[0], *rows[label][1:]]
    require(set(compared) == set(rows), "different control grid")
    return shared_page_archive.summary(compared)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("receipt", type=Path, nargs="?", default=Path(__file__).with_name("end-win.json"))
    parser.add_argument("--linux", nargs=2, type=Path, metavar=("BRIDGE", "CONTROLS"),
                        help="use a fresh bridge.json and bridge-linux.json from the same job")
    args = parser.parse_args()
    receipt = read(args.receipt)
    result = verify(receipt)
    print("File bytes, target 1, prefix 131073, A then B:", result["baseline"], "->", result["observed"])
    print("Improved / tied / worse across 36 pairs:", result["improved"], result["tied"], result["worse"])
    if args.linux:
        controls = bridge_controls.check(*map(read, args.linux))
        print("Supplied Linux controls")
    else:
        controls = shared_page_archive.verify(read(Path(__file__).with_name("hosted-page.json")))
        print("Archived Linux controls")
    for name, counts in compare_controls(receipt, controls).items():
        print(name, counts)
