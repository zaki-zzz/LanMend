"""Live replay of the fixed Linux donor on one host with a local CLI."""
import argparse
import json
from pathlib import Path
import platform
import shutil
import sys
from tempfile import TemporaryDirectory

if __package__:
    from . import orphan_replay as replay, orphan_receive as live
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import orphan_replay as replay
    import orphan_receive as live


def materialize(o, folder):
    replay.origin(o)
    path = folder / "donor.bin"
    with path.open("xb") as f:
        for i, n in enumerate(o["prefixes"]):
            data = bytearray(replay.source_block(i)[:n])
            if i == o["damaged"]:
                data[0] ^= 128
            f.write(data)
            f.write(bytes(replay.SIZES[i] - n))
    replay.need(live.sha(path) == o["donor_sha256"], "regeneration mismatch")


def swapped_trial(exe, folder, baseline):
    # Fixed fixture only. Compare all actual target chunks in the two moved
    # ranges to establish exactly what a same-offset checker would miss.
    src, moved = folder / "source", folder / "swapped"
    live.write_source(src)
    with (folder / "donor.bin").open("rb") as original, moved.open("xb") as out:
        out.write(original.read(replay.BLOCK))
        a, b = original.read(replay.BLOCK), original.read(replay.BLOCK)
        replay.need(a == replay.source_block(1) and b == replay.source_block(2), "swap inputs")
        out.write(b)
        out.write(a)
        shutil.copyfileobj(original, out)
    for i in (1, 2):
        replay.need(all(a[start:end] != b[start:end] for start, end in replay.target()[i]),
                    "matching aligned chunk in swap")
    before = live.sha(moved)
    plan = live.quote(exe, src, moved, replay.SOURCE)
    actual, output = live.exact(exe, src, moved, plan)
    replay.same(plan, baseline["plan"], "swap quote changed")
    replay.same(actual, baseline["actual"], "swap payload changed")
    replay.need(before == live.sha(moved) and output == replay.SOURCE, "swap readback")
    return dict(donor_sha256=before, plan=plan, actual=actual, output_sha256=output,
                aligned_miss=2 * replay.BLOCK)


def run(exe):
    record = replay.read(Path(__file__).with_name("orphan-reference.json"))
    totals = replay.reference(record)
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        materialize(record["origin"], folder)
        row = live.run(exe, folder)
        swap = swapped_trial(exe, folder, row)
    replay.receiver(row, platform.system().lower(), record["origin"]["donor_sha256"], totals)
    return dict(receiver=row, swapped=swap)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    report = run(args.exe.resolve(strict=True))
    row = report["receiver"]
    if args.out:
        with args.out.open("x", encoding="utf-8", newline="\n") as f:
            print(json.dumps(report, sort_keys=True, indent=2), file=f)
    print("Fixed donor regenerated. SHA-256 readback passed for all three outputs.")
    print("Full / zero donor:", row["control"]["Received"], "bytes each")
    print("Salvage:", row["actual"]["Received"], "bytes. Map:", row["plan"]["MapBytes"],
          "bytes per scan. Refused at", row["short_cap"], "bytes.")
    print("Swap blocks 1 and 2: same payload. Same-offset check misses",
          report["swapped"]["aligned_miss"], "bytes.")
