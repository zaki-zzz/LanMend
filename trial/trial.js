"use strict";
const get = id => document.getElementById(id);
const release = "https://github.com/zaki-zzz/LanMend/releases/download/v0.1.0-beta.3/";
const archives = [
  [
    23492442,
    "a5b807c4901d0fe09cc575362b7017400ca22302657e0d8eb27d91309a5ab0a3",
    "Windows x64"
  ],
  [
    23476272,
    "69feb4411e4ba258d3a323c6a554a4bf6ab0539a2cffe2e958b190af95400225",
    "macOS arm64"
  ],
  [
    23492778,
    "ac864b6c159ab0d5647ffb590a8a8ed06cf6118cfb226b06ae1442c2bebe6081",
    "Linux x64 (glibc 2.35)"
  ]
];
const oldRelease = release.replace("beta.3", "beta.1");
for (const a of document.querySelectorAll("[data-file]")) {
  a.href = (a.dataset.file.endsWith(".mp4") ? oldRelease : release) + a.dataset.file;
}

let chinese = location.search === "?zh" || (!location.search && navigator.language.startsWith("zh"));
const text = (en, zh) => chinese ? zh : en;
const translated = [...document.querySelectorAll("[data-zh]")];
for (const el of translated) el.dataset.en = el.textContent;
const messages = new Map();
function status(id, en, zh, error = false) {
  messages.set(id, [en, zh]);
  get(id).textContent = text(en, zh);
  get(id).toggleAttribute("data-error", error);
}

function timer(id) {
  const box = get(id);
  const digits = document.createElement("span"), action = document.createElement("button");
  const reset = document.createElement("button"), bucket = document.createElement("small");
  reset.className = "reset";
  bucket.setAttribute("role", "status");
  box.append(digits, action, reset, bucket);
  let started = null, seconds = null, handle;
  function render() {
    const elapsed = started === null ? (seconds ?? 0) : (Date.now() - started) / 1000;
    const whole = Math.max(0, Math.floor(elapsed));
    digits.textContent = [Math.floor(whole / 60), whole % 60].map(x => String(x).padStart(2, "0")).join(":");
    action.textContent = started !== null ? text("Stop","停止") : seconds === null ? text("Start timer","开始计时") : text("Start again","重新计时");
    reset.textContent = text("Reset","重置");
    const name = id === "first" ? text("First transfer","首传") : text("Resume","续传");
    action.setAttribute("aria-label", name + " · " + action.textContent);
    reset.setAttribute("aria-label", name + " · " + reset.textContent);
    const range = elapsed < 30 ? text("Under 30 s","少于 30 秒") : elapsed <= 120 ? text("30–120 s","30–120 秒") : text("Over 120 s","超过 120 秒");
    bucket.textContent = seconds === null ? "" : name + " · " + (elapsed < 0 ? text("Clock changed, retry","时钟变化，请重试") : range);
  }
  action.onclick = () => {
    if (started === null) {
      seconds = null;
      started = Date.now();
      handle = setInterval(render, 250);
    } else {
      seconds = (Date.now() - started) / 1000;
      started = null;
      clearInterval(handle);
    }
    render();
  };
  reset.onclick = () => { started = seconds = null; clearInterval(handle); render(); };
  return render;
}
const clocks = [timer("first"), timer("second")];
function language() {
  get("web-repair").href = text("../?en#lab","../?zh#lab");
  document.documentElement.lang = text("en","zh-CN");
  document.title = text("LanMend · Desktop trial","LanMend · 桌面试用");
  get("language").textContent = text("简体中文","English");
  get("language").lang = text("zh-CN","en");
  for (const el of translated) el.textContent = text(el.dataset.en, el.dataset.zh);
  for (const [id, pair] of messages) get(id).textContent = text(...pair);
  for (const clock of clocks) clock();
}
get("language").onclick = () => { chinese = !chinese; language(); };
language();

const MiB = 1024 * 1024;
// Same 256 records as make_sample.py. Reuse the immutable payload for all records.
const payload = new Uint8Array(MiB - 256);
for (let i = 0; i < payload.length; ++i) payload[i] = i & 255;
get("make").onclick = () => {
  try {
    const body = new Blob([payload]), chunks = [];
    for (let i = 0; i < 256; ++i) {
      const header = new Uint8Array(256);
      header[0] = i;
      chunks.push(header, body);
    }
    const file = new Blob(chunks, {type:"application/octet-stream"});
    const anchor = document.createElement("a");
    const href = URL.createObjectURL(file);
    anchor.href = href;
    anchor.download = "sample-256MiB.bin";
    document.body.append(anchor);
    anchor.click();
    anchor.remove();
    setTimeout(() => URL.revokeObjectURL(href), 60000);
    status("made","Check the browser’s downloads for sample-256MiB.bin (256 MiB).","请在浏览器下载记录中确认 sample-256MiB.bin（256 MiB）。");
  } catch {
    status("made","Sample creation failed. Use the Python fallback in the text guide.","生成失败，请使用文字说明中的 Python 备选方案。",true);
  }
};

