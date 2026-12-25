"""Check the inputs and range arithmetic in ZSYNC.md. This does not run zsync."""
from hashlib import sha256
import json
from pathlib import Path
from random import Random

HERE = Path(__file__).resolve().parent
HALF = 128 << 20
TAIL = (HALF, 2*HALF - 1)


def check(ok):
    if not ok:
        raise ValueError("input digest or range mismatch")


def payload(ranges):
    previous = -1
    count = 0
    for start, end in ranges:
        check(previous < start <= end < 2*HALF)
        count += end - start + 1
        previous = end
    return count


def main():
    rng = Random(1019)
    old, prefix, first, last = (sha256() for _ in range(4))
    for i in range(256):
        b = bytearray(rng.randbytes(1 << 20))
        old.update(b)
        if i < 128:
            prefix.update(b)
        if i == 0:
            b[0] ^= 1
        first.update(b)
        if i == 0:
            b[0] ^= 1
        if i == 255:
            b[-1] ^= 1
        last.update(b)
    check(prefix.hexdigest() == '78ee1ed9581f590b0e66451cf5257364e5669aefa873ea4f6825a4159f169b7a')
    check(old.hexdigest() == 'a879dd65a4a3b52417545df81216699bb7ed1b4452ae79a0ccaa5b9e47c85788')
    check(first.hexdigest() == 'd71d3d091d102314bbff87e3b07d9e206e3dc5991813355edb051b8f5cd6aff0')
    check(last.hexdigest() == '6b5f7857126eae12d2f8a68d8ebcb7844a568c74756844355249389ac610146a')
    rows = json.loads((HERE/'seeded-win.json').read_bytes())['rows']
    for offset, digest, ranges in [(0, first, [(0, 4095), TAIL]), (TAIL[1], last, [TAIL])]:
        row, = [r for r in rows if r['offset'] == offset]
        check(digest.hexdigest() == row['edit']['sha256'])
        check(old.hexdigest() == row['restore']['sha256'])
        check(payload([TAIL]) == row['restore']['received'] == HALF)
        print(offset, 'zsync file bytes', payload(ranges), 'LanMend', row['edit']['received'])
    check(payload([(138412032, TAIL[1])]) == 130023424)


if __name__ == '__main__':
    main()
