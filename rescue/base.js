"use strict";
const r=globalThis.LanRescue, $=id=>document.getElementById(id);
const query=new URLSearchParams(location.search);
let zh=query.has("zh")||(!query.has("en") && navigator.language.startsWith("zh"));
const t=(en,cn)=>zh?cn:en;
const labels=Array.from(document.querySelectorAll("[data-zh]"),el=>[el,el.textContent]);
const num=n=>n.toLocaleString("en-US");
const bytes=n=>num(n)+t(" bytes"," 字节");
const show=(id,on)=>{$(id).hidden=!on;};
const txt=(id,str)=>{$(id).textContent=str;};
const pressed=(id,b)=>$(id).setAttribute("aria-pressed",String(b));
function translate(){
  document.documentElement.lang=t("en","zh-CN");
  for(const [el,en] of labels)el.textContent=t(en,el.dataset.zh);
  txt("lang",t("简体中文","English"));
  render();
}
$("lang").onclick=()=>{zh=!zh;translate();};
function save(blob,name){
  const link=document.createElement("a");
  const url=URL.createObjectURL(blob);
  link.href=url;link.download=name;
  document.body.append(link);link.click();link.remove();
  setTimeout(()=>URL.revokeObjectURL(url),30000);
}
function busy(value){
  for(const element of document.querySelectorAll("input,button"))element.disabled=value;
}
function explain(code){
  const errors={
    crypto:["Use HTTPS or a saved page with Web Crypto support.","请使用 HTTPS 或支持 Web Crypto 的离线浏览器。"],
    record:["Recovery data failed validation. Get the correct page again.","恢复数据未通过校验，请重新获取对应的修复页。"],
    copies:["Check both file sizes. Neither can exceed the original.","请检查副本，任一副本都不能比原件更大。"],
    size:["Choose a complete file between 1 MiB and 256 MiB.","请选择 1 MiB 至 256 MiB 的完整文件。"],
    expected:["The supplied SHA-256 does not match this page. Check the release version.","输入的 SHA-256 与本页不符，请核对发布版本。"],
    read:["Check the file selection, permissions and free memory.","请检查所选文件、读取权限和可用内存。"]
  };
  return t(...(Object.hasOwn(errors,code)?errors[code]:errors.read));
}
