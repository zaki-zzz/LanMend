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
    price:["The cost changed. Review again before making a patch.","补片大小已变化，请重新核对再制作。"],
    request:["Invalid request. Check the missing blocks again.","请求无效。请重新核验缺块。"],
    original:["Select the original that matches the request.","原件与请求不匹配。"],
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
    renderSample();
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
  const demoChoices=["spots","shared","pair","onlyA","onlyB"];
  const isSpotDemo=()=>mode==="demo" && (choice==="spots" || choice==="shared");
  const costJSON=obj=>JSON.stringify(obj).length;
  const currentRequest=()=>plan.useSpots?plan.offer:
    {Size:plan.m.Size,Sum:plan.m.Sum,Indices:plan.gap.missing};
  function renderBill(){
    const {m,gap,offer,useSpots,actual}=plan;
    const example=mode==="demo", sparse=!!offer?.Spots;
    const req=currentRequest(), low=core.smallSize(req), high=gap.bytes;
    const estimate=useSpots && !actual;
    const payload=actual?.bytes??low;
    const mapCost=example?costJSON(m):file("map").size;
    const reqCost=high?costJSON(req):0;
    const side=mapCost+reqCost;
    const basicCost=costJSON({Size:m.Size,Sum:m.Sum,Indices:gap.missing});
    text("billTitle",estimate?t("POSSIBLE PATCHES · BYTES","补片预估　/　字节"):
      t("PATCH SIZE · BYTES","补片大小　/　字节"));
    text("bytes",number(payload));
    text("deficit",estimate?t("or ","或 ")+size(high)+t(" after source check","，由原件方核定"):
      high?t("Missing ","缺块编号 ")+gap.missing.map(i=>"#"+i).join(", "):t("All blocks available","本地已集齐所有块"));
    text("fees",t("Manifest ","清单 ")+number(mapCost)+t(" + request "," + 请求 ")+number(reqCost)+
      t(" + patch "," + 补片 ")+number(payload)+(estimate?t(" or "," 或 ")+number(high):"")+
      "\n"+t("Total ","合计 ")+number(side+payload)+(estimate?t(" or "," 或 ")+number(side+high):"")+t(" bytes"," 字节"));
    if(useSpots){
      const saved=gap.bytes+basicCost-reqCost-payload;
      text("impact",estimate?t("Whole-block option including JSON · ","整块方案合计 ")+size(mapCost+basicCost+gap.bytes):
        saved>0?t("Saved ","比整块方案少传 ")+size(saved)+t(" vs. whole blocks, including JSON.","，已计入清单和请求。"):
        t("The longer request adds ","这次仍要补整块，请求比原方案多 ")+size(-saved)+t(" compared with asking for whole blocks.","。"));
    }
    text("ask",t("Save request · ","保存请求 · ")+size(reqCost)+" ↓");
    show("precision",sparse);
    show("toggle",sparse && !example);
    show("notice",useSpots && !example);
    if(!sparse)return;
    pressed("toggle",useSpots);
    text("toggle",useSpots?t("Use whole blocks instead","改用整块请求"):t("Try a smaller patch","试算差异补片"));
    text("detail",actual?.fallback?
      t("The copies share an error. The original holder must approve a whole block.",
        "两份副本还有一处相同的损伤。原件方核对后，需要确认补发整块。"):
      actual?t("The rest matches the original. Only the two differing bytes are needed.",
        "原件方已核对其余内容。只需补上两个不同位置的字节。"):
      useSpots?t("The source will check the remaining bytes. If they differ, all missing blocks are needed.",
        "原件方会核对保留的内容。如果发现共同损伤，需要补回全部缺块。"):
      t("Both copies failed the same block. Compare their differing bytes to see if a smaller patch could work.",
        "两份副本有相同的缺块。可以试算仅补回差异位置需要多少字节。"));
    $("detail").classList.toggle("warning",!!actual?.fallback);
    show("offsets",isSpotDemo());
    if(isSpotDemo()){
      text("common",choice==="shared"?t("Both wrong","两份同错"):t("Both intact","两份完好"));
      $("common").classList.toggle("bothBad",choice==="shared");
    }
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
    renderBill();
    if(!plan.useSpots)text("impact",files.length===2?
      t("Without A, add ","去掉 A 多补 ")+size(exclusive[0])+t(". Without B, add ","。去掉 B 多补 ")+size(exclusive[1])+t(".","。"):
      t("Verified locally · ","本地通过校验 ")+size(m.Size-bytes));
    show("estimate",true);show("ask",!example && bytes>0);show("run",example);
    show("finish",!example);show("patchLabel",bytes>0);show("instructions",bytes>0);
    show("saveSample",example);
    if(!bytes)text("recover",t("Verify and assemble locally","本地合并并校验"));
    else text("recover",t("Assemble and verify","合并并校验整份文件"));
  }
  function renderSample(){
    if(mode!=="demo")return;
    text("sampleHeading",isSpotDemo()?t("Can two bytes save a 4 MiB block?","坏了同一块，补两个字节够吗？"):
      t("How much does each copy save?","拿走一份副本，补片会变多大？"));
    text("story",isSpotDemo()?t("A and B each have a different bad byte in block 01. Try adding a third error at the same spot in both copies.",
      "第 01 块里，A 和 B 各有一处损伤。试试让两份副本再错在同一个位置。"):
      t("In this 12 MiB + 117 byte sample, A and B each have two errors. Both have a damaged tail.",
        "本机生成 12 MiB 加 117 字节的样本。A 和 B 各有两处损伤，最后一块两份都坏了。"));
  }
  async function inspect(m,files){
    const {gap,offer}=await core.prepare(m,files);
    const useSpots=!!offer?.Spots && isSpotDemo();
    const actual=useSpots?await core.quote(demo.original,offer):null;
    plan={m,files,gap,offer,useSpots,actual};
    renderPlan();
  }
  function choose(id){
    clearPlan();choice=id;renderSample();
    for(const k of demoChoices)pressed(k,k===choice);
    return work(async()=>{
      if(!demo)demo=await makeDemo();
      let copies=choice==="pair"?[demo.a,demo.b]:[choice==="onlyA"?demo.a:demo.b];
      if(isSpotDemo()){
        const bytes=new Uint8Array(await demo.original.arrayBuffer());
        if(choice==="shared")bytes[core.BLOCK+444]^=1;
        copies=[core.BLOCK+17,2*core.BLOCK-23].map(index=>{
          const damaged=bytes.slice();damaged[index]^=1;
          return new Blob([damaged]);
        });
      }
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
    if(mode==="demo")choose(query.has("shared")?"shared":query.has("spots")?"spots":"pair");
    else demo=null;
  }
  async function finish(p){
    const finished=await core.assemble(plan.m,plan.files,p);
    output=finished;
    text("sum","SHA-256 · "+plan.m.Sum);
    text("received",p?t("Verified patch · ","已验证补片 ")+size(p.size):t("Assembled locally.","本地合并完成。"));
    show("verified",true);
    $("verified").scrollIntoView({block:"nearest"});
  }
  function renderRequest(){
    const {r,price}=review;
    text("cost",t("Patch ","补片 ")+size(price.bytes)+t(" · Blocks "," · 块号 ")+r.Indices.join(", ")+" · SHA-256 "+r.Sum);
    show("ruling",!!r.Spots);
    if(r.Spots){
      text("ruling",price.fallback?
        t("The bytes outside the marked ranges differ too. Continuing will include every missing block.",
          "差异区间之外的内容也不符。继续将制作包含所有缺块的整块补片。"):
        t("Retained bytes match. Only requested ranges and any other missing blocks will be included.",
          "保留的内容核对一致。仅补差异区间和其他按整块请求的内容。"));
      $("ruling").classList.toggle("warning",price.fallback);
    }
    text("build",t("Build patch · ","确认制作 · ")+size(price.bytes));
  }
  $("toggle").onclick=()=>{
    resetOutput();$("patch").value="";
    plan.useSpots=!plan.useSpots;renderPlan();
  };
  for(const k of ["demo","receiver","source"])$(k).onclick=()=>{if(mode!==k)role(k);};
  for(const k of demoChoices)$(k).onclick=()=>choose(k);
  $("language").onclick=()=>{zh=!zh;renderLanguage();};
  $("run").onclick=()=>work(async()=>{
    resetOutput();
    patch=await core.createPatch(demo.original,currentRequest(),plan.actual?.bytes);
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
    const price=r.Spots?await core.quote(need("original"),r):{bytes:core.total(r.Size,r.Indices)};
    review={r,price};renderRequest();show("reviewBox",true);
  });
  $("build").onclick=()=>work(async()=>{
    resetOutput();
    patch=await core.createPatch(need("original"),review.r,review.price.bytes);
    show("savePatch",true);
  });
  $("savePatch").onclick=()=>download(patch,"lanmend.patch");
  if(location.protocol==="file:")show("offline",false);
  renderLanguage();
  role(query.has("source")?"source":query.has("receiver")?"receiver":"demo");
})();
