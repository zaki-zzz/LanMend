"""Offline arithmetic for compact captures. No transfers, executables or credentials."""

from hashlib import sha256
import json
import re

from checks.compact_restart import check as restart
from checks.field_pair import verify

MIB = 1 << 20
BLOCK = 4 * MIB
LARGE = 2560 * BLOCK + 65537
SCALE_DIGEST = "68be3126fc4aad35ddb370a4778ebb416f616efa48f4de5ebe9930ade9983c66"
HOSTS = {"Windows": "windows", "macOS": "darwin", "Linux": "linux"}
RUNS = {
    "9ac23a4c617f21e4f29b08b57b61bb7aa0473fbb": (52098421982, 52098421994),
    "17dc87954320d5b4425ec7da16ecd963aa6aaafa": (52098706402, 52098706533),
}


def need(condition, label):
    if not condition:
        raise ValueError("compact evidence mismatch for " + label)


def digest(value):
    return isinstance(value, str) and re.fullmatch("[a-f0-9]{64}", value)


def volume(row):
    size = 128 * MIB
    h = sha256()
    for i in range(128):
        h.update(bytes([i]) * MIB)
    expected = h.hexdigest()
    need(
        row["schema"] == "lanmend-compact-space/1"
        and row["os"] == "linux"
        and row["size_bytes"] == size
        and row["capacity_bytes"] == 132 * MIB
        and digest(row["binary_sha256"])
        and row["source_sha256"] == expected,
        "tmpfs fixture",
    )
    a, b = row["ordinary"], row["compact"]
    need(
        a["error"] == "ENOSPC"
        and a["published"] is False
        and a["allocated_bytes"] == size
        and a["receipt"] == dict(Sum=expected, Received=size, Reused=0),
        "control",
    )
    need(
        b["published"] is True
        and b["stop"] == "SIGKILL"
        and b["output_sha256"] == expected
        and b["leftover_bytes"] == 0
        and b["allocated_bytes"] == size,
        "completion",
    )
    used = b["paused_allocated_bytes"]
    done = b["reported_bytes"]
    reused = b["receipt"]["Reused"]
    need(
        all(type(v) is int for v in (used, done, reused))
        and 2 * BLOCK <= done <= reused <= used < size
        and done % BLOCK == reused % BLOCK == 0
        and b["receipt"] == dict(Sum=expected, Reused=reused, Received=size - reused),
        "resume",
    )
    return dict(
        bytes=size, limit=132 * MIB, old=a["error"], new=b["published"], resumed=reused
    )


def hosted(rows):
    need(
        len(rows) == len(RUNS) and {r["commit"] for r in rows} == set(RUNS), "revisions"
    )
    results, ids, trials = {}, set(), set()
    for row in rows:
        quota, transfer = RUNS[row["commit"]]
        entries = row["checks"]
        expected = {"compact-linux"} | {
            prefix + host for host in HOSTS for prefix in ("field-", "compact-restart-")
        }
        need(set(entries) == expected, "matrix")
        for key, record in entries.items():
            run = quota if key == "compact-linux" else transfer
            need(
                record["run"]
                == f"https://github.com/zaki-zzz/LanMend/actions/runs/{run}"
                and record["artifact"] not in ids
                and type(record["artifact"]) is int
                and re.fullmatch("sha256:[a-f0-9]{64}", record["sha256"]),
                "artifact",
            )
            ids.add(record["artifact"])
        q = entries["compact-linux"]
        summary = volume(q["receipts"]["compact.json"])
        need(q["summary"] == summary, "quota summary")
        result = {"quota": summary}
        for host, system in HOSTS.items():
            a, b = entries["compact-restart-" + host], entries["field-" + host]
            data = a["receipts"]["compact-restart.json"]
            r = restart(data)
            need(r == a["summary"] and data["os"] == system, "restart")
            field = b["receipts"]
            sender, receiver, report = (
                field[x + ".json"] for x in ("sender", "receiver", "report")
            )
            v = verify(json.dumps(sender).encode(), json.dumps(receiver).encode())
            need(
                sender["OS"] == receiver["OS"] == system
                and report["verified"] == v
                and report["binary_sha256"] == data["binary_sha256"]
                and sender["Run"] not in trials
                and report["scratch_clean"] is True
                and v["route"] == "loopback"
                and v["physical_hosts_verified"] is False,
                "field",
            )
            trials.add(sender["Run"])
            need(
                b["summary"]
                == {
                    k: v[k]
                    for k in (
                        "checkpoint_bytes",
                        "resume_bytes",
                        "salvage_bytes",
                        "saved_bytes",
                    )
                },
                "field totals",
            )
            result[host] = [r["reused_bytes"], v["resume_bytes"], v["salvage_bytes"]]
        results[row["commit"][:8]] = result
    return results


def scale(data):
    need(
        data["schema"] == "lanmend-scale/1"
        and data["platform"] == "Windows"
        and data["source"] == "shake128(uint32-le(i))"
        and data["block"] == BLOCK
        and data["source_sha256"] == data["output_sha256"] == SCALE_DIGEST
        and data["size"] == LARGE
        and digest(data["binary_sha256"]),
        "scale input",
    )
    indices = data["committed"]
    need(
        all(type(i) is int and 0 <= i < 2560 for i in indices)
        and indices == sorted(set(indices))
        and 512 <= len(indices) < 2560
        and type(data["corrupted"]) is int
        and indices[len(indices) // 2] == data["corrupted"]
        and data["damaged_bytes"] == BLOCK,
        "registered ranges",
    )
    committed = len(indices) * BLOCK
    reused = committed - BLOCK
    need(
        data["reported"] == 512 * BLOCK
        and data["same_file"] is True
        and data["sparse"] is True
        and data["loopback"] is True
        and committed <= data["paused_allocation"] < LARGE <= data["final_allocation"]
        and data["receipt"]
        == dict(Sum=SCALE_DIGEST, Reused=reused, Received=LARGE - reused),
        "scale bytes",
    )
    return dict(
        registered=committed,
        reused=reused,
        fetched=LARGE - reused,
        at_stop=data["paused_allocation"],
        at_finish=data["final_allocation"],
    )
