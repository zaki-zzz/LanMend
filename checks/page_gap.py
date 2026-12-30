"""Reconstruct the page diagram and all displayed bytes from two jobs."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import bridge_report, placement_report, shared_page_archive
    from orphan_replay import read, same
else:
    from . import bridge_report, placement_report, shared_page_archive
    from .orphan_replay import read, same


ROOT = Path(__file__).resolve().parent
RECEIPT = "791aa0c1c4ca42ecc3474f76cacc0604429044033c9b9e7dbdbbfa79f3189f71"
ARCHIVE = "21ea2eb66fd65ae2d8a981f26241e762778f0ec5d31a91a13d6aa08e4634869e"


def table(placement, hosted):
    measurements = shared_page_archive.verify(hosted)
    placement_report.verify(placement)
    rows = {}
    for n in placement_report.TARGETS:
        cases = bridge_report.target(n)["cases"]
        for order in ("ab", "ba"):
            for pattern, pages in placement_report.PATTERNS.items():
                key = f"{n}-{pattern}-{order}"
                trial = placement["cases"][key]
                cli = trial["cli"]
                z4, z1 = (trial["zsync"][k] for k in ("4096", "1024"))
                if pattern == "run":
                    old = f"{n}-65536-plain-{order}"
                    same(trial["donors"], hosted["controls"]["cases"][old]["donors"], "repeat inputs")
                    same(cli, cases[1][order][1], "repeat CLI")
                    same([cli[0], z4["payload"], z4["control"]], measurements[old][:3], "repeat counters")
                mask = "".join("B" if i in pages else "A" for i in range(8))
                rows[key] = [65536, mask, 0, cli[0], cli[3], z4["payload"],
                             z4["control"], z1["payload"], z1["control"]]
            for label, idx in (("edge", 2), ("beyond", 3), ("shared", 4)):
                case = cases[idx]
                prefix, kind = case["prefix"], case["kind"]
                file_bytes, payload, control = measurements[f"{n}-{prefix}-{kind}-{order}"][:3]
                mask = "BBBXAAAA" if label == "shared" else "BBBBAAAA"
                rows[f"{n}-{label}-{order}"] = [
                    prefix, mask, 4 if label == "beyond" else 0, file_bytes,
                    case[order][1][3], payload, control, None, None]
    for row in rows.values():
        same(4096 * (row[1].count("X") + row[2]), row[3], "diagram vs received bytes")
    return rows


def verify(html, raw, placement, hosted, archive=None):
    if sha256(raw).hexdigest() != RECEIPT:
        raise ValueError("placement digest")
    same(json.loads(raw), placement, "placement source")
    if archive is not None:
        if sha256(archive.read_bytes()).hexdigest() != ARCHIVE:
            raise ValueError("archive digest")
        with ZipFile(archive) as z:
            same(z.namelist(), ["placement.json"], "placement member")
            if z.read("placement.json") != raw:
                raise ValueError("original placement bytes")
    results = table(placement, hosted)
    payload, = re.findall(r'<script id="measurements" type="application/json">([^<]+)</script>', html)
    same(json.loads(payload), results, "embedded measurements")
    return dict(views=len(results), placement=placement_report.verify(placement))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="optional original placement-linux ZIP")
    receipt = ROOT / "page-placement.json"
    result = verify((ROOT.parent / "page-gap.html").read_text(encoding="utf-8"),
                    receipt.read_bytes().replace(b"\r\n", b"\n"), read(receipt),
                    read(ROOT / "hosted-page.json"), parser.parse_args().archive)
    print("Verified", result["views"], "views. CLI bytes / zsync HTTP bytes across six cases")
    for pattern, blocks in result["placement"]["by_pattern"].items():
        for block, stats in blocks.items():
            print(pattern, block, stats["cli_bytes"], stats["http_bytes"])
