// Generate crawler-readable individual pages from the post-deployment site source.
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { runInNewContext } from 'node:vm';
const root = 'public', base = 'https://hugdeg.github.io/post-punk-daily/';
const html = readFileSync(join(root, 'index.html'), 'utf8');
const readLiteral = (pattern, name) => {
  const match = html.match(pattern);
  if (!match) throw new Error('Missing '+name);
  return runInNewContext('('+match[1]+')', Object.create(null), {timeout: 1000});
};
const bands = readLiteral(/const bands=(\[[\s\S]*?\]);/, 'bands');
const photos = readLiteral(/const photos=(\{[\s\S]*?\});const photo=/, 'photos');
const esc = value => String(value).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c]);
const seen = new Set();
for (const b of bands) {
  if (!/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(b.id) || seen.has(b.id)) throw new Error('Invalid/duplicate artist ID: '+b.id);
  seen.add(b.id);
  const title = b.name+' — Post-Punk Daily';
  const description = String(b.desc||'').replace(/\*/g,'').trim().slice(0,220);
  const url = new URL('artistes/'+b.id+'/',base).href;
  const photo = b.photo || photos[b.id];
  let image = '';
  if (photo?.url) {
    const candidate = new URL(photo.url,base);
    if(candidate.protocol === 'https:') image = candidate.href;
  }
  if (!image) console.warn('::warning::Aperçu sans image vérifiée : '+b.id);
  const meta = [
    '<base href="../../">',
    '<link rel="canonical" href="'+esc(url)+'">',
    '<meta name="description" content="'+esc(description)+'">',
    ...Object.entries({'og:type':'website','og:site_name':'Post-Punk Daily','og:title':title,'og:description':description,'og:url':url,'og:locale':'fr_FR',...(image?{'og:image':image,'og:image:alt':(photo.kind==='album'?'Pochette officielle : ':'Photo : ')+b.name}:{})}).map(([k,v])=>'<meta property="'+esc(k)+'" content="'+esc(v)+'">'),
    '<meta name="twitter:card" content="'+(image?'summary_large_image':'summary')+'">'
  ].join('\n');
  const page = html.replace('<title>Post-Punk Daily</title>','<title>'+esc(title)+'</title>\n'+meta)
    .replace('<body>','<body data-artist="'+esc(b.id)+'">')
    .replace('<div class="eyebrow accent" id="count"','<a class="action artist-return" href="./">← Toutes les découvertes</a><div class="eyebrow accent" id="count"');
  if (page===html || !page.includes('data-artist="'+b.id+'"') || !page.includes('og:url')) throw new Error('Invalid artist page: '+b.id);
  const dir = join(root,'artistes',b.id);
  mkdirSync(dir,{recursive:true});
  writeFileSync(join(dir,'index.html'),page);
  console.log(b.id+' '+(image?'image configured':'no verified image')+' '+url);
}
console.log('Generated '+seen.size+' artist pages.');

writeFileSync(join(root,"data","artists.json"),JSON.stringify([...seen],null,2)+"\n");

writeFileSync(join(root,"data","artists-meta.json"),JSON.stringify(bands.map(b=>({id:b.id,name:b.name,genres:Array.isArray(b.genres)?b.genres:[],country:b.country||""})),null,2)+"\n");
