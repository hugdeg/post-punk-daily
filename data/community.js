/* Post-Punk Daily community: explicit voting, anonymous audience counters with opt-out. */
(()=>{"use strict";
const tr=window.PPDLanguage?.t||((s)=>s);
const endpoint="https://gyyhspebogiqwberxnid.supabase.co/functions/v1/ppd-community",apiKey="sb_publishable_Zza517tGyNv0vLfckKew8A_oDjgFvum";
const storage=(s,k,v)=>{try{const st=s==="local"?localStorage:sessionStorage;if(v===undefined)return st.getItem(k);if(v===null)st.removeItem(k);else st.setItem(k,v);return v}catch{return null}};
const random=()=>Array.from(crypto.getRandomValues(new Uint8Array(32)),c=>c.toString(16).padStart(2,"0")).join("");
const valid=t=>typeof t==="string"&&/^[a-f0-9]{64}$/.test(t);
function readConsent(){
 const raw=storage("local","ppd-audience");
 if(raw==="no")return "no";
 try{if(JSON.parse(raw)?.value==="no")return "no"}catch{}
 return "yes";
}
let voteToken=storage("local","ppd-vote-token"),consent=readConsent(),source="direct";
storage("session","ppd-audience-session",null);storage("session","ppd-audience-source",null);
const votes=new Map(),drafts=new Map(),results=new Map(),comments=new Map(),sent=new Set();let ready=!valid(voteToken);
const params=new URLSearchParams(location.search),originSource=params.get("utm_source");const knownSources=["whatsapp","facebook","x","partage","copie"];
if(knownSources.includes(originSource))source=originSource;else if(document.referrer&&!document.referrer.startsWith(location.origin))source="external";
async function call(body){const r=await fetch(endpoint,{method:body?"POST":"GET",headers:{apikey:apiKey,...(body?{"Content-Type":"application/json"}:{})},...(body?{body:JSON.stringify(body)}:{})});if(!r.ok){const error=Error("HTTP "+r.status);error.status=r.status;throw error;}return r.json()}
function updateData(x){if(Array.isArray(x.results)){results.clear();for(const row of x.results)results.set(row.artist_id,row)}if(Array.isArray(x.comments)){comments.clear();for(const c of x.comments){if(!comments.has(c.artist_id))comments.set(c.artist_id,[]);comments.get(c.artist_id).push(c.comment)}}}
function node(tag,text="",cls=""){const el=document.createElement(tag);if(text)el.textContent=text;if(cls)el.className=cls;return el}
const labels={like:tr("J’aime"),mixed:tr("Mitigé"),dislike:tr("Pas mon style")};
const glyphs={like:"👍",mixed:"😐",dislike:"👎"};
const pending=new Set(),messages=new Map(),openDetails=new Set();
function state(id){return votes.get(id)||{rating:"",already_known:false,comment:""}}
function refresh(area){
 (area?[area]:document.querySelectorAll(".ppd-community")).forEach(w=>{
  const id=w.dataset.artist,name=w.dataset.name||id,v=state(id),r=results.get(id),busy=pending.has(id)||(!ready&&valid(voteToken));
  const voted=votes.has(id);
  for(const btn of w.querySelectorAll(".ppd-reaction")){
   const k=btn.dataset.rating,selected=v.rating===k,count=Number(r?.[{like:"likes",mixed:"mixed",dislike:"dislikes"}[k]])||0;
   btn.setAttribute("aria-pressed",String(selected));btn.setAttribute("aria-disabled",String(busy));
   btn.setAttribute("aria-label",labels[k]+" — "+name+(voted&&r?" : "+count+tr(" avis"):""));
   btn.title=selected?labels[k]+tr(" — retirer ma réaction"):labels[k];
   const num=btn.querySelector(".ppd-reaction-count");num.hidden=!voted||!r;num.textContent=String(count);
  }
  const details=w.querySelector(".ppd-details"),toggle=w.querySelector(".ppd-details-toggle");
  details.hidden=!openDetails.has(id);toggle.setAttribute("aria-expanded",String(!details.hidden));toggle.setAttribute("aria-disabled",String(busy));
  const save=w.querySelector(".ppd-detail-save");save.setAttribute("aria-disabled",String(busy||!voted));
  const status=w.querySelector(".ppd-status");const message=messages.get(id)||"";if(status.textContent!==message)status.textContent=message;
  const community=w.querySelector(".ppd-approved-comments");community.replaceChildren();
  if(voted&&openDetails.has(id))for(const comment of comments.get(id)||[])community.append(node("p",comment,"ppd-comment"));
 });
}
async function submit(id,rating,details,remove=false){
 if(pending.has(id)||(!ready&&valid(voteToken)))return false;
 pending.add(id);messages.delete(id);refresh();
 try{
  if(!valid(voteToken)){voteToken=random();if(storage("local","ppd-vote-token",voteToken)===null)throw Error("storage")}
  if(remove){updateData(await call({action:"delete",artist:id,token:voteToken}));votes.delete(id);drafts.delete(id);openDetails.delete(id)}
  else{const record={rating,already_known:!!details.already_known,comment:String(details.comment||"").trim()};updateData(await call({action:"vote",artist:id,token:voteToken,rating:record.rating,known:record.already_known,comment:record.comment}));votes.set(id,record)}
  messages.set(id,remove?tr("Réaction retirée."):tr("Réaction enregistrée."));return true;
 }catch(error){messages.set(id,error.status===429?tr("Trop de tentatives. Réessaie plus tard."):tr("Impossible d’enregistrer. Réessaie."));return false}
 finally{pending.delete(id);refresh()}
}
function attach(b,article){
 const id=b.id,area=node("div","","tool-row ppd-community");area.dataset.artist=id;area.dataset.name=b.name||article.querySelector("h3")?.textContent||id;area.setAttribute("role","group");area.setAttribute("aria-label",tr("Votre avis sur ")+area.dataset.name);
 const row=node("div","","ppd-reaction-row"),heading=node("span",tr("Votre avis"),"tool-heading eyebrow"),buttons=node("div","","ppd-vote-buttons");
 const details=node("div","","ppd-details"),toggle=node("button","","ppd-details-toggle"),status=node("p","","status-feedback ppd-status");status.setAttribute("role","status");status.setAttribute("aria-atomic","true");
 const panelId="ppd-details-"+id;details.id=panelId;toggle.type="button";toggle.title=tr("Commenter ou préciser mon avis");toggle.setAttribute("aria-label",tr("Commenter ou préciser mon avis — ")+area.dataset.name);toggle.setAttribute("aria-controls",panelId);toggle.append(node("span","💬","ppd-glyph"));toggle.firstChild.setAttribute("aria-hidden","true");
 const draft=drafts.get(id)||state(id);const known=node("input");known.type="checkbox";known.checked=!!draft.already_known;
 const label=node("label","","ppd-known");label.append(known,node("span",tr("Je connaissais déjà ce groupe")));
 const text=node("textarea");text.maxLength=800;text.rows=2;text.placeholder=tr("Un commentaire (facultatif)…");text.setAttribute("aria-label",tr("Commentaire facultatif — ")+area.dataset.name);text.setAttribute("aria-describedby","ppd-note-"+id);text.value=draft.comment||"";
 const note=node("p",tr("Choisissez une réaction avant d’enregistrer. Commentaires modérés ; ne partagez pas de données personnelles."),"ppd-note muted");
 note.id="ppd-note-"+id;const save=node("button",tr("Enregistrer les précisions"),"ppd-detail-save"),approved=node("div","","ppd-approved-comments");save.type="button";
 const saveDraft=()=>drafts.set(id,{already_known:known.checked,comment:text.value});
 known.onchange=saveDraft;text.oninput=saveDraft;
 for(const rating of Object.keys(labels)){
  const btn=node("button","","ppd-reaction");btn.type="button";btn.dataset.rating=rating;btn.append(node("span",glyphs[rating],"ppd-glyph"),node("span","","ppd-reaction-count"));
  btn.firstChild.setAttribute("aria-hidden","true");btn.onclick=async()=>{
   if(btn.getAttribute("aria-disabled")==="true")return;const before=state(id);const removing=before.rating===rating;
   if(removing&&before.comment&&!confirm(tr("Retirer cette réaction et le commentaire associé ?")))return;
   if(await submit(id,rating,before,removing)){
    if(removing){known.checked=false;text.value=""}
   }
  };buttons.append(btn);
 }
 toggle.onclick=()=>{if(toggle.getAttribute("aria-disabled")==="true")return;if(openDetails.has(id))openDetails.delete(id);else openDetails.add(id);refresh()};
 save.onclick=async()=>{if(save.getAttribute("aria-disabled")==="true")return;const v=state(id);if(!v.rating)return;const next={already_known:known.checked,comment:text.value};if(await submit(id,v.rating,next)){drafts.delete(id);messages.set(id,next.comment.trim()?tr("Commentaire en attente de modération."):tr("Précisions enregistrées."));openDetails.delete(id);refresh();toggle.focus()}};
 details.append(label,text,note,save,approved);row.append(heading,buttons,toggle);area.append(row,details,status);
 const tools=article.querySelector(".discovery-tools");if(tools){let share=[...tools.children].find(r=>r.querySelector(".tool-heading")?.textContent.trim()===tr("Partager"));tools.insertBefore(area,share||null)}
 refresh(area);
}
async function initializeVotes(){
 const initialToken=voteToken;
 try{const x=await call();updateData(x)}catch{/* public pages stay usable */}
 if(valid(initialToken)){
  try{const m=await call({action:"mine",token:initialToken});for(const vote of m.votes||[])votes.set(vote.artist_id,vote);
   document.querySelectorAll(".ppd-community").forEach(old=>{const id=old.dataset.artist;if(!drafts.has(id)&&votes.has(id)){const vote=state(id);old.querySelector("input[type=checkbox]").checked=vote.already_known;old.querySelector("textarea").value=vote.comment||""}});ready=true;
  }catch{for(const el of document.querySelectorAll(".ppd-community"))messages.set(el.dataset.artist,tr("Avis indisponibles. Actualise la page pour réessayer."))}
 }else ready=true;
 refresh()
}
function track(kind,artist="",target=""){
 if(consent!=="yes")return;
 const key=kind+"|"+artist+"|"+target;if(sent.has(key))return;sent.add(key);
 const device=innerWidth<=760?"mobile":innerWidth<=1024?"tablet":"desktop";
 call({action:"aggregate",kind,artist,target,source,device}).catch(error=>{if(error.status!==429)sent.delete(key)});
}
let observer;
function observe(){if(consent!=="yes")return;track("page",document.body.dataset.artist||"",document.body.dataset.artist?"artist":"journal");
 if("IntersectionObserver" in window){
  if(!observer)observer=new IntersectionObserver(entries=>{for(const e of entries)if(e.isIntersecting){track("artist_view",e.target.closest("article")?.id||"");observer.unobserve(e.target)}},{threshold:.6});
  document.querySelectorAll("#cards article[id] h3").forEach(h=>observer.observe(h));
 }}
function consentUI(){
 const panel=document.getElementById("ppd-audience-panel"),settings=document.getElementById("ppd-audience-settings");if(!panel||!settings)return;
 let openedFromSettings=false;const sync=()=>{panel.hidden=true;settings.setAttribute("aria-expanded",String(!panel.hidden));settings.textContent=tr("Mesure d’audience : ")+(consent==="yes"?tr("activée"):consent==="no"?tr("désactivée"):tr("non définie"))+tr(" · Modifier")};
 const choose=value=>{consent=value;storage("local","ppd-audience",JSON.stringify({value,version:3,at:Date.now()}));if(value==="yes"){observe()}else{if(observer)observer.disconnect()}sync();(openedFromSettings?settings:document.getElementById("heading"))?.focus();openedFromSettings=false};
 document.getElementById("ppd-audience-yes").onclick=()=>choose("yes");document.getElementById("ppd-audience-no").onclick=()=>choose("no");settings.onclick=()=>{panel.hidden=!panel.hidden;settings.setAttribute("aria-expanded",String(!panel.hidden));openedFromSettings=!panel.hidden;if(!panel.hidden)panel.focus()};sync();
}
document.addEventListener("click",e=>{const a=e.target.closest(".discovery-tools .social"),row=a?.closest(".tool-row");if(a&&row){const id=a.closest("article")?.id||"",section=row.querySelector(".tool-heading")?.textContent.trim(),target=["wa","fb","x","bc","yt","spotify","deezer","qobuz","ig","web","links","tt","bsky","sc","apple","page","disc"].find(c=>a.classList.contains(c))||"native";if(section===tr("Partager"))track("share",id,target);else if(section===tr("Réseaux & plateformes"))track("platform",id,target)}const btn=e.target.closest("#nav button");if(btn)track("nav","",btn.dataset.page||"")});
document.addEventListener("change",e=>{if(["genre","date","country","sort","q"].includes(e.target.id))track("filter","",e.target.id)});
window.PPDCommunity={attach,observe};
window.addEventListener("storage",e=>{if(e.key==="ppd-audience"){consent=readConsent();if(consent==="yes")observe();else if(observer)observer.disconnect();const settings=document.getElementById("ppd-audience-settings");if(settings)settings.textContent=tr("Mesure d’audience : ")+(consent==="yes"?tr("activée"):tr("désactivée"))+tr(" · Modifier")}});
document.addEventListener("DOMContentLoaded",()=>{consentUI();observe();initializeVotes()});
})();