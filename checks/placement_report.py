"""Replay 18 Linux page-placement conditions without running either transfer tool.

逐项重建输入和本地复用量。zsync 正文以实测回执为准，控制文件单列。
"""
import argparse
from functools import lru_cache
from hashlib import sha256, shake_256
import json
from pathlib import Path
import re
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from bridge_report import PAGE, SIZE, RADIUS, locate, receipts
    from orphan_replay import GEAR, cuts, digest, read, same
else:
    from .bridge_report import PAGE, SIZE, RADIUS, locate, receipts
    from .orphan_replay import GEAR, cuts, digest, read, same


TARGETS = (1, 5, 6)
PATTERNS = {"run": (0, 1, 2, 3), "pairs": (0, 1, 4, 5), "single": (0, 2, 4, 6)}
BLOCKS = ("1024", "4096")
HEADER = 65536


def require(ok, why):
    if not ok:
        raise ValueError("page placement: " + why)


def fields(obj, expected, why):
    require(type(obj) is dict and set(obj) == set(expected), why)


@lru_cache(maxsize=3)
def reconstruct(n):
    """Derive both seed hashes and charge pages to their actual source."""
    source = shake_256(f"LanMend offset holdout {n}".encode("ascii")).digest(SIZE)
    output = sha256(source).hexdigest()
    prefix = shake_256(b"LanMend header v1").digest(HEADER)
    text = GEAR.read_text(encoding="utf-8").partition("var table [256]uint64")[2]
    gear = [int(v, 16) & 0xfffff for v in re.findall(r"0x[0-9a-fA-F]+", text.split("}")[0])]
    require(len(gear) == 256, "gear table")
    layout = list(cuts(source, gear))
    end = layout[0][1]
    require(len(layout) > 1 and end >= 16 * PAGE, "missing reference")
    pages = [(i, min(i + PAGE, end)) for i in range(0, end, PAGE)]
    maps = len(layout) * 36 + len(pages) * 32
    centre = (end // PAGE // 2) * PAGE
    expected = {}
    for pattern, damage in PATTERNS.items():
        a = bytearray(source)
        b = bytearray(prefix + source)
        for k in range(8):
            if k in damage:
                a[k * PAGE + 17] ^= 1
            else:
                b[HEADER + k * PAGE + 17] ^= 1
        for start, _ in layout[1:]:
            b[HEADER + start] ^= 1
        require(list(cuts(a, gear)) == layout, "A changed boundaries")
        require(all(source[i:j] not in b for i, j in layout), "unexpected intact chunk in B")
        missing = [(i, j) for i, j in pages if source[i:j] != a[i:j]]
        require(missing == [pages[k] for k in damage], "wrong page set")
        needle = a[centre:centre + PAGE]
        require(needle == source[centre:centre + PAGE] and HEADER <= RADIUS, "bridge page")
        pos = locate(b, needle, centre)
        shift = None if pos is None else pos - centre
        hashes = {"a": sha256(a).hexdigest(), "b": sha256(b).hexdigest()}
        for order in ("ab", "ba"):
            cli = receipts(source, missing, b, shift, maps, output, order)[1]
            expected[f"{n}-{pattern}-{order}"] = ([hashes[k] for k in order], cli)
    return expected


def check_zsync(z, block, donors, output, key):
    fields(z, ("donors", "after", "output_sha256", "block", "hash_lengths",
               "control", "payload", "requests"), key + " zsync fields")
    same([z["donors"], z["after"], z["output_sha256"], z["block"]],
         [donors, donors, output, block], key + " zsync inputs or output")
    lengths = z["hash_lengths"]
    require(type(lengths) is str and re.fullmatch(r"[12],[1-4],(?:[1-9]|1[0-6])", lengths),
            key + " Hash-Lengths")
    _, weak, strong = map(int, lengths.split(","))
    body, control, requests = z["payload"], z["control"], z["requests"]
    require(all(type(v) is int and v >= 0 for v in (body, control, requests)), key + " counters")
    require(control > (SIZE // block) * (weak + strong), key + " truncated control")
    require(body % block == 0 and requests * block <= body <= requests * SIZE,
            key + " HTTP accounting")


def verify(data):
    fields(data, ("schema", "build", "zsync", "cases"), "report fields")
    same(data["schema"], 1, "placement schema")
    require(digest(data["build"]), "CLI digest")
    require(type(data["zsync"]) is str and re.fullmatch(r"\d[\w.+:~-]{0,48}", data["zsync"]),
            "zsync version")
    expected = {k: v for n in TARGETS for k, v in reconstruct(n).items()}
    fields(data["cases"], expected, "expected all 18 conditions")
    totals = {pattern: {b: dict(cli_wins=0, ties=0, zsync_wins=0, cli_bytes=0, http_bytes=0,
                                map_bytes=0, control_bytes=0, requests=0)
                        for b in BLOCKS} for pattern in PATTERNS}
    for key, (donors, cli) in expected.items():
        row = data["cases"][key]
        fields(row, ("donors", "cli", "zsync"), key + " fields")
        same([row["donors"], row["cli"]], [donors, cli], key + " CLI receipt")
        fields(row["zsync"], BLOCKS, key + " block sizes")
        for b, z in row["zsync"].items():
            check_zsync(z, int(b), donors, cli[-1], key + "/" + b)
            stats = totals[key.split("-")[1]][b]
            body = z["payload"]
            outcome = "cli_wins" if cli[0] < body else "zsync_wins" if cli[0] > body else "ties"
            stats[outcome] += 1
            stats["cli_bytes"] += cli[0]
            stats["http_bytes"] += body
            stats["map_bytes"] += cli[3]
            stats["control_bytes"] += z["control"]
            stats["requests"] += z["requests"]
    return dict(cases=len(expected), by_pattern=totals)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("receipt", type=Path)
    print(json.dumps(verify(read(parser.parse_args().receipt)), indent=2))
