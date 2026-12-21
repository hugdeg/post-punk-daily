import assert from "node:assert/strict";
const base="https://gyyhspebogiqwberxnid.supabase.co/functions/v1/";
const key="sb_publishable_Zza517tGyNv0vLfckKew8A_oDjgFvum";
const safeHeaders={"Content-Type":"application/json","apikey":key,"Origin":"https://post-punk-daily.deghorain.com"};
const request=async(name,method,body,headers=safeHeaders)=>fetch(base+name,{method,headers,...(body===undefined?{}:{body:JSON.stringify(body)}),signal:AbortSignal.timeout(15000)});
for(const action of ["publications","publication-action"]){
 const r=await request("ppd-analytics-admin","POST",{action});
 assert([401,403].includes(r.status),"Private publication administration did not deny unauthenticated operation");
}
const worker=await request("ppd-social-worker","POST",{action:"claim",artist_id:"synthetic-no-record",network:"facebook"});
assert.equal(worker.status,403,"Worker did not deny missing credential");
const get=await request("ppd-social-worker","GET");
assert.equal(get.status,405,"Worker accepted unsupported method");
console.log("PASS live worker rejects no credential; admin excludes unauthenticated calls. No publication or record created.");
