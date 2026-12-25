import folder,sys,subprocess as sp,tempfile,os,time,json
from pathlib import Path
def run(exe):
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
        root=Path(tmp)
        src=root/'files';src.mkdir()
        for i in range(10000):
            (src/('%05d'%i)).write_bytes(i.to_bytes(4,'little')*1024)
        archive=root/'input.zip'
        t=time.perf_counter()
        folder.pack(src,archive)
        packed=time.perf_counter()
        dst=root/'received.zip'
        env=dict(os.environ,APPDATA=tmp,HOME=tmp,XDG_CONFIG_HOME=tmp)
        s=sp.Popen([exe,'send',archive,'127.0.0.1'],stdout=sp.PIPE,env=env)
        try:
            r=sp.run([exe,'receive',dst],input=s.stdout.readline(),capture_output=True,env=env,timeout=120,check=True)
        finally:
            s.kill();s.wait()
        received=time.perf_counter()
        result=folder.audit(src,dst)
        assert result['files']==10000 and not any(result[k] for k in ('missing','extra','changed','duplicates'))
        print(json.dumps(dict(pack_s=packed-t,transfer_s=received-packed,audit_s=time.perf_counter()-received,**json.loads(r.stdout),**result)),flush=True)
        (src/'00001').write_bytes(b'altered')
        (src/'00002').unlink()
        assert folder.audit(src,dst)['extra']==['00002']
        assert folder.audit(src,dst)['changed']==['00001']
if __name__=='__main__':run(str(Path(sys.argv[1]).resolve()))
