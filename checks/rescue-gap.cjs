// Node 22+ · True contiguous deletions, with the surviving suffix shifted left.
"use strict";
const assert = require("node:assert/strict");
require("../rescue/core.js");
const r = globalThis.LanRescue;
const B = 16384, W = 6 * B, MiB = 1024 * 1024;
const seed = 20261226;
let state = seed;
function next() {
  state ^= state << 13;
  state ^= state >>> 17;
  state ^= state << 5;
  return state >>> 0;
}

function cut(src, offset, count) {
  assert.ok(offset >= 0 && count > 0 && offset + count <= src.length);
  const copy = new Blob([src.subarray(0, offset), src.subarray(offset + count)]);
  assert.equal(copy.size, src.length - count);
  return copy;
}

let restored = 0;
async function fixture(src) {
  const record = await r.pack(new Blob([src]));
  async function verify(...gaps) {
    const copies = gaps.map(([offset,count]) => cut(src,offset,count));
    const label = "size=" + src.length + " cuts=" + JSON.stringify(gaps);
    const {output} = await r.recover(record,copies);
    assert.ok(output instanceof Blob, "missing output " + label);
    assert.equal(output.size,src.length,label);
    assert.ok(src.equals(Buffer.from(await output.arrayBuffer())), "wrong bytes " + label);
    restored++;
  }
  return {record,verify};
}

async function run() {
  const src = Buffer.alloc(MiB+137);
  for (let i=0; i<src.length; i++) src[i] = next() >>> 24;
  const {record,verify} = await fixture(src);
  await verify([0,1]);
  await verify([0,W]);                              // Six full blocks.
  await verify([B-1,2]);                           // One byte on each side.
  await verify([src.length-1,1]);
  await verify([src.length-139,76]);               // Ends inside the short final block.
  await verify([src.length-W,W]);                  // Unaligned truncation.
  await verify([17*B+123,W]);                      // Both edges share a lane.
  await verify([28*B-1,W-1]);
  await verify([src.length-W-19,W]);               // Only 19 bytes remain after the gap.

  // Other random intervals span at most six blocks, keeping the slow cases bounded.
  for (const n of [1,B-1,B,B+1,...Array.from({length:5},()=>1+next()%(W-B))]) {
    await verify([next()%(src.length-n+1),n]);
  }
  const left = [3*B+7,B+31], right = [29*B-5,2*B-7];
  await verify(left,right);
  await verify(right,left);
  await verify([9*B+3,B+41],[9*B+35,B+11]);        // Distinct, overlapping deletions.

  // One more byte creates a genuine overlap in the repeated lane.
  const tooLarge = cut(src,34*B,W+1);
  assert.equal((await r.recover(record,[tooLarge])).output,null);

  // The surviving prefix of the earlier block can be longer than the
  // final block, despite having a whole block to read in the shifted copy.
  const nearEnd=Buffer.alloc(MiB+5000);
  for(let j=0;j<nearEnd.length;j++)nearEnd[j]=next()>>>24;
  const shortTail=await fixture(nearEnd);
  for(const slack of [B-5000,B-4999,12000,B-2]){
    await shortTail.verify([58*B+Math.max(15000,slack+1),W-slack]);
  }
  const repeated = await fixture(Buffer.alloc(MiB+23).fill("XYZ12345"));
  await repeated.verify([13*B+9,B]);               // Phase unchanged after deletion.
  await repeated.verify([5*B+71,B+3]);             // Phase shifted after deletion.
  const zeros = await fixture(Buffer.alloc(MiB+1));
  await zeros.verify([12*B+37,2*B+1]);

  // A corrupt record may be rejected during parsing or during reconstruction.
  const copy = cut(src,12*B,111);
  const flip = (s,i) => {
    const buf = Buffer.from(s,"base64");
    buf[i] ^= 1;
    return buf.toString("base64");
  };
  for (const change of [{parity:flip(record.parity,0)}, {hashes:flip(record.hashes,32*12)},
                        {sha256:"0".repeat(64)}]) {
    let result;
    try { result = await r.recover({...record,...change},[copy]); }
    catch { continue; }
    if (result.output !== null) {
      assert.ok(src.equals(Buffer.from(await result.output.arrayBuffer())), "corrupt record emitted wrong bytes");
      assert.ok(!change.sha256, "output accepted despite wrong full-file digest");
    }
  }
  console.log("Rescue gaps OK: seed %d, %d exact recoveries, over-limit and corrupt records checked.",seed,restored);
}
run().catch(error => { console.error(error); process.exitCode = 1; });
