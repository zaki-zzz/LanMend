// Fixed offsets and manifest field names match the desktop sender in engine.go.
"use strict";
globalThis.LanRepair = (()=>{
  const BLOCK = 4 * 1024 * 1024, LIMIT = 256 * 1024 * 1024;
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
    return {...id,Indices:[...indices]};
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
  // The original holder must see the exact cost before exporting. Build the
  // patch from the same byte snapshot used for the whole-file hash.
  async function createPatch(file,input){
    const r=request(input);
    if(file?.size!==r.Size)fail("original");
    const raw=await file.arrayBuffer();
    if(await digest(raw)!==r.Sum)fail("original");
    const bytes=r.Indices.map(i=>new Uint8Array(raw,i*BLOCK,length(r.Size,i)));
    return new Blob(bytes,{type:"application/octet-stream"});
  }
  // No headers or paths from either party. The receiver derives offsets from
  // fresh verification, checks every patch block, then checks the full output.
  async function assemble(input,files,patch=null){
    const m=manifest(input), copies=[...files];
    const {masks,bytes}=await inspect(m,copies);
    if((patch?.size??0)!==bytes || (!bytes && patch))fail("patchSize");
    const raw=new Uint8Array(m.Size);
    let cursor=0;
    for(const [i,mask] of masks.entries()){
      const n=length(m.Size,i);
      let part;
      if(mask)part=portion(copies[mask & 1 ? 0 : 1],i);
      else {
        part=patch.slice(cursor,cursor+n);
        cursor+=n;
      }
      const chunk=await part.arrayBuffer();
      if(chunk.byteLength!==n || await digest(chunk)!==m.Blocks[i])fail(mask?"changed":"patch");
      raw.set(new Uint8Array(chunk),i*BLOCK);
    }
    if(await digest(raw)!==m.Sum)fail("final");
    return new Blob([raw],{type:"application/octet-stream"});
  }
  return Object.freeze({BLOCK,LIMIT,manifest,request,total,scan,inspect,createPatch,assemble});
})();
