"""Finish a real interrupted transfer with no sender, source or invitation.

Run python -B checks/finish_offline.py EXE. Only the initial trial uses loopback.
All files and settings live in the temporary directory.
"""
import json
import os
from pathlib import Path
import subprocess as sp
import sys
from tempfile import TemporaryDirectory

from scatter import BLOCK, EXPECTED, HALF, send
from version_boundary import digest, flip, require


def run(exe, root):
    env = dict(os.environ, HOME=str(root), APPDATA=str(root), XDG_CONFIG_HOME=str(root))
    sample = Path(__file__).resolve().parents[1] / "make_sample.py"
    sp.run([sys.executable, "-B", sample], cwd=root, env=env, check=True,
           stdout=sp.DEVNULL, timeout=60)
    src, dst, donor = root / "sample-256MiB.bin", root / "恢复 copy", root / "reverse.bin"
    require(src.stat().st_size == 2 * HALF and digest(src) == EXPECTED, "wrong sample")

    # send() kills and waits for its sender in finally, before returning.
    pause = send(exe, root, "trial-pause", destination=dst)
    require(pause == dict(state="paused", bytes=HALF), "trial did not pause halfway")
    chunks = list(root.glob(".relay-*/[0-9]*"))
    require(len(chunks) == HALF // BLOCK and not dst.exists(), "unexpected checkpoint")
    chunks.sort(key=lambda p: int(p.name))
    with src.open("rb") as original, donor.open("xb") as output:
        for i, chunk in enumerate(chunks):
            require(chunk.name == str(i) and chunk.read_bytes() == original.read(BLOCK),
                    "unexpected checkpoint contents")
        # This ordinary file contains the missing half in reverse block order.
        for index in reversed(range(HALF // BLOCK, 2 * HALF // BLOCK)):
            original.seek(index * BLOCK)
            output.write(original.read(BLOCK))
    src.unlink()
    require(donor.stat().st_size == HALF, "wrong donor size")
    donor_sum = digest(donor)
    saved = {p: digest(p) for p in chunks}

    def attempt(command, *files, missing=0, refuse=False):
        result = sp.run([exe, command, dst, *files], cwd=root, env=env, timeout=120,
                        stdin=sp.DEVNULL, capture_output=True)
        if refuse:
            require(result.returncode > 0, command + " should have refused")
            return
        require(result.returncode == 0, command + " failed")
        receipt = json.loads(result.stdout)
        expected = dict(Size=2 * HALF, Sum=EXPECTED, Cached=HALF, Donor=HALF - missing,
                        Missing=missing)
        require(all(receipt.get(k) == v for k, v in expected.items()), command + " receipt")
        if command == "check-offline":
            require(not dst.exists(), "preview created a destination")
        return expected

    alone = attempt("check-offline", missing=HALF)
    attempt("finish-offline", refuse=True)
    require(not dst.exists(), "incomplete checkpoint published")
    attempt("check-offline", donor)
    offset = 5 * BLOCK + 117
    flip(donor, offset)
    damaged = digest(donor)
    require(damaged != donor_sum, "damage not applied")
    partial = attempt("check-offline", donor, missing=BLOCK)
    attempt("finish-offline", donor, refuse=True)
    require(not dst.exists() and digest(donor) == damaged, "failed attempt changed files")
    flip(donor, offset)

    # Test refusal while all inputs are valid and the checkpoint still exists.
    with dst.open("xb") as f:
        f.write(b"keep this file")
    attempt("finish-offline", donor, refuse=True)
    require(dst.read_bytes() == b"keep this file", "existing destination overwritten")
    dst.unlink()
    require(all(digest(p) == h for p, h in saved.items()), "checkpoint changed")
    attempt("check-offline", donor)
    final = attempt("finish-offline", donor)
    require(dst.stat().st_size == 2 * HALF and digest(dst) == EXPECTED, "wrong output")
    require(donor.stat().st_size == HALF and digest(donor) == donor_sum, "donor changed")
    return dict(sender_stopped=True, original_removed=True, missing_alone=alone["Missing"],
                missing_after_flip=partial["Missing"], overwrite_refused=True,
                donor_preserved=True, verified=final)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Use python -B checks/finish_offline.py EXE")
    executable = Path(sys.argv[1]).resolve(strict=True)
    with TemporaryDirectory() as tmp:
        print(json.dumps(run(executable, Path(tmp).resolve()), separators=(",", ":")))
