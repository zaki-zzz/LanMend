"""Replay the four synthetic targets against both neighbour rules offline.

逐块重建两版邻接定位的预期回执，逐项复核两种副本顺序。
"""
import argparse
from functools import lru_cache
from hashlib import sha256, shake_256
from pathlib import Path
import re
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from offset_report import Donor, PAGE, SIZE, require
    from orphan_replay import GEAR, cuts, digest, read, same
else:
    from .offset_report import Donor, PAGE, SIZE, require
    from .orphan_replay import GEAR, cuts, digest, read, same


PREFIXES = (0, 1, 4095, 4096, 4097, 65536, 108783, 108784, 1048576,
            4194303, 4194304, 4194305)
TARGETS = (1, 2, 3, 4)


def copy_info(source, layout, gear, header, pages):
    shift = len(header)
    raw = bytearray(header + source)
    for page in pages:
        raw[shift + PAGE * page + 17] ^= 1

    # The scan resets at each local 4 MiB boundary, even inside a target chunk.
    index = {}
    for start in range(0, len(raw), SIZE):
        block = bytes(raw[start:start + SIZE])
        for a, b in cuts(block, gear):
            index.setdefault(block[a:b], start + a)
    whole = set()
    for a, b in layout:
        at = index.get(source[a:b])
        if at is not None:
            require(at == shift + a, "unexpected duplicate or accidental match")
            whole.add((a, b))
    first_end = layout[0][1]
    bad = set()
    for a in range(0, first_end, PAGE):
        b = min(first_end, a + PAGE)
        if source[a:b] != raw[shift + a:shift + b]:
            require(b - a == PAGE, "damaged short page")
            bad.add(a)
    require(layout[0] not in whole and bad == {p * PAGE for p in pages}, "damage pattern")
    return Donor(sha256(raw).hexdigest(), shift, frozenset(whole), frozenset(bad))


def rows(layout, copies, maps, output):
    # A covers every complete chunk except the first. B gets credit for
    # complete chunks it matches only when it precedes A in the input.
    credit = [0, 0]
    for span in layout[1:]:
        credit[int(span not in copies[0].whole)] += span[1] - span[0]

    # The second chunk selects the initial page donor, even for B,A order.
    first = int(layout[1] not in copies[0].whole)
    main, other = copies[first], copies[1 - first]
    credit[first] += layout[0][1] - PAGE * len(main.bad)
    result = []
    for available in (layout[1] in other.whole, bool(other.whole)):
        missed = main.bad & other.bad if available else main.bad
        received = PAGE * len(missed)
        got = credit.copy()
        got[1 - first] += PAGE * (len(main.bad) - len(missed))
        require(sum(got) + received == SIZE, "credit accounting")
        result.append([received, *got, maps, received - 1 if received else None, output])
    return result


@lru_cache(maxsize=4)
def target(n):
    source = shake_256(f"LanMend offset holdout {n}".encode("ascii")).digest(SIZE)
    output = sha256(source).hexdigest()
    text = GEAR.read_text(encoding="utf-8").partition("var table [256]uint64")[2]
    gear = [int(v, 16) & 0xfffff for v in re.findall(r"0x[0-9a-fA-F]+", text.split("}")[0])]
    require(len(gear) == 256, "gear table")
    layout = list(cuts(source, gear))
    require(len(layout) >= 2 and layout[0][1] >= 8 * PAGE, "first chunk")
    maps = 36 * len(layout) + 32 * ((layout[0][1] + PAGE - 1) // PAGE)
    left = copy_info(source, layout, gear, b"", range(4))
    require(left.whole == set(layout[1:]), "A must cover all later chunks")
    header = shake_256(b"LanMend header v1").digest(max(PREFIXES))
    cases = []
    for h in PREFIXES:
        right = copy_info(source, layout, gear, header[:h], range(4, 8))
        cases.append(dict(prefix=h, donor_b=right.sha,
                          ab=rows(layout, (left, right), maps, output),
                          ba=rows(layout, (right, left), maps, output)))
    return dict(n=n, sha256=output, donor_a=left.sha, cases=cases)


def summarize(cases):
    pairs = [(case[order][0][0], case[order][1][0])
             for case in cases for order in ("ab", "ba")]
    return dict(improved=sum(a > b for a, b in pairs), tied=sum(a == b for a, b in pairs),
                worse=sum(a < b for a, b in pairs), old_nonzero=sum(a > 0 for a, _ in pairs),
                new_nonzero=sum(b > 0 for _, b in pairs), maps=cases[0]["ab"][0][3])


def verify(data):
    builds = data.get("builds") if isinstance(data, dict) else None
    require(type(builds) is list and len(builds) == 2 and all(map(digest, builds))
            and builds[0] != builds[1], "two different CLI digests required")
    expected = [target(n) for n in TARGETS]
    same(data, dict(schema=1, builds=builds, targets=expected), "anchor receipt differs")
    old, new = expected[0]["cases"][PREFIXES.index(65536)]["ab"]
    return dict(baseline=old[0], observed=new[0],
                by_target=[summarize(t["cases"]) for t in expected])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("receipt", type=Path, nargs="?", default=Path(__file__).with_name("anchor-win.json"))
    result = verify(read(parser.parse_args().receipt))
    print("File bytes, target 1, prefix 65536, A then B:", result["baseline"], "->", result["observed"])
    print("Target | improved tied worse | nonzero before after | map bytes per scan")
    for n, row in zip(TARGETS, result["by_target"]):
        print(n, "|", row["improved"], row["tied"], row["worse"], "|",
              row["old_nonzero"], row["new_nonzero"], "|", row["maps"])
    print("Offline replay of 192 receipts. Targets 1 and 2 informed the change.")
