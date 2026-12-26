"""Reproduce static recovery pages without running or extracting any archives."""
import argparse
from base64 import b64encode, b64decode
from hashlib import sha256
import json
from pathlib import Path
from pack import BLOCK, LANES, MARKER, make_record, render

HERE = Path(__file__).resolve().parent
# Published SHA256SUMS.txt followed by independent SHA-256 checks of the
# packed digest list and the six concatenated parity buffers.
RELEASES = [
    ("windows", "Windows x64", "LanMend-windows-amd64.zip", 23758999,
     "39e4ffc18929ae7ae9b02a0e8e11b8f65c550ba74f69b07ab07d5b0e1af5ad23",
     "9d14cb35bdf1f2db253eadbf14b2f5c964f1261cdefec43668c21985385bfdc3",
     "b84ebc01484c423184b4a322e59077555e3e25edede4244c4694c3f8ac538f7a"),
    ("macos", "macOS arm64", "LanMend-macos-arm64.tar.gz", 23667132,
     "cad645d4f79a302b03f2fef5d9251c69d9e1a81b03dc0da021b3bde3678bca3e",
     "a73a645a93a03fa3957d4f527f95d55bfcb81c13d36916f3dab3c48760e30e53",
     "1eef7592fd53244746f82477558fd1cb4760bce304d036f07ca6642a789c8a2a"),
    ("linux", "Linux x64", "LanMend-linux-amd64.tar.gz", 23748966,
     "80d738bca8ccf4f5ca2555ea7b60f9aff557936473b1d0a634523a2d1f55dd94",
     "a031d2048ebb5c1dc9cf2197ec4e56940bdf4380cf35a232c5c32932c406615a",
     "fa4dd590ed0ff40750e005f0b8a6d02b219cb712b378623c4f9f21dbafb4a6ba"),
]


def read(name):
    return (HERE / name).read_text(encoding="utf8")


def b64(s):
    return b64encode(s.encode()).decode("ascii")


def bundle(content, styles, js):
    page = read("shell.in")
    for key, val in [("CSS_SUM", styles), ("JS_SUM", js)]:
        page = page.replace("@"+key+"@", b64encode(sha256(val.encode()).digest()).decode())
    return page.replace("@CSS@", styles).replace("@JS@", js).replace("@CONTENT@", content)


def produce(directory=None):
    common = read("core.js") + "\n" + read("base.js") + "\n"
    style = read("style.css") + "\n"
    names = {s[4]: s[2] for s in RELEASES}
    lookup = "const releaseName=id=>(" + json.dumps(names, separators=(",", ":")) + ")[id];\n"
    view = bundle(read("viewer.in"), style+read("viewer.css"), common+lookup+read("viewer.js"))
    yield "viewer.in.html", view
    cards = []
    for slug, label, archive, size, full, hashes, parity in RELEASES:
        name = slug+".html"
        if directory is None:
            old = read(name)
            record = json.loads(old.split('<template id="record">', 1)[1].split("</template>", 1)[0])
        else:
            raw = (directory / archive).read_bytes()
            record = make_record(raw)
        if (tuple(record) != ("version","size","sha256","hashes","parity")
                or record["version"] != 1 or record["size"] != size or record["sha256"] != full):
            raise ValueError(f"Wrong release: {archive}")
        for key, count, expected in [("hashes", (size+BLOCK-1)//BLOCK*32, hashes),
                                     ("parity", LANES*BLOCK, parity)]:
            payload = b64decode(record[key], validate=True)
            if len(payload) != count or sha256(payload).hexdigest() != expected:
                raise ValueError(f"{archive}: unexpected {key}")
        kit = render(view, record)
        length = len(kit.encode())
        cards.append(f'<article><h3>{label}</h3><p>{length:,} B · {100*length/size:.2f}%</p>'
                     f'<a data-kit="{name}" href="{name}" data-zh="打开">Open</a>'
                     f'<a href="{name}" download="LanMend-{slug}-rescue.html" data-zh="保存修复页 ↓">Save HTML ↓</a></article>')
        yield name, kit
    content = read("home.in").replace("VIEWER_B64", b64(view)).replace("KITS_HERE", "\n".join(cards))
    yield "index.html", bundle(content, style+read("home.css"), common+read("home.js"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", type=Path, help="Directory containing the three Beta 6 archives")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    pages = dict(produce(args.archives))
    for name, value in pages.items():
        if args.check:
            if read(name) != value:
                raise SystemExit(f"Rebuild {name} with python rescue/build.py")
        else:
            (HERE / name).write_bytes(value.encode())
        print(name, len(value.encode()))
