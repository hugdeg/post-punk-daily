// Verify rights register consistency; a credit alone is not permission.
import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';
const html=readFileSync('index.html','utf8');
const bands=runInNewContext('('+html.match(/const bands=(\[[\s\S]*?\]);/)[1]+')',Object.create(null),{timeout:1000});
const photos=JSON.parse(html.match(/const photos=(\{[\s\S]*?\});const photo=/)[1]);
const rights=JSON.parse(readFileSync('docs/photo-rights.json','utf8'));
const legacy=new Set(["agatha-is-dead-berlin","bart-and-the-brats","bureau-de-change","glittering-insects","necklace-johannesburg","position-nuit","schonwald","the-sick-man-of-europe","turquoise-bruxelles","zipper-melbourne"]);
const seen=new Set();
for(const band of bands){
 const p=band.photo||photos[band.id];
 if(!p?.url||!p.source||!p.credit)throw Error('Missing source or image: '+band.id);
 const candidates=[p];
 if(p.externalFallback){
  const f=p.externalFallback;
  if(f.url===p.url||!/^https:\/\//.test(f.url)||!/^https:\/\//.test(f.source)||!f.credit||f.reuse_authorized)throw Error('Invalid external fallback: '+band.id);
  candidates.push(f);
 }
 for(const candidate of candidates){
  const p=candidate;
  for(const credit of [p.credit,p.creditEn]) {
   const normalized=String(credit||'').normalize('NFD').replace(/\p{Diacritic}/gu,'');
   if(/(?:fourni\w*|transmi\w*|envoy\w*|remis\w*|provided|supplied|submitted|sent|given|delivered)\b[^.\n]{0,80}\bpost[\s\-‐‑–—]*punk[\s\-‐‑–—]*daily\b/i.test(normalized))throw Error('Photo credit must not mention delivery to Post-Punk Daily: '+band.id);
  }
  const rows=rights.filter(x=>x.artist===band.id&&x.url===p.url&&x.source===p.source&&x.credit===p.credit);
  if(rows.length!==1)throw Error('Rights register missing or mismatched: '+band.id);
  const entry=rows[0];
  if(entry.status==='pending_existing'&&legacy.has(band.id)&&entry.reviewed_on==='2026-12-18'){
     console.warn('::warning::'+band.id+' — pending legacy authorization; external-only');
     if(p.reuse_authorized)throw Error('Unconfirmed photo must not be copied: '+band.id);
  }else if(band.id==='diagram-brothers-manchester'&&entry.status==='pending_editor_approved'&&entry.reviewed_on==='2026-12-20'&&entry.permission_evidence===null&&entry.note.includes('Décision explicite de l’éditeur')&&!p.reuse_authorized&&p.url==="https://4.bp.blogspot.com/-Hmmqg8Tf6eY/Tui-8vLWvCI/AAAAAAAAAD8/u6d5hskOXLw/s320/Simon+Fraser+Andy+Lawrence+with+computer.jpg"){
     console.warn('::warning::'+band.id+' — specific editor-approved pending authorization; external-only');
  }else if(entry.status==='pending_editor_approved'&&/^\d{4}-\d{2}-\d{2}$/.test(entry.reviewed_on)&&entry.reviewed_on>='2026-12-21'&&entry.permission_evidence===null&&entry.note.includes('Décision explicite de l’éditeur du 21/12/2026')&&!p.reuse_authorized&&/^https:\/\//.test(p.url)&&/^https:\/\//.test(p.source)){
     console.warn('::warning::'+band.id+' — standing editor-approved pending authorization; external-only, not a licence');
  }else if(entry.status!=='authorized'||typeof entry.permission_evidence!=='string'||!entry.permission_evidence.trim()){
     throw Error('New photo requires documented permission: '+band.id);
  }
 }
 seen.add(band.id);
}
console.log('Photo rights register checked: '+seen.size+' artist(s).');
