"""Reconstruct the interrupted file, damaged donor and aligned file-byte totals."""
from functools import lru_cache
from hashlib import sha256, shake_128
import json
from pathlib import Path
import re

BLOCK, TAIL = 4 << 20, 65537
SIZES = (BLOCK,) * 32 + (TAIL,)
SIZE = sum(SIZES)
SOURCE = "438c1085c2399bcd023cc2480b6574077b3b2b829696191d798c502b24204094"
HOSTS = ("linux", "windows", "darwin")
GEAR = Path(__file__).parent / "cdc-lab/third_party/fastcdc/fastcdc.go"


def need(ok, why):
    if not ok:
        raise ValueError("orphan handoff: " + why)


def same(actual, expected, why):
    # Equality alone would accept True as 1 or a byte count as a float.
    need(json.dumps(actual, sort_keys=True, allow_nan=False) ==
         json.dumps(expected, sort_keys=True, allow_nan=False), why)


def digest(s):
    return type(s) is str and re.fullmatch(r"[a-f0-9]{64}", s)


def source_block(i):
    return shake_128(i.to_bytes(4, "little")).digest(SIZES[i])


def cuts(data, gear):
    """Recompute target boundaries. Only the low 20 then 16 bits affect a cut."""
    offset = 0
    while offset < len(data):
        value = 0
        end = min(len(data), offset + (1 << 20))
        center = min(end, offset + (256 << 10))
        for start, stop, mask in ((offset + (64 << 10), center, 0xfffff),
                                  (center, end, 0xffff)):
            for i in range(start, stop):
                value = (value * 2 + gear[data[i]]) & mask
                if not value:
                    end = i + 1
                    break
            else:
                continue
            break
        yield offset, end
        offset = end


@lru_cache(maxsize=1)
def target():
    # Reuse the pinned constants only. No Go compiler, executable or network.
    raw = GEAR.read_text(encoding="utf-8").partition("var table [256]uint64")[2]
    gear = tuple(int(v, 16) & 0xfffff for v in re.findall(r"0x[0-9a-fA-F]+", raw.split("}")[0]))
    need(len(gear) == 256, "missing Gear constants")
    source, layout = sha256(), []
    for i in range(33):
        data = source_block(i)
        source.update(data)
        layout.append(tuple(cuts(data, gear)))
    need(source.hexdigest() == SOURCE, "wrong input generator")
    return tuple(layout)


@lru_cache(maxsize=4)
def reconstruct(prefixes, damaged):
    """Compare aligned bytes for this fixed, non-shifted input only."""
    before, after = sha256(), sha256()
    reused = whole = maps = zero_maps = 0
    for i, sections in enumerate(target()):
        data = source_block(i)
        n = prefixes[i]
        donor = bytearray(data[:n]) + bytes(len(data) - n)
        before.update(donor)
        if i == damaged:
            donor[0] ^= 128
        after.update(donor)
        zero_maps += len(sections) * 36
        if data == donor:
            whole += len(data)
        else:
            maps += len(sections) * 36
            reused += sum(b - a for a, b in sections if data[a:b] == donor[a:b])
    return before.hexdigest(), after.hexdigest(), whole, reused, maps, zero_maps


def origin(o):
    need(type(o) is dict and set(o) == {
        "schema", "os", "binary_sha256", "source_sha256", "stage_sha256",
        "donor_sha256", "size", "progress", "committed", "prefixes", "damaged"
    }, "unexpected origin fields")
    need(o["schema"] == "lanmend-orphan-origin/1" and o["os"] in HOSTS
         and digest(o["binary_sha256"]) and o["source_sha256"] == SOURCE
         and type(o["size"]) is int and o["size"] == SIZE, "wrong origin")
    ids, counts = o["committed"], o["prefixes"]
    need(type(counts) is list and len(counts) == 33 and all(
        type(n) is int and 0 <= n <= size for n, size in zip(counts, SIZES)), "bad inventory")
    need(type(ids) is list and 8 <= len(ids) < 33 and all(
        type(i) is int and 0 <= i < 33 and counts[i] == SIZES[i] for i in ids)
        and ids == sorted(set(ids)), "bad ledger")
    committed = sum(SIZES[i] for i in ids)
    p = o["progress"]
    need(type(p) is int and 8 * BLOCK <= p <= committed and
         (p % BLOCK == 0 or (32 in ids and p % BLOCK == TAIL)), "wrong progress")
    need(type(o["damaged"]) is int and o["damaged"] == ids[0], "wrong damage")
    old, new, whole, part, maps, zero = reconstruct(tuple(counts), ids[0])
    need(o["stage_sha256"] == old and o["donor_sha256"] == new, "stage or donor differs")
    return dict(registered=committed, intact_after_flip=whole, subblock_reuse=part,
                reused=whole + part, received=SIZE - whole - part, map_bytes=maps,
                zero_map_bytes=zero)


