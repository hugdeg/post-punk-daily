import assert from 'node:assert/strict';
const secret='synthetic_worker_credential_0123456789';
let handler, row, gate, patches, reads, dbFailed, raceFinish, siteLive, verifiedSite, fixtureKeys=[];
globalThis.Deno={env:{get:k=>({SUPABASE_URL:'https://synthetic.invalid',SUPABASE_SERVICE_ROLE_KEY:'mock',PPD_SOCIAL_WORKER_TOKEN:secret}[k])},serve:fn=>{handler=fn}};
const reset=(extra={})=>{
 row={state:'pending',attempts:0,claim:null,updated_at:'2026-12-19T10:00:00Z',next_attempt_at:'2026-12-19T10:00:00Z',discovery_date:'2026-12-19',message:'Approved draft',...extra};
 gate=false;patches=0;reads=0;dbFailed=false;raceFinish=false;siteLive=false;verifiedSite=false;
};
globalThis.fetch=async (url,opt)=>{
 const target=new URL(url);
 if(target.href==='https://token.actions.githubusercontent.com/.well-known/jwks')return Response.json({keys:fixtureKeys});
 if(target.origin==='https://post-punk-daily.deghorain.com'){assert.equal(target.pathname,'/data/social-publications.json');return Response.json(siteLive?[{id:'synthetic',name:'Synthetic',date:row.discovery_date,url:'https://post-punk-daily.deghorain.com/artistes/synthetic/',text:'Approved draft'}]:[]);}
 assert.equal(target.origin,'https://synthetic.invalid',"No real network");
 if(target.pathname==='/rest/v1/ppd_publication_queue'){
  assert.equal(target.searchParams.get('state'),'eq.verified');
  assert.equal(opt.method,undefined);
  return Response.json(verifiedSite?[{artist_id:'synthetic'}]:[]);
 }
 assert.equal(target.pathname,'/rest/v1/ppd_social_publications');
 const q=target.searchParams;
 if(dbFailed)return new Response('synthetic unavailable',{status:503});
 if(opt.method==='PATCH'){
  patches++;
  if(raceFinish && q.has('claim'))return Response.json([]);
  // Match the exact optimistic-lock selectors of the production worker.
  for(const key of ['state','attempts','updated_at','claim']){
   if(q.has(key)&&q.get(key)!=='eq.'+String(row[key]))return Response.json([]);
  }
  Object.assign(row,JSON.parse(opt.body));return Response.json([{...row}]);
 }
 if(opt.method==='POST')return new Response(null,{status:201});
 reads++;
 if(q.get('network')==='eq.whatsapp'&&q.get('state')==='eq.published'){
  assert.equal(q.get('discovery_date'),'eq.'+row.discovery_date);
  assert.equal(q.get('artist_id'),'eq.synthetic');
  return Response.json(gate?[{artist_id:'synthetic'}]:[]);
 }
 if(q.get('artist_id')?.startsWith('in.'))return Response.json([{artist_id:'synthetic',...row}]);
 return Response.json([{...row}]);
};
await import('../supabase/functions/ppd-social-worker/index.ts');
const invoke=async(body,token=secret)=>handler(new Request('https://worker.invalid',{method:'POST',headers:{'x-ppd-worker':token},body:JSON.stringify({artist_id:'synthetic',network:'facebook',...body})}));
const finish=(claim,state,remote_id=null,code='synthetic_test')=>invoke({action:'finish',claim,state,remote_id,code});
const scenarios=[];
function passed(name){scenarios.push(name);console.log('PASS',name);}
reset();
assert.equal((await invoke({action:'claim'},'bad')).status,403);
assert.equal(reads,0);assert.equal(patches,0);
passed('credential denied without ledger');
assert.equal((await invoke({action:'prepare',artist_name:'Synthetic',discovery_date:'2026-12-19',message:'Changed draft'})).status,409);
passed('editorial version conflict');
assert.deepEqual(await (await invoke({action:'claim'})).json(),{state:'pending'});
assert.equal(patches,0);
passed('WhatsApp gate denies claim before approval');
gate=true;
const claimed=await (await invoke({action:'claim'})).json();
assert.equal(claimed.state,'sending');assert.match(claimed.claim,/^[a-f0-9-]{36}$/);assert.equal(patches,1);
passed('approved claim');
assert.equal((await finish('00000000-0000-4000-8000-000000000001','published','123')).status,409);
assert.equal(patches,1);
passed('stale claim rejected');
assert.equal((await finish(claimed.claim,'published',null)).status,400);
assert.equal(patches,1);
passed('publication without remote ID rejected');
assert.deepEqual(await (await finish(claimed.claim,'uncertain')).json(),{state:'uncertain'});
assert.equal(row.claim,null);
assert.deepEqual(await (await invoke({action:'claim'})).json(),{state:'uncertain'});
assert.equal(patches,2);
passed('uncertain finalization never replayed');
reset({attempts:4});gate=true;
const fifth=await (await invoke({action:'claim'})).json();
assert.equal(row.attempts,5);
assert.deepEqual(await (await finish(fifth.claim,'retry')).json(),{state:'blocked'});
assert.equal(row.code,'retry_limit');
assert.deepEqual(await (await invoke({action:'claim'})).json(),{state:'blocked'});
passed('fifth attempt blocks automatic retry');
reset({next_attempt_at:'9999-12-31T23:59:59Z'});gate=true;
assert.deepEqual(await (await invoke({action:'claim'})).json(),{state:'pending'});
assert.equal(patches,0);
passed('future retry wait respected');
reset();gate=true;
const competing=await Promise.all([invoke({action:'claim'}).then(r=>r.json()),invoke({action:'claim'}).then(r=>r.json())]);
assert.equal(competing.filter(x=>x.claim).length,1);
assert.equal(row.attempts,1);
const winner=competing.find(x=>x.claim);
assert.equal(row.claim,winner.claim);
passed('concurrent claims produce one token');
raceFinish=true;
assert.equal((await finish(winner.claim,'published','123')).status,409);
assert.equal(row.state,'sending');
passed('concurrent finalization conflict');
raceFinish=false;
assert.deepEqual(await (await finish(winner.claim,'published','123')).json(),{state:'published'});
assert.equal(row.remote_id,'123');assert.ok(row.published_at);
assert.equal((await finish(winner.claim,'published','123')).status,409);
passed('published state and repeated finish rejected');
reset();dbFailed=true;
assert.equal((await invoke({action:'claim'})).status,503);
assert.equal(patches,0);
passed('ledger failure fails closed');
reset();
assert.equal((await invoke({action:'claim',network:'threads'})).status,400);
assert.equal((await invoke({action:'claim',artist_id:'invalid id'})).status,400);
assert.equal(reads,0);assert.equal(patches,0);
passed('unsupported network and invalid ID rejected before DB');
reset({discovery_date:new Date().toLocaleDateString("sv-SE",{timeZone:"Europe/Paris"})});
const site_url='https://post-punk-daily.deghorain.com/artistes/synthetic/';
assert.equal((await invoke({action:'claim_site',network:'instagram',site_url})).status,400);
assert.equal((await invoke({action:'claim_site',site_url})).status,409);
assert.equal(patches,0);
siteLive=true;
const siteClaim=await (await invoke({action:'claim_site',site_url})).json();
assert.equal(siteClaim.state,'sending');assert.ok(siteClaim.claim);
assert.equal((await (await invoke({action:'claim_site',site_url})).json()).claim,undefined);
assert.deepEqual(await (await finish(siteClaim.claim,'uncertain')).json(),{state:'uncertain'});
assert.deepEqual(await (await invoke({action:'claim_site',site_url})).json(),{state:'uncertain'});
passed('site gate only Facebook, live manifest, first claim, no uncertain replay');
reset({discovery_date:'2026-12-25'});siteLive=true;
assert.equal((await invoke({action:'claim_site',site_url})).status,400);
assert.equal(patches,0);passed('historical site publication excluded');
// Real synthetic RSA signatures exercise the new federated path end-to-end.
const {verifyGithubOIDC,AUDIENCE}=await import('../supabase/functions/ppd-social-worker/github-oidc.mjs');
const rsa=await crypto.subtle.generateKey({name:'RSASSA-PKCS1-v1_5',modulusLength:2048,publicExponent:new Uint8Array([1,0,1]),hash:'SHA-256'},true,['sign','verify']);
const publicKey=await crypto.subtle.exportKey('jwk',rsa.publicKey);fixtureKeys=[{...publicKey,kid:'test',use:'sig',alg:'RS256'}];
const n=Math.floor(Date.now()/1000), claims={iss:'https://token.actions.githubusercontent.com',aud:AUDIENCE,sub:'repo:hugdeg@85058849/post-punk-daily@1491994008:ref:refs/heads/main',repository:'hugdeg/post-punk-daily',repository_id:'1491994008',repository_owner_id:'85058849',ref:'refs/heads/main',ref_type:'branch',workflow_ref:'hugdeg/post-punk-daily/.github/workflows/pages.yml@refs/heads/main',event_name:'push',runner_environment:'github-hosted',iat:n,nbf:n,exp:n+300};
const b64=x=>Buffer.from(x).toString('base64url');
async function sign(changes={},head={}){
 const input=b64(JSON.stringify({alg:'RS256',kid:'test',...head}))+'.'+b64(JSON.stringify({...claims,...changes}));
 const signature=await crypto.subtle.sign('RSASSA-PKCS1-v1_5',rsa.privateKey,new TextEncoder().encode(input));
 return input+'.'+b64(signature);
}
const oidc=await sign();
const oidcCall=async(body,token=oidc,extra={})=>handler(new Request('https://worker.invalid',{method:'POST',headers:{'x-ppd-oidc':token,...extra},body:JSON.stringify(body)}));
reset({discovery_date:new Date().toLocaleDateString('sv-SE',{timeZone:'Europe/Paris'})});
assert.deepEqual(await (await oidcCall({action:'probe'})).json(),{ok:true,credential:'github-oidc'});
assert.equal((await oidcCall({action:'probe'},await sign({nbf:n-600}))).status,200);
assert.equal(reads,0);assert.equal(patches,0);
for(const changes of [{aud:'other'},{iss:'https://evil.invalid'},{repository_id:'1'},{repository_owner_id:'1'},{workflow_ref:'other'},{ref:'refs/heads/test'},{event_name:'schedule'},{event_name:'pull_request'},{runner_environment:'self-hosted'},{exp:n-1},{nbf:n+60},{iat:n-2000},{sub:'repo:other'}]){
 assert.equal((await oidcCall({action:'probe'},await sign(changes))).status,403);
}
assert.equal((await oidcCall({action:'probe'},await sign({}, {alg:'none'}))).status,403);
const parts=oidc.split('.');let forged=parts[0]+'.'+parts[1]+'.'+(parts[2][0]==='A'?'B':'A')+parts[2].slice(1);
assert.equal((await oidcCall({action:'probe'},forged)).status,403);
assert.equal((await oidcCall({action:'probe'},oidc,{'x-ppd-worker':secret})).status,403);
assert.equal((await oidcCall({action:'claim',artist_id:'synthetic',network:'facebook'})).status,403);
assert.equal((await oidcCall({action:'prepare',artist_id:'synthetic',network:'instagram'})).status,403);
assert.equal(reads,0);assert.equal(patches,0);
passed('OIDC signature, immutable scope, expiration, network and no legacy privilege');
const prep={action:'prepare',artist_id:'synthetic',artist_name:'Synthetic',network:'facebook',message:'Approved draft',discovery_date:row.discovery_date};
assert.equal((await oidcCall(prep)).status,409);
siteLive=true;
assert.deepEqual(await (await oidcCall(prep)).json(),{state:'pending'});
const oClaim=await (await oidcCall({action:'claim_site',artist_id:'synthetic',network:'facebook',site_url})).json();
assert.ok(oClaim.claim);
assert.deepEqual(await (await oidcCall({action:'finish',artist_id:'synthetic',network:'facebook',claim:oClaim.claim,state:'published',code:'synthetic_test',remote_id:'123'})).json(),{state:'published'});
assert.equal((await oidcCall({action:'finish',artist_id:'synthetic',network:'facebook',claim:oClaim.claim,state:'published',code:'synthetic_test',remote_id:'123'})).status,409);
passed('OIDC requires live site and preserves first claim / no duplicate');
reset({discovery_date:new Date().toLocaleDateString('sv-SE',{timeZone:'Europe/Paris'})});
const scheduled=await sign({event_name:'schedule',workflow_ref:'hugdeg/post-punk-daily/.github/workflows/social-publications.yml@refs/heads/main'});
assert.equal((await oidcCall({action:'pending_site'})).status,403);
assert.deepEqual(await (await oidcCall({action:'pending_site'},scheduled)).json(),{artists:[]});
assert.equal((await oidcCall(prep,scheduled)).status,409);
verifiedSite=true;siteLive=true;
assert.deepEqual(await (await oidcCall({action:'pending_site'},scheduled)).json(),{artists:['synthetic']});
assert.deepEqual(await (await oidcCall(prep,scheduled)).json(),{state:'pending'});
const scheduledClaim=await (await oidcCall({action:'claim_site',artist_id:'synthetic',network:'facebook',site_url},scheduled)).json();
assert.ok(scheduledClaim.claim);
assert.deepEqual(await (await oidcCall({action:'pending_site'},scheduled)).json(),{artists:[]});
assert.deepEqual(await (await oidcCall({action:'finish',artist_id:'synthetic',network:'facebook',claim:scheduledClaim.claim,state:'published',code:'synthetic_test',remote_id:'123'},scheduled)).json(),{state:'published'});
assert.deepEqual(await (await oidcCall({action:'pending_site'},scheduled)).json(),{artists:[]});
passed('scheduled recovery restricted to verified sites and excludes sending / published');
console.log('PPD_SOCIAL_WORKER',scenarios.length,'synthetic scenarios; zero real calls');
