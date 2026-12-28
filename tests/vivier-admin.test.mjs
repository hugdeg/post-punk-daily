import test from "node:test";
import assert from "node:assert/strict";
import {inventory,fetchVivier} from "../supabase/functions/ppd-analytics-admin/vivier.mjs";
const today="2026-12-28";
const row=(key,extra={})=>({url:"https://example.org/"+key,artist_key:key,artist_name:key,first_seen:"2026-12-01",activity_evidence:"https://example.org/proof",activity_checked_at:"2026-12-01",activity_status:"active",activity_kind:"new-release",activity_date:"2026-12-10",technical_state:"ok",editorial_status:"ready",...extra});
test("reserve deduplicates, excludes published, invalid, contradictory and unqualified",()=>{
 const rows=[row("good"),row("good",{url:"https://example.org/duplicate"}),row("historic",{activity_status:"inactive",activity_kind:"official-history",activity_date:null}),row("future",{activity_kind:"concert",activity_date:"2027-01-01"}),row("old",{activity_date:"2025-01-01"}),row("invalid",{activity_evidence:"javascript:alert(1)"}),row("known-city"),row("idles-uk"),row("conflict"),row("conflict",{activity_status:"inactive",activity_kind:"disbanded"}),row("quarantine",{technical_state:"quarantined"}),row("raw",{editorial_status:"raw"}),row("published",{editorial_status:"published"}),row("future-release",{activity_date:"2027-01-01"})];
 const r=inventory(rows,["known"],today);
 assert.deepEqual(r.candidates.map(c=>c.artist_key).sort(),["future","good","historic"]);
 assert.equal(r.other_leads.length,11);assert.equal(r.other_leads.find(r=>r.artist_name==="quarantine").category,"quarantine");assert.equal(r.other_leads.find(r=>r.artist_name==="old").reason,"proof_review");assert.equal(r.other_leads.find(r=>r.artist_name==="conflict").reason,"activity_conflict");
 assert.deepEqual(r.summary,{ready:3,active:2,heritage:1,target:{active:12,heritage:2},missing:{active:10,heritage:1},alert:true,total:14,raw_ok:1,quarantined:1,published:1});
});
test("reads paginated results and returns raw leads separately",async()=>{
 const db=async path=>{const [table,query]=path.split("?");const p=new URLSearchParams(query);if(table==="ppd_artists")return p.has("id")?[]:[{id:"known"}];return p.has("url")?[]:[row("good"),row("known"),row("raw",{editorial_status:"raw"})]};
 const r=await fetchVivier(db,today);assert.equal(r.summary.ready,1);assert.equal(r.candidates[0].artist_key,"good");assert.deepEqual(r.other_leads.map(x=>[x.artist_name,x.category,x.reason]),[["known","archive","excluded"],["raw","pending","unqualified"]]);
});
