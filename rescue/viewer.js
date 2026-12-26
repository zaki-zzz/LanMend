let record,error="",result,disk=null;
try{
  record=JSON.parse($("record").content.textContent);
  r.parse(record);
}catch{record=null;error="record";}
const fileName=releaseName(record?.sha256);
function render(){
  document.title=t("LanMend · Offline recovery","LanMend · 离线修复");
  txt("name",fileName || t("Recover your file","恢复文件"));
  txt("status",error?explain(error):"");
  $("status").classList.toggle("notice",!!error);
  if(!record){$("check").disabled=true;return;}
  txt("length",bytes(record.size));
  txt("hash","SHA-256 · "+record.sha256);
  show("clear",!!$("b").files.length);
  show("result",!!result);
  if(!result)return;
  const {output,fixed,remaining,borrowed,needed,neededBytes,lanes,joined}=result;
  txt("outcome",output?t("Whole file verified","整份文件校验通过"):t("More data needed","还需要更多数据"));
  txt("summary",t("From B · ","副本 B 提供 ")+num(borrowed.length)+
    t(" blocks. Restored · "," 块。校验数据恢复 ")+fixed.length+t(". Still missing · "," 块。仍缺 ")+num(remaining.length)+t(" blocks."," 块。")+
    (joined?.interior?t(" Rejoined two partial blocks in one group."," 已接回同组的两个残块。"):joined?t(" Two blocks shared a group. Reused "," 同组有两块受损，利用副本 ")+(joined.copy?"B":"A")+
      t("’s surviving "," 残留的 ")+bytes(joined.overlap)+t(" to restore both."," 同时恢复两块。"):""));
  txt("aligned",result.shiftedBytes?t("Verified after realigning from the end · ","从末尾重新对齐后核验通过 ")+bytes(result.shiftedBytes)+
    t(" across ","，共 ")+num(result.shifted.length)+t(" blocks."," 块。"):"");
  $("buckets").replaceChildren(...lanes.map((list,i)=>{
    const el=document.createElement("div");
    el.className=list.length>1?"bad":list.length?"fixed":"good";
    if(joined?.group===i)el.className="fixed";
    const label=document.createElement("small"),value=document.createElement("strong");
    label.textContent=t("Group ","第 ")+(i+1)+t(""," 组");
    value.textContent=joined?.group===i?t("Pair repaired","已修复两块"):list.length>1?num(list.length)+t(" gaps"," 块缺失"):
      list.length?t("Repaired","已修复"):t("Intact","完好");
    el.append(label,value);return el;
  }));
  txt("missing",output?($("expected").value.trim()?t("Matches the digest you entered.","与输入的校验值相符。"):t("Check the publisher’s digest before use.","使用前请另行核对发布者的校验值。")):
    t("One sufficient set of intact blocks (numbered from 0) · ","若补齐以下完整块即可继续（编号从 0 开始）· ")+
    needed.slice(0,16).join(", ")+(needed.length>16?" …":"")+t(". Total for all ","。所需 ")+
    num(needed.length)+t(" blocks · "," 块合计 ")+bytes(neededBytes)+t(". Try another copy.","。请尝试添加另一份副本。"));
  show("ready",!!output);
  txt("disk",disk===null?"":disk?t("Saved copy verified.","磁盘副本校验通过。"):t("Different file. Keep your inputs.","文件不符，请保留原副本。"));
}
function reset(){
  error="";result=null;disk=null;
  $("saved").value="";
  render();
}
for(const id of ["a","b","expected"])$(id).oninput=$(id).onchange=reset;
$("clear").onclick=()=>{$("b").value="";reset();};
$("check").onclick=async()=>{
  reset();busy(true);
  try{
    const expected=$("expected").value.trim().toLowerCase();
    if(expected && expected!==record.sha256)throw Error("expected");
    const a=$("a").files[0],b=$("b").files[0];
    if(!a)throw Error("read");
    result=await r.recover(record,b?[a,b]:[a],(i,n,phase)=>txt("status",
      (phase==="align"?t("Realigning ","重新对齐 "):phase==="seam"?t("Joining edges ","拼合两端 "):t("Checking ","正在核对 "))+i+" / "+n));
  }catch(e){error=e.message||"read";}
  finally{busy(false);render();}
  if(result)$("result").scrollIntoView({block:"nearest"});
};
$("save").onclick=()=>{
  if(result?.output)save(result.output,fileName || "recovered-"+record.sha256.slice(0,12)+".bin");
};
$("saved").onchange=async()=>{
  busy(true);disk=null;error="";
  try{
    const f=$("saved").files[0];
    if(f)disk=f.size===record.size && (await r.sum(await f.arrayBuffer()))===record.sha256;
  }catch{error="read";}
  finally{busy(false);render();}
};
translate();
