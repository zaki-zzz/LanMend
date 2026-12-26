"use strict";
const $ = id => document.getElementById(id);
const query = new URLSearchParams(location.search);
let zh = query.has("zh") || (!query.has("en") && navigator.language.startsWith("zh"));
const t = (en,cn) => zh ? cn : en;
const set = (id,en,cn) => $(id).textContent=t(en,cn);
const names = ["none","a","b","both"];
const sets = {clean:128,broken:128,both:31};
let grid, preset, edited;
const cells=Array.from({length:64},(_,i)=>{
  const cell=document.createElement("button");
  cell.textContent=String(i).padStart(2,"0");
  cell.onclick=()=>{edited=true;grid[i]=(grid[i]+1)%4;draw();};
  $("grid").append(cell);
  return cell;
});
function choose(key) {
  preset=key; edited=false;
  grid=cells.map((_,i)=>(i<32 && (key==="clean" || i!==(key==="broken"?7:27))?1:0)
    +(key==="both" && i>=24 && i<56?2:0));
  $("budget").value=sets[key];
  draw();
}
function draw(){
  document.documentElement.lang=t("en","zh-CN");
  document.title=t("LanMend · Save elsewhere","LanMend · 换位置续传");
  set("language","简体中文","English");
  $("home").href="../?"+t("en","zh");
  set("cap","BETA 6   /   CHECKPOINT EXPLORER","第六版   /   断点实验室");
  set("title","How much is left to send?","换个位置，还要传多少？");
  set("intro","Two folders can hold different parts of the same file. Combine their verified blocks, count overlaps once and set a limit before the first file block arrives.","两个文件夹各存着同一份文件的一部分。把通过校验的块合起来，重复的只算一次。传文件块之前，先决定最多愿意再收多少。");
  const titles={clean:t("One checkpoint","单个断点"),broken:t("One bad byte","损坏一字节"),both:t("Two checkpoints","合并两处断点")};
  for(const btn of document.querySelectorAll("[data-set]")){
    btn.textContent=titles[btn.dataset.set];
    btn.setAttribute("aria-pressed",String(!edited&&preset===btn.dataset.set));
    btn.onclick=()=>choose(btn.dataset.set);
  }
  set("sample","64 blocks × 4 MiB","64 块 × 4 MiB");
  set("help","Click a block to cycle through its available copies. A is the old location, B the new one.","点击方块切换可用副本。A 是原位置，B 是新位置。");
  const labels=[t("Missing","缺失"),t("A only","仅 A"),t("B only","仅 B"),t("Both","两处都有")];
  cells.forEach((cell,i)=>{
    cell.className=names[grid[i]];
    cell.title="#"+i+" · "+labels[grid[i]];
    cell.setAttribute("aria-label",cell.title);
  });
  $("legend").innerHTML=[1,2,3,0].map(k=>'<span><i class="'+names[k]+'"></i>'+labels[k]+" "+grid.filter(v=>v===k).length+"</span>").join("");
  set("label","New file payload","待收文件内容");
  set("kind",edited?"Custom":"Test fixture",edited?"自定义":"测试样本");
  const saved=grid.filter(Boolean).length*4;
  const missing=256-saved;
  $("required").textContent=missing;
  set("sum","Reuse "+saved+" MiB of 256 MiB","256 MiB 中可复用 "+saved+" MiB");
  $("saved").style.width=(saved/256*100)+"%";
  set("allow","Payload limit","本次补传上限");
  const cap=Number($("budget").value);
  $("current").textContent=cap+" MiB";
  set("enough","Set exact limit","设为刚好够用");
  $("enough").onclick=()=>adjust(missing);
  $("result").classList.toggle("stop",!saved||cap<missing);
  if(!saved)set("result","No usable blocks. Start a regular receive.","没有可复用块，请改用普通接收。");
  else if(cap<missing)set("result","Stop before requesting blocks. Short by "+(missing-cap)+" MiB.","还差 "+(missing-cap)+" MiB，先停下，不请求文件块。");
  else set("result","Within limit. Request up to "+missing+" MiB.","没有超额，最多补传 "+missing+" MiB。");
  set("limits","This calculator runs locally. Manifest and connection traffic are extra. No files are read or sent here.","网页只做本地计算，不读取或发送你的文件。实际传输还会产生连接和清单流量。");
  if(edited){
    set("proof","Your scenario","你设置的情形");
    set("caption","This is a calculation. Select a preset above to restore a measured case.","当前是根据你设置的分块计算的结果。点上方预设可回到实测样本。");
  }else if(preset==="both"){
    set("proof","Block 27 has a second chance","第 27 号块还有一份好副本");
    set("caption","A held blocks 0–31, B held 24–55. One byte in A’s block 27 was damaged. B supplied it. Seven valid blocks overlapped. A loopback test with these prepared caches reused 56 blocks. A 31 MiB cap stopped the transfer, while 32 MiB completed it.","A 存有 0–31 号块，B 存有 24–55 号块。A 的第 27 号块坏了一个字节，B 还有一份可用。去掉 7 个重复的有效块，合计能复用 56 块。用这组人工布置的断点做回环测试，限额 31 MiB 时停止，32 MiB 时完成。");
  }else if(preset==="broken"){
    set("proof","One byte costs one block","一个字节，多传一块");
    set("caption","Block 7 failed verification. The receiver needed 132 MiB. A limit of 128 MiB stopped all block requests. The original checkpoint stayed intact.","第 7 号块没通过校验，补传量增至 132 MiB。设置 128 MiB 的上限时，程序没有请求任何文件块。原断点仍保留。");
  }else{
    set("proof","Same file, different destination","同一文件，换个位置");
    set("caption","An ordinary receive at a new location fetched 256 MiB. Choosing the original checkpoint in History reduced that to 128 MiB. Both finished files matched the original SHA-256.","换目录后普通接收要重新传 256 MiB。在历史中指定旧断点后只传了 128 MiB。两个成品的 SHA-256 均与原件一致。");
  }
  $("raw").hidden=edited;
  $("raw").href=preset==="both"?"../checks/two-places.json":"../checks/save-elsewhere.json";
  set("raw","Measured bytes ↗","查看实测字节数 ↗");
  set("try","Try it on your computer","在电脑上试一试");
  set("steps","In Relay, choose History → Refresh → Save elsewhere. Keep the original disk connected and use a fresh invitation from a trusted sender.","打开 Relay，选择历史 → 刷新 → 换位置续传。原盘保持连接，使用可信发送方提供的新邀请。");
  set("download","Get Beta 6 ↗","下载第六版 ↗");
  set("walk","Run a two-computer check with a sample file","用样本在两台电脑上实测");
  set("one","Use Beta 6 on two trusted computers. Check SHA256SUMS.txt. The builds are unsigned. If blocked, stop. Leave 2 GiB free. Generate the sample on the sender below.","两台可信电脑使用第六版，先核对 SHA256SUMS.txt。安装包未签名，系统拦截时请停止。预留 2 GiB 空间，在发送端点下方按钮生成样本。");
  set("two","Share the sample on your LAN. Send the invitation privately. On the receiver choose an empty folder and a new filename. Enable Trial only. When it pauses at 128 MiB, close both apps.","在局域网内分享样本，私下传递邀请。接收端选择空目录和新文件名，勾选仅试用。传到 128 MiB 自动暂停后关闭两端应用。");
  set("three","Reopen both. Share the same sample. On the receiver use History → Refresh → Save elsewhere. Choose another empty folder, paste a fresh invitation and review. Expect 134217728 bytes in each row. Check both counts again after verification.","重开双方应用，重新分享原样本。接收端选择历史 → 刷新 → 换位置续传。换到另一个空目录，粘贴新邀请，查看预计用量。两行各应为 134217728 字节。完成校验后再对比两项实际数量。");
  set("fixture","Generate 256 MiB sample","生成 256 MiB 样本");
  set("warning","The original checkpoint continues to occupy space. Reports are optional and public. Omit invitations, paths and logs.","原断点仍占用空间。反馈完全自愿，GitHub 账号及选项公开。请勿附上邀请、路径或日志。");
  set("feedback","Report a Beta 6 test ↗","反馈第六版实测 ↗");
  set("guide","Desktop and CLI guide","桌面与命令行指南");
  set("source","Reproduce the two-location test","复现双断点测试");
  try{history.replaceState(null,"","?"+t("en","zh")+"&case="+preset+(edited?"&blocks="+grid.join(""):"")+"&cap="+cap);}catch{}
}
function adjust(v){$("budget").value=v;draw();}
$("fixture").onclick=()=>{
  try{saveTrialSample(false);set("made","Check Downloads for sample-256MiB.bin.","请在下载中查找 sample-256MiB.bin。");}
  catch{set("made","Could not create the sample.","未能创建样本。");}
};
$("language").onclick=()=>{zh=!zh;draw();};
$("less").onclick=()=>adjust(Number($("budget").value)-1);
$("more").onclick=()=>adjust(Number($("budget").value)+1);
$("budget").oninput=draw;
choose(Object.hasOwn(sets,query.get("case"))?query.get("case"):"both");
if(/^[0123]{64}$/.test(query.get("blocks"))){
  grid=query.get("blocks").split("").map(Number);edited=true;
}
if(/^\d{1,3}$/.test(query.get("cap")))$("budget").value=query.get("cap");
draw();
