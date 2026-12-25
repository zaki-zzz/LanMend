"""Use the published beta on loopback. The browser supplies an isolated test directory."""
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import urllib.request

from loopback_meter import measure
from scatter import send, BLOCK
from version_boundary import flip, EXPECTED, HALF, digest, install, require

TAG = "v0.1.0-beta.5"
PACKAGES = {
    "Windows": ("LanMend-windows-amd64.zip", "Relay.exe",
                "0c007ba6b8f6aef19332d696adcd937a0a96077d73ea263812d98132ed01426a"),
    "Linux": ("LanMend-linux-amd64.tar.gz", "relay",
              "5e97f0049f8b1362e72307d0328c5898e76310f0245290c9b4540da088641a51"),
    "Darwin": ("LanMend-macos-arm64.tar.gz", "Relay.app/Contents/MacOS/relay",
               "da5988106dcd8cc4e3145c48d80d324d1d987c5129060e14b9e4b3096a52031c")
}


def run(root, basename, local=None):
    require(re.fullmatch(r"run-[0-9a-f]{8}\.bin", basename), "trial name")
    require([f.name for f in root.iterdir()] == ["sample-256MiB.bin"], "expected new workspace")
    require(digest(root/"sample-256MiB.bin") == EXPECTED, "browser sample")
    system = platform.system()
    name, _, checksum = PACKAGES[system]
    if local:
        archive = Path(local).resolve() / name
    else:
        archive = root / name
        url = f"https://github.com/zaki-zzz/LanMend/releases/download/{TAG}/{name}"
        with urllib.request.urlopen(url, timeout=90) as src, archive.open("xb") as dst:
            dst.write(src.read(30 << 20))
    exe = install(archive, root, packages=PACKAGES)
    a, b = root/"接收 A", root/"接收 B"
    for folder in (a, b):
        folder.mkdir()
    original, moved, renamed = a/basename, b/basename, a/"other.bin"
    env = dict(os.environ, HOME=str(root), APPDATA=str(root), XDG_CONFIG_HOME=str(root))

    def history():
        out = subprocess.run([exe, "list"], cwd=root, env=env, capture_output=True, timeout=20)
        require(out.returncode == 0, "history call")
        records = [json.loads(line) for line in out.stdout.splitlines()]
        return {Path(row["path"]): (row["state"], row["bytes"], row["total"]) for row in records}

    invitations = set()
    streams = {}

    def call(label, op, dest, payload):
        counts = streams[label] = {}
        result = send(exe, root, op, destination=dest, invitations=invitations,
                      counter=lambda code: measure(code, counts))
        require(payload < counts["down"] < payload + (1 << 20), f"{label} TCP payload")
        require(0 < counts["up"] < 1 << 20, f"{label} reverse traffic")
        return result

    require(not history(), "unexpected history")
    paused = call("pause", "trial-pause", original.relative_to(root), HALF)
    require(paused == dict(bytes=HALF, state="paused"), "automatic pause")
    require(not original.exists(), "completed file appeared early")
    pending = ("paused", HALF, HALF*2)
    done = ("verified", HALF*2, HALF*2)
    require(history() == {original: pending}, "relative path in history")
    cached = sorted(a.glob(".relay-*/[0-9]*"))
    require(len(cached) == 32, "checkpoint count")
    before = {path: digest(path) for path in cached}
    receipts = {}
    expected = {original: pending}
    for label, dest, reuse in [("folder", moved, 0), ("name", renamed, 0),
                               ("original", original, HALF)]:
        result = call(label, "resume", dest, HALF*2-reuse)
        require(result["Sum"] == digest(dest) == EXPECTED, "output bytes")
        require((result["Reused"], result["Received"]) == (reuse, HALF*2-reuse), label)
        expected[dest] = done
        require(history() == expected, "history drift")
        if dest != original:
            require(not original.exists(), "original published early")
            require(all(digest(p) == h for p, h in before.items()), "checkpoint drift")
        receipts[label] = dict(reused=result["Reused"], received=result["Received"])
    require(all(digest(p) == EXPECTED for p in expected), "output changed on later resume")
    require(not any(x.samefile(y) for x in expected for y in expected if x != y),
            "completed files must be independent")

    # Leave all three finished copies in place. Damage one block in a new checkpoint.
    damaged = root/"control"/basename
    damaged.parent.mkdir()
    require(call("control_pause", "trial-pause", damaged, HALF) == paused, "second pause")
    chunks = list(damaged.parent.glob(".relay-*/[0-9]*"))
    require(len(chunks) == 32, "control checkpoint")
    flip(next(p for p in chunks if p.name == "7"), 4096)
    repair = call("repair", "resume", damaged, HALF+BLOCK)
    require((repair["Reused"], repair["Received"]) == (HALF-BLOCK, HALF+BLOCK), "repair")
    require(repair["Sum"] == digest(damaged) == EXPECTED, "repair content")
    require(history() == {**expected, damaged: done}, "control history")
    receipts["repair"] = dict(reused=repair["Reused"], received=repair["Received"])
    require(len(invitations) == 6, "each attempt needs a fresh invitation")
    return dict(tag=TAG, platform=system, machine=platform.machine(), archive=checksum,
                executable=digest(exe), sample=EXPECTED, checkpoint_blocks=len(cached),
                paused=paused["bytes"], verified_destinations=len(expected)+1, receipts=receipts,
                loopback_tcp_bytes=streams)


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1]).resolve(), *sys.argv[2:]), sort_keys=True))
