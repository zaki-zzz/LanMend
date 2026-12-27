"""Build the native candidate in a new directory. Does not sign or publish it."""
import argparse
import hashlib
import os
from pathlib import Path
import plistlib
import re
import subprocess as sp
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
EXES = {"win32": "LanMend.exe", "linux": "lanmend",
        "darwin": "LanMend.app/Contents/MacOS/lanmend"}


def numbers(version):
    m = re.fullmatch(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)-beta\.([1-9][0-9]*)", version)
    if not m or max(map(int, m.groups())) > 65535:
        raise ValueError("expected X.Y.Z-beta.N with 16-bit version components")
    return m.groups()


def plist(version):
    a, b, c, build = numbers(version)
    return plistlib.dumps(dict(CFBundleName="LanMend", CFBundleDisplayName="LanMend",
        CFBundleIdentifier="io.github.zaki-zzz.lanmend", CFBundleExecutable="lanmend",
        CFBundlePackageType="APPL", CFBundleInfoDictionaryVersion="6.0",
        CFBundleShortVersionString=f"{a}.{b}.{c}", CFBundleVersion=build,
        NSBonjourServices=["_relayfile._tcp"], NSHighResolutionCapable=True,
        NSLocalNetworkUsageDescription="Connect to the local peer you choose."))


def resource(version):
    number = ",".join(numbers(version))
    return f'''1 VERSIONINFO
FILEVERSION {number}
PRODUCTVERSION {number}
FILEFLAGSMASK 0x3fL
FILEFLAGS 0x2L
FILEOS 0x40004L
FILETYPE 0x1L
BEGIN
 BLOCK "StringFileInfo"
 BEGIN
  BLOCK "040904b0"
  BEGIN
   VALUE "ProductName", "LanMend\\0"
   VALUE "FileDescription", "LanMend\\0"
   VALUE "OriginalFilename", "LanMend.exe\\0"
   VALUE "InternalName", "LanMend\\0"
   VALUE "ProductVersion", "{version}\\0"
   VALUE "FileVersion", "{version}\\0"
  END
 END
 BLOCK "VarFileInfo"
 BEGIN
  VALUE "Translation", 0x409, 1200
 END
END
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("desktop"))
    parser.add_argument("--mac-compat", action="store_true")
    opts = parser.parse_args()
    version = (ROOT/"VERSION").read_text(encoding="ascii").strip()
    numbers(version)
    if opts.mac_compat and sys.platform != "darwin":
        parser.error("--mac-compat needs the macOS compatibility worktree")
    target = opts.out.resolve()
    exe = target/EXES[sys.platform]
    target.mkdir()
    exe.parent.mkdir(parents=True, exist_ok=True)
    args = ["go", "build", "-trimpath"]
    if opts.mac_compat:
        args += ["-modfile=.mac-build/compat.mod"]
    obj = ROOT/"lanmend_version_windows_amd64.syso"
    if sys.platform == "win32":
        if sp.check_output(["go", "env", "GOARCH"], cwd=ROOT).strip() != b"amd64":
            parser.error("the Windows resource build targets x64")
        with tempfile.TemporaryDirectory(dir=target) as work:
            rc = Path(work)/"version.rc"
            rc.write_text(resource(version), encoding="ascii")
            sp.run(["windres", "-O", "coff", "version.rc", "version.syso"], cwd=work, check=True)
            # Never overwrite an existing object, even on an interrupted build.
            # A failed write must not leave a partial resource in the source tree.
            blob = (Path(work)/"version.syso").read_bytes()
            out = obj.open("xb")
            try:
                with out:
                    out.write(blob)
            except BaseException:
                obj.unlink()
                raise
    try:
        sp.run([*args, "-o", exe, "."], cwd=ROOT, check=True)
    finally:
        if sys.platform == "win32":
            obj.unlink()
    if sys.platform == "darwin":
        (exe.parents[1]/"Info.plist").write_bytes(plist(version))
    if sp.check_output([exe, "--version"]).strip() != f"LanMend {version}".encode():
        raise ValueError("binary version does not match VERSION")
    if not sp.check_output([exe, "--help"]).splitlines()[1].startswith(b"usage: lanmend "):
        raise ValueError("CLI name mismatch")
    print(exe, version, hashlib.sha256(exe.read_bytes()).hexdigest())
    if os.getenv("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf8") as handle:
            print("exe=" + EXES[sys.platform], file=handle)


if __name__ == "__main__":
    main()
