"""Replay the page-recovery matrix and a file-literal alignment model."""
from math import isqrt
from pathlib import Path
import json
import sys

if __package__:
    from . import page_report as pages, orphan_replay as ref
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import page_report as pages
    import orphan_replay as ref


RUN = 52475147301
REVISION = "7d5a331e7d72a6f5427b3f977ee05228a0cb66ae"
HERE = Path(__file__).resolve().parent


def estimate(reordered, block):
    """Count basis blocks wholly in an unchanged run, clipping damaged byte zero."""
    cuts = (1, ref.BLOCK, 2*ref.BLOCK, 3*ref.BLOCK, 8*ref.BLOCK) if reordered else (1, 8*ref.BLOCK)
    matched = sum((b//block - (a+block-1)//block)*block for a, b in zip(cuts, cuts[1:]))
    return ref.SIZE - matched


def charge(n, page, scans, offsets):
    """Page-map bytes plus damaged page contents. No transport or CPU model."""
    if min(n, page, scans) < 1 or not offsets or any(x < 0 or x >= n for x in offsets):
        raise ValueError("invalid model input")
    maps = scans * 32 * ((n + page - 1)//page)
    return maps + sum(min(page, n - j*page) for j in {i//page for i in offsets})


def verify(data):
    ref.need(set(data) == {"run", "revision", "archives", "pages", "fixed", "rsync"}
             and type(data["run"]) is int and data["run"] == RUN
             and data["revision"] == REVISION, "page trial identity")
    hosts = set(ref.HOSTS)
    ref.need(all(set(data[k]) == hosts for k in ("archives", "pages", "fixed")), "page trial OS")
    ref.need(all(len({a[k] for a in data["archives"].values()}) == len(hosts)
                 for k in ("id", "sha256")), "repeated artifact")
    expected = pages.report()
    control = ref.read(HERE / "orphan-reference.json")
    base = ref.reference(control)
    for host in ref.HOSTS:
        a = data["archives"][host]
        ref.need(set(a) == {"id", "sha256"} and type(a["id"]) is int and a["id"] > 0
                 and ref.digest(a["sha256"]), "page artifact")
        row, old = data["pages"][host], data["fixed"][host]
        ref.same(pages.verify(row, host), expected, "different page measurements")
        ref.need(set(old) == {"receiver", "swapped"}, "incomplete earlier trial")
        ref.receiver(old["receiver"], host, control["origin"]["donor_sha256"], base)
        ref.need(row["binary_sha256"] == old["receiver"]["binary_sha256"], "different build")
        moved = row["cases"]["swapped"]
        ref.same(old["swapped"], dict(plan=moved["ordinary"]["plan"],
                 actual=moved["ordinary"]["actual"], output_sha256=ref.SOURCE,
                 donor_sha256=moved["donor_sha256"], aligned_miss=2*ref.BLOCK), "swap control")
    rsync = data["rsync"]
    sizes = {"default": isqrt(ref.SIZE)//8*8, "4096": 4096, "1024": 1024}
    table = {}
    rebuilt = {}
    for case in ("fixed", "swapped"):
        sha = data["pages"]["linux"]["cases"][case]["donor_sha256"]
        arms = {}
        table[case] = {}
        for name, block in sizes.items():
            value = rsync["cases"][case]["runs"][name]["literal"]
            ref.need(type(value) is int and 0 <= value <= ref.SIZE, "invalid literal count")
            arms[name] = dict(literal=value, matched=ref.SIZE-value, after_sha256=sha,
                              output_sha256=ref.SOURCE)
            predicted = estimate(case == "swapped", block)
            table[case][name] = dict(measured=value, predicted=predicted, residual=value-predicted)
        rebuilt[case] = dict(runs=arms, donor_sha256=sha)
    ref.same(rsync, dict(schema="lanmend-page-rsync/1", os="linux", version="3.2.7",
             cases=rebuilt, source_sha256=ref.SOURCE,
             reference_match=table["fixed"]["default"]["measured"] == base["rsync_literal"]),
             "rsync controls")
    n = expected["damaged_chunk"]
    model = {str(2**i): charge(n, 2**i, 2, [0]) for i in range(9, 17)}
    ref.same(model["4096"], expected["damaged_page"] + 2*expected["extra_map_per_scan"],
             "two-scan model")
    return dict(hosts=sorted(hosts), rsync=table, model=model)


def report():
    return verify(ref.read(HERE / "refinement-hosted.json"))


if __name__ == "__main__":
    info = report()
    print("Hosted OSes:", ", ".join(info["hosts"]))
    print("File literals | donor / rsync option / predicted / measured / residual")
    for case, variants in info["rsync"].items():
        for name, r in variants.items():
            print(case, name, r["predicted"], r["measured"], r["residual"])
    print("Model, damaged chunk only, two page-map scans:", json.dumps(info["model"]))
    print("Only 4096-byte pages were implemented and measured.")
