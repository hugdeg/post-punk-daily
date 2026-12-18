/* Post-Punk Daily community: explicit voting, optional analytics. */
(()=>{"use strict";
const endpoint="https://gyyhspebogiqwberxnid.supabase.co/functions/v1/ppd-community",apiKey="sb_publishable_Zza517tGyNv0vLfckKew8A_oDjgFvum";
const storage=(s,k,v)=>{try{const st=s==="local"?localStorage:sessionStorage;if(v===undefined)return st.getItem(k);if(v===null)st.removeItem(k);else st.setItem(k,v);return v}catch{return null}};
const random=()=>Array.from(crypto.getRandomValues(new Uint8Array(32)),c=>c.toString(16).padStart(2,"0")).join("");
const valid=t=>typeof t==="string"&&/^[a-f0-9]{64}$/.test(t);
let voteToken=storage("local","ppd-vote-token"),sessionToken=null,consent=storage("local","ppd-audience"),source="direct";
const votes=new Map(),drafts=new Map(),results=new Map(),comments=new Map(),sent=new Set();let ready=false;
const params=new URLSearchParams(location.search),originSource=params.get("utm_source");const knownSources=["whatsapp","facebook","x","partage","copie"];
if(knownSources.includes(originSource))source=originSource;else if(document.referrer&&!document.referrer.startsWith(location.origin))source="external";
if(consent==="yes"){source=knownSources.includes(originSource)?originSource:storage("session","ppd-audience-source")||source;storage("session","ppd-audience-source",source)}
async function call(body){const r=await fetch(endpoint,{method:body?"POST":"GET",headers:{apikey:apiKey,...(body?{"Content-Type":"application/json"}:{})},...(body?{body:JSON.stringify(body)}:{})});if(!r.ok)throw Error("HTTP "+r.status);return r.json()}
function updateData(x){if(Array.isArray(x.results)){results.clear();for(const row of x.results)results.set(row.artist_id,row)}if(Array.isArray(x.comments)){comments.clear();for(const c of x.comments){if(!comments.has(c.artist_id))comments.set(c.artist_id,[]);comments.get(c.artist_id).push(c.comment)}}}
function node(tag,text="",cls=""){const el=document.createElement(tag);if(text)el.textContent=text;if(cls)el.className=cls;return el}
const labels={like:"J’aime",mixed:"Mitigé",dislike:"Pas mon style"};
const glyphs={like:"👍",mixed:"😐",dislike:"👎"};
function displayStats(box,id){
 box.replaceChildren();if(!votes.has(id))return;const r=results.get(id);if(!r)return;
 const total=Number(r.total)||0;box.append(node("div",total+" avis · "+Number(r.known||0)+" connaissaient déjà","muted"));
 if(total)for(const [rating,key] of [["like","likes"],["mixed","mixed"],["dislike","dislikes"]]){
  const n=Number(r[key])||0,p=Math.round(n*100/total),line=node("div","","ppd-stat"),bar=node("span","","ppd-bar"),fill=node("span","","ppd-bar-fill "+rating);fill.style.width=p+"%";bar.append(fill);line.append(node("span",labels[rating]),bar,node("span",p+" %"));box.append(line)
 }
 for(const comment of comments.get(id)||[]){box.append(node("p",comment,"ppd-comment"))}
}
function refresh(){document.querySelectorAll(".ppd-community").forEach(w=>{const id=w.dataset.artist,stats=w.querySelector(".ppd-results");displayStats(stats,id)})}
function attach(b,article){
 const id=b.id,area=node("div","","tool-row ppd-community");area.dataset.artist=id;
 area.append(node("div","Votre avis","tool-heading eyebrow"));
 let draft=drafts.get(id)||votes.get(id)||{rating:"",already_known:false,comment:""};
 const buttons=node("div","","ppd-vote-buttons"),status=node("p","","status-feedback");status.setAttribute("role","status");
 const stats=node("div","","ppd-results"),save=node("button","Enregistrer mon avis","ppd-save"),remove=node("button","Retirer mon avis","ppd-remove");
 const known=node("input");known.type="checkbox";known.checked=!!draft.already_known;
 const label=node("label","","ppd-known");label.append(known,node("span","Je connaissais déjà ce groupe"));
 const text=node("textarea");text.maxLength=800;text.rows=2;text.placeholder="Un commentaire (facultatif)…";text.setAttribute("aria-label","Commentaire facultatif");text.value=draft.comment||"";
 const note=node("p","Avis sans compte. Commentaire publié uniquement après modération. Ne pas saisir de données personnelles.","ppd-note muted");
 const groups={};
 function saveDraft(){drafts.set(id,{rating:draft.rating,already_known:known.checked,comment:text.value})}
 for(const rating of Object.keys(labels)){const btn=node("button","","ppd-choice");btn.type="button";btn.dataset.rating=rating;btn.setAttribute("aria-pressed",String(draft.rating===rating));btn.append(node("span",glyphs[rating],"ppd-glyph"),node("span",labels[rating]));btn.onclick=()=>{draft={...draft,rating};for(const x of Object.values(groups))x.setAttribute("aria-pressed",String(x===btn));saveDraft();save.disabled=false};groups[rating]=btn;buttons.append(btn)}
 known.onchange=saveDraft;text.oninput=saveDraft;save.type=remove.type="button";save.disabled=!draft.rating;remove.hidden=!votes.has(id);
 save.onclick=async()=>{if(!draft.rating)return;save.disabled=true;remove.disabled=true;status.textContent="Enregistrement…";try{
   if(!valid(voteToken)){voteToken=random();if(storage("local","ppd-vote-token",voteToken)===null)throw Error("storage")}
   const record={rating:draft.rating,already_known:known.checked,comment:text.value.trim()};
   updateData(await call({action:"vote",artist:id,token:voteToken,rating:record.rating,known:record.already_known,comment:record.comment}));
   votes.set(id,record);drafts.delete(id);remove.hidden=false;status.textContent=record.comment?"Avis enregistré · commentaire en attente de modération.":"Avis enregistré.";refresh()
  }catch{status.textContent="Enregistrement impossible. Réessaie dans quelques instants."}finally{save.disabled=!draft.rating;remove.disabled=false}};
 remove.onclick=async()=>{if(!valid(voteToken))return;save.disabled=remove.disabled=true;try{updateData(await call({action:"delete",artist:id,token:voteToken}));votes.delete(id);drafts.delete(id);draft={rating:"",already_known:false,comment:""};known.checked=false;text.value="";for(const x of Object.values(groups))x.setAttribute("aria-pressed","false");remove.hidden=true;status.textContent="Avis retiré.";refresh()}catch{status.textContent="Impossible de retirer l’avis."}finally{save.disabled=!draft.rating;remove.disabled=false}};
 area.append(buttons,label,text,note,save,remove,status,stats);displayStats(stats,id);
 const tools=article.querySelector(".discovery-tools");if(tools){let share=[...tools.children].find(r=>r.querySelector(".tool-heading")?.textContent.trim()==="Partager");tools.insertBefore(area,share||null)}
 if(ready&&votes.has(id)&&!drafts.has(id)){/* initial form uses restored vote */}
}
async function initializeVotes(){
 try{const x=await call();updateData(x);if(valid(voteToken)){const m=await call({action:"mine",token:voteToken});for(const vote of m.votes||[])votes.set(vote.artist_id,vote);document.querySelectorAll(".ppd-community").forEach(old=>{const id=old.dataset.artist;if(!drafts.has(id)&&votes.has(id)){const a=old.closest("article");old.remove();attach({id},a)}})}ready=true;refresh()}catch{/* public pages stay usable */}
}
function track(kind,artist="",target=""){
 if(consent!=="yes")return;
 if(!sessionToken){sessionToken=storage("session","ppd-audience-session");if(!valid(sessionToken)){sessionToken=random();storage("session","ppd-audience-session",sessionToken)}}
 const key=kind+"|"+artist+"|"+target;if(sent.has(key))return;sent.add(key);
 const device=innerWidth<=760?"mobile":innerWidth<=1024?"tablet":"desktop";
 call({action:"event",token:sessionToken,kind,artist,target,source,device}).catch(()=>sent.delete(key));
}
let observer;
function observe(){if(consent!=="yes")return;track("page",document.body.dataset.artist||"",document.body.dataset.artist?"artist":"journal");
 if("IntersectionObserver" in window){
  if(!observer)observer=new IntersectionObserver(entries=>{for(const e of entries)if(e.isIntersecting){track("artist_view",e.target.closest("article")?.id||"");observer.unobserve(e.target)}},{threshold:.6});
  document.querySelectorAll("#cards article[id] h2").forEach(h=>observer.observe(h));
 }}
function consentUI(){
 const panel=document.getElementById("ppd-audience-panel"),settings=document.getElementById("ppd-audience-settings");if(!panel||!settings)return;
 const sync=()=>{panel.hidden=consent==="yes"||consent==="no";settings.textContent="Mesure d’audience : "+(consent==="yes"?"activée":"désactivée")+" · Modifier"};
 const choose=value=>{consent=value;storage("local","ppd-audience",value);if(value==="yes"){storage("session","ppd-audience-source",source);observe()}else{sessionToken=null;storage("session","ppd-audience-session",null);storage("session","ppd-audience-source",null);if(observer)observer.disconnect();sent.clear()}sync()};
 document.getElementById("ppd-audience-yes").onclick=()=>choose("yes");document.getElementById("ppd-audience-no").onclick=()=>choose("no");settings.onclick=()=>{panel.hidden=!panel.hidden;panel.scrollIntoView({block:"nearest"})};sync();
}
document.addEventListener("click",e=>{const a=e.target.closest(".discovery-tools .social"),row=a?.closest(".tool-row");if(a&&row){const id=a.closest("article")?.id||"",section=row.querySelector(".tool-heading")?.textContent.trim(),target=["wa","fb","x","bc","yt","spotify","deezer","qobuz","ig","web","links","tt","bsky","sc","apple","page","disc"].find(c=>a.classList.contains(c))||"native";if(section==="Partager")track("share",id,target);else if(section==="Réseaux & plateformes")track("platform",id,target)}const btn=e.target.closest("#nav button");if(btn)track("nav","",btn.dataset.page||"")});
document.addEventListener("change",e=>{if(["genre","date","country","sort","q"].includes(e.target.id))track("filter","",e.target.id)});
window.PPDCommunity={attach,observe};
document.addEventListener("DOMContentLoaded",()=>{consentUI();observe();initializeVotes()});
})();