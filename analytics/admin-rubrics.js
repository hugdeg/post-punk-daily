/* Local presentation preferences; no private data or credentials in this store. */
(()=>{
"use strict";
const key="ppd-admin-rubrics-v1",dash=document.getElementById("dash");
if(!dash)return;
const rubrics=[...dash.querySelectorAll("details.admin-rubric[data-rubric]")];
let saved={};try{const value=JSON.parse(localStorage.getItem(key));if(value&&typeof value==="object")saved=value}catch{}
for(const item of rubrics){
 // Always start with the user's priority actions in view.
 item.open=item.dataset.rubric==="myActions"||saved[item.dataset.rubric]===true;
}
function save(){
 const state={};
 for(const item of rubrics)if(item.dataset.rubric!=="myActions")state[item.dataset.rubric]=item.open;
 try{localStorage.setItem(key,JSON.stringify(state))}catch{}
}
for(const item of rubrics)item.addEventListener("toggle",save);
function setAll(open){for(const item of rubrics)item.open=open;save()}
document.getElementById("rubricOpenAll").onclick=()=>setAll(true);
document.getElementById("rubricCloseAll").onclick=()=>setAll(false);
function reveal(target){
 if(!target||!dash.contains(target))return false;
 const direct=rubrics.find(item=>item.parentElement===target);
 if(direct)direct.open=true;
 // Open the enclosing rubric (and nested details if a direct link points there).
 for(let node=target;node&&node!==dash;node=node.parentElement){
  if(node.tagName==="DETAILS")node.open=true;
 }
 return !!direct||!!target.closest("details.admin-rubric");
}
function targetFor(hash){if(!hash||hash==="#")return null;try{return document.getElementById(decodeURIComponent(hash.slice(1)))}catch{return null}}
function revealHash(scroll=false){
 const target=targetFor(window.location.hash);
 if(reveal(target)&&scroll&&!dash.hidden)target.scrollIntoView({block:"start"});
}
document.addEventListener("click",event=>{
 const link=event.target.closest?.('a[href^="#"]');
 if(!link||!dash.contains(link)||event.defaultPrevented||event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return;
 reveal(targetFor(link.getAttribute("href")));
},true);
window.addEventListener("hashchange",()=>revealHash(true));
window.PPDRubrics={reveal,revealHash};
})();
