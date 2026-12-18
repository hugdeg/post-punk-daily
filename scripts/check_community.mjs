// Check the public endpoint without creating any votes or tracking events.
import { randomBytes } from 'node:crypto';
const endpoint="https://gyyhspebogiqwberxnid.supabase.co/functions/v1/ppd-community";
const key="sb_publishable_Zza517tGyNv0vLfckKew8A_oDjgFvum";
const r=await fetch(endpoint,{headers:{apikey:key,Origin:"https://hugdeg.github.io"},signal:AbortSignal.timeout(20000)});
if(!r.ok)throw Error("Community endpoint "+r.status);
const data=await r.json();if(!Array.isArray(data.results)||!data.results.some(x=>x.artist_id==="schonwald"))throw Error("Missing artist summary");
const privateRead=await fetch(endpoint,{method:"POST",headers:{apikey:key,"Content-Type":"application/json",Origin:"https://hugdeg.github.io"},body:JSON.stringify({action:"mine",token:randomBytes(32).toString("hex")}),signal:AbortSignal.timeout(20000)});
if(!privateRead.ok)throw Error("Private endpoint "+privateRead.status);
const mine=await privateRead.json();if(!Array.isArray(mine.votes)||mine.votes.length)throw Error("Unexpected user-specific response");
console.log("Community summary and private token scoping OK");
