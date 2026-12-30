"""Recover the 37-byte control table and verify hosted receipt hashes."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from offset_controls import check
    from offset_report import expected, read, require, same
else:
    from .offset_controls import check
    from .offset_report import expected, read, require, same


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def verify(data, archives=None):
    same([data["run"], data["revision"]], [52830954130, "094ba8a93183cdb30ff200a5d7708e6f6ec4210d"],
         "run or revision")
    same(sorted(data["hosts"]), ["Linux", "Windows", "macOS"], "host names")
    for name, host in data["hosts"].items():
        report = expected(*host["builds"])
        files = {"offsets.json": encoded(report)}
        if name == "Linux":
            table = check(report, data["rsync"], data["zsync"])
            for tool in ("rsync", "zsync"):
                files["offset-"+tool+".json"] = encoded(data[tool])
        same({k: sha256(v).hexdigest() for k, v in files.items()}, host["files"], "receipt digest")
        if archives is not None:
            path = archives / (name + ".zip")
            require(sha256(path.read_bytes()).hexdigest() == host["archive_sha256"], "archive digest")
            with ZipFile(path) as z:
                for k, raw in files.items():
                    require(z.namelist().count(k) == 1 and z.read(k) == raw, "receipt contents")
    return table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", type=Path, help="directory with Linux.zip, Windows.zip and macOS.zip")
    table = verify(read(Path(__file__).with_name("offset-hosted.json")), parser.parse_args().archives)
    print("Bytes | CLI | zsync HTTP | control | rsync default / 1 KiB / 4 KiB")
    for case, row in table.items():
        print(case, *row)
    print("Offline receipt check. Linux controls and three hosted CLI trials.")
