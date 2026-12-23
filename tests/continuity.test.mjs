import test from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import {readFileSync,mkdtempSync,writeFileSync,mkdirSync,cpSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join,resolve,dirname} from 'node:path';
import {spawnSync} from 'node:child_process';
import {prepare} from '../scripts/import_discovery.mjs';
import {validatePayload} from '../supabase/functions/ppd-discovery-publish/validate.mjs';
const code=readFileSync('analytics/discovery-continuity.js','utf8');
const ctx=vm.createContext({URL,Intl,Date});
vm.runInContext(code,ctx);
const api=ctx.PPDContinuity;
const html=readFileSync('analytics/index.html','utf8');
const fixture={
 name:'Synthetic Continuity',city:'Montréal',country:'Canada',genres:'Post-punk, Shoegaze',
 desc:'Exemple fictif uniquement destiné au contrôle technique.',descEn:'A fictional example exclusively for the technical test.',
 listen:'https://synthetic-continuity.bandcamp.com/track/test?from=sample',listenSupport:'Titre fictif de test.',
 source:'https://example.com/synthetic',sourceType:'secondary',sourceSupport:'Identité fictive, test.',
 photoKind:'press',photoUrl:'https://example.com/synthetic.jpg',photoSource:'https://example.com/synthetic',credit:'Crédit fictif',
 reviewNote:'Données fictives, ne jamais publier.',verified:true
};
const now=new Date('2026-12-24T23:30:00Z');
const plain=v=>JSON.parse(JSON.stringify(v));
const originals=Object.fromEntries(['index.html','docs/editorial-review.json','docs/photo-rights.json'].map(p=>[p,readFileSync(p,'utf8')]));
test('Manual form produces a strict, interoperable public payload and Paris date',()=>{
 const p=plain(api.buildManual(fixture,now));
 assert.equal(p.artist.id,'synthetic-continuity-montreal');
 assert.equal(p.artist.date,'2026-12-25');
 assert.equal(p.artist.whatsappMessage,'*Synthetic Continuity* — '+fixture.desc+'\n\nhttps://synthetic-continuity.bandcamp.com/track/test');
 assert.equal(p.artist.photo.kind,'press');assert.equal(p.photoRights.permission_evidence,null);
 assert.equal(p.photoRights.status,'pending_editor_approved');
 assert.doesNotThrow(()=>validatePayload(p));
 const r=prepare(p,originals);assert.equal(r.changed,true);assert.equal(prepare(p,r.files).changed,false);
 const y=plain(api.buildManual({...fixture,listen:'https://youtu.be/Abcdefgh123',photoKind:'album'},now));
 assert.equal(y.artist.youtubeId,'Abcdefgh123');assert.equal(y.artist.bandcamp,undefined);assert.equal(y.artist.photo.kind,'album');
 assert.doesNotThrow(()=>validatePayload(y));assert.doesNotThrow(()=>prepare(y,originals));
});
test('Reject unsafe or incomplete input, do not presume approval',()=>{
 for(const patch of [{verified:false},{listen:'https://bandcamp.com/'},{photoUrl:'javascript:alert(1)'},{source:'https://user:pass@example.com/'},{credit:''},{reviewNote:''},{extraSource:'https://example.com/new'},{genres:'Post-punk, Post-punk'},{id:'../bad'}])
  assert.throws(()=>api.buildManual({...fixture,...patch},now));
 const p=plain(api.buildManual({...fixture,permission:'Synthetic permission test only'},now));assert.equal(p.photoRights.status,'authorized');assert.equal(p.photoRights.permission_evidence,'Synthetic permission test only');
});
test('Excluded publication is blocked in the manual form, copied prompt and importer',()=>{
 assert.throws(()=>api.buildManual({...fixture,source:'https://www.post-punk.com/test'},now),/exclu/);
 const p=plain(api.buildManual(fixture,now));p.review.sources.push({type:'secondary',url:'https://news.post-punk.com/test',supports:'Excluded'});
 assert.throws(()=>api.assertSourcePolicy(p),/exclu/);
 assert.throws(()=>prepare(p,originals),/excluded/);
 const prompt=api.promptFor(now,'Blocked article https://post-punk.com/test\nGood public lead');
 assert.doesNotMatch(prompt,/Blocked article/);assert.match(prompt,/Good public lead/);
});
test('Universal prompt supplies self-contained schema and verified constraints',()=>{
 const prompt=api.promptFor(now,'Synthetic public RSS title');
 assert.match(prompt,/2026-12-25/);assert.match(prompt,/Synthetic public RSS title/);
 assert.match(prompt,/dimanche.*patrimoniale/);assert.match(prompt,/Décision explicite de l’éditeur du 21\/12\/2026/);
 const sample=JSON.parse(prompt.slice(prompt.indexOf('{\n  "version"'),prompt.indexOf('\n\nChamps facultatifs')));
 assert.doesNotThrow(()=>validatePayload(sample));
 assert.match(html,/id="continuityCopy"/);assert.match(html,/id="manualDiscovery"/);assert.match(html,/discovery-continuity\.js\?v=1/);
});
test('Actual local form event prepares JSON only, copy button uses public prompt, no network',async()=>{
 const nodes={};const element=()=>({value:'',textContent:'',open:true,events:{},addEventListener(k,v){this.events[k]=v},focus(){this.focused=true},select(){},reset(){this.resetCalled=true}});
 for(const k of ['manualDiscovery','continuityPrompt','continuityStatus','continuityRefresh','continuityCopy','continuityGuide','rssPrompt','manualStatus','discoveryJson'])nodes[k]=element();
 nodes.manualDiscovery.elements={verified:{checked:true}};nodes.rssPrompt.value='Piste publique fictive';
 let copied='',prevented=false;
 class FormDataFake{constructor(){return Object.entries(fixture)}}
 const browser=vm.createContext({URL,Intl,Date,document:{getElementById:id=>nodes[id]},FormData:FormDataFake,navigator:{clipboard:{writeText:async t=>{copied=t}}},confirm:()=>false,fetch:()=>{throw Error('Network forbidden in local preparation')}});
 vm.runInContext(code,browser);
 nodes.manualDiscovery.events.submit({preventDefault(){prevented=true}});
 assert(prevented);const payload=JSON.parse(nodes.discoveryJson.value);assert.doesNotThrow(()=>validatePayload(payload));
 assert.match(nodes.manualStatus.textContent,/Rien n’a été envoyé/);
 await nodes.continuityCopy.events.click();assert.match(copied,/Piste publique fictive/);
 nodes.discoveryJson.value='preserve existing';nodes.manualDiscovery.events.submit({preventDefault(){}});
 assert.equal(nodes.discoveryJson.value,'preserve existing');
 browser.PPDContinuity.reset();assert(nodes.manualDiscovery.resetCalled);assert.equal(nodes.continuityPrompt.value,'');
});
test('Complete no-AI dry-run through the real importer and editorial/photo/i18n checks, in a temporary directory only',()=>{
 const root=mkdtempSync(join(tmpdir(),'ppd-continuity-'));
 try{
   for(const p of [...Object.keys(originals),'data/albums.json','data/concerts.json','scripts/check_editorial.mjs','scripts/check_photo_rights.mjs','scripts/check_i18n.mjs','scripts/import_discovery.mjs']){
      mkdirSync(join(root,dirname(p)),{recursive:true});cpSync(resolve(p),join(root,p));
   }
   writeFileSync(join(root,'fixture.json'),JSON.stringify(api.buildManual(fixture,now)));
   const r=spawnSync(process.execPath,['scripts/import_discovery.mjs','fixture.json'],{cwd:root,encoding:'utf8'});
   assert.equal(r.status,0,r.stderr+'\n'+r.stdout);assert.match(r.stdout,/Prepared synthetic-continuity-montreal/);
   assert.match(r.stdout,/French\/English editorial coverage OK/);
   const again=spawnSync(process.execPath,['scripts/import_discovery.mjs','fixture.json'],{cwd:root,encoding:'utf8'});
   assert.equal(again.status,0,again.stderr);assert.match(again.stdout,/Already prepared/);
   for(const [p,s] of Object.entries(originals))assert.equal(readFileSync(p,'utf8'),s);
 }finally{rmSync(root,{recursive:true,force:true})}
});
