import {readFileSync} from "node:fs";
const html=readFileSync("public/analytics/index.html","utf8");
if(!html.includes('id="mfaPanel" class="login panel" hidden')||html.includes('id="signup"'))throw Error("MFA interface missing or public signup present");
if(!html.includes('id="dash" hidden')||!html.includes('id="loginForm"')||!html.includes('noindex,nofollow'))throw Error("Analytics login gate missing");
const meta=JSON.parse(readFileSync("public/data/artists-meta.json","utf8"));
if(!meta.length||meta.some(x=>!x.id||!x.name||!Array.isArray(x.genres)))throw Error("Artist filter metadata missing");
const endpoint="https://gyyhspebogiqwberxnid.supabase.co/functions/v1/ppd-analytics-admin";
const key="sb_publishable_Zza517tGyNv0vLfckKew8A_oDjgFvum";
for(const body of [{action:"report",from:"2026-12-01",to:"2026-12-18",artists:null},{action:"photo-rights"},{action:"vivier"},{action:"vivier-run-status"},{action:"vivier-run-start"},{action:"vivier-qualification-batch"},{action:"vivier-qualification-import"},{action:"vivier-next"},{action:"comments",status:"all"},{action:"suggestions"},{action:"suggestion-decision",id:"00000000-0000-4000-8000-000000000001",decision:"refused",checked_at:null},{action:"moderate",id:"00000000-0000-0000-0000-000000000000",updated_at:"2026-12-18T00:00:00Z",status:"approved"}]){
const r=await fetch(endpoint,{method:"POST",headers:{apikey:key,"Content-Type":"application/json",Origin:"https://post-punk-daily.deghorain.com"},body:JSON.stringify(body),signal:AbortSignal.timeout(20000)});
if(r.headers.get("access-control-allow-origin")!=="https://post-punk-daily.deghorain.com")throw Error("Incorrect analytics CORS origin");
if(r.status!==401&&r.status!==403)throw Error("Admin API failed closed test: "+r.status+" action "+body.action);
}
console.log("Analytics HTML, metadata and private API access checks passed.");

