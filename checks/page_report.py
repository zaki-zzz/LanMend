"""Reconstruct page and payload counts for the fixed interruption only."""
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import argparse
import sys

if __package__:
    from . import orphan_replay as ref, handoff_report
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import orphan_replay as ref
    import handoff_report

HERE = Path(__file__).resolve().parent
PAGE = 4096


@lru_cache(maxsize=1)
def zero_digest():
    h = sha256()
    for n in ref.SIZES:
        h.update(bytes(n))
    return h.hexdigest()


def expected(received, maps):
    actual = dict(Sum=ref.SOURCE, Received=received, Reused=ref.SIZE - received)
    return dict(actual=actual, output_sha256=ref.SOURCE, refused=True,
                short_cap=received - 1, plan=dict(actual, Checkpoint=0,
                Copies=[actual["Reused"]], MapBytes=maps))


def verify(r, host):
    record = ref.read(HERE / "orphan-reference.json")
    base = ref.reference(record)
    origin = record["origin"]
    ref.same(origin["prefixes"], [ref.BLOCK] * 8 + [0] * 25, "page donor extent")
    ref.same(origin["damaged"], 0, "page damage")
    ref.need(host in ref.HOSTS and type(r) is dict and ref.digest(r.get("binary_sha256")),
             "invalid page host or executable")
    # Derive the missed region from the target's CDC cuts. Compare each
    # actual page against a regenerated damaged copy, including the tail.
    src = ref.source_block(0)
    donor = bytes([src[0] ^ 128]) + src[1:]
    lost = [(l, h) for l, h in ref.target()[0] if src[l:h] != donor[l:h]]
    ref.need(len(lost) == 1 and len(ref.target()[0]) > 1, "one mixed block required")
    left, right = lost[0]
    extra = missing = 0
    for start in range(left, right, PAGE):
        end = min(start + PAGE, right)
        extra += sha256().digest_size
        if src[start:end] != donor[start:end]:
            missing += end - start
    suffix = sum(ref.SIZES[8:])
    ref.same(suffix + right - left, base["received"], "first chunk accounting")
    plain = expected(base["received"], base["map_bytes"])
    fine = expected(suffix + missing, base["map_bytes"] + extra)
    zero = expected(ref.SIZE, base["zero_map_bytes"])
    def case(pin, old, new):
        return dict(donor_sha256=pin, after_sha256=pin, ordinary=old, fine=new)
    cases = dict(fixed=case(origin["donor_sha256"], plain, fine),
                 swapped=case(handoff_report.reordered(), plain, fine),
                 zero=case(zero_digest(), zero, zero))
    ref.same(r, dict(schema="lanmend-page-trial/1", os=host,
                     binary_sha256=r["binary_sha256"], source_sha256=ref.SOURCE, cases=cases),
             "inconsistent page trial")
    return dict(ordinary=base["received"], fine=suffix + missing, damaged_chunk=right - left,
                damaged_page=missing, saved_payload=right - left - missing,
                extra_map_per_scan=extra, ordinary_map=base["map_bytes"],
                fine_map=base["map_bytes"] + extra, empty_copy=ref.SIZE,
                prior_default_rsync_literal=base["rsync_literal"])


def report():
    return verify(ref.read(HERE / "pages-win.json"), "windows")


if __name__ == "__main__":
    names = {"macOS": "darwin", "Linux": "linux", "Windows": "windows"}
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("receipt", nargs="?", type=Path, default=HERE / "pages-win.json")
    p.add_argument("--host", choices=names, default="Windows")
    args = p.parse_args()
    result = verify(ref.read(args.receipt), names[args.host])
    print("File payload:", result["ordinary"], "->", result["fine"])
    print("Damaged chunk:", result["damaged_chunk"], "->", result["damaged_page"])
    print("Map bytes per scan:", result["ordinary_map"], "->", result["fine_map"])
    print("Zero copy:", result["empty_copy"], "in both modes")
    print("Fixed fixture only. No live transfer in this replay.")
