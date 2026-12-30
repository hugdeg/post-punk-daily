import test from 'node:test';
import assert from 'node:assert/strict';
let handler; let patched=false, background=[], pushed=[], pushStatus=[], desiredNetwork='facebook';
let state='sending', claims='aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa';
globalThis.Deno={env:{get:n=>({SUPABASE_URL:'https://mock.invalid',SUPABASE_SERVICE_ROLE_KEY:'fake-service-key',PPD_SOCIAL_WORKER_TOKEN:'x'.repeat(48)})[n]},serve:h=>{handler=h}};
globalThis.EdgeRuntime={waitUntil:p=>background.push(p)};
globalThis.fetch=async (url,options={})=>{
 let u=new URL(url);
 if(u.hostname==='web.push.apple.com'){pushed.push(options);return new Response('',{status:201})}
 if(u.pathname.endsWith('/ppd_social_publications')){
  if(options.method==='PATCH'){patched=true; state=JSON.parse(options.body).state; return Response.json([{state}])}
  return Response.json([{state,claim:claims,attempts:1}])
 }
 if(u.pathname.endsWith('/ppd_admin_push')){
  if(options.method==='PATCH'){pushStatus.push(JSON.parse(options.body));return new Response(null,{status:204})}
  return Response.json([{endpoint:'https://web.push.apple.com/example-endpoint',vapid_token:'synthetic',token_origin:'https://web.push.apple.com',token_expires:new Date(Date.now()+3600000).toISOString(),public_key:'synthetic'}])
 }
 throw Error('Unexpected mocked route');
};
await import('../supabase/functions/ppd-social-worker/index.ts');
const invoke=(network,state)=>handler(new Request('https://mock.invalid',{method:'POST',headers:{'x-ppd-worker':'x'.repeat(48)},body:JSON.stringify({action:'finish',artist_id:'fake-artist',network,claim:claims,state,code:'confirmed_fb_photo',remote_id:state==='published'?'123_456':null})}));
test('Facebook delivery confirmed, task notification runs in background; no duplicate or other-network notifications',async()=>{
 const r=await invoke('facebook','published');assert.equal(r.status,200);assert.deepEqual(await r.json(),{state:'published'});assert.equal(patched,true);
 assert.equal(background.length,1);await Promise.all(background);assert.equal(pushed.length,1);assert.equal(pushStatus.at(-1).last_result,'accepted');
 assert.equal(pushed[0].body,undefined);
 const retry=await invoke('facebook','published');assert.equal(retry.status,409);assert.equal(background.length,1);
 state='sending';const other=await invoke('instagram','published');assert.equal(other.status,200);assert.equal(background.length,1);
 state='sending';const blocked=await invoke('facebook','blocked');assert.equal(blocked.status,200);assert.equal(background.length,1);
});