async function verifyArchive(file) {
  const candidates = archives.filter(([size]) => size === file.size);
  const fail = () => status("archive-status","No matching archive. Do not run it.","与发行包不符，请勿运行。",true);
  if (!candidates.length) return fail();
  if (!window.crypto?.subtle) return status("archive-status","Use HTTPS or compare SHA-256 manually.","请使用 HTTPS 页面或手动核对 SHA-256。",true);
  const hash = await crypto.subtle.digest("SHA-256", await file.arrayBuffer());
  const hex = [...new Uint8Array(hash)].map(v => v.toString(16).padStart(2,"0")).join("");
  const match = candidates.find(entry => hex === entry[1]);
  if (!match) return fail();
  status("archive-status",match[2] + " · SHA-256 matches the beta archive.",match[2] + " · SHA-256 与发行包一致。");
}

async function verifySample(file) {
  const meter = get("meter");
  if (file.size !== 256 * MiB) return status("sample-status","Size mismatch. Expected exactly 256 MiB.","大小不符，应为 256 MiB。",true);
  meter.value = 0;
  meter.hidden = false;
  const expected = new Uint8Array(MiB);
  expected.set(payload,256);
  for (let i = 0; i < 256; i++) {
    const bytes = new Uint8Array(await file.slice(i*MiB,(i+1)*MiB).arrayBuffer());
    if (bytes.length !== MiB) throw new Error("read failed");
    expected[0] = i;
    for (let j = 0; j < MiB; ++j) {
      if (bytes[j] !== expected[j]) return status("sample-status","Contents differ in MiB " + (i+1) + " of 256.","第 " + (i+1) + " MiB 内容不一致。",true);
    }
    meter.value = i+1;
  }
  status("sample-status","All 256 MiB match the generated sample.","256 MiB 逐字节核对一致。");
}
for (const [id,verify] of [["archive",verifyArchive],["sample",verifySample]]) {
  const input = get(id);
  input.onchange = async () => {
    const file = input.files[0];
    if (!file) return;
    input.disabled = true;
    status(id+"-status","Checking locally…","正在本地核对…");
    try {
      await verify(file);
    } catch {
      status(id+"-status","Could not read this file. Please retry.","读取失败，请重试。",true);
    } finally {
      if (id === "sample") get("meter").hidden = true;
      input.value = "";
      input.disabled = false;
    }
  };
}

function describeReceipt() {
  const values = ["saved-count", "new-count"].map(id => get(id).value.trim());
  if (values.includes("")) return status("ratio", "", "");
  const [saved, fresh] = values.map(Number);
  const total = 256 * MiB;
  if (values.some(s => !/^\d{1,9}$/.test(s)) || saved + fresh !== total)
    return status("ratio", "Enter whole bytes adding up to 268435456.", "请填写两个整数字节数，合计应为 268435456。", true);
  if (!saved) return status("ratio", "100% received · Full transfer, zero reuse.", "新收 100% · 全量重传，复用为零。");
  if (!fresh) return status("ratio", "0% received · All bytes reused.", "新收 0% · 全部复用。");
  const rate = fresh * 100 / total;
  const formatted = rate < 0.01 ? "<0.01" : rate > 99.99 ? ">99.99" : Number(rate.toFixed(2)).toString();
  status("ratio", formatted + "% newly received · " + saved + " bytes reused.",
    "新收 " + formatted + "% · 复用 " + saved + " 字节。");
}
for (const id of ["saved-count", "new-count"]) get(id).addEventListener("input", describeReceipt);

function chooseRole() {
  const active = location.hash === "#receiver" ? "receiver" :
    location.hash === "#sender" ? "sender" : null;
  if (!active && document.querySelector(".roles [aria-current]")) return;
  for (const role of ["sender", "receiver"]) {
    const chosen = role === (active || "sender");
    if (chosen) get(role).setAttribute("aria-current", "location");
    else get(role).removeAttribute("aria-current");
    get(role+"-steps").hidden = !chosen;
  }
}
window.addEventListener("hashchange", chooseRole);
chooseRole();
