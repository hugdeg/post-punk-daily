import {readFileSync,writeFileSync} from "node:fs";
import {execFileSync} from "node:child_process";
import {pathToFileURL} from "node:url";
const path="docs/photo-rights.json";
const states=["unconfirmed","requested","authorized"], channels=["","email","Messenger","Bandcamp","Instagram","Facebook","Autre"];
const validId=x=>typeof x==="string"&&x.length<=100&&/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(x);
const safeURL=x=>{try{const u=new URL(x);return u.protocol==="https:"&&!u.username&&!u.password?u.href:null}catch{return null}};
const parisDate=()=>new Intl.DateTimeFormat("sv-SE",{timeZone:"Europe/Paris",year:"numeric",month:"2-digit",day:"2-digit"}).format(new Date());
const stateOf=r=>r.status==="authorized"&&r.permission_evidence?"authorized":r.request?.state==="sent"?"requested":"unconfirmed";
function select(rows,artist,url){const match=rows.filter(r=>r.artist===artist&&safeURL(r.url)===url);if(match.length!==1)throw Error("Exact photo record missing or ambiguous");return match[0]}
export function updateRights(current,original,input,today){
 const {artist,url,state,channel}=input;
 if(!validId(artist)||typeof url!=="string"||url.length>2500||safeURL(url)!==url||!states.includes(state)||!channels.includes(channel)||!/^\d{4}-\d{2}-\d{2}$/.test(today))throw Error("Invalid input");
 const entry=select(current,artist,url),prior=select(original,artist,url);
 if(JSON.stringify(entry)!==JSON.stringify(prior))throw Error("Record changed since opening admin; refresh and retry");
 const previous=stateOf(entry);
 if(previous===state&&(entry.request?.channel||"")===(channel||""))return current;
 if(previous==="authorized"&&entry.url.startsWith("https://post-punk-daily.deghorain.com/data/artist-photos/")&&state!=="authorized")throw Error("Replace the hosted image before correcting its authorization");
 const history=entry.request||{};
 const request={...history};
 if(channel)request.channel=channel;else delete request.channel;
 if(state==="authorized"){
  if(previous!=="authorized"){
   entry.status="authorized";entry.reviewed_on=today;entry.permission_evidence=today+" : l’éditeur confirme via l’administration Post-Punk Daily l’accord d’utilisation de ce visuel exact. Déclaration de l’éditeur ; preuve originale non transmise.";
   entry.local_hosting=true;request.granted_reported_on=today;
  }
  request.state="granted";
 }else{
  if(previous==="authorized"){
   entry.status="pending_editor_approved";entry.reviewed_on=today;entry.permission_evidence=null;entry.local_hosting=false;
   entry.note=(entry.note||"")+" Décision explicite de l’éditeur du 21/12/2026 : affichage distant uniquement, sans licence présumée.";
  }
  delete request.granted_reported_on;
  if(state==="requested"){request.state="sent";if(previous!=="requested"||!request.reported_on)request.reported_on=today}
  else {request.state="not_sent";delete request.reported_on}
 }
 entry.request=request;
 entry.note=(entry.note||"")+" "+today+" : suivi mis à jour par l’éditeur via l’administration ("+previous+" → "+state+(channel?", canal "+channel:"") +").";
 return current;
}
function main(){
 const revision=process.env.RIGHTS_REVISION||"";
 if(!/^[a-f0-9]{40}$/.test(revision))throw Error("Invalid revision");
 const original=JSON.parse(execFileSync("git",["show",revision+":"+path],{encoding:"utf8",maxBuffer:2_000_000}));
 const current=JSON.parse(readFileSync(path,"utf8"));
 updateRights(current,original,{artist:process.env.RIGHTS_ARTIST,url:process.env.RIGHTS_URL,state:process.env.RIGHTS_STATE,channel:process.env.RIGHTS_CHANNEL||""},parisDate());
 writeFileSync(path,JSON.stringify(current,null,2)+"\n","utf8");
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href)main();
