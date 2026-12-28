import assert from "node:assert/strict";
import {test} from "node:test";
import {readFileSync} from "node:fs";
import {summarizeRights,fetchPhotoRights} from "../supabase/functions/ppd-analytics-admin/photo-rights.mjs";
const html=readFileSync("index.html","utf8"), rights=JSON.parse(readFileSync("docs/photo-rights.json","utf8"));
test("Canonical catalogue classifies primary, fallback and historical photos; no accidental permission",()=>{
 const rows=summarizeRights(html,rights);
 assert.equal(rows.length,rights.length);
 assert.equal(rows.filter(r=>r.role==="primary").length,JSON.parse(html.match(/const bands=(\[[\s\S]*?\]);/)[1]).length);
 assert(rows.every(r=>["authorized","requested","unconfirmed"].includes(r.state)));
 const fixtureHtml='const bands=[{"id":"test","name":"Test","photo":{"url":"https://example.org/main.jpg","externalFallback":{"url":"https://example.org/fallback.jpg"}}}]; const photos={};const photo=';
 const base={artist:"test",source:"https://example.org/",credit:"Fixture",reviewed_on:"2026-12-26",status:"pending_editor_approved"};
 const fixture=[
   {...base,url:"https://example.org/main.jpg",request:{state:"sent",channel:"Messenger",reported_on:"2026-12-26"}},
   {...base,url:"https://example.org/fallback.jpg"},
   {...base,url:"https://example.org/old.jpg",status:"authorized",permission_evidence:"Fixture permission"}
 ];
 const result=summarizeRights(fixtureHtml,fixture);
 assert.deepEqual(result.map(r=>[r.role,r.state]),[["primary","requested"],["fallback","unconfirmed"],["historical","authorized"]]);
 assert.equal(result[0].channel,"Messenger");assert.equal(result[2].facebook,false);
 assert.throws(()=>summarizeRights(fixtureHtml,fixture.slice(0,1)));
});
test("Read only fixed GitHub endpoints, pinned commit, no redirected token",async()=>{
 const sha="a".repeat(40),calls=[];
 const response=await fetchPhotoRights("synthetic",async(url,options)=>{
  calls.push(url);assert.equal(options.method,"GET");assert.equal(options.redirect,"error");
  assert.equal(options.headers.Authorization,"Bearer synthetic");
  if(url.endsWith("/commits/main"))return Response.json({sha});
  if(url.endsWith("/contents/index.html?ref="+sha))return new Response(html);
  if(url.endsWith("/contents/docs/photo-rights.json?ref="+sha))return new Response(JSON.stringify(rights));
  throw Error("Unexpected request");
 });
 assert.equal(calls.length,3);assert.equal(response.revision,sha);assert.equal(response.photos.length,rights.length);
 await assert.rejects(fetchPhotoRights("synthetic",async()=>new Response("",{status:403})));
});

test("Admin display filters by status and photo role and clears on logout",async()=>{
 const vm=await import("node:vm");
 const src=readFileSync("analytics/analytics.js","utf8");
 const block=src.slice(src.indexOf("const photoRightsLabels="),src.indexOf("function safeResearchLink"));
 assert(block.includes("function loadPhotoRights"));
 class E { constructor(tag,text="",cls=""){this.tag=tag;this.textContent=text;this.className=cls;this.children=[];this.value="";} append(...nodes){this.children.push(...nodes)} replaceChildren(){this.children=[]} setAttribute(name,value){this[name]=value} }
 const el=(...args)=>new E(...args);
 const ids=["photoRightsStatus","photoRightsSummary","photoRightsList","photoRightsSearch","photoRightsRole","photoRightsFilter","photoRightsRefresh","dash"];
 const nodes=Object.fromEntries(ids.map(s=>[s,el("div")]));
 nodes.photoRightsRole.value="primary";nodes.dash.hidden=false;
 const mock=[{artist_id:"one",name:"One",role:"primary",state:"authorized",url:"https://example.org/a",source:"https://example.org",credit:"credit",facebook:false},
 {artist_id:"two",name:"Two",role:"primary",state:"requested",url:"https://example.org/b",source:"https://example.org",credit:"credit",facebook:false},
 {artist_id:"two",name:"Two",role:"fallback",state:"unconfirmed",url:"https://example.org/c",source:"https://example.org",credit:"credit",facebook:false}];
 const ctx=vm.createContext({el,$:id=>nodes[id],token:"fixture",authRound:1,projectNorm:x=>x.toLowerCase(),projectDate:x=>x||"Non définie",safeResearchLink:(text,url)=>el("a",text),api:async()=>({revision:"a".repeat(40),photos:mock})});
 vm.runInContext(block,ctx);await vm.runInContext("loadPhotoRights()",ctx);
 assert.equal(nodes.photoRightsList.children.length,2);
 const controls=nodes.photoRightsList.children[0].children[1].children.find(e=>e.className==="project-controls");
 assert.ok(controls);assert.deepEqual(controls.children.map(e=>e.tag),["label","label","button"]);assert.equal(controls.children[0].children[0].value,"authorized");assert.equal(controls.children[2].textContent,"Enregistrer");assert.equal(controls.children[2].disabled,true);
 controls.children[0].children[0].value="requested";controls.children[0].children[0].onchange();assert.equal(controls.children[2].disabled,false);
 nodes.photoRightsFilter.value="requested";vm.runInContext("renderPhotoRights()",ctx);assert.equal(nodes.photoRightsList.children.length,1);
 nodes.photoRightsFilter.value="";nodes.photoRightsRole.value="active";vm.runInContext("renderPhotoRights()",ctx);assert.equal(nodes.photoRightsList.children.length,3);
 vm.runInContext("clearPhotoRights()",ctx);assert.equal(nodes.photoRightsList.children.length,0);assert.equal(nodes.photoRightsSummary.children.length,0);
});
