import {createHandler,finishSubmission} from './handler.mjs';
import {notifyPush} from './push.mjs';
const INTAKE_ENABLED=true; // Owner confirmed actual iPhone push reception 2026-12-21.
const BASE=Deno.env.get('SUPABASE_URL')||'';
const KEY=(()=>{try{return JSON.parse(Deno.env.get('SUPABASE_SECRET_KEYS')||'{}').default||Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')||''}catch{return Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')||''}})();
const encode=new TextEncoder();
let signingKey: Promise<CryptoKey>|undefined;
async function digest(label:string){
  signingKey??=crypto.subtle.importKey('raw',encode.encode(KEY),{name:'HMAC',hash:'SHA-256'},false,['sign']);
  return Array.from(new Uint8Array(await crypto.subtle.sign('HMAC',await signingKey,encode.encode(label))),v=>v.toString(16).padStart(2,'0')).join('');
}
function networkHint(req:Request){
  // Best effort only; caller headers are not an authentication mechanism.
  const ip=(req.headers.get('cf-connecting-ip')||req.headers.get('x-forwarded-for')?.split(',').at(-1)||'').trim().toLowerCase();
  return ip.length<=64&&/^[0-9a-f:.]+$/.test(ip)&&/[.:]/.test(ip)?ip:'unknown';
}
Deno.serve(createHandler(async(data:{name:string,url:string|null,nickname:string},req:Request)=>{
  if(!INTAKE_ENABLED||!BASE||!KEY)return 'unavailable';
  const date=new Date(),day=date.toISOString().slice(0,10),minute=Math.floor(date.getTime()/60000),net=networkHint(req);
  // Only short-lived keyed bucket digests are forwarded, never raw network values.
  const p_network='suggest:n:'+await digest('ppd:suggest:'+day+':'+net);
  const p_burst='suggest:m:'+await digest('ppd:suggest:'+day+':'+minute+':'+net);
  const result=await fetch(BASE+'/rest/v1/rpc/ppd_submit_suggestion_v3',{method:'POST',headers:{apikey:KEY,...(KEY.startsWith('eyJ')?{Authorization:'Bearer '+KEY}:{}),'Content-Type':'application/json'},body:JSON.stringify({p_name:data.name,p_url:data.url,p_nickname:data.nickname,p_network,p_burst}),signal:AbortSignal.timeout(6000)});
  if(!result.ok)return 'unavailable';
  const state=await result.json();
  if(state==='created'){
    // A genuine new insertion only; duplicate submissions and honeypots never send alerts.
    const db=async(path:string,method="GET",body?:unknown)=>{
      const r=await fetch(BASE+'/rest/v1/'+path,{method,headers:{apikey:KEY,...(KEY.startsWith('eyJ')?{Authorization:'Bearer '+KEY}:{}),'Content-Type':'application/json'},...(body===undefined?{}:{body:JSON.stringify(body)}),signal:AbortSignal.timeout(5000)});
      if(!r.ok)throw Error("db unavailable");const t=await r.text();return t?JSON.parse(t):null;
    };
    // The database commit comes first; do not hold the visitor response for push delivery.
    const runtime=(globalThis as typeof globalThis & { EdgeRuntime?: { waitUntil: (p:Promise<unknown>)=>void } }).EdgeRuntime;
    return finishSubmission(state,()=>notifyPush(db),runtime?promise=>runtime.waitUntil(promise):undefined);
  }
  return state;
},{enabled:INTAKE_ENABLED&&Boolean(BASE&&KEY)}));
