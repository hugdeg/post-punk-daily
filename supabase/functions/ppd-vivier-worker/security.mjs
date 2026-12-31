const ISSUER="https://token.actions.githubusercontent.com";
export const AUDIENCE="ppd-vivier-worker:gyyhspebogiqwberxnid";
const REPOSITORY="hugdeg/post-punk-daily";
const WORKFLOW=REPOSITORY+"/.github/workflows/vivier-collect.yml@refs/heads/main";
const dec=s=>Uint8Array.from(atob(s.replace(/-/g,"+").replace(/_/g,"/").padEnd(Math.ceil(s.length/4)*4,"=")),c=>c.charCodeAt(0));
const obj=s=>JSON.parse(new TextDecoder().decode(dec(s)));
export function trustedClaims(p,now=Math.floor(Date.now()/1000)){
  return p?.iss===ISSUER&&p.aud===AUDIENCE&&p.repository===REPOSITORY&&p.repository_id==="1491994008"&&
    p.ref==="refs/heads/main"&&p.workflow_ref===WORKFLOW&&(!p.job_workflow_ref||p.job_workflow_ref===WORKFLOW)&&
    ["workflow_dispatch","schedule"].includes(p.event_name)&&p.runner_environment==="github-hosted"&&
    typeof p.run_id==="string"&&/^\d{1,20}$/.test(p.run_id)&&
    typeof p.run_attempt==="string"&&/^\d{1,5}$/.test(p.run_attempt)&&
    Number.isInteger(p.exp)&&Number.isInteger(p.iat)&&Number.isInteger(p.nbf)&&p.exp>now&&p.iat<=now+30&&p.nbf<=now+30&&
    p.exp-p.iat<=600&&p.iat>=now-600;
}
let cached=null,expires=0;
async function githubKeys(fetcher=fetch){
  if(cached&&Date.now()<expires) return cached;
  const r=await fetcher(ISSUER+"/.well-known/jwks",{redirect:"error",signal:AbortSignal.timeout(8000)});
  if(!r.ok)throw Error("OIDC keys unavailable");
  const x=await r.json();if(!Array.isArray(x.keys))throw Error("OIDC keys invalid");
  cached=x.keys;expires=Date.now()+300000;return cached;
}
export async function verifyToken(token,keys=githubKeys,now=Math.floor(Date.now()/1000)){
  try{
    if(typeof token!=="string"||token.length>16000||!/^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$/.test(token))return null;
    const [h,p,s]=token.split("."),header=obj(h),claims=obj(p);
    if(header.alg!=="RS256"||typeof header.kid!=="string"||!trustedClaims(claims,now))return null;
    let jwks=await keys();let jwk=jwks.find(k=>k.kid===header.kid&&k.kty==="RSA"&&(!k.alg||k.alg==="RS256")&&(!k.use||k.use==="sig"));
    if(!jwk&&keys===githubKeys){cached=null;expires=0;jwks=await keys();jwk=jwks.find(k=>k.kid===header.kid&&k.kty==="RSA"&&(!k.alg||k.alg==="RS256")&&(!k.use||k.use==="sig"))}
    if(!jwk)return null;
    const key=await crypto.subtle.importKey("jwk",jwk,{name:"RSASSA-PKCS1-v1_5",hash:"SHA-256"},false,["verify"]);
    return await crypto.subtle.verify("RSASSA-PKCS1-v1_5",key,dec(s),new TextEncoder().encode(h+"."+p))?claims:null;
  }catch{return null}
}
const PATCH_KEYS=new Set(["state","poll_enabled","web_enabled","description","feed_url","feed_state","last_checked_at","last_success_at","last_error","failures","web_state","web_last_checked_at","web_last_success_at","web_last_error"]);
const plain=x=>x!==null&&typeof x==="object"&&!Array.isArray(x);
const https=x=>typeof x==="string"&&x.length<=4000&&/^https:\/\//.test(x);
export function databaseRequest(b){
  if(!plain(b)||typeof b.path!=="string")return null;
  const q=b.query??{},body=b.body; if(!plain(q))return null;
  const keys=Object.keys(q);
  if(b.path==="ppd_vivier_sources"&&b.method==="GET"&&keys.every(k=>["select","order","limit","offset"].includes(k))&&q.select==="*"&&q.order==="url.asc"&&Number.isInteger(Number(q.limit))&&Number(q.limit)>0&&Number(q.limit)<=100&&/^\d+$/.test(String(q.offset??0))){
    return {path:b.path+"?"+new URLSearchParams(q),method:"GET"};
  }
  if(b.path==="ppd_vivier_sources"&&b.method==="PATCH"&&keys.length===2&&https(q.url?.slice(3))&&q.url.startsWith("eq.")&&["eq.approved","eq.candidate"].includes(q.state)&&plain(body)&&Object.keys(body).length&&Object.keys(body).every(k=>PATCH_KEYS.has(k))&&(!("state" in body)||q.state==="eq.candidate"&&["candidate","approved"].includes(body.state))){
    return {path:b.path+"?"+new URLSearchParams(q),method:"PATCH",body,prefer:b.prefer==="return=representation"?"return=representation":undefined};
  }
  if(b.path==="rpc/ppd_vivier_ingest"&&b.method==="POST"&&!keys.length&&plain(body)&&Object.keys(body).length===1&&Array.isArray(body.p_leads)&&body.p_leads.length>0&&body.p_leads.length<=100){
    return {path:b.path,method:"POST",body};
  }
  if(b.path==="ppd_vivier_source_links"&&b.method==="POST"&&!keys.length&&plain(body)&&Object.keys(body).every(k=>["source_url","entity_type","entity_key","relation","evidence_url"].includes(k))&&https(body.source_url)&&body.entity_type==="lead"&&https(body.entity_key)&&body.relation==="discovery"&&https(body.evidence_url)){
    return {path:b.path,method:"POST",body,prefer:"resolution=ignore-duplicates,return=minimal"};
  }
  return null;
}
