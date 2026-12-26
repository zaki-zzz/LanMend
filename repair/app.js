"use strict";
(()=>{
  const core=globalThis.LanRepair, $=id=>document.getElementById(id);
  const query=new URLSearchParams(location.search);
  let zh=query.has("zh") || (!query.has("en") && navigator.language.startsWith("zh"));
  const t=(en,cn)=>zh?cn:en;
  const text=(id,value)=>{$(id).textContent=value;};
  const show=(id,on)=>{$(id).hidden=!on;};
  const pressed=(id,on)=>$(id).setAttribute("aria-pressed",String(on));
  const number=n=>n.toLocaleString("en-US");
  const size=n=>number(n)+t(" bytes"," 字节");
  const file=id=>$(id).files[0];
  const need=id=>{if(!file(id))throw Error("select");return file(id);};
  const status=(value="",error=false)=>{text("status",value);$("status").classList.toggle("error",error);};
  const labels=Array.from(document.querySelectorAll("[data-zh]"),el=>[el,el.textContent]);
  const errors={
    crypto:["Open over HTTPS or use the saved page in a browser with Web Crypto.","请通过 HTTPS 或在支持 Web Crypto 的浏览器中打开离线页。"],
    size:["Choose a file from 1 byte to 256 MiB.","请选择 1 字节至 256 MiB 的文件。"],
    copies:["Choose one or two copies no larger than the original.","请选择一到两份副本，每份都不能大于原件。"],
    map:["Invalid manifest. Check the original and generate it again.","清单无效。请检查原件并重新生成。"],
    request:["Invalid request. Check the missing blocks again.","请求无效。请重新核验缺块。"],
    original:["This original does not match the request.","原件与请求不匹配。"],
    patchSize:["Patch length differs from the current gap. Check the copies again.","补片大小与当前缺口不符，请重新核验副本。"],
    patch:["Patch verification failed. Ask for a fresh patch.","补片校验失败。请索取正确的补片。"],
    changed:["A copy changed. Check it again.","副本已变化，请重新核验。"],
    final:["Whole-file check failed. Verify your manifest.","整份校验失败，请核对清单。"],
    select:["Select the files for this step first.","请先选好本步骤所需的文件。"],
    read:["Could not read the data. Reselect the files and try again.","读取失败。请重新选择文件，确认可读且内存充足。"]
  };
  let mode,choice="pair",demo,plan,sourceMap,review,patch,output,busy=false,errorKey,diskMatch;
  const fail=e=>{
    errorKey=Object.hasOwn(errors,e.message)?e.message:"read";
    status(t(...errors[errorKey]),true);
  };
  async function work(operation){
    if(busy)return;
    busy=true;
    const controls=document.querySelectorAll("button,input");
    for(const el of controls)el.disabled=true;
    errorKey=null;
    status(t("Checking locally…","正在本机核验…"));
    try{await operation();status();}
    catch(e){fail(e);}
    finally{busy=false;for(const el of controls)el.disabled=false;}
  }
  function resetOutput(){
    output=patch=null;
    $("saved").value="";
    diskMatch=null;renderDisk();
    show("verified",false);
    show("savePatch",false);
    status();errorKey=null;
  }
  function clearPlan(){
    resetOutput();
    plan=null;
    $("patch").value="";
    show("estimate",false);
    show("clearB",mode==="receiver" && !!file("b"));
  }
  function resetSource(){
    resetOutput();
    review=null;
    show("reviewBox",false);
  }
  function renderLanguage(){
    document.documentElement.lang=t("en","zh-CN");
    document.title=t("LanMend · Offline repair","LanMend · 离线修复");
    for(const [el,en] of labels)el.textContent=t(en,el.dataset.zh);
    text("language",t("简体中文","English"));
    if(plan)renderPlan();
    if(review)renderRequest();
    renderDisk();
    if(errorKey)status(t(...errors[errorKey]),true);
  }
  function download(blob,name){
    const a=document.createElement("a");
    const url=URL.createObjectURL(blob);
    a.href=url;a.download=name;
    document.body.append(a);a.click();a.remove();
    setTimeout(()=>URL.revokeObjectURL(url),30000);
  }
  const saveJSON=(data,name)=>download(new Blob([JSON.stringify(data)],{type:"application/json"}),name);
  async function readJSON(id){
    const f=need(id);
    if(f.size>16384)throw Error(id);
    const input=await f.text();
    try{return JSON.parse(input);}
    catch{throw Error(id);}
  }
  // 3 ordinary blocks and a short tail. Only block 3 is bad in both.
  async function makeDemo(){
    const bytes=new Uint8Array(core.BLOCK*3+117);
    for(let i=0;i<bytes.length;i++)bytes[i]=((i%251)*17+Math.floor(i/core.BLOCK)*41+11)%256;
    const original=new Blob([bytes]);
    const damaged=(index,tail)=>{
      const copy=bytes.slice();
      copy[index]^=1;copy[bytes.length-tail]^=1;
      return new Blob([copy]);
    };
    return {original,m:await core.scan(original),a:damaged(0,1),b:damaged(2*core.BLOCK,2)};
  }
  function renderPlan(){
    const {m,gap,files}=plan, example=mode==="demo";
    const {missing,masks,exclusive,bytes}=gap;
    const isB=example && choice==="onlyB";
    const keys=["gap","a","b","ab"], names=[t("Missing","缺失"),"A","B","A+B"];
    $("grid").replaceChildren(...masks.map((mask,index)=>{
      if(isB && mask===1)mask=2;
      const el=document.createElement("div"),small=document.createElement("small");
      el.className=keys[mask];
      el.textContent=String(index).padStart(2,"0");
      small.textContent=mask?names[mask]:"×";
      el.append(small);
      el.setAttribute("aria-label",index+" · "+names[mask]);
      return el;
    }));
    text("bytes",number(bytes));
    text("deficit",missing.length?t("Missing ","缺块编号 ")+missing.map(i=>"#"+i).join(", "):t("All blocks available","本地已集齐所有块"));
    text("impact",files.length===2?
      t("Without A, add ","去掉 A 多补 ")+size(exclusive[0])+t(". Without B, add ","。去掉 B 多补 ")+size(exclusive[1])+t(".","。"):
      t("Verified locally · ","本地通过校验 ")+size(m.Size-bytes));
    show("estimate",true);show("ask",!example && bytes>0);show("run",example);
    show("finish",!example);show("patchLabel",bytes>0);show("instructions",bytes>0);
    show("saveSample",example);
    if(!bytes)text("recover",t("Verify and assemble locally","本地合并并校验"));
    else text("recover",t("Assemble and verify","合并并校验整份文件"));
  }
  async function inspect(m,files){
    const gap=await core.inspect(m,files);
    plan={m,files,gap};
    renderPlan();
  }
  function choose(id){
    clearPlan();choice=id;
    for(const k of ["pair","onlyA","onlyB"])pressed(k,k===choice);
    return work(async()=>{
      if(!demo)demo=await makeDemo();
      const copies=choice==="pair"?[demo.a,demo.b]:[choice==="onlyA"?demo.a:demo.b];
      await inspect(demo.m,copies);
    });
  }
  function role(id){
    clearPlan();resetSource();sourceMap=null;
    for(const field of document.querySelectorAll("input"))field.value="";
    show("clearB",false);
    show("mapReady",false);mode=id;
    for(const k of ["demo","receiver","source"])pressed(k,k===mode);
    show("sample",mode==="demo");show("receiverBox",mode==="receiver");show("sourceBox",mode==="source");
    if(mode==="demo")choose("pair");
    else demo=null;
  }
  const currentRequest=()=>({Size:plan.m.Size,Sum:plan.m.Sum,Indices:plan.gap.missing});
  async function finish(p){
    const finished=await core.assemble(plan.m,plan.files,p);
    output=finished;
    text("sum","SHA-256 · "+plan.m.Sum);
    show("verified",true);
    $("verified").scrollIntoView({block:"nearest"});
  }
  function renderRequest(){
    const total=core.total(review.Size,review.Indices);
    text("cost",t("Requested ","请求 ")+size(total)+t(" · Blocks "," · 块号 ")+review.Indices.join(", ")+" · SHA-256 "+review.Sum);
  }
  for(const k of ["demo","receiver","source"])$(k).onclick=()=>{if(mode!==k)role(k);};
  for(const k of ["onlyA","onlyB","pair"])$(k).onclick=()=>choose(k);
  $("language").onclick=()=>{zh=!zh;renderLanguage();};
  $("run").onclick=()=>work(async()=>{
    resetOutput();
    patch=await core.createPatch(demo.original,currentRequest());
    await finish(patch);
  });
  $("saveSample").onclick=()=>download(patch,"sample.patch");
  for(const k of ["a","b","map"])$(k).onchange=clearPlan;
  $("clearB").onclick=()=>{$("b").value="";clearPlan();};
  $("check").onclick=()=>work(async()=>{
    clearPlan();
    await inspect(core.manifest(await readJSON("map")),[need("a"),file("b")].filter(Boolean));
  });
  $("ask").onclick=()=>saveJSON(currentRequest(),"lanmend-request.json");
  $("patch").onchange=resetOutput;
  $("recover").onclick=()=>work(async()=>{
    resetOutput();
    await finish(plan.gap.bytes?need("patch"):null);
  });
  $("save").onclick=()=>download(output,"recovered.bin");
  function renderDisk(){
    $("onDisk").classList.toggle("warning",diskMatch===false);
    text("onDisk",diskMatch==null?"":diskMatch?
      t("Selected file matches the original.","重新选择的文件与原件一致。"):
      t("Different file. Keep your copies and check the download.","文件不符，请保留副本，检查下载的文件。"));
  }
  $("saved").onchange=()=>work(async()=>{
    diskMatch=null;renderDisk();
    const selected=need("saved");
    diskMatch=selected.size===plan.m.Size && (await core.scan(selected)).Sum===plan.m.Sum;
    renderDisk();
  });
  $("original").onchange=()=>{
    resetSource();sourceMap=null;show("mapReady",false);
  };
  $("makeMap").onclick=()=>work(async()=>{
    sourceMap=null;show("mapReady",false);resetSource();
    sourceMap=await core.scan(need("original"));
    text("sourceHash","SHA-256 · "+sourceMap.Sum);
    show("mapReady",true);
  });
  $("saveMap").onclick=()=>saveJSON(sourceMap,"lanmend-manifest.json");
  $("request").onchange=resetSource;
  $("review").onclick=()=>work(async()=>{
    resetSource();
    const r=core.request(await readJSON("request"));
    if(need("original").size!==r.Size)throw Error("original");
    review=r;renderRequest();show("reviewBox",true);
  });
  $("build").onclick=()=>work(async()=>{
    resetOutput();
    patch=await core.createPatch(need("original"),review);
    show("savePatch",true);
  });
  $("savePatch").onclick=()=>download(patch,"lanmend.patch");
  if(location.protocol==="file:")show("offline",false);
  renderLanguage();
  role(query.has("source")?"source":query.has("receiver")?"receiver":"demo");
})();
