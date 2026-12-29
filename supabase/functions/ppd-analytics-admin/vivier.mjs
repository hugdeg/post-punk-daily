// Read-only inventory, matching vivier.py v3.3.1 eligibility and exclusions.
export const EXCLUDED=new Set(["idles","chest","gurriers","fontaines-dc","yard-act","tramhaus","public-house","heavy-lungs","diiv","ashrr","bureau-de-change","glittering-insects","necklace","bart-the-brats","turquoise","zipper","position-nuit","schonwald","plum","the-sick-man-of-europe","agatha-is-dead","dvtr","betume","the-diagram-brothers","lacross-club","the-city-gates","margin-walkers","static-caravan","peer-pleasure","the-rats"]);
const TARGET={active:12,heritage:2};
const https=value=>{try{const u=new URL(value);return u.protocol==="https:"&&!u.username&&!u.password}catch{return false}};
const day=value=>{if(typeof value!=="string"||!/^\d{4}-\d{2}-\d{2}$/.test(value))return NaN;const n=Date.parse(value+"T00:00:00Z");return Number.isFinite(n)&&new Date(n).toISOString().slice(0,10)===value?n/86400000:NaN};
export function eligible(row,today){
 if(row.technical_state!=="ok"||row.editorial_status!=="ready"||!row.artist_name||!row.artist_key||!row.activity_checked_at||!https(row.activity_evidence))return false;
 if(row.activity_status==="inactive")return ["disbanded","official-history"].includes(row.activity_kind);
 if(row.activity_status!=="active"||!["new-release","concert","official-announcement"].includes(row.activity_kind))return false;
 const age=day(today)-day(row.activity_date);
 return age<=365&&age>=(row.activity_kind==="concert"?-180:0);
}
export function inventory(rows,published,today){
 const excluded=new Set([...EXCLUDED,...published]),groups={active:new Map(),inactive:new Map()};
 // Same oldest-first deduplication as the Python script.
 const sorted=[...rows].sort((a,b)=>String(a.first_seen||"").localeCompare(String(b.first_seen||""))||String(a.url).localeCompare(String(b.url)));
 for(const r of sorted){
  if(!eligible(r,today)||[...excluded].some(k=>r.artist_key===k||r.artist_key.startsWith(k+"-")))continue;
  const g=groups[r.activity_status];if(!g.has(r.artist_key))g.set(r.artist_key,r);
 }
 for(const k of groups.active.keys())if(groups.inactive.has(k)){groups.active.delete(k);groups.inactive.delete(k)}
 const active=groups.active.size,heritage=groups.inactive.size;
 const candidates=[...groups.active.values(),...groups.inactive.values()].map(r=>({artist_key:r.artist_key,artist_name:r.artist_name,genres:Array.isArray(r.genres)?r.genres.filter(g=>typeof g==="string"):[],activity_status:r.activity_status,activity_kind:r.activity_kind,activity_date:r.activity_date,activity_evidence:r.activity_evidence,title:r.title,source:r.source,url:r.url,qualification_review:r.qualification_review}));
 const readyUrls=new Set(candidates.map(r=>r.url));
 const other_leads=sorted.filter(r=>!readyUrls.has(r.url)).map(r=>{
  let category="pending",reason="unqualified";
  if(r.technical_state==="quarantined"){category="quarantine";reason=r.technical_reason||"unknown"}
  else if(r.editorial_status==="published"){category="archive";reason="published"}
  else if(r.editorial_status==="excluded"||(r.artist_key&&[...excluded].some(k=>r.artist_key===k||r.artist_key.startsWith(k+"-")))){category="archive";reason="excluded"}
  else if(r.editorial_status==="ready"){
   if(!eligible(r,today))reason="proof_review";
   else if(groups[r.activity_status].has(r.artist_key)){category="archive";reason="duplicate_artist"}
   else reason="activity_conflict";
  }else if(r.editorial_status==="qualified")reason="qualification_incomplete";
  return {category,reason,qualification_review:r.qualification_review,editorial_status:r.editorial_status,artist_name:r.artist_name,title:r.title,url:r.url,source:r.source,published:r.published,first_seen:r.first_seen,genres:Array.isArray(r.genres)?r.genres.filter(g=>typeof g==="string"):[]};
 });
 return {summary:{ready:active+heritage,active,heritage,target:TARGET,missing:{active:Math.max(0,TARGET.active-active),heritage:Math.max(0,TARGET.heritage-heritage)},alert:active<=6||heritage<=1,total:rows.length,raw_ok:rows.filter(r=>r.editorial_status==="raw"&&r.technical_state==="ok").length,quarantined:rows.filter(r=>r.technical_state==="quarantined").length,published:rows.filter(r=>r.editorial_status==="published").length},candidates,other_leads};
}
export async function readAll(db,table,column,select){
 const all=[];let cursor=null;
 for(;;){
  const params=new URLSearchParams({select,order:column+".asc",limit:"500"});
  if(cursor!==null)params.set(column,"gt."+cursor);
  const rows=await db(table+"?"+params);
  if(!Array.isArray(rows))throw Error("Invalid inventory result");
  if(!rows.length)return all;
  all.push(...rows);const last=rows.at(-1)[column];if(typeof last!=="string"||last===cursor)throw Error("Invalid inventory cursor");cursor=last;
 }
}
export async function fetchVivier(db,today=new Date().toLocaleDateString("sv-SE",{timeZone:"Europe/Paris"})){
 const [rows,artists]=await Promise.all([
  readAll(db,"ppd_vivier_leads","url","url,title,source,published,first_seen,genres,technical_state,technical_reason,editorial_status,artist_key,artist_name,activity_status,activity_date,activity_kind,activity_evidence,activity_checked_at,qualification_review"),
  readAll(db,"ppd_artists","id","id")
 ]);
 return inventory(rows,artists.map(a=>a.id),today);
}

