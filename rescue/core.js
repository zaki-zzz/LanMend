// LanMend recovery page v1. All offsets are zero-based. No input is executed.
"use strict";
globalThis.LanRescue=(()=>{
  const BLOCK=16384, LANES=6, MIN=1048576, MAX=256*MIN, BATCH=64;
  function check(condition,code="record"){ if(!condition)throw Error(code); }
  const valid=n=>Number.isSafeInteger(n) && n>=MIN && n<=MAX;
  const hex=b=>Array.from(b,x=>x.toString(16).padStart(2,"0")).join("");
  async function sha(data){
    check(globalThis.crypto?.subtle,"crypto");
    return new Uint8Array(await crypto.subtle.digest("SHA-256",data));
  }
  async function sum(data){return hex(await sha(data));}
  function encode(bytes){
    let s="";
    for(let j=0;j<bytes.length;j+=16384)s+=String.fromCharCode(...bytes.subarray(j,j+16384));
    return btoa(s);
  }
  function decode(s,n){
    check(typeof s==="string" && s.length===4*Math.ceil(n/3));
    let raw;
    try{raw=atob(s);}catch{throw Error("record");}
    check(raw.length===n && btoa(raw)===s);
    return Uint8Array.from(raw,c=>c.charCodeAt(0));
  }
  function parse(r){
    check(r?.version===1 && valid(r.size) && typeof r.sha256==="string" && /^[a-f0-9]{64}$/.test(r.sha256));
    const n=Math.ceil(r.size/BLOCK);
    return {n,hashes:decode(r.hashes,32*n),parity:decode(r.parity,BLOCK*LANES)};
  }
  const piece=(a,i)=>a.subarray(i*BLOCK,(i+1)*BLOCK);
  function xor(target,src){
    for(let j=0;j<src.length;j++)target[j]^=src[j];
  }
  // Keep Web Crypto jobs and temporary reads bounded even for the largest file.
  async function batch(ids,fn,progress){
    for(let k=0;k<ids.length;k+=BATCH){
      await Promise.all(ids.slice(k,k+BATCH).map(fn));
      if(progress)progress(Math.min(k+BATCH,ids.length),ids.length);
    }
  }
  const ids=n=>Array.from({length:n},(_,i)=>i);
  async function pack(file,progress){
    check(file instanceof Blob && valid(file.size),"size");
    const raw=new Uint8Array(await file.arrayBuffer());
    check(raw.length===file.size,"read");
    const n=Math.ceil(raw.length/BLOCK);
    const hashes=new Uint8Array(32*n), parity=new Uint8Array(BLOCK*LANES);
    await batch(ids(n),async i=>{
      const data=piece(raw,i);
      xor(piece(parity,i%LANES),data);
      hashes.set(await sha(data),i*32);
    },progress);
    return {version:1,size:raw.length,sha256:await sum(raw),hashes:encode(hashes),parity:encode(parity)};
  }
  async function recover(record,copies,progress){
    const {n,hashes,parity}=parse(record), {size,sha256}=record;
    check(Array.isArray(copies) && copies.length>=1 && copies.length<=2 &&
      copies.every(f=>f instanceof Blob && f.size<=size),"copies");
    const [first,second]=copies;
    const raw=new Uint8Array(size);
    const source=new Uint8Array(n);
    async function matches(i,bytes){
      const digest=await sha(bytes);
      return digest.every((v,j)=>hashes[32*i+j]===v);
    }
    const all=ids(n);
    // First reuse complete verified blocks. The last digest uses the true length.
    for(let k=0;k<n;k+=BATCH){
      const stop=Math.min(k+BATCH,n),end=Math.min(stop*BLOCK,size);
      if(k*BLOCK<first.size)raw.set(new Uint8Array(await first.slice(k*BLOCK,end).arrayBuffer()),k*BLOCK);
      await Promise.all(all.slice(k,stop).map(async i=>{
        const part=piece(raw,i), begin=i*BLOCK, finish=begin+part.length;
        if(finish<=first.size && await matches(i,part))source[i]=1;
        else if(second && finish<=second.size){
          const bytes=new Uint8Array(await second.slice(begin,finish).arrayBuffer());
          if(bytes.length===part.length && await matches(i,bytes)){
            part.set(bytes);source[i]=2;
          }
        }
        if(source[i])xor(piece(parity,i%LANES),part);
      }));
      if(progress)progress(stop,n);
    }
    const bad=all.filter(i=>!source[i]), lanes=ids(LANES).map(()=>[]);
    for(const i of bad)lanes[i%LANES].push(i);
    // A clean suffix loss of six blocks can touch seven blocks. In the
    // colliding lane, bytes beyond the short final block are already solved.
    // Try an intact prefix of the earlier block for the overlap. Accept this
    // pair only after BOTH digests match, with no mutations on failure.
    async function joinTail(lane,group){
      const [i,j]=lane;
      if(lane.length!==2 || j!==n-1)return null;
      const last=piece(raw,j), start=i*BLOCK, overlap=last.length;
      if(overlap===BLOCK)return null;
      const residual=piece(parity,group);
      for(const [k,copy] of copies.entries()){
        if(copy.size<start+overlap || copy.size>=start+BLOCK)continue;
        const prefix=new Uint8Array(await copy.slice(start,start+overlap).arrayBuffer());
        if(prefix.length!==overlap)continue;
        const full=residual.slice(), tail=residual.slice(0,overlap);
        full.set(prefix);xor(tail,prefix);
        if(await matches(i,full) && await matches(j,tail)){
          piece(raw,i).set(full);last.set(tail);
          return {group,overlap,copy:k};
        }
      }
      return null;
    }
    const fixed=[],remaining=[],needed=[];
    let joined=null;
    for(const [group,lane] of lanes.entries()){
      if(lane.length>1){
        const pair=await joinTail(lane,group);
        if(pair){
          joined=pair;fixed.push(...lane);
          continue;
        }
        remaining.push(...lane);
        // The earliest block has maximal length. Leave it for parity, request
        // the rest (including a possible short tail). No guesses or writes.
        needed.push(...lane.slice(1));
      }else if(lane.length===1){
        const i=lane[0], dst=piece(raw,i), data=piece(parity,i%LANES);
        check(data.subarray(dst.length).every(x=>x===0));
        dst.set(data.subarray(0,dst.length));
        check(await matches(i,dst));
        source[i]=3;fixed.push(i);
      }else check(piece(parity,group).every(x=>x===0));
    }
    for(const list of [fixed,remaining,needed])list.sort((a,b)=>a-b);
    const neededBytes=needed.reduce((a,i)=>a+piece(raw,i).length,0);
    const borrowed=all.filter(i=>source[i]===2);
    let output=null;
    if(!remaining.length){
      check(await sum(raw)===sha256);
      output=new Blob([raw],{type:"application/octet-stream"});
    }
    return {output,bad,fixed,remaining,borrowed,needed,neededBytes,lanes,joined};
  }
  return Object.freeze({BLOCK,LANES,MIN,MAX,pack,recover,sum,parse});
})();