// Exercise the exact server source with synthetic Auth responses, without touching live data.
import vm from "node:vm";
import assert from "node:assert/strict";
import {ensurePushKey,permittedEndpoint,notifyPush,signVapid} from "../supabase/functions/ppd-analytics-admin/push.mjs";
const edge=readFileSync("supabase/functions/ppd-analytics-admin/index.ts","utf8").replace(/^import[^\n]+push\.mjs[^\n]*\n/,"").replace(/^import[^\n]+photo-rights\.mjs[^\n]*\n/,"").replace(/^import[^\n]+vivier-editorial\.mjs[^\n]*\n/,"").replace(/^import[^\n]+vivier\.mjs[^\n]*\n/,"").replace(/^import[^\n]+vivier-run\.mjs[^\n]*\n/,"");
const uid="00000000-0000-4000-8000-000000000001",fixtureEmail="admin@example.invalid";
const makeToken=claims=>["e30",Buffer.from(JSON.stringify(claims)).toString("base64url"),"fixture-signature"].join(".");
const claimBase={sub:uid,role:"authenticated",is_anonymous:false};
const one=makeToken({...claimBase,aal:"aal1"}),two=makeToken({...claimBase,aal:"aal2"}),bad=makeToken({...claimBase,aal:"aal2",other:true});
let handler,privateReads=0,photoReads=0,vivierReads=0,runReads=0,runStarts=0;
const Deno={env:{get:k=>k==="SUPABASE_URL"?"https://mock.invalid":k==="SUPABASE_SERVICE_ROLE_KEY"?"server-fixture":k==="SUPABASE_ANON_KEY"?"public-fixture":undefined},serve:f=>handler=f};
const mockFetch=async (url,options)=>{
 if(url.endsWith("/auth/v1/user"))return options.headers.Authorization==="Bearer "+one||options.headers.Authorization==="Bearer "+two?Response.json({id:uid,email:fixtureEmail,email_confirmed_at:"2026-12-18T00:00:00Z",factors:[{id:uid,status:"verified",factor_type:"totp",friendly_name:"Fixture"}]}):new Response("",{status:401});
 if(url.includes("/rest/v1/ppd_admins?"))return Response.json([{email:fixtureEmail}]);
 if(url.includes("/rest/v1/rpc/ppd_admin_report")){privateReads++;return Response.json({totals:{sessions:0}})}
 if(url.includes("/rest/v1/ppd_social_publications?")){privateReads++;return Response.json([{artist_id:"synthetic",network:"whatsapp",state:"manual"}])}
 if(url.includes("/rest/v1/ppd_suggestions?")){
  privateReads++;const q=new URLSearchParams(url.split("?")[1]);
  if(q.get("state")==="eq.accepted"){
   assert.equal(q.get("order"),"decision_at.asc,id.asc");assert.equal(q.get("published_at"),"is.null");assert.equal(q.get("decision_at"),"not.is.null");
   return Response.json([{id:"first",state:"accepted"},{id:"second",state:"accepted"}]);
  }
  assert.equal(q.get("order"),"created_at.asc,id.asc");assert.ok(q.get("state").startsWith("in."));
  return Response.json([{id:"pending",state:"awaiting_validation"}]);
 }
 if(url.includes("/rest/v1/rpc/ppd_decide_suggestion")){privateReads++;return Response.json(true)}
 throw new Error("Unexpected request");
};
vm.runInNewContext(edge,{qualificationBatch:async()=>({leads:[]}),importQualifications:async()=>({status:400,body:{error:"fixture"}}),nextDiscovery:async()=>({source:"none"}),vivierRunStatus:async()=>{runReads++;return {status:200,body:{active:false,run:null}}},dispatchVivier:async()=>{runStarts++;return {status:202,body:{accepted:true}}},ensurePushKey,permittedEndpoint,notifyPush,fetchVivier:async()=>{vivierReads++;return {summary:{ready:1},candidates:[{artist_name:"Fixture"}]}},fetchPhotoRights:async()=>{photoReads++;return {photos:[{artist_id:'synthetic',state:'requested'}]}},Deno,fetch:mockFetch,Response,URLSearchParams,TextDecoder,Uint8Array,atob,console,Date});
const mockCall=(jwt,action)=>handler(new Request("https://mock.invalid",{method:"POST",headers:{authorization:"Bearer "+jwt,"content-type":"application/json"},body:JSON.stringify({action,from:"2026-12-01",to:"2026-12-18",artists:null})}));
assert.equal((await mockCall(one,"report")).status,403);
assert.equal((await mockCall(one,"photo-rights")).status,403);
assert.equal((await mockCall(bad,"photo-rights")).status,401);
assert.equal(photoReads,0);
assert.equal((await mockCall(one,"vivier")).status,403);
assert.equal((await mockCall(bad,"vivier")).status,401);
assert.equal(vivierReads,0);
assert.equal((await mockCall(one,"vivier-run-status")).status,403);
assert.equal((await mockCall(one,"vivier-run-start")).status,403);
assert.equal((await mockCall(bad,"vivier-run-start")).status,401);
for(const action of ["vivier-qualification-batch","vivier-qualification-import","vivier-next"]){assert.equal((await mockCall(one,action)).status,403);assert.equal((await mockCall(bad,action)).status,401)}
assert.equal(runReads,0);assert.equal(runStarts,0);
assert.equal((await mockCall(two,"vivier-run-status")).status,200);assert.equal(runReads,1);
assert.equal((await mockCall(two,"vivier-run-start")).status,202);assert.equal(runStarts,1);
const vivier=await mockCall(two,"vivier");assert.equal(vivier.status,200);assert.equal((await vivier.json()).summary.ready,1);assert.equal(vivierReads,1);
const photos=await mockCall(two,"photo-rights");assert.equal(photos.status,200);assert.equal((await photos.json()).photos[0].state,"requested");assert.equal(photoReads,1);
assert.equal((await mockCall(one,"comments")).status,403);
assert.equal((await mockCall(one,"moderate")).status,403);
assert.equal((await mockCall(one,"suggestions")).status,403);
assert.equal((await mockCall(one,"publications")).status,403);
assert.equal((await mockCall(one,"publication-action")).status,403);
assert.equal((await mockCall(one,"push-key")).status,403);
assert.equal((await mockCall(one,"push-test")).status,403);
assert.equal((await mockCall(one,"suggestion-decision")).status,403);
assert.equal((await mockCall(bad,"report")).status,401);
assert.equal(privateReads,0);
const first=await (await mockCall(one,"auth-status")).json();assert.equal(first.aal2,false);assert.equal(first.factors.length,1);
assert.equal((await mockCall(two,"report")).status,200);assert.equal(privateReads,1);
assert.equal((await (await mockCall(two,"auth-status")).json()).aal2,true);
const queueResponse=await mockCall(two,"suggestions");assert.equal(queueResponse.status,200);assert.equal(privateReads,3);
assert.deepEqual((await queueResponse.json()).suggestions.map(x=>x.id),["first","second","pending"]);
assert.equal((await mockCall(two,"suggestion-decision")).status,400);assert.equal(privateReads,3);
const publications=await mockCall(two,"publications");assert.equal(publications.status,200);assert.equal((await publications.json()).publications[0].artist_id,"synthetic");assert.equal(privateReads,4);
console.log("MFA server gate: password-only and unverified tokens denied; verified AAL2 fixture allowed.");

