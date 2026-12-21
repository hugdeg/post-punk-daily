import {test} from 'node:test';
import assert from 'node:assert/strict';
import {validate,createHandler,finishSubmission} from '../supabase/functions/ppd-suggestions/handler.mjs';
const req=(body,extra={})=>new Request('https://example.net/',{method:'POST',headers:{origin:'https://post-punk-daily.deghorain.com','content-type':'application/json'},body:JSON.stringify(body),...extra});
const valid={name:'Les Slits',url:'https://www.youtube.com/watch?v=abc',website:'',nickname:'PunkFan'};
test('name and optional URL',()=>{assert.equal(validate(valid).name,'Les Slits');assert.equal(validate({...valid,url:''}).url,null);assert.equal(validate({...valid,name:"L’Art d'Ose"}).name,"L’Art d'Ose")});
test('reject unsafe or oversized values',()=>{for(const name of ['<script>x</script>','x\ny','x\u202Ey','a'.repeat(121),' '])assert.equal(validate({...valid,name}),null);for(const url of ['javascript:alert(1)','http://example.org','https://user:pass@example.org','https://127.0.0.1','https://[::1]','https://something.local','https://example.org:444','https://example.org/?token=secret','https://a.com/'+ 'x'.repeat(520)])assert.equal(validate({...valid,url}),null)});
test('unexpected properties, unsafe methods, no writes on malformed or trapped',async()=>{let writes=0;const h=createHandler(async()=>{writes++;return 'accepted'});assert.equal((await h(req({...valid,website:'bot'}))).status,202);assert.equal((await h(req({...valid,admin:'true'}))).status,400);assert.equal((await h(req({...valid,name:'x'.repeat(5000)}))).status,413);assert.equal((await h(req(valid,{headers:{origin:'https://other.invalid','content-type':'application/json'}}))).status,403);assert.equal((await h(req(valid,{headers:{origin:'https://post-punk-daily.deghorain.com','content-type':'text/plain'}}))).status,415);assert.equal((await h(new Request('https://example.net',{headers:{origin:'https://post-punk-daily.deghorain.com'}}))).status,405);assert.equal(writes,0);assert.equal((await h(req(valid))).status,202);assert.equal(writes,1)});
test('quota and unavailable errors remain generic',async()=>{const h=createHandler(async()=> 'limited');assert.equal((await h(req(valid))).status,429);const err=createHandler(async()=>{throw Error('private')});const r=await err(req(valid));assert.equal(r.status,503);assert.equal((await r.json()).error,'unavailable')});

test('nickname required and bounded',()=>{assert.equal(validate(valid).nickname,'PunkFan');for(const nickname of ['','<script>','x\ny','a'.repeat(33),'a@b.fr','https://foo','1234','*Punk*'])assert.equal(validate({...valid,nickname}),null);assert.equal(validate({...valid,nickname:'Punk Fan'}).nickname,'Punk Fan')});
test('closed intake rejects valid submissions without write; OPTIONS is read only',async()=>{
 let writes=0;const f=async()=>{writes++;return 'accepted'};
 const closed=createHandler(f,{enabled:false}),open=createHandler(f,{enabled:true});
 for(const [handler,state] of [[closed,'closed'],[open,'open']]){
  const r=await handler(new Request('https://example.net/',{method:'OPTIONS',headers:{origin:'https://post-punk-daily.deghorain.com'}}));
  assert.equal(r.status,204);assert.equal(r.headers.get('X-PPD-Intake'),state);
 }
 assert.equal((await closed(req(valid))).status,503);assert.equal(writes,0);
});
test('only committed new insertion attempts push, background acceptance and failure safe',async()=>{
 let sent=0,pending;const notify=async()=>{sent++};
 for(const state of ['accepted','limited','invalid'])assert.equal(await finishSubmission(state,notify),state);
 assert.equal(sent,0);
 assert.equal(await finishSubmission('created',notify,p=>{pending=p}),'accepted');
 await pending;assert.equal(sent,1);
 assert.equal(await finishSubmission('created',async()=>{throw Error('push unavailable')}),'accepted');
 assert.equal(await finishSubmission('created',notify,()=>{throw Error('runtime unavailable')}),'accepted');
 assert.equal(sent,2);
});
