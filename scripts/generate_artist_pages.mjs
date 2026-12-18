// Generate crawler-readable individual pages from the post-deployment site source.
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { createHash } from 'node:crypto';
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
// GitHub Pages does not support repository-defined response security headers.
// A CSP meta element protects the served HTML; it must precede all script and style loads.
// Hash the exact inline JS in each generated page, including editorial updates.
function protect(page){
  const hashes=[...page.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script\s*>/gi)]
    .filter(m=>! /\bsrc\s*=/i.test(m[1]))
    .map(m=>"'sha256-"+createHash("sha256").update(m[2].replace(/\r\n?/g,"\n"),"utf8").digest("base64")+"'");
  if(!hashes.length)throw Error("Missing journal inline script for CSP");
  if(/http-equiv=["']Content-Security-Policy/i.test(page))throw Error("Unexpected duplicate CSP");
  const policy=["default-src 'none'","script-src 'self' "+hashes.join(" "),"style-src 'self' 'unsafe-inline'","img-src 'self' https: data:","connect-src 'self' https://gyyhspebogiqwberxnid.supabase.co","frame-src https://bandcamp.com https://*.bandcamp.com https://www.youtube.com https://www.youtube-nocookie.com","font-src 'self'","object-src 'none'","base-uri 'self'","form-action 'none'","manifest-src 'self'"].join("; ");
  const tag='<meta http-equiv="Content-Security-Policy" content="'+policy+'">';
  const result=page.replace(/(<meta charset=["']utf-8["']\s*\/?>)/i,'$1'+tag);
  if(result===page)throw Error("CSP injection failed");
  return result;
}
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
    .replace('<div class="journal-intro">','<a class="action artist-return" href="./">← Toutes les découvertes</a><div class="journal-intro">');
  if (page===html || !page.includes('data-artist="'+b.id+'"') || !page.includes('og:url')) throw new Error('Invalid artist page: '+b.id);
  const dir = join(root,'artistes',b.id);
  mkdirSync(dir,{recursive:true});
  writeFileSync(join(dir,'index.html'),protect(page));
  console.log(b.id+' '+(image?'image configured':'no verified image')+' '+url);
}
writeFileSync(join(root,'index.html'),protect(html));
console.log('Generated '+seen.size+' artist pages with CSP.');

writeFileSync(join(root,"data","artists.json"),JSON.stringify([...seen],null,2)+"\n");

writeFileSync(join(root,"data","artists-meta.json"),JSON.stringify(bands.map(b=>({id:b.id,name:b.name,genres:Array.isArray(b.genres)?b.genres:[],country:b.country||""})),null,2)+"\n");
