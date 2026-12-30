// GitHub Actions workload identity: a short-lived, repository-scoped alternative
// to the historical worker secret. No credentials in source or logs.
const ISSUER="https://token.actions.githubusercontent.com";
const JWKS=ISSUER+"/.well-known/jwks";
export const AUDIENCE="urn:ppd:publication:queue:v1";
const REPO="hugdeg/post-punk-daily", RID="1491994008", OWNER="85058849";
const REF="refs/heads/main", workflow=name=>REPO+"/.github/workflows/"+name+"@"+REF;
const SUBJECTS=new Set([
  "repo:"+REPO+":ref:"+REF,
  "repo:hugdeg@"+OWNER+"/post-punk-daily@"+RID+":ref:"+REF
]);
const enc=new TextEncoder(), dec=new TextDecoder("utf-8",{fatal:true});
function bytes(s){
  if(typeof s!=="string"||!s||!/^[A-Za-z0-9_-]+$/.test(s)||s.length%4===1)throw Error("encoding");
  return Uint8Array.from(atob(s.replace(/-/g,"+").replace(/_/g,"/").padEnd(Math.ceil(s.length/4)*4,"=")),c=>c.charCodeAt(0));
}
function obj(s){const o=JSON.parse(dec.decode(bytes(s)));if(!o||typeof o!=="object"||Array.isArray(o))throw Error("object");return o}
export function expectedClaims(c,now,scope){
  const monitor=c.workflow_ref===workflow("monitor.yml");
  const playlists=c.workflow_ref===workflow("playlists.yml");
  const allowed=scope==="queue"?monitor&&["push","schedule","workflow_dispatch"].includes(c.event_name):scope==="playlist"?(monitor&&["push","schedule","workflow_dispatch"].includes(c.event_name)||playlists&&c.event_name==="workflow_dispatch"):scope==="probe"?monitor&&["push","schedule","workflow_dispatch"].includes(c.event_name):false;
  // The issuer signs each claim; immutable IDs protect against name reuse.
  return c.iss===ISSUER&&c.aud===AUDIENCE&&SUBJECTS.has(c.sub)&&
    c.repository===REPO&&c.repository_id===RID&&c.repository_owner_id===OWNER&&
    c.ref===REF&&c.ref_type==="branch"&&allowed&&c.runner_environment==="github-hosted"&&
    Number.isInteger(c.iat)&&Number.isInteger(c.nbf)&&Number.isInteger(c.exp)&&
    c.iat<=now+30&&c.iat>=now-900&&c.nbf<=now+30&&c.nbf>=c.iat-900&&
    c.exp>now&&c.exp>c.iat&&c.exp-c.iat<=900;
}
let cache=null;
async function loadKeys(){
  let now=Date.now();
  if(cache&&cache.expires>now)return cache.keys;
  const r=await fetch(JWKS,{redirect:"error",cache:"no-store",signal:AbortSignal.timeout(5000),headers:{Accept:"application/json"}});
  if(!r.ok)throw Error("keys");
  const raw=await r.text();if(raw.length>100000)throw Error("keys");
  const j=JSON.parse(raw);if(!Array.isArray(j.keys)||j.keys.length>30)throw Error("keys");
  cache={keys:j.keys,expires:now+60000};return cache.keys;
}
// keysProvider is replaced only by local tests with synthetic cryptographic keys.
export async function verifyGithubOIDC(token,keysProvider=loadKeys,now=Math.floor(Date.now()/1000),scope="probe"){
  try{
    if(typeof token!=="string"||token.length>16000)return false;
    const parts=token.split(".");if(parts.length!==3)return false;
    const [header,claims,sig]=parts, h=obj(header), c=obj(claims);
    if(h.alg!=="RS256"||typeof h.kid!=="string"||h.kid.length>128||!h.kid||h.crit!==undefined||h.b64===false||h.jku!==undefined||h.jwk!==undefined||h.x5u!==undefined)return false;
    if(!expectedClaims(c,now,scope))return false;
    const keys=(await keysProvider()).filter(k=>k.kid===h.kid&&k.kty==="RSA"&&(!k.use||k.use==="sig")&&(!k.alg||k.alg==="RS256"));
    if(keys.length!==1)return false;
    const key=await crypto.subtle.importKey("jwk",keys[0],{name:"RSASSA-PKCS1-v1_5",hash:"SHA-256"},false,["verify"]);
    if(key.algorithm.modulusLength<2048)return false;
    return await crypto.subtle.verify("RSASSA-PKCS1-v1_5",key,bytes(sig),enc.encode(header+"."+claims));
  }catch{return false}
}

