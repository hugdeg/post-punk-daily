import test from 'node:test';
import assert from 'node:assert/strict';
import {createHandler} from '../supabase/functions/ppd-discovery-publish/handler.mjs';
const token=(aal='aal2')=>'Bearer dummy.'+Buffer.from(JSON.stringify({sub:'admin',role:'authenticated',aal})).toString('base64url')+'.dummy';
const req=(body,aal='aal2')=>new Request('https://example.test',{method:'POST',headers:{authorization:token(aal),'content-type':'application/json'},body:JSON.stringify(body)});
const fixture={version:1,artist:{id:'synthetic-test',name:'Synthetic Test',date:'2026-12-23',country:'Canada',city:'Montréal',genres:['Post-punk'],color:'#123456',desc:'*Synthetic Test* — fictif.',descEn:'*Synthetic Test* — fictional.',whatsappMessage:'*Synthetic Test*\nhttps://ppdsynthetic.bandcamp.com/track/test',whatsappMessageEn:'*Synthetic Test*\nhttps://ppdsynthetic.bandcamp.com/track/test',bandcamp:'https://ppdsynthetic.bandcamp.com/track/test',source:'https://example.com/review',photo:{url:'https://example.com/photo.jpg',source:'https://example.com/review',credit:'Test',creditEn:'Test'},sources:[{kind:'page',label:'Test',url:'https://example.com/review'}]},review:{checkedOn:'2026-12-23',note:'Fictif',sources:[{type:'primary',url:'https://ppdsynthetic.bandcamp.com/track/test',supports:'Test'}]},photoRights:{status:'authorized',reviewed_on:'2026-12-23',permission_evidence:'Synthetic test only',note:'Synthetic test only'}};
function setup({claim=true,githubCode=200,admin=true}={}){
 const calls=[];const fetcher=async(url,opt={})=>{
  calls.push({url,opt});
  if(url.endsWith('/auth/v1/user'))return Response.json({id:'admin',email:'admin@example.test',email_confirmed_at:'confirmed'});
  if(url.includes('/ppd_admins?'))return Response.json(admin?[{email:'admin@example.test'}]:[]);
  if(url.endsWith('/rpc/ppd_claim_discovery'))return Response.json(claim?{claimed:true,claim:'test-claim'}:{claimed:false,state:'dispatched',run_id:42});
  if(url.endsWith('/dispatches'))return githubCode===200?Response.json({workflow_run_id:42}):new Response(null,{status:githubCode});
  if(url.includes('/ppd_discovery_jobs?'))return Response.json([{}]);
  throw Error('unexpected request');
 };
 return {handler:createHandler({base:'https://db.example.test',pub:'publishable',service:'service',github:'server-token',fetcher}),calls};
}
test('test mode dispatches without approval or writing DB',async()=>{const {handler,calls}=setup();let r=await handler(req({action:'test'}));assert.equal(r.status,200);assert.equal((await r.json()).run_id,42);assert.deepEqual(JSON.parse(calls.at(-1).opt.body),{ref:'main',inputs:{mode:'test'}});assert.ok(!calls.some(c=>c.url.includes('/rpc/')))});
test('MFA and allowlist fail closed',async()=>{for(const opts of [{aal:'aal1',admin:true},{aal:'aal2',admin:false}]){const {handler,calls}=setup(opts);assert.equal((await handler(req({action:'test'},opts.aal))).status,403);assert.ok(!calls.some(c=>c.url.includes('github.com')))}});
test('validation and explicit confirmation required before registry or dispatch',async()=>{for(const b of [{action:'publish',payload:fixture},{action:'publish',confirm:true,payload:{...fixture,private:'forbidden'}}]){const {handler,calls}=setup();assert.equal((await handler(req(b))).status,400);assert.equal(calls.length,2)}});
test('approve dispatches public JSON once and saves run id',async()=>{const {handler,calls}=setup();const r=await handler(req({action:'publish',confirm:true,payload:fixture}));assert.equal(r.status,200);const gh=JSON.parse(calls.find(c=>c.url.endsWith('/dispatches')).opt.body);assert.deepEqual(JSON.parse(gh.inputs.public_json),fixture);assert.equal(gh.inputs.registered,true);assert.equal(JSON.parse(calls.at(-1).opt.body).run_id,42)});
test('duplicate claim blocked and ambiguous API response recorded',async()=>{let x=setup({claim:false});assert.equal((await x.handler(req({action:'publish',confirm:true,payload:fixture}))).status,409);assert.ok(!x.calls.some(c=>c.url.endsWith('/dispatches')));x=setup({githubCode:204});assert.equal((await x.handler(req({action:'publish',confirm:true,payload:fixture}))).status,502);assert.equal(JSON.parse(x.calls.at(-1).opt.body).state,'uncertain')});
