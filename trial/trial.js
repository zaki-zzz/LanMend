"use strict";
const get = id => document.getElementById(id);
const release = "https://github.com/zaki-zzz/LanMend/releases/download/v0.1.0-beta.5/";
const archives = [
  [
    23563906,
    "0c007ba6b8f6aef19332d696adcd937a0a96077d73ea263812d98132ed01426a",
    "Windows x64"
  ],
  [
    23454441,
    "da5988106dcd8cc4e3145c48d80d324d1d987c5129060e14b9e4b3096a52031c",
    "macOS arm64"
  ],
  [
    23555317,
    "5e97f0049f8b1362e72307d0328c5898e76310f0245290c9b4540da088641a51",
    "Linux x64 (glibc 2.35)"
  ]
];
const oldRelease = release.replace("beta.5", "beta.1");
for (const a of document.querySelectorAll("[data-file]")) {
  a.href = (a.dataset.file.endsWith(".mp4") ? oldRelease : release) + a.dataset.file;
}

let chinese = new URLSearchParams(location.search).has("zh") || (!location.search && navigator.language.startsWith("zh"));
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
// Build the guide from two fixed choices. Never forward the current URL or read the clipboard.
const copyGuide = get("copy-guide"), guideURL = get("guide-url");
let guideVersion = 0;
function updateGuide() {
  ++guideVersion;
  const receiving = get("receiver").hasAttribute("aria-current");
  copyGuide.textContent = receiving ? text("Copy sender guide link","复制发送端指南链接") :
    text("Copy receiver guide link","复制接收端指南链接");
  guideURL.value = "https://zaki-zzz.github.io/LanMend/trial/?" + text("en","zh") +
    (receiving ? "#sender" : "#receiver");
  guideURL.hidden = true;
  get("guide-status").textContent = "";
}
copyGuide.onclick = async () => {
  const version = ++guideVersion;
  guideURL.hidden = true;
  const result = get("guide-status");
  result.textContent = "";
  try {
    await navigator.clipboard.writeText(guideURL.value);
    if (version === guideVersion)
      result.textContent = text("Public guide link copied.","已复制公开指南链接。");
  } catch {
    if (version !== guideVersion) return;
    result.textContent = text("Copy the selected guide link manually.","请手动复制下方已选中的指南链接。");
    guideURL.hidden = false;
    guideURL.focus();
    guideURL.select();
  }
};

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
  updateGuide();
}
get("language").onclick = () => { chinese = !chinese; language(); };
language();

const MiB = 1024 * 1024;
// Same 256 records as make_sample.py. Reuse the immutable payload for all records.
const payload = new Uint8Array(MiB - 256);
for (let i = 0; i < payload.length; ++i) payload[i] = i & 255;
get("make").onclick = () => makeSample(false);
get("edit").onclick = () => makeSample(true);
function makeSample(edited) {
  try {
    const body = new Blob([payload]), chunks = [];
    for (let i = 0; i < 256; ++i) {
      const header = new Uint8Array(256);
      header[0] = edited && i === 0 ? 1 : i;
      chunks.push(header, body);
    }
    const file = new Blob(chunks, {type:"application/octet-stream"});
    const anchor = document.createElement("a");
    const href = URL.createObjectURL(file);
    anchor.href = href;
    anchor.download = edited ? "edited-256MiB.bin" : "sample-256MiB.bin";
    document.body.append(anchor);
    anchor.click();
    anchor.remove();
    setTimeout(() => URL.revokeObjectURL(href), 60000);
    if (edited) return status("edited","Check downloads for edited-256MiB.bin.","请在下载记录中确认 edited-256MiB.bin。");
    status("made","Check the browser’s downloads for sample-256MiB.bin (256 MiB).","请在浏览器下载记录中确认 sample-256MiB.bin（256 MiB）。");
  } catch {
    status(edited ? "edited" : "made","Sample creation failed. Use the Python fallback in the text guide.","生成失败，请使用文字说明中的 Python 备选方案。",true);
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

async function verifySample(file, edited = false) {
  const result = edited ? "changed-status" : "sample-status";
  const meter = get("meter");
  if (file.size !== 256 * MiB) return status(result,"Size mismatch. Expected exactly 256 MiB.","大小不符，应为 256 MiB。",true);
  if (!edited) meter.value = 0;
  if (!edited) meter.hidden = false;
  const expected = new Uint8Array(MiB);
  expected.set(payload,256);
  for (let i = 0; i < 256; i++) {
    const bytes = new Uint8Array(await file.slice(i*MiB,(i+1)*MiB).arrayBuffer());
    if (bytes.length !== MiB) throw new Error("read failed");
    expected[0] = edited && i === 0 ? 1 : i;
    for (let j = 0; j < MiB; ++j) {
      if (bytes[j] !== expected[j]) return status(result,"Contents differ in MiB " + (i+1) + " of 256.","第 " + (i+1) + " MiB 内容不一致。",true);
    }
    if (!edited) meter.value = i+1;
  }
  if (edited) return status(result,"Edited sample matches byte for byte.","改动版逐字节核对一致。");
  status(result,"All 256 MiB match the generated sample.","256 MiB 逐字节核对一致。");
}
for (const [id,verify] of [["archive",verifyArchive],["sample",verifySample],["changed",file => verifySample(file,true)]]) {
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
  updateGuide();
}
window.addEventListener("hashchange", chooseRole);
chooseRole();
