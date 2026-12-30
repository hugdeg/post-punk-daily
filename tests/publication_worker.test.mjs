import test from 'node:test';
import assert from 'node:assert/strict';
import {createHandler} from '../supabase/functions/ppd-publication-worker/handler.mjs';
import {expectedClaims,AUDIENCE,verifyGithubOIDC} from '../supabase/functions/ppd-publication-worker/github-oidc.mjs';
const now=Math.floor(Date.now()/1000);
const claims={iss:'https://token.actions.githubusercontent.com',aud:AUDIENCE,sub:'repo:hugdeg/post-punk-daily:ref:refs/heads/main',repository:'hugdeg/post-punk-daily',repository_id:'1491994008',repository_owner_id:'85058849',ref:'refs/heads/main',ref_type:'branch',workflow_ref:'hugdeg/post-punk-daily/.github/workflows/monitor.yml@refs/heads/main',event_name:'schedule',runner_environment:'github-hosted',iat:now,nbf:now,exp:now+300};
test('specific workflow and event scopes, no pull-request mutation',()=>{
 assert(expectedClaims(claims,now,'queue'));
 assert(expectedClaims({...claims,event_name:'push'},now,'queue'));
 assert(expectedClaims({...claims,event_name:'push'},now,'probe'));
 assert(expectedClaims({...claims,event_name:'push'},now,'playlist'));
 assert(!expectedClaims({...claims,repository_id:'other'},now,'queue'));
 assert(!expectedClaims({...claims,event_name:'pull_request'},now,'queue'));
 assert(!expectedClaims({...claims,aud:'wrong'},now,'queue'));
 const playlist={...claims,workflow_ref:'hugdeg/post-punk-daily/.github/workflows/playlists.yml@refs/heads/main',event_name:'workflow_dispatch'};
 assert(expectedClaims(playlist,now,'playlist'));
 assert(!expectedClaims(playlist,now,'queue'));
});
test('real RSA verification with synthetic key and signature',async()=>{
 const key=await crypto.subtle.generateKey({name:'RSASSA-PKCS1-v1_5',modulusLength:2048,publicExponent:new Uint8Array([1,0,1]),hash:'SHA-256'},true,['sign','verify']);
 const jwk=await crypto.subtle.exportKey('jwk',key.publicKey);jwk.kid='fixture';
 const enc=x=>Buffer.from(JSON.stringify(x)).toString('base64url');
 const msg=enc({alg:'RS256',kid:'fixture'})+'.'+enc(claims);
 const sig=await crypto.subtle.sign('RSASSA-PKCS1-v1_5',key.privateKey,new TextEncoder().encode(msg));
 const token=msg+'.'+Buffer.from(sig).toString('base64url');
 assert(await verifyGithubOIDC(token,async()=>[jwk],now,'queue'));
 assert(!await verifyGithubOIDC(token,async()=>[jwk],now,'invalid'));
 assert(!await verifyGithubOIDC(token.slice(0,-10)+'AAAA',async()=>[jwk],now,'queue'));
});
function setup(ok=true){const calls=[];return {calls,handler:createHandler({base:'https://fixture.invalid',key:'synthetic',verify:async(t,s)=>{calls.push(s);return ok},fetcher:async(url,opt)=>{calls.push({url,opt});return Response.json({state:'empty'})}})}}
const req=body=>new Request('https://fixture.invalid',{method:'POST',headers:{'X-PPD-OIDC':'fixture'},body:JSON.stringify(body)});
test('bad identity cannot reach database',async()=>{let x=setup(false);assert.equal((await x.handler(req({action:'claim'}))).status,403);assert.deepEqual(x.calls,['queue']);});
test('claim has fixed RPC, no arbitrary SQL or fields',async()=>{let x=setup();assert.equal((await x.handler(req({action:'claim'}))).status,200);assert.match(x.calls[1].url,/rpc\/ppd_claim_publication$/);assert.equal((await x.handler(req({action:'claim',artist_id:'fake'}))).status,400)});
test('playlist status only fixed fields',async()=>{let x=setup();let r=await x.handler(req({action:'playlist',rows:[{id:'test-city',date:'2026-12-30',track:'Test',deezer:'present_verifie',youtube:'configuration_requise',soundiiz:'sync_non_verifiee',private:'do not propagate'}]}));assert.equal(r.status,200);const body=JSON.parse(x.calls[1].opt.body);assert(!('private' in body[0]));assert.equal(body[0].artist_id,'test-city')});

test('pending backlog exposes only bounded IDs to verified workflow',async()=>{const calls=[];const handler=createHandler({base:'https://fixture.invalid',key:'synthetic',verify:async(t,s)=>s==='playlist',fetcher:async(url,opt)=>{calls.push(url);return Response.json([{artist_id:'old-city',private:'not returned'}])}});const r=await handler(req({action:'playlist_pending'}));assert.deepEqual(await r.json(),{ids:['old-city']});const p=new URL(calls[0]).searchParams;assert.equal(p.get('limit'),'10');assert.equal(p.get('select'),'artist_id');assert.equal(p.get('order'),'checked_at.asc,artist_id.asc');assert.equal((await handler(req({action:'playlist_pending',arbitrary:'bad'}))).status,400)});
