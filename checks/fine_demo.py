"""Live loopback trial. Distributed as Try.py with the matching CLI and checks."""
import hashlib
import json
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile

# (label, header on B, damage, archived CLI 1 file bytes, CLI 2 file bytes)
CASES = (
    ("complement", 65536, "plain", 0, 0),
    ("shared", 65536, "shared", 4096, 4096),
    ("edge", 131072, "plain", 0, 0),
    ("outside", 131073, "plain", 16384, 0),
)
KIT = "fine-cli-2"
ROOT = Path(__file__).resolve().parent
FIXTURES = (
    "checks/end-win.json", "checks/bridge_trial.py", "checks/anchor_trial.py",
    "checks/join_trial.py", "checks/compact_restart.py", "checks/orphan_replay.py",
    "checks/cdc-lab/third_party/fastcdc/fastcdc.go",
)


def check(ok, message):
    if not ok:
        raise ValueError(message)


def host():
    machine = platform.machine().lower()
    return ({"win32": "windows", "darwin": "darwin", "linux": "linux"}.get(sys.platform),
            {"x86_64": "amd64", "amd64": "amd64", "arm64": "arm64",
             "aarch64": "arm64"}.get(machine))


def executable(root, build):
    check(build["kit"] == KIT and re.fullmatch("[a-f0-9]{40}", build["source"]),
          "wrong kit or source revision")
    check((build["os"], build["arch"]) == host() and all(host()),
          "get the package matching this OS and Python architecture")
    exe = root / ("lanmend-fine.exe" if sys.platform == "win32" else "lanmend-fine")
    check(exe.is_file() and not exe.is_symlink(), "extract the entire package first")
    check(hashlib.sha256(exe.read_bytes()).hexdigest() == build["sha256"],
          "CLI digest mismatch, extract a fresh copy")
    return exe


def check_extraction(root, binary):
    """Detect dropped files or changed bytes in a locally extracted kit."""
    manifest = root / "SHA256SUMS.txt"
    check(manifest.is_file() and not manifest.is_symlink(), "extract SHA256SUMS.txt with the kit")
    listed = set()
    for line in manifest.read_text(encoding="utf-8").splitlines():
        digest, _, name = line.partition("  ")
        path = root / name
        check(re.fullmatch("[a-f0-9]{64}", digest) and name and name not in listed
              and not Path(name).anchor and "\\" not in name and ":" not in name
              and ".." not in Path(name).parts and path.resolve().is_relative_to(root)
              and not path.is_symlink() and path.is_file(), "check extraction and manifest: " + name)
        check(hashlib.sha256(path.read_bytes()).hexdigest() == digest, "damaged kit file: " + name)
        listed.add(name)
    check({"BUILD.json", "Try.py", binary, *FIXTURES} <= listed, "incomplete kit manifest")


def expected(archive):
    """Select A-first, target 1. Keep the actual donor and output fingerprints."""
    target = archive["targets"][0]
    check(target["n"] == 1, "wrong fixture")
    selected = {}
    for name, h, kind, old, new in CASES:
        case, = (c for c in target["cases"] if (c["prefix"], c["kind"]) == (h, kind))
        before, after = case["ab"]
        for row, amount in ((before, old), (after, new)):
            check(all(type(value) is int for value in row[:4]) and
                  row == [amount, 4177920, 16384 - amount, 2936,
                          amount - 1 if amount else None, target["sha256"]],
                  "reference receipt differs: " + name)
        selected[name] = dict(receipt=after, donors=[target["donor_a"], case["donor_b"]])
    return selected


def live(exe, reference):
    # Import only after the platform and executable have been checked.
    sys.path.insert(0, str(ROOT / "checks"))
    from bridge_trial import compact, inputs, measure, sha

    wanted = {(h, k): label for label, h, k, _, _ in CASES}
    rows = {}
    with tempfile.TemporaryDirectory() as tmp:
        files = [Path(tmp).resolve() / name for name in ("source", "a", "b")]
        for n, header, kind, raw, a, b in inputs():
            if n != 1:
                break
            label = wanted.get((header, kind))
            if not label:
                continue
            for f, data in zip(files, (raw, a, b)):
                f.write_bytes(data)
            row = measure(exe, files[0], files[1:], sha(files[0]))
            observed = dict(receipt=compact(row), donors=row["donors"])
            check(observed == reference[label], "live receipt differs: " + label)
            rows[label] = observed
            if len(rows) == len(CASES):
                break
    check(rows == reference, "incomplete live run")
    return rows


def console(stream):
    # Isolated Python ignores PYTHONUTF8. Hosted Windows pipes default to CP1252.
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8", errors="backslashreplace")


def main():
    check(sys.version_info >= (3, 10), "Python 3.10+ required")
    check(len(sys.argv) == 1, "usage: python -IB Try.py")
    check_extraction(ROOT, "lanmend-fine.exe" if sys.platform == "win32" else "lanmend-fine")
    build = json.loads((ROOT / "BUILD.json").read_bytes())
    exe = executable(ROOT, build)
    print("LanMend", KIT, build["os"], build["arch"], build["source"], flush=True)
    print("CLI SHA-256", build["sha256"], flush=True)
    reference = expected(json.loads((ROOT / "checks/end-win.json").read_bytes()))
    print("Running a 4 MiB loopback transfer per case / 每组实跑 4 MiB 同机回环", flush=True)
    rows = live(exe, reference)
    executable(ROOT, build)
    print("File bytes / 正文补传    CLI 1 archived / 旧版回执    CLI 2 live / 新版实跑")
    print("case        B header  CLI 1  CLI 2 A reused B reused map/scan rejected cap")
    for label, h, _, old, _ in CASES:
        received, a, b, maps, refused, digest = rows[label]["receipt"]
        cap = "-" if refused is None else refused
        print(f"{label:<11} {h:>8} {old:>6} {received:>6} {a:>8} {b:>8} {maps:>8} {cap:>12}")
    print("Output SHA-256", digest)
    print("PASS 4/4 | File bytes exclude maps, manifest and protocol traffic.")
    print("四组输出摘要一致。正文补传不含映射表、清单和协议开销。")


if __name__ == "__main__":
    console(sys.stdout)
    try:
        main()
    except (KeyError, TypeError, OSError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit(f"STOP: {exc}. See START.md / 请参阅 START.md")
