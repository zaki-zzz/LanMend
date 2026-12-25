"""Windows beta.3 release. Run with Python 3.11+ in a disposable work directory."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from hashlib import file_digest
import subprocess as sp
import json,os,sys
from concurrent.futures import ThreadPoolExecutor

def digest(path):
    with path.open("rb") as h:
        return file_digest(h,"sha256").hexdigest()

def run(root,archive):
    if os.name != "nt" or sys.flags.optimize:
        raise RuntimeError("Run on Windows with assertions enabled")
    assert digest(archive)=="a5b807c4901d0fe09cc575362b7017400ca22302657e0d8eb27d91309a5ab0a3"
    with ZipFile(archive) as z:
        exe=Path(z.extract("Relay.exe",root))
    src=root/"sample.bin"
    dest=root/"copy.bin"
    kept=root/"changed.bin"
    env=dict(os.environ,APPDATA=str(root),LOCALAPPDATA=str(root))
    def transfer(mode,blocked=False):
        args=dict(env=env,cwd=root,creationflags=sp.CREATE_NO_WINDOW)
        proc=sp.Popen([exe,"send",src,"127.0.0.1"],stdout=sp.PIPE,stderr=sp.DEVNULL,**args)
        with ThreadPoolExecutor(1) as pool:
            try:
                code=pool.submit(proc.stdout.readline).result(30)
                assert code
                got=sp.run([exe,mode,dest],input=code,capture_output=True,timeout=100,**args)
                if blocked:
                    assert got.returncode and b"choose an unused destination" in got.stderr.lower(),got.stderr[-100:]
                    print("Occupied name refused")
                    return
                assert got.returncode==0,got.stderr[-100:]
                row={k.lower():v for k,v in json.loads(got.stdout).items()}
                print(mode,{k:v for k,v in row.items() if isinstance(v,int)},flush=True)
                return row
            finally:
                if proc.poll() is None:
                    proc.terminate()
                proc.wait(10)
                proc.stdout.close()
    half=128*1024**2
    block=bytes(range(256))*4095
    with src.open("xb") as h:
        for i in range(256):
            h.write(i.to_bytes(256,"little")+block)
    original=digest(src)
    assert transfer("trial-pause")["bytes"]==half and not dest.exists()
    assert (root/"RelayLab"/"tasks.db").is_file()
    def toggle():
        with src.open("r+b") as h:
            for i in range(32):
                h.seek(i*4194304)
                b=h.read(1)[0]
                h.seek(-1,1)
                h.write(bytes([b^1]))
    toggle()
    changed=digest(src)
    assert original!=changed
    result=transfer("resume")
    assert digest(dest)==changed and result["reused"]==0 and result["received"]==2*half
    toggle()
    assert digest(src)==original
    transfer("resume",blocked=True)
    assert digest(dest)==changed
    dest.rename(kept)
    result=transfer("resume")
    assert digest(dest)==original and digest(kept)==changed
    assert result["reused"]==result["received"]==half
    print("PASS: both versions preserved")

if __name__=="__main__":
    with TemporaryDirectory(dir=Path.cwd()) as tmp:
        run(Path(tmp), Path(sys.argv[1]))
