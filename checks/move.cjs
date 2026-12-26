// Exercise the calculator offline. Use the same playwright-core as trial.yml.
const {chromium}=require("playwright-core");
const assert=require("node:assert/strict");
const {pathToFileURL}=require("node:url");
const path=require("node:path");
const fs=require("node:fs");

(async()=>{
 const browser=await chromium.launch({channel:process.env.BROWSER_CHANNEL||undefined,headless:true});
 try{
  const page=await browser.newPage();
  const errors=[];
  page.on("pageerror",e=>errors.push(e.message));
  page.setDefaultTimeout(5000);
  const base=pathToFileURL(path.resolve(__dirname,"../move/index.html")).href;
  const q=s=>page.locator(s);
  const union=JSON.parse(fs.readFileSync(path.resolve(__dirname,"two-places.json"))).windows;
  const single=JSON.parse(fs.readFileSync(path.resolve(__dirname,"save-elsewhere.json"))).windows;
  for(const width of [1100,375,320]){
    await page.setViewportSize({width,height:980});
    await page.goto(base+(width===1100?"?en":"?zh"));
    assert.equal(await q("#grid button").count(),64);
    assert.equal(await q("#grid .both").count(),7);
    assert.equal(await q("#required").textContent(),"32");
    assert.equal(await q("#result.stop").count(),1);
    assert.equal(await q("#raw").getAttribute("href"),"../checks/two-places.json");
    await q("#more").click();
    assert.equal(await q("#result.stop").count(),0);
    for(let i=0;i<2;i++)await q("#grid button").nth(27).click();
    assert.ok(await q("#raw").isHidden());
    await q("#language").click();
    await page.reload();
    assert.equal(await q("#required").textContent(),"36");
    assert.equal(await q("#result.stop").count(),1);
    for (const [name,bytes] of [["clean",single.receipts.clean.received],["broken",single.receipts.repair.received],["both",union.receipt.Received]]){
      await q('[data-set="'+name+'"]').click();
      assert.equal(await q("#required").textContent(),String(bytes/1048576));
      await q("#enough").click();
      assert.equal(await q("#budget").inputValue(),String(bytes/1048576));
      assert.equal(await q("#result.stop").count(),0);
      assert.ok(await page.evaluate(()=>document.body.scrollWidth<=innerWidth));
    }
    console.log("Checkpoint explorer OK",width);
  }
  await page.goto(base+"?blocks="+"0".repeat(64)+"&cap=256");
  assert.equal(await q("#result.stop").count(),1);
  await page.goto(base+"?blocks="+"3".repeat(64)+"&cap=0");
  assert.equal(await q("#required").textContent(),"0");
  assert.equal(await q("#result.stop").count(),0);
  await q("#walk").click();
  const [download]=await Promise.all([page.waitForEvent("download",{timeout:25000}),q("#fixture").click()]);
  const hash=require("node:crypto").createHash("sha256");
  for await(const bytes of await download.createReadStream())hash.update(bytes);
  assert.equal(hash.digest("hex"),union.checksum);
  assert.equal(download.suggestedFilename(),"sample-256MiB.bin");
  await download.delete();
  assert.deepEqual(errors,[]);
 }finally{await browser.close()}
})();
