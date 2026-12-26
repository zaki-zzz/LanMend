"""Build a self-contained LanMend recovery page from a complete file."""

import argparse
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path
import re
import stat


BLOCK = 16 * 1024
LANES = 6
MIN_SIZE = 1 << 20
MAX_SIZE = 256 << 20
MARKER = "__LANMEND_RECORD__"


def _check_size(size: int) -> None:
    if not MIN_SIZE <= size <= MAX_SIZE:
        raise ValueError("Choose a file between 1 MiB and 256 MiB.")


def make_record(data: bytes) -> dict:
    _check_size(len(data))
    view = memoryview(data)
    digests = bytearray()
    lanes = [0] * LANES
    for index, start in enumerate(range(0, len(view), BLOCK)):
        piece = view[start:start + BLOCK]
        digests.extend(sha256(piece).digest())
        # Little-endian conversion pads only the parity of a short final block.
        lanes[index % LANES] ^= int.from_bytes(piece, "little")
    parity = b"".join(lane.to_bytes(BLOCK, "little") for lane in lanes)
    return {
        "version": 1,
        "size": len(data),
        "sha256": sha256(data).hexdigest(),
        "hashes": b64encode(digests).decode("ascii"),
        "parity": b64encode(parity).decode("ascii"),
    }


def render(template: str, record: dict) -> str:
    if template.count(MARKER) != 1:
        raise ValueError("The viewer template must contain exactly one record marker.")
    payload = json.dumps(record, separators=(",", ":")).replace("<", "\\u003c")
    return template.replace(MARKER, payload)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, metavar="INPUT")
    parser.add_argument("output", type=Path, metavar="OUTPUT.html")
    parser.add_argument("--expect", metavar="LOWER_SHA256", help="expected SHA-256 of INPUT")
    args = parser.parse_args()
    if args.expect is not None and not re.fullmatch(r"[0-9a-f]{64}", args.expect):
        parser.error("--expect requires exactly 64 lowercase hexadecimal digits.")
    if args.output.suffix.lower() != ".html":
        parser.error("Choose a new .html output file.")
    try:
        info = args.input.stat()
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("Choose a regular file.")
        _check_size(info.st_size)
        with args.input.open("rb") as source:
            data = source.read(info.st_size + 1)
        if len(data) != info.st_size:
            raise ValueError("The input size changed while reading. Try again.")
        record = make_record(data)
        if args.expect is not None and record["sha256"] != args.expect:
            raise ValueError("The input SHA-256 does not match --expect.")
        template = Path(__file__).with_name("viewer.in.html").read_text(encoding="utf-8")
        page = render(template, record)
        with args.output.open("x", encoding="utf-8", newline="\n") as out:
            out.write(page)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Could not create recovery page: {exc}\n")


if __name__ == "__main__":
    main()
