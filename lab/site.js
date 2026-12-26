"use strict";
const $ = id => document.getElementById(id);
const path = "lanmend-demo-v1";
const idx = Array.from({length: 16}, (_, i) => i);
const params = new URLSearchParams(location.search);
let zh = params.has("zh") || (!params.has("en") && navigator.language.startsWith("zh"));
const t = (en, cn) => zh ? cn : en;
const parts = idx.map(i => {
  const part = document.createElement("span");
  part.textContent = String(i+1).padStart(2,"0");
  $("blocks").append(part);
  return part;
});
const digest = async buf => Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", buf)),
  b => b.toString(16).padStart(2,"0")).join("");
const words = Array.from(document.querySelectorAll("[data-zh]"), n => [n, n.innerHTML]);
const fmt = blocks => (blocks*64)+" KiB";
let db, busy = false, failed = "", current;
function openDB() {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(path,1);
    req.onupgradeneeded = () => req.result.createObjectStore("sample");
    req.onsuccess = () => resolve(req.result);
    req.onerror = req.onblocked = () => reject(new Error("storage"));
  });
}
// The checkpoint and its bytes commit together. Never expose the next step before completion.
function transaction(write, operation) {
  return new Promise((resolve, reject) => {
    const tx = db.transaction("sample",write ? "readwrite" : "readonly");
    const request = operation(tx.objectStore("sample"));
    tx.oncomplete = () => resolve(request && request.result);
    tx.onabort = () => reject(new Error("storage"));
  });
}
function save(state, changed) {
  state.meta.version = crypto.randomUUID();
  return transaction(true, store => {
    store.put(state.meta, "meta");
    for (const i of changed) store.put(state.data[i], i);
  });
}
async function inspect() {
  const requests = [];
  await transaction(false, store => {
    for (const key of ["meta", ...idx]) requests.push(store.get(key));
  });
  const [meta, ...data] = requests.map(req => req.result);
  if (!meta && data.every(x => !x)) return {meta:{phase:"empty",fresh:[]}, data:[], types:idx.map(()=>"empty")};
  if (!meta || !Array.isArray(meta.fresh) || !["seed","pause","ready","repair","done"].includes(meta.phase))
    throw new Error("storage");
  const types = await Promise.all(idx.map(async i => {
    const bytes = data[i];
    if (!bytes) return "empty";
    if (!(bytes instanceof Uint8Array) || bytes.length !== sample.size || await digest(bytes) !== sample.hashes[i])
      return "bad";
    return meta.fresh.includes(i) ? "fresh" : "valid";
  }));
  const state = {meta,data,types};
  if (meta.phase === "pause" && types.slice(0,8).some(x => x !== "valid")) meta.phase = "seed";
  if (meta.phase === "done" && types.some(x => x === "bad" || x === "empty")) meta.phase = "repair";
  if (meta.phase === "done") await whole(state);
  return state;
}
async function whole(state) {
  const bytes = new Uint8Array(16*sample.size);
  for (const i of idx) bytes.set(state.data[i],i*sample.size);
  if (await digest(bytes) !== sample.sha256) throw new Error("hash");
}
async function download(i) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(),20000);
  try {
    const res = await fetch("lab/blocks/"+String(i).padStart(2,"0")+".bin",
      {cache:"no-store",credentials:"omit",redirect:"error",signal:controller.signal});
    if (res.status !== 200) throw new Error("network");
    const bytes = new Uint8Array(await res.arrayBuffer());
    if (bytes.length !== sample.size || await digest(bytes) !== sample.hashes[i]) throw new Error("hash");
    return bytes;
  } finally {
    clearTimeout(timer);
  }
}
const needs = state => idx.filter(i => ["empty","bad"].includes(state.types[i]));
function render(state) {
  const {meta,types} = state;
  const phase = meta.phase;
  const done = phase === "done", paused = phase === "pause";
  const count = type => types.filter(x => x === type).length;
  const missing = needs(state).length;
  const valid = count("valid"), fresh = count("fresh"), bad = count("bad");
  for (const i of idx) parts[i].className = types[i];
  $("stage").textContent = (valid+fresh)+" / 16";
  $("legend").replaceChildren();
  for (const [kind, label] of [["valid",t("Saved","已存")],["bad",t("Damaged","损坏")],
      ["empty",t("Missing","缺失")],["fresh",t("Received","新收")]]) {
    const tag = document.createElement("span");
    const dot = document.createElement("i");
    dot.className = kind;
    tag.append(dot,label+" "+count(kind));
    $("legend").append(tag);
  }
  $("choices").hidden = !paused;
  $("choices").disabled = busy;
  $("clear").hidden = phase === "empty" && !failed;
  $("clear").disabled = busy || !db;
  $("full").hidden = !done;
  $("metrics").hidden = !done;
  $("metrics").replaceChildren();
  if (done) {
    for (const [label,value] of [[t("Reused","复用"),fmt(valid)],[t("Received","新收"),fmt(fresh)],
        [t("Above clean run","比无损多收"),fmt(fresh-8)]]) {
      const item = document.createElement("div");
      const n = document.createElement("b");
      n.textContent = value;
      item.append(label,n);
      $("metrics").append(item);
    }
  }
  const [caption, action] = {
    empty: [t("Download half a 1 MiB public sample, choose an edit, then reload and repair it. No personal files needed.",
              "先下载 1 MiB 公开样本的一半，选择改动方式，再刷新并恢复。无需提供自己的文件。"),
            t("Receive the first 512 KiB →","接收前 512 KiB →")],
    seed: [t("Each block stays in this browser after verification. The first pass stops after eight.",
             "每块校验后保存在本机浏览器中，接收 8 块后暂停。"),t("Continue to halfway →","继续接收到一半 →")],
    pause: [t("Eight blocks are saved. Edit the browser copy, then reload to check what can be reused.",
              "已保存 8 块。改动只影响浏览器里的样本副本。刷新后会逐块核验。"),
            t("Apply and reload ↻","应用并刷新 ↻")],
    ready: [t("Rechecked after reload. "+valid+" saved blocks passed. "+bad+" failed. Fetch only what is missing or damaged.",
              "刷新后重新校验，"+valid+" 块可复用，"+bad+" 块损坏。只补缺少或损坏的块。"),
            t("Resume · ","恢复 · ")+fmt(missing)],
    repair: [t("Rechecking the saved blocks before requesting the rest.","先核对已保存的分块，再请求剩余部分。"),
             t("Continue · ","继续 · ")+fmt(missing)],
    done: [t("The assembled 1 MiB sample passed SHA-256. Counts show verified file data since the halfway pause.",
             "合并的 1 MiB 样本通过 SHA-256 校验。下方统计从半程暂停后复用与新收的文件数据量。"),
           t("Try another pattern","换种分布再试")]
  }[phase];
  $("caption").textContent = caption;
  $("run").disabled = busy || !db;
  $("run").textContent = busy ? t("Working…","处理中…") : action;
  $("hash").textContent = t("Expected SHA-256 · ","预期 SHA-256 · ")+sample.sha256;
  $("status").textContent = failed ? ({
    storage:t("Allow browser storage or try another browser. You can still use the desktop guide.","请允许浏览器存储或更换浏览器，也可以直接使用桌面指南。"),
    hash:t("Checksum failed. Unverified data will not count. Retry or clear the sample.","校验失败。未通过的数据不计入结果。请重试或清空样本。"),
    busy:t("The sample is open in another tab. Retry here once it finishes.","另一个标签页正在操作样本，请稍后重试。"),
    stale:t("Progress changed in another tab. The latest state is shown.","其他标签页已更新进度，当前已显示最新状态。"),
    network:t("Download interrupted. Verified blocks are saved. Check your connection and try again.","下载中断。已校验的分块会保留，请检查连接后重试。")
  })[failed] : done ? t("✓ Whole file verified","✓ 整份文件校验通过") : "";
}
async function receive(state, first) {
  const {meta, data, types} = state;
  meta.phase = first ? "seed" : "repair";
  for (const i of needs(state)) {
    if (first && i >= 8) break;
    data[i] = await download(i);
    if (!first && !meta.fresh.includes(i)) meta.fresh.push(i);
    types[i] = first ? "valid" : "fresh";
    await save(state,[i]);
    render(state);
  }
  if (!first) await whole(state);
  meta.phase = first ? "pause" : "done";
  await save(state,[]);
}
async function step(op) {
  if (busy) return;
  busy = true;
  const previousError = failed;
  failed = "";
  render(current);
  try {
    if (!db) {
      if (!window.isSecureContext || !navigator.locks || !crypto.randomUUID) throw new Error("storage");
      db = await openDB();
    }
    await navigator.locks.request(path,{ifAvailable:true},async lock => {
      if (!lock) throw new Error("busy");
      if (op === "clear") {
        const latest = await transaction(false, store => store.get("meta"));
        if (previousError !== "storage" && latest?.version !== current.meta.version) {
          current = await inspect();
          throw new Error("stale");
        }
        await transaction(true, store => store.clear());
        current = await inspect();
        return;
      }
      const saved = await inspect();
      const stale = current.meta.version !== saved.meta.version;
      current = saved;
      if (op === "load") return;
      if (stale) throw new Error("stale");
      switch (saved.meta.phase) {
        case "done":
          await transaction(true, store => store.clear());
          current = await inspect();
          break;
        case "empty":
        case "seed":
          await receive(saved, true);
          break;
        case "pause": {
          const mode = document.querySelector("input[name=mode]:checked").value;
          const targets = mode === "clean" ? [] : mode === "one" ? [0,0,0,0] : [0,2,4,6];
          targets.forEach((part,i) => {saved.data[part][4096+i] ^= 1});
          saved.meta.phase = "ready";
          await save(saved, [...new Set(targets)]);
          // Do not allow a second click while navigating to the saved state.
          current = await inspect();
          location.reload();
          return;
        }
        default:
          await receive(saved, false);
      }
      current = await inspect();
    });
  } catch (e) {
    failed = ["storage","hash","busy","stale"].includes(e.message) ? e.message :
      (e.name === "AbortError" || e instanceof TypeError) && db ? "network" : "storage";
  } finally {
    busy = false;
    render(current);
  }
}
function language() {
  document.documentElement.lang = zh ? "zh-CN" : "en";
  document.title = t("LanMend · Resume after both apps restart","LanMend · 两端重启后接着传");
  for (const [n,en] of words) n.innerHTML = zh ? n.dataset.zh : en;
  $("lang").textContent = zh ? "English" : "简体中文";
  $("lang").hidden = false;
  $("rescue").href="rescue/"+t("?en","?zh");
  $("repair").href="repair/"+t("?en","?zh")+"&spots";
  $("move").href="move/"+t("?en","?zh");
  for (const id of ["trial","lan","full"]) $(id).href = "trial/"+t("?en","?zh")+(id==="trial"?"":"#lan");
  render(current);
}
$("lang").onclick = () => {
  zh = !zh;
  history.replaceState(null,"",(zh?"?zh":"?en")+location.hash);
  language();
};
$("run").onclick = () => step("run");
$("clear").onclick = () => step("clear");
current = {meta:{phase:"empty",fresh:[]},data:[],types:idx.map(()=>"empty")};
language();
step("load");
