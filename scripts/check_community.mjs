// Check the public endpoint without creating any votes or tracking events.
import { randomBytes } from 'node:crypto';
const endpoint="https://gyyhspebogiqwberxnid.supabase.co/functions/v1/ppd-community";
const key="sb_publishable_Zza517tGyNv0vLfckKew8A_oDjgFvum";
const r=await fetch(endpoint,{headers:{apikey:key,Origin:"https://post-punk-daily.deghorain.com"},signal:AbortSignal.timeout(60000)});
if(!r.ok)throw Error("Community endpoint "+r.status);
if(r.headers.get("access-control-allow-origin")!== "https://post-punk-daily.deghorain.com")throw Error("Incorrect community CORS origin");
const data=await r.json();if(!Array.isArray(data.results)||!data.results.some(x=>x.artist_id==="schonwald"))throw Error("Missing artist summary");
const privateRead=await fetch(endpoint,{method:"POST",headers:{apikey:key,"Content-Type":"application/json",Origin:"https://post-punk-daily.deghorain.com"},body:JSON.stringify({action:"mine",token:randomBytes(32).toString("hex")}),signal:AbortSignal.timeout(60000)});
if(!privateRead.ok)throw Error("Private endpoint "+privateRead.status);
const mine=await privateRead.json();if(!Array.isArray(mine.votes)||mine.votes.length)throw Error("Unexpected user-specific response");
console.log("Community summary and private token scoping OK");

const headers={apikey:key,"Content-Type":"application/json",Origin:"https://post-punk-daily.deghorain.com"};
const token=randomBytes(32).toString("hex");
async function reject(body,expected,extra={}){
  const res=await fetch(endpoint,{method:"POST",headers:{...headers,...extra},body:typeof body==="string"?body:JSON.stringify(body),signal:AbortSignal.timeout(60000)});
  if(res.status!==expected)throw Error("Expected "+expected+", received "+res.status);
}
await reject({action:"vote",artist:"schonwald",token,rating:"invalid",known:false,comment:""},400);
await reject({action:"event",token,kind:"page",artist:"schonwald",target:"journal",source:"direct",device:"desktop"},400);
await reject({action:"event",token,kind:"platform",artist:"schonwald",target:"unrecognised",source:"direct",device:"desktop"},400);
await reject({action:"mine",token:"invalid"},400);
await reject({action:"mine",token},415,{"Content-Type":"text/plain"});
await reject("x".repeat(4097),413);
await reject({action:"mine",token},403,{Origin:"https://invalid.example"});
console.log("Invalid vote, event, token, body, origin rejected; no test votes or events written.");
