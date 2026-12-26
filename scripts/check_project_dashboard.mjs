import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';
const source=readFileSync(new URL('../analytics/analytics.js',import.meta.url),'utf8');
const section=source.slice(source.indexOf('const projectLabels='),source.indexOf('$("projectSearch").oninput=applyProjectFilter;')+'$("projectSearch").oninput=applyProjectFilter;'.length);
assert(section.includes('async function loadProject'));
class E{
 constructor(tag,text='',cls=''){this.tag=tag;this.textContent=text;this.className=cls;this.children=[];this.dataset={};this.hidden=false;this.value='';}
 append(...nodes){this.children.push(...nodes)}
 replaceChildren(){this.children=[]}
 setAttribute(k,v){this[k]=v}
 querySelectorAll(sel){const match=n=>sel.startsWith('.')?n.className?.split(' ').includes(sel.slice(1)):n.tag===sel;return this.children.flatMap(n=>[...(match(n)?[n]:[]),...n.querySelectorAll(sel)])}
}
const el=(...args)=>new E(...args);
const nodes=Object.fromEntries(['projectStatusFilter','projectPriorityFilter','projectAreaFilter','projectSearch','projectTasks','projectStatus','projectSummary','projectFilterCount','projectRefresh'].map(k=>[k,el('div')]));
const $=k=>nodes[k];nodes.projectStatusFilter.value='active';
const sample=[{id:1,task_code:'PI-001',chantier:'Pilotage',title:'Current',status:'en_cours',priority:'P1',due_date:'2000-01-01',updated_at:'2026-12-01T10:00:00Z',evidence_url:'https://example.invalid/proof'},{id:2,task_code:'V2-001',chantier:'V2',title:'Future',status:'plus_tard',priority:'V2',evidence_url:'javascript:alert(1)'},{id:3,task_code:'PI-002',chantier:'Pilotage',title:'Old',status:'obsolete',priority:'P0'},{id:4,task_code:'PI-003',chantier:'Pilotage',title:'Done',status:'realise',priority:'P2'}];
const patches=[];let conflict=false;
const ctx=vm.createContext({el,$,document:{createElement:tag=>el(tag)},URL,Date,Map,Set,authRound:1,key:'synthetic',token:'synthetic',base:'https://example.invalid',fetch:async(url,opt)=>({ok:true,json:async()=>{if(opt?.method==='PATCH'){patches.push({url,body:JSON.parse(opt.body)});if(conflict)return [];Object.assign(sample[0],JSON.parse(opt.body));return [sample[0]]}return url.includes('history')?[]:sample}})});
vm.runInContext(section,ctx);
await vm.runInContext('loadProject()',ctx);
const visible=()=>nodes.projectTasks.querySelectorAll('.project-task').filter(x=>!x.hidden);
assert.equal(visible().length,1);
assert.equal(nodes.projectTasks.querySelectorAll('a').length,1);
assert.equal(nodes.projectTasks.querySelectorAll('a')[0].href,'https://example.invalid/proof');
nodes.projectStatusFilter.value='obsolete';vm.runInContext('applyProjectFilter()',ctx);
assert.equal(visible().length,1);assert.equal(visible()[0].dataset.status,'obsolete');
nodes.projectStatusFilter.value='';nodes.projectPriorityFilter.value='P1';vm.runInContext('applyProjectFilter()',ctx);
assert.equal(visible().length,1);
nodes.projectPriorityFilter.value='';nodes.projectSearch.value='PI-002';vm.runInContext('applyProjectFilter()',ctx);assert.equal(visible().length,1);assert.equal(visible()[0].dataset.status,'obsolete');
nodes.projectSearch.value='';nodes.projectStatusFilter.value='active';vm.runInContext('applyProjectFilter()',ctx);
const task=visible()[0],buttons=task.querySelectorAll('button'),select=task.querySelectorAll('select')[0];
const save=buttons.find(b=>b.textContent==='Valider les changements'),cancel=buttons.find(b=>b.textContent==='Annuler'),suggest=buttons.find(b=>b.textContent==='Proposer : À vérifier');
assert(save.disabled);assert(suggest);suggest.onclick();assert.equal(select.value,'a_verifier');assert.equal(patches.length,0);cancel.onclick();assert.equal(select.value,'en_cours');assert(save.disabled);
select.value='obsolete';select.onchange();assert.equal(patches.length,0);assert(!save.disabled);
conflict=true;await save.onclick();assert.equal(sample[0].status,'en_cours');assert.match(nodes.projectStatus.textContent,/non confirmée/);
conflict=false;await save.onclick();assert.equal(patches.length,2);assert.equal(patches[1].body.status,'obsolete');assert.match(patches[1].url,/updated_at=eq/);assert.equal(sample[0].status,'obsolete');assert.equal(visible().length,0);
nodes.projectStatusFilter.value='obsolete';vm.runInContext('applyProjectFilter()',ctx);assert.equal(visible().length,2);
// A response that finishes after logout must not render private rows.
nodes.projectTasks.replaceChildren();const pending=vm.runInContext('loadProject()',ctx);ctx.token=null;ctx.authRound++;await pending;
assert.equal(nodes.projectTasks.children.length,0);
console.log('PASS private project filters, obsolete, proposal/cancel, explicit validation, conflict, safe links and stale-session guard');
