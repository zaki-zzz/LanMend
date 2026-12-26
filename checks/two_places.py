"""Exercise an overlapping pair of real beta 5 checkpoints on loopback.

Run python checks/two_places.py BETA5_EXECUTABLE NEW_EXECUTABLE
Add --volumes DIR_A DIR_B to test two different volumes with both
overlapping and complementary blocks. Each directory must already exist.
The upper range in the second checkpoint is a constructed test fixture.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import platform
import subprocess as sp
import sys
from tempfile import TemporaryDirectory

from loopback_meter import measure
from scatter import BLOCK, send
from version_boundary import EXPECTED, HALF, digest, flip, require


def run(root, old, new, other=None, complete=False):
    env = dict(os.environ, HOME=str(root), APPDATA=str(root), XDG_CONFIG_HOME=str(root))
    sp.run([sys.executable, Path(__file__).resolve().parents[1]/"make_sample.py"],
           cwd=root, env=env, stdout=sp.DEVNULL, check=True, timeout=60)
    source = root/"sample-256MiB.bin"
    require(digest(source) == EXPECTED, "sample")
    a, b = root/"A"/"原件.bin", (other or root)/"B"/"Copy.bin"
    if other is not None:
        require(root.stat().st_dev != other.stat().st_dev, "choose directories on different volumes")
    invites = set()
    for dest in (a, b):
        dest.parent.mkdir()
        result = send(old, root, "trial-pause", destination=dest, invitations=invites)
        require(result == {"state":"paused", "bytes":HALF}, "pause")

    def cache(dest):
        dirs = list(dest.parent.glob(".relay-*"))
        require(len(dirs) == 1 and dirs[0].is_dir() and not dirs[0].is_symlink(), "directory")
        require({p.name for p in dirs[0].iterdir()} == {str(i) for i in range(32)}, "blocks")
        return dirs[0]

    left, right = cache(a), cache(b)
    # Only adjust files inside this test's temporary workspace. Leave both
    # registry records in place. A damaged overlap has a good peer in B.
    with source.open("rb") as f:
        for i in range(32 if complete else 24):
            (right/str(i)).unlink()
        f.seek(32*BLOCK)
        for i in range(32, 64 if complete else 56):
            with (right/str(i)).open("xb") as out:
                out.write(f.read(BLOCK))
    if not complete:
        flip(left/"27", 128)

    def snapshot(folder):
        return {p.name:(digest(p), p.stat().st_mtime_ns, p.stat().st_nlink)
                for p in folder.iterdir()}

    original, second = snapshot(left), snapshot(right)
    if not complete:
        require(original["27"][0] != second["27"][0], "damage")
    readings = {}
    missing = 0 if complete else 8*BLOCK
    expected = dict(Sum=EXPECTED, Reused=64*BLOCK - missing, Received=missing)
    steps = [("plan", ["plan-from", a, b])]
    if missing:
        steps.append(("refuse", ["resume-from", a, b, "31"]))
    steps.append(("resume", ["resume-from", a, b, str(missing >> 20)]))
    for name, cmd in steps:
        counts = readings[name] = {}
        with sp.Popen([old, "send", source, "127.0.0.1"], cwd=root, env=env,
                      stdout=sp.PIPE, stderr=sp.DEVNULL) as sender:
            try:
                with ThreadPoolExecutor(1) as pool:
                    task = pool.submit(sender.stdout.readline)
                    try:
                        code = task.result(timeout=45)
                    except TimeoutError:
                        sender.kill()
                        raise
                require(code.count(b"#") == 2, "invitation")
                with measure(code, counts) as invitation:
                    attempt = sp.run([new, *cmd], cwd=root, input=invitation, env=env,
                                     capture_output=True, timeout=120)
            finally:
                if sender.poll() is None:
                    sender.kill()
                sender.wait(timeout=10)
        payload = missing if name == "resume" else 0
        require(payload < counts["down"] < payload + (1 << 20), "downstream "+name)
        if name == "refuse":
            require(attempt.returncode != 0 and b"payload limit" in attempt.stderr, "cap")
        else:
            require(attempt.returncode == 0 and json.loads(attempt.stdout) == expected, name)
        require(not a.exists() and snapshot(left) == original, "original checkpoint changed")
        if name != "resume":
            require(not b.exists() and snapshot(right) == second, "second checkpoint changed")
    require(digest(b) == EXPECTED, "final digest")
    return dict(platform=platform.system(), machine=platform.machine(), prior=digest(old),
                receiver=digest(new), checksum=digest(b), receipt=json.loads(attempt.stdout),
                block_bytes=BLOCK, a_indices=[0,31], b_indices=[32,63] if complete else [24,55],
                damaged_a=None if complete else 27,
                loopback_tcp_bytes=readings)


def across(dirs, old, new, complete):
    with TemporaryDirectory(dir=dirs[0]) as first, TemporaryDirectory(dir=dirs[1]) as second:
        return run(Path(first).resolve(), old, new, Path(second).resolve(), complete)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("old", type=Path)
    parser.add_argument("new", type=Path)
    parser.add_argument("--volumes", nargs=2, type=Path, metavar=("DIR_A", "DIR_B"))
    args = parser.parse_args()
    old, new = args.old.resolve(strict=True), args.new.resolve(strict=True)
    if args.volumes:
        result = dict(different_volumes=True, overlap=across(args.volumes, old, new, False),
                      complementary=across(args.volumes, old, new, True))
    else:
        with TemporaryDirectory() as tmp:
            result = run(Path(tmp).resolve(), old, new)
    print(json.dumps(result, sort_keys=True, indent=2))
