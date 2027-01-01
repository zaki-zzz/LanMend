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


def check_salvage(receipts, move):
    from hashlib import sha256, shake_256
    def checksum(b):
        return sha256(b).hexdigest()

    def balance(row, length, checksum, checkpoint):
        quote, actual = row["plan"], row["actual"]
        if (any(type(n) is not int or n < 0 for n in
                [*quote["Copies"], quote["Checkpoint"], quote["Received"], quote["MapBytes"]]) or
                quote["MapBytes"] % 36 or quote["Checkpoint"] != checkpoint or
                sum(quote["Copies"]) + checkpoint != quote["Reused"] or
                quote["Reused"] + quote["Received"] != length or quote["Sum"] != checksum or
                actual != {k: quote[k] for k in ("Reused", "Received", "Sum")}):
            raise ValueError("invalid recovery accounting")
        return [length, quote["Received"], quote["MapBytes"]]

    unit = 1 << 20
    base = shake_256(b"LanMend multi-source v1").digest(16*unit)
    damage = base[:6*unit] + bytes([base[6*unit] ^ 1]) + base[6*unit+1:]
    fixtures = {
        "insert-first": (b"!" + base, [base]),
        "one-bit": (base, [damage]),
        "overlap": (base, [base[:12*unit], base[8*unit:]]),
        "shifted-pair": (base, [b"!" + base[:10*unit], base[7*unit:] + b"?"]),
        "no-match": (base, [bytes(len(base))]),
        "repeated": (bytes(len(base)), [bytes(8*unit)]),
    }
    if [r["case"] for r in receipts["rows"]] != list(fixtures):
        raise ValueError("recovery scenario coverage")
    results = {}
    for row in receipts["rows"]:
        case = row["case"]
        target, donors = fixtures[case]
        if (row["bytes"] != len(target) or row["seeds"] != list(map(checksum, donors))
                or len(row["plan"]["Copies"]) != len(donors)
                or row["control"] != dict(Sum=checksum(target), Reused=0, Received=len(target))):
            raise ValueError("recovery input mismatch")
        results[case] = balance(row, len(target), checksum(target), 0)
    if (not move["different_volumes"] or move["invitations"] != 4
            or move["binary_sha256"] != receipts["binary_sha256"]
            or move["checkpoint_bytes"] != 128*unit
            or move["plan"]["Copies"] != [64*unit, 48*unit]):
        raise ValueError("checkpoint or copy mismatch")
    # Recreate the 256 MiB sample and both overlapping seeds in bounded memory.
    hashes = [sha256(), sha256(), sha256()]
    body = bytes(range(256))*4095
    for i in range(256):
        piece = i.to_bytes(256, "little") + body
        for h, (left, right) in zip(hashes, ((0,256), (120,192), (188,240))):
            if left <= i < right:
                h.update(piece)
    if [h.hexdigest() for h in hashes[1:]] != move["seeds"]:
        raise ValueError("cross-volume seed mismatch")
    results["move"] = balance(move, 256*unit, hashes[0].hexdigest(), 128*unit)
    return results


def field_control(data):
    """Recompute content saved from two independent reports per local trial."""
    from checks.field_pair import verify
    import re
    runs = set()
    binaries = set()
    results = []
    for case in data["cases"]:
        sender, receiver, report = (case[k] for k in ("sender", "receiver", "report"))
        pair = verify(json.dumps(sender).encode(), json.dumps(receiver).encode())
        if (pair["route"] != "loopback" or pair["saved_bytes"] <= 0 or
                sender["OS"] != "windows" or receiver["OS"] != "windows" or
                report["scratch_clean"] is not True or report["schema"] != "lanmend-loopback/1" or
                not re.fullmatch("[0-9a-f]{64}", report["binary_sha256"]) or
                type(report["different_volumes"]) is not bool or
                json.dumps(pair, sort_keys=True) != json.dumps(report["verified"], sort_keys=True)):
            raise ValueError("field comparison failed")
        runs.add(sender["Run"])
        binaries.add(report["binary_sha256"])
        results.append(dict(different_volumes=report["different_volumes"],
                            **{k: pair[k] for k in ("checkpoint_bytes", "resume_bytes",
                               "salvage_bytes", "saved_bytes", "map_bytes", "interrupted_excess_bytes")}))
    if (len(runs) != len(results) or len(results) != 3 or len(binaries) != 1 or
            sum(row["different_volumes"] for row in results) != 2):
        raise ValueError("missing or duplicated field run")
    return results


def compact_recovery():
    from checks.compact_restart import check
    receipt = read("compact-win.json")
    if receipt["os"] != "windows":
        raise ValueError("unexpected compact run")
    return check(receipt)


