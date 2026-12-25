"""Deterministic folder pack and audit. No archive is extracted."""
import argparse,hashlib,json,os,stat,zipfile
from pathlib import Path
from collections import defaultdict
def files(root):
    if root.is_symlink() or not root.is_dir():raise ValueError(root)
    for p in sorted(root.rglob('*')):
        info=p.lstat()
        if p.is_symlink() or getattr(info,'st_file_attributes',0)&1024:raise ValueError('link: '+str(p))
        if p.is_dir():continue
        if not stat.S_ISREG(info.st_mode):raise ValueError(str(p))
        yield p.relative_to(root).as_posix(),p
def checksum(f,dest=None):
    h=hashlib.sha256()
    while True:
        data=f.read(1024*1024)
        if not data:return h.hexdigest()
        if dest:dest.write(data)
        h.update(data)
def pack(root,archive):
    if archive.resolve().is_relative_to(root.resolve()):raise ValueError('keep archive outside input')
    with zipfile.ZipFile(archive,'x',allowZip64=True) as z:
        for name,p in files(root):
            with p.open('rb') as src,z.open(zipfile.ZipInfo(name),'w',force_zip64=True) as dst:
                checksum(src,dst)
def audit(root,archive):
    left={}
    for k,p in files(root):
        with p.open('rb') as f:left[k]=checksum(f)
    right={}
    grouped=defaultdict(list)
    with zipfile.ZipFile(archive) as z:
        for item in z.infolist():
            if item.filename in right or item.compress_type!=zipfile.ZIP_STORED:raise ValueError(item.filename)
            with z.open(item) as f:right[item.filename]=checksum(f)
            grouped[right[item.filename]].append(item.filename)
    return dict(files=len(right),missing=sorted(left.keys()-right.keys()),extra=sorted(right.keys()-left.keys()),
                changed=sorted(k for k in left.keys()&right.keys() if left[k]!=right[k]),
                duplicates=[v for v in grouped.values() if len(v)>1])
if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('action',choices=['pack','audit'])
    a.add_argument('root',type=Path)
    a.add_argument('archive',type=Path)
    args=a.parse_args()
    if args.action=='pack':pack(args.root,args.archive)
    else:
        result=audit(args.root,args.archive)
        print(json.dumps(result))
        raise SystemExit(int(any(result[k] for k in ('missing','extra','changed'))))
