// Optional 256 MiB browser round trip. Allow at least 1 GiB of temporary space.
"use strict";
const {chromium}=require("playwright-core"),fs=require("node:fs"),path=require("node:path");
const {pathToFileURL}=require("node:url"),{tmpdir}=require("node:os"),{createHash}=require("node:crypto");
const assert=require("node:assert/strict");
const folder=fs.mkdtempSync(path.join(tmpdir(),"lanmend-max-"));
const file=n=>path.join(folder,n);
async function hash(name){
  const h=createHash("sha256");
  for await(const block of fs.createReadStream(name))h.update(block);
  return h.digest("hex");
}
async function run(){
  for(let i=0;i<256;i++){
    const data=Buffer.alloc(1048576,i);
    fs.appendFileSync(file("original"),data);
    fs.appendFileSync(file("short"),i===255?data.subarray(0,-98304):data);
  }
  const b=await chromium.launch({channel:process.env.BROWSER_CHANNEL||undefined});
  try{
    const p=await b.newPage({offline:true,acceptDownloads:true});
    p.setDefaultTimeout(90000);
    const dl=async (id,n)=>{
      const [d]=await Promise.all([p.waitForEvent("download"),p.click("#"+id)]);
      await d.saveAs(file(n));await d.delete();
    };
    await p.goto(pathToFileURL(path.resolve(__dirname,"../rescue/index.html")).href+"?en");
    await p.setInputFiles("#original",file("original"));await p.click("#build");
    await dl("download","kit.html");
    await p.goto(pathToFileURL(file("kit.html")).href+"?en");
    await p.setInputFiles("#a",file("short"));await p.click("#check");
    await dl("save","restored");
    assert.equal(fs.statSync(file("restored")).size,256*1048576);
    const expected=await hash(file("original"));
    assert.equal(await hash(file("restored")),expected);
    await p.setInputFiles("#saved",file("restored"));
    await p.getByText("Saved copy verified.",{exact:true}).waitFor();
    console.log("256 MiB; aligned 98304 byte tail OK",fs.statSync(file("kit.html")).size,expected);
  }finally{await b.close();}
}
run().catch(e=>{console.error(e);process.exitCode=1;}).finally(()=>fs.rmSync(folder,{recursive:true,force:true}));
