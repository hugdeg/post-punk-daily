// Headless connector publication gate. No network, credentials or private registry data.
import {readFileSync,appendFileSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import {resolve} from 'node:path';
import {isDeepStrictEqual} from 'node:util';
import {prepare} from './import_discovery.mjs';

export const paths=['index.html','docs/editorial-review.json','docs/photo-rights.json'];
const bands=files=>JSON.parse(files['index.html'].match(/const bands=(\[[\s\S]*?\]);/)[1]);
const fail=msg=>{throw Error(msg);};

export function verifyConnectorPublication(before,after){
  const old=bands(before), next=bands(after);
  const oldIds=new Set(old.map(a=>a.id));
  const added=next.filter(a=>!oldIds.has(a.id));
  if(!added.length)return null; // Non-publication pushes keep the existing checks.
  if(added.length!==1)fail('A publication push must add exactly one artist');
  const a=added[0];
  const r=JSON.parse(after['docs/editorial-review.json']).artists[a.id];
  const rows=JSON.parse(after['docs/photo-rights.json']).filter(p=>p.artist===a.id);
  if(!r||rows.length!==1)fail('Missing or ambiguous editorial / photo record');
  const {artist:id,url,source,credit,...photoRights}=rows[0];
  if(id!==a.id||url!==a.photo?.url||source!==a.photo?.source||credit!==a.photo?.credit)fail('Photo record mismatch');
  const payload={version:1,artist:a,review:{checkedOn:r.checkedOn,sources:r.sources,note:r.note},photoRights};
  const expected=prepare(payload,before);
  if(!expected.changed||expected.id!==a.id)fail('Expected new approved artist');
  for(const path of paths){
    // Compare the exact source, not a JSON reserialization that could hide HTML changes.
    if(expected.files[path]!==after[path])fail('Unexpected changes or partial import: '+path);
  }
  if(!isDeepStrictEqual(r,JSON.parse(expected.files['docs/editorial-review.json']).artists[a.id]))fail('Editorial snapshot mismatch');
  return a.id;
}

function main(){
  const base=process.argv[2];
  if(!/^[a-f0-9]{40}$/.test(base||'')||/^0{40}$/.test(base))fail('Valid prior Git commit required');
  const before=Object.fromEntries(paths.map(path=>[path,execFileSync('git',['show',base+':'+path],{encoding:'utf8',maxBuffer:10_000_000})]));
  const after=Object.fromEntries(paths.map(path=>[path,readFileSync(path,'utf8')]));
  const id=verifyConnectorPublication(before,after);
  if(process.env.GITHUB_OUTPUT)appendFileSync(process.env.GITHUB_OUTPUT,'artist='+ (id||'') +'\n');
  console.log(id?'PPD connector publication verified: '+id:'No new artist in this push.');
}
if(process.argv[1]&&resolve(process.argv[1])===resolve(new URL(import.meta.url).pathname)){
  try{main()}catch(e){console.error('PPD connector gate: '+e.message);process.exitCode=1;}
}
