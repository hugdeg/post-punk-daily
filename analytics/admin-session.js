/* Browser session management for the private PPD admin. Only server-confirmed
 * MFA sessions may be remembered. Passwords, TOTP codes and enrollment secrets
 * are never stored. Web Locks serialize rotation and logout across tabs. */
(()=>{"use strict";
const storageKey="ppd-admin-session-v1", lockName="ppd-admin-session-v1", lifetime=7*86400000, early=60000;
const expired=()=>Object.assign(new Error("Session expirée. Reconnecte-toi."),{status:401,sessionExpired:true});
const denied=e=>[400,401,403].includes(e?.status);
const valid=s=>s&&typeof s.id==="string"&&typeof s.access_token==="string"&&s.access_token&&typeof s.refresh_token==="string"&&s.refresh_token&&Number.isFinite(s.expiresAt)&&Number.isFinite(s.deadline);
function create({request,storage,locks,now=()=>Date.now(),id=()=>crypto.randomUUID()}){
 let current=null,shared=false,verified=null,queue=Promise.resolve();
 let canRemember=false;
 try{if(locks?.request&&storage){const probe=storageKey+"-probe";storage.setItem(probe,"1");storage.removeItem(probe);canRemember=true}}catch{}
 const lock=fn=>{if(canRemember)return locks.request(lockName,fn);const result=queue.then(fn);queue=result.catch(()=>{});return result};
 const read=()=>{if(!canRemember)return null;try{const s=JSON.parse(storage.getItem(storageKey));return valid(s)?s:null}catch{return null}};
 const write=s=>{storage.setItem(storageKey,JSON.stringify(s))};
 const remove=id=>{if(canRemember){const saved=read();if(saved&&saved.id===id)storage.removeItem(storageKey)}};
 const reset=()=>{current=null;shared=false;verified=null};
 const fromResponse=(j,previous=null)=>{
  const expiration=Number(j.expires_in)>0?now()+Number(j.expires_in)*1000:Number(j.expires_at)*1000;
  const s={id:previous?.id||id(),access_token:j.access_token,refresh_token:j.refresh_token,expiresAt:expiration,deadline:previous?.deadline||now()+lifetime};
  if(!valid(s)||s.expiresAt<=now())throw Error("Session de connexion incomplète.");
  return s;
 };
 const invalidate=async()=>lock(async()=>{if(shared&&current)remove(current.id);reset()});
 const verify=async s=>{if(verified===s.access_token)return;const status=await request("/functions/v1/ppd-analytics-admin",{action:"auth-status"},s.access_token);
  if(status.aal2!==true)throw expired();verified=s.access_token};
 const fresh=async()=>lock(async()=>{
  if(!current)throw expired();
  if(shared){const saved=read();if(!saved||saved.id!==current.id){reset();throw expired()}current=saved}
  try{
   if(current.deadline<=now())throw expired();
   if(current.expiresAt<=now()+early){
    const j=await request("/auth/v1/token?grant_type=refresh_token",{refresh_token:current.refresh_token});
    current=fromResponse(j,current);
    // Keep the rotated pair even if the following server check hits a transient outage.
    // The pair is never used until that check succeeds.
    if(shared)write(current);
   }
   await verify(current);
   return current.access_token;
  }catch(e){if(denied(e)){if(shared&&current)remove(current.id);reset();throw expired()}throw e}
 });
 const start=async(j,remember)=>lock(async()=>{
  const s=fromResponse(j); // Caller has already verified AAL2 with the admin endpoint.
  const old=read();
  if(old)remove(old.id);
  current=s;shared=false;verified=s.access_token;
  if(remember&&canRemember){try{write(s);shared=true}catch{shared=false}}
  return shared;
 });
 const restore=async()=>{
  if(current&&!shared)return fresh();
  if(!canRemember)return null;
  const saved=read();if(!saved)return null;
  current=saved;shared=true;verified=null;
  return fresh();
 };
 const end=async(fallbackToken)=>lock(async()=>{
  let t=fallbackToken;
  if(current){
   const saved=shared?read():current;
   if(shared)remove(current.id);
   if(saved?.id===current.id){t=saved.access_token;if(saved.expiresAt<=now()){try{const j=await request("/auth/v1/token?grant_type=refresh_token",{refresh_token:saved.refresh_token});t=j.access_token||t}catch{}}}
  }
  reset();
  if(t)await request("/auth/v1/logout?scope=local",{},t);
 });
 const isSharedChange=()=>shared&&current&&read()?.id!==current.id;
 return {canRemember,start,restore,fresh,end,invalidate,reset,isSharedChange,hasSession:()=>!!current};
}
window.PPDAdminSession={create,storageKey};
})();
