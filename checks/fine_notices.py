"""Collect Go notices for the active native CLI build. Requires its Go toolchain."""
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
FASTCDC = "github.com/jotfs/fastcdc-go"
VENDORED = ROOT / "checks/cdc-lab/third_party/fastcdc"
# Directories are build inputs only. Never put go list output into an archive.
FORMAT = ("{{if .Standard}}std|{{.ImportPath}}{{else if not .Module.Main}}"
          "{{.Module.Path}}|{{.Module.Version}}|{{if .Module.Replace}}local{{end}}|"
          "{{.Module.Dir}}{{end}}")


def _go(*args):
    return subprocess.check_output(["go", *args], cwd=ROOT, encoding="utf-8").splitlines()


def _texts(folder, label):
    if not all(re.fullmatch(r"[\w-][\w.-]*", part, re.ASCII) for part in label.split("/")):
        raise ValueError("invalid license path")
    files = {}
    for item in sorted(folder.iterdir()):
        if not re.fullmatch(r"(LICENSE|LICENCE|COPYING|NOTICE|COPYRIGHT)(\.(md|txt))?",
                            item.name, re.I | re.ASCII):
            continue
        if item.is_symlink() or not item.is_file():
            raise ValueError("invalid notice file for " + label)
        data = item.read_bytes()
        if not data.strip():
            raise ValueError("empty notice file for " + label)
        files[f"licenses/{label}/{item.name}"] = data
    if not any(Path(key).stem.upper() in {"LICENSE", "LICENCE", "COPYING"} for key in files):
        raise ValueError("missing license for " + label)
    return files


def notices() -> dict[str, bytes]:
    """Return archive paths and unmodified texts, with a public module index."""
    goroot, version, cgo = _go("env", "GOROOT", "GOVERSION", "CGO_ENABLED")
    if cgo != "1" or not re.fullmatch(r"go[0-9.]+", version):
        raise ValueError("expected a release Go toolchain with cgo enabled")
    go = Path(goroot)
    files = _texts(go, "go")
    index = ["Go toolchain " + version]
    packages = _go("list", "-deps", "-mod=readonly", "-buildvcs=false", "-tags", "cli",
                   "-f", FORMAT, ".")
    standard = {row[4:] for row in packages if row.startswith("std|")}
    vendor = go / "src/vendor"
    # Go's internal copies can differ from modules selected by our own go.mod.
    pending = {p[7:] for p in standard if p.startswith("vendor/")}
    for line in (vendor / "modules.txt").read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            module, release = line[2:].split()
            used = {p for p in pending if p == module or p.startswith(module + "/")}
            if used:
                files.update(_texts(vendor / module, "go/src/vendor/" + module))
                index.append("Go vendor " + module + " " + release)
                pending -= used
    if pending:
        raise ValueError("unknown vendored Go package")
    if "crypto/internal/boring" in standard:
        files.update(_texts(go / "src/crypto/internal/boring", "go/src/crypto/internal/boring"))

    seen = set()
    for row in sorted(set(packages)):
        if not row or row.startswith("std|"):
            continue
        name, release, replaced, location = row.split("|", 3)
        if name in seen or not re.fullmatch(r"v[0-9A-Za-z.+-]+", release):
            raise ValueError("ambiguous Go module revision")
        folder = Path(location)
        if name == FASTCDC:
            if not (replaced and release == "v0.2.0" and folder.resolve() == VENDORED.resolve()):
                raise ValueError("expected the pinned local FastCDC module")
            release += " (local copy with LanMend's lanmend_cut.go adapter)"
        elif replaced:
            raise ValueError("unreviewed Go module replacement")
        files.update(_texts(folder, name))
        seen.add(name)
        index.append(name + " " + release)
    if not {FASTCDC, "github.com/mattn/go-sqlite3"} <= seen:
        raise ValueError("incomplete CLI dependency list")
    files["licenses/MODULES.txt"] = ("\n".join(index) + "\n").encode("ascii")
    return files
