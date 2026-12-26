// File exchanges between two separate offline browser contexts, no HTTP endpoint.
"use strict";
const {chromium}=require("playwright-core");
const assert=require("node:assert/strict");
const {readFile}=require("node:fs/promises");
const {createHash}=require("node:crypto");
const {pathToFileURL}=require("node:url");
const path=require("node:path");
const ref=require("./repair-reference.json");
const sha=data=>createHash("sha256").update(data).digest("hex");
const B=4194304, original=Buffer.alloc(3*B+117);
for(let i=0;i<original.length;i++)original[i]=(17*(i%251)+41*Math.floor(i/B)+11)%256;
const damaged=(...indexes)=>{
  const result=Buffer.from(original);
  for(const index of indexes)result[index]^=1;
  return result;
};
const a=damaged(0,original.length-1), b=damaged(2*B,original.length-2);
const url=pathToFileURL(path.resolve(__dirname,"../repair/index.html")).href;
const q=(p,id)=>p.locator("#"+id);
const click=(p,id)=>q(p,id).click();
const put=(p,id,buffer)=>q(p,id).setInputFiles({name:"test-"+id+(["map","request"].includes(id)?".json":".bin"),mimeType:"application/octet-stream",buffer});
async function get(p,id){
  const [d]=await Promise.all([p.waitForEvent("download"),click(p,id)]);
  const raw=await readFile(await d.path());
  await d.delete();
  return raw;
}
const ready=(p,id)=>q(p,id).waitFor({state:"visible"});
const noOverflow=async p=>assert.ok(await p.evaluate(()=>document.body.scrollWidth<=innerWidth));
const number=async p=>Number((await q(p,"bytes").textContent()).replaceAll(",",""));
async function bad(p,id){
  await click(p,id);
  await p.locator("#status.error").waitFor();
  assert.ok(await q(p,"verified").isHidden());
}
(async()=>{
  assert.equal(sha(original),ref.manifest.Sum);
  const browser=await chromium.launch({channel:process.env.BROWSER_CHANNEL||undefined,headless:true});
  try{
    const errors=[],network=[];
    async function offline(width){
      const ctx=await browser.newContext({viewport:{width,height:900},offline:true,acceptDownloads:true});
      const p=await ctx.newPage();
      p.setDefaultTimeout(12000);
      p.on("pageerror",e=>errors.push(e.message));
      p.on("console",e=>{if(e.type()==="error")errors.push(e.text());});
      p.on("request",r=>{if(/^https?:/.test(r.url()))network.push(r.url());});
      return p;
    }
    const s=await offline(1080),r=await offline(320);
    await r.goto(url+"?zh");
    await ready(r,"run");
    for(const mode of ["onlyA","onlyB","pair"]){
      await click(r,mode);await ready(r,"run");
      assert.equal(await number(r),ref[mode].bytes);
      assert.equal(await q(r,"deficit").textContent(),"缺块编号 "+ref[mode].missing.map(x=>"#"+x).join(", "));
      await click(r,"run");await ready(r,"save");
      const patch=await get(r,"saveSample");
      assert.equal(sha(patch),ref[mode].sha256);
      assert.deepEqual(await get(r,"save"),original);
      await noOverflow(r);
    }
    await s.goto(url+"?en&source");
    await r.goto(url+"?zh&receiver");
    await put(s,"original",original);await click(s,"makeMap");
    const map=await get(s,"saveMap");
    assert.deepEqual(JSON.parse(map),ref.manifest);
    await put(r,"map",map);await put(r,"a",a);await put(r,"b",b);
    await click(r,"check");await ready(r,"ask");
    assert.equal(await number(r),117);
    assert.match(await q(r,"impact").textContent(),/4,194,304.*4,194,304/);
    await noOverflow(r);
    const req=await get(r,"ask");
    assert.deepEqual(JSON.parse(req),{Size:original.length,Sum:sha(original),Indices:[3]});
    await put(s,"request",req);await click(s,"review");await ready(s,"build");
    assert.match(await q(s,"cost").textContent(),/117 bytes/);
    assert.ok(await q(s,"savePatch").isHidden());
    await click(s,"build");
    const patch=await get(s,"savePatch");
    assert.deepEqual(patch,original.subarray(3*B));
    await put(r,"patch",patch.subarray(1));await bad(r,"recover");
    const corrupt=Buffer.from(patch);corrupt[0]^=1;
    await put(r,"patch",corrupt);await bad(r,"recover");
    await put(r,"patch",patch);await click(r,"recover");await ready(r,"save");
    const saved=await get(r,"save");
    assert.deepEqual(saved,original);
    await put(r,"saved",a);await r.locator("#onDisk.warning").waitFor();
    await put(r,"saved",saved);await r.getByText("重新选择的文件与原件一致。").waitFor();
    await click(r,"language");
    assert.match(await q(r,"onDisk").textContent(),/matches the original/);
    await noOverflow(r);
    await click(r,"clearB");
    assert.ok(await q(r,"save").isHidden());
    assert.ok(await q(r,"ask").isHidden());
    await click(r,"check");await ready(r,"ask");
    assert.equal(await number(r),B+117);
    assert.equal(await q(r,"patch").inputValue(),"");
    await put(r,"b",damaged(2*B));
    await click(r,"check");await ready(r,"recover");
    assert.equal(await number(r),0);
    assert.ok(await q(r,"ask").isHidden());
    await click(r,"recover");
    assert.deepEqual(await get(r,"save"),original);
    await put(s,"original",a);
    for(const id of ["saveMap","savePatch","build"])assert.ok(await q(s,id).isHidden());
    await click(s,"review");await bad(s,"build");
    assert.ok(await q(s,"savePatch").isHidden());
    await put(s,"request",Buffer.from("{"));await bad(s,"review");
    await put(r,"map",Buffer.alloc(16385));await bad(r,"check");
    assert.deepEqual(network,[]);assert.deepEqual(errors,[]);
    console.log("Three checked demo patches, two offline browser contexts, 117-byte handoff, rejection, reselection, disk check, zero payload. HTTP requests: 0.");
  }finally{await browser.close();}
})();
