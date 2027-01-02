import test from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import {readFileSync} from 'node:fs';
const src=readFileSync('analytics/analytics.js','utf8');
const code=src.slice(src.indexOf('let reliabilityRound=0;'),src.indexOf('const photoRightsLabels='));
const elt=(tag,text='')=>({tag,textContent:text,children:[],append(...x){this.children.push(...x)},replaceChildren(){this.children=[]}});
test('status panel only selects safe fields, distinguishes pending and verified, clears on logout',async()=>{
 const nodes=Object.fromEntries(['dash','reliabilityQueue','reliabilityPlaylists','reliabilityStatus','refreshReliability'].map(k=>[k,elt('div')]));
 const calls=[];
 const ctx=vm.createContext({el:elt,$:k=>nodes[k],token:'fixture',authRound:1,title:x=>x,Date,privateRequest:async(path,body,method)=>{
  calls.push(path);assert.equal(ctx.token,'fixture');assert.equal(method,'GET');assert(!path.includes('payload')&&!path.includes('lease'));
  return path.includes('publication_queue')?[{artist_id:'fixture',state:'committed',attempts:1,next_attempt_at:'2026-12-30T12:00Z'},{artist_id:'draft',state:'awaiting_approval',attempts:0,next_attempt_at:'2026-12-30T12:00Z'}]:[{artist_id:'fixture',track:'Track',deezer:'present_verifie',youtube:'configuration_requise',soundiiz:'sync_non_verifiee',youtube_last_present_at:'2026-12-29T12:00Z',checked_at:'2026-12-30T12:00Z'}]
 }});
 vm.runInContext(code,ctx);await vm.runInContext('loadReliability()',ctx);
 assert.equal(calls.length,2);assert.match(nodes.reliabilityStatus.textContent,/1 proposition.*1 publication/);assert.match(nodes.reliabilityQueue.children[0].children[1].textContent,/site à confirmer/);
 assert(nodes.reliabilityPlaylists.children[0].children.some(x=>x.textContent.includes('Configuration requise')));
 assert(nodes.reliabilityPlaylists.children[0].children.some(x=>x.textContent.includes('Dernière présence confirmée')));
 assert(!nodes.reliabilityQueue.children[1].children.some(x=>x.textContent.includes('Prochaine tentative')));
 vm.runInContext('clearReliability()',ctx);
 assert.equal(nodes.reliabilityQueue.children.length,0);assert.equal(nodes.reliabilityPlaylists.children.length,0);
 ctx.token=null;await vm.runInContext('loadReliability()',ctx);assert.equal(calls.length,2);
});
