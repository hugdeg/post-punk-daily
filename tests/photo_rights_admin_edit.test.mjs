import test from "node:test";
import assert from "node:assert/strict";
import {dispatchPhotoRights} from "../supabase/functions/ppd-analytics-admin/photo-rights.mjs";
const revision="a".repeat(40),url="https://example.com/image.jpg";
const photo={url,source:"https://example.com/",credit:"Example"};
const html="const bands="+JSON.stringify([{id:"example",name:"Example",photo}])+";const photos={};const photo=0";
const rights=[{artist:"example",...photo,status:"pending_existing"}];
const payload={revision,artist_id:"example",url,state:"requested",channel:"email"};
function mock({status=200}={}){const calls=[];return {calls,fetcher:async (u,o)=>{calls.push([u,o.method]);if(u.endsWith("/commits/main"))return Response.json({sha:revision});if(u.includes("/contents/index.html"))return new Response(html);if(u.includes("/contents/docs/photo-rights.json"))return Response.json(rights);if(u.endsWith("/actions/workflows/photo-rights-update.yml/dispatches")){const b=JSON.parse(o.body);assert.deepEqual(b.inputs,{revision,artist:"example",url,state:"requested",channel:"email"});assert.equal(b.ref,"main");return status===204?new Response(null,{status}):Response.json({workflow_run_id:123},{status})}throw Error("unexpected request")}}}
test("dispatches the fixed workflow only for the exact existing record",async()=>{const m=mock();assert.deepEqual(await dispatchPhotoRights("test-token",payload,m.fetcher),{status:202,body:{queued:true,run_id:123}});assert.equal(m.calls.filter(([,method])=>method==="POST").length,1)});
test("stale revision, invalid input, and unknown visual never dispatch",async()=>{for(const change of [{revision:"b".repeat(40)},{state:"bad"},{url:"https://example.com/unknown.jpg"}]){const m=mock();const r=await dispatchPhotoRights("test-token",{...payload,...change},m.fetcher);assert.ok(r.status>=400);assert.equal(m.calls.filter(([,method])=>method==="POST").length,0)}});
test("204 accepted but not claimed committed",async()=>{const m=mock({status:204});assert.deepEqual(await dispatchPhotoRights("test-token",payload,m.fetcher),{status:202,body:{queued:true}})});
