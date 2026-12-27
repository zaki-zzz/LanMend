"""Reconcile archived receipts. This does not initiate a transfer."""
import json
from pathlib import Path


def read(name):
    return json.loads((Path("checks") / name).read_bytes())


LAB = Path("checks/cdc-lab")
MODELS = ("fixed4MiB", "fastcdc", "union", "fineUnion")


def literals(row, names):
    selected = [r for r in row["results"] if r["method"] in names]
    if tuple(r["method"] for r in selected) != names:
        raise ValueError("comparison methods")
    for r in selected:
        a,b = r["literal_file_bytes"], r["reused_file_bytes"]
        if (type(a) is not int or type(b) is not int or min(a,b) < 0 or
                a+b != row["source_bytes"] or r["output_sha256"] != row["source_sha256"]):
            raise ValueError("reconstruction or payload mismatch")
    values = [r["literal_file_bytes"] for r in selected]
    if names == MODELS:
        fine = selected[-1]
        if (not 0 <= values[3] <= values[2] <= min(values[:2]) or
                fine["fine_basis_blocks"]*4096 != row["basis_bytes"] or
                not 0 < fine["fine_unique_digests"] <= fine["fine_basis_blocks"]):
            raise ValueError("range overlap or index count")
    return values


def compare_lab(archived):
    linux, windows, large = [json.loads((LAB/name).read_bytes())["rows"] for name in
                            ("linux-original.json","windows.json","basis-windows.json")]
    if len(linux)!=5 or len(windows)!=5 or len(large)!=4:
        raise ValueError("missing scenario")
    actual = {}
    for a,b in zip(linux,windows):
        if any(a[k] != b[k] for k in ("case","source_sha256","basis_sha256",
                                      "source_bytes","basis_bytes")):
            raise ValueError("input identity")
        first = literals(a, ("fixed4MiB","fastcdc","rsync"))
        second = literals(b, MODELS)
        if first[:2] != second[:2]:
            raise ValueError("cross-host model mismatch")
        actual[a["case"]] = second + [first[-1]]
    big = {}
    historic = read("rsync-basis.json")["rows"]
    for row in large:
        fixture, pos = row["case"], row["offset"]
        expected, = [h for h in historic if h["fixture"]==fixture and
                     h["offset"]==pos and h["policy"]=="partial"]
        if row["source_sha256"]!=expected["changed"] or row["basis_bytes"]!=128<<20:
            raise ValueError("historical source or basis mismatch")
        key = f"{'seeded' if fixture=='random' else fixture}-{pos}-partial"
        rsync, old = archived[key]["edit"]
        sizes = literals(row, MODELS)
        if sizes[0]!=old:
            raise ValueError("modeled fixed bytes differ from receiver")
        index = row["results"][3]
        big[key] = dict(payload=sizes+[rsync], unique=index["fine_unique_digests"],
                        raw_digest_bytes=index["fine_basis_blocks"]*32)
    if len(actual)!=5 or len(big)!=4:
        raise ValueError("duplicate scenario")
    return dict(small=actual, original=big)


def desktop_identity(record):
    # Replay the field inspection and recovery receipts, without running any binary.
    old, new = record["executables"]
    version = record["version"]
    fields = dict(ProductName="LanMend", ProductVersion=version,
                  FileVersion=version, OriginalFilename="LanMend.exe")
    if (new["fields"] != fields or new["name"] != fields["OriginalFilename"]
            or old["name"] != "Relay.exe" or old["fields"] != dict.fromkeys(fields, "")):
        raise ValueError("unexpected desktop identity")
    size = 256 << 20
    if old["sha256"] == new["sha256"]:
        raise ValueError("receiver unchanged")
    hashes = {}
    totals = {}
    for key, opt_in in (("default", False), ("updated", True)):
        run = record[key]
        if (run["tag"] != "v0.1.0-beta.3" or run["platform"] != "Windows"
                or run["opt_in"] is not opt_in or run["receiver_sha256"] != new["sha256"]
                or run["archive_sha256"] != record["default"]["archive_sha256"]
                or [r["case"] for r in run["rows"]] != ["time", "first", "last"]):
            raise ValueError("wrong receiver or scenarios")
        totals[key] = []
        original = run["rows"][0]["sha256"]
        for row, offset in zip(run["rows"], (None, 0, size-1)):
            count = 31 if offset == 0 else 32
            reuse = count*(4 << 20) if opt_in else (size//2 if offset is None else 0)
            if (row["offset"] != offset or row["matching_saved_blocks"] != count
                    or row["reused"] != reuse or row["received"] != size-reuse
                    or row["sha256"] != hashes.setdefault(offset, row["sha256"])):
                raise ValueError("recovery mismatch")
            if offset is not None and (row["restored_sha256"] != original
                    or row["restored_reused"] != size//2 or row["restored_received"] != size//2):
                raise ValueError("original checkpoint lost")
            totals[key].append(reuse)
    if len(set(hashes.values())) != 3:
        raise ValueError("expected three distinct samples")
    return {"missing_fields": [sum(not v for v in r["fields"].values()) for r in (old, new)],
            "reused_bytes": totals}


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
    return dict(baseline=baseline, observed=observed, all_bytes=outputs,
                cdc_lab=compare_lab(outputs),
                desktop=desktop_identity(read("identity-win.json")))


if __name__ == "__main__":
    print(json.dumps(replay(), sort_keys=True))
