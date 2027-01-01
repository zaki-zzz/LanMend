"""Build and smoke-test the native fine CLI kit from a clean Git checkout."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess as sp
import sys
import tempfile
import zipfile

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from checks.fine_demo import KIT, check, console, host
from checks.fine_notices import notices

ROOT = Path(__file__).resolve().parents[1]
FILES = (
    "LICENSE", "checks/bridge-win.json", "checks/bridge_trial.py", "checks/anchor_trial.py",
    "checks/join_trial.py", "checks/compact_restart.py", "checks/orphan_replay.py",
    "checks/cdc-lab/third_party/fastcdc/fastcdc.go",
)


def output(*cmd):
    return sp.check_output(cmd, cwd=ROOT, text=True).strip()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def archive(path, files, exe):
    with zipfile.ZipFile(path, "x", compression=zipfile.ZIP_DEFLATED) as z:
        for name, data in sorted(files.items()):
            info = zipfile.ZipInfo(name)
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | (0o755 if name == exe else 0o644)) << 16
            z.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED)


def smoke(path, dest, exe):
    # Extract the actual distribution, then run from outside the kit directory.
    with zipfile.ZipFile(path) as z:
        check(z.testzip() is None, "corrupt kit")
        check(z.getinfo(exe).external_attr >> 16 == stat.S_IFREG | 0o755, "executable mode")
        z.extractall(dest)
    if os.name != "nt":
        (dest / exe).chmod(0o755)  # Python's ZipFile.extractall ignores mode bits.
    run = sp.run([sys.executable, "-IB", "-X", "utf8", dest / "Try.py"], cwd=dest.parent,
                 stdout=sp.PIPE, timeout=180, check=True)
    check(b"PASS 4/4" in run.stdout, "missing final check")
    console(sys.stdout)
    print(run.stdout.decode("utf-8").replace("\r\n", "\n"), end="")


def build(out):
    check(not output("git", "status", "--porcelain"), "use a clean checkout")
    source = output("git", "rev-parse", "HEAD")
    go = json.loads(output("go", "env", "-json", "GOOS", "GOARCH", "CGO_ENABLED", "GOVERSION"))
    system, arch = go["GOOS"], go["GOARCH"]
    check((system, arch) == host() and go["CGO_ENABLED"] == "1", "native Go + CGO required")
    exe = "lanmend-fine" + (".exe" if system == "windows" else "")
    name = f"LanMend-{KIT}-{system}-{arch}.zip"
    check(not out.is_relative_to(ROOT), "output must be outside the checkout")
    out.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        work = Path(tmp)
        sp.run(["go", "build", "-mod=readonly", "-trimpath", "-buildvcs=false",
                "-tags", "cli", "-o", work / exe, "."], check=True, cwd=ROOT)
        binary = (work / exe).read_bytes()
        files = {name: (ROOT / name).read_bytes() for name in FILES}
        files.update(notices())
        files["Try.py"] = (ROOT / "checks/fine_demo.py").read_bytes()
        files["START.md"] = (ROOT / "checks/FINE.md").read_bytes()
        files[exe] = binary
        meta = dict(kit=KIT, source=source, os=system, arch=arch, go=go["GOVERSION"],
                    version=output(work / exe, "--version"), sha256=digest(binary))
        files["BUILD.json"] = (json.dumps(meta, sort_keys=True, indent=2) + "\n").encode()
        files["SHA256SUMS.txt"] = "".join(
            digest(data) + "  " + key + "\n" for key, data in sorted(files.items())).encode()
        check(not output("git", "status", "--porcelain")
              and source == output("git", "rev-parse", "HEAD"), "source changed")
        archive(work / name, files, exe)
        smoke(work / name, work / "实跑 kit", exe)
        raw = (work / name).read_bytes()
        with (out / name).open("xb") as f:
            f.write(raw)
        print(digest(raw), name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    build(args.output.resolve())
