(()=>{"use strict";
const get=k=>{try{return localStorage.getItem(k)}catch{return null}};
const put=(k,v)=>{try{localStorage.setItem(k,JSON.stringify(v));return true}catch{return false}};
const parse=s=>{try{return JSON.parse(s)}catch{return null}};
const a="ppd-audience",m="ppd.media.v1",max=180*86400000;
function aud(){const x=get(a);return x==="no"||parse(x)?.value==="no"?false:true}
function media(){const x=parse(get(m));if(x?.allowed===false)return false;if(x?.allowed===true&&Date.now()>=x.at&&Date.now()-x.at<max)return true;return null}
function render(){const av=aud(),mv=media();document.getElementById("audience-status").textContent="Mesure d’audience : "+(av?"activée":"désactivée");document.getElementById("audience-toggle").textContent=av?"Désactiver les statistiques":"Activer les statistiques";document.getElementById("media-status").textContent="Lecteurs externes : "+(mv===true?"autorisés":mv===false?"désactivés":"en attente d’autorisation");document.getElementById("media-enable").disabled=mv===true;document.getElementById("media-disable").disabled=mv===false}
document.getElementById("audience-toggle").onclick=()=>{if(!put(a,{value:aud()?"no":"yes",version:3,at:Date.now()})){document.getElementById("audience-status").textContent="Impossible de mémoriser le choix dans ce navigateur";return}render()};
const setMedia=allowed=>{if(!put(m,{allowed,at:Date.now()})){document.getElementById("media-status").textContent="Impossible de mémoriser le choix dans ce navigateur";return}render()};document.getElementById("media-enable").onclick=()=>setMedia(true);document.getElementById("media-disable").onclick=()=>setMedia(false);
render();
})();
