import {ensurePushKey,permittedEndpoint,notifyPush} from './push.mjs';
import {fetchPhotoRights,dispatchPhotoRights} from './photo-rights.mjs';
import {qualificationBatch,importQualifications,nextDiscovery} from './vivier-editorial.mjs';
import {fetchVivier} from './vivier.mjs';
import {vivierRunStatus,dispatchVivier} from './vivier-run.mjs';
// Private Post-Punk Daily analytics. Auth is verified server-side for every request.
const base=Deno.env.get("SUPABASE_URL")||"";
function envKey(name,fallback){try{return JSON.parse(Deno.env.get(name)||"{}").default||Deno.env.get(fallback)||""}catch{return Deno.env.get(fallback)||""}}
const key=envKey("SUPABASE_SECRET_KEYS","SUPABASE_SERVICE_ROLE_KEY"),pub=envKey("SUPABASE_PUBLISHABLE_KEYS","SUPABASE_ANON_KEY");
const origin="https://post-punk-daily.deghorain.com",headers={"Access-Control-Allow-Origin":origin,"Access-Control-Allow-Methods":"POST, OPTIONS","Access-Control-Allow-Headers":"authorization, apikey, content-type","Vary":"Origin","Cache-Control":"no-store","X-Content-Type-Options":"nosniff","Content-Type":"application/json"};
const reply=(data,status=200)=>new Response(JSON.stringify(data),{status,headers});
async function db(path,method="GET",body,prefer){const r=await fetch(base+"/rest/v1/"+path,{method,headers:{apikey:key,...(key.startsWith("eyJ")?{Authorization:"Bearer "+key}:{}),"Content-Type":"application/json",...(prefer?{Prefer:prefer}:{})},...(body!==undefined?{body:JSON.stringify(body)}:{})});if(!r.ok)throw Error("database "+r.status);const t=await r.text();return t?JSON.parse(t):null}
async function authenticate(req){
 const auth=req.headers.get("authorization")||"";
 if(!/^Bearer [A-Za-z0-9._-]{20,8192}$/.test(auth))return false;
 const r=await fetch(base+"/auth/v1/user",{headers:{apikey:pub,Authorization:auth}});
 if(!r.ok)return false;
 const user=await r.json();if(!user.email||!user.email_confirmed_at||user.is_anonymous===true)return false;
 const allowed=await db("ppd_admins?"+new URLSearchParams({email:"eq."+String(user.email).toLowerCase(),select:"email",limit:"1"}));
 if(allowed.length!==1)return false;
 // Decode claims only AFTER Auth validates the exact bearer token above.
 try{
  const payload=auth.slice(7).split(".")[1].replace(/-/g,"+").replace(/_/g,"/");
  const claims=JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(payload.padEnd(Math.ceil(payload.length/4)*4,"=")),c=>c.charCodeAt(0))));
  if(claims.sub!==user.id||claims.role!=="authenticated"||claims.is_anonymous===true)return false;
  const factors=Array.isArray(user.factors)?user.factors.filter(f=>f.status==="verified"&&f.factor_type==="totp").map(f=>({id:f.id,factor_type:f.factor_type,friendly_name:f.friendly_name||"Post-Punk Daily"})):[];
  return {aal2:claims.aal==="aal2",factors};
 }catch{return false}
}
const isDate=x=>typeof x==="string"&&/^\d{4}-\d{2}-\d{2}$/.test(x)&&Number.isFinite(Date.parse(x))&&new Date(x).toISOString().slice(0,10)===x;
const validId=x=>typeof x==="string"&&x.length<=100&&/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(x);
Deno.serve(async req=>{
 if(req.method==="OPTIONS")return new Response(null,{status:204,headers});
 if(req.headers.get("origin")&&req.headers.get("origin")!==origin)return reply({error:"forbidden"},403);
 if(req.method!=="POST")return reply({error:"method"},405);
 try{
  const identity=await authenticate(req);if(!identity)return reply({error:"Accès administrateur requis."},401);
  if(Number(req.headers.get("content-length")||0)>60000)return reply({error:"size"},413);
  const raw=await req.text();if(raw.length>60000)return reply({error:"size"},413);
  let b;try{b=JSON.parse(raw)}catch{return reply({error:"invalid"},400)}
  if(!b||typeof b!=="object")return reply({error:"invalid"},400);
  if(b.action==="auth-status")return reply(identity);
  if(!identity.aal2)return reply({error:"Double authentification requise.",code:"mfa_required"},403);
  if(b.action==="vivier-qualification-batch")return reply(await qualificationBatch(db));
  if(b.action==="vivier-qualification-import"){const r=await importQualifications(db,b);return reply(r.body,r.status)}
  if(b.action==="vivier-next")return reply(await nextDiscovery(db));
  if(b.action==="vivier")return reply(await fetchVivier(db));
  if(b.action==="vivier-run-status"||b.action==="vivier-run-start"){const github=Deno.env.get("PPD_GITHUB_TOKEN")||"";const r=b.action==="vivier-run-start"?await dispatchVivier(github):await vivierRunStatus(github);return reply(r.body,r.status)}
  if(b.action==="photo-rights")return reply(await fetchPhotoRights(Deno.env.get("PPD_GITHUB_TOKEN")||""));
  if(b.action==="photo-rights-update"){const result=await dispatchPhotoRights(Deno.env.get("PPD_GITHUB_TOKEN")||"",b);return reply(result.body,result.status)}
  if(b.action==="push-key")return reply({public_key:await ensurePushKey(db)});
  if(b.action==="push-subscribe"){
   const endpoint=permittedEndpoint(b.endpoint);if(!endpoint)return reply({error:"Adresse de notification invalide."},400);
   await ensurePushKey(db);await db("ppd_admin_push?id=eq.1","PATCH",{endpoint,last_result:null,last_attempt_at:null,vapid_token:null,token_origin:null,token_expires:null});
   return reply({ok:true});
  }
  if(b.action==="push-unsubscribe"){
   const endpoint=permittedEndpoint(b.endpoint);if(!endpoint)return reply({error:"Adresse invalide."},400);
   const q=new URLSearchParams({id:"eq.1",endpoint:"eq."+endpoint});
   await db("ppd_admin_push?"+q,"PATCH",{endpoint:null,vapid_token:null,token_origin:null,token_expires:null,last_result:null,last_attempt_at:null});
   return reply({ok:true});
  }
  if(b.action==="push-test"){const endpoint=permittedEndpoint(b.endpoint);if(!endpoint)return reply({error:"Adresse invalide."},400);const rows=await db("ppd_admin_push?id=eq.1&select=endpoint");if(rows?.[0]?.endpoint!==endpoint)return reply({result:"not_registered"});const result=await notifyPush(db);return reply({result})}
  if(b.action==="publications"){
   const rows=await db("ppd_social_publications?select=artist_id,artist_name,discovery_date,network,message,state,attempts,code,remote_id,updated_at,published_at&order=discovery_date.desc,artist_id.asc,network.asc&limit=301");
   return reply({publications:rows.slice(0,300),more:rows.length>300});
  }
  if(b.action==="publication-action"){
   if(!validId(b.artist_id)||!["facebook","instagram","whatsapp"].includes(b.network)||!["confirm_manual","retry_blocked","confirm_absent","confirm_published"].includes(b.decision)||typeof b.updated_at!=="string"||b.updated_at.length>50||!Number.isFinite(Date.parse(b.updated_at)))return reply({error:"invalid"},400);
   const q=new URLSearchParams({artist_id:"eq."+b.artist_id,network:"eq."+b.network,updated_at:"eq."+b.updated_at});
   const rows=await db("ppd_social_publications?"+q);if(rows.length!==1)return reply({error:"La publication a changé. Actualisez."},409);
   const row=rows[0],now=new Date().toISOString();
   let patch;
   if(b.decision==="confirm_manual"&&row.network==="whatsapp"&&row.state==="manual")patch={state:"published",code:"manual_confirmation",published_at:now};
   if(b.decision==="retry_blocked"&&row.network!=="whatsapp"&&row.state==="blocked")patch={state:"pending",attempts:0,code:null,next_attempt_at:now};
   const unresolved=row.state==="uncertain"||(row.state==="sending"&&Date.now()-Date.parse(row.updated_at)>3600000);
   if(b.decision==="confirm_absent"&&unresolved&&row.network!=="whatsapp")patch={state:"pending",attempts:0,claim:null,code:"manually_checked_absent",next_attempt_at:now};
   if(b.decision==="confirm_published"&&unresolved&&row.network!=="whatsapp"&&typeof b.remote_id==="string"&&/^[0-9_]{1,100}$/.test(b.remote_id))patch={state:"published",claim:null,remote_id:b.remote_id,code:"manual_confirmation",published_at:now};
   if(!patch)return reply({error:"Action non disponible pour cet état."},409);
   const changed=await db("ppd_social_publications?"+q,"PATCH",{...patch,updated_at:now},"return=representation");
   return changed.length===1?reply({ok:true}):reply({error:"La publication a changé. Actualisez."},409);
  }
  if(b.action==="suggestions"){
   const select="id,artist_name,artist_url,nickname,created_at,state,checked_at,review,decision_at,published_at";
   const scheduled=new URLSearchParams({select,state:"eq.accepted",published_at:"is.null",decision_at:"not.is.null",order:"decision_at.asc,id.asc",limit:"201"});
   const pending=new URLSearchParams({select,state:"in.(pending,reserved,sent,received,researching,awaiting_validation,failed,uncertain)",order:"created_at.asc,id.asc",limit:"151"});
   const [queue,review]=await Promise.all([db("ppd_suggestions?"+scheduled),db("ppd_suggestions?"+pending)]);
   return reply({suggestions:[...queue.slice(0,200),...review.slice(0,150)],queue_more:queue.length>200,review_more:review.length>150})
  }
  if(b.action==="suggestion-decision"){
   if(typeof b.id!=="string"||! /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(b.id)||!["accepted","refused"].includes(b.decision)||!(b.checked_at===null||typeof b.checked_at==="string"&&b.checked_at.length<=50&&Number.isFinite(Date.parse(b.checked_at))))return reply({error:"invalid"},400);
   const ok=await db("rpc/ppd_decide_suggestion","POST",{p_id:b.id,p_checked_at:b.checked_at,p_decision:b.decision});
   return ok===true?reply({ok:true}):reply({error:"La fiche a changé ou n'est pas prête. Actualisez la file."},409)
  }
  if(b.action==="report"){
   if(!isDate(b.from)||!isDate(b.to)||b.from>b.to||Date.parse(b.to)-Date.parse(b.from)>365*86400000||!(b.artists===null||Array.isArray(b.artists)&&b.artists.length<=500&&b.artists.every(validId)))return reply({error:"Filtres invalides."},400);
   const report=await db("rpc/ppd_admin_report","POST",{p_from:b.from,p_to:b.to,p_artists:b.artists});return reply(report)
  }
  if(b.action==="comments"){
   if(!["pending","approved","rejected","all"].includes(b.status))return reply({error:"invalid"},400);
   const q=new URLSearchParams({select:"moderation_id,artist_id,comment,moderation,updated_at",comment:"not.is.null",order:"updated_at.desc",limit:"200"});
   if(b.status!=="all")q.set("moderation","eq."+b.status);
   return reply({comments:await db("ppd_votes?"+q)})
  }
  if(b.action==="moderate"){
   if(typeof b.id!=="string"||!/^[a-f0-9-]{36}$/.test(b.id)||!["approved","rejected","pending"].includes(b.status)||typeof b.updated_at!=="string"||b.updated_at.length>50||!Number.isFinite(Date.parse(b.updated_at)))return reply({error:"invalid"},400);
   const q=new URLSearchParams({moderation_id:"eq."+b.id,updated_at:"eq."+b.updated_at,comment:"not.is.null",select:"moderation_id,moderation"});
   const changed=await db("ppd_votes?"+q,"PATCH",{moderation:b.status},"return=representation");
   return changed.length===1?reply({ok:true}):reply({error:"Le commentaire a changé : actualisez la liste."},409)
  }
  return reply({error:"invalid"},400)
 }catch(e){console.error("PPD admin error",e instanceof Error?e.message:"unknown");return reply({error:"Service momentanément indisponible."},503)}
});

