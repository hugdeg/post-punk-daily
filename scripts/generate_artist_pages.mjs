// Generate crawler-readable individual pages from the post-deployment site source.
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { createHash } from 'node:crypto';
import { runInNewContext } from 'node:vm';
const root = 'public', base = 'https://post-punk-daily.deghorain.com/';
const html = readFileSync(join(root, 'index.html'), 'utf8');
const readLiteral = (pattern, name) => {
  const match = html.match(pattern);
  if (!match) throw new Error('Missing '+name);
  return runInNewContext('('+match[1]+')', Object.create(null), {timeout: 1000});
};
const bands = readLiteral(/const bands=(\[[\s\S]*?\]);/, 'bands');
const countryCodes = readLiteral(/const countryCodes=(\{[^\n]*\});/, 'countryCodes');
const flagEmoji=country=>{const code=countryCodes[country];return typeof code==="string"&&/^[A-Z]{2}$/.test(code)?String.fromCodePoint(...Array.from(code,c=>127397+c.charCodeAt(0))):""};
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
const messages=readLiteral(/const whatsappMessages\s*=\s*(\{[\s\S]*?\});/,'whatsappMessages');
const verified=readLiteral(/const verifiedSocials=(\{[\s\S]*?\});/,'verifiedSocials');
const clean=v=>String(v||'').replace(/\*/g,'').trim();
const body=b=>String(b.whatsappMessage||messages[b.id]||('*'+b.name+'*\n\n'+b.desc)).replace(/(?:\n[ \t]*(?:🎧|🎵[ \t]*À écouter[ \t]*:?)?[ \t]*)*https:\/\/[^\s]+[ \t]*$/u,'').trimEnd();
const urlFor=b=>base+'artistes/'+b.id+'/';
const photoFor=b=>b.photo||photos[b.id];
function https(v){if(!v)return '';try{let u=new URL(v,base);return u.protocol==='https:'&&!u.username&&!u.password?u.href:''}catch{return ''}}
const imageFor=b=>https(photoFor(b)?.url);
const visitorCredit=b=>{const nick=typeof b.suggestedBy==='string'?b.suggestedBy.trim():'';return nick.length>=2&&nick.length<=32&&/^[\p{L}\p{N}][\p{L}\p{N} _-]*$/u.test(nick)&&/\p{L}/u.test(nick)?'Proposé par : '+nick:''};
const origin=b=>[b.city,b.country].filter(Boolean).join(', ');
const genres=b=>Array.isArray(b.genres)?b.genres:[];
const description=b=>{
  const t=[b.name,genres(b).join(', '),origin(b)].filter(Boolean).join(' — ')+'. '+clean(b.desc||body(b)).replace(/\s+/g,' ');
  return t.length<=170?t:t.slice(0,167).replace(/\s+\S*$/,'')+'…';
};
function tags(title,desc,url,image,alt,type='website'){
  return [
    '<link rel="canonical" href="'+esc(url)+'">',
    '<meta name="description" content="'+esc(desc)+'">',
    ...Object.entries({'og:type':type,'og:site_name':'Post-Punk Daily','og:title':title,'og:description':desc,'og:url':url,'og:locale':'fr_FR',...(image?{'og:image':image,'og:image:secure_url':image,'og:image:alt':alt}:{})}).map(([k,v])=>'<meta property="'+esc(k)+'" content="'+esc(v)+'">'),
    ...Object.entries({'twitter:card':image?'summary_large_image':'summary','twitter:title':title,'twitter:description':desc,...(image?{'twitter:image':image,'twitter:image:alt':alt}:{})}).map(([k,v])=>'<meta name="'+esc(k)+'" content="'+esc(v)+'">')
  ].join('\n');
}
function jsonld(graph){return '<script type="application/ld+json">'+JSON.stringify({'@context':'https://schema.org','@graph':graph}).replace(/</g,'\\u003c')+'</script>'}
function staticCard(b,individual){
  const photo=photoFor(b),image=imageFor(b),name=esc(b.name);
  const title=individual?name:'<a class="artist-title-link" href="'+esc(urlFor(b))+'">'+name+'</a>';
  const content=(body(b)+(visitorCredit(b)?'\n\n'+visitorCredit(b):'')).split(/\*([^*\n]+)\*/g).map((v,i)=>i%2?'<strong>'+esc(v)+'</strong>':esc(v)).join('');
  const pic=image?'<div class="cover has-photo"><img class="artist-photo" src="'+esc(image)+'" alt="'+esc((photo.kind==='album'?'Pochette officielle : ':'Photo de presse : ')+b.name)+'" loading="eager" decoding="async" referrerpolicy="no-referrer"></div>':'<div class="cover">'+name+'</div>';
  const credit=photo?.credit&&https(photo.source)?'<a class="photo-credit" href="'+esc(https(photo.source))+'" target="_blank" rel="noopener noreferrer">'+esc(photo.credit)+'</a>':'';
  return '<article id="'+esc(b.id)+'" aria-labelledby="title-'+esc(b.id)+'">'+pic+credit+'<section><div class="eyebrow muted">'+esc(String(b.date).split('-').reverse().join('/'))+'</div><h3 id="title-'+esc(b.id)+'">'+title+'</h3><div class="tags">'+esc(genres(b).join(' / '))+'</div><p class="muted">'+(flagEmoji(b.country)?'<span class="country-flag" aria-hidden="true">'+flagEmoji(b.country)+'</span>':'')+esc([b.city,b.country].filter(Boolean).join(' · '))+'</p><p class="editorial" style="white-space:pre-wrap">'+content+'</p></section></article>';
}
const website={'@type':'WebSite','@id':base+'#website',url:base,name:'Post-Punk Daily',inLanguage:'fr'};
function group(b){
  const profiles=Object.entries({...b.socials,...verified[b.id]}).filter(([k,v])=>{
    if(!https(v))return false;
    const path=new URL(v).pathname;
    if(k==='bc')return path==='/';
    if(['spotify','apple','deezer'].includes(k))return path.includes('/artist/');
    if(k==='qobuz')return path.includes('/interpreter/');
    if(k==='yt')return /^\/(?:@[^/]+|channel\/[^/]+)\/?$/.test(path);
    return ['web','ig','fb','x','sc','tt','bsky'].includes(k)&&!/(?:\/track\/|\/album\/|\/posts\/|\/reel\/)/.test(path);
  }).map(([k,v])=>https(v));
  return {'@type':'MusicGroup','@id':urlFor(b)+'#artist',name:b.name,genre:genres(b),...(origin(b)?{location:{'@type':'Place',name:origin(b)}}:{}),...(profiles.length?{sameAs:[...new Set(profiles)]}:{}),...(imageFor(b)?{image:imageFor(b)}:{})};
}
const feed=name=>JSON.parse(readFileSync(join(root,'data',name+'.json'),'utf8'));
const albums=feed('albums'),concerts=feed('concerts');
const performer=name=>{const b=bands.find(b=>b.name.toLowerCase()===String(name).toLowerCase());return b?{'@id':urlFor(b)+'#artist'}:{'@type':'MusicGroup',name}};
const albumData=rows=>rows.filter(r=>r.artist&&r.title&&https(r.url)&&/^\d{4}-\d{2}-\d{2}$/.test(r.date)).map(r=>({'@type':'MusicAlbum',name:r.title,byArtist:performer(r.artist),datePublished:r.date,url:https(r.url),description:r.description||''}));
const concertData=rows=>rows.filter(r=>r.artist&&r.title&&r.venue&&r.city&&https(r.url)&&/^\d{4}-\d{2}-\d{2}$/.test(r.date)).map(r=>({'@type':'MusicEvent',name:r.title,startDate:r.date,performer:performer(r.artist),location:{'@type':'Place',name:r.venue,address:{'@type':'PostalAddress',addressLocality:r.city,addressCountry:'FR'}},url:https(r.url),description:r.description||''}));
const seen=new Set(),sorted=[...bands].sort((a,b)=>b.date.localeCompare(a.date));
for(const b of sorted){
  if(!/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(b.id)||seen.has(b.id))throw Error('Invalid/duplicate artist ID: '+b.id);
  if(!b.name||!body(b).trim())throw Error('Missing editorial content: '+b.id);
  seen.add(b.id);
}
function inject(title,meta,cards){
  const page=html.replace('<title>Post-Punk Daily</title>',()=>'<title>'+esc(title)+'</title>\n'+meta).replace('<div id="cards"></div>',()=>'<div id="cards">'+cards+'</div>');
  if(!page.includes('rel="canonical"')||!page.includes('<article'))throw Error('SEO injection failed');
  return page;
}
for(const b of sorted){
  const url=urlFor(b),image=imageFor(b),photo=photoFor(b);
  if(!image)console.warn('::warning::Aperçu sans image vérifiée : '+b.id);
  const title=[b.name,genres(b)[0],origin(b)].filter(Boolean).join(' · ')+' — Post-Punk Daily';
  const desc=description(b),alt=(photo?.kind==='album'?'Pochette officielle : ':'Photo : ')+b.name;
  const artist=group(b),article={'@type':'BlogPosting','@id':url+'#discovery',headline:title,description:desc,articleBody:clean(body(b)),inLanguage:'fr',mainEntityOfPage:url,about:{'@id':artist['@id']},publisher:{'@type':'Organization',name:'Post-Punk Daily'},...(image?{image}:{}),...(https(b.source)?{citation:https(b.source)}:{})};
  const match=r=>String(r.artist).toLowerCase()===b.name.toLowerCase();
  const graph=[website,{'@type':'WebPage','@id':url,url,name:title,isPartOf:{'@id':website['@id']},mainEntity:{'@id':article['@id']}},article,artist,...albumData(albums.filter(match)),...concertData(concerts.filter(match))];
  const meta='<base href="../../">\n'+tags(title,desc,url,image,alt,'article')+'\n'+jsonld(graph);
  const page=inject(title,meta,staticCard(b,true)).replace('<body>','<body data-artist="'+esc(b.id)+'">').replace('<div class="journal-intro">','<a class="action artist-return" href="./">← Toutes les découvertes</a><div class="journal-intro">');
  if(!page.includes('data-artist="'+b.id+'"'))throw Error('Invalid artist page: '+b.id);
  const dir=join(root,'artistes',b.id);mkdirSync(dir,{recursive:true});
  writeFileSync(join(dir,'index.html'),protect(page));
  console.log(b.id+' '+(image?'image configured':'no verified image')+' '+url);
}
const homeTitle='Post-Punk Daily — Découvertes post-punk, punk et new wave';
const homeDesc='Journal musical indépendant : découvrez chaque jour un groupe post-punk, punk, new wave, cold wave ou garage du monde entier. Écoutez et partagez.';
const first=sorted.find(b=>imageFor(b)),homeImage=first?imageFor(first):'';
const homeGraph=[website,{'@type':'CollectionPage','@id':base,url:base,name:homeTitle,description:homeDesc,isPartOf:{'@id':website['@id']},mainEntity:{'@type':'ItemList',name:'Le journal des découvertes',itemListElement:sorted.map((b,i)=>({'@type':'ListItem',position:i+1,url:urlFor(b),name:b.name}))}},...albumData(albums),...concertData(concerts)];
const homeMeta=tags(homeTitle,homeDesc,base,homeImage,first?'Dernière découverte : '+first.name:'')+'\n'+jsonld(homeGraph);
writeFileSync(join(root,'index.html'),protect(inject(homeTitle,homeMeta,sorted.map(b=>staticCard(b,false)).join('\n'))));
const privacyUrl=base+'confidentialite/';
const privacyPath=join(root,'confidentialite','index.html');
const privacy=readFileSync(privacyPath,'utf8');
writeFileSync(privacyPath,privacy.replace('</title>','</title><link rel="canonical" href="'+privacyUrl+'"><meta name="description" content="Politique de confidentialité, données personnelles et droits photographiques de Post-Punk Daily.">'));
const sourcesUrl=base+'sources/';
const sourcesPath=join(root,'sources','index.html');
const sources=readFileSync(sourcesPath,'utf8');
writeFileSync(sourcesPath,sources.replace('</title>','</title><link rel="canonical" href="'+sourcesUrl+'"><meta name="description" content="Sources musicales, labels, médias et utilisation de l’intelligence artificielle par Post-Punk Daily.">'));
const urls=[base,...sorted.map(urlFor),privacyUrl,sourcesUrl];
// Do not invent modification dates.
writeFileSync(join(root,'sitemap.xml'),'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+urls.map(u=>'  <url><loc>'+esc(u)+'</loc></url>').join('\n')+'\n</urlset>\n');
writeFileSync(join(root,'data','artists.json'),JSON.stringify([...seen],null,2)+'\n');
writeFileSync(join(root,'data','artists-meta.json'),JSON.stringify(bands.map(b=>({id:b.id,name:b.name,genres:genres(b),country:b.country||''})),null,2)+'\n');
console.log('Generated '+seen.size+' artist pages, static content, sitemap and CSP.');
