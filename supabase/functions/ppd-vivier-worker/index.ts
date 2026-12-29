import {verifyToken,databaseRequest} from "./security.mjs";
const base=Deno.env.get("SUPABASE_URL")||"";
let secret="";try{secret=JSON.parse(Deno.env.get("SUPABASE_SECRET_KEYS")||"{}").default||""}catch{}
secret ||= Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")||"";
const headers={"Content-Type":"application/json","Cache-Control":"no-store","X-Content-Type-Options":"nosniff"};
const answer=(data,status=200)=>new Response(JSON.stringify(data),{status,headers});
async function db(path,method="GET",body?,prefer?){
  const r=await fetch(base+"/rest/v1/"+path,{method,headers:{apikey:secret,...(secret.startsWith("eyJ")?{Authorization:"Bearer "+secret}:{}),"Content-Type":"application/json",...(prefer?{Prefer:prefer}:{})},...(body!==undefined?{body:JSON.stringify(body)}:{}),redirect:"error",signal:AbortSignal.timeout(25000)});
  if(!r.ok)throw Error("database "+r.status);
  const t=await r.text();return t?JSON.parse(t):null;
}
Deno.serve(async req=>{
  if(req.method!=="POST")return answer({error:"method"},405);
  const a=req.headers.get("authorization")||"";
  if(!a.startsWith("Bearer "))return answer({error:"unauthorized"},401);
  const claims=await verifyToken(a.slice(7));if(!claims)return answer({error:"unauthorized"},401);
  if(!base||!secret)return answer({error:"configuration"},503);
  try{
    if(Number(req.headers.get("content-length")||0)>4_500_000)return answer({error:"size"},413);
    const raw=await req.text();if(raw.length>4_500_000)return answer({error:"size"},413);
    let b;try{b=JSON.parse(raw)}catch{return answer({error:"invalid"},400)}
    if(b?.action==="checkpoint-get"){
      const rows=await db("ppd_vivier_runner_state?id=eq.1&select=payload");
      return answer({payload:rows[0]?.payload||""});
    }
    if(b?.action==="checkpoint-save"){
      if(typeof b.payload!=="string"||b.payload.length>4_000_000||!/^[-A-Za-z0-9+/=]*$/.test(b.payload))return answer({error:"invalid checkpoint"},400);
      const changed=await db("ppd_vivier_runner_state?id=eq.1","PATCH",{payload:b.payload,run_id:claims.run_id,run_attempt:claims.run_attempt,updated_at:new Date().toISOString()},"return=representation");
      return changed?.length===1?answer({ok:true}):answer({error:"checkpoint unavailable"},503);
    }
    const call=databaseRequest(b);if(!call)return answer({error:"operation forbidden"},403);
    return answer({data:await db(call.path,call.method,call.body,call.prefer)});
  }catch{return answer({error:"database operation unavailable"},502)}
});
