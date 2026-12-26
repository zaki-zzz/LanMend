// Reproduce independent Ubuntu fixtures, paired on *every* deletion.
// Optional argument: a path to the trusted prior LanMend core.js (cd2da10).
"use strict";
const assert = require("node:assert/strict");
const crypto = require("node:crypto");
const path = require("node:path");
const seed = 0x5eedc0de;
const sizes = [1048576,1048577,1048589,1048699,1052673,1146885,1048607,1114115];
const kinds = ["noise","periodic","duplicates","mixed","zeros","noise","duplicates","periodic"];
const lengths = [1,2,3,7,15,16,17,31,64,127,255,511,1023,4095,8191,16383,16384,16385,24577,
  32767,32768,49151,65535,65536,65537,81921,96001,98303,98304,97,73,1025];

function fixture(index){
  const data=Buffer.alloc(sizes[index]);
  const kind=kinds[index];
  let x=seed ^ (index*0x9e3779b9);
  for(let i=0;i<data.length;i++){
    x ^= x<<13; x ^= x>>>17; x ^= x<<5;
    if(kind==="periodic")data[i]=i*13+i%17*71;
    else if(kind==="zeros")data[i]=i%65537===0 ? i>>>16 : 0;
    else data[i]=x;
  }
  if(kind==="duplicates"){
    const n=131071;
    for(let j=1;j<7;j++)data.set(data.subarray(32771,32771+n),j*n);
  }
  if(kind==="mixed"){
    data.copy(data,98317,0,98317);
    for(let j=600001;j<800001;j++)data[j]=j%37;
  }
  return data;
}

function remove(data,cuts){
  const parts=[];
  let at=0;
  for(const [start,count] of cuts){
    assert.ok(start>=at && count>0 && start+count<=data.length);
    parts.push(data.subarray(at,start));
    at=start+count;
  }
  return new Blob([...parts,data.subarray(at)]);
}

async function run(){
  let old;
  if(process.argv[2]){
    require(path.resolve(process.argv[2]));
    old=globalThis.LanRescue;
  }
  require("../rescue/core.js");
  const current=globalThis.LanRescue;
  assert.notEqual(old,current);
  const rows=[];
  for(let index=0;index<sizes.length;index++){
    const raw=fixture(index), original=new Blob([raw]);
    const record=await current.pack(original);
    assert.equal(record.sha256,crypto.createHash("sha256").update(raw).digest("hex"));
    if(old)assert.deepEqual(await old.pack(original),record);
    async function compare(api,cuts){
      const {output}=await api.recover(record,[remove(raw,cuts)]);
      if(!output)return false;
      assert.ok(Buffer.from(await output.arrayBuffer()).equals(raw),"unexpected output");
      return true;
    }
    for(let k=0;k<lengths.length;k++){
      const length=lengths[(k+7*index)%lengths.length], end=raw.length-length;
      const at=[0,1,end,end-1,16379,65539,524289,209719+(k*7993)%310001][k%8];
      const cut=[at,length];
      const ok=await compare(current,[cut]);
      assert.ok(ok,JSON.stringify({index,cut}));
      rows.push({index,k,sha256:record.sha256,cut,ok,prior:old?await compare(old,[cut]):null});
    }
    if(index<4){
      const invalid=[[[3,98305]],[[16381,100000]],[[raw.length-131073-7,131073]],
        [[1,37],[524289,59]],[[0,16385],[raw.length-97,71]],[[16383,32769],[131079,19]]];
      for(const cuts of invalid)assert.equal(await compare(current,cuts),false);
    }
  }
  const prior=old?rows.filter(r=>r.prior).length:null;
  console.log(JSON.stringify({seed:"0x"+seed.toString(16),node:process.version,
    complete:rows.length,prior,overLimitRefused:12,multipleRefused:12,
    priorTail:old?rows.filter(r=>r.k%8===2&&r.prior).length:null}));
  if(process.env.LANMEND_SHOW_CASES==="1")console.log(JSON.stringify(rows));
}
run().catch(error=>{console.error(error);process.exitCode=1;});
