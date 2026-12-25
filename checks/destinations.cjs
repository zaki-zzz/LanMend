// Use two independent browser contexts. Exercise the published CLI between them.
// 两个浏览器上下文互相隔离。由正式发布的试用包完成本机传输。
const { chromium } = require("playwright-core");
const { execFileSync } = require("node:child_process");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { pathToFileURL } = require("node:url");

async function test() {
  const browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || undefined });
  const parent = fs.realpathSync(os.tmpdir());
  const root = fs.mkdtempSync(path.join(parent, "lanmend-paths-"));
  try {
    const sender = await browser.newPage();
    const receiver = await browser.newPage();
    const problems = [];
    for (const page of [sender, receiver]) {
      page.on("pageerror", e => problems.push(e.message));
      await page.route(/^https?:/, route => {
        problems.push("unexpected network request");
        return route.abort();
      });
    }
    const base = pathToFileURL(path.resolve(__dirname, "../trial/index.html")).href;
    await sender.goto(base + "?en&quick#sender");
    await receiver.goto(base + "?zh&quick#receiver");
    const item = id => receiver.locator("#" + id);
    const download = sender.waitForEvent("download");
    await sender.locator("#make").click();
    await (await download).saveAs(path.join(root, "sample-256MiB.bin"));
    const basename = await item("run-name").inputValue();
    assert.match(basename, /^run-[0-9a-f]{8}\.bin$/);
    const result = JSON.parse(execFileSync(process.env.PYTHON || "python",
      ["-B", path.join(__dirname, "destinations.py"), root, basename, ...process.argv.slice(2)],
      {timeout: 480000, encoding: "utf8"}));
    async function select(folder, file) {
      await item("sample").setInputFiles(path.join(root, folder, file));
      await receiver.waitForFunction(() => !document.getElementById("sample").disabled);
      assert.equal(await item("saved-count").inputValue(), "");
      assert.equal(await item("new-count").inputValue(), "");
      assert(!(await item("restarted").isChecked()));
    }
    async function enter(receipt) {
      assert(await item("restarted").isEnabled());
      await item("saved-count").fill(String(receipt.reused));
      await item("new-count").fill(String(receipt.received));
    }
    await select("接收 B", basename);
    await enter(result.receipts.folder);
    assert.match(await item("decision").textContent(), /未复用任何字节.*原文件夹/);
    await select("接收 A", "other.bin");
    assert.match(await item("sample-status").textContent(), /文件名不符/);
    assert(await item("restarted").isDisabled());
    await select("接收 A", basename);
    await enter(result.receipts.original);
    assert.match(await item("decision").textContent(), /请勾选/);
    // Simulate the last UI control only. No desktop session or user report is recorded.
    await item("restarted").check();
    assert.match(await item("decision").textContent(), /已核对且各/);
    await item("language").click();
    assert.match(await item("decision").textContent(), /Verified 128/);
    await select("control", basename);
    await enter(result.receipts.repair);
    assert.match(await item("decision").textContent(), /Confirm the restart/);
    await item("restarted").check();
    assert.match(await item("decision").textContent(), /Other counts/);
    assert(!(await item("guide-url").inputValue()).includes(basename));
    assert.deepEqual(problems, []);
    console.log(JSON.stringify({...result, browser:browser.version(),
      ui:{repair:"other-after-simulated-confirmation",folder:"no-reuse",name:"filename-mismatch",original:"128+128-after-simulated-confirmation"}}));
  } finally {
    await browser.close();
    const actual = fs.realpathSync(root);
    assert.equal(actual, root);
    assert.equal(path.dirname(actual), parent);
    assert.match(path.basename(actual), /^lanmend-paths-[a-zA-Z0-9]{6}$/);
    fs.rmSync(actual, {recursive:true, force:true, maxRetries:3});
  }
}
test().catch(error => { console.error(error.message); process.exitCode = 1; });
