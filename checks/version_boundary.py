"""Beta 3 black-box check. Use only the pinned archive and disposable samples."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile

from scatter import send, EXPECTED, HALF

RELEASE = "v0.1.0-beta.3"
PACKAGES = {
    "Windows": ("LanMend-windows-amd64.zip", "Relay.exe",
                "a5b807c4901d0fe09cc575362b7017400ca22302657e0d8eb27d91309a5ab0a3"),
    "Darwin": ("LanMend-macos-arm64.tar.gz", "Relay.app/Contents/MacOS/relay",
               "69feb4411e4ba258d3a323c6a554a4bf6ab0539a2cffe2e958b190af95400225"),
    "Linux": ("LanMend-linux-amd64.tar.gz", "relay",
              "ac864b6c159ab0d5647ffb590a8a8ed06cf6118cfb226b06ae1442c2bebe6081"),
}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def digest(path):
    with path.open("rb") as stream:
        h = sha256()
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
        return h.hexdigest()


def install(archive, root, *, packages=PACKAGES):
    _, member, expected = packages[platform.system()]
    require(digest(archive) == expected, "archive does not match the published beta")
    exe = root/Path(member).name
    opener = ZipFile if member.endswith(".exe") else tarfile.open
    with opener(archive) as pkg:
        source = pkg.open(member) if isinstance(pkg, ZipFile) else pkg.extractfile(member)
        with source, exe.open("xb") as out:
            shutil.copyfileobj(source, out)
    exe.chmod(0o700)
    return exe


def flip(path, offset):
    with path.open("r+b") as stream:
        stream.seek(offset)
        value = stream.read(1)[0]
        stream.seek(offset)
        stream.write(bytes([value ^ 1]))


def run(exe, scenario, root, candidate=None, *, opt_in=False):
    sample = Path(__file__).resolve().parents[1]/"make_sample.py"
    subprocess.run([sys.executable, sample], cwd=root, check=True, timeout=60,
                   stdout=subprocess.DEVNULL)
    src, dst = root/"sample-256MiB.bin", root/"copy"
    original = src.stat()
    require(original.st_size == HALF*2 and digest(src) == EXPECTED, "bad fixture")
    require(send(exe, root, "trial-pause") == dict(state="paused", bytes=HALF), "bad pause")
    chunks = list(root.glob(".relay-*/[0-9]*"))
    require(not dst.exists() and len(chunks) == 32 and
            {x.name for x in chunks} == set(map(str, range(32))), "incomplete checkpoint")
    saved = {p: digest(p) for p in chunks}
    offset = {"time": None, "first": 0, "last": HALF*2-1}[scenario]
    if offset is not None:
        flip(src, offset)
    target_time = original.st_mtime_ns + (10_000_000_000 if offset is None else 0)
    os.utime(src, ns=(original.st_atime_ns, target_time))
    st = src.stat()
    require(st.st_size == original.st_size and st.st_mtime_ns == target_time, "metadata drift")
    current = digest(src)
    require((current == EXPECTED) == (offset is None), "source check")
    with src.open("rb") as handle:
        equal_chunks = sum(p.read_bytes() == handle.read(4 << 20)
                           for p in sorted(chunks, key=lambda x: int(x.name)))
    require(equal_chunks == (31 if offset == 0 else 32), "unexpected source overlap")
    receipt = send(exe, root, "resume-updated" if opt_in else "resume", receiver=candidate)
    require(receipt["Sum"] == digest(dst) == current, "changed output mismatch")
    reused = equal_chunks*(4 << 20) if opt_in else (HALF if offset is None else 0)
    require((receipt["Reused"], receipt["Received"]) == (reused, HALF*2-reused), "reuse drift")
    result = dict(case=scenario, offset=offset, mtime_change_ns=st.st_mtime_ns-original.st_mtime_ns,
                  matching_saved_blocks=equal_chunks, reused=receipt["Reused"],
                  received=receipt["Received"], sha256=current)
    if offset is not None:
        require(all(p.is_file() and digest(p) == h for p,h in saved.items()), "old checkpoint changed")
        kept = root/"new-version"
        dst.rename(kept)
        flip(src, offset)
        os.utime(src, ns=(original.st_atime_ns, original.st_mtime_ns))
        require(digest(src) == EXPECTED, "restore mismatch")
        again = send(exe, root, "resume")
        require(again["Reused"] == again["Received"] == HALF, "lost original progress")
        require(again["Sum"] == digest(dst) == EXPECTED and digest(kept) == current, "final files")
        result.update(restored_reused=again["Reused"], restored_received=again["Received"],
                      restored_sha256=again["Sum"])
    return result


def main():
    _, _, sha = PACKAGES[platform.system()]
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive", type=Path)
    cli.add_argument("--receiver", type=Path, help="candidate receiving binary after beta 3 pause")
    cli.add_argument("--updated", action="store_true", help="use resume-updated on the candidate")
    args = cli.parse_args()
    if args.updated and not args.receiver:
        cli.error("--updated requires --receiver")
    candidate = args.receiver.resolve(strict=True) if args.receiver else None
    result = dict(tag=RELEASE, platform=platform.system(), arch=platform.machine(),
                  archive_sha256=sha, rows=[])
    if candidate is not None:
        result.update(receiver_sha256=digest(candidate), opt_in=args.updated)
    with TemporaryDirectory(dir=Path.cwd()) as tmp:
        root = Path(tmp)
        exe = install(args.archive, root)
        for scenario in ("time", "first", "last"):
            with TemporaryDirectory(dir=root) as work:
                result["rows"].append(run(exe, scenario, Path(work), candidate, opt_in=args.updated))
    print(json.dumps(result, separators=(",", ":")))


if __name__ == "__main__":
    main()
