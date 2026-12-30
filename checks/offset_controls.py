"""Compare Linux content counts on exactly the shifted CLI inputs."""
import argparse
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from offset_report import PAGE, SIZE, read, require, same, verify
else:
    from .offset_report import PAGE, SIZE, read, require, same, verify


def check(cli, rsync, zsync):
    verify(cli)
    source = cli["source_sha256"]
    cases = {k.removeprefix("shifted_"): v for k, v in cli["new"]["cases"].items()
             if k.startswith("shifted_")}
    for tool, schema in ((rsync, "lanmend-offset-rsync/1"), (zsync, "lanmend-offset-zsync/1")):
        require(tool["schema"] == schema and tool["source_sha256"] == source, "wrong input")
        require(isinstance(tool["version"], str) and tool["version"].strip(), "missing version")
        same(sorted(tool["cases"]), sorted(cases), "case coverage")
        for key, reference in cases.items():
            for name in ("donors", "after"):
                same(tool["cases"][key][name], reference["donors"], "different inputs or order")
    same([rsync["os"], rsync["size"], zsync["page"]], ["linux", SIZE, PAGE], "configuration")
    table = {}
    for key, reference in sorted(cases.items()):
        runs = rsync["cases"][key]["runs"]
        same(sorted(runs), ["1024", "4096", "default"], "block settings")
        for entry in runs.values():
            n = entry["literal"]
            require(type(n) is int and 0 <= n <= SIZE, "literal count")
            same(entry, dict(literal=n, matched=SIZE-n, output_sha256=source), "rsync accounting")
        z = zsync["cases"][key]
        require(z["output_sha256"] == source, "zsync output")
        require(all(type(z[f]) is int and z[f] >= 0 for f in ("payload", "control", "requests")),
                "zsync counters")
        require(z["control"] > 0 and (z["payload"] > 0) == (z["requests"] > 0), "zsync HTTP")
        table[key] = [reference["actual"]["Received"], z["payload"], z["control"],
                      *[runs[k]["literal"] for k in ("default", "1024", "4096")]]
    return table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cli", "rsync", "zsync"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    rows = check(read(args.cli), read(args.rsync), read(args.zsync))
    print("Bytes | CLI | zsync HTTP | control | rsync default / 1 KiB / 4 KiB")
    for name, row in rows.items():
        print(name, *row)
