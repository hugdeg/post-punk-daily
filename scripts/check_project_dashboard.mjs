import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';
const source=readFileSync(new URL('../analytics/analytics.js',import.meta.url),'utf8');
const section=source.slice(source.indexOf('const projectLabels='),source.indexOf('$("projectStatusFilter").onchange=applyProjectFilter;')+'$("projectStatusFilter").onchange=applyProjectFilter;'.length);
assert(section.includes('async function loadProject'));
class E{
 constructor(tag,text='',cls=''){this.tag=tag;this.textContent=text;this.className=cls;this.children=[];this.dataset={};this.hidden=false;this.value='';}
 append(...nodes){this.children.push(...nodes)}
 replaceChildren(){this.children=[]}
 setAttribute(k,v){this[k]=v}
 querySelectorAll(sel){const match=n=>sel.startsWith('.')?n.className?.split(' ').includes(sel.slice(1)):n.tag===sel;return this.children.flatMap(n=>[...(match(n)?[n]:[]),...n.querySelectorAll(sel)])}
}
const el=(...args)=>new E(...args);
const nodes=Object.fromEntries(['projectStatusFilter','projectTasks','projectStatus','projectSummary','projectFilterCount','projectRefresh'].map(k=>[k,el('div')]));
const $=k=>nodes[k];
const sample=[{id:1,task_code:'PI-001',chantier:'Pilotage',title:'Current',status:'a_faire',priority:'P1',evidence_url:'https://example.invalid/proof'},{id:2,task_code:'V2-001',chantier:'V2',title:'Future',status:'plus_tard',priority:'V2',evidence_url:'javascript:alert(1)'}];
const ctx=vm.createContext({el,$,document:{createElement:tag=>el(tag)},URL,Date,Map,Set,authRound:1,key:'synthetic',token:'synthetic',base:'https://example.invalid',fetch:async(url)=>({ok:true,json:async()=>url.includes('history')?[]:sample})});
vm.runInContext(section,ctx);
await vm.runInContext('loadProject()',ctx);
const groups=nodes.projectTasks.querySelectorAll('.project-group');
assert.equal(groups.length,2);
assert.equal(groups[0].querySelectorAll('.project-task').length,1);
assert.equal(groups[1].querySelectorAll('.project-task').length,1);
assert.equal(groups[0].querySelectorAll('a')[0].href,'https://example.invalid/proof');
assert.equal(groups[1].querySelectorAll('a').length,0);
nodes.projectStatusFilter.value='plus_tard';
vm.runInContext('applyProjectFilter()',ctx);
assert.equal(groups[0].hidden,true);assert.equal(groups[1].hidden,false);assert.match(nodes.projectFilterCount.textContent,/1 action affichée sur 2/);
nodes.projectStatusFilter.value='a_verifier';
vm.runInContext('applyProjectFilter()',ctx);
assert(groups.every(g=>g.hidden));assert.match(nodes.projectFilterCount.textContent,/aucun résultat/);
// A response that finishes after logout must not render private rows.
nodes.projectTasks.replaceChildren();
const pending=vm.runInContext('loadProject()',ctx);
ctx.token=null;ctx.authRound++;
await pending;
assert.equal(nodes.projectTasks.children.length,0);
console.log('PASS project groups, filter, safe evidence links and stale-session guard');
