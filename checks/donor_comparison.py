"""Check the fixed 4 MiB two-donor receipts without installing either CLI."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
import zipfile

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from join_report import SIZE, PAGE, expected, fixture, require
    from orphan_replay import read, same
else:
    from .join_report import SIZE, PAGE, expected, fixture, require
    from .orphan_replay import read, same

REPORT = Path(__file__).with_name("donor-hosted.json")
RUN = 52492167614
REVISION = "8556500c90814084b6fb3039a8243d9024492d63"
# From Actions artifact metadata and binary hashes in the three archives.
HOSTS = {
    "darwin": {
        "id": 18131698621,
        "old": "1b4cdf9449964b7d5a9943174c46b93177dcd6f0771757c14a04a0cc2b90b0a9",
        "page_binary": "9d44b534c29ac524e66ad8b41367776a6b0a3e362ff28123703efbc4cd653c99",
        "zip_sha256": "60d2e38e8102b4cd6897e97709a284c1581c20fc9fff3f3248986c169a02d01d"
    },
    "linux": {
        "id": 18133665181,
        "old": "b152624ff1635f84b0a3fdf6a9242d75fb6dbd01c56e0dcf4ac7442ad98c1dfa",
        "page_binary": "55b8258a6d570ea7a4af796eb4f9750b43bb7ef254d4a81c1fed39ace3dc1dae",
        "zip_sha256": "5985cb6aa5cf3d9234bc28e18ecf9d08f67f624e74b0477229f45adeccdf8e98"
    },
    "windows": {
        "id": 18132478565,
        "old": "c7dc2ffaad8019874e05ae57de2cfaf173545e8a066a9061580c7a0b63fd541f",
        "page_binary": "60a60bc7fe89ede00c4281eb121dc24edb1ee04631b01a87b2c865c1179c7926",
        "zip_sha256": "c38ed3400724a0d89abfc1713713633ce337ad0d84544c9ce9159b6a30477eda"
    }
}


def encoded(obj):
    return (json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def check_archive(path, fingerprint, receipts):
    require(sha256(path.read_bytes()).hexdigest() == fingerprint, "artifact digest")
    with zipfile.ZipFile(path) as archive:
        for name, raw in receipts.items():
            require(archive.namelist().count(name) == 1 and archive.read(name) == raw, name)


def verify(data, archives=None):
    same(sorted(data), sorted(["revision", "run", "hosts", "rsync", "rsync_sha256",
                               "zsync", "zsync_sha256"]), "archive fields")
    same([data["revision"], data["run"]], [REVISION, RUN], "origin")
    same(sorted(data["hosts"]), sorted(HOSTS), "platforms")
    target, copies, maps = fixture()
    rsync = dict(os="linux", size=SIZE, source_sha256=target, version="3.2.7",
                 schema="lanmend-join-rsync/1", cases={})
    zsync = dict(schema=1, version="0.6.2-5build1", source_sha256=target, page=PAGE, cases={})
    table = {}
    for damage, second in sorted(copies.items()):
        first = copies["identical"]
        needed = PAGE * len(first[1] & second[1])
        # Measured literals. Each basis has four changed bytes spaced 4096
        # bytes apart. This checks one observation, not rsync's algorithm.
        blocks = {"default": 8192, "1024": 4096, "4096": 16384}
        for direction, pair in (("ab", (first, second)), ("ba", (second, first))):
            key = damage + "_" + direction
            donors = [p[0] for p in pair]
            rsync["cases"][key] = dict(donors=donors, after=donors, runs={
                b: dict(literal=n, matched=SIZE-n, output_sha256=target) for b, n in blocks.items()})
            zsync["cases"][key] = dict(donors=donors, after=donors, output_sha256=target,
                                       control=6354, payload=needed, requests=int(needed > 0))
        table[damage] = dict(old=PAGE*len(first[1]), joined=needed, zsync=needed, rsync=blocks)

    controls = {}
    for name, trial in (("rsync", rsync), ("zsync", zsync)):
        same(data[name], trial, name + " receipt")
        raw = encoded(data[name])
        require(data[name+"_sha256"] == sha256(raw).hexdigest(), name + " digest")
        controls["join-"+name+".json"] = raw
    for host, origin in HOSTS.items():
        raw = encoded(expected(origin["old"], origin["page_binary"]))
        same(data["hosts"][host], dict(**origin, joined_sha256=sha256(raw).hexdigest()),
             host + " receipt")
        if archives is not None:
            names = {"joined.json": raw}
            if host == "linux":
                names.update(controls)
            check_archive(archives / host / "origin.zip", origin["zip_sha256"], names)
    return dict(hosts=sorted(HOSTS), map_per_scan=maps, local_zsync_control=6354, payload=table)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", type=Path, help="Also verify saved <os>/origin.zip files")
    report = verify(read(REPORT), parser.parse_args().archives)
    print("File bytes on one 4 MiB input, both orders | CLI on", *report["hosts"])
    print("damage           old   joined   zsync   rsync(default / 1024 / 4096)")
    for title, row in report["payload"].items():
        print(f"{title:14} {row['old']:5} {row['joined']:8} {row['zsync']:7}",
              "  ", " / ".join(str(row["rsync"][k]) for k in ("default", "1024", "4096")))
    print("Map per scan", report["map_per_scan"], "| local zsync control", report["local_zsync_control"])
    print("Offline receipt check. Linux controls. No traffic totals or timing.")


if __name__ == "__main__":
    main()
