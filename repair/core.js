// Fixed offsets and manifest field names match the desktop sender in engine.go.
"use strict";
globalThis.LanRepair = (()=>{
  const BLOCK = 4 * 1024 * 1024, LIMIT = 256 * 1024 * 1024;
  const MAX_RUNS=512, MAX_REQUEST=16384;
  // Only ASCII keys, integers and lowercase hex occur in validated requests.
  const encodedSize=value=>JSON.stringify(value).length;
  const fail = code => { throw new Error(code); };
  const hex = s => typeof s === "string" && /^[0-9a-f]{64}$/.test(s);
  const count = size => Math.ceil(size / BLOCK);
  const length = (size,i) => Math.min(BLOCK,size-i*BLOCK);
  const portion = (file,i) => file.slice(i*BLOCK,(i+1)*BLOCK);
  const validSize = size => Number.isSafeInteger(size) && size>0 && size<=LIMIT;
  async function digest(buffer){
    if(!globalThis.crypto?.subtle)fail("crypto");
    const hash=await crypto.subtle.digest("SHA-256",buffer);
    return Array.from(new Uint8Array(hash),n=>n.toString(16).padStart(2,"0")).join("");
  }
  function identity(input){
    if(!input || !validSize(input.Size) || !hex(input.Sum))fail("map");
    return {Size:input.Size,Sum:input.Sum};
  }
  function manifest(input){
    const id=identity(input), b=input.Blocks;
    if(!Array.isArray(b) || b.length!==count(id.Size) || !Array.from(b).every(hex))fail("map");
    return {...id,Blocks:[...b]};
  }
  function request(input){
    const id=identity(input), indices=input.Indices;
    if(!Array.isArray(indices) || !indices.length || indices.length>count(id.Size))fail("request");
    let last=-1;
    for(const i of indices){
      if(!Number.isSafeInteger(i) || i<=last || i>=count(id.Size))fail("request");
      last=i;
    }
    const r={...id,Indices:[...indices]};
    if(!Object.hasOwn(input,"Spots"))return r;
    const list=input.Spots;
    if(!Array.isArray(list) || !list.length || list.length>indices.length)fail("request");
    let prior=-1, available=MAX_RUNS;
    r.Spots=[];
    for(const entry of list){
      const {Block,Runs,Kept}=entry??{};
      if(!indices.includes(Block) || Block<=prior || !hex(Kept) ||
         !Array.isArray(Runs) || !Runs.length || Runs.length>available)fail("request");
      prior=Block;
      available-=Runs.length;
      const n=length(id.Size,Block), runs=[];
      let end=-1;
      for(const pair of Runs){
        if(!Array.isArray(pair) || pair.length!==2)fail("request");
        const [start,len]=pair;
        // End is exclusive. Adjacent spans must be encoded as a single run.
        if(!Number.isSafeInteger(start) || !Number.isSafeInteger(len) ||
           start<=end || len<1 || len>=n || start+len>n)fail("request");
        end=start+len;
        runs.push([start,len]);
      }
      r.Spots.push({Block,Runs:runs,Kept});
    }
    if(encodedSize(r)>MAX_REQUEST)fail("request");
    return r;
  }
  const total=(size,list)=>list.reduce((n,i)=>n+length(size,i),0);
  async function scan(file){
    if(!validSize(file?.size))fail("size");
    const raw=await file.arrayBuffer(), Blocks=[];
    for(let i=0;i<count(raw.byteLength);i++){
      Blocks.push(await digest(new Uint8Array(raw,i*BLOCK,length(raw.byteLength,i))));
    }
    return {Size:raw.byteLength,Sum:await digest(raw),Blocks};
  }
  async function inspect(input,files){
    const m=manifest(input);
    if(!Array.isArray(files) || files.length!==1 && files.length!==2)fail("copies");
    const copies=[...files];
    for(const f of copies)if(!Number.isSafeInteger(f?.size)||f.size<0||f.size>m.Size)fail("copies");
    const missing=[], masks=[], exclusive=[0,0];
    for(const [i,expected] of m.Blocks.entries()){
      let mask=0;
      for(const [j,file] of copies.entries()){
        const piece=portion(file,i);
        if(piece.size===length(m.Size,i) && await digest(await piece.arrayBuffer())===expected)mask|=1<<j;
      }
      masks.push(mask);
      if(!mask)missing.push(i);
      if(mask===1 || mask===2)exclusive[mask-1]+=length(m.Size,i);
    }
    return {masks,missing,exclusive,bytes:total(m.Size,missing)};
  }
  // Derive a compact, reproducible layout from complete aligned copies only.
  // No byte values from either copy go into the request. One continuous change
  // costs one run. Stop early on alternating differences or misplaced files.
  function differences(a,b){
    const runs=[];
    let i=0;
    while(i<a.length){
      if(a[i]===b[i]){i++;continue;}
      if(runs.length===MAX_RUNS)return null;
      const start=i++;
      while(i<a.length && a[i]!==b[i])i++;
      runs.push([start,i-start]);
    }
    return runs;
  }
  function keptDigest(data,runs){
    const kept=data.slice();
    for(const [start,len] of runs)kept.fill(0,start,start+len);
    return digest(kept);
  }
  const runBytes=runs=>runs.reduce((n,p)=>n+p[1],0);
  const smallSize=r=>total(r.Size,r.Indices)-(r.Spots??[]).reduce((n,s)=>
    n+length(r.Size,s.Block)-runBytes(s.Runs),0);
  async function proposal(m,copies,missing){
    if(!missing.length)return null;
    const base={Size:m.Size,Sum:m.Sum,Indices:missing};
    if(copies.length!==2)return base;
    const candidates=[];
    for(const Block of missing){
      const n=length(m.Size,Block);
      const pair=copies.map(f=>portion(f,Block));
      if(pair.some(p=>p.size!==n))continue;
      const [a,b]=await Promise.all(pair.map(async p=>new Uint8Array(await p.arrayBuffer())));
      if(a.length!==n || b.length!==n)fail("changed");
      const Runs=differences(a,b);
      if(!Runs?.length)continue;
      const saved=n-runBytes(Runs);
      if(saved<=0)continue;
      const entry={Block,Runs,Kept:await keptDigest(a,Runs)};
      const gain=saved-encodedSize(entry)-1;
      if(gain>0)candidates.push({entry,gain});
    }
    // Prefer larger net savings. Use block order on the wire and as a tie break.
    candidates.sort((a,b)=>b.gain-a.gain || a.entry.Block-b.entry.Block);
    let available=MAX_RUNS;
    const Spots=[];
    for(const {entry} of candidates){
      if(entry.Runs.length>available || encodedSize({...base,Spots:[...Spots,entry]})>MAX_REQUEST)continue;
      Spots.push(entry);
      available-=entry.Runs.length;
    }
    Spots.sort((a,b)=>a.Block-b.Block);
    const r={...base,Spots};
    return Spots.length && smallSize(r)+encodedSize(r)<total(m.Size,missing)+encodedSize(base)?r:base;
  }
  async function prepare(input,files){
    const m=manifest(input), copies=[...files];
    const gap=await inspect(m,copies);
    return {gap,offer:await proposal(m,copies,gap.missing)};
  }
  async function suggest(input,files){
    return (await prepare(input,files)).offer;
  }
  // All-or-nothing fallback preserves an unambiguous, header-free patch.
  // In particular, both copies may contain the same wrong byte outside a run.
  async function snapshot(file,r){
    if(file?.size!==r.Size)fail("original");
    const raw=await file.arrayBuffer();
    if(raw.byteLength!==r.Size || await digest(raw)!==r.Sum)fail("original");
    for(const {Block,Runs,Kept} of r.Spots??[]){
      const part=new Uint8Array(raw,Block*BLOCK,length(r.Size,Block));
      if(await keptDigest(part,Runs)!==Kept)
        return {raw,bytes:total(r.Size,r.Indices),fallback:true};
    }
    return {raw,bytes:smallSize(r),fallback:false};
  }
  async function quote(file,input){
    const {bytes,fallback}=await snapshot(file,request(input));
    return {bytes,fallback};
  }
  async function createPatch(file,input,agreedBytes){
    const r=request(input);
    const {raw,bytes,fallback}=await snapshot(file,r);
    if((r.Spots || agreedBytes!==undefined) && agreedBytes!==bytes)fail("price");
    const parts=[];
    for(const i of r.Indices){
      const spot=!fallback && r.Spots?.find(s=>s.Block===i);
      if(spot){
        for(const [start,len] of spot.Runs)parts.push(new Uint8Array(raw,i*BLOCK+start,len));
      }else parts.push(new Uint8Array(raw,i*BLOCK,length(r.Size,i)));
    }
    return new Blob(parts,{type:"application/octet-stream"});
  }
  async function assemble(input,files,patch=null){
    const m=manifest(input), copies=[...files];
    const {masks,bytes,missing}=await inspect(m,copies);
    let spots=[];
    if(!bytes && patch)fail("patchSize");
    if(bytes && patch?.size!==bytes){
      if(!patch || !Number.isSafeInteger(patch.size) || patch.size<=0 || patch.size>=bytes)fail("patchSize");
      const r=await proposal(m,copies,missing);
      if(!r.Spots || smallSize(r)!==patch.size)fail("patchSize");
      spots=r.Spots;
    }
    const raw=new Uint8Array(m.Size);
    let cursor=0;
    for(const [i,mask] of masks.entries()){
      const n=length(m.Size,i), spot=spots.find(s=>s.Block===i);
      let chunk;
      if(mask)chunk=new Uint8Array(await portion(copies[mask & 1 ? 0 : 1],i).arrayBuffer());
      else if(spot){
        chunk=new Uint8Array(await portion(copies[0],i).arrayBuffer());
        const len=runBytes(spot.Runs);
        const delta=new Uint8Array(await patch.slice(cursor,cursor+len).arrayBuffer());
        if(delta.length!==len || chunk.length!==n)fail("changed");
        let j=0;
        for(const [start,width] of spot.Runs){
          chunk.set(delta.subarray(j,j+width),start);
          j+=width;
        }
        cursor+=len;
      }else{
        chunk=new Uint8Array(await patch.slice(cursor,cursor+n).arrayBuffer());
        cursor+=n;
      }
      if(chunk.byteLength!==n || await digest(chunk)!==m.Blocks[i])fail(mask?"changed":"patch");
      raw.set(chunk,i*BLOCK);
    }
    if(cursor!==(patch?.size??0))fail("patchSize");
    if(await digest(raw)!==m.Sum)fail("final");
    return new Blob([raw],{type:"application/octet-stream"});
  }
  return Object.freeze({BLOCK,LIMIT,manifest,request,total,scan,inspect,prepare,suggest,smallSize,quote,createPatch,assemble});
})();
