import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync,mkdtempSync,writeFileSync,mkdirSync,cpSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join,resolve} from 'node:path';
import {spawnSync} from 'node:child_process';
import {prepare} from '../scripts/import_discovery.mjs';
const paths=['index.html','docs/editorial-review.json','docs/photo-rights.json'];
const originals=Object.fromEntries(paths.map(p=>[p,readFileSync(p,'utf8')]));
const existing=JSON.parse(originals['index.html'].match(/const bands=(\[[\s\S]*?\]);/)[1])[0];
const record=JSON.parse(originals['docs/editorial-review.json']).artists[existing.id];
const rights=JSON.parse(originals['docs/photo-rights.json']).find(p=>p.artist===existing.id);
const fixture=()=>({
  version:1,
  artist:{
    id:'test-import-synthetic',name:'Synthetic Test',date:existing.date,country:'Canada',city:'Montréal',
    genres:['Post-punk'],color:'#123456',
    desc:'*Synthetic Test* — contenu fictif réservé au test.',
    descEn:'*Synthetic Test* — fictional sample for testing only.',
    whatsappMessage:'*Synthetic Test* — contenu fictif réservé au test.\n\nhttps://ppdsynthetic.bandcamp.com/track/test',
    whatsappMessageEn:'*Synthetic Test* — fictional sample for testing only.\n\nhttps://ppdsynthetic.bandcamp.com/track/test',
    bandcamp:'https://ppdsynthetic.bandcamp.com/track/test',
    source:'https://example.com/ppd-review',infoUrl:'https://example.com/ppd-review',
    photo:{url:'https://example.com/test.jpg',source:'https://example.com/ppd-review',credit:'Test credit',creditEn:'Test credit'},
    sources:[{kind:'page',label:'Synthetic evidence',url:'https://example.com/ppd-review'}]
  },
  review:{checkedOn:existing.date,sources:[{type:'primary',url:'https://ppdsynthetic.bandcamp.com/track/test',supports:'Synthetic audio evidence'},{type:'secondary',url:'https://example.com/ppd-review',supports:'Synthetic editorial evidence'}],note:'Synthetic test only'},
  photoRights:{status:'authorized',reviewed_on:existing.date,permission_evidence:'Synthetic permission, test only',note:'Synthetic test only'}
});
test('new import preserves every previous artist and updates both registers',()=>{
 const p=fixture(),r=prepare(p,originals);
 assert.equal(r.changed,true);
 const arr=h=>JSON.parse(h.match(/const bands=(\[[\s\S]*?\]);/)[1]);
 assert.deepEqual(arr(r.files['index.html']),[p.artist,...arr(originals['index.html'])]);
 assert.equal(JSON.parse(r.files['docs/editorial-review.json']).artists[p.artist.id].reviewed.name,p.artist.name);
 assert.equal(JSON.parse(r.files['docs/photo-rights.json']).at(-1).artist,p.artist.id);
 assert.equal(prepare(p,r.files).changed,false);
});
test('existing differing ID cannot overwrite',()=>{
 const p=fixture(),r=prepare(p,originals);p.artist.desc+=' modified';
 assert.throws(()=>prepare(p,r.files),/Existing ID/);
});
test('reject missing proof, invalid media and private/unknown keys',()=>{
 for(const bad of [p=>delete p.review,p=>p.artist.bandcamp='http://bad.example/',p=>p.artist.privateDecision='yes',p=>p.artist.photo.reuse_authorized=true,p=>p.photoRights.permission_evidence='']){
  const p=fixture();bad(p);assert.throws(()=>prepare(p,originals));
 }
});
test('script closing sequence, semicolon and replacement syntax stay inert',()=>{
 const p=fixture();p.artist.desc+=' </script> ]; $&';
 const r=prepare(p,originals);
 assert.ok(r.files['index.html'].includes('\\u003c/script\\u003e'));
 assert.equal(JSON.parse(r.files['index.html'].match(/const bands=(\[[\s\S]*?\]);/)[1])[0].desc,p.artist.desc);
});
test('CLI validates in isolation and restores all original files upon failed evidence check',()=>{
 const root=mkdtempSync(join(tmpdir(),'ppd-import-'));
 try{
   for(const p of [...paths,'data/albums.json','data/concerts.json','scripts/check_editorial.mjs','scripts/check_photo_rights.mjs','scripts/check_i18n.mjs','scripts/import_discovery.mjs']){
      mkdirSync(join(root,p.split('/').slice(0,-1).join('/')),{recursive:true});cpSync(resolve(p),join(root,p));
   }
   const payload=join(root,'input.json');let p=fixture();p.review.sources.pop();writeFileSync(payload,JSON.stringify(p));
   const run=()=>spawnSync(process.execPath,['scripts/import_discovery.mjs',payload],{cwd:root,encoding:'utf8'});
   assert.notEqual(run().status,0);
   for(const path of paths)assert.equal(readFileSync(join(root,path),'utf8'),originals[path]);
   p=fixture();writeFileSync(payload,JSON.stringify(p));
   let result=run();assert.equal(result.status,0,result.stderr+result.stdout);
   result=run();assert.equal(result.status,0,result.stderr+result.stdout);assert.match(result.stdout,/Already prepared/);
 }finally{rmSync(root,{recursive:true,force:true});}
});
