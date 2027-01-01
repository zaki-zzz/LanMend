"""Reconstruct the checkpoint trial from the pinned Gear table and synthetic bytes."""
from functools import lru_cache
from hashlib import sha256, shake_256
import json
import re

from .orphan_replay import BLOCK, GEAR, cuts

PAGE = 4096


def costs(target, saved, layout):
    """Whole payload, repair payload and map bodies for one preview scan."""
    if saved == target:
        return 0, 0, 0
    if saved is None or len(saved) != BLOCK:
        return BLOCK, BLOCK, 0
    maps = 36 * len(layout)  # length and SHA-256 per chunk
    missing = refined = 0
    for start, end in layout:
        if target[start:end] == saved[start:end]:
            continue
        if refined == 2 or end - start <= PAGE:
            missing += end - start
            continue
        refined += 1
        for pos in range(start, end, PAGE):
            stop = min(pos + PAGE, end)
            maps += 32
            if target[pos:stop] != saved[pos:stop]:
                missing += stop - pos
    return BLOCK, missing, maps


@lru_cache(maxsize=1)
def fixture():
    table = GEAR.read_text(encoding="utf8").partition("var table [256]uint64")[2]
    gear = [int(v, 16) for v in re.findall(r"0x[0-9a-fA-F]+", table.split("}")[0])]
    if len(gear) != 256:
        raise ValueError("missing Gear table")
    data = shake_256(b"LanMend checkpoint repair v1").digest(2 * BLOCK)
    first = data[:BLOCK]
    layout = list(cuts(first, gear))
    second_hash = sha256(data[BLOCK:]).hexdigest()
    cases = {}
    for name, saved in dict(first=bytes([first[0] ^ 1]) + first[1:], intact=first,
                            truncated=first[:-1], missing=None, zero=bytes(BLOCK)).items():
        hashes = [None if saved is None else sha256(saved).hexdigest(), second_hash]
        cases[name] = (hashes, *costs(first, saved, layout))
    return sha256(data).hexdigest(), cases


def replay(record):
    source, cases = fixture()
    if (not isinstance(record, dict) or record.get("schema") != "lanmend-repair/1"
            or record.get("os") not in ("Windows", "Linux", "Darwin")
            or not isinstance(record.get("exe_sha256"), str)
            or not re.fullmatch("[0-9a-f]{64}", record["exe_sha256"])
            or record.get("source_sha256") != source
            or not isinstance(record.get("cases"), dict) or record["cases"].keys() != cases.keys()):
        raise ValueError("checkpoint trial metadata or case set")

    result = {}
    for name, (hashes, whole, repair, maps) in cases.items():
        old = dict(Sum=source, Received=whole, Reused=2 * BLOCK - whole)
        new = dict(Sum=source, Received=repair, Reused=2 * BLOCK - repair)
        plan = dict(new, Checkpoint=old["Reused"], Recovered=whole - repair,
                    Copies=[], MapBytes=maps)
        expected = dict(before=hashes, after=hashes,
                        whole=dict(plan=old, receipt=old, sha256=source),
                        repair=dict(plan=plan, receipt=new, sha256=source,
                                    below_rejected=True if repair else None))
        # JSON preserves distinctions such as 0 vs False and 4096 vs 4096.0.
        if json.dumps(record["cases"][name], sort_keys=True) != json.dumps(expected, sort_keys=True):
            raise ValueError(f"checkpoint evidence differs in {name}")
        result[name] = dict(whole=whole, repair=repair, maps=maps)
    return result