// Admin's audience opt-out is applied only after the private report succeeds.
const client=readFileSync("public/analytics/analytics.js","utf8");
const openDashboardSource=client.split("\n").find(l=>l.startsWith("async function openDashboard("));
assert.ok(openDashboardSource,"Missing authenticated dashboard entry point");
async function exerciseOptOut(round,reportFails){
 const writes=[];
 const el={hidden:false,textContent:"",querySelector:()=>({setAttribute(){},focus(){}})};
 const ctx={authRound:2,loadReport:async()=>{if(reportFails)throw Error("denied")},clearMfa(){},loadComments:async()=>{},loadSuggestions:async()=>{},loadProject:async()=>{},loadPublications:async()=>{},loadDiscoveryJobs:async()=>{},loadReliability:async()=>{},loadRss:async()=>{},loadPhotoRights:async()=>{},loadVivier:async()=>{},refreshVivierRun:async()=>{},$:()=>el,localStorage:{setItem:(k,v)=>writes.push([k,JSON.parse(v)])},Date};
 const result=vm.runInNewContext(openDashboardSource+"\nopenDashboard("+round+")",ctx);
 if(reportFails&&round===2)await assert.rejects(result,/denied/);else await result;
 return writes;
}
assert.equal((await exerciseOptOut(1,false)).length,0,"Stale auth must not change preference");
assert.equal((await exerciseOptOut(2,true)).length,0,"Denied report must not change preference");
const exclusion=await exerciseOptOut(2,false);
assert.equal(exclusion.length,1);
assert.equal(exclusion[0][0],"ppd-audience");
assert.equal(exclusion[0][1].value,"no");
assert.equal(exclusion[0][1].version,3);
console.log("Authenticated admin audience opt-out: successful report only; local preference; no visitor identifier.");

// Verify exact protocol signature and endpoint boundary, no live push.
assert.equal(permittedEndpoint("https://evil.example/verylongtoken"),null);
assert.equal(permittedEndpoint("https://web.push.apple.com.evil.example/verylongtoken"),null);
assert.equal(permittedEndpoint("https://web.push.apple.com:444/verylongtoken"),null);
assert.equal(permittedEndpoint("https://web.push.apple.com/verylongtoken"),"https://web.push.apple.com/verylongtoken");
const pushPair=await crypto.subtle.generateKey({name:"ECDSA",namedCurve:"P-256"},true,["sign","verify"]);
const pushRow={private_jwk:await crypto.subtle.exportKey("jwk",pushPair.privateKey),public_key:Buffer.from(await crypto.subtle.exportKey("raw",pushPair.publicKey)).toString("base64url"),endpoint:"https://web.push.apple.com/verylongtoken"};
const signed=await signVapid(pushRow,"https://web.push.apple.com");
const [head,payload,sig]=signed.token.split(".");
assert.equal(JSON.parse(Buffer.from(payload,"base64url")).aud,"https://web.push.apple.com");
assert.equal(await crypto.subtle.verify({name:"ECDSA",hash:"SHA-256"},pushPair.publicKey,Buffer.from(sig,"base64url"),new TextEncoder().encode(head+"."+payload)),true);
let lastWrite;
const fakeDB=async(path,method,body)=>{if(method==="PATCH"){lastWrite=body;Object.assign(pushRow,body);return null}return [pushRow]};
assert.equal(await notifyPush(fakeDB,async(url,opt)=>{assert.equal(url,pushRow.endpoint);assert.equal(opt.redirect,"error");assert.equal(opt.body,undefined);assert.ok(opt.headers.Authorization.startsWith("vapid t="));return {ok:true,status:201}}),"accepted");
assert.equal(lastWrite.last_result,"accepted");
assert.equal(await notifyPush(fakeDB,async()=>({ok:false,status:410})),"expired");
assert.equal(pushRow.endpoint,null);
console.log("Web Push: VAPID signature, destination validation, delivery and expired subscription verified synthetically.");


