import assert from 'node:assert/strict';
const secret='synthetic_worker_credential_0123456789';
let handler;let gate=false,patches=0;
globalThis.Deno={env:{get:k=>({SUPABASE_URL:'https://synthetic.invalid',SUPABASE_SERVICE_ROLE_KEY:'mock',PPD_SOCIAL_WORKER_TOKEN:secret}[k])},serve:fn=>{handler=fn}};
const row={state:'pending',attempts:0,claim:null,updated_at:'2026-12-19T10:00:00Z',next_attempt_at:'2026-12-19T10:00:00Z',discovery_date:'2026-12-19',message:'Approved draft'};
globalThis.fetch=async (url,opt)=>{
 const q=new URL(url).searchParams;
 if(opt.method==='PATCH'){patches++;return Response.json([{...row,state:'sending'}]);}
 if(opt.method==='POST')return new Response('',{status:201});
 if(q.get('network')==='eq.whatsapp')return Response.json(gate?[{artist_id:'synthetic'}]:[]);
 return Response.json([row]);
};
await import('../supabase/functions/ppd-social-worker/index.ts');
const invoke=async(body,token=secret)=>handler(new Request('https://worker.invalid',{method:'POST',headers:{'x-ppd-worker':token},body:JSON.stringify({artist_id:'synthetic',network:'facebook',...body})}));
assert.equal((await invoke({action:'claim'},'bad')).status,403);
assert.equal((await invoke({action:'prepare',artist_name:'Synthetic',discovery_date:'2026-12-19',message:'Changed draft'})).status,409);
assert.deepEqual(await (await invoke({action:'claim'})).json(),{state:'pending'});
assert.equal(patches,0);
gate=true;
const claimed=await (await invoke({action:'claim'})).json();
assert.equal(claimed.state,'sending');assert.match(claimed.claim,/^[a-f0-9-]{36}$/);assert.equal(patches,1);
console.log('PASS worker credential, editorial version check, WhatsApp gate and claim');
