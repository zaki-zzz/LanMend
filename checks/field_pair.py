"""Check paired LanMend field receipts offline without exposing raw input."""
import json
from pathlib import Path
import re
import sys

SAMPLE = "47b7e72e1dcc958d4c92fc644c7518abe064b2c468a140a01af688792f44eda5"
BLOCK = 4 << 20
SIZE = 64 * BLOCK
LIMIT = 16 << 10
PHASES = ("baseline", "cut", "resume", "salvage")
COMMON = {"Schema", "Role", "Run", "OS", "Arch", "Version", "Route", "Sum", "Phases"}
# Compact JSON emitted by Go, 64 block digests and a trailing LF.
MANIFEST_BYTES = len(json.dumps(dict(Size=SIZE, Sum=SAMPLE, Blocks=[SAMPLE]*64),
                               separators=(",", ":"))) + 1


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate field")
        result[key] = value
    return result


def number(value):
    require(type(value) is int and 0 <= value < (1 << 63), "invalid counter")
    return value


def receipt(raw, role):
    require(type(raw) is bytes and 0 < len(raw) <= LIMIT, "invalid receipt size")
    try:
        obj = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    except (ValueError, RecursionError):
        raise ValueError("invalid receipt JSON") from None
    extra = {"Checkpoint", "Copies", "MapBytes"} if role == "receiver" else set()
    require(type(obj) is dict and set(obj) == COMMON | extra, "wrong receipt fields")
    require(obj["Schema"] == "lanmend-field/1" and obj["Role"] == role, "wrong role or schema")
    require(type(obj["Run"]) is str and re.fullmatch("[0-9a-f]{64}", obj["Run"]), "invalid run")
    require(obj["Version"] == "0.1.0-beta.8" and obj["Sum"] == SAMPLE, "wrong build or sample")
    require(obj["Route"] in ("private-ip", "loopback"), "unknown route")
    require(obj["OS"] in ("windows", "darwin", "linux") and obj["Arch"] in ("amd64", "arm64"),
            "invalid platform")
    phases = obj["Phases"]
    require(type(phases) is dict and set(phases) == set(PHASES), "unexpected phase set")
    fields = ({"Payload", "Maps", "Manifests", "Cuts"} if role == "sender" else
              {"Received", "Reused", "ElapsedMS", "Verified"})
    for name, phase in phases.items():
        require(type(phase) is dict and set(phase) == fields, "wrong phase fields")
        for key, value in phase.items():
            if key == "Verified":
                require(value is (name != "cut"), "unexpected verification state")
            else:
                number(value)
    return obj


def verify(sender_bytes, receiver_bytes):
    """Reconcile application-level counts. Matching receipts cannot attest to hardware."""
    sender = receipt(sender_bytes, "sender")
    receiver = receipt(receiver_bytes, "receiver")
    require(sender["Run"] == receiver["Run"] and sender["Route"] == receiver["Route"],
            "different run or route")
    sent, got = sender["Phases"], receiver["Phases"]
    checkpoint = number(receiver["Checkpoint"])
    require(0 < checkpoint <= SIZE // 2 and checkpoint % BLOCK == 0, "invalid checkpoint")
    copies = receiver["Copies"]
    require(type(copies) is list and len(copies) == 2, "expected two copies")
    first, second = map(number, copies)
    # Checkpoints are any subset of blocks [0,32). Copy A covers [30,48).
    # Copy B covers [47,60), but block 47 is always attributed to A first.
    overlap = 18 * BLOCK - first
    require(first % BLOCK == 0 and max(0, checkpoint - 30*BLOCK) <= overlap <= min(2*BLOCK, checkpoint)
            and second == 12 * BLOCK, "impossible copy contributions")
    reused = {"baseline": 0, "cut": 0, "resume": checkpoint, "salvage": checkpoint + first + second}
    maps = number(receiver["MapBytes"])
    # Each missing whole block of this specific sample has four 1 MiB pieces.
    require(maps == (SIZE - reused["salvage"]) // BLOCK * 4 * 36, "invalid recovery map size")
    for name in PHASES:
        s, r = sent[name], got[name]
        require(s["Manifests"] == MANIFEST_BYTES, "wrong manifest size")
        require(s["Maps"] == (maps if name == "salvage" else 0), "map counts disagree")
        total = checkpoint if name == "cut" else SIZE
        require(r["Reused"] == reused[name] and r["Received"] == total - reused[name],
                "receiver accounting mismatch")
        if name == "cut":
            # Writes can include shortened responses and cancelled in-flight blocks.
            require(1 <= s["Cuts"] <= 4 and checkpoint < s["Payload"] <= SIZE//2 + s["Cuts"]*(BLOCK//2),
                    "impossible interrupted writes")
        else:
            require(s["Cuts"] == 0 and s["Payload"] == r["Received"], "sender accounting mismatch")

    resume = got["resume"]["Received"]
    salvage = got["salvage"]["Received"]
    return dict(route=sender["Route"], checkpoint_bytes=checkpoint,
                resume_bytes=resume, salvage_bytes=salvage, saved_bytes=resume-salvage,
                map_bytes=maps, interrupted_excess_bytes=sent["cut"]["Payload"]-checkpoint,
                baseline_bytes=SIZE, copy_bytes=copies, manifest_bytes_per_phase=MANIFEST_BYTES,
                elapsed_ms={name: got[name]["ElapsedMS"] for name in PHASES},
                transport_overhead_bytes=None, physical_hosts_verified=False)


def read(path):
    source = Path(path)
    require(source.is_file(), "missing receipt")
    with source.open("rb") as f:
        return f.read(LIMIT + 1)


def main(args):
    if args in (["--help"], ["-h"]) or len(args) != 2:
        print("python checks/field_pair.py SENDER.json RECEIVER.json")
        return 0 if args in (["--help"], ["-h"]) else 2
    try:
        report = verify(read(args[0]), read(args[1]))
    except (OSError, ValueError):
        print("Pair rejected. Check the two reports and the trial version.", file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
