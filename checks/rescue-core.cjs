// Node 22+ · offline recovery vectors · 离线恢复测试
"use strict";
const assert = require("node:assert/strict");
const {createHash} = require("node:crypto");
require("../rescue/core.js");
const r = globalThis.LanRescue;
const B = 16384, L = 6, MIN = 1024 ** 2;
const sha = data => createHash("sha256").update(data).digest();
const blob = data => new Blob([data]);

// Independent bytewise reference. No parity padding enters the last digest.
function reference(src) {
  const parity = Buffer.alloc(L * B), sums = [];
  for (let i = 0; i < src.length; i++) parity[i % parity.length] ^= src[i];
  for (let i = 0; i < src.length; i += B) sums.push(sha(src.subarray(i, i + B)));
  return {version:1, size:src.length, sha256:sha(src).toString("hex"),
    hashes:Buffer.concat(sums).toString("base64"), parity:parity.toString("base64")};
}

const raw = Buffer.alloc(MIN + 37);
for (let i = 0; i < MIN; i++) raw[i] = (i * 29 + (i >>> 8) * 7 + (i >>> 14) * 13) & 255;
raw.copy(raw, 7 * B, B, 2 * B); // Identical blocks 1 and 7 share a lane.
raw.fill(0, 59 * B, 60 * B);
raw[MIN] = 42;
raw[raw.length - 1] = 253;
const original = blob(raw), record = reference(raw);
function damaged(...offsets) {
  const copy = Buffer.from(raw);
  for (const i of offsets) copy[i] ^= 0x80;
  return blob(copy);
}
function sequence(start, end) {
  return Array.from({length:end-start}, (_, i) => start + i);
}
async function check(copies, bad, remaining = [], expected = raw) {
  const out = await r.recover(expected === raw ? record : reference(expected), copies);
  assert.deepEqual(out.bad, bad);
  assert.deepEqual(out.fixed, bad.filter(i => !remaining.includes(i)));
  assert.deepEqual(out.remaining, remaining);
  if (remaining.length) return assert.equal(out.output, null);
  assert.ok(out.output instanceof Blob);
  assert.deepEqual(Buffer.from(await out.output.arrayBuffer()), expected);
}
async function noOutput(changes, copy) {
  let out;
  try { out = await r.recover({...record, ...changes}, [copy]); }
  catch { return; }
  assert.equal(out.output, null);
}
function flip(encoded, i) {
  const data = Buffer.from(encoded, "base64");
  data[i] ^= 1;
  return data.toString("base64");
}

async function checkTails() {
  // Seven incomplete blocks are recoverable when the repeated lane's missing
  // byte positions do not overlap. Rotate the collision across different lanes.
  for (const [last, tail] of [[64,1], [65,37], [66,B/2], [67,B-1], [68,B]]) {
    const src = Buffer.alloc(last*B + tail);
    for (let i = 0; i < src.length; i++) src[i] = ((i >>> 14)*19 + i*11) % 251 + 1;
    const first = last-L, cut = src.length-98304;
    const damagedBlocks = sequence(first,last+1), collision = [first,last];
    const prefix = blob(src.subarray(0,cut));
    await check([prefix], tail === B ? damagedBlocks.slice(1) : damagedBlocks, [], src);
    await check([prefix.slice(0,cut-1)], damagedBlocks, collision, src);
  }

  const cut = raw.length-98304, good = original.slice(0,cut);
  const bad = damaged(cut-1).slice(0,cut+1); // Longer than good, but wrong in the required prefix.
  const blocks = sequence(58,65);
  await check([bad], blocks, [58,64]);
  await check([bad,good], blocks);
  await check([good,bad], blocks);
  await check([bad.slice(0,cut),good], blocks);
  await check([good,bad.slice(0,cut)], blocks);
  await check([damaged(58*B+77,MIN+5)], [58,64], [58,64]);
  for (const i of [58,64]) await noOutput({hashes:flip(record.hashes, 32*i)}, good);
}

async function run() {
  assert.equal(r.BLOCK, B);
  assert.equal(r.LANES, L);
  assert.deepEqual(await r.pack(original), record);
  assert.deepEqual(await r.pack(original.slice(0, MIN)), reference(raw.subarray(0, MIN)));
  await check([original], []);
  await check([damaged(0, 1, B-1)], [0]);
  await check([damaged(6*B-1, 6*B)], [5,6]);
  await check([damaged(MIN-1, MIN, raw.length-1)], [63,64]);
  await check([damaged(B, 7*B)], [1,7], [1,7]);
  await check([damaged(0, 6*B, 7*B, 15*B)], [0,6,7,15], [0,6]);
  await check([new Blob([])], sequence(0,65), sequence(0,65));

  await checkTails();
  await check([original.slice(0, 59*B)], sequence(59,65));
  await check([original.slice(0, 59*B-1)], sequence(58,65));
  await check([original.slice(0, raw.length-1)], [64]);
  const x = damaged(0, B, 6*B, 7*B), y = damaged(B+1, 6*B+1, 9*B);
  await check([x,y], [1,6]);
  await check([y,x], [1,6]);
  await check([x,damaged(2*B, 8*B)], []);
  await check([x,x], [0,1,6,7], [0,1,6,7]);

  await noOutput({parity:flip(record.parity, 4*B)}, damaged(MIN));
  await noOutput({hashes:flip(record.hashes, 32*64)}, damaged(MIN));
  await noOutput({sha256:"0".repeat(64)}, original);
  await noOutput({sha256:"0".repeat(64)}, damaged(0));
  for (const size of [0, MIN-1]) await assert.rejects(async () => r.pack(original.slice(0,size)));
  const tooLong = new Blob([original,"X"]);
  for (const copies of [[], [original,original,original], [tooLong], [original,tooLong]]) {
    await assert.rejects(async () => r.recover(record, copies));
  }
  for (const changes of [{version:2}, {size:MIN-1}, {size:256*MIN+1}, {size:String(raw.length)},
    {size:MIN+0.5}, {sha256:"abcd"}, {hashes:record.hashes.slice(4)}, {parity:record.parity.slice(4)}]) {
    await assert.rejects(async () => r.recover({...record, ...changes}, [original]));
  }
  assert.deepEqual(record, reference(raw));
  console.log("Rescue vectors OK: pack, lanes, collisions, truncation, paired copies and rejection checks.");
}
run().catch(error => { console.error(error); process.exitCode = 1; });
