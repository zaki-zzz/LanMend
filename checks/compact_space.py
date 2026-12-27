"""Run on the private Linux tmpfs in compact-space.yml. All counts are bytes."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import signal
import subprocess as sp
import sys
from tempfile import TemporaryDirectory

from assembly import MIB, SIZE, sha


VOLUME = Path("/quota")
CAPACITY = 132 * MIB
BLOCK = 4 * MIB


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def allocated():
    """Volume occupancy at a checkpoint, not a peak or a logical file length."""
    fs = os.statvfs(VOLUME)
    require(fs.f_blocks * fs.f_frsize == CAPACITY, "wrong volume capacity")
    return CAPACITY - fs.f_bavail * fs.f_frsize


@contextmanager
def target():
    require(allocated() == 0 and not any(VOLUME.iterdir()), "quota volume not clean")
    with TemporaryDirectory(dir=VOLUME) as out, TemporaryDirectory() as config:
        require(Path(config).stat().st_dev != VOLUME.stat().st_dev, "ledger inside quota")
        yield Path(out) / "received", dict(os.environ, HOME=config, XDG_CONFIG_HOME=config, LC_ALL="C")


@contextmanager
def invitation(exe, src, env):
    # Each attempt gets a new sender process. Keep its invitation off argv and disk.
    with sp.Popen([exe, "send", src, "127.0.0.1"], env=env, stdin=sp.DEVNULL,
                  stdout=sp.PIPE, stderr=sp.DEVNULL) as sender:
        try:
            code = sender.stdout.readline()
            require(code.startswith(b"127.0.0.1:") and code.endswith(b"\n"), "sender unavailable")
            yield code
        finally:
            if sender.poll() is None:
                sender.kill()


def ordinary(exe, src, digest):
    with target() as (dst, env):
        with invitation(exe, src, env) as code:
            result = sp.run([exe, "receive", dst], env=env, input=code,
                            capture_output=True, timeout=60)
        require(result.returncode != 0 and not dst.exists() and
                any(b"assemble-" in line and b"no space left on device" in line
                    for line in result.stderr.lower().splitlines()), "expected assembly ENOSPC")
        receipt = json.loads(result.stdout)
        require(receipt == dict(Sum=digest, Received=SIZE, Reused=0), "wrong ordinary receipt")
        chunks = list(dst.parent.glob(".relay-*/[0-9]*"))
        require(len(chunks) == SIZE // BLOCK and all(p.stat().st_size == BLOCK for p in chunks),
                "ordinary checkpoint incomplete")
        used = allocated()
        require(used == SIZE, "expected only ordinary checkpoint data after ENOSPC")
        return dict(error="ENOSPC", published=False, allocated_bytes=used, receipt=receipt)


def interrupt(exe, dst, env, code):
    with sp.Popen([exe, "receive-compact", dst], env=env, stdin=sp.PIPE,
                  stdout=sp.DEVNULL, stderr=sp.PIPE) as process:
        try:
            process.stdin.write(code)
            process.stdin.close()
            for line in process.stderr:
                fields = line.split()
                if len(fields) != 2 or not all(s.isdigit() for s in fields):
                    continue
                done, total = map(int, fields)
                require(total == SIZE, "wrong progress size")
                if done >= 8 * MIB:
                    process.kill()
                    require(process.wait(timeout=10) == -signal.SIGKILL and done < SIZE
                            and not dst.exists(), "missed process stop")
                    return done
            raise RuntimeError("no intermediate progress")
        finally:
            if process.poll() is None:
                process.kill()


def compact(exe, src, digest):
    with target() as (dst, env):
        with invitation(exe, src, env) as code:
            done = interrupt(exe, dst, env, code)
        paused = allocated()
        require(done <= paused < SIZE, "expected a partially allocated checkpoint")
        partials = [p for p in dst.parent.rglob("*") if p.is_file()]
        require(len(partials) == 1, "expected one private checkpoint")
        identity = partials[0].stat()
        with invitation(exe, src, env) as fresh:
            require(code != fresh, "invitation reused")
            result = sp.run([exe, "receive-compact", dst], env=env, input=fresh,
                            capture_output=True, timeout=60)
        require(result.returncode == 0, "compact resume failed")
        receipt = json.loads(result.stdout)
        reused = receipt["Reused"]
        # The other workers can finish additional blocks before SIGKILL lands.
        require(done <= reused <= paused and reused % BLOCK == 0 and
                receipt == dict(Sum=digest, Reused=reused, Received=SIZE - reused),
                "resume accounting mismatch")
        require(list(dst.parent.iterdir()) == [dst] and not dst.is_symlink()
                and os.path.samestat(identity, dst.stat()) and dst.stat().st_nlink == 1,
                "expected only the original file after publication")
        used = allocated()
        output = sha(dst)
        require(used == SIZE and dst.stat().st_size == SIZE and output == digest,
                "incorrect final allocation or content")
        return dict(stop="SIGKILL", reported_bytes=done, paused_allocated_bytes=paused,
                    published=True, allocated_bytes=used, output_sha256=output,
                    receipt=receipt, leftover_bytes=0)


def compare(exe):
    require(sys.platform == "linux" and VOLUME.is_mount() and any(
        row.split()[1:3] == [str(VOLUME), "tmpfs"]
        for row in Path("/proc/self/mounts").read_text().splitlines()), "private tmpfs required")
    with TemporaryDirectory() as folder:
        src = Path(folder) / "source"
        require(src.parent.stat().st_dev != VOLUME.stat().st_dev, "source inside quota")
        with src.open("xb") as f:
            for i in range(SIZE // MIB):
                f.write(bytes([i]) * MIB)
        digest = sha(src)
        baseline = ordinary(exe, src, digest)
        recovery = compact(exe, src, digest)
        require(allocated() == 0 and sha(src) == digest, "unexpected residue or source change")
        return dict(schema="lanmend-compact-space/1", os=sys.platform, binary_sha256=sha(exe),
                    source_sha256=digest, size_bytes=SIZE, capacity_bytes=CAPACITY,
                    ordinary=baseline, compact=recovery)


if __name__ == "__main__":
    def timeout(*_):
        raise TimeoutError("loopback comparison timed out")

    if sys.platform != "linux":
        raise SystemExit("use compact-space.yml on Linux")
    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(200)
    print(json.dumps(compare(Path(sys.argv[1]).resolve(strict=True)), sort_keys=True))
