// Optional large-file check. Allow at least 1 GiB of free temporary space.
// Use BROWSER_CHANNEL=msedge if using an installed Edge browser.
"use strict";
const {chromium}=require('playwright-core'),{pathToFileURL}=require('node:url'),path=require('node:path'),assert=require('node:assert/strict'),fs=require('node:fs'),crypto=require('node:crypto');
const folder=fs.mkdtempSync(path.join(require('node:os').tmpdir(),'lanmend-repair-'));
const src=path.join(folder,"original.bin"), copy=path.join(folder,"truncated.bin"), artifact=path.resolve(__dirname,"../repair/index.html");
const sha=async p=>{const h=crypto.createHash("sha256");for await(const data of fs.createReadStream(p))h.update(data);return h.digest("hex")};
(async()=>{
 const browser=await chromium.launch({channel:process.env.BROWSER_CHANNEL||undefined,headless:true});
 try{
   for(let i=0;i<64;i++){
     const bytes=Buffer.alloc(4194304,i+1);
     fs.appendFileSync(src,bytes);
     if(i<63)fs.appendFileSync(copy,bytes);
   }
   const expected=await sha(src);
   assert.equal(expected,"fea6c309deb0365fd3aa33cf0aca06370e2382eae663ef617bf64216750d1633");
   const a=await browser.newContext({acceptDownloads:true,offline:true}),b=await browser.newContext({acceptDownloads:true,offline:true});
   const p=await a.newPage(),q=await b.newPage();
   for(const page of [p,q]){
    page.setDefaultTimeout(45000);
    page.on("pageerror",e=>console.error(e.message));
   }
   const tab=pathToFileURL(path.resolve(artifact)).href;
   const down=async(page,id)=>{
      const [d]=await Promise.all([page.waitForEvent("download"),page.click("#"+id)]);
      return await d.path();
   };
   await p.goto(tab+"?zh&source");
   await q.goto(tab+"?en&receiver");
   await p.setInputFiles("#original",src);await p.click("#makeMap");
   const manifest=await down(p,"saveMap");
   assert.equal(fs.statSync(manifest).size,4390);
   const info=JSON.parse(fs.readFileSync(manifest));
   assert.equal(info.Sum,expected);assert.equal(info.Blocks.length,64);
   await q.setInputFiles("#map",manifest);await q.setInputFiles("#a",copy);await q.click("#check");
   const request=await down(q,"ask");
   assert.equal(fs.statSync(request).size,106);
   assert.deepEqual(JSON.parse(fs.readFileSync(request)).Indices,[63]);
   await p.setInputFiles("#request",request);await p.click("#review");await p.click("#build");
   const patch=await down(p,"savePatch");
   assert.equal(fs.statSync(patch).size,4194304);
   await q.setInputFiles("#patch",patch);await q.click("#recover");
   const result=await down(q,"save");
   assert.equal(fs.statSync(result).size,268435456);assert.equal(await sha(result),expected);
   await q.setInputFiles("#saved",result);await q.getByText("Selected file matches the original.").waitFor();
   console.log("256 MiB max PASS",expected,"map",fs.statSync(manifest).size,"request",fs.statSync(request).size,"patch",fs.statSync(patch).size);
 }finally{
    await browser.close();
    for(const n of [src,copy])if(fs.existsSync(n))fs.unlinkSync(n);
    fs.rmdirSync(folder);
 }
})();
