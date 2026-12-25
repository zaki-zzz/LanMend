"""Change 32 or four bytes in a disposable checkpoint, then verify restart receipts."""
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
import subprocess as sp
import sys

from rehearsal import EXPECTED, HALF

BLOCK = 4 << 20


def send(exe, root, op, *, receiver=None, destination=None, invitations=None, counter=None):
    env = dict(os.environ, HOME=str(root), APPDATA=str(root), XDG_CONFIG_HOME=str(root))
    src, dst = root/'sample-256MiB.bin', destination if destination is not None else root/'copy'
    with sp.Popen([exe,'send',src,'127.0.0.1'], cwd=root, env=env,
                  stdout=sp.PIPE, stderr=sp.DEVNULL) as sender, ThreadPoolExecutor(1) as pool:
        try:
            code = pool.submit(sender.stdout.readline).result(timeout=45)
            if code.count(b'#') != 2:
                raise RuntimeError('sender did not produce an invitation')
            if invitations is not None:
                invitations.add(hashlib.sha256(code.strip()).digest())
            with (counter(code) if counter else nullcontext(code)) as invitation:
                result = sp.run([receiver or exe,op,dst], cwd=root, env=env, input=invitation,
                                timeout=120, capture_output=True)
            if result.returncode:
                raise RuntimeError(op+' failed')
            return json.loads(result.stdout)
        finally:
            if sender.poll() is None:
                sender.kill()
            sender.wait(timeout=10)


def run(before, after, layout, blocks, edits=32, stride=1):
    with TemporaryDirectory(dir=Path.cwd()) as tmp:
        root = Path(tmp)
        sp.run([sys.executable,Path(__file__).resolve().parents[1]/'make_sample.py'],
               cwd=root, timeout=60, check=True, stdout=sp.DEVNULL)
        dst = root/'copy'
        assert send(before,root,'trial-pause') == dict(state='paused',bytes=HALF)
        assert not dst.exists()
        saved = list(root.glob('.relay-*/[0-9]*'))
        assert len(saved)==32 and {p.name for p in saved}==set(map(str,range(32)))
        chunks = sorted(saved,key=lambda p:int(p.name))
        with (root/'sample-256MiB.bin').open('rb') as source:
            for p in chunks:
                assert p.is_file() and not p.is_symlink() and p.read_bytes()==source.read(BLOCK)
        if layout=='boundary':
            positions = range(BLOCK-16,BLOCK+16)
        elif blocks:
            positions = [i*stride*BLOCK+4096+j for i in range(blocks) for j in range(edits//blocks)]
        else:
            positions = []
        assert len(set(positions)) == (edits if blocks else 0)
        assert len({pos//BLOCK for pos in positions}) == blocks
        for pos in positions:
            i,off = divmod(pos,BLOCK)
            with chunks[i].open('r+b') as f:
                f.seek(off)
                value = f.read(1)[0]
                f.seek(off)
                f.write(bytes([value^1]))
        receipt = send(after,root,'resume')
        h = hashlib.sha256()
        with dst.open('rb') as f:
            for buf in iter(lambda:f.read(1<<20),b''):
                h.update(buf)
        assert receipt['Sum']==EXPECTED==h.hexdigest()
        assert receipt['Reused']==HALF-blocks*BLOCK
        assert receipt['Received']==HALF+blocks*BLOCK
        print(json.dumps(dict(layout=layout,changed=len(positions),blocks=blocks,
                              reused=receipt['Reused'],received=receipt['Received'],
                              sha256=h.hexdigest())),flush=True)


if __name__=='__main__':
    if __debug__ and len(sys.argv)==3 and sys.argv[1]=='--four':
        exe = Path(sys.argv[2]).resolve(strict=True)
        for name,count in [('clean',0),('single',1),('spread',4)]:
            run(exe,exe,name,count,edits=4,stride=2)
        sys.exit(0)
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Use python checks/scatter.py BEFORE_EXE AFTER_EXE with assertions enabled')
    old,new = (Path(x).resolve(strict=True) for x in sys.argv[1:])
    for name,count in [('clean',0),('single',1),('boundary',2),('separate',2),
                       ('separate',4),('separate',8),('separate',16),('separate',32)]:
        run(old,new,name,count)
