"""Check measured payload against the block hashes on a restarted guest's disk."""
from functools import cache
from hashlib import sha256
import json
from pathlib import Path
import re

BINARY = "b8efa54cef6bf345b7d1a39855c919d4c101013b250ef725771b146141232f09"
SAMPLE = "47b7e72e1dcc958d4c92fc644c7518abe064b2c468a140a01af688792f44eda5"
BLOCK = 4 << 20
SIZE = 64 * BLOCK
CASES = ("fresh", "resume", "damaged")
INDICES = {str(i) for i in range(64)}


def require(condition, label):
    if not condition:
        raise ValueError(label)


def digest(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) is not None


@cache
def expected(index, damaged=False):
    """Each MiB starts with its ordinal, then 4,095 copies of bytes 0..255."""
    h = sha256()
    body = bytes(range(256)) * 4095
    for offset in range(4):
        n = 255 if damaged and offset == 0 else 4 * int(index) + offset
        h.update(n.to_bytes(256, "little"))
        h.update(body)
    return h.hexdigest()


def check_case(case, fresh):
    require(type(case) is dict and case.keys() == {
        "blocks", "receipt", "output_sha256", "rx_bytes"
    }, "case fields")
    blocks = case["blocks"]
    require(type(blocks) is dict and blocks.keys() <= INDICES and
            all(map(digest, blocks.values())), "saved blocks")
    reused = BLOCK * sum(h == expected(i) for i, h in blocks.items())
    receipt = case["receipt"]
    require(type(receipt) is dict and receipt.keys() == {"Sum", "Received", "Reused"}, "receipt fields")
    require(receipt["Sum"] == case["output_sha256"] == SAMPLE, "output digest")
    require(type(receipt["Reused"]) is int and receipt["Reused"] == reused, "saved payload")
    received = SIZE - reused
    require(type(receipt["Received"]) is int and receipt["Received"] == received, "new payload")
    rx = case["rx_bytes"]
    require(type(rx) is int and received <= rx <= received + received // 8 + (2 << 20),
            "guest receive counter")
    require(fresh or rx < SIZE, "possible full retransfer")
    return received


def verify(record):
    require(type(record) is dict and record.keys() == {
        "schema", "binary_sha256", "sample_sha256", "progress", "carrier_lost", "boots", *CASES
    }, "report fields")
    require(record["schema"] == "lanmend-vm/1" and record["binary_sha256"] == BINARY and
            record["sample_sha256"] == SAMPLE, "trial identity")
    progress = record["progress"]
    require(type(progress) is int and 16 * BLOCK <= progress < SIZE and
            progress % BLOCK == 0 and record["carrier_lost"] is True, "link cut")
    boots = record["boots"]
    require(type(boots) is list and len(boots) == 8 and all(map(digest, boots)) and
            len(set(boots)) == 8, "distinct guest boots")

    received = {name: check_case(record[name], name == "fresh") for name in CASES}
    require(not record["fresh"]["blocks"], "fresh disk")
    require(0 < received["resume"] < SIZE, "partial recovery")
    before, after = (record[name]["blocks"] for name in ("resume", "damaged"))
    require(before.keys() == after.keys(), "checkpoint membership")
    changes = [i for i in before if before[i] != after[i]]
    require(len(changes) == 1, "changed blocks")
    i = changes[0]
    require(before[i] == expected(i) and after[i] == expected(i, True), "first-byte change")
    require(received["damaged"] == received["resume"] + BLOCK, "damage cost")
    return received


def grid(records):
    milestones = ("64", "128", "192")
    require(type(records) is dict and set(records) == set(milestones), "incomplete grid")
    counts = {k: verify(records[k]) for k in milestones}
    boots = set()
    for k in milestones:
        require(records[k]["progress"] == int(k) << 20, "cut target")
        boots.update(records[k]["boots"])
    require(len(boots) == 24, "reused boot across experiments")
    return counts


if __name__ == "__main__":
    data = Path(__file__).with_name("restart-guest.json").read_bytes()
    print(json.dumps(grid(json.loads(data))))
