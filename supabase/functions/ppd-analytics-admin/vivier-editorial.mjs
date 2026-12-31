import {EXCLUDED,eligible,fetchVivier,readAll} from "./vivier.mjs";
const parisDate=()=>new Date().toLocaleDateString("sv-SE",{timeZone:"Europe/Paris"});
const clean=(s,n)=>typeof s==="string"&&s.trim().length>0&&s.length<=n&&!/[\x00-\x1f]/.test(s);
const slug=s=>String(s||"").normalize("NFKD").replace(/\p{M}/gu,"").toLowerCase().replace(/[^a-z0-9]+/g,"-").replace(/^-|-$/g,"");
const safeUrl=s=>{try{const u=new URL(s);return clean(s,2000)&&u.protocol==="https:"&&!u.username&&!u.password&&!u.hash&&!/(^|\.)post-punk\.com$/i.test(u.hostname)}catch{return false}};
const known=(key,all)=>[...all].some(x=>key===x||key.startsWith(x+"-"));
const query=(table,params)=>table+"?"+new URLSearchParams(params);
// Uniform sampling without replacement across the whole eligible pool.
// Query lightweight keys first, then hydrate only the chosen ten.
const qualificationFilters={technical_state:"eq.ok",editorial_status:"in.(raw,qualified)"};
async function qualificationKeys(db){
 const rows=[];let cursor=null;
 for(;;){
  const page=await db(query("ppd_vivier_leads",{...qualificationFilters,select:"url,activity_checked_at",order:"url.asc",limit:"500",...(cursor===null?{}:{url:"gt."+cursor})}));
  if(!Array.isArray(page))throw Error("Invalid qualification inventory");
  if(!page.length)break;
  rows.push(...page);const last=page.at(-1).url;
  if(typeof last!=="string"||last===cursor)throw Error("Invalid qualification cursor");
  cursor=last;
 }
 return rows;
}
function sampleWithoutReplacement(rows,n,random){
 const copy=[...rows];
 for(let i=0;i<Math.min(n,copy.length);i++){
  const j=i+Math.floor(random()*(copy.length-i));[copy[i],copy[j]]=[copy[j],copy[i]];
 }
 return copy.slice(0,n);
}
export async function qualificationBatch(db,today=parisDate(),random=Math.random){
 const [keys,artists]=await Promise.all([qualificationKeys(db),readAll(db,"ppd_artists","id","id")]);
 const unchecked=keys.filter(r=>r.activity_checked_at==null),reviewed=keys.filter(r=>r.activity_checked_at!=null);
 const chosen=sampleWithoutReplacement(unchecked,10,random);
 if(chosen.length<10)chosen.push(...sampleWithoutReplacement(reviewed,10-chosen.length,random));
 const details=await Promise.all(chosen.map(r=>db(query("ppd_vivier_leads",{
  ...qualificationFilters,select:"url,title,source,published,genres,activity_checked_at,musicbrainz_import",
  url:"eq."+r.url,activity_checked_at:r.activity_checked_at==null?"is.null":"eq."+r.activity_checked_at,limit:"1"
 }))));
 const rows=details.flat().filter(Boolean);
 const leads=rows.map(({musicbrainz_import:mb,...row})=>{
  if(!mb||typeof mb.record!=="object"||!mb.record)return row;
  const fields=["Nom","Type","Ville","Pays","Année de début","Année de fin d'activité","Deezer ID","Spotify ID","Apple Music ID","YouTube ID chaîne","Discogs ID","Site officiel","Bandcamp","Discogs","Wikidata","Réseaux sociaux","YouTube","SoundCloud","Myspace"];
  const relations=Object.fromEntries(fields.filter(k=>typeof mb.record[k]==="string"&&mb.record[k]).map(k=>[k,mb.record[k]]));
  return {...row,musicbrainz:{mbid:mb.mbid,activity_hint:mb.activity_hint,warning:"Données exportées non vérifiées : ni preuve d’identité, ni preuve d’activité ou de genre.",relations}};
 });
 return {date:today,leads,excluded:[...new Set([...EXCLUDED,...artists.map(r=>r.id)])]};
}
export async function importQualifications(db,b,today=parisDate(),now=new Date().toISOString()){
 const fail=error=>({status:400,body:{error}});
 if(b.confirm!==true||!Array.isArray(b.results)||!b.results.length||b.results.length>10||new Set(b.results.map(r=>r?.url)).size!==b.results.length)return fail("Lot invalide : 1 à 10 pistes distinctes, confirmation requise.");
 const artists=await readAll(db,"ppd_artists","id","id"),excluded=new Set([...EXCLUDED,...artists.map(r=>r.id)]);
 const prepared=[];
 for(const r of b.results){
  if(!r||!safeUrl(r.url)||!["ready","defer","exclude"].includes(r.decision)||!clean(r.reason,1200)||!(r.previous_checked_at===null||typeof r.previous_checked_at==="string"&&r.previous_checked_at.length<=50&&Number.isFinite(Date.parse(r.previous_checked_at))))return fail("Résultat incomplet ou invalide.");
  const patch={qualification_review:{decision:r.decision,reason:r.reason,reviewed_at:now,identity_evidence:null},editorial_status:r.decision==="ready"?"ready":r.decision==="exclude"?"excluded":"qualified",activity_checked_at:now};
  if(r.decision==="ready"){
   if(!clean(r.artist_name,160)||!clean(r.artist_key,100)||!(/^[a-z0-9]+(?:-[a-z0-9]+)*$/).test(r.artist_key)||known(r.artist_key,excluded)||known(slug(r.artist_name),excluded))return fail("Identité invalide ou artiste déjà connu : "+r.artist_name);
   if(!Array.isArray(r.genres)||!r.genres.length||r.genres.length>10||!r.genres.every(g=>clean(g,80))||r.genres.some(g=>/hardcore/i.test(g)))return fail("Genres invalides ou hardcore exclu.");
   if(!safeUrl(r.activity_evidence)||!safeUrl(r.identity_evidence)||r.activity_evidence===r.identity_evidence)return fail("Deux sources HTTPS distinctes sont requises.");
   if(r.activity_status==="inactive"&&r.activity_date!==null&&!(typeof r.activity_date==="string"&&/^\d{4}-\d{2}-\d{2}$/.test(r.activity_date)&&Number.isFinite(Date.parse(r.activity_date))&&new Date(r.activity_date).toISOString().slice(0,10)===r.activity_date))return fail("Date d’inactivité invalide.");
   Object.assign(patch,{artist_key:r.artist_key,artist_name:r.artist_name,genres:r.genres,activity_status:r.activity_status,activity_kind:r.activity_kind,activity_date:r.activity_date??null,activity_evidence:r.activity_evidence});
   if(!eligible({...patch,technical_state:"ok"},today))return fail("Preuve d’activité ou d’inactivité incohérente : "+r.artist_name);
   patch.qualification_review.identity_evidence=r.identity_evidence;
  }
  prepared.push({r,patch});
 }
 const outcomes=[];
 for(const {r,patch} of prepared){
  const filter={url:"eq."+r.url,technical_state:"eq.ok",editorial_status:"in.(raw,qualified)",activity_checked_at:r.previous_checked_at===null?"is.null":"eq."+r.previous_checked_at};
  try{
   const current=await db(query("ppd_vivier_leads",{...filter,select:"sources",limit:"1"}));
   if(current.length!==1){outcomes.push({url:r.url,decision:r.decision,saved:false,reason:"Piste modifiée ou déjà traitée"});continue}
   const changed=await db(query("ppd_vivier_leads",filter),"PATCH",patch,"return=representation");
   outcomes.push({url:r.url,decision:r.decision,saved:changed.length===1,reason:changed.length===1?r.reason:"Piste modifiée"});
  }catch{outcomes.push({url:r.url,decision:r.decision,saved:false,reason:"Écriture non confirmée ; actualiser avant de relancer"})}
 }
 return {status:200,body:{outcomes,saved:outcomes.filter(x=>x.saved).length}};
}
export async function nextDiscovery(db,today=parisDate()){
 const queue=await db(query("ppd_suggestions",{select:"id,artist_name,artist_url",state:"eq.accepted",published_at:"is.null",decision_at:"not.is.null",order:"decision_at.asc,id.asc",limit:"1"}));
 if(queue.length)return {source:"community",date:today,suggestion:queue[0]};
 const day=new Date(today+"T12:00:00Z").getUTCDay(),kind=day===0?"inactive":"active";
 const inventory=await fetchVivier(db,today),candidates=inventory.candidates.filter(r=>r.activity_status===kind);
 if(day===5)candidates.sort((a,b)=>Number(b.activity_kind==="new-release"&&Date.parse(today)-Date.parse(b.activity_date)<=7*86400000)-Number(a.activity_kind==="new-release"&&Date.parse(today)-Date.parse(a.activity_date)<=7*86400000));
 return {source:candidates.length?"vivier":"none",date:today,required_activity:kind,candidates};
}
