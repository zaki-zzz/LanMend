"""Regenerate shifted and aligned donors and check fine-mode CLI receipts.

按原样重建带前缀与对齐的副本，核对精细恢复的正文量、映射量和来源归属。
"""
import argparse
from functools import lru_cache
from hashlib import sha256, shake_256
from pathlib import Path
import re
import sys
from typing import NamedTuple

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from join_report import MUTATIONS, PAGE, SIZE, require
    from orphan_replay import GEAR, cuts, digest, read, same
else:
    from .join_report import MUTATIONS, PAGE, SIZE, require
    from .orphan_replay import GEAR, cuts, digest, read, same


class Donor(NamedTuple):
    sha: str
    shift: int
    whole: frozenset
    bad: frozenset


def donor(source, layout, gear, prefix, damaged):
    raw = bytearray(b"X" * prefix + source)
    for page in damaged:
        raw[prefix + PAGE * page + 17] ^= 1

    # Cut each 4 MiB block independently. A prefix can split the final
    # target chunk across two blocks, changing credit even if its bytes match.
    chunks = {}
    for start in range(0, len(raw), SIZE):
        block = bytes(raw[start:start + SIZE])
        for a, b in cuts(block, gear):
            chunks.setdefault(block[a:b], start + a)
    a, b = layout[1]
    shift = chunks.get(source[a:b], -1) - a
    require(shift == prefix, "missing translated neighbour")
    whole = frozenset((i, j) for i, j in layout if source[i:j] in chunks)
    require(layout[0] not in whole, "unexpected complete first chunk")
    bad = set()
    for i in range(0, a, PAGE):
        j = min(i + PAGE, a)
        if source[i:j] != raw[shift + i:shift + j]:
            require(j - i == PAGE, "unexpected short damaged page")
            bad.add(i)
    require(bad == {p * PAGE for p in damaged}, "damage outside first chunk")
    return Donor(sha256(raw).hexdigest(), shift, whole, frozenset(bad))


@lru_cache(maxsize=1)
def fixture():
    source = shake_256(b"LanMend join v1").digest(SIZE)
    text = GEAR.read_text(encoding="utf-8").partition("var table [256]uint64")[2]
    gear = [int(v, 16) & 0xfffff for v in re.findall(r"0x[0-9a-fA-F]+", text.split("}")[0])]
    require(len(gear) == 256, "gear table")
    layout = list(cuts(source, gear))
    require(len(layout) >= 2, "no complete neighbour")
    maps = 36 * len(layout) + 32 * ((layout[0][1] + PAGE - 1) // PAGE)
    copies = {}
    for group, prefix in (("aligned", 0), ("shifted", 37)):
        for name, pages in MUTATIONS.items():
            copies[group + "_" + name] = donor(source, layout, gear, prefix, pages)
    require(copies["aligned_identical"].whole == set(layout[1:]), "incomplete A")
    return sha256(source).hexdigest(), copies, maps


def expected(digest_old, digest_new):
    require(digest(digest_old) and digest(digest_new) and digest_old != digest_new, "two builds required")
    target, copies, maps = fixture()
    report = dict(schema=1, source_sha256=target)
    left = copies["aligned_identical"]
    for mode, binary in (("old", digest_old), ("new", digest_new)):
        cases = {}
        for name, right in copies.items():
            for order, x, y in (("ab", left, right), ("ba", right, left)):
                # The parent can join pages only at a common neighbour offset.
                missing = x.bad & y.bad if mode == "new" or x.shift == y.shift else x.bad
                needed = PAGE * len(missing)
                extra = sum(b - a for a, b in y.whole - x.whole) + PAGE * (len(x.bad) - len(missing))
                actual = dict(Sum=target, Received=needed, Reused=SIZE - needed)
                cases[name + "_" + order] = dict(
                    donors=[x.sha, y.sha], after=[x.sha, y.sha],
                    plan=dict(**actual, Copies=[SIZE - needed - extra, extra], Checkpoint=0, MapBytes=maps),
                    refused_cap=needed - 1 if needed else None, limit=needed, actual=actual,
                    output_sha256=target)
        report[mode] = dict(binary_sha256=binary, cases=cases)
    return report


def verify(data):
    try:
        ref = expected(data["old"]["binary_sha256"], data["new"]["binary_sha256"])
    except (KeyError, TypeError) as exc:
        raise ValueError("missing build information") from exc
    same(data, ref, "offset receipt differs")
    return dict(maps=fixture()[2], bytes_by_case={
        name: [data[m]["cases"][name]["limit"] for m in ("old", "new")]
        for name in data["old"]["cases"]})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("receipt", type=Path, nargs="?", default=Path(__file__).with_name("offset-win.json"))
    result = verify(read(parser.parse_args().receipt))
    print("Case | file bytes | parent -> shifted join")
    for case, (old, new) in sorted(result["bytes_by_case"].items()):
        print(case, old, "->", new)
    print("Map bytes per scan for each arm", result["maps"])
    print("Offline receipt replay. No transfer initiated.")
