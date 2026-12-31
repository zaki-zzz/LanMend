"""Archive prefix and damage-placement contract."""
from collections import Counter
from hashlib import sha256
from itertools import combinations
from pathlib import Path
import json
import re

PAGE = 4096
SIZE = 4 << 20
PART = 1 << 20
HEADER = b"X" * 65536
ASSETS = {
    "linux": ("LanMend-linux-amd64.tar.gz", "59ff776740462541d03f7921ca20dd63d84f6bee0fc47c708ee5881fb1bef14f"),
    "macos": ("LanMend-macos-arm64.tar.gz", "25174de370818d26cad5f257dd59bf995baf0c1a23cd7bcb2cf80d5d119a1829"),
    "windows": ("LanMend-windows-amd64.zip", "8b595767fb3ada148ad1ec83e23c7bade79660bf8f46073fcc34438c44321c46"),
}
PATTERNS = tuple("".join(p) for p in combinations("01234567", 4))
HERE = Path(__file__).resolve().parent


def digest(data):
    return sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def source(root, platform):
    name, expected = ASSETS[platform]
    raw = (root / name).read_bytes()
    require(len(raw) >= SIZE and digest(raw) == expected, f"archive mismatch for {platform}")
    return raw[:SIZE]


def copies(raw, pattern):
    require(len(raw) == SIZE and pattern in PATTERNS, "bad placement")
    a, b = bytearray(raw), bytearray(HEADER + raw[:PART])
    for p in range(8):
        byte = p * PAGE + 17
        if str(p) in pattern:
            a[byte] ^= 1
        else:
            b[len(HEADER) + byte] ^= 1
    return dict(a=a, b=b)


def isolated(pattern):
    """Page eight extends either run on the right."""
    require(pattern in PATTERNS, "bad mask")
    owner = ["b" if str(i) in pattern else "a" for i in range(8)]
    return [i for i in range(7) if (i == 0 or owner[i] != owner[i-1]) and owner[i] != owner[i+1]]


def make_fixture(root, platform):
    raw = source(root, platform)
    donors = {}
    for pattern in PATTERNS:
        pair = copies(raw, pattern)
        donors[pattern] = [digest(pair[k]) for k in "ab"]
    return dict(archive=ASSETS[platform][1], source=digest(raw), donors=donors)


def design(fixtures):
    require(set(fixtures) == set(ASSETS), "wrong archives")
    hashes = set()
    for platform, entry in fixtures.items():
        require(set(entry) == {"archive", "source", "donors"} and
                entry["archive"] == ASSETS[platform][1], "wrong archive digest")
        hashes.add(entry["source"])
        require(set(entry["donors"]) == set(PATTERNS), "missing placement")
        for pair in entry["donors"].values():
            require(type(pair) is list and len(pair) == 2, "expected two donors")
            hashes.update(pair)
    require(len(hashes) == len(ASSETS) * (1 + 2 * len(PATTERNS)) and
            all(isinstance(h, str) and re.fullmatch("[0-9a-f]{64}", h) for h in hashes),
            "missing, repeated or invalid hash")
    counts = Counter(len(isolated(p)) for p in PATTERNS)
    return dict(archives=len(fixtures), placements=len(PATTERNS), orders=2,
                distinct_slices_and_copies=len(hashes),
                predicted_missing_page_histogram={str(i): counts[i] for i in range(8)})


def load():
    return json.loads((HERE / "release-fixtures.json").read_bytes())


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", type=Path, help="regenerate prefix and donor digests")
    args = parser.parse_args()
    fixtures = load()
    print(json.dumps(design(fixtures), sort_keys=True))
    if args.archives:
        require(fixtures == {k: make_fixture(args.archives, k) for k in ASSETS}, "fixture drift")
        print("All archive and copy digests match.")
