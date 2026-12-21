// Execute the actual Edge entrypoint with in-memory Deno, RPC and push mocks.
import assert from 'node:assert/strict';
let handle, state='created', rpcCalls=0, pushCalls=0, scheduled=[];
globalThis.Deno={env:{get:k=>({"SUPABASE_URL":"https://fixture.invalid","SUPABASE_SERVICE_ROLE_KEY":"synthetic-not-a-secret"}[k]||"")},serve:f=>{handle=f}};
globalThis.EdgeRuntime={waitUntil:p=>scheduled.push(p)};
const endpoint="https://web.push.apple.com/synthetic-test-endpoint";
globalThis.fetch=async(input,opts={})=>{
 const u=new URL(String(input)),method=opts.method||'GET';
 if(u.host==="fixture.invalid"&&u.pathname.endsWith("/rpc/ppd_submit_suggestion_v3")){
   rpcCalls++;const b=JSON.parse(opts.body);
   assert.equal(b.p_name,"Synthetic artist");assert.equal(b.p_nickname,"PunkFan");
   assert.match(b.p_network,/^suggest:n:[a-f0-9]{64}$/);assert.match(b.p_burst,/^suggest:m:[a-f0-9]{64}$/);
   return Response.json(state);
 }
 if(u.host==="fixture.invalid"&&u.pathname.endsWith("/ppd_admin_push")){
   if(method==="GET")return Response.json([{endpoint,token_origin:"https://web.push.apple.com",vapid_token:"synthetic-fake",public_key:"synthetic-fake",token_expires:new Date(Date.now()+3600000).toISOString()}]);
   assert.equal(method,"PATCH");assert.equal(JSON.parse(opts.body).last_result,"accepted");return new Response(null,{status:204});
 }
 if(u.href===endpoint){pushCalls++;assert.equal(method,"POST");return new Response(null,{status:201})}
 throw Error("Unexpected request; never reach external services");
};
await import('../supabase/functions/ppd-suggestions/index.ts');
assert.equal(typeof handle,'function');
const request=(body,method='POST')=>new Request('https://fixture.invalid/suggest',{method,headers:{origin:'https://post-punk-daily.deghorain.com','content-type':'application/json'},...(body?{body:JSON.stringify(body)}:{})});
const sample={name:"Synthetic artist",nickname:"PunkFan",url:"",website:""};
const preflight=await handle(request(null,'OPTIONS'));assert.equal(preflight.headers.get("X-PPD-Intake"),"open");
assert.equal((await handle(request({...sample,website:"bot"}))).status,202);
assert.equal(rpcCalls,0);assert.equal(pushCalls,0);
assert.equal((await handle(request(sample))).status,202);assert.equal(rpcCalls,1);assert.equal(scheduled.length,1);
await Promise.all(scheduled);assert.equal(pushCalls,1);
state='accepted';assert.equal((await handle(request(sample))).status,202);assert.equal(rpcCalls,2);assert.equal(scheduled.length,1);
state='limited';assert.equal((await handle(request(sample))).status,429);assert.equal(rpcCalls,3);assert.equal(pushCalls,1);
console.log("PASS actual edge source: new insertion, background push, no duplicate/honeypot alert, quota; synthetic only");
