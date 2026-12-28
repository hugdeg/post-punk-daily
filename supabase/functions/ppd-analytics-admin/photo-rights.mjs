// Authenticated admin view of the canonical GitHub registry.
const REPO="https://api.github.com/repos/hugdeg/post-punk-daily";
const idOK=x=>typeof x==="string"&&x.length<=100&&/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(x);
const safeURL=x=>{try{const u=new URL(x);return u.protocol==="https:"&&!u.username&&!u.password?u.href:null}catch{return null}};
const day=x=>typeof x==="string"&&/^\d{4}-\d{2}-\d{2}$/.test(x)?x:null;
const str=(x,max=2000)=>typeof x==="string"?x.slice(0,max):"";
export function summarizeRights(html,rights){
 const bandLiteral=html.match(/const bands=(\[[\s\S]*?\]);/), photoLiteral=html.match(/const photos=(\{[\s\S]*?\});const photo=/);
 if(!bandLiteral||!photoLiteral||!Array.isArray(rights)||rights.length>2000)throw Error("Invalid photo register");
 // Catalogue is JSON, never execute repository content.
 const bands=JSON.parse(bandLiteral[1]),photos=JSON.parse(photoLiteral[1]),catalog=new Map(),seen=new Set();
 for(const b of bands){
  if(!idOK(b.id)||catalog.has(b.id))throw Error("Invalid artist");
  const p=b.photo||photos[b.id];
  if(!p?.url)throw Error("Missing artist photo");
  catalog.set(b.id,{name:str(b.name,140),main:p.url,fallback:p.externalFallback?.url});
 }
 const result=rights.map(x=>{
  if(!idOK(x.artist)||!safeURL(x.url)||!safeURL(x.source)||!["authorized","pending_existing","pending_editor_approved"].includes(x.status)||seen.has(x.artist+"\n"+x.url))throw Error("Invalid rights record");
  seen.add(x.artist+"\n"+x.url);
  const a=catalog.get(x.artist),request=x.request||{},authorized=x.status==="authorized"&&typeof x.permission_evidence==="string"&&Boolean(x.permission_evidence.trim());
  const state=authorized?"authorized":request.state==="sent"?"requested":"unconfirmed";
  return {artist_id:x.artist,name:a?.name||x.artist,url:safeURL(x.url),source:safeURL(x.source),credit:str(x.credit,300),
    role:a?.main===x.url?"primary":a?.fallback===x.url?"fallback":"historical",
    state, local_hosted:x.url.startsWith("https://post-punk-daily.deghorain.com/data/artist-photos/"), channel:str(request.channel,40),request_date:day(request.reported_on),granted_date:day(request.granted_reported_on),reviewed_on:day(x.reviewed_on),
    facebook:Boolean(authorized&&x.facebook?.url===x.url&&typeof x.facebook.permission_evidence==="string"&&x.facebook.permission_evidence.trim()),
    qualification:str(x.note,4000)};
 });
 for(const [id,a] of catalog){if(!seen.has(id+"\n"+a.main)||(a.fallback&&!seen.has(id+"\n"+a.fallback)))throw Error("Missing photo rights record")}
 return result.sort((a,b)=>a.name.localeCompare(b.name,"fr")||["primary","fallback","historical"].indexOf(a.role)-["primary","fallback","historical"].indexOf(b.role));
}
export async function fetchPhotoRights(github,fetcher=fetch){
 const common={Accept:"application/vnd.github+json","X-GitHub-Api-Version":"2026-03-10","User-Agent":"Post-Punk-Daily-Admin",...(github?{Authorization:"Bearer "+github}:{})};
 const get=async(path,raw=false)=>{
  const response=await fetcher(REPO+path,{headers:{...common,...(raw?{Accept:"application/vnd.github.raw+json"}:{})},method:"GET",redirect:"error",signal:AbortSignal.timeout(12000)});
  if(!response.ok)throw Error("Photo register unavailable");
  if(raw){const body=await response.text();if(body.length>2_000_000)throw Error("Photo register size");return body}
  return response.json();
 };
 // Pin both files to the same commit, not a moving main branch.
 const {sha}=await get("/commits/main");
 if(!/^[a-f0-9]{40}$/.test(sha||""))throw Error("Invalid revision");
 const [html,rights]=await Promise.all([get("/contents/index.html?ref="+sha,true),get("/contents/docs/photo-rights.json?ref="+sha,true)]);
 return {revision:sha,photos:summarizeRights(html,JSON.parse(rights))};
}

export const editStates=["unconfirmed","requested","authorized"];
export const editChannels=["","email","Messenger","Bandcamp","Instagram","Facebook","Autre"];
// Only the fixed workflow on main is callable, never arbitrary repository operations.
export async function dispatchPhotoRights(github,b,fetcher=fetch){
 if(!github) return {status:503,body:{error:"Connexion GitHub indisponible."}};
 if(!idOK(b.artist_id)||typeof b.url!=="string"||b.url.length>2500||!safeURL(b.url)||!editStates.includes(b.state)||!editChannels.includes(b.channel)||!(/^[a-f0-9]{40}$/).test(b.revision||""))
  return {status:400,body:{error:"Modification invalide."}};
 const snapshot=await fetchPhotoRights(github,fetcher);
 if(snapshot.revision!==b.revision)return {status:409,body:{error:"Le registre a changé. Actualise avant de modifier."}};
 const row=snapshot.photos.find(p=>p.artist_id===b.artist_id&&p.url===b.url);
 if(!row)return {status:404,body:{error:"Visuel introuvable."}};
 if(row.state==="authorized"&&row.local_hosted&&b.state!=="authorized")
  return {status:409,body:{error:"La photo autorisée est hébergée sur le site. Son retrait ou remplacement doit précéder une révocation."}};
 if(row.state===b.state&&(row.channel||"")===b.channel)return {status:200,body:{ok:true,unchanged:true}};
 try{
  const r=await fetcher(REPO+"/actions/workflows/photo-rights-update.yml/dispatches",{method:"POST",headers:{Authorization:"Bearer "+github,Accept:"application/vnd.github+json","X-GitHub-Api-Version":"2026-03-10","Content-Type":"application/json","User-Agent":"Post-Punk-Daily-Admin"},body:JSON.stringify({ref:"main",inputs:{revision:b.revision,artist:b.artist_id,url:b.url,state:b.state,channel:b.channel}}),redirect:"error",signal:AbortSignal.timeout(15000)});
  if(r.status===204)return {status:202,body:{queued:true}};
  if(r.status===200){const result=await r.json();return {status:202,body:{queued:true,run_id:Number.isSafeInteger(result.workflow_run_id)?result.workflow_run_id:null}}}
  return {status:502,body:{error:"GitHub n’a pas confirmé le lancement. Actualise le registre avant toute nouvelle tentative."}};
 }catch{return {status:502,body:{error:"Résultat incertain. Actualise le registre avant toute nouvelle tentative."}}}
}