def replay():
    # This archive pins the original macOS job. A later CI runner change
    # must not relabel its measurements or replace its recorded checks.
    from checks.handoff_report import report as handoff
    from checks.page_report import report as page_trial
    from checks.refinement import report as paired
    from checks.compact_replay import hosted, scale
    from checks.orphan_replay import verify as orphan, read as read_record, reference
    fixed = reference(read_record(Path("checks/orphan-reference.json")))
    matrix = handoff()
    if (matrix["fixed_payload"], matrix["swapped_payload"], matrix["fixed_rsync_literal"]) != (
            fixed["received"], fixed["received"], fixed["rsync_literal"]):
        raise ValueError("archived fixed-donor comparison changed across runners")
    local = read_record(Path("checks/orphan-win.json"))
    if set(local) != {"origin", "windows"} or local["origin"]["os"] != "windows" or (
            local["origin"]["binary_sha256"] != local["windows"]["binary_sha256"]):
        raise ValueError("local orphan provenance")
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
    pages = page_trial()
    from checks.join_report import verify as verify_join
    from checks.donor_comparison import verify as verify_donors
    from checks.offset_report import verify as verify_offsets
    from checks.anchor_report import verify as verify_anchors
    from checks.bridge_report import verify as verify_bridge
    from checks import release_design, release_report
    from checks.page_gap import verify as verify_views
    from checks.shared_page_archive import summary, verify as verify_page_hosts
    from checks.offset_archive import verify as verify_offset_hosts
    join = verify_join(read("join-win.json"))
    shifted = verify_offsets(read("offset-win.json"))
    anchors = verify_anchors(read("anchor-win.json"))
    bridge = verify_bridge(read("bridge-win.json"))
    from checks.end_report import compare_controls, verify as verify_end
    from checks.fine_demo import expected
    archive = read("end-win.json")
    end = verify_end(archive)
    controls = verify_page_hosts(read("hosted-page.json"))
    trial = expected(archive)
    if trial["outside"]["receipt"][0] != end["observed"] or end["baseline"] != 4 * 4096:
        raise ValueError("unexpected payload at the one-byte boundary")
    explorer = verify_views(
        Path("page-gap.html").read_text(encoding="utf-8"),
        Path("checks/page-placement.json").read_bytes().replace(b"\r\n", b"\n"),
        read("page-placement.json"), read("hosted-page.json"))
    if explorer["views"] != 6 * 3 * 2:
        raise ValueError("incomplete explorer case, sample and copy-order grid")
    from hashlib import sha256
    from checks.restart_checks import grid, verify
    guests = grid(read("restart-guest.json"))
    pilot = read("restart-pilot.json")
    pilot_counts = verify(pilot)
    if pilot["resume"]["blocks"].get("16") != sha256(b"").hexdigest():
        raise ValueError("empty pilot block missing")
    from checks.repair_replay import replay as repair_replay
    repairs = repair_replay(read("repair-win.json"))
    return dict(baseline=repairs["first"]["whole"], observed=repairs["first"]["repair"],
                checkpoint_repairs=repairs,
                guest_totals=dict(fresh=sum(row["fresh"] for row in guests.values()),
                                  resume=sum(row["resume"] for row in guests.values())),
                guest_restarts=guests, guest_pilot=pilot_counts, end_relative=end,
                fine_demo_file_bytes={k: v["receipt"][0] for k, v in trial.items()},
                verified_page_search=bridge, damaged_page_views=explorer,
                release_design=release_design.design(release_design.load()),
                release_input_bytes=release_design.SIZE,
                release_observed=release_report.replay(),
                release_views=release_report.verify_view(Path('release-pages.html').read_text(encoding='utf8')),
                page_search_linux=summary(controls),
                end_vs_archived_linux=compare_controls(archive, controls),
                independent_anchors=anchors, shifted_pages=shifted, joined_pages=join,
                shifted_hosts=verify_offset_hosts(read("offset-hosted.json")),
                joined_hosts=verify_donors(read("donor-hosted.json")), all_bytes=outputs,
                basis_return=dict(baseline=baseline, observed=observed),
                cdc_lab=compare_lab(outputs),
                desktop=desktop_identity(read("identity-win.json")),
                compact=compact_recovery(),
                compact_hosted=hosted(read("compact-hosted.json")),
                compact_scale=scale(read("compact-scale.json")),
                orphan_windows=orphan(local["origin"], {"windows": local["windows"]}),
                orphan_reference=fixed,
                orphan_hosted=matrix,
                page_recovery=pages,
                paired_blocks=paired(),
                field=field_control(read("field-win.json")),
                salvage=check_salvage(read("salvage-win.json"), read("salvage-move-win.json")))


if __name__ == "__main__":
    print(json.dumps(replay(), sort_keys=True))
