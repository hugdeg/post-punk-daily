import test from "node:test";
import assert from "node:assert/strict";
import {webcrypto} from "node:crypto";
import {verifyToken,trustedClaims,databaseRequest,AUDIENCE} from "../supabase/functions/ppd-vivier-worker/security.mjs";
import {vivierRunStatus,dispatchVivier} from "../supabase/functions/ppd-analytics-admin/vivier-run.mjs";
if(!globalThis.crypto)globalThis.crypto=webcrypto;
const now=1800000000;
const claims={iss:"https://token.actions.githubusercontent.com",aud:AUDIENCE,repository:"hugdeg/post-punk-daily",repository_id:"1491994008",ref:"refs/heads/main",workflow_ref:"hugdeg/post-punk-daily/.github/workflows/vivier-collect.yml@refs/heads/main",event_name:"workflow_dispatch",runner_environment:"github-hosted",run_id:"123",run_attempt:"1",iat:now-5,nbf:now-5,exp:now+295};
test("scope exact workflow + audience, reject PR, fork, branch and expiration",()=>{
 assert.ok(trustedClaims(claims,now));
 assert.ok(trustedClaims({...claims,event_name:"schedule"},now));
 for(const patch of [{repository_id:"999"},{repository:"other/repo"},{ref:"refs/heads/dev"},{event_name:"pull_request"},{event_name:"push"},{event_name:"repository_dispatch"},{event_name:"workflow_run"},{workflow_ref:"another.yml"},{aud:"other"},{exp:now-1},{runner_environment:"self-hosted"},{job_workflow_ref:"other"}])assert.equal(trustedClaims({...claims,...patch},now),false);
});
test("verify real RS256 signature, reject tampering",async()=>{
 const keys=await crypto.subtle.generateKey({name:"RSASSA-PKCS1-v1_5",modulusLength:2048,publicExponent:new Uint8Array([1,0,1]),hash:"SHA-256"},true,["sign","verify"]);
 const jwk=await crypto.subtle.exportKey("jwk",keys.publicKey);jwk.kid="test";jwk.alg="RS256";jwk.use="sig";
 const enc=x=>Buffer.from(JSON.stringify(x)).toString("base64url");
 const header=enc({alg:"RS256",kid:"test"}),payload=enc(claims),input=header+"."+payload;
 const sig=Buffer.from(await crypto.subtle.sign("RSASSA-PKCS1-v1_5",keys.privateKey,new TextEncoder().encode(input))).toString("base64url");
 assert.deepEqual(await verifyToken(input+"."+sig,async()=>[jwk],now),claims);
 assert.equal(await verifyToken(header+"."+enc({...claims,run_id:"124"})+"."+sig,async()=>[jwk],now),null);
 assert.equal(await verifyToken("x",async()=>[jwk],now),null);
});
test("worker REST allowlist rejects unrelated tables, unfiltered writes and exclusion",()=>{
 assert.ok(databaseRequest({path:"ppd_vivier_sources",method:"GET",query:{select:"*",order:"url.asc",limit:100,offset:0}}));
 const b={path:"ppd_vivier_sources",method:"PATCH",query:{url:"eq.https://example.com/",state:"eq.candidate"},body:{state:"approved",web_enabled:true},prefer:"return=representation"};
 assert.ok(databaseRequest(b));
 for(const altered of [{...b,path:"ppd_admins"},{...b,query:{}},{...b,body:{state:"excluded"}},{...b,body:{origin:"fake"}},{...b,path:"rpc/other"}])assert.equal(databaseRequest(altered),null);
 assert.ok(databaseRequest({path:"rpc/ppd_vivier_ingest",method:"POST",body:{p_leads:[{}]}}));
 assert.ok(databaseRequest({path:"ppd_vivier_source_links",method:"POST",body:{source_url:"https://a.com/",entity_type:"lead",entity_key:"https://a.com/a",relation:"discovery",evidence_url:"https://a.com/a"}}));
});
test("dispatch hardcoded workflow and ref; refuse duplicate",async()=>{
 const calls=[];const mock=async(u,o)=>{calls.push([u,o]);return o.method==="POST"?new Response(null,{status:204}):Response.json({workflow_runs:[]})};
 assert.equal((await dispatchVivier("token",mock)).status,202);
 assert.ok(calls[1][0].endsWith("/vivier-collect.yml/dispatches"));assert.deepEqual(JSON.parse(calls[1][1].body),{ref:"main",inputs:{mode:"collect"}});
 const active=async()=>Response.json({workflow_runs:[{id:1,status:"in_progress"}]});
 assert.equal((await dispatchVivier("token",active)).status,409);
 assert.equal((await vivierRunStatus("",mock)).status,503);
});
