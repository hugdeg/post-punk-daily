// Post-Punk Daily: public aggregate reads and token-scoped writes.
// All database access uses a server-only key. No IP, fingerprint or raw token is stored.
const ORIGIN = "https://hugdeg.github.io";
const MANIFEST = ORIGIN + "/post-punk-daily/data/artists.json";
const BASE = Deno.env.get("SUPABASE_URL") ?? "";
const KEY = (()=>{try{return JSON.parse(Deno.env.get("SUPABASE_SECRET_KEYS")||"{}").default||Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")||""}catch{return Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")||""}})();
const cors = {"Access-Control-Allow-Origin":ORIGIN,"Access-Control-Allow-Methods":"GET,POST,OPTIONS","Access-Control-Allow-Headers":"content-type,apikey,authorization","Vary":"Origin"};
const validArtist = x => typeof x==="string" && x.length<=100 && /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(x);
const validToken = x => typeof x==="string" && /^[a-f0-9]{64}$/.test(x);
const json = (body,status=200,cache="no-store") => new Response(JSON.stringify(body),{status,headers:{...cors,"Content-Type":"application/json; charset=utf-8","Cache-Control":cache,"X-Content-Type-Options":"nosniff"}});
async function db(path,method="GET",body=undefined,prefer=""){
  const response=await fetch(BASE+"/rest/v1/"+path,{method,headers:{"apikey":KEY,...(KEY.startsWith("eyJ")?{"Authorization":"Bearer "+KEY}:{}),"Content-Type":"application/json",...(prefer?{"Prefer":prefer}:{})},...(body!==undefined?{body:JSON.stringify(body)}:{})});
  if(!response.ok) throw new Error("database "+response.status);
  const raw=await response.text();return raw?JSON.parse(raw):null;
}
const rpc=(name,args={})=>db("rpc/"+name,"POST",args);
const hash=async (kind,token)=>Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",new TextEncoder().encode(kind+":"+token))),x=>x.toString(16).padStart(2,"0")).join("");
const filter=(artist,visitor)=>new URLSearchParams({artist_id:"eq."+artist,visitor_hash:"eq."+visitor}).toString();
async function ensureArtist(artist){
  if(!validArtist(artist))return false;
  const found=await db("ppd_artists?"+new URLSearchParams({id:"eq."+artist,select:"id",limit:"1"}));
  if(found.length)return true;
  try{
    const r=await fetch(MANIFEST,{signal:AbortSignal.timeout(6000)});
    if(!r.ok)return false;
    const ids=await r.json();
    if(!Array.isArray(ids)||!ids.includes(artist))return false;
    await db("ppd_artists?on_conflict=id","POST",{id:artist},"resolution=ignore-duplicates,return=minimal");
    return true;
  }catch{return false}
}
async function quota(kind,token){
  const max=kind==="vote"?2000:10000;
  return await rpc("ppd_take_quota",{p_bucket:kind+":all",p_limit:max}) &&
    await rpc("ppd_take_quota",{p_bucket:kind+":"+token,p_limit:kind==="vote"?30:250});
}
async function summary(){
  const results=await rpc("ppd_summary");
  const comments=await db("ppd_votes?select=artist_id,comment&moderation=eq.approved&comment=not.is.null&order=updated_at.desc&limit=100");
  return {results,comments};
}
Deno.serve(async req=>{
  if(req.method==="OPTIONS")return new Response(null,{status:204,headers:cors});
  if(req.headers.get("origin")&&req.headers.get("origin")!==ORIGIN)return json({error:"forbidden"},403);
  try{
    if(req.method==="GET")return json(await summary(),200,"public, max-age=45");
    if(req.method!=="POST")return json({error:"method"},405);
    if(!KEY||!BASE)return json({error:"configuration"},503);
    if(Number(req.headers.get("content-length")||0)>4096)return json({error:"size"},413);
    const raw=await req.text();if(raw.length>4096)return json({error:"size"},413);
    let b;try{b=JSON.parse(raw)}catch{return json({error:"invalid"},400)}
    if(!b||typeof b!=="object"||!validToken(b.token))return json({error:"invalid"},400);
    if(b.action==="mine"){
      const visitor=await hash("vote",b.token);
      return json({votes:await db("ppd_votes?"+new URLSearchParams({visitor_hash:"eq."+visitor,select:"artist_id,rating,already_known,comment"}))});
    }
    if(b.action==="vote"||b.action==="delete"){
      const visitor=await hash("vote",b.token);
      if(!validArtist(b.artist)||!await quota("vote",visitor)||!await ensureArtist(b.artist))return json({error:"invalid or rate-limited"},429);
      if(b.action==="delete"){
        await db("ppd_votes?"+filter(b.artist,visitor),"DELETE");
      }else{
        if(!["like","mixed","dislike"].includes(b.rating)||typeof b.known!=="boolean"||typeof b.comment!=="string"||b.comment.length>800)return json({error:"invalid"},400);
        await rpc("ppd_save_vote",{p_artist:b.artist,p_hash:visitor,p_rating:b.rating,p_known:b.known,p_comment:b.comment});
      }
      return json(await summary());
    }
    if(b.action==="event"){
      const session=await hash("event",b.token);
      if(!["page","artist_view","platform","share","nav","filter"].includes(b.kind)||
        !["whatsapp","facebook","x","partage","copie","direct","external"].includes(b.source)||
        !["mobile","tablet","desktop"].includes(b.device)||
        typeof b.target!=="string"||!/^[a-z0-9_-]{0,40}$/.test(b.target)||
        typeof b.artist!=="string"||(b.artist!==""&&!validArtist(b.artist)))return json({error:"invalid"},400);
      if(!await quota("event",session))return json({error:"rate"},429);
      if(b.artist&&!await ensureArtist(b.artist))return json({error:"artist"},400);
      await db("ppd_events?on_conflict=day,session_hash,artist_id,kind,target","POST",{session_hash:session,artist_id:b.artist,kind:b.kind,target:b.target,source:b.source,device:b.device},"resolution=ignore-duplicates,return=minimal");
      return json({ok:true});
    }
    return json({error:"invalid"},400);
  }catch(e){console.error("PPD request failed", e instanceof Error ? e.message : "unknown");return json({error:"service unavailable"},503)}
});
