const API="https://api.github.com/repos/hugdeg/post-punk-daily/actions/workflows/vivier-collect.yml";
const running=new Set(["queued","in_progress","waiting","requested","pending"]);
const headers=github=>({Authorization:"Bearer "+github,Accept:"application/vnd.github+json","X-GitHub-Api-Version":"2026-03-10","User-Agent":"Post-Punk-Daily-Admin","Content-Type":"application/json"});
export async function vivierRunStatus(github,fetcher=fetch){
 if(!github)return {status:503,body:{error:"Connexion GitHub indisponible."}};
 try{
  const r=await fetcher(API+"/runs?branch=main&event=workflow_dispatch&per_page=10",{headers:headers(github),redirect:"error",signal:AbortSignal.timeout(12000)});
  if(!r.ok)return {status:502,body:{error:"Historique de collecte indisponible."}};
  const j=await r.json();if(!Array.isArray(j.workflow_runs))throw Error("invalid");
  const runs=j.workflow_runs.filter(x=>Number.isSafeInteger(x.id)).map(x=>({id:x.id,status:x.status,conclusion:x.conclusion??null,created_at:x.created_at,updated_at:x.updated_at}));
  return {status:200,body:{run:runs.find(x=>running.has(x.status))||runs[0]||null,active:runs.some(x=>running.has(x.status))}};
 }catch{return {status:502,body:{error:"Historique de collecte indisponible."}}}
}
export async function dispatchVivier(github,fetcher=fetch){
 const before=await vivierRunStatus(github,fetcher);if(before.status!==200)return before;
 if(before.body.active)return {status:409,body:{error:"Une collecte est déjà en cours.",run:before.body.run}};
 try{
  const r=await fetcher(API+"/dispatches",{method:"POST",headers:headers(github),body:JSON.stringify({ref:"main",inputs:{mode:"collect"}}),redirect:"error",signal:AbortSignal.timeout(15000)});
  if(r.status===204)return {status:202,body:{accepted:true,previous_id:before.body.run?.id??null}};
  if(r.ok){let j={};try{j=await r.json()}catch{}return {status:202,body:{accepted:true,run_id:Number.isSafeInteger(j.workflow_run_id)?j.workflow_run_id:null,previous_id:before.body.run?.id??null}}}
  return {status:502,body:{error:"GitHub a refusé le lancement. Vérifie les autorisations et l’historique."}};
 }catch{return {status:502,body:{error:"Lancement non confirmé. Consulte l’historique avant toute nouvelle tentative."}}}
}
