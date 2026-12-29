"""Read the archived cross-OS experiment offline with Python 3.10+."""
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import sys

if __package__:
    from . import orphan_replay as replay
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import orphan_replay as replay

HERE = Path(__file__).resolve().parent
REVISION = "6c22113b8afb29f9f625964635eaba8445eba404"
RUN = 52441972170


@lru_cache(maxsize=1)
def reordered():
    """Rebuild the fixed donor directly from the specified eight-block prefix."""
    h = sha256()
    a, b = replay.source_block(1), replay.source_block(2)
    for i in (1, 2):
        replay.need(all(a[l:r] != b[l:r] for l, r in replay.target()[i]), "aligned swap")
    for i, size in enumerate(replay.SIZES):
        if i >= 8:
            h.update(bytes(size))
        elif i == 0:
            data = replay.source_block(0)
            h.update(bytes([data[0] ^ 128]) + data[1:])
        else:
            h.update(replay.source_block({1: 2, 2: 1}.get(i, i)))
    return h.hexdigest()


def verify(hosted, ref):
    fixed = replay.reference(ref)
    replay.same(ref["origin"]["prefixes"], [replay.BLOCK] * 8 + [0] * 25, "fixed extent")
    replay.need(ref["origin"]["damaged"] == 0, "fixed damage")
    record = dict(hosted)
    comparisons = record.pop("fixed", None)
    actual = replay.capture(record, RUN, REVISION, replay.HOSTS)
    replay.need(type(comparisons) is dict and set(comparisons) == set(replay.HOSTS),
                "incomplete fixed replay")
    for os_name, row in comparisons.items():
        replay.need(type(row) is dict and set(row) == {"receiver", "swapped"}, "fixed fields")
        r = row["receiver"]
        replay.receiver(r, os_name, ref["origin"]["donor_sha256"], fixed)
        replay.need(r["binary_sha256"] == record["receivers"][os_name]["binary_sha256"],
                    "different receiver build")
        replay.same(row["swapped"], dict(actual=r["actual"], output_sha256=replay.SOURCE,
                    donor_sha256=reordered(), plan=r["plan"], aligned_miss=2 * replay.BLOCK),
                    "reordered replay")
    return dict(handoff=actual, fixed_payload=fixed["received"], swapped_payload=fixed["received"],
                aligned_miss=2 * replay.BLOCK, fixed_rsync_literal=fixed["rsync_literal"])


def report():
    return verify(replay.read(HERE / "orphan-hosted.json"),
                  replay.read(HERE / "orphan-reference.json"))


if __name__ == "__main__":
    result = report()
    fresh = result["handoff"]
    print("Linux / Windows / macOS | file bytes | archived loopback measurements")
    print(f"{'Case':30} {'LanMend':>14} {'rsync literal':>16}")
    for label, value, rsync in (
        ("Full receive", replay.SIZE, "-"),
        ("Zero donor", replay.SIZE, "-"),
        ("Fresh handoff", fresh["received"], fresh["rsync_literal"]),
        ("Fixed donor", result["fixed_payload"], result["fixed_rsync_literal"]),
        ("Fixed, blocks 1 and 2 swapped", result["swapped_payload"], "-"),
    ):
        print(f"{label:30} {value:14,d} {rsync:>16,}" if type(rsync) is int else
              f"{label:30} {value:14,d} {rsync:>16}")
    print(f"Fresh map: {fresh['map_bytes']:,} B per scan. Aligned swap miss: {result['aligned_miss']:,} B.")
    print(f"Donor copy: {replay.SIZE:,} logical bytes, accounted separately. No network timing.")
    print("MATCH | SHA-256, quotes, refusals, zero controls and reordered payloads")
