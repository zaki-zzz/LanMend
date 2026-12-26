const damaged=new Set();
const scenarios={six:[0,1,2,3,4,5],two:[0,6],pair:[0,6],reset:[]};
let mode,useB,original,sample,spare,out,page,hash="",problem="",demoError="";
let tailRecord,tailSource,tailResult,cut,tailError;
function renderTail(){
  pressed("cut",cut===98304);pressed("extra",cut===98305);
  show("tailResult",!!cut);
  if(!cut)return;
  const ok=!!tailResult?.output;
  txt("prefix",t("Prefix left in block 58 · ","第 58 块剩余 ")+bytes(2199+98304-cut));
  txt("tailCount",t("Block 64 · ","第 64 块长 ")+bytes(2199));
  txt("tailStatus",tailError?explain(tailError):ok?t("All seven blocks verified","七块均已补回，整份校验通过"):t("One byte short","还差一个字节"));
  $("tailStatus").classList.toggle("notice",!ok);
  txt("reason",tailError?"":ok?
    t("The 2,199 surviving bytes cover the entire overlap. Recovery passed both block checks and the full file digest.",
      "剩余的 2,199 字节刚好覆盖重叠部分。两个残块各自校验通过，整份文件也与原件一致。"):
    t("The two gaps now overlap at one position. Five other blocks were rebuilt. No partial download.",
      "两处缺口在同一位置重叠了一个字节。其他五块可以补回，页面不会提供残缺文件。"));
  show("saveTail",ok);
}
async function truncate(amount){
  busy(true);cut=amount;tailResult=null;tailError="";
  try{
    if(!tailRecord){
      const bytes=Uint8Array.from({length:r.MIN+2199},(_,i)=>(i*31+Math.floor(i/103)*17+11)%251);
      tailSource=new Blob([bytes]);
      tailRecord=await r.pack(tailSource);
    }
    tailResult=await r.recover(tailRecord,[tailSource.slice(0,-amount)]);
  }catch(e){tailError=e.message||"read";}
  finally{busy(false);renderTail();}
}
$("cut").onclick=()=>truncate(98304);
$("extra").onclick=()=>truncate(98305);
$("saveTail").onclick=()=>{if(tailResult?.output)save(tailResult.output,"lanmend-tail.bin");};
function render(){
  renderTail();
  document.title=t("LanMend · Recovery pages","LanMend · 离线修复页");
  $("other").href="../repair/?"+t("en","zh")+"&spots";
  for(const link of document.querySelectorAll("[data-kit]"))link.href=link.dataset.kit+"?"+t("en","zh");
  for(const id of Object.keys(scenarios))pressed(id,id==="pair"?useB:id===mode);
  txt("pair",useB?t("Remove copy B","移除副本 B"):t("Add a second copy","加入第二份副本"));
  for(let j=0;j<r.LANES;j++)txt("col"+j,t("Group ","第 ")+(j+1)+t(""," 组"));
  txt("hint",useB?t("B can supply every visible block except 06.","B 可以提供除 06 之外的所有可见块。"):
    t("Each column shares one recovery block. Try toggling 00 and 06.","每一列共用一个恢复块。试试点选 00 和 06。"));
  txt("labStatus",demoError?explain(demoError):"");
  txt("status",problem?explain(problem):page?t("Page ready · ","修复页已生成 · ")+bytes(page.size):"");
  txt("signature",hash?"SHA-256 · "+hash:"");
  show("download",!!page);
  $("status").classList.toggle("notice",!!problem);
  show("save",!!out?.output);
  if(!out)return;
  const {fixed,borrowed,remaining,output,needed,neededBytes}=out;
  txt("bad",damaged.size);txt("fixed",fixed.length);txt("borrowed",borrowed.length);txt("remain",remaining.length);
  txt("outcome",output?t("File verified","整份校验通过"):t("Group conflict","同组有多处缺块"));
  $("outcome").classList.toggle("notice",!output);
  if(output){
    txt("detail",!damaged.size?t("All 64 blocks are intact.","64 个块全部完好。"):
      t("Each group has at most one gap after reusing intact blocks. SHA-256 matches the sample.",
        "复用完好内容后，每组最多缺一块。恢复文件的 SHA-256 与样本一致。"));
  }else{
    txt("detail",t("One way to finish is to supply block IDs ","可补回以下编号的块 ")+
      needed.join(", ")+t(" from another copy. That’s ","，共 ")+bytes(neededBytes)+
      t(". No partial file saved.","。未生成残缺文件。"));
  }
  for(let i=0;i<18;i++){
    const btn=$("tile"+i),active=damaged.has(i);
    const [style,mark,name]=fixed.includes(i)?["repaired","✓",t("Rebuilt","已补回")]:
      borrowed.includes(i)?["fromB","B",t("From B","取自 B")]:
      remaining.includes(i)?["lost","×",t("Still missing","缺失")]:["fromA","·",t("Intact","完好")];
    btn.className="cell "+style;btn.lastElementChild.textContent=mark;
    btn.setAttribute("aria-pressed",String(active));
    btn.setAttribute("aria-label",t("Block ","块 ")+i+" · "+name+" · "+
      (active?t("Undo damage","撤销损坏"):t("Damage this block","损坏此块")));
  }
}
async function simulate(){
  busy(true);out=null;show("save",false);demoError="";
  try{
    if(!sample){
      original=Uint8Array.from({length:r.MIN},(_,i)=>(i*23+Math.floor(i/127)*11+Math.floor(i/r.BLOCK)*79+7)%251);
      sample=await r.pack(new Blob([original]));
      const data=original.slice();data[6*r.BLOCK+7]^=1;
      spare=new Blob([data]);
    }
    const data=original.slice();
    for(const i of damaged)data[i*r.BLOCK+7]^=1;
    const a=new Blob([data]);
    out=await r.recover(sample,useB?[a,spare]:[a]);
  }catch(e){demoError=e.message||"read";}
  finally{busy(false);render();}
}
function preset(id){
  mode=id==="pair"?"two":id;useB=id==="pair";damaged.clear();
  for(const i of scenarios[id])damaged.add(i);
  return simulate();
}
for(const id of ["six","two","reset"])$(id).onclick=()=>preset(id);
$("pair").onclick=()=>{useB=!useB;return simulate();};
for(let j=0;j<r.LANES;j++){
  const col=document.createElement("span");col.id="col"+j;$("cols").append(col);
}
for(let i=0;i<18;i++){
  const btn=document.createElement("button");
  btn.id="tile"+i;btn.className="cell";
  btn.textContent=String(i).padStart(2,"0");btn.append(document.createElement("span"));
  btn.onclick=()=>{
    mode=null;
    if(damaged.has(i))damaged.delete(i);else damaged.add(i);
    return simulate();
  };
  $("cells").append(btn);
}
$("save").onclick=()=>{if(out?.output)save(out.output,"lanmend-sample.bin");};
function clear(){page=null;hash="";problem="";render();}
$("original").onchange=clear;
$("build").onclick=async()=>{
  clear();busy(true);
  try{
    const data=await r.pack($("original").files[0],(i,n)=>txt("status",t("Building ","正在生成 ")+i+" / "+n));
    const template=new TextDecoder().decode(Uint8Array.from(atob($("template").content.textContent),c=>c.charCodeAt(0)));
    const parts=template.split("__LANMEND_RECORD__");
    if(parts.length!==2)throw Error("record");
    page=new Blob([parts[0],JSON.stringify(data),parts[1]],{type:"text/html;charset=utf-8"});
    hash=data.sha256;
  }catch(e){problem=e.message||"read";}
  finally{busy(false);render();}
};
$("download").onclick=()=>{if(page)save(page,"rescue-"+hash.slice(0,12)+".html");};
translate();
const initial=query.get("case");
preset(Object.hasOwn(scenarios,initial)?initial:"six");
