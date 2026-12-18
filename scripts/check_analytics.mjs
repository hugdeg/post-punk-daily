import {readFileSync} from "node:fs";
const html=readFileSync("public/analytics/index.html","utf8");
if(!html.includes('id="dash" hidden')||!html.includes('id="loginForm"')||!html.includes('noindex,nofollow'))throw Error("Analytics login gate missing");
const meta=JSON.parse(readFileSync("public/data/artists-meta.json","utf8"));
if(!meta.length||meta.some(x=>!x.id||!x.name||!Array.isArray(x.genres)))throw Error("Artist filter metadata missing");
const endpoint="https://gyyhspebogiqwberxnid.supabase.co/functions/v1/ppd-analytics-admin";
const key="sb_publishable_Zza517tGyNv0vLfckKew8A_oDjgFvum";
for(const body of [{action:"report",from:"2026-12-01",to:"2026-12-18",artists:null},{action:"comments",status:"all"},{action:"moderate",id:"00000000-0000-0000-0000-000000000000",updated_at:"2026-12-18T00:00:00Z",status:"approved"}]){
const r=await fetch(endpoint,{method:"POST",headers:{apikey:key,"Content-Type":"application/json",Origin:"https://hugdeg.github.io"},body:JSON.stringify(body),signal:AbortSignal.timeout(20000)});
if(r.status!==401&&r.status!==403)throw Error("Admin API failed closed test: "+r.status+" action "+body.action);
}
console.log("Analytics HTML, metadata and private API access checks passed.");
