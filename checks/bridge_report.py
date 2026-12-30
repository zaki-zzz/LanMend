"""Recompute cross-copy search positions and audit every fine-mode receipt.

离线重建副本、窗口边界、实收字节、审批上限及每份副本的贡献。
"""
import argparse
from functools import lru_cache
from hashlib import sha256, shake_256
from pathlib import Path
import re
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from anchor_report import summarize
    from join_report import PAGE, SIZE, require
    from orphan_replay import GEAR, cuts, digest, read, same
else:
    from .anchor_report import summarize
    from .join_report import PAGE, SIZE, require
    from .orphan_replay import GEAR, cuts, digest, read, same


TARGETS = (1, 5, 6)
RADIUS = 128 << 10


def locate(data, needle, centre):
    """Accept only one full match, including both ends of the search radius."""
    start = max(0, centre - RADIUS)
    stop = centre + RADIUS + len(needle)
    pos = data.find(needle, start, stop)
    if pos < 0 or data.find(needle, pos + 1, stop) >= 0:
        return None
    return pos


def receipts(source, missing, other, shift, maps, output, order):
    recovered = 0
    if shift is not None:
        for start, stop in missing:
            if source[start:stop] == other[shift + start:shift + stop]:
                recovered += stop - start
    gap = sum(stop - start for start, stop in missing)
    rows = []
    for credit in (0, recovered):
        received = gap - credit
        copies = [SIZE - gap, credit]
        if order == "ba":
            copies.reverse()
        rows.append([received, *copies, maps, received - 1 if received else None, output])
    return rows


@lru_cache(maxsize=3)
def target(n):
    source = shake_256(f"LanMend offset holdout {n}".encode("ascii")).digest(SIZE)
    output = sha256(source).hexdigest()
    text = GEAR.read_text(encoding="utf-8").partition("var table [256]uint64")[2]
    gear = [int(v, 16) & 0xfffff for v in re.findall(r"0x[0-9a-fA-F]+", text.split("}")[0])]
    require(len(gear) == 256, "gear table")
    layout = list(cuts(source, gear))
    end = layout[0][1]
    require(len(layout) > 1 and end >= 16 * PAGE, "fixture needs a neighbour and an intact middle page")
    first = bytearray(source)
    for i in range(4):
        first[i * PAGE + 17] ^= 1
    require(list(cuts(first, gear)) == layout, "A must retain target boundaries")
    pages = [(k, min(k + PAGE, end)) for k in range(0, end, PAGE)]
    missing = [(i, j) for i, j in pages if source[i:j] != first[i:j]]
    require(missing == pages[:4], "A must supply every page after the first four")
    centre = (end // PAGE // 2) * PAGE
    needle = first[centre:centre + PAGE]
    require(needle == source[centre:centre + PAGE], "middle page must already be verified")
    maps = len(layout) * 36 + len(pages) * 32

    cases = []
    header = shake_256(b"LanMend header v1").digest(RADIUS + 1)
    for h, kind in ((0, "plain"), (65536, "plain"), (RADIUS, "plain"),
                    (RADIUS + 1, "plain"), (65536, "shared"), (65536, "trailing")):
        data = bytearray(header[:h]) + source
        for i in range(4, 8):
            data[h + i * PAGE + 17] ^= 1
        for start, _ in layout[1:]:
            data[h + start] ^= 1
        if kind == "shared":
            data[h + 3 * PAGE + 17] ^= 1
        if kind == "trailing":
            data.extend(b"X" * 211)
        # No intact target chunk anywhere also rules out an aligned probe
        # using A's neighbour, regardless of where B's chunker made its cuts.
        require(all(source[a:b] not in data for a, b in layout), "unexpected whole chunk in B")
        pos = locate(data, needle, centre)
        shift = None if pos is None else pos - centre
        require(shift == (h if h <= RADIUS else None), "unexpected bridge offset")
        case = dict(prefix=h, kind=kind, donor_b=sha256(data).hexdigest())
        for order in ("ab", "ba"):
            case[order] = receipts(source, missing, data, shift, maps, output, order)
        cases.append(case)
    return dict(n=n, sha256=output, donor_a=sha256(first).hexdigest(), cases=cases)


def verify(data):
    builds = data.get("builds") if isinstance(data, dict) else None
    require(type(builds) is list and len(builds) == 2 and all(map(digest, builds))
            and builds[0] != builds[1], "two different CLI digests required")
    expected = [target(n) for n in TARGETS]
    same(data, dict(schema=1, builds=builds, targets=expected), "bridge receipt differs")
    old, new = expected[0]["cases"][1]["ab"]
    return dict(baseline=old[0], observed=new[0],
                by_target=[summarize(t["cases"]) for t in expected])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("receipt", type=Path, nargs="?", default=Path(__file__).with_name("bridge-win.json"))
    result = verify(read(parser.parse_args().receipt))
    print("File bytes, target 1, prefix 65536, A then B:", result["baseline"], "->", result["observed"])
    print("Target | improved tied worse | nonzero before after | map bytes per scan")
    for n, row in zip(TARGETS, result["by_target"]):
        print(n, "|", row["improved"], row["tied"], row["worse"], "|",
              row["old_nonzero"], row["new_nonzero"], "|", row["maps"])
    print("Offline replay of 72 receipts. Targets 5 and 6 are additional synthetic checks.")
