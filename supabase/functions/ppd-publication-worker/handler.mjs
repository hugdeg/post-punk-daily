import {verifyGithubOIDC} from './github-oidc.mjs';
const reply=(body,status=200)=>Response.json(body,{status,headers:{'Cache-Control':'no-store'}});
const id=x=>typeof x==='string'&&x.length<=100&&/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(x);
const code=x=>typeof x==='string'&&/^[a-z_]{1,60}$/.test(x);
const uuid=x=>typeof x==='string'&&/^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(x);
const sha=x=>x===null||typeof x==='string'&&/^[a-f0-9]{40}$/.test(x);
const date=x=>typeof x==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(x)&&Number.isFinite(Date.parse(x))&&new Date(x).toISOString().slice(0,10)===x;
export function createHandler({base,key,fetcher=fetch,verify=(t,s)=>verifyGithubOIDC(t,undefined,undefined,s)}){
 const db=async(path,body,prefer='return=representation')=>{
  if(!base||!key)throw Error('configuration');
  const r=await fetcher(base+'/rest/v1/'+path,{method:'POST',headers:{apikey:key,...(key.startsWith('eyJ')?{Authorization:'Bearer '+key}:{}),'Content-Type':'application/json',Prefer:prefer},body:JSON.stringify(body),signal:AbortSignal.timeout(10000)});
  if(!r.ok)throw Error('database');const t=await r.text();return t?JSON.parse(t):null;
 };
 return async req=>{
  if(req.method!=='POST')return reply({error:'method'},405);
  try{
   if(Number(req.headers.get('content-length')||0)>20000)return reply({error:'size'},413);
   const raw=await req.text();if(raw.length>20000)return reply({error:'size'},413);
   let b;try{b=JSON.parse(raw)}catch{return reply({error:'invalid'},400)}
   const scope=b?.action==='probe'?'probe':['playlist','playlist_pending'].includes(b?.action)?'playlist':['claim','finish'].includes(b?.action)?'queue':null;
   if(!scope||!await verify(req.headers.get('x-ppd-oidc')||'',scope))return reply({error:'forbidden'},403);
   if(b.action==='probe'&&Object.keys(b).length===1)return reply({ok:true});
   if(b.action==='claim'&&Object.keys(b).length===1)return reply(await db('rpc/ppd_claim_publication',{}));
   if(b.action==='finish'&&id(b.artist_id)&&uuid(b.lease)&&['prepared','committed','verified','blocked'].includes(b.state)&&sha(b.commit_sha)&&code(b.code))
    return reply(await db('rpc/ppd_finish_publication',{aid:b.artist_id,claim_id:b.lease,result:b.state,sha:b.commit_sha,reason:b.code}));
   if(b.action==='playlist_pending'&&Object.keys(b).length===1){
    const cutoff=new Date(Date.now()-7*86400000).toISOString().slice(0,10);
    const params=new URLSearchParams([['select','artist_id'],['discovery_date','gte.2026-12-24'],['discovery_date','lte.'+cutoff],['or','(deezer.not.in.(present_verifie,ajoute_verifie),youtube.not.in.(present_verifie,ajoute_verifie))'],['order','checked_at.asc,artist_id.asc'],['limit','10']]);
    if(!base||!key)throw Error('configuration');
    const r=await fetcher(base+'/rest/v1/ppd_playlist_status?'+params,{headers:{apikey:key,...(key.startsWith('eyJ')?{Authorization:'Bearer '+key}:{})},signal:AbortSignal.timeout(10000)});
    if(!r.ok)throw Error('database');const rows=await r.json();
    if(!Array.isArray(rows)||rows.length>10||rows.some(x=>!id(x.artist_id)))throw Error('invalid pending');
    return reply({ids:rows.map(x=>x.artist_id)});
   }
   if(b.action==='playlist'){
    const rows=b.rows;if(!Array.isArray(rows)||!rows.length||rows.length>20||rows.some(r=>!id(r.id)||!date(r.date)||!(r.track===null||typeof r.track==='string'&&r.track.length<=300)||!code(r.deezer)||!code(r.youtube)||!code(r.soundiiz)))return reply({error:'invalid'},400);
    await db('ppd_playlist_status?on_conflict=artist_id',rows.map(r=>({artist_id:r.id,discovery_date:r.date,track:r.track,deezer:r.deezer,youtube:r.youtube,soundiiz:r.soundiiz,checked_at:new Date().toISOString()})),'resolution=merge-duplicates,return=minimal');
    return reply({ok:true,count:rows.length});
   }
   return reply({error:'invalid'},400);
  }catch{return reply({error:'unavailable'},503)}
 }
}
