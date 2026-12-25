// Run with Node, playwright-core and Playwright Chromium. Set BROWSER_CHANNEL=msedge for Edge.
// 本地回归测试。仅使用临时样本，不提交反馈。
const { chromium } = require("playwright-core");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { pathToFileURL } = require("node:url");

async function test() {
  const browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || undefined });
  const directory = fs.mkdtempSync(path.join(os.tmpdir(), "lanmend-test-"));
  let sample = path.join(directory, "sample.bin");
  try {
    const page = await browser.newPage({viewport:{width:360,height:780},locale:"en"});
    const errors = [], network = [];
    page.setDefaultTimeout(15000);
    page.on("pageerror", e => errors.push(e.message));
    page.on("request", r => { if (/^https?:/.test(r.url())) network.push(r.url()); });
    const form = fs.readFileSync(path.resolve(__dirname, "../.github/ISSUE_TEMPLATE/quick5.yml"), "utf8");
    const choices = [...form.matchAll(/options: (\[.*\])/g)].map(m => JSON.parse(m[1]));
    const systems = ["Windows","macOS","Linux"];
    assert.deepEqual(choices[0], systems.flatMap(s => systems.map(t => s+" → "+t)));
    assert.equal(choices[1].length,9);
    const base = pathToFileURL(path.resolve(__dirname, "../trial/index.html")).href;
    const item = id => page.locator("#" + id);
    const fits = async () => assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    const decision = async pattern => assert.match(await item("decision").textContent(), pattern);
    const fill = async (a, b) => {
      await item("saved-count").fill(String(a));
      await item("new-count").fill(String(b));
    };
    const check = async file => {
      await item("sample").setInputFiles(file);
      await page.waitForFunction(() => !document.getElementById("sample").disabled);
    };

    await page.goto(base + "?zh#receiver");
    assert(await item("receiver-steps").isVisible());
    assert(await item("quick").isHidden());
    assert.equal(await item("quick-link").getAttribute("href"),"?zh&quick");
    await page.goto(base + "?en&quick&extra=private#sender");
    assert(await item("quick-sender").isVisible());
    assert(await item("quick-receiver").isHidden());
    assert.equal(await item("guide-url").inputValue(),"https://zaki-zzz.github.io/LanMend/trial/?en&quick#receiver");
    assert.equal(await page.locator("h1:visible").count(),1);
    assert.equal(await page.locator("#quick-report a").getAttribute("href"),"https://github.com/zaki-zzz/LanMend/issues/new?template=quick5.yml");
    await page.waitForFunction(() => window.scrollY === 0);
    assert.equal(await page.locator(".downloads a:visible").count(),3);
    assert(await item("local").isHidden());
    await fits();
    const download = page.waitForEvent("download");
    await item("make").click();
    await (await download).saveAs(sample);
    assert.equal(fs.statSync(sample).size,268435456);

    await item("receiver").click();
    await item("quick-receiver").waitFor();
    assert(await item("quick-sender").isHidden());
    await item("language").click();
    assert.equal(await item("guide-url").inputValue(),"https://zaki-zzz.github.io/LanMend/trial/?zh&quick#sender");
    assert.equal(await item("full-link").getAttribute("href"),"?zh");
    await fits();
    const half = 134217728;
    await fill(half,half);
    assert(await item("restarted").isDisabled());
    await decision(/先核对/);
    const output = await item("run-name").inputValue();
    assert.match(output, /^run-[0-9a-f]{8}\.bin$/);
    // A byte-perfect previous download must not qualify under its original name.
    await check(sample);
    assert.match(await item("sample-status").textContent(), /文件名不符/);
    assert(await item("restarted").isDisabled());
    const received = path.join(directory, output);
    fs.renameSync(sample, received);
    sample = received;
    await check(sample);
    assert.equal(await item("saved-count").inputValue(),"");
    await fill(half,half);
    await decision(/请勾选/);
    await item("restarted").check();
    await decision(/已核对且各/);
    await item("language").click();
    await decision(/Verified 128/);
    assert(choices[1].some(x => x.startsWith("Verified 128 + 128 MiB /")));
    await fill(0,half*2);
    assert(!(await item("restarted").isChecked()));
    await decision(/No bytes reused.*folder/);
    await item("restarted").check();
    await decision(/Full retransfer/);
    await fill(half-1,half+1);
    assert(!(await item("restarted").isChecked()));
    await item("restarted").check();
    await decision(/Other counts/);
    for (const invalid of ["", "-1", "1.0", "1e3", "134,217,728", "128000000", "134217729"]) {
      await fill(invalid,half);
      await decision(/Check both/);
    }
    await fill(half,half);
    await decision(/Confirm the restart/);
    await item("restarted").check();
    await decision(/Verified 128/);
    const fd = fs.openSync(sample,"r+");
    try { fs.writeSync(fd,Buffer.from([0]),0,1,268435455); } finally { fs.closeSync(fd); }
    await check(sample);
    assert.match(await item("sample-status").textContent(),/differ in MiB 256/);
    assert(!(await item("restarted").isChecked()));
    assert(await item("restarted").isDisabled());
    assert.equal(await item("new-count").inputValue(),"");
    await decision(/Check the received/);
    fs.truncateSync(sample, half*2-1);
    await check(sample);
    assert.match(await item("sample-status").textContent(),/Size mismatch/);
    assert.equal(await item("run-name").inputValue(), output);
    await item("new-run").click();
    assert.notEqual(await item("run-name").inputValue(), output);
    assert(await item("restarted").isDisabled());
    assert.equal(await item("sample-status").textContent(),"");
    assert(!page.url().includes(output));
    assert(!(await item("guide-url").inputValue()).includes(output));
    assert(!(await page.locator("#quick-report a").getAttribute("href")).includes(output));
    await page.setViewportSize({width:1280,height:960});
    await page.goto(base+"?zh&quick#receiver");
    assert(await item("quick-receiver").isVisible());
    await fits();
    assert.deepEqual(errors,[]);
    assert.deepEqual(network,[]);
    console.log("Both roles, handoff, languages, local-only checks, count categories and damaged files passed.");
  } finally {
    await browser.close();
    if (fs.existsSync(sample)) fs.unlinkSync(sample);
    fs.rmdirSync(directory);
  }
}
test().catch(error => { console.error(error); process.exitCode = 1; });
