import {verifyGithubOIDC,isRecoveryIdentity} from './github-oidc.mjs';
import {notifyPush} from './push.mjs';
// Single-purpose credential. Never accept a service-role key from GitHub.
const base=Deno.env.get("SUPABASE_URL")||"";
function envKey(){try{return JSON.parse(Deno.env.get("SUPABASE_SECRET_KEYS")||"{}").default||Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")||""}catch{return Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")||""}}
const key=envKey(), secret=Deno.env.get("PPD_SOCIAL_WORKER_TOKEN")||"";
const headers={"Content-Type":"application/json","Cache-Control":"no-store","X-Content-Type-Options":"nosniff"};
const reply=(body,status=200)=>new Response(JSON.stringify(body),{status,headers});
async function auth(value:string){
 if(secret.length<32||value.length<32||value.length>512)return false;
 const encoder=new TextEncoder();
 const [a,b]=await Promise.all([secret,value].map(async s=>new Uint8Array(await crypto.subtle.digest("SHA-256",encoder.encode(s)))));
 let diff=0;for(let i=0;i<a.length;i++)diff|=a[i]^b[i];return diff===0;
}
async function db(query:Record<string,string>,method="GET",body?:unknown,prefer?:string){
 const rsp=await fetch(base+"/rest/v1/ppd_social_publications?"+new URLSearchParams(query),{
  method,headers:{apikey:key,...(key.startsWith("eyJ")?{Authorization:"Bearer "+key}:{}),"Content-Type":"application/json",...(prefer?{Prefer:prefer}:{})},
  ...(body===undefined?{}:{body:JSON.stringify(body)})
 });
 if(!rsp.ok)throw Error("ledger failure");const text=await rsp.text();return text?JSON.parse(text):null;
}
// Reuse the private, already subscribed admin Web Push channel. No artist data is sent.
async function pushDb(path:string,method="GET",body?:unknown,prefer?:string){
 if(!path.startsWith("ppd_admin_push?"))throw Error("push table guard");
 const rsp=await fetch(base+"/rest/v1/"+path,{
  method,headers:{apikey:key,...(key.startsWith("eyJ")?{Authorization:"Bearer "+key}:{}),"Content-Type":"application/json",...(prefer?{Prefer:prefer}:{})},
  signal:AbortSignal.timeout(5000),...(body===undefined?{}:{body:JSON.stringify(body)})
 });
 if(!rsp.ok)throw Error("push database failure");
 const text=await rsp.text();return text?JSON.parse(text):null;
}
function notifyFollowTask(){
 // Never await this in publication processing; the database trigger has already
 // created the administrative task. A notification failure is recorded separately.
 try{
  const runtime=(globalThis as typeof globalThis & {EdgeRuntime?:{waitUntil(p:Promise<unknown>):void}}).EdgeRuntime;
  const task=notifyPush(pushDb).then(result=>{console.log("PPD Facebook follow admin notification: "+result)}).catch(()=>{console.warn("PPD Facebook follow admin notification failed")});
  runtime?.waitUntil(task);
 }catch{console.warn("PPD Facebook follow admin notification unavailable")}
}
const isId=(s:unknown)=>typeof s==="string"&&s.length<=100&&/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(s);
// Read only the existing verified publication queue, never user proposals.
async function verifiedSiteRows(query:Record<string,string>){
 const rsp=await fetch(base+"/rest/v1/ppd_publication_queue?"+new URLSearchParams({state:"eq.verified",select:"artist_id",...query}),{
  headers:{apikey:key,...(key.startsWith("eyJ")?{Authorization:"Bearer "+key}:{})},signal:AbortSignal.timeout(6000)
 });
 if(!rsp.ok)throw Error("publication queue unavailable");
 const rows=await rsp.json();
 if(!Array.isArray(rows)||rows.some(x=>!isId(x.artist_id)))throw Error("invalid publication queue");
 return rows;
}
async function recoverableSites(){
 // No replay of older editorial history, and no retry of a write which
 // might already have succeeded. Each scheduled run has a small budget.
 const since=new Date(Math.max(Date.parse("2026-12-30T23:00:00Z"),Date.now()-14*86400000)).toISOString();
 const verified=await verifiedSiteRows({verified_at:"gte."+since,order:"verified_at.asc",limit:"50"});
 const ids=[...new Set(verified.map(x=>x.artist_id))];
 if(!ids.length)return [];
 const rows=await db({artist_id:"in.("+ids.join(",")+")",network:"eq.facebook",select:"artist_id,state,attempts"});
 return ids.filter(id=>!rows.some(x=>x.artist_id===id)||rows.some(x=>x.artist_id===id&&x.state==="pending"&&x.attempts===0)).slice(0,4);
}
const validDate=(s:unknown)=>typeof s==="string"&&/^\d{4}-\d{2}-\d{2}$/.test(s)&&Number.isFinite(Date.parse(s))&&new Date(s).toISOString().slice(0,10)===s;
const uuid=(s:unknown)=>typeof s==="string"&&/^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(s);
Deno.serve(async req=>{
 if(req.method!=="POST")return reply({error:"method"},405);
 const oidc=req.headers.get("x-ppd-oidc")||"", legacy=req.headers.get("x-ppd-worker")||"";
 if(oidc&&legacy)return reply({error:"forbidden"},403);
 if(oidc?!await verifyGithubOIDC(oidc):!await auth(legacy))return reply({error:"forbidden"},403);
 try{
  if(Number(req.headers.get("content-length")||0)>10000)return reply({error:"size"},413);
  const raw=await req.text();if(raw.length>10000)return reply({error:"size"},413);
  let b;try{b=JSON.parse(raw)}catch{return reply({error:"invalid"},400)}
  if(oidc&&b&&b.action==="probe"&&Object.keys(b).length===1)return reply({ok:true,credential:"github-oidc"});
  const recovery=Boolean(oidc)&&isRecoveryIdentity(oidc);
  if(recovery&&b&&b.action==="pending_site"&&Object.keys(b).length===1)return reply({artists:await recoverableSites()});
  // Federated identity is restricted to Facebook site dispatch; it cannot use
  // the existing social-network or WhatsApp-gated claim path.
  if(oidc&&(!b||b.network!=="facebook"||!["prepare","claim_site","finish"].includes(b.action)))return reply({error:"forbidden"},403);
  if(!b||!isId(b.artist_id)||!["facebook","instagram","whatsapp"].includes(b.network))return reply({error:"invalid"},400);
  if(recovery&&(await verifiedSiteRows({artist_id:"eq."+b.artist_id,limit:"2"})).length!==1)return reply({error:"unverified_site"},409);
  const q={artist_id:"eq."+b.artist_id,network:"eq."+b.network};
  const now=new Date().toISOString();
  if(b.action==="prepare"){
   if(typeof b.artist_name!=="string"||!b.artist_name.trim()||b.artist_name.length>140||!validDate(b.discovery_date)||typeof b.message!=="string"||!b.message.trim()||b.message.length>2400)return reply({error:"invalid"},400);
   if(oidc){
    const manifest=await fetch("https://post-punk-daily.deghorain.com/data/social-publications.json",{redirect:"error",cache:"no-store",signal:AbortSignal.timeout(5000)});
    if(!manifest.ok)throw Error("site verification failure");
    const live=await manifest.json();
    if(!Array.isArray(live)||live.filter(x=>x.id===b.artist_id&&x.name===b.artist_name&&x.date===b.discovery_date&&typeof x.text==="string"&&(b.message===x.text||b.message.startsWith(x.text+"\n\nPhoto : "))).length!==1)return reply({error:"site_gate"},409);
   }
   await db({on_conflict:"artist_id,network"},"POST",{artist_id:b.artist_id,artist_name:b.artist_name,discovery_date:b.discovery_date,network:b.network,message:b.message,state:b.network==="whatsapp"?"manual":"pending"},"resolution=ignore-duplicates,return=minimal");
  }
  const rows=await db({...q,select:"state,attempts,claim,updated_at,next_attempt_at,discovery_date,message"});
  if(rows.length!==1)return reply({error:"missing"},404);
  const row=rows[0];
  if(b.action==="prepare"){
   if(row.discovery_date!==b.discovery_date||row.message!==b.message)return reply({error:"editorial_version_changed"},409);
   return reply({state:row.state});
  }
  if(b.action==="claim"||b.action==="claim_site"){
   const site=b.action==="claim_site";
   if(site){
    // Separate first-attempt-only Facebook path. The historical WhatsApp gate is unchanged.
    const canonical="https://post-punk-daily.deghorain.com/artistes/"+b.artist_id+"/";
    const today=new Date().toLocaleDateString("sv-SE",{timeZone:"Europe/Paris"});
    if(b.network!=="facebook"||b.site_url!==canonical||row.discovery_date<"2026-12-26"||row.discovery_date>today)return reply({error:"site_gate"},400);
    if(row.state!=="pending"||row.attempts!==0)return reply({state:row.state});
    const manifest=await fetch("https://post-punk-daily.deghorain.com/data/social-publications.json",{redirect:"error",cache:"no-store"});
    if(!manifest.ok)throw Error("site verification failure");
    const live=await manifest.json();
    if(!Array.isArray(live)||live.filter(x=>x.id===b.artist_id&&x.date===row.discovery_date&&x.url===canonical&&typeof x.text==="string"&&row.message.startsWith(x.text)).length!==1)return reply({error:"site_gate"},409);
   }else{
    if(b.network==="whatsapp"||!["pending","retry"].includes(row.state)||row.attempts>=5||Date.parse(row.next_attempt_at)>Date.parse(now))return reply({state:row.state});
    const gate=await db({artist_id:"eq."+b.artist_id,network:"eq.whatsapp",state:"eq.published",discovery_date:"eq."+row.discovery_date,select:"artist_id"});
    if(gate.length!==1)return reply({state:"pending"});
   }
   const claim=crypto.randomUUID();
   const changed=await db({...q,state:"eq."+row.state,attempts:"eq."+row.attempts,updated_at:"eq."+row.updated_at},"PATCH",{state:"sending",claim,attempts:row.attempts+1,updated_at:now,code:null},"return=representation");
   return reply(changed.length===1?{state:"sending",claim}:{state:"sending"});
  }
  if(b.action==="finish"){
   if(!uuid(b.claim)||!["published","retry","blocked","uncertain"].includes(b.state)||typeof b.code!=="string"||! /^[a-z_]{1,50}$/.test(b.code)||!(b.state==="published"?typeof b.remote_id==="string"&&/^[0-9_]{1,100}$/.test(b.remote_id):b.remote_id===null))return reply({error:"invalid"},400);
   if(row.state!=="sending"||row.claim!==b.claim)return reply({error:"conflict"},409);
   const state=b.state==="retry"&&row.attempts>=5?"blocked":b.state;
   const changed=await db({...q,state:"eq.sending",claim:"eq."+b.claim},"PATCH",{
    state,claim:null,code:state!==b.state?"retry_limit":b.code,remote_id:b.remote_id,updated_at:now,
    published_at:state==="published"?now:null,next_attempt_at:new Date(Date.now()+Math.min(3600,120*2**row.attempts)*1000).toISOString()
   },"return=representation");
   if(changed.length===1&&b.network==="facebook"&&state==="published")notifyFollowTask();
   return changed.length===1?reply({state}):reply({error:"conflict"},409);
  }
  return reply({error:"invalid"},400);
 }catch{return reply({error:"unavailable"},503)}
});
