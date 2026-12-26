"""Recompute both offline handoffs using only Python and synthetic bytes."""
from hashlib import sha256
import json
from pathlib import Path
import sys

B = 4 * 1024 * 1024


def digest(data):
    return sha256(data).hexdigest()


def wire(value):
    return json.dumps(value, separators=(",", ":")).encode("ascii")


def reference():
    # Repeat 251-byte periods instead of reading the web demo or running its JS.
    def block(k, n):
        seq = bytes((17 * ((j + k * B) % 251) + 41 * k + 11) % 256 for j in range(251))
        return (seq * ((n + 250) // 251))[:n]

    # Match (17 * (global index % 251)) % 256 exactly.
    parts = [block(i, n) for i, n in enumerate([B, B, B, 117])]
    original = b"".join(parts)
    manifest = dict(Size=len(original), Sum=digest(original), Blocks=list(map(digest, parts)))
    full = dict(Size=len(original), Sum=digest(original), Indices=[1])
    baseline = len(wire(manifest)) + len(wire(full)) + B
    out = dict(size=len(original), sha256=manifest["Sum"], manifest_bytes=len(wire(manifest)),
               full_request_bytes=len(wire(full)), full_transfer_bytes=baseline)
    for case in ("separate", "shared"):
        a, b = bytearray(parts[1]), bytearray(parts[1])
        a[17] ^= 1
        b[-23] ^= 1
        if case == "shared":
            a[444] ^= 1
            b[444] ^= 1
        assert digest(a) != manifest["Blocks"][1] and digest(b) != manifest["Blocks"][1]
        offsets = [i for i, (x, y) in enumerate(zip(a, b)) if x != y]
        assert offsets == [17, B - 23]
        retained, donor = a.copy(), bytearray(parts[1])
        for i in offsets:
            retained[i] = donor[i] = 0
        entry = dict(Block=1, Runs=[[i, 1] for i in offsets], Kept=digest(retained))
        request = dict(**full, Spots=[entry])
        if entry["Kept"] == digest(donor):
            patch = bytes(parts[1][i] for i in offsets)
            for offset, value in zip(offsets, patch):
                a[offset] = value
        else:
            patch = parts[1]
            a[:] = patch
        result = b"".join([parts[0], a, *parts[2:]])
        assert result == original
        transferred = len(wire(manifest)) + len(wire(request)) + len(patch)
        out[case] = dict(request=request, request_bytes=len(wire(request)), patch_bytes=len(patch),
                         patch_sha256=digest(patch), total_bytes=transferred,
                         saved_bytes=baseline-transferred, recovered_sha256=digest(result))
    return out


if __name__ == "__main__":
    path = Path(__file__).with_suffix(".json")
    data = (json.dumps(reference(), indent=2) + "\n").encode("ascii")
    if sys.argv[1:] == ["--check"]:
        if path.read_bytes() != data:
            raise SystemExit("Mismatch in repair-spots.json")
        print("Python confirmed both repairs and all message lengths.")
    elif len(sys.argv) == 1:
        path.write_bytes(data)
    else:
        raise SystemExit(__doc__)
