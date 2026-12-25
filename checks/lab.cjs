// Exercise the public sample from a same-origin loopback server. No feedback is sent.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const http = require("node:http");
const {chromium} = require("playwright-core");

const server = http.createServer((req, res) => {
  const name = new URL(req.url, "http://localhost").pathname.slice(1) || "index.html";
  if (!/^(index\.html|lab\/(site\.css|site\.js|sample\.js|blocks\/\d\d\.bin))$/.test(name)) {
    res.writeHead(404).end();
    return;
  }
  const mime = {html:"text/html",js:"text/javascript",css:"text/css",bin:"application/octet-stream"};
  res.setHeader("Content-Type", mime[name.split(".").pop()]);
  res.setHeader("Cache-Control","public,max-age=600");
  res.end(fs.readFileSync(name));
});
const suffix = /\/blocks\/(\d\d)\.bin$/;
const wait = p => p.locator("#run:enabled").waitFor({timeout:20000});
async function click(p) {
  await p.locator("#run").click();
  await wait(p);
}
async function reload(p) {
  await Promise.all([p.waitForEvent("load"),p.locator("#run").click()]);
  await wait(p);
}
async function check() {
  const remote = process.argv[2];
  if (!remote) await new Promise(resolve => server.listen(0,"127.0.0.1",resolve));
  const root = remote || "http://127.0.0.1:"+server.address().port+"/";
  const browser = await chromium.launch({channel:process.env.BROWSER_CHANNEL || undefined});
  try {
    const errors = [];
    for (const [test,invalid,reused,received] of [
      ["clean",[],512,512],["one",[0],448,576],["four",[0,2,4,6],256,768]
    ]) {
      const width = test==="one"?375:1140;
      const ctx = await browser.newContext({viewport:{width,height:920}});
      const p = await ctx.newPage();
      const hits = [];
      p.on("pageerror",e=>errors.push(e.message));
      ctx.on("request",req=>{
        const url = new URL(req.url());
        if(req.method()!=="GET" || url.origin!==new URL(root).origin) errors.push("unexpected request");
        const match = url.pathname.match(suffix);
        if (match) hits.push(+match[1]);
      });
      const shot = async stage => {
        assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
        if(process.env.LAB_SHOTS)
          await p.screenshot({path:process.env.LAB_SHOTS+"/"+test+"-"+stage+".png",fullPage:true});
      };
      await p.goto(root+"?en");
      await wait(p);
      assert.deepEqual(hits,[]);
      if(width===375)await p.locator("#lang").click();
      await shot("start");
      await click(p);
      assert.deepEqual(hits,[0,1,2,3,4,5,6,7]);
      assert.equal(await p.locator("#blocks .valid").count(),8);
      await p.reload();
      await wait(p);
      await p.locator('input[value="'+test+'"]').check();
      await shot("pause");
      await reload(p);
      assert.equal(await p.locator("html").getAttribute("lang"),width===375?"zh-CN":"en");
      assert.equal(await p.locator("#blocks .bad").count(),invalid.length);
      assert.deepEqual(hits,[0,1,2,3,4,5,6,7]);
      await shot("reload");
      await click(p);
      assert.deepEqual(hits.slice(8),[...invalid,8,9,10,11,12,13,14,15]);
      assert.deepEqual(await p.locator("#metrics b").allTextContents(),
        [reused,received,received-512].map(n=>n+" KiB"));
      assert.match(await p.locator("#status").textContent(),/✓/);
      await shot("done");
      await p.reload();
      await wait(p);
      assert.match(await p.locator("#status").textContent(),/✓/);
      assert.equal(hits.length,16+invalid.length);
      await p.locator("#clear").click();
      await wait(p);
      await p.reload();
      await wait(p);
      assert.equal(await p.locator("#blocks .empty").count(),16);
      console.log(test, "KiB reused",reused,"received",received);
      await ctx.close();
    }
    if(!remote) {
      const ctx=await browser.newContext();
      const p=await ctx.newPage();
      p.on("pageerror",err=>errors.push(err.message));
      await p.goto(root+"?en");
      await wait(p);
      const second = await ctx.newPage();
      await second.goto(root+"?en");
      await wait(second);
      let turns = 0;
      await p.route("**/blocks/03.bin",async route=>{
        if (++turns===1) await route.fulfill({status:200,body:Buffer.alloc(65536)});
        else await route.continue();
      });
      await click(p);
      assert.match(await p.locator("#status").textContent(),/Checksum failed/);
      assert.equal(await p.locator("#blocks .valid").count(),3);
      await click(second);
      assert.match(await second.locator("#status").textContent(),/another tab/);
      await click(p);
      await reload(p);
      await p.route("**/blocks/12.bin",r=>r.abort(),{times:1});
      await click(p);
      assert.match(await p.locator("#status").textContent(),/interrupted/);
      await p.reload();
      await wait(p);
      await click(p);
      assert.deepEqual(await p.locator("#metrics b").allTextContents(),["448 KiB","576 KiB","64 KiB"]);
      await ctx.close();
      console.log("Invalid response, stale tab, network interruption and retry verified");
    }
    assert.deepEqual(errors,[]);
  } finally {
    await browser.close();
    if(!remote)server.close();
  }
}
check().catch(e=>{console.error(e);server.close();process.exitCode=1});
