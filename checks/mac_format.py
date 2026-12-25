"""Build-only GLFW variation for hosts without an accelerated NSGL format."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys

module = "github.com/go-gl/glfw/v3.4/glfw"


def prepare(original, work):
    # Copy the exact pinned module; never edit a shared module cache.
    source = Path(original) / "glfw/src/nsgl_context.m"
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    if digest != "a0d683795265b18cd183be6a185742e44b866ee80c21d7fcc4ad4363c16d2832":
        raise RuntimeError("unexpected GLFW source")
    copy = work / "glfw"
    shutil.copytree(original, copy)
    target = copy / "glfw/src/nsgl_context.m"
    s = target.read_text(encoding="utf8")
    point = "    if (window->context.nsgl.pixelFormat == nil)\n"
    if s.count(point) != 1:
        raise RuntimeError("unexpected format selection logic")
    fallback = """    // LanMend modification. Keep the normal accelerated format when
    // available. Otherwise let NSGL select a renderer for desktop GL 2.1.
    if (window->context.nsgl.pixelFormat == nil && ctxconfig->major == 2)
    {
        NSOpenGLPixelFormatAttribute compatible[] = {
            NSOpenGLPFAClosestPolicy, NSOpenGLPFADoubleBuffer,
            NSOpenGLPFAColorSize, 24, NSOpenGLPFAAlphaSize, 8,
            NSOpenGLPFADepthSize, 24, NSOpenGLPFAStencilSize, 8, 0
        };
        window->context.nsgl.pixelFormat =
            [[NSOpenGLPixelFormat alloc] initWithAttributes:compatible];
    }
"""
    target.chmod(0o644)
    target.write_bytes(s.replace(point, fallback + point).encode("utf8"))
    for suffix in ("mod", "sum"):
        shutil.copyfile("go." + suffix, work / ("compat." + suffix))
    subprocess.run(["go", "mod", "edit", "-modfile=" + str(work / "compat.mod"),
                    "-replace=" + module + "=./" + work.name + "/glfw"], check=True)


if __name__ == "__main__":
    folder = Path(".mac-build")
    folder.mkdir()
    prepare(sys.argv[1], folder)
