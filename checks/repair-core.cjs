// Run with Node 22+: node checks/repair-core.cjs. No browser or network needed.
"use strict";
const assert = require("node:assert/strict");
const {createHash} = require("node:crypto");
require("../repair/core.js");
const api = globalThis.LanRepair;
const B = 4 * 1024 * 1024;
const sha = bytes => createHash("sha256").update(bytes).digest("hex");
const file = (...pieces) => new File(pieces, "sample.bin");
const bytes = async blob => Buffer.from(await blob.arrayBuffer());
const request = (map, Indices) => ({Size:map.Size, Sum:map.Sum, Indices});

function validation() {
  assert.equal(api.BLOCK, B);
  assert.equal(api.LIMIT, 256 * 1024 * 1024);
  const map = {Size:2*B+13, Sum:"a".repeat(64), Blocks:["1","2","3"].map(x => x.repeat(64))};
  const valid = request(map, [0,2]);
  assert.deepEqual(api.request(valid), valid);
  assert.equal(api.total(valid.Size, valid.Indices), B+13);
  for (const Size of [0, -1, 1.5, "1", NaN, Infinity, api.LIMIT+1]) {
    assert.throws(() => api.manifest({...map, Size}), {message:"map"});
    assert.throws(() => api.request({...valid, Size}), {message:"map"});
  }
  for (const Sum of [undefined, 1, "f".repeat(63), "g".repeat(64), "A".repeat(64)]) {
    assert.throws(() => api.manifest({...map, Sum}), {message:"map"});
    assert.throws(() => api.request({...valid, Sum}), {message:"map"});
  }
  for (const Blocks of [null, [], new Array(3), [map.Sum, map.Sum, "xyz"], [...map.Blocks, map.Sum]]) {
    assert.throws(() => api.manifest({...map, Blocks}), {message:"map"});
  }
  for (const Indices of [null, {}, [], new Array(1), ["0"], [false], [-1], [0.5], [NaN],
                         [Infinity], [3], [0,3], [1,1], [2,0], [0,2,1], [0,1,2,3]]) {
    assert.throws(() => api.request({...valid, Indices}), {message:"request"});
  }
}

async function smallFiles() {
  await assert.rejects(api.scan(file()), {message:"size"});
  await assert.rejects(api.scan({size:api.LIMIT+1}), {message:"size"});
  for (const n of [1, 63, 64, 65, 117, 4096]) {
    const original = Buffer.alloc(n, 31);
    const source = file(original), bad = file(Buffer.alloc(n, 32));
    const map = await api.scan(source);
    assert.deepEqual(map, {Size:n, Sum:sha(original), Blocks:[sha(original)]});
    const patch = await api.createPatch(source, request(map, [0]));
    assert.deepEqual(await bytes(await api.assemble(map, [bad], patch)), original);
    assert.deepEqual(await bytes(await api.assemble(map, [source])), original);
    assert.deepEqual((await api.inspect(map, [file()])).missing, [0]);
  }
}

async function masksAndTruncation() {
  // All 16 assignments of a full block and short tail to A, B, both or neither.
  const head = file(Buffer.alloc(B, 11)), bad = file(Buffer.alloc(B, 12));
  const tail = Buffer.from("a short tail!");
  const source = file(head, tail);
  const map = await api.scan(source);
  assert.deepEqual(map.Blocks, [sha(await bytes(head)), sha(tail)]);
  for (let h = 0; h < 4; ++h) {
    for (let t = 0; t < 4; ++t) {
      const copies = [1,2].map(flag => file(h & flag ? head : bad, t & flag ? tail : Buffer.alloc(tail.length)));
      const expected = {masks:[h,t], missing:[], exclusive:[0,0], bytes:0};
      [h,t].forEach((mask, i) => {
        const length = i ? tail.length : B;
        if (mask === 0) {
          expected.missing.push(i);
          expected.bytes += length;
        } else if (mask !== 3) {
          expected.exclusive[mask-1] += length;
        }
      });
      assert.deepEqual(await api.inspect(map, copies), expected);
      if ((h === 1 && t === 2) || (h === 2 && t === 1)) {
        const output = await api.assemble(map, copies);
        assert.deepEqual(await bytes(output), await bytes(source));
      }
    }
  }
  for (const size of [B-1, B, B+1, source.size-1]) {
    const truncated = file(source.slice(0, size));
    const plan = await api.inspect(map, [truncated]);
    assert.deepEqual(plan.missing, size < B ? [0,1] : [1]);
    assert.equal(plan.bytes, size < B ? map.Size : tail.length);
  }
}

async function repeatedBlocks() {
  const block = file(Buffer.alloc(B, 19)), other = file(Buffer.alloc(B, 23));
  const tail = Buffer.from([7,9,11]);
  const source = file(block, block, tail), copy = file(other, block);
  const map = await api.scan(source);
  assert.equal(map.Blocks[0], map.Blocks[1]);
  const plan = await api.inspect(map, [copy]);
  assert.deepEqual(plan.missing, [0,2]);
  const patch = await api.createPatch(source, request(map, plan.missing));
  assert.equal(patch.size, B+3);
  assert.deepEqual(await bytes(patch), Buffer.concat([await bytes(block), tail]));
  assert.deepEqual(await bytes(await api.assemble(map, [copy], patch)), await bytes(source));
}

async function rejection() {
  const source = file(Buffer.from([1,2,3])), bad = file(Buffer.from([1,2,4]));
  const map = await api.scan(source);
  for (const copies of [[], [null], [bad,bad,bad], [file(source, bad)]]) {
    await assert.rejects(api.inspect(map, copies), {message:"copies"});
  }
  for (const wrong of [bad, file(), file(source,bad)]) {
    await assert.rejects(api.createPatch(wrong, request(map, [0])), {message:"original"});
  }
  await assert.rejects(api.createPatch(source, request(map, [1])), {message:"request"});
  for (const patch of [null, file(), source.slice(1), file(source,bad)]) {
    await assert.rejects(api.assemble(map, [bad], patch), {message:"patchSize"});
  }
  await assert.rejects(api.assemble(map, [source], file()), {message:"patchSize"});
  await assert.rejects(api.assemble(map, [bad], bad), {message:"patch"});
  await assert.rejects(api.assemble({...map, Sum:"0".repeat(64)}, [source]), {message:"final"});
  // Simulate a local copy changing between the plan and the assembly read.
  let reads = 0;
  const changed = {size:source.size, slice:() => ++reads === 1 ? source : bad};
  await assert.rejects(api.assemble(map, [changed]), {message:"changed"});
}

(async () => {
  validation();
  await smallFiles();
  await masksAndTruncation();
  await repeatedBlocks();
  await rejection();
  console.log("Offline repair OK: 16 masks, complementary copies, repeated blocks, tails and rejection checks.");
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
