"""Check the three hosted CLI trials and all Linux comparisons offline."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from bridge_controls import check
    from bridge_report import read, require, same, target, TARGETS, verify as verify_cli
else:
    from .bridge_controls import check
    from .bridge_report import read, require, same, target, TARGETS, verify as verify_cli


# Pins job, revision, artifact IDs, binary digests and both file digests.
METADATA = "246a4008370f6506f561830c94528079a80dd3fa64bae0ead922dc8fdd974439"


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def verify(data, archives=None):
    meta = {k: data[k] for k in ("revision", "run", "hosts")}
    same(sorted(meta["hosts"]), ["Linux", "Windows", "macOS"], "host list")
    require(sha256(encoded(meta)).hexdigest() == METADATA, "host provenance")
    targets = [target(n) for n in TARGETS]
    for name, host in meta["hosts"].items():
        cli = dict(schema=1, builds=host["builds"], targets=targets)
        verify_cli(cli)
        files = {"bridge.json": encoded(cli)}
        if name == "Linux":
            rows = check(cli, data["controls"])
            files["bridge-linux.json"] = encoded(data["controls"])
        same({k: sha256(v).hexdigest() for k, v in files.items()}, host["files"], "receipt digest")
        if archives is not None:
            path = archives / (name + ".zip")
            require(sha256(path.read_bytes()).hexdigest() == host["archive_sha256"], "archive digest")
            with ZipFile(path) as z:
                for filename, content in files.items():
                    require(z.namelist().count(filename) == 1 and z.read(filename) == content,
                            "archive content")
    return rows


def summary(rows):
    """File payload comparisons. Column 2 is zsync control overhead."""
    require(len(rows) == 36, "incomplete comparisons")
    counts = {}
    for i, name in ((1, "zsync"), (3, "rsync_default"), (4, "rsync_1024"), (5, "rsync_4096")):
        delta = [v[0] - v[i] for v in rows.values()]
        counts[name] = dict(fewer=sum(d < 0 for d in delta), tied=delta.count(0),
                            more=sum(d > 0 for d in delta))
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", type=Path, help="directory containing Linux.zip, Windows.zip, macOS.zip")
    parser.add_argument("--rows", action="store_true", help="print all paired conditions")
    args = parser.parse_args()
    data = read(Path(__file__).with_name("hosted-page.json"))
    table = verify(data, args.archives)
    if args.rows:
        print("Case | CLI | zsync HTTP | control | rsync default / 1 KiB / 4 KiB")
        for case, values in table.items():
            print(case, *values)
    print("CLI file bytes relative to Linux controls | fewer | tied | more")
    for label, row in summary(table).items():
        print(label, row["fewer"], row["tied"], row["more"])
    print("Three hosted repeats of the same 36 conditions. File bytes exclude protocol overhead.")
