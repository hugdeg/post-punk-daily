import assert from "node:assert/strict";
import vm from "node:vm";
import {readFileSync} from "node:fs";
const window={};
vm.runInNewContext(readFileSync("analytics/admin-session.js","utf8"),{window,Date,JSON,Number,Error,Object,Promise});
const {create,storageKey}=window.PPDAdminSession;
let ms=1_800_000_000_000,seq=0,tail=Promise.resolve(),rotations=0,revocations=0,fail=null;
const storage=new Map();
const local={getItem:k=>storage.get(k)||null,setItem:(k,v)=>storage.set(k,v),removeItem:k=>storage.delete(k)};
const locks={request:(name,f)=>{const r=tail.then(f);tail=r.catch(()=>{});return r}};
const make=(i=0)=>({access_token:"access-"+i,refresh_token:"refresh-"+i,expires_in:3600});
const request=async(path,body,access)=>{
 if(path.includes("grant_type=refresh_token")){
  rotations++;assert.equal(body.refresh_token,"refresh-"+(rotations-1));
  if(fail==="revoked")throw Object.assign(Error("revoked"),{status:400});
  return make(rotations);
 }
 if(body?.action==="auth-status"){
  if(fail==="network")throw Error("offline");
  return {aal2:fail!=="aal1"};
 }
 if(path.includes("/logout")){revocations++;return {}}
 throw Error("Unexpected route "+path)
};
const manager=(l=locks)=>create({storage:local,locks:l,request,now:()=>ms,id:()=>"session-"+(++seq)});
const a=manager(),b=manager();
assert.equal(await a.restore(),null);
assert.equal(await a.start(make(),true),true);
assert.equal(await b.restore(),"access-0");
assert.equal(JSON.parse(local.getItem(storageKey)).deadline,ms+7*86400000);
ms+=3600000;
const [ta,tb]=await Promise.all([a.fresh(),b.fresh()]);
assert.equal(ta,"access-1");assert.equal(tb,"access-1");assert.equal(rotations,1);
const saved=JSON.parse(local.getItem(storageKey));assert.equal(saved.refresh_token,"refresh-1");assert.equal(saved.deadline,1_800_000_000_000+7*86400000);
fail="network";const c=manager();await assert.rejects(c.restore(),/offline/);assert.ok(local.getItem(storageKey));
fail=null;assert.equal(await c.restore(),"access-1");
await b.end();assert.equal(revocations,1);assert.equal(local.getItem(storageKey),null);assert.ok(a.isSharedChange());
await assert.rejects(a.fresh(),e=>e.sessionExpired===true);
const d=manager();assert.equal(await d.start(make(1),false),false);assert.equal(local.getItem(storageKey),null);assert.equal(await d.fresh(),"access-1");
const e=manager();await e.start(make(1),true);fail="aal1";await assert.rejects(manager().restore(),err=>err.sessionExpired===true);assert.equal(local.getItem(storageKey),null);
fail=null;await e.start(make(1),true);ms+=7*86400000+1;await assert.rejects(manager().restore(),err=>err.sessionExpired===true);assert.equal(local.getItem(storageKey),null);
const f=manager(null);assert.equal(f.canRemember,false);assert.equal(await f.start(make(1),true),false);assert.equal(await f.fresh(),"access-1");assert.equal(local.getItem(storageKey),null);
const g=manager();await g.start(make(1),true);ms+=3600000;fail="revoked";
await assert.rejects(manager().restore(),err=>err.sessionExpired===true);assert.equal(local.getItem(storageKey),null);
console.log("PASS admin MFA session persistence, concurrent rotation, network recovery, logout propagation, opt-out, invalid MFA, expiry, revoked refresh, unavailable storage/locks");
