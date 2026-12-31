"""Audit the recorded release-prefix ranges, without running the transfer tools."""
from collections import Counter
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import release_design as d
    from orphan_replay import read, same, unique
else:
    from . import release_design as d
    from .orphan_replay import read, same, unique

RECORDS = d.HERE / "release-pages"
RUN = 52893322845
REVISION = "4a84c24515dfc639b8fae1c2d70da898da2ab6f7"
KEYS = {p + "-" + order for p in d.PATTERNS for order in ("ab", "ba")}


def number(x, lo=0, hi=d.SIZE):
    d.require(type(x) is int and lo <= x <= hi, "invalid counter")
    return x


def check_http(entry, block, target):
    fields = {"block", "hash_lengths", "control", "payload", "ranges", "requests", "output_sha256"}
    d.require(set(entry) == fields and entry["output_sha256"] == target, "bad HTTP result")
    d.require(number(entry["block"]) == block and entry["hash_lengths"] == "2,2,4", "changed block settings")
    number(entry["control"], 1)
    ranges = entry["ranges"]
    d.require(type(ranges) is list, "missing ranges")
    requests = number(entry["requests"], 0, len(ranges))
    d.require(bool(requests) == bool(ranges), "missing GET")
    total = 0
    blocks = []
    for start, end in ranges:
        number(start)
        number(end, start + 1)
        d.require(start % block == end % block == 0, "partial block")
        total += end - start
        blocks.extend(range(start // block, end // block))
    same(entry["payload"], total, "HTTP counter and intervals disagree")
    return sorted(blocks)


def check_row(row, fixture, key):
    pattern, order = key.split("-")
    pair = fixture["donors"][pattern]
    same(row["donors"], pair if order == "ab" else pair[::-1], "donor order")
    file_bytes, first, second, maps, refusal, output = row["cli"]
    d.require(number(file_bytes) + number(first) + number(second) == d.SIZE, "file accounting")
    small = first if order == "ba" else second
    d.require(small <= d.PART + len(d.HEADER), "impossible credit for partial copy")
    number(maps, 1)
    same(refusal, file_bytes - 1 if file_bytes else None, "cap check")
    d.require(output == fixture["source"], "bad CLI output")
    pages = check_http(row["4096"], 4096, output)
    subblocks = check_http(row["1024"], 1024, output)
    return pages, subblocks


def summarize(platform, raw, fixture):
    same(raw["schema"], 1, "schema")
    d.require(raw["platform"] == platform and raw["archive"] == fixture["archive"] and
              raw["source"] == fixture["source"], "changed source")
    d.require(re.fullmatch(r"[a-f0-9]{64}", raw["build"]) and
              raw["zsync"] == "0.6.2-5build1", "unexpected tools")
    cases = raw["cases"]
    d.require(set(cases) == KEYS, "incomplete experiment")
    incorrect = []
    page_counts = Counter()
    for key, row in cases.items():
        pages, subblocks = check_row(row, fixture, key)
        if pages != d.isolated(key[:4]) or subblocks or row["cli"][0] != 0:
            incorrect.append(key)
        page_counts[str(len(pages))] += 1
    stats = {}
    for name in ("4096", "1024"):
        http = [r[name] for r in cases.values()]
        stats[name] = dict(file_bytes=sum(x["payload"] for x in http),
                           nonempty=sum(x["payload"] > 0 for x in http),
                           control_sizes=sorted({x["control"] for x in http}),
                           gets=sum(x["requests"] for x in http),
                           intervals=sum(len(x["ranges"]) for x in http))
    return dict(cases=len(cases), cli_file_bytes=sum(x["cli"][0] for x in cases.values()),
                map_sizes=sorted({x["cli"][3] for x in cases.values()}), zsync=stats,
                page_counts=dict(sorted(page_counts.items())), counterexamples=sorted(incorrect))


def reports(archives=None):
    manifest = read(RECORDS / "provenance.json")
    d.require(set(manifest) == set(d.ASSETS), "missing archive")
    for platform, ref in manifest.items():
        name = platform + ".json"
        data = (RECORDS / name).read_bytes().replace(b"\r\n", b"\n")
        d.require(ref["host"] == platform and ref["sha"] == REVISION and ref["run"] == RUN
                  and re.fullmatch("sha256:[0-9a-f]{64}", ref["digest"])
                  and ref["files"] == {name: d.digest(data)}, "artifact mismatch")
        if archives:
            path = archives / (platform + ".zip")
            d.require("sha256:" + d.digest(path.read_bytes()) == ref["digest"], "archive digest")
            with ZipFile(path) as z:
                d.require(z.namelist() == [name] and z.read(name) == data, "original entry")
        yield platform, json.loads(data, object_pairs_hook=unique)


def windows_repeat(cases):
    rows = (RECORDS / "windows-repeat.jsonl").read_bytes().splitlines()
    seen = set()
    differences = []
    for line in rows:
        row = json.loads(line, object_pairs_hook=unique)
        key = row["key"]
        d.require(key in KEYS and key not in seen, "bad Windows condition")
        seen.add(key)
        same(row["donors"], cases[key]["donors"], "Windows donors")
        d.require(row["build"] == "60fd684492907ca165f1271a61a0bac945ca7f8bd305e62a7467b1bbb1bf345a",
                  "Windows binary")
        if json.dumps(row["cli"]) != json.dumps(cases[key]["cli"]):
            differences.append(key)
    d.require(seen == KEYS, "incomplete Windows repeat")
    return dict(cases=len(seen), differences=sorted(differences))


def replay(archives=None):
    fixtures = d.load()
    d.design(fixtures)
    result = {}
    for platform, raw in reports(archives):
        result[platform] = summarize(platform, raw, fixtures[platform])
        if platform == "windows":
            result["windows_repeat"] = windows_repeat(raw["cases"])
    return result


def projection():
    data = {}
    for platform, raw in reports():
        records = data[platform] = {}
        for key, row in raw["cases"].items():
            file_bytes, first, second, maps = row["cli"][:4]
            a, b = (first, second) if key.endswith("-ab") else (second, first)
            four, one = row["4096"], row["1024"]
            records[key] = dict(cli=[file_bytes, maps, a, b],
                                four=[four["payload"], four["control"]],
                                one=[one["payload"], one["control"]], ranges=four["ranges"])
    return data


def verify_view(html):
    start = '<script id="rows" type="application/json">'
    raw = html.split(start)
    d.require(len(raw) == 2, "missing or duplicate projection")
    actual = json.loads(raw[1].split("</script>")[0], object_pairs_hook=unique)
    same(actual, projection(), "page differs from receipts")
    return sum(len(v) for v in actual.values())


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", type=Path, help="check the original three GitHub artifact ZIPs")
    parser.add_argument("--show", choices=sorted(KEYS), help="show one damage mask and input order")
    args = parser.parse_args()
    result = replay(args.archives)
    if args.show:
        print("Predicted 4 KiB pages", d.isolated(args.show[:4]))
        for platform, raw in reports():
            row = raw["cases"][args.show]
            print(platform, "CLI file bytes", row["cli"][0], "4 KiB ranges",
                  row["4096"]["ranges"], "1 KiB ranges", row["1024"]["ranges"])
    else:
        print(json.dumps(result, sort_keys=True, indent=2))
