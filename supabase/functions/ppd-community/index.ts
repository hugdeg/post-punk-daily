// Post-Punk Daily: public aggregate reads and token-scoped writes.
// All database access uses a server-only key. No raw IP or raw token is stored.
// Network quotas use daily keyed digests, not analytics identifiers.
const ORIGIN = "https://hugdeg.github.io";
const MANIFEST = ORIGIN + "/post-punk-daily/data/artists.json";
const BASE = Deno.env.get("SUPABASE_URL") ?? "";
const KEY = (()=>{try{return JSON.parse(Deno.env.get("SUPABASE_SECRET_KEYS")||"{}").default||Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")||""}catch{return Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")||""}})();
const cors = {"Access-Control-Allow-Origin":ORIGIN,"Access-Control-Allow-Methods":"GET,POST,OPTIONS","Access-Control-Allow-Headers":"content-type,apikey,authorization","Vary":"Origin"};
const validArtist = x => typeof x==="string" && x.length<=100 && /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(x);
const validToken = x => typeof x==="string" && /^[a-f0-9]{64}$/.test(x);
const json = (body,status=200,cache="no-store") => new Response(JSON.stringify(body),{status,headers:{...cors,"Content-Type":"application/json; charset=utf-8","Cache-Control":cache,"X-Content-Type-Options":"nosniff",...(status===429?{"Retry-After":"60"}:{})}});
async function db(path,method="GET",body=undefined,prefer=""){
  const response=await fetch(BASE+"/rest/v1/"+path,{method,headers:{"apikey":KEY,...(KEY.startsWith("eyJ")?{"Authorization":"Bearer "+KEY}:{}),"Content-Type":"application/json",...(prefer?{"Prefer":prefer}:{})},...(body!==undefined?{body:JSON.stringify(body)}:{})});
  if(!response.ok) throw new Error("database "+response.status);
  const raw=await response.text();return raw?JSON.parse(raw):null;
}
const rpc=(name,args={})=>db("rpc/"+name,"POST",args);
const hash=async (kind,token)=>Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",new TextEncoder().encode(kind+":"+token))),x=>x.toString(16).padStart(2,"0")).join("");
const filter=(artist,visitor)=>new URLSearchParams({artist_id:"eq."+artist,visitor_hash:"eq."+visitor}).toString();
// Refresh the registry periodically; unknown IDs cannot trigger a manifest fetch per request.
let registry = null, registryUntil = 0, registryPending = null;
async function artists(){
  if(registry && Date.now()<registryUntil)return registry;
  if(!registryPending)registryPending=(async()=>{
    const rows=await db("ppd_artists?select=id");
    const known=new Set(rows.map(r=>r.id)), published=new Set();
    try{
      const r=await fetch(MANIFEST,{signal:AbortSignal.timeout(6000)});
      if(r.ok){const ids=await r.json();if(Array.isArray(ids))for(const id of ids)if(validArtist(id))published.add(id)}
    }catch{/* Existing artists remain usable. */}
    registry={known,published};registryUntil=Date.now()+60000;return registry;
  })().finally(()=>{registryPending=null});
  return registryPending;
}
async function ensureArtist(artist){
  if(!validArtist(artist))return false;
  const ids=await artists();
  if(ids.known.has(artist))return true;
  if(!ids.published.has(artist))return false;
  await db("ppd_artists?on_conflict=id","POST",{id:artist},"resolution=ignore-duplicates,return=minimal");
  ids.known.add(artist);return true;
}
const encoder=new TextEncoder();
let signingKey;
async function digest(label){
  signingKey??=crypto.subtle.importKey("raw",encoder.encode(KEY),{name:"HMAC",hash:"SHA-256"},false,["sign"]);
  return Array.from(new Uint8Array(await crypto.subtle.sign("HMAC",await signingKey,encoder.encode(label))),x=>x.toString(16).padStart(2,"0")).join("");
}
function networkHint(req){
  // Best effort, not authentication: managed-gateway header guarantees are not documented.
  // Never use the caller-controlled first member of a forwarded chain.
  const ip=(req.headers.get("cf-connecting-ip")||req.headers.get("x-forwarded-for")?.split(",").at(-1)||"").trim().toLowerCase();
  return ip.length<=64 && /^[0-9a-f:.]+$/.test(ip) && /[.:]/.test(ip) ? ip : "unknown";
}
async function quota(kind,token,req,artist=""){
  const now=new Date(),day=now.toISOString().slice(0,10),minute=Math.floor(now.getTime()/60000);
  const net=networkHint(req), config={vote:[2000,30,120,20,10],event:[10000,250,1200,120,60],mine:[5000,60,500,60,12]}[kind];
  const [global,personal,network,burst,personalBurst]=config;
  const prefix=kind+":",base=day+":"+kind+":";
  const buckets=[prefix+"all",prefix+token,prefix+"n:"+await digest(base+"net:"+net),prefix+"m:"+await digest(base+"minute:"+minute+":"+net),prefix+"b:"+await digest(base+"visitor:"+minute+":"+token)];
  const limits=[global,personal,network,burst,personalBurst];
  if(kind==="vote"){
    buckets.push(prefix+"a:"+await digest(base+"artist:"+artist+":"+net));limits.push(20);
  }
  return await rpc("ppd_take_quota_multi",{p_buckets:buckets,p_limits:limits});
}
const eventTargets={
  artist_view:[""],
  platform:["wa","fb","x","bc","yt","spotify","deezer","qobuz","ig","web","links","tt","bsky","sc","apple","page","disc","native"],
  share:["wa","fb","x","native"],
  nav:["all","albums","concerts"],
  filter:["genre","date","country","sort","q"]
};
function validEvent(b){
  if(!["whatsapp","facebook","x","partage","copie","direct","external"].includes(b.source)||
    !["mobile","tablet","desktop"].includes(b.device)||typeof b.artist!=="string"||typeof b.target!=="string")return false;
  if(b.kind==="page")return (b.artist===""&&b.target==="journal")||(validArtist(b.artist)&&b.target==="artist");
  if(!Object.hasOwn(eventTargets,b.kind)||!eventTargets[b.kind].includes(b.target))return false;
  return ["artist_view","platform","share"].includes(b.kind)?validArtist(b.artist):b.artist==="";
}
async function boundedBody(req){
  if(!/^application\/json(?:\s*;|$)/i.test(req.headers.get("content-type")||""))return {status:415};
  if(Number(req.headers.get("content-length")||0)>4096)return {status:413};
  if(!req.body)return {status:400};
  const reader=req.body.getReader(), chunks=[];let size=0;
  try{
    while(true){const {done,value}=await reader.read();if(done)break;size+=value.byteLength;
      if(size>4096){await reader.cancel();return {status:413}}chunks.push(value)}
    const bytes=new Uint8Array(size);let offset=0;
    for(const chunk of chunks){bytes.set(chunk,offset);offset+=chunk.byteLength}
    return {body:JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(bytes))};
  }catch{return {status:400}}finally{reader.releaseLock()}
}
async function summary(){
  const results=await rpc("ppd_summary");
  const comments=await db("ppd_votes?select=artist_id,comment&moderation=eq.approved&comment=not.is.null&order=updated_at.desc&limit=100");
  return {results,comments};
}
let summaryCache=null, summaryUntil=0, summaryPending=null;
async function publicSummary(){
  if(summaryCache&&Date.now()<summaryUntil)return summaryCache;
  if(!summaryPending)summaryPending=summary().then(data=>{summaryCache=data;summaryUntil=Date.now()+30000;return data}).finally(()=>summaryPending=null);
  return summaryPending;
}
Deno.serve(async req=>{
  if(req.method==="OPTIONS")return new Response(null,{status:204,headers:cors});
  if(req.headers.get("origin")&&req.headers.get("origin")!==ORIGIN)return json({error:"forbidden"},403);
  try{
    if(req.method==="GET")return json(await publicSummary(),200,"public, max-age=45");
    if(req.method!=="POST")return json({error:"method"},405);
    if(!KEY||!BASE)return json({error:"configuration"},503);
    const parsed=await boundedBody(req);if(parsed.status)return json({error:"invalid body"},parsed.status);
    const b=parsed.body;
    if(!b||typeof b!=="object"||Array.isArray(b))return json({error:"invalid"},400);
    if(b.action==="aggregate"){
      if(Object.hasOwn(b,"token")||!validEvent(b))return json({error:"invalid aggregate"},400);
      if(b.artist&&!await ensureArtist(b.artist))return json({error:"artist"},400);
      // Security quota only, separated from measurement and rotated daily.
      const bucket=await digest("audience-quota:"+new Date().toISOString().slice(0,10)+":"+networkHint(req));
      if(!await quota("event",bucket,req))return json({error:"rate"},429);
      await rpc("ppd_count_audience",{p_kind:b.kind,p_artist:b.artist,p_target:b.target,p_source:b.source,p_device:b.device});
      return json({ok:true});
    }
    if(!validToken(b.token))return json({error:"invalid"},400);
    if(b.action==="mine"){
      const visitor=await hash("vote",b.token);
      if(!await quota("mine",visitor,req))return json({error:"rate"},429);
      return json({votes:await db("ppd_votes?"+new URLSearchParams({visitor_hash:"eq."+visitor,select:"artist_id,rating,already_known,comment"}))});
    }
    if(b.action==="vote"||b.action==="delete"){
      const visitor=await hash("vote",b.token);
      if(!validArtist(b.artist))return json({error:"invalid"},400);
      if(b.action==="vote"&&(!["like","mixed","dislike"].includes(b.rating)||typeof b.known!=="boolean"||typeof b.comment!=="string"||b.comment.length>800))return json({error:"invalid"},400);
      if(!await ensureArtist(b.artist))return json({error:"artist"},400);
      if(!await quota("vote",visitor,req,b.artist))return json({error:"rate"},429);
      if(b.action==="delete"){
        await db("ppd_votes?"+filter(b.artist,visitor),"DELETE");
      }else{
        await rpc("ppd_save_vote",{p_artist:b.artist,p_hash:visitor,p_rating:b.rating,p_known:b.known,p_comment:b.comment});
      }
      summaryUntil=0;return json(await summary());
    }
    if(b.action==="event"){
      const session=await hash("event",b.token);
      if(!validEvent(b))return json({error:"invalid"},400);
      if(b.artist&&!await ensureArtist(b.artist))return json({error:"artist"},400);
      if(!await quota("event",session,req))return json({error:"rate"},429);
      await db("ppd_events?on_conflict=day,session_hash,artist_id,kind,target","POST",{session_hash:session,artist_id:b.artist,kind:b.kind,target:b.target,source:b.source,device:b.device},"resolution=ignore-duplicates,return=minimal");
      return json({ok:true});
    }
    return json({error:"invalid"},400);
  }catch(e){console.error("PPD request failed", e instanceof Error ? e.message : "unknown");return json({error:"service unavailable"},503)}
});
