"""Reconcile archived receipts. This does not initiate a transfer."""
import json
from pathlib import Path


def read(name):
    return json.loads((Path("checks") / name).read_bytes())


def replay():
    runs = read("versions-hosted.json")["platforms"]["windows"]["receipts"]
    demo, = [r for r in runs if r.get("opt_in") is True]
    seeded = read("seeded-win.json")
    if demo["receiver_sha256"] != seeded["binary"]:
        raise ValueError("receiver digest differs")
    size = 256 << 20
    outputs = {}
    for row in read("rsync-basis.json")["rows"]:
        name, offset, policy = row["fixture"], row["offset"], row["policy"]
        if name == "random":
            name = "seeded"
        key = f"{name}-{offset}-{policy}"
        if key in outputs or name not in ("seeded","demo") or policy not in ("partial","copy"):
            raise ValueError("unexpected or repeated receipt")
        if offset not in (0, size - 1):
            raise ValueError("offset")
        if name == "seeded":
            record, = [r for r in seeded["rows"] if r["offset"] == offset]
            edited, restored = record["edit"], record["restore"]
        else:
            edited, = [r for r in demo["rows"] if r["offset"] == offset]
            restored = {k:edited["restored_"+k] for k in ("reused","received","sha256")}
        pair = {}
        for stage, result, digest in (("edit",edited,"changed"), ("restore",restored,"initial")):
            stats = row[stage]
            if (result["sha256"] != row[digest] or result["received"]+result["reused"] != size
                    or stats["literal"]+stats["matched"] != size):
                raise ValueError("digest or byte mismatch")
            pair[stage] = [stats["literal"], result["received"]]
        outputs[key] = pair
    if len(outputs) != 8:
        raise ValueError("missing receipts")
    baseline, observed = outputs[f"seeded-{size-1}-partial"]["restore"]
    return dict(baseline=baseline, observed=observed, all_bytes=outputs)


if __name__ == "__main__":
    print(json.dumps(replay(), sort_keys=True))
