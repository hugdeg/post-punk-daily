import test from "node:test";
import assert from "node:assert/strict";
import {updateRights} from "../scripts/update_photo_rights.mjs";
const example={artist:"example",url:"https://example.com/image.jpg",source:"https://example.com/",credit:"Example",status:"pending_existing",reviewed_on:"2026-12-18",permission_evidence:null,note:"Legacy"};
const input={artist:"example",url:example.url,channel:"email",state:"requested"};
const day="2026-12-28";
test("requested, grant and correction with exact image; preserve historical row",()=>{
 const old={...example,url:"https://example.com/old.jpg"};const original=[structuredClone(example),old], current=structuredClone(original);
 updateRights(current,original,input,day);assert.equal(current[0].request.state,"sent");assert.equal(current[0].request.reported_on,day);assert.deepEqual(current[1],old);assert.equal(current[0].status,"pending_existing");
 const before=structuredClone(current);updateRights(current,before,{...input,state:"authorized"},day);assert.equal(current[0].status,"authorized");assert.ok(current[0].permission_evidence);assert.equal(current[0].local_hosting,true);
 const grant=structuredClone(current);updateRights(current,grant,{...input,state:"unconfirmed",channel:""},day);assert.equal(current[0].status,"pending_editor_approved");assert.equal(current[0].permission_evidence,null);assert.match(current[0].note,/Décision explicite de l’éditeur du 21\/12\/2026/);
});
test("reject stale, wrong photo, invalid channel, and local revocation",()=>{
 const original=[structuredClone(example)], stale=structuredClone(original);stale[0].note="Changed";assert.throws(()=>updateRights(stale,original,input,day),/changed/);
 assert.throws(()=>updateRights( structuredClone(original),original,{...input,url:"https://example.com/other.jpg"},day),/missing/);
 assert.throws(()=>updateRights( structuredClone(original),original,{...input,channel:"secret"},day),/Invalid/);
 const local=[{...example,url:"https://post-punk-daily.deghorain.com/data/artist-photos/example-1234567890123456.jpg",status:"authorized",permission_evidence:"Confirmed"}];assert.throws(()=>updateRights(structuredClone(local),local,{...input,url:local[0].url},day),/Replace/);
});