def receiver(r, host, donor, totals):
    need(type(r) is dict and host in HOSTS and digest(r.get("binary_sha256")), "receiver")
    full = dict(Sum=SOURCE, Reused=0, Received=SIZE)
    recovered = dict(Sum=SOURCE, Reused=totals["reused"], Received=totals["received"])
    same(r, dict(schema="lanmend-orphan-receive/1", os=host, binary_sha256=r["binary_sha256"],
                 source_sha256=SOURCE, donor_sha256=donor, after_sha256=donor,
                 control=full, control_sha256=SOURCE, actual=recovered, output_sha256=SOURCE,
                 plan=dict(recovered, Checkpoint=0, Copies=[totals["reused"]],
                           MapBytes=totals["map_bytes"]),
                 short_cap=totals["received"] - 1, refused=True,
                 zero_plan=dict(full, Checkpoint=0, Copies=[0], MapBytes=totals["zero_map_bytes"]),
                 zero_actual=full, zero_sha256=SOURCE), "receiver evidence differs " + host)


def verify(o, receivers, rsync=None):
    counts = origin(o)
    need(type(receivers) is dict and receivers, "missing receivers")
    for host, row in receivers.items():
        receiver(row, host, o["donor_sha256"], counts)
    if rsync is not None:
        need(type(rsync) is dict and type(rsync.get("version")) is str and
             re.fullmatch(r"\d+\.\d+\.\d+", rsync["version"]), "rsync version")
        n = rsync.get("literal")
        need(type(n) is int and 0 < n <= SIZE, "literal bytes")
        same(rsync, dict(schema="lanmend-orphan-rsync/1", version=rsync["version"],
                         source_sha256=SOURCE, donor_sha256=o["donor_sha256"],
                         after_sha256=o["donor_sha256"], output_sha256=SOURCE,
                         literal=n, matched=SIZE - n), "rsync evidence differs")
        counts["rsync_literal"] = n
    return counts


def capture(record, run, revision, hosts):
    need(type(record) is dict and set(record) == {
        "run", "revision", "archives", "receivers", "origin", "rsync"
    } and record["run"] == run and type(record["run"]) is int and
        record["revision"] == revision and record["origin"]["os"] == "linux", "run identity")
    jars = record["archives"]
    need(set(jars) == set(record["receivers"]) == set(hosts) and all(
        set(a) == {"id", "sha256"} and type(a["id"]) is int and a["id"] > 0 and
        digest(a["sha256"]) for a in jars.values()), "archive identity")
    for key in ("id", "sha256"):
        need(len({a[key] for a in jars.values()}) == len(hosts), "repeated archive")
    need(type(record["rsync"]) is dict, "missing rsync control")
    return verify(record["origin"], record["receivers"], record["rsync"])


def reference(record):
    return capture(record, 52441090143, "2c560a35211e9e531630891278095be87dbd1ee9", ["linux"])


def unique(pairs):
    need(len(pairs) == len(dict(pairs)), "duplicate JSON key")
    return dict(pairs)


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


if __name__ == "__main__":
    import argparse
    names = {"macOS": "darwin", "Linux": "linux", "Windows": "windows"}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin", type=Path)
    parser.add_argument("receiver", type=Path)
    parser.add_argument("--host", choices=names)
    parser.add_argument("--rsync", type=Path)
    args = parser.parse_args()
    row = read(args.receiver)
    result = verify(read(args.origin), {names.get(args.host, row["os"]): row},
                    read(args.rsync) if args.rsync else None)
    print(json.dumps(result, sort_keys=True))
