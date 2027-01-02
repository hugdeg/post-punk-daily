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
 querySelector(sel){return this.querySelectorAll(sel)[0]||null}
 scrollIntoView(){}
 focus(){this.focused=true}
}
const el=(...args)=>new E(...args);
const nodes=Object.fromEntries(['projectStatusFilter','projectPriorityFilter','projectOwnerFilter','projectAreaFilter','projectSearch','projectTasks','projectStatus','projectSummary','projectFilterCount','projectRefresh','myActionRefresh','myActionAll','myActionCounts','myActionList','myPlannedActions','myActionStatus','project'].map(k=>[k,el('div')]));
const $=k=>nodes[k]||nodes.projectTasks.querySelectorAll('.project-task').find(x=>x.id===k);
nodes.projectStatusFilter.value='active';
const sample=[
 {id:1,task_code:'PI-001',chantier:'Pilotage',title:'Current\nLong private history',action_summary:'Valider le test',action_owner:'human',status:'en_cours',priority:'P1',due_date:'2000-01-01',updated_at:'2026-12-01T10:00:00Z',evidence_url:'https://example.invalid/proof'},
 {id:2,task_code:'V2-001',chantier:'V2',title:'Future',status:'plus_tard',priority:'V2',evidence_url:'javascript:alert(1)'},
 {id:3,task_code:'PI-002',chantier:'Pilotage',title:'Old',action_owner:'system',status:'obsolete',priority:'P0'},
 {id:4,task_code:'PI-003',chantier:'Pilotage',title:'Done',status:'realise',priority:'P2'},
 {id:5,task_code:'VM-001',chantier:'Veille musicale',title:'Qualify',action_owner:'system',action_summary:'Qualifier les pistes',status:'en_cours',priority:'P0'},
 {id:6,task_code:'PL-001',chantier:'Playlists',title:'Scheduled setup',action_owner:'human',action_summary:'Connecter le compte',status:'a_faire',priority:'P1',due_date:'2099-12-31'},
 {id:7,task_code:'PI-004',chantier:'Pilotage',title:'Unknown',status:'a_faire',priority:'P2'},
 {id:8,task_code:'MR-001',chantier:'Multiréseaux',title:'Facebook — suivre la page officielle de Groupe fictif depuis Post-Punk Daily [FB-FOLLOW:groupe-fictif]',status:'a_faire',priority:'P2'}
];
const patches=[];let conflict=false,historyError=false;
const ctx=vm.createContext({el,$,document:{createElement:tag=>el(tag)},URL,Date,Map,Set,authRound:1,freshAccess:async()=>ctx.token,key:'synthetic',token:'synthetic',base:'https://example.invalid',fetch:async(url,opt)=>({ok:!(historyError&&url.includes('history')),status:503,json:async()=>{if(opt?.method==='PATCH'){patches.push({url,body:JSON.parse(opt.body)});if(conflict)return [];Object.assign(sample[0],JSON.parse(opt.body));return [sample[0]]}return url.includes('history')?[]:sample}})});
vm.runInContext(section,ctx);
await vm.runInContext('loadProject()',ctx);
const visible=()=>nodes.projectTasks.querySelectorAll('.project-task').filter(x=>!x.hidden);
const contents=e=>e.textContent+' '+e.children.map(contents).join(' ');
assert.equal(visible().length,5);
assert.match(nodes.myActionStatus.textContent,/2 interventions/);
assert.match(contents(nodes.myActionList),/Valider le test.*Suivre Groupe fictif/);
assert(!contents(nodes.myActionList).includes('Long private history'));
assert(!contents(nodes.myActionList).includes('Qualifier les pistes'));
assert(!contents(nodes.myActionList).includes('Connecter le compte'));
assert.match(contents(nodes.myPlannedActions),/Connecter le compte/);
assert.match(contents(nodes.myActionCounts),/2.*À traiter.*1.*Planifiées.*1.*système \/ IA.*1.*À préciser/);
assert.equal(nodes.projectTasks.querySelectorAll('a').length,1);
assert.equal(nodes.projectTasks.querySelectorAll('a')[0].href,'https://example.invalid/proof');
nodes.projectOwnerFilter.value='system';vm.runInContext('applyProjectFilter()',ctx);
assert.equal(visible().length,1);assert.equal(visible()[0].id,'project-task-5');
nodes.projectOwnerFilter.value='';nodes.projectStatusFilter.value='obsolete';vm.runInContext('applyProjectFilter()',ctx);
assert.equal(visible().length,1);assert.equal(visible()[0].dataset.status,'obsolete');
nodes.projectStatusFilter.value='';nodes.projectPriorityFilter.value='P1';vm.runInContext('applyProjectFilter()',ctx);
assert.equal(visible().length,2);
nodes.projectPriorityFilter.value='';nodes.projectSearch.value='PI-002';vm.runInContext('applyProjectFilter()',ctx);assert.equal(visible().length,1);assert.equal(visible()[0].dataset.status,'obsolete');
nodes.myActionList.querySelectorAll('button')[0].onclick();
const task=$("project-task-1"),buttons=task.querySelectorAll('button'),select=task.querySelectorAll('select')[0];
assert(task.open);assert(task.querySelector("summary").focused);assert.equal(nodes.projectOwnerFilter.value,'human');
const save=buttons.find(b=>b.textContent==='Enregistrer'),cancel=buttons.find(b=>b.textContent==='Annuler'),suggest=buttons.find(b=>b.textContent==='Proposer : À vérifier');
assert(save.disabled);assert(suggest);suggest.onclick();assert.equal(select.value,'a_verifier');assert.equal(patches.length,0);cancel.onclick();assert.equal(select.value,'en_cours');assert(save.disabled);
const owner=task.querySelectorAll('select')[2],short=task.querySelectorAll('input')[1];
owner.value='system';owner.onchange();short.value='Contrôle modifié';short.oninput();assert(!save.disabled);cancel.onclick();assert.equal(owner.value,'human');assert.equal(short.value,'Valider le test');assert(save.disabled);
select.value='obsolete';select.onchange();owner.value='system';owner.onchange();short.value='Contrôle modifié';short.oninput();assert.equal(patches.length,0);assert(!save.disabled);
conflict=true;await save.onclick();assert.equal(sample[0].status,'en_cours');assert.match(nodes.projectStatus.textContent,/non confirmée/);
conflict=false;await save.onclick();assert.equal(patches.length,2);assert.equal(patches[1].body.status,'obsolete');assert.equal(patches[1].body.action_owner,'system');assert.equal(patches[1].body.action_summary,'Contrôle modifié');assert.match(patches[1].url,/updated_at=eq/);
assert.equal(sample[0].status,'obsolete');assert.equal(visible().length,2);assert.match(nodes.myActionStatus.textContent,/1 intervention/);
nodes.projectOwnerFilter.value='';nodes.projectStatusFilter.value='obsolete';vm.runInContext('applyProjectFilter()',ctx);assert.equal(visible().length,2);
historyError=true;await vm.runInContext('loadProject()',ctx);assert.match(nodes.projectStatus.textContent,/historique momentanément indisponible/);assert.match(nodes.myActionStatus.textContent,/1 intervention/);
// A response that finishes after logout must not render private rows or focus cards.
nodes.projectTasks.replaceChildren();nodes.myActionList.replaceChildren();const pending=vm.runInContext('loadProject()',ctx);ctx.token=null;ctx.authRound++;await pending;
assert.equal(nodes.projectTasks.children.length,0);assert.equal(nodes.myActionList.children.length,0);
console.log('PASS project priorities, actor groups, concise dashboard, planned actions, legacy markers, edit/cancel, conflict, private links, history fallback and stale-session guard');
