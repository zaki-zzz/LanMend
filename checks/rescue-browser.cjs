// Run with Node 22 + playwright-core. Use --archives DIR for real Beta 6 data.
"use strict";
const {chromium}=require("playwright-core");
const {readFileSync:read,writeFileSync:write,mkdtempSync,rmSync}=require("node:fs");
const {tmpdir}=require("node:os"),path=require("node:path");
const {pathToFileURL}=require("node:url");
const {createHash}=require("node:crypto");
const assert=require("node:assert/strict");
const {execFileSync}=require("node:child_process");
const root=path.resolve(__dirname,"../rescue");
const temp=mkdtempSync(path.join(tmpdir(),"lanmend-recovery-"));
const sha=buf=>createHash("sha256").update(buf).digest("hex");
const B=16384;
const arg=process.argv.indexOf("--archives");
const archives=arg===-1?null:path.resolve(process.argv[arg+1]);
const pageURL=file=>pathToFileURL(file).href;
const pick=(p,key,f)=>p.setInputFiles("#"+key,f);
const visible=(p,sel)=>p.locator(sel).waitFor();
const noOverflow=async p=>assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
const exercise=async p=>{
  await p.click("#check");
  await visible(p,"#check:enabled");
};
const sample=Buffer.alloc(1048576+711);
for(let i=0;i<sample.length;i++)sample[i]=(i*17+Math.floor(i/509))%251;
function damage(input,...blocks){
  const result=Buffer.from(input);
  for(const i of blocks)result[B*i]^=1;
  return result;
}
function copy(name,data){
  const target=path.join(temp,name);
  write(target,data);return target;
}
async function download(p,id,target){
  const [d]=await Promise.all([p.waitForEvent("download"),p.click("#"+id)]);
  const raw=read(await d.path());
  if(target)await d.saveAs(target);
  await d.delete();
  return raw;
}
async function restored(p,bytes){
  await exercise(p);
  assert.ok(await p.isVisible("#save"),await p.innerText("#status"));
  const output=await download(p,"save");
  assert.equal(output.length,bytes.length);
  assert.ok(output.equals(bytes));
  await pick(p,"saved",copy("saved-result.bin",output));
  await p.getByText("Saved copy verified.",{exact:true}).waitFor();
}
async function verifyKit(p,kit,raw){
  await p.goto(pageURL(kit)+"?en");
  const hash=sha(raw);
  assert.equal(await p.textContent("#hash"),"SHA-256 · "+hash);
  // Remove bytes, so all following bytes move left. No offset is passed to the viewer.
  const at=17*B+2199;
  const cut=n=>Buffer.concat([raw.subarray(0,at),raw.subarray(at+n)]);
  await pick(p,"a",copy("middle-gap.bin",cut(6*B)));
  await restored(p,raw);
  assert.match(await p.innerText("#aligned"),/realigning from the end/);
  assert.match(await p.innerText("#summary"),/Rejoined two partial blocks/);
  const shift=await p.innerText("#aligned");
  await pick(p,"a",copy("middle-too-far.bin",cut(6*B+1)));
  await exercise(p);
  assert.ok(await p.isHidden("#save"));
  assert.equal(await p.locator("#buckets .bad").count(),1);
  console.log(JSON.stringify({size:raw.length,at,gap:6*B,shift,sha256:hash,extraByteRejected:true}));
  await pick(p,"a",copy("truncated.bin",raw.subarray(0,-81921)));
  await p.fill("#expected","0".repeat(64));
  await exercise(p);
  assert.match(await p.innerText("#status"),/does not match/);
  assert.ok(await p.isHidden("#save"));
  await p.fill("#expected",hash.toUpperCase());
  await restored(p,raw);
  await p.fill("#expected","");
  assert.ok(await p.isHidden("#save"));
  await pick(p,"a",copy("longer-cut.bin",raw.subarray(0,-98304)));
  await restored(p,raw);
  assert.equal(await p.locator("#buckets .bad").count(),0);
  assert.match(await p.innerText("#summary"),/Two blocks shared/);
  await pick(p,"a",copy("one-more.bin",raw.subarray(0,-98305)));
  await exercise(p);
  const last=Math.floor((raw.length-1)/B);
  assert.ok(await p.isHidden("#save"));
  assert.equal(await p.locator("#buckets .bad").count(),1);
  assert.match(await p.innerText("#missing"),new RegExp("\\b"+last+"\\b"));
  const block=raw.length-last*B;
  assert.ok((await p.innerText("#missing")).includes(block.toLocaleString("en-US")+" bytes"));
  await noOverflow(p);
  await pick(p,"a",copy("x.bin",damage(raw,0,6)));
  await exercise(p);
  assert.ok(await p.isHidden("#save"));
  await pick(p,"b",copy("y.bin",damage(raw,6)));
  await restored(p,raw);
  await p.click("#clear");
  assert.ok(await p.isHidden("#save"));
  assert.ok(await p.isHidden("#result"));
  console.log(path.basename(kit),"verified 81921 and 98304 cuts and two-copy recovery, 98305 blocked:",last-6,last,"SHA256",hash);
}
async function test(){
  const browser=await chromium.launch({channel:process.env.BROWSER_CHANNEL||undefined,headless:true});
  try{
    const p=await browser.newPage({viewport:{width:1180,height:870},offline:true,acceptDownloads:true});
    p.setDefaultTimeout(30000);
    const faults=[];
    p.on("pageerror",e=>faults.push(e.message));
    p.on("console",m=>{if(m.type()==="error")faults.push(m.text());});
    p.on("request",req=>{if(/^https?:/.test(req.url()))faults.push(req.url());});
    const index=pageURL(path.join(root,"index.html"));
    await p.goto(index+"?zh");
    const ready=()=>visible(p,"#six:enabled");
    const counts=async expected=>{
      await ready();
      assert.deepEqual((await p.locator(".counts b").allTextContents()).map(Number),expected);
      assert.equal(await p.isVisible("#save"),expected[3]===0);
    };
    await counts([6,0,6,0]);
    const bytes=await download(p,"save");
    assert.equal(bytes.length,1048576);
    await p.click("#two");await counts([2,0,0,2]);
    await p.click("#pair");await counts([2,1,1,0]);
    await p.click("#tile12");await counts([3,2,1,0]);
    assert.equal(await p.getAttribute("#pair","aria-pressed"),"true");
    await p.click("#lang");await counts([3,2,1,0]);
    assert.ok((await download(p,"save")).equals(bytes));
    await p.click("#pair");await counts([3,0,0,3]);
    await p.click("#tile6");await counts([2,0,0,2]);
    await p.click("#reset");await counts([0,0,0,0]);
    for(const width of [768,375,320]){
      await p.setViewportSize({width,height:840});await noOverflow(p);
    }
    // Dragging invalidates old downloads. Reproduce the missing middle
    // independently and check actual bytes downloaded after the repair.
    const demo=Buffer.alloc(1048576+4398);
    let state=20261226;
    for(let i=0;i<demo.length;i++){
      state^=state<<13;state^=state>>>17;state^=state<<5;demo[i]=state>>>24;
    }
    for(const [key,position] of [["Home",0],["End",1000],["Home",0]]){
      await p.focus("#position");await p.keyboard.press(key);
      assert.equal(Number(await p.inputValue("#position")),position);
      assert.ok(await p.isHidden("#gapSave"));
      await p.click("#gapCut");await ready();
      assert.ok((await download(p,"gapSave")).equals(demo));
    }
    await p.locator("#position").fill("500");
    assert.ok(await p.isHidden("#gapSave"));
    await p.click("#gapCut");await ready();
    assert.ok((await download(p,"gapSave")).equals(demo));
    assert.match(await p.innerText("#gapDetails"),/7 blocks\./);
    await p.click("#lang");
    assert.match(await p.innerText("#gapStatus"),/整份文件校验通过/);
    const startAt=await p.innerText("#offset");
    await p.click("#gapExtra");await ready();
    assert.equal(await p.innerText("#offset"),startAt);
    assert.match(await p.innerText("#gapDetails"),/多 1 字节/);
    assert.ok(await p.isHidden("#gapSave"));
    assert.match(await p.innerText("#gapStatus"),/多剪/);
    await p.click("#lang");
    await noOverflow(p);
    await p.click("#cut");await ready();
    assert.equal(await p.innerText("#tailStatus"),"All seven blocks verified");
    const tail=await download(p,"saveTail");
    const known=Buffer.alloc(1048576+2199);
    for(let i=0;i<known.length;i++)known[i]=(i*31+Math.floor(i/103)*17+11)%251;
    assert.ok(tail.equals(known));
    await p.click("#extra");await ready();
    assert.equal(await p.innerText("#tailStatus"),"One byte short");
    assert.ok(await p.isHidden("#saveTail"));
    await noOverflow(p);
    const src=copy("do-not-include-private-name.txt",sample);
    const saved=path.join(temp,"recovery.html"),python=path.join(temp,"python.html");
    await pick(p,"original",src);
    await p.click("#build");await visible(p,"#download");
    const kit=await download(p,"download",saved);
    assert.ok(!kit.includes("do-not-include-private-name"));
    execFileSync(process.env.PYTHON||"python",["-B",path.join(root,"pack.py"),src,python,"--expect",sha(sample)]);
    assert.ok(kit.equals(read(python)),"Python vs browser kit mismatch");
    await pick(p,"original",copy("too-small.bin",sample.subarray(0,1024)));
    assert.ok(await p.isHidden("#download"));
    await p.click("#build");await ready();
    assert.match(await p.innerText("#status"),/1 MiB/);
    // Treat old pages as data only. Ignore all existing markup and scripts.
    const marker='<template id="record">';
    const payload=kit.toString().split(marker)[1].split("</template>")[0];
    const wrap=text=>"<script>throw Error('old script ran')</script>"+marker+text+"</template>";
    await pick(p,"older",copy("previous.html",wrap(payload)));
    await p.click("#upgradePage");await ready();
    assert.ok((await download(p,"saveUpgrade")).equals(kit));
    const fields=JSON.parse(payload);
    for(const bad of [wrap(payload)+wrap(payload),wrap(payload.slice(1)),
      wrap(JSON.stringify({...fields,extra:"additional text"})),
      wrap(JSON.stringify({...fields,hashes:"invalid"})),wrap(JSON.stringify({...fields,version:2}))]){
      await pick(p,"older",copy("not-a-kit.html",bad));
      assert.ok(await p.isHidden("#saveUpgrade"));
      await p.click("#upgradePage");await ready();
      assert.ok(await p.isHidden("#saveUpgrade"));
      assert.match(await p.innerText("#upgradeStatus"),/validation/);
    }
    await verifyKit(p,saved,sample);
    if(archives){
      const sums=read(path.join(archives,"SHA256SUMS.txt"),"utf8").trim().split(/\r?\n/);
      assert.equal(sums.length,3);
      for(const [slug,name] of [["windows","LanMend-windows-amd64.zip"],["macos","LanMend-macos-arm64.tar.gz"],["linux","LanMend-linux-amd64.tar.gz"]]){
        const raw=read(path.join(archives,name));
        assert.ok(sums.some(line=>line===sha(raw)+"  "+name));
        const kitPath=path.join(root,slug+".html");
        assert.ok(read(kitPath).length*100<raw.length);
        await verifyKit(p,kitPath,raw);
      }
    }
    assert.deepEqual(faults,[]);
    console.log("Offline browser checks OK. No HTTP requests. Browser and Python generated identical HTML.");
  }finally{await browser.close();}
}
test().catch(e=>{console.error(e);process.exitCode=1;}).finally(()=>rmSync(temp,{recursive:true,force:true}));
