(()=>{"use strict";
const tr=window.PPDLanguage?.t||((s)=>s);
const get=k=>{try{return localStorage.getItem(k)}catch{return null}};
const put=(k,v)=>{try{localStorage.setItem(k,JSON.stringify(v));return true}catch{return false}};
const parse=s=>{try{return JSON.parse(s)}catch{return null}};
const a="ppd-audience",m="ppd.media.v1";
function aud(){const x=get(a);return x==="no"||parse(x)?.value==="no"?false:true}
function media(){return parse(get(m))?.allowed!==false}
function render(){const av=aud(),mv=media();document.getElementById("audience-status").textContent=tr("Mesure d’audience : ")+(av?tr("activée"):tr("désactivée"));document.getElementById("audience-toggle").textContent=av?tr("Désactiver les statistiques"):tr("Activer les statistiques");document.getElementById("media-status").textContent=tr("Lecteurs externes : ")+(mv?tr("activés"):tr("désactivés"));document.getElementById("media-enable").disabled=mv===true;document.getElementById("media-disable").disabled=mv===false}
document.getElementById("audience-toggle").onclick=()=>{if(!put(a,{value:aud()?"no":"yes",version:3,at:Date.now()})){document.getElementById("audience-status").textContent=tr("Impossible de mémoriser le choix dans ce navigateur");return}render()};
const setMedia=allowed=>{if(!put(m,{allowed,at:Date.now()})){document.getElementById("media-status").textContent=tr("Impossible de mémoriser le choix dans ce navigateur");return}render()};document.getElementById("media-enable").onclick=()=>setMedia(true);document.getElementById("media-disable").onclick=()=>setMedia(false);
render();
})();
