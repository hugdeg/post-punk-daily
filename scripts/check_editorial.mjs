// Fail-closed editorial record validation. No external probes, no writes to the site.
import { readFileSync, mkdirSync, writeFileSync, appendFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';
import assert from 'node:assert/strict';
const read=p=>JSON.parse(readFileSync(p,'utf8'));
const literal=(html,re,label)=>{
 const m=html.match(re);if(!m)throw Error('Missing '+label);
 return JSON.parse(JSON.stringify(runInNewContext('('+m[1]+')',Object.create(null),{timeout:1000})));
};
const fields=['name','date','city','country','genres','desc','whatsappMessage','source','bandcamp','youtubeId','albumUrl','infoUrl'];
const feedFields=['artist','title','date','city','venue','url','source','description','status'];
const snapshot=(b,keys)=>Object.fromEntries(keys.map(k=>[k,b[k]??null]));
const sorted=v=>Array.isArray(v)?v.map(sorted):v&&typeof v==='object'?Object.fromEntries(Object.keys(v).sort().map(k=>[k,sorted(v[k])])):v;
const equal=(x,y)=>JSON.stringify(sorted(x))===JSON.stringify(sorted(y));
const dateOK=v=>typeof v==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(v)&&Number.isFinite(Date.parse(v))&&new Date(v).toISOString().slice(0,10)===v;
const goodText=v=>typeof v==='string'&&v.trim().length>0;
const norm=v=>String(v||'').normalize('NFKD').replace(/\p{M}/gu,'').toLowerCase().replace(/&/g,' and ').replace(/[^\p{L}\p{N}]+/gu,' ').trim();
const urlOK=v=>{try{let u=new URL(v);return u.protocol==='https:'&&!!u.hostname&&!u.username&&!u.password&&!u.hash}catch{return false}};
const directBandcamp=v=>urlOK(v)&&/^https:\/\/[a-z0-9-]+\.bandcamp\.com\/(track|album)\/[^/?#]+(?:\?.*)?$/.test(v);
function validate(bands,registry,albums,concerts){
 const errors=[],warnings=[],count={artists:bands.length,albums:albums.length,concerts:concerts.length};
 const req=(test,who,msg)=>{if(!test)errors.push(who+': '+msg)};
 function verification(who,entry,expected,source,listen){
   req(entry&&typeof entry==='object',who,'missing verification record');
   if(!entry)return;
   req(dateOK(entry.checkedOn),who,'invalid verification date');
   req(equal(entry.reviewed,expected),who,'review snapshot differs from published content — recheck then update');
   const sources=Array.isArray(entry.sources)?entry.sources:[];
   req(sources.length>=1&&sources.some(s=>s.type==='primary'),who,'at least one primary source required');
   req(sources.every(s=>['primary','secondary'].includes(s.type)&&urlOK(s.url)&&goodText(s.supports)),who,'invalid evidence URL/type/support');
   req(new Set(sources.map(s=>s.url)).size===sources.length,who,'duplicate evidence URL');
   req(sources.some(s=>s.url===source),who,'displayed source missing from verification');
   if(listen)req(sources.some(s=>s.url===listen&&s.type==='primary'),who,'listening URL not documented by primary evidence');
   req(goodText(entry.note),who,'missing qualification/verification note');
   if(!sources.some(s=>s.type==='secondary'))warnings.push(who+': primary source(s) only; independent corroboration not recorded');
 }
 const ids=new Set(),geoNames=new Set(),media=new Set(),texts=new Set();
 req(registry?.version===1&&registry.artists&&typeof registry.artists==='object','registry','invalid format');
 for(const b of bands){
   const who=b.id||b.name||'artist';
   if(b.suggestedBy!==undefined)req(typeof b.suggestedBy==='string'&&b.suggestedBy.length>=2&&b.suggestedBy.length<=32&&/^[\p{L}\p{N}][\p{L}\p{N} _-]*$/u.test(b.suggestedBy)&&/\p{L}/u.test(b.suggestedBy),who,'invalid visitor nickname');
   req(typeof b.id==='string'&&/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(b.id)&&!ids.has(b.id),who,'invalid/duplicate artist ID');ids.add(b.id);
   req(goodText(b.name)&&goodText(b.city)&&goodText(b.country),who,'name, city and country required (unknown must be explicit, not guessed)');
   const key=[b.name,b.city,b.country].map(norm).join('|');req(!geoNames.has(key),who,'duplicate normalized identity');geoNames.add(key);
   req(dateOK(b.date),who,'invalid validation date');
   req(Array.isArray(b.genres)&&b.genres.length>0&&b.genres.every(goodText)&&new Set(b.genres.map(norm)).size===b.genres.length,who,'invalid/duplicate genres');
   req(goodText(b.desc)&&goodText(b.whatsappMessage),who,'missing original editorial / WhatsApp text');
   req(b.whatsappMessage?.includes('*'+b.name+'*'),who,'WhatsApp artist name must be bold with native asterisks');
   const link=b.whatsappMessage?.match(/https:\/\/[^\s]+\s*$/)?.[0]?.trim();
   const bc=directBandcamp(b.bandcamp)?b.bandcamp:null,yt=/^[\w-]{11}$/.test(b.youtubeId||'')?'https://www.youtube.com/watch?v='+b.youtubeId:null;
   req(!!bc||!!yt,who,'missing direct Bandcamp track/album or YouTube video');
   req(link===bc||link===yt,who,'WhatsApp link must match direct listening URL');
   req(urlOK(b.source),who,'invalid/missing public source');
   if(bc||yt){const key=bc||yt;req(!media.has(key),who,'duplicate listening link across artists');media.add(key)}
   const content=norm(String(b.whatsappMessage||'').replace(/https:\/\/\S+/g,''));
   req(!texts.has(content),who,'exact duplicate editorial text');texts.add(content);
   if(/\b(?:aujourd['’]hui|hier|demain|ce vendredi|du jour)\b/i.test(b.whatsappMessage||''))warnings.push(who+': potentially relative time wording; verify archive readability');
   verification(who,registry?.artists?.[b.id],snapshot(b,fields),b.source,link);
 }
 for(const id of Object.keys(registry?.artists||{}))req(ids.has(id),id,'orphan artist review');
 for(const [kind,rows] of [['album',albums],['concert',concerts]]){
   const keys=new Set();
   for(const r of rows){
      const who=kind+' '+r.artist+' / '+r.title;
      req(goodText(r.artist)&&goodText(r.title)&&goodText(r.description)&&dateOK(r.date),who,'missing event data or invalid date');
      req(urlOK(r.url)&&urlOK(r.source),who,'invalid official URL or source');
      if(kind==='concert')req(goodText(r.city)&&goodText(r.venue),who,'missing city or venue');
      const key=(kind==='album'?[r.artist,r.title,r.date]:[r.artist,r.date,r.city,r.venue]).map(norm).join('|');
      req(!keys.has(key),who,'duplicate event');keys.add(key);
      verification(who,r.verification,snapshot(r,feedFields),r.source,kind==='album'?r.url:null);
   }
 }
 // Editorial variety is monitored, not a blocking quota.
 const recent=[...bands].sort((a,b)=>b.date.localeCompare(a.date)).slice(0,7);
 if(recent.length>=5&&new Set(recent.map(b=>norm(b.country))).size<3)warnings.push('Recent discoveries: fewer than three countries (review diversity, no artificial quota)');
 const openers=new Map();
 for(const b of recent){const opener=norm(String(b.whatsappMessage||'').replace(/^.*?\n\n(?=\S)/,'').split(/\s+/).slice(0,4).join(' '));if(opener){if(openers.has(opener))warnings.push('Repeated opening: '+openers.get(opener)+' / '+b.name);else openers.set(opener,b.name)}}
 return {count,errors,warnings};
}
const html=readFileSync('index.html','utf8');
const bands=literal(html,/const bands=(\[[\s\S]*?\]);/,'bands');
const registry=read('docs/editorial-review.json'),albums=read('data/albums.json'),concerts=read('data/concerts.json');
const report=validate(bands,registry,albums,concerts);
for(const w of report.warnings)console.log('PPD_EDITORIAL_WARNING',w);
for(const e of report.errors)console.error('PPD_EDITORIAL_FAIL',e);
console.log('PPD_EDITORIAL_SUMMARY',JSON.stringify({ ...report.count,errors:report.errors.length,warnings:report.warnings.length }));
mkdirSync('monitoring',{recursive:true});writeFileSync('monitoring/editorial.json',JSON.stringify(report,null,2)+'\n');
if(process.env.GITHUB_STEP_SUMMARY)appendFileSync(process.env.GITHUB_STEP_SUMMARY,'\n## Qualité éditoriale\n'+JSON.stringify(report.count)+' — '+report.errors.length+' erreur(s), '+report.warnings.length+' point(s) de vigilance.\n'+report.errors.concat(report.warnings).map(x=>'- '+x).join('\n')+'\n');
if(report.errors.length)process.exit(1);
// Demonstrate that meaningful changes and duplicates cannot silently bypass the gate.
if(bands.length){
 let altered=structuredClone(bands);altered[0].desc+=' (modifié sans revue)';assert(validate(altered,registry,albums,concerts).errors.some(x=>x.includes('snapshot')));
 altered=structuredClone(bands);altered.push({...altered[0],id:altered[0].id+'-duplicate'});assert(validate(altered,registry,albums,concerts).errors.some(x=>x.includes('duplicate normalized identity')));
 let missing=structuredClone(registry);delete missing.artists[bands[0].id];assert(validate(bands,missing,albums,concerts).errors.some(x=>x.includes('missing verification')));
 let noPrimary=structuredClone(registry);noPrimary.artists[bands[0].id].sources=noPrimary.artists[bands[0].id].sources.map(s=>({...s,type:'secondary'}));assert(validate(bands,noPrimary,albums,concerts).errors.some(x=>x.includes('primary source required')));
}
if(albums.length)assert(validate(bands,registry,[...albums,albums[0]],concerts).errors.some(x=>x.includes('duplicate event')));
if(concerts.length)assert(validate(bands,registry,albums,[...concerts,concerts[0]]).errors.some(x=>x.includes('duplicate event')));
console.log('PPD_EDITORIAL negative tests passed');
