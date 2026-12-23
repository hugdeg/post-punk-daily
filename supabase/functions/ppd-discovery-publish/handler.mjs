import {validatePayload} from './validate.mjs';
const repo='https://api.github.com/repos/hugdeg/post-punk-daily';
const origin='https://post-punk-daily.deghorain.com';
const headers={'Access-Control-Allow-Origin':origin,'Access-Control-Allow-Methods':'POST, OPTIONS','Access-Control-Allow-Headers':'authorization, apikey, content-type','Cache-Control':'no-store','Content-Type':'application/json','Vary':'Origin'};
const reply=(body,status=200)=>new Response(JSON.stringify(body),{status,headers});
const idOK=v=>typeof v==='string'&&/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(v)&&v.length<=100;
export function createHandler({base,pub,service,github,fetcher=fetch}){
 const authHeaders=auth=>({apikey:pub,Authorization:auth,'Content-Type':'application/json'});
 const serviceHeaders={apikey:service,...(service.startsWith('eyJ')?{Authorization:'Bearer '+service}:{}),'Content-Type':'application/json'};
 const ghHeaders=()=>({Authorization:'Bearer '+github,Accept:'application/vnd.github+json','X-GitHub-Api-Version':'2026-03-10','Content-Type':'application/json','User-Agent':'Post-Punk-Daily-Publication'});
 const db=async(path,method='GET',body)=>{const r=await fetcher(base+'/rest/v1/'+path,{method,headers:{...serviceHeaders,Prefer:'return=representation'},...(body===undefined?{}:{body:JSON.stringify(body)})});if(!r.ok)throw Error('database');return r.json()};
 const authenticate=async(auth)=>{
  if(!/^Bearer [A-Za-z0-9._-]{20,8192}$/.test(auth))return false;
  const r=await fetcher(base+'/auth/v1/user',{headers:authHeaders(auth)});
  if(!r.ok)return false;
  const user=await r.json();if(!user.email||!user.email_confirmed_at||user.is_anonymous===true)return false;
  const allowed=await db('ppd_admins?'+new URLSearchParams({email:'eq.'+user.email.toLowerCase(),select:'email',limit:'1'}));
  if(allowed.length!==1)return false;
  try{
   const value=auth.slice(7).split('.')[1].replace(/-/g,'+').replace(/_/g,'/');
   const claims=JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(value.padEnd(Math.ceil(value.length/4)*4,'=')),c=>c.charCodeAt(0))));
   return claims.sub===user.id&&claims.role==='authenticated'&&claims.aal==='aal2'&&claims.is_anonymous!==true;
  }catch{return false}
 };
 const dispatch=async(inputs)=>{
  try{
   const r=await fetcher(repo+'/actions/workflows/publication-mobile.yml/dispatches',{method:'POST',headers:ghHeaders(),body:JSON.stringify({ref:'main',inputs}),signal:AbortSignal.timeout(15000)});
   if(!r.ok)return {state:[400,401,403,404,422].includes(r.status)?'failed':'uncertain',message:'GitHub HTTP '+r.status};
   if(r.status===200){const j=await r.json();if(Number.isSafeInteger(j.workflow_run_id)&&j.workflow_run_id>0)return {state:'dispatched',run_id:j.workflow_run_id};}
   return {state:'uncertain',message:'GitHub a accepté la requête mais aucun identifiant de run vérifiable n’a été retourné.'};
  }catch{return {state:'uncertain',message:'Réponse GitHub non confirmée ; ne pas relancer aveuglément.'}}
 };
 const patch=async(id,claim,values)=>{
  const rows=await db('ppd_discovery_jobs?'+new URLSearchParams({artist_id:'eq.'+id,claim:'eq.'+claim}),'PATCH',{...values,updated_at:new Date().toISOString()});
  if(rows.length!==1)throw Error('job changed');
 };
 const compact=r=>({artist_id:r.artist_id,artist_name:r.artist_name,state:r.state,run_id:r.run_id,updated_at:r.updated_at,message:r.message});
 const status=async row=>{
  if(row.state==='dispatched'&&row.run_id){
   const r=await fetcher(repo+'/actions/runs/'+row.run_id,{headers:ghHeaders(),signal:AbortSignal.timeout(15000)});
   if(r.ok){const j=await r.json();if(j.id===row.run_id&&j.status==='completed'){
    let state='failed';
    if(j.conclusion==='success'){
     const jobs=await fetcher(repo+'/actions/runs/'+row.run_id+'/jobs',{headers:ghHeaders(),signal:AbortSignal.timeout(15000)});
     if(!jobs.ok)return compact(row);
     const data=await jobs.json();
     state=Array.isArray(data.jobs)&&data.jobs.some(job=>job.name==='publish'&&job.conclusion==='success')?'published':'uncertain';
    }
    const message=state==='published'?'Publication et fiche vérifiées par GitHub.':state==='uncertain'?'Workflow terminé sans preuve du job de publication.':'Workflow terminé : '+String(j.conclusion);
    await patch(row.artist_id,row.claim,{state,message});return compact({...row,state,message});
   }}
  }
  if(row.state==='dispatching'&&Date.now()-Date.parse(row.updated_at)>300000)return compact({...row,state:'uncertain',message:'Déclenchement non confirmé ; vérifier GitHub avant toute reprise.'});
  return compact(row);
 };
 return async req=>{
  if(req.method==='OPTIONS')return new Response(null,{status:204,headers});
  if(req.method!=='POST'||(req.headers.get('origin')&&req.headers.get('origin')!==origin))return reply({error:'Méthode interdite'},403);
  try{
   const auth=req.headers.get('authorization')||'';
   if(!await authenticate(auth))return reply({error:'Accès administrateur MFA requis'},403);
   // Never expose or log token contents.
   if(!github)return reply({error:'Secret GitHub absent'},503);
   if(Number(req.headers.get('content-length')||0)>60000)return reply({error:'Taille maximale dépassée'},413);
   const raw=await req.text();if(raw.length>60000)return reply({error:'Taille maximale dépassée'},413);
   let b;try{b=JSON.parse(raw)}catch{return reply({error:'JSON invalide'},400)}
   if(b?.action==='test'){
    const result=await dispatch({mode:'test'});
    return reply(result,result.state==='dispatched'?200:502);
   }
   if(b?.action==='list'){
    const rows=await db('ppd_discovery_jobs?select=artist_id,artist_name,state,run_id,claim,updated_at,message&order=updated_at.desc&limit=20');
    return reply({jobs:await Promise.all(rows.map(status))});
   }
   if(b?.action!=='publish'||b.confirm!==true||!b.payload)return reply({error:'Confirmation explicite requise'},400);
   const payload=b.payload;
   try{validatePayload(payload)}catch(e){return reply({error:String(e.message)},400)}
   const serialized=JSON.stringify(payload);
   if(/github_pat_|ghp_[A-Za-z0-9]|sb_secret_|GEMINI_API_KEY|PPD_GITHUB_TOKEN|service_role|-----BEGIN PRIVATE KEY-----/i.test(serialized))return reply({error:'Donnée potentiellement secrète refusée'},400);
   const a=payload.artist;
   if(!idOK(a.id))return reply({error:'Identifiant invalide'},400);
   const r=await fetcher(base+'/rest/v1/rpc/ppd_claim_discovery',{method:'POST',headers:authHeaders(auth),body:JSON.stringify({p_payload:payload})});
   if(!r.ok)return reply({error:'Approbation ou inscription refusée. Vérifier la date, les décisions existantes et les doublons.'},409);
   const row=await r.json();
   if(!row?.claimed)return reply({state:row?.state||'blocked',run_id:row?.run_id||null,error:'Déjà enregistré ; aucune nouvelle exécution.'},409);
   const result=await dispatch({mode:'publish',public_json:serialized,registered:true});
   await patch(a.id,row.claim,{state:result.state,run_id:result.run_id||null,message:result.message||'Workflow déclenché.'});
   return reply(result,result.state==='dispatched'?200:502);
  }catch{return reply({error:'Service momentanément indisponible ; vérifier l’historique avant de relancer.'},503)}
 };
}
