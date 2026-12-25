"""Only kills processes created by this test. Loopback only."""
import threading,tempfile,subprocess as sp,time,pathlib as pl,json,sys,os
exe=str(pl.Path(sys.argv[1]).resolve())
def run(mb,mode):
    with tempfile.TemporaryDirectory(dir=pl.Path.cwd()) as tmp:
        root=pl.Path(tmp)
        env=dict(os.environ,HOME=tmp,APPDATA=tmp,XDG_CONFIG_HOME=tmp)
        src=root/'input'
        with src.open('wb') as f:
            for i in range(mb):
                f.write(i.to_bytes(4,'little')+b'x'*(1048576-4))
        dst=root/'output'
        procs=[]
        done=threading.Event()
        peaks={}
        cpu={}
        def sample():
            import psutil
            while not done.wait(.02):
                for proc in list(procs):
                    try:
                        ps=psutil.Process(proc.pid)
                        with ps.oneshot():
                            t=ps.cpu_times()
                            cpu[proc.pid]=t.user+t.system
                            peaks[proc.pid]=max(peaks.get(proc.pid,0),ps.memory_info().rss)
                    except psutil.NoSuchProcess:pass
        monitor=threading.Thread(target=sample,daemon=True)
        if os.environ.get("RELAY_PROFILE"):monitor.start()
        def launch(*args):
            p=sp.Popen([exe,*args],env=env,stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.PIPE)
            procs.append(p)
            return p
        def send():
            p=launch('send',src,'127.0.0.1')
            code=p.stdout.readline()
            if not code:raise RuntimeError(p.stderr.read())
            return p,code
        def get(code):
            p=launch('resume',dst)
            p.stdin.write(code);p.stdin.flush()
            return p
        try:
            start=time.perf_counter()
            s,code=send()
            r=get(code)
            while True:
                line=r.stderr.readline()
                if not line or not line[:1].isdigit():raise RuntimeError(line)
                if int(line.split()[0])>=mb*524288+(16777216 if mode in ('flip','paired') else 0):break
            if mode in ('both','sender','damage','changed','flip','paired'):s.kill();s.wait()
            if mode!='sender':r.kill()
            r.communicate(timeout=45)
            assert not dst.exists()
            if mode in ('flip','paired'):
                chunks=sorted(root.glob('.relay-*/[0-9]*'),key=lambda f:int(f.name))
                # Normalize both post-crash snapshots to the same 52 MiB prefix.
                assert mb==100 and [int(f.name) for f in chunks[:13]]==list(range(13))
                with src.open('rb') as ref:
                    for chunk in chunks[:13]:
                        assert chunk.read_bytes()==ref.read(4*1024*1024)
                for chunk in chunks[13:]:
                    chunk.unlink()
                if mode=='flip':
                    with chunks[0].open('r+b') as f:
                        f.seek(4096)
                        f.write(b'a'*32)
            if mode=='damage':
                next(root.glob('.relay-*/[0-9]*')).write_bytes(b'damage')
            if mode=='changed':
                with src.open('r+b') as f:f.write(b'revised')
            t=time.perf_counter()
            if mode!='receiver':s,code=send()
            p=get(code)
            data,err=p.communicate(timeout=600)
            assert p.returncode==0,err[-300:]
            end=time.perf_counter()
            receipt=json.loads(data)
            assert (receipt['Reused']==0 if mode=='changed' else receipt['Reused']>0)
            if mode in ('paired','flip'):
                assert receipt['Received']==(52 if mode=='flip' else 48)*1048576
            assert receipt['Received']+receipt['Reused']==src.stat().st_size
            assert sp.check_output([exe,'verify',src])==sp.check_output([exe,'verify',dst])
            done.set()
            if monitor.is_alive():monitor.join()
            if peaks:
                receipt.update(sampled_peak_process_mib=round(max(peaks.values())/2**20,1),
                               sampled_cpu_s=round(sum(cpu.values()),2),
                               effective_mib_s=round(receipt['Received']/2**20/(end-t),2))
            print(json.dumps(dict(mib=mb,mode=mode,recovery_s=round(end-t,3),total_s=round(end-start,3),**receipt)),flush=True)
        finally:
            done.set()
            for p in procs:
                if p.poll() is None:p.kill()
                p.wait()
for case in sys.argv[2:]:
    mb,mode=case.split(':')
    run(int(mb),mode)

