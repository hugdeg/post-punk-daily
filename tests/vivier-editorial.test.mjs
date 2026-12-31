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
function batchMock(rows){
 const calls=[],eligible=rows.filter(r=>r.technical_state==="ok"&&["raw","qualified"].includes(r.editorial_status)).sort((a,b)=>a.url.localeCompare(b.url));
 return {calls,db:async(path)=>{
  const [table,raw]=path.split("?"),q=new URLSearchParams(raw);calls.push({table,q});
  if(table==="ppd_artists")return q.has("id")?[]:[{id:"published-band"}];
  assert.equal(q.get("technical_state"),"eq.ok");assert.equal(q.get("editorial_status"),"in.(raw,qualified)");
  const url=q.get("url");
  if(url?.startsWith("eq."))return eligible.filter(r=>r.url===url.slice(3)&&((r.activity_checked_at==null&&q.get("activity_checked_at")==="is.null")||q.get("activity_checked_at")==="eq."+r.activity_checked_at));
  assert.equal(q.get("limit"),"500");assert.equal(q.get("select"),"url,activity_checked_at");
  return eligible.filter(r=>!url||r.url>url.slice(3)).slice(0,500).map(({url,activity_checked_at})=>({url,activity_checked_at}));
 }};
}
const rawLead=(i,extra={})=>({url:"https://example.org/"+String(i).padStart(4,"0"),technical_state:"ok",editorial_status:"raw",activity_checked_at:null,...extra});
test("batch samples across all pages, distinct, with untouched leads first",async()=>{
 const rows=Array.from({length:2140},(_,i)=>rawLead(i));
 rows.push(rawLead(3000,{technical_state:"quarantined"}),rawLead(3001,{editorial_status:"ready"}),rawLead(3002,{activity_checked_at:now}));
 const low=batchMock(rows),high=batchMock(rows);
 const first=await qualificationBatch(low.db,today,()=>0),last=await qualificationBatch(high.db,today,()=>0.999999);
 assert.equal(first.leads.length,10);assert.equal(last.leads.length,10);
 assert.equal(new Set(last.leads.map(r=>r.url)).size,10);
 assert.ok(last.leads.some(r=>r.url.endsWith("2139")));assert.ok(first.leads.some(r=>r.url.endsWith("0000")));
 assert.ok(last.leads.every(r=>r.activity_checked_at===null&&r.technical_state==="ok"&&r.editorial_status==="raw"));
 assert.ok(high.calls.filter(c=>c.q.get("limit")==="500").length>4);
 assert.ok(first.excluded.includes("idles"));
});
test("fills a short lot randomly from previously reviewed leads without duplicates",async()=>{
 const rows=[rawLead(0),rawLead(1),...Array.from({length:20},(_,i)=>rawLead(i+2,{editorial_status:"qualified",activity_checked_at:now}))];
 const {db}=batchMock(rows);const r=await qualificationBatch(db,today,()=>0.999999);
 assert.equal(r.leads.length,10);assert.equal(new Set(r.leads.map(r=>r.url)).size,10);
 assert.equal(r.leads.filter(r=>r.activity_checked_at===null).length,2);
 assert.ok(r.leads.some(r=>r.url.endsWith("0021")));
});
test("empty or short eligible pool returns only existing candidates",async()=>{
 for(const rows of [[],[rawLead(0),rawLead(1,{technical_state:"quarantined"})]]){
  const {db}=batchMock(rows);const r=await qualificationBatch(db,today,()=>0.3);assert.equal(r.leads.length,rows.length?1:0);
 }
});
test("ready writes only guarded lead with evidence and justification",async()=>{const {db,calls}=mock();const r=await importQualifications(db,{confirm:true,results:[result]},today,now);assert.equal(r.body.saved,1);const patch=calls.find(c=>c.method==="PATCH");assert.equal(patch.q.get("activity_checked_at"),"is.null");assert.equal(patch.body.editorial_status,"ready");assert.equal(patch.body.qualification_review.identity_evidence,result.identity_evidence);});
test("rejects known, hardcore, banned sources, stale dates and duplicate URLs before writes",async()=>{for(const x of [{...result,artist_key:"idles-city"},{...result,genres:["hardcore punk"]},{...result,identity_evidence:"https://post-punk.com/news"},{...result,activity_date:"2024-12-20"},result]){const {db,calls}=mock();const r=await importQualifications(db,{confirm:true,results:x===result?[x,x]:[x]},today,now);assert.equal(r.status,400);assert.equal(calls.some(c=>c.method==="PATCH"),false)}});
test("stale rows not modified",async()=>{const {db,calls}=mock({stale:true});const r=await importQualifications(db,{confirm:true,results:[result]},today,now);assert.equal(r.body.saved,0);assert.equal(calls.some(c=>c.method==="PATCH"),false)});
test("accepted community queue wins with decision FIFO",async()=>{const {db,calls}=mock({queue:[{id:"first",artist_name:"Community"}]});const r=await nextDiscovery(db,today);assert.equal(r.source,"community");assert.equal(calls[0].q.get("order"),"decision_at.asc,id.asc");assert.equal(calls.length,1)});
