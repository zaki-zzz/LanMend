"""Run only on the private 258 MiB tmpfs in assembly-space.yml."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
import subprocess as sp
import sys

from assembly import MIB, SIZE, interrupt, sha


def expect(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def compare(exe, baseline):
    disk = Path("/quota")
    expect(os.path.ismount(disk), "missing private mount")
    fs = os.statvfs(disk)
    expect(fs.f_blocks * fs.f_frsize == 258 * MIB and fs.f_bavail == fs.f_blocks,
           "requires a fresh, isolated 258 MiB mount")
    with TemporaryDirectory(dir=disk) as out, TemporaryDirectory() as config:
        env = dict(os.environ, HOME=config, XDG_CONFIG_HOME=config, LC_ALL="C")
        src, dst = Path(config) / "src", Path(out) / "received"
        with src.open("wb") as f:
            for i in range(SIZE // MIB):
                f.write(bytes([i]) * MIB)
        with sp.Popen([exe, "send", src, "127.0.0.1"], env=env, stdout=sp.PIPE) as sender:
            try:
                code = sender.stdout.readline()
                expect(bool(code), "no invitation")
                cut = interrupt(exe, dst, env, code, set())
                expect(8 * MIB <= cut < SIZE, "cut outside target interval")
                result = sp.run([exe, "resume", dst], env=env, input=code,
                                capture_output=True, timeout=60)
            finally:
                sender.kill()
        report = dict(baseline=baseline, binary_sha256=sha(exe), partial_bytes=cut,
                      published=dst.exists(), capacity_bytes=258 * MIB)
        if baseline:
            expect(result.returncode and b"no space left on device" in result.stderr.lower(),
                   "expected real ENOSPC from beta 4")
            expect(not dst.exists(), "failed transfer exposed a destination")
            chunks = list(Path(out).glob(".relay-*/[0-9]*"))
            expect(len(chunks) == 32 and sum(p.stat().st_size for p in chunks) == SIZE,
                   "unexpected block loss")
            report.update(error="ENOSPC", cached_bytes=SIZE)
        else:
            expect(result.returncode == 0, "retry failed")
            receipt = json.loads(result.stdout)
            expect(receipt == dict(Sum=sha(src), Received=0, Reused=SIZE)
                   and sha(src) == sha(dst), "bad retry")
            expect(list(Path(out).iterdir()) == [dst], "staging not reclaimed")
            report.update(receipt=receipt, leftover_bytes=0)
        return report


if __name__ == "__main__":
    print(json.dumps([compare(Path(arg).resolve(), i == 0)
                      for i, arg in enumerate(sys.argv[1:])]))
