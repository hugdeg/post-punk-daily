import test from "node:test";
import assert from "node:assert/strict";
import {qualificationBatch,importQualifications,nextDiscovery} from "../supabase/functions/ppd-analytics-admin/vivier-editorial.mjs";
const today="2026-12-29",now=today+"T12:00:00Z";
const result={url:"https://label.example/releases/new",decision:"ready",reason:"Style et sortie vérifiés",previous_checked_at:null,artist_name:"Unknown Band",artist_key:"unknown-band-city",genres:["post-punk"],activity_status:"active",activity_kind:"new-release",activity_date:"2026-12-20",activity_evidence:"https://artist.example/album",identity_evidence:"https://label.example/artist"};
function mock({stale=false,queue=[]}={}){const calls=[];return {calls,db:async(path,method="GET",body)=>{
 const [table,raw]=path.split("?"),q=new URLSearchParams(raw);calls.push({table,q,method,body});
 if(table==="ppd_artists")return q.has("id")?[]:[{id:"published-band"}];
 if(table==="ppd_suggestions")return queue;
 if(method==="PATCH")return [{url:result.url}];
 if(q.has("technical_state")&&q.has("url"))return stale?[]:[{sources:[]}];
 if(q.has("url"))return [];
 return [result];
 }}}
test("batch bounded and oldest unchecked first",async()=>{const {db,calls}=mock();const r=await qualificationBatch(db,today);assert.equal(r.leads.length,1);assert.equal(calls[0].q.get("limit"),"10");assert.match(calls[0].q.get("order"),/nullsfirst/);assert.ok(r.excluded.includes("idles"));});
test("ready writes only guarded lead with evidence and justification",async()=>{const {db,calls}=mock();const r=await importQualifications(db,{confirm:true,results:[result]},today,now);assert.equal(r.body.saved,1);const patch=calls.find(c=>c.method==="PATCH");assert.equal(patch.q.get("activity_checked_at"),"is.null");assert.equal(patch.body.editorial_status,"ready");assert.equal(patch.body.qualification_review.identity_evidence,result.identity_evidence);});
test("rejects known, hardcore, banned sources, stale dates and duplicate URLs before writes",async()=>{for(const x of [{...result,artist_key:"idles-city"},{...result,genres:["hardcore punk"]},{...result,identity_evidence:"https://post-punk.com/news"},{...result,activity_date:"2024-12-20"},result]){const {db,calls}=mock();const r=await importQualifications(db,{confirm:true,results:x===result?[x,x]:[x]},today,now);assert.equal(r.status,400);assert.equal(calls.some(c=>c.method==="PATCH"),false)}});
test("stale rows not modified",async()=>{const {db,calls}=mock({stale:true});const r=await importQualifications(db,{confirm:true,results:[result]},today,now);assert.equal(r.body.saved,0);assert.equal(calls.some(c=>c.method==="PATCH"),false)});
test("accepted community queue wins with decision FIFO",async()=>{const {db,calls}=mock({queue:[{id:"first",artist_name:"Community"}]});const r=await nextDiscovery(db,today);assert.equal(r.source,"community");assert.equal(calls[0].q.get("order"),"decision_at.asc,id.asc");assert.equal(calls.length,1)});
