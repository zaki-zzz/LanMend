"""Build the downloadable, self-contained HTML with pinned inline assets."""
from pathlib import Path
from hashlib import sha256
from base64 import b64encode
import sys

here = Path(__file__).resolve().parent


def read(name):
    return (here / name).read_text(encoding="utf-8")


def digest(source):
    return b64encode(sha256(source.encode()).digest()).decode("ascii")


def bundle():
    code = read("core.js") + "\n" + read("app.js")
    styles = read("style.css")
    page = read("page.in")
    for key, value in (("SCRIPT_HASH", digest(code)), ("STYLE_HASH", digest(styles)),
                       ("STYLE_SOURCE", styles), ("SCRIPT_SOURCE", code)):
        if page.count(key) != 1:
            raise ValueError(key)
        page = page.replace(key, value)
    return page


if __name__ == "__main__":
    output = here / "index.html"
    if sys.argv[1:] == ["--check"]:
        if read("index.html") != bundle():
            raise SystemExit("Run python repair/build.py to rebuild index.html")
    elif len(sys.argv) == 1:
        output.write_bytes(bundle().encode())
    else:
        raise SystemExit(__doc__)
