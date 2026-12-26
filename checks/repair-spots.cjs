// node checks/repair-spots.cjs — deterministic offline fixtures, Node 22+.
"use strict";
const assert = require("node:assert/strict");
const {createHash} = require("node:crypto");
require("../repair/core.js");
const a = globalThis.LanRepair;
const B = 4194304, N = B + 1024;
const raw = Buffer.alloc(N);
for (let i = 0; i < N; i++) raw[i] = 1 + i % 251;
const blob = buf => new Blob([buf]);
const original = blob(raw);
const bytes = async b => Buffer.from(await b.arrayBuffer());
const sha = buf => createHash("sha256").update(buf).digest("hex");
function damage(...positions) {
  const copy = Buffer.from(raw);
  for (const i of positions) copy[i] ^= 1;
  return blob(copy);
}
function spot(Block, Runs) {
  const kept = Buffer.from(raw.subarray(Block * B, (Block + 1) * B));
  for (const [start, length] of Runs) kept.fill(0, start, start + length);
  return {Block, Runs, Kept:sha(kept)};
}
const first = spot(0, [[0,2], [B-1,1]]);
const last = spot(1, [[0,1], [1023,1]]);
const base = {Size:N, Sum:sha(raw), Indices:[0,1]};
const compact = {...base, Spots:[first,last]};

function invalidRequests() {
  assert.deepEqual(a.request(compact), compact);
  const bad = r => assert.throws(() => a.request(r));
  for (const Indices of [[1,0], [1,1], [-1], [0,2], [0], [1]]) bad({...compact, Indices});
  for (const Spots of [[last,first], [first,first], [{...first,Block:-1}], [{...last,Block:2}]])
    bad({...base, Spots});
  for (const Kept of [null, 0, "", "A".repeat(64), "g".repeat(64), "a".repeat(63)])
    bad({...base, Spots:[{...first,Kept}]});
  for (const Runs of [[], [[0]], [[1,1,1]], [[0,0]], [[-1,1]], [[2,-1]], [[1.5,1]],
    [[0,"1"]], [[2,1],[1,1]], [[2,2],[3,2]], [[1,2],[3,1]], [[0,B]], [[B,1]], [[B-1,2]]])
    bad({...base, Spots:[{...first,Runs}]});
  for (const Runs of [[[0,1024]], [[1023,2]]]) bad({...base, Spots:[{...last,Runs}]});
}

async function run() {
  invalidRequests();
  const m = await a.scan(original);
  assert.equal(await a.suggest(m, [damage(0),damage(B)]), null);
  const pair = [damage(0,1,B), damage(B-1,N-1)];
  assert.deepEqual(await a.suggest(m,pair), compact);
  const price = await a.quote(original,compact);
  assert.equal(price.fallback,false);
  assert.equal(price.bytes,5);
  const patch = await a.createPatch(original,compact,5);
  assert.deepEqual(await bytes(patch), Buffer.from([raw[0],raw[1],raw[B-1],raw[B],raw[N-1]]));
  assert.deepEqual(await bytes(await a.assemble(m,pair,patch)), raw);
  assert.deepEqual(await bytes(await a.assemble(m,pair.slice().reverse(),patch)), raw);
  for (const wrong of [4,6,"5",N]) await assert.rejects(a.createPatch(original,compact,wrong));
  await assert.rejects(a.createPatch(damage(7),compact,5));
  await assert.rejects(a.assemble(m,pair,blob(Buffer.alloc(5))));
  await assert.rejects(a.assemble(m,pair,patch.slice(0,4)));
  await assert.rejects(a.assemble(m,[damage(0,1,B,17),pair[1]],patch));

  // A truncated tail must travel in full. Round-trip both the mixed and legacy formats.
  const cut = [pair[0],pair[1].slice(0,N-1)];
  const mixed = await a.suggest(m,cut);
  assert.deepEqual(mixed, {...base,Spots:[first]});
  const part = await a.createPatch(original,mixed,1027);
  assert.deepEqual(await bytes(part),Buffer.concat([raw.subarray(0,2), raw.subarray(B-1)]));
  assert.deepEqual(await bytes(await a.assemble(m,cut,part)),raw);
  const legacy = await a.createPatch(original,base,N);
  assert.deepEqual(await bytes(await a.assemble(m,cut,legacy)),raw);
  await assert.rejects(a.assemble(m,cut,damage(23)));

  // Both copies agree on a wrong byte outside the runs. No partial approval can expand silently.
  const shared = [damage(0,1,B,17),damage(B-1,N-1,17)];
  const unsafe = await a.suggest(m,shared);
  assert.deepEqual(unsafe.Spots[0].Runs, first.Runs);
  assert.notEqual(unsafe.Spots[0].Kept, first.Kept);
  const full = await a.quote(original,unsafe);
  assert.equal(full.fallback,true);
  assert.equal(full.bytes,N);
  await assert.rejects(a.createPatch(original,unsafe,5));
  await assert.rejects(a.assemble(m,shared,patch));
  const restored = await a.createPatch(original,unsafe,N);
  assert.deepEqual(await bytes(restored),raw);
  assert.deepEqual(await bytes(await a.assemble(m,shared,restored)),raw);

  // A 117-byte tail is cheaper as a regular patch after counting request bytes.
  const tail=original.slice(0,117), tailMap=await a.scan(tail);
  const tiny=await a.suggest(tailMap,[damage(4).slice(0,117),damage(9).slice(0,117)]);
  assert.deepEqual(tiny,{Size:117,Sum:tailMap.Sum,Indices:[0]});
  await assert.rejects(a.createPatch(original,compact));
  const tooMany=Array.from({length:513},(_,i)=>[i*2,1]);
  assert.throws(()=>a.request({...base,Spots:[{...first,Runs:tooMany}]}));
  const dense = Buffer.from(raw);
  for (let i=0; i<B; i+=2) dense[i] ^= 1;
  assert.deepEqual(await a.suggest(m,[damage(1),blob(dense)]),{...base,Indices:[0]});
  assert.deepEqual(await a.suggest(m,[damage(B),damage(B)]),{...base,Indices:[1]});
  console.log("Sparse repair, shared damage fallback, mixed and legacy patches, and request validation OK");
}
run().catch(e => { console.error(e); process.exitCode = 1; });
