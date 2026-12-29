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
const urlFor=(b,lang='fr')=>base+(lang==='en'?'en/':'')+'artistes/'+b.id+'/';
const english=b=>Boolean(b.descEn?.trim()||b.whatsappMessageEn?.trim());
const localeName=new Intl.DisplayNames(['en'],{type:'region'});
const enCity={Londres:'London',Bruxelles:'Brussels',Ravenne:'Ravenna'};
const enGenre={ 'Rock alternatif':'Alternative rock', 'Punk rock français':'French punk rock', 'Punk expérimental':'Experimental punk' };
const country=(b,lang)=>lang==='en'&&countryCodes[b.country]?localeName.of(countryCodes[b.country]):b.country;
const city=(b,lang)=>lang==='en'?(enCity[b.city]||b.city):b.city;
const localBody=(b,lang)=>lang==='en'?String(b.whatsappMessageEn||b.descEn||body(b)).replace(/(?:\n[ \t]*(?:🎧|🎵[ \t]*(?:À écouter|Listen)[ \t]*:?)?[ \t]*)*https:\/\/[^\s]+[ \t]*$/u,'').trimEnd():body(b);
const photoFor=b=>b.photo||photos[b.id];
function https(v){if(!v)return '';try{let u=new URL(v,base);return u.protocol==='https:'&&!u.username&&!u.password?u.href:''}catch{return ''}}
const imageFor=b=>https(photoFor(b)?.url);
const previews=JSON.parse(readFileSync(join(root,'data','whatsapp-previews.json'),'utf8'));
const previewFor=b=>{const p=previews[b.id];if(!p||!https(p.url)||!p.type||!p.width||!p.height||!/^\w{64}$/.test(p.sha256))throw Error('Missing WhatsApp preview: '+b.id);return p};
const previewVersions=Object.fromEntries(bands.map(b=>[b.id,previewFor(b).sha256.slice(0,12)]));
const visitorCredit=b=>{const nick=typeof b.suggestedBy==='string'?b.suggestedBy.trim():'';return nick.length>=2&&nick.length<=32&&/^[\p{L}\p{N}][\p{L}\p{N} _-]*$/u.test(nick)&&/\p{L}/u.test(nick)?'Proposé par : '+nick:''};
const origin=(b,lang='fr')=>[city(b,lang),country(b,lang)].filter(Boolean).join(', ');
const genres=(b,lang='fr')=>Array.isArray(b.genres)?b.genres.map(g=>lang==='en'?(enGenre[g]||g):g):[];
const description=(b,lang='fr')=>{
  const t=[b.name,genres(b,lang).join(', '),origin(b,lang)].filter(Boolean).join(' — ')+'. '+clean(lang==='en'?(b.descEn||localBody(b,lang)):(b.desc||body(b))).replace(/\s+/g,' ');
  return t.length<=170?t:t.slice(0,167).replace(/\s+\S*$/,'')+'…';
};
function tags(title,desc,url,image,alt,type='website',lang='fr',alternates=null,preview=null){
  return [
    '<link rel="canonical" href="'+esc(url)+'">',
    ...(alternates?Object.entries(alternates).map(([l,u])=>'<link rel="alternate" hreflang="'+esc(l)+'" href="'+esc(u)+'">'):[]),
    '<meta name="description" content="'+esc(desc)+'">',
    ...Object.entries({'og:type':type,'og:site_name':'Post-Punk Daily','og:title':title,'og:description':desc,'og:url':url,'og:locale':lang==='en'?'en_GB':'fr_FR',...(image?{'og:image':image,'og:image:secure_url':image,'og:image:alt':alt,...(preview?{'og:image:type':preview.type,'og:image:width':preview.width,'og:image:height':preview.height}:{})}:{})}).map(([k,v])=>'<meta property="'+esc(k)+'" content="'+esc(v)+'">'),
    ...Object.entries({'twitter:card':image?'summary_large_image':'summary','twitter:title':title,'twitter:description':desc,...(image?{'twitter:image':image,'twitter:image:alt':alt}:{})}).map(([k,v])=>'<meta name="'+esc(k)+'" content="'+esc(v)+'">')
  ].join('\n');
}
function jsonld(graph){return '<script type="application/ld+json">'+JSON.stringify({'@context':'https://schema.org','@graph':graph}).replace(/</g,'\\u003c')+'</script>'}
function staticCard(b,individual,lang='fr'){
  const photo=photoFor(b),image=imageFor(b),name=esc(b.name);
  const title=individual?name:'<a class="artist-title-link" href="'+esc(urlFor(b,lang==='en'&&english(b)?'en':'fr'))+'">'+name+'</a>';
  const creditText=visitorCredit(b).replace(/^Proposé par : /,lang==='en'?'Suggested by: ':'Proposé par : ');
  const content=((lang==='en'&&!english(b)?'French original — translation coming\n':'')+localBody(b,lang)+(creditText?'\n\n'+creditText:'')).split(/\*([^*\n]+)\*/g).map((v,i)=>i%2?'<strong>'+esc(v)+'</strong>':esc(v)).join('');
  const pic=image?'<div class="cover has-photo"><img class="artist-photo" src="'+esc(image)+'" alt="'+esc((lang==='en'?(photo.kind==='album'?'Official cover art: ':'Press photo: '):(photo.kind==='album'?'Pochette officielle : ':'Photo de presse : '))+b.name)+'" loading="eager" decoding="async" referrerpolicy="no-referrer"></div>':'<div class="cover">'+name+'</div>';
  const credit=photo?.credit&&https(photo.source)?'<a class="photo-credit" href="'+esc(https(photo.source))+'" target="_blank" rel="noopener noreferrer">'+esc(photo.credit)+'</a>':'';
  return '<article id="'+esc(b.id)+'" aria-labelledby="title-'+esc(b.id)+'">'+pic+credit+'<section><div class="eyebrow muted">'+esc(String(b.date).split('-').reverse().join('/'))+'</div><h3 id="title-'+esc(b.id)+'">'+title+'</h3><div class="tags">'+esc(genres(b,lang).join(' / '))+'</div><p class="muted">'+(flagEmoji(b.country)?'<span class="country-flag" aria-hidden="true">'+flagEmoji(b.country)+'</span>':'')+esc([city(b,lang),country(b,lang)].filter(Boolean).join(' · '))+'</p><p class="editorial" style="white-space:pre-wrap">'+content+'</p></section></article>';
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
  const page=html.replace('const previewVersions={};',()=> 'const previewVersions='+JSON.stringify(previewVersions)+';').replace('<title>Post-Punk Daily</title>',()=>'<title>'+esc(title)+'</title>\n'+meta).replace('<div id="cards"></div>',()=>'<div id="cards">'+cards+'</div>');
  if(!page.includes('rel="canonical"')||!page.includes('<article'))throw Error('SEO injection failed');
  return page;
}
const alternatives=(fr,en)=>({'fr':fr,'en':en,'x-default':fr});
const uiSource=readFileSync(join(root,'data','i18n.js'),'utf8');
const uiMatch=uiSource.match(/dictionary=Object\.freeze\((\{[\s\S]*?\})\);/);
if(!uiMatch)throw Error('Missing language dictionary');
const uiDictionary=runInNewContext('('+uiMatch[1]+')',Object.create(null),{timeout:1000});
const translate=s=>Object.prototype.hasOwnProperty.call(uiDictionary,s)?uiDictionary[s]:s;
function localized(page,lang){
  if(lang!=='en')return page;
  // Translate static navigation too, but leave scripts and artist cards untouched.
  return page.replace('<html lang="fr">','<html lang="en">')
    .replace('class="ppd-home-link" href="./"','class="ppd-home-link" href="en/"')
    .replace(/<main>[\s\S]*?<\/main>/,main=>{
      const start=main.indexOf('<div id="cards">'),end=main.indexOf('<aside id="ppd-tour"');
      if(start<0||end<start)throw Error('Missing journal boundaries');
      const localize=part=>part.replace(/>([^<>]+)</g,(m,t)=>translate(t.trim())===t.trim()?m:'>'+t.replace(t.trim(),esc(translate(t.trim())))+'<').replace(/\b(aria-label|placeholder|title)="([^"]*)"/g,(m,k,v)=>translate(v)===v?m:k+'="'+esc(translate(v))+'"');
      return localize(main.slice(0,start))+main.slice(start,end)+localize(main.slice(end));
    });
}
for(const b of sorted){
  const image=imageFor(b),photo=photoFor(b),preview=previewFor(b);
  if(!image)console.warn('::warning::Aperçu sans image vérifiée : '+b.id);
  for(const lang of english(b)?['fr','en']:['fr']){
    const url=urlFor(b,lang),isEn=lang==='en';
    const title=[b.name,genres(b,lang)[0],origin(b,lang)].filter(Boolean).join(' · ')+' — Post-Punk Daily'+(isEn?' · Discovery':'');
    const desc=description(b,lang),alt=(isEn?(photo?.kind==='album'?'Official cover art: ':'Photo: '):(photo?.kind==='album'?'Pochette officielle : ':'Photo : '))+b.name;
    const artist=group(b),article={'@type':'BlogPosting','@id':url+'#discovery',headline:title,description:desc,articleBody:clean(localBody(b,lang)),inLanguage:lang,mainEntityOfPage:url,about:{'@id':artist['@id']},publisher:{'@type':'Organization',name:'Post-Punk Daily'},...(image?{image}:{}),...(https(b.source)?{citation:https(b.source)}:{})};
    const match=r=>String(r.artist).toLowerCase()===b.name.toLowerCase();
    const graph=[website,{'@type':'WebPage','@id':url,url,name:title,inLanguage:lang,isPartOf:{'@id':website['@id']},mainEntity:{'@id':article['@id']}},article,artist,...albumData(albums.filter(match)),...concertData(concerts.filter(match))];
    const meta='<base href="'+(isEn?'../../../':'../../')+'">\n'+tags(title,desc,url,preview.url,preview.kind==='card'?(isEn?'Post-Punk Daily discovery: ':'Découverte Post-Punk Daily : ')+b.name:alt,'article',lang,english(b)?alternatives(urlFor(b),urlFor(b,'en')):null,preview)+'\n'+jsonld(graph);
    const page=localized(inject(title,meta,staticCard(b,true,lang)).replace('class="skip-link" href="#heading"','class="skip-link" href="'+(isEn?'en/':'')+'artistes/'+esc(b.id)+'/#heading"').replace('<body>','<body data-artist="'+esc(b.id)+'">').replace('<div class="journal-intro">','<a class="action artist-return" href="'+(isEn?'en/':'./')+'">'+(isEn?'← All discoveries':'← Toutes les découvertes')+'</a><div class="journal-intro">'),lang);
    if(!page.includes('data-artist="'+b.id+'"'))throw Error('Invalid artist page: '+b.id);
    const dir=join(root,...(isEn?['en']:[]),'artistes',b.id);mkdirSync(dir,{recursive:true});
    writeFileSync(join(dir,'index.html'),protect(page));
    console.log(b.id+' '+lang+' '+(image?'image configured':'no verified image')+' '+url);
  }
}
const first=sorted[0],homePreview=first?previewFor(first):null,homeImage=homePreview?.url||'';
for(const lang of ['fr','en']){
  const isEn=lang==='en',url=base+(isEn?'en/':'');
  const homeTitle=isEn?'Post-Punk Daily — Post-punk, punk and new wave discoveries':'Post-Punk Daily — Découvertes post-punk, punk et new wave';
  const homeDesc=isEn?'Independent music journal: discover a post-punk, punk, new wave, cold wave or garage band from around the world every day. Listen and share.':'Journal musical indépendant : découvrez chaque jour un groupe post-punk, punk, new wave, cold wave ou garage du monde entier. Écoutez et partagez.';
  const homeGraph=[website,{'@type':'CollectionPage','@id':url,url,name:homeTitle,description:homeDesc,inLanguage:lang,isPartOf:{'@id':website['@id']},mainEntity:{'@type':'ItemList',name:isEn?'The discovery journal':'Le journal des découvertes',itemListElement:sorted.map((b,i)=>({'@type':'ListItem',position:i+1,url:urlFor(b,isEn&&english(b)?'en':'fr'),name:b.name}))}},...albumData(albums),...concertData(concerts)];
  const homeMeta=(isEn?'<base href="../">\n':'')+tags(homeTitle,homeDesc,url,homeImage,first?(isEn?'Latest discovery: ':'Dernière découverte : ')+first.name:'','website',lang,alternatives(base,base+'en/'),homePreview)+'\n'+jsonld(homeGraph);
  const target=isEn?join(root,'en'):root;mkdirSync(target,{recursive:true});
  writeFileSync(join(target,'index.html'),protect(localized(inject(homeTitle,homeMeta,sorted.map(b=>staticCard(b,false,lang)).join('\n')).replace('class="skip-link" href="#heading"','class="skip-link" href="'+(isEn?'en/':'')+'#heading"'),lang)));
}
// Use the original journal masthead as the single source of truth for public pages.
const masthead=html.match(/<header>[\s\S]*?<\/header>/)?.[0];
if(!masthead)throw Error("Missing shared journal masthead");
function sharedHeader(page,kind){
  const nav='<nav id="navigation-panel" aria-label="Rubriques" hidden><a href="../">Découvertes</a><a href="../sources/"'+(kind==='sources'?' aria-current="page"':'')+'>Sources</a><a href="../confidentialite/"'+(kind==='privacy'?' aria-current="page"':'')+'>Confidentialité</a></nav>';
  const header=masthead.replace('href="./"','href="../"').replace('src="data/favicon.png','src="../data/favicon.png').replace('<h1 class="ppd-masthead">','<div class="ppd-masthead">').replace('</h1>','</div>').replace('data-language="fr"','id="fr" data-language="fr"').replace('data-language="en"','id="en" data-language="en"').replace('</header>',nav+'</header>');
  const marker=/<!-- ppd-shared-header -->[\s\S]*?<!-- \/ppd-shared-header -->/g;
  const count=[...page.matchAll(marker)].length;
  if(count!==(kind==='privacy'?2:1))throw Error("Invalid shared header markers: "+kind);
  return page.replace(marker,()=>header);
}
const privacyUrl=base+'confidentialite/';
const privacyPath=join(root,'confidentialite','index.html');
const privacy=sharedHeader(readFileSync(privacyPath,'utf8'),'privacy');
writeFileSync(privacyPath,privacy.replace('</title>','</title><link rel="canonical" href="'+privacyUrl+'"><meta name="description" content="Politique de confidentialité, données personnelles et droits photographiques de Post-Punk Daily.">'));
const sourcesUrl=base+'sources/';
const sourcesPath=join(root,'sources','index.html');
const sources=sharedHeader(readFileSync(sourcesPath,'utf8'),'sources');
// Preserve a fully crawlable, accessible French catalogue before JavaScript.
// The existing client still renders FR/EN and favicons from the same data.
const sourceMatch=sources.match(/const groups=(\[[\s\S]*?\]);const sourceFavicons=/);
if(!sourceMatch)throw Error('Missing source catalogue');
const sourceGroups=JSON.parse(sourceMatch[1]), sourceNames=new Set(), sourceLinks=new Set();
const sourceCards=sourceGroups.map(group=>'<section><h2>'+esc(group.name)+' ('+group.items.length+')</h2><ul>'+group.items.map(item=>{
  if(!item.name||!item.fr||!item.en||sourceNames.has(item.name.toLowerCase()))throw Error('Invalid or duplicate source name');
  sourceNames.add(item.name.toLowerCase());
  const u=new URL(item.url);
  if(u.protocol!=='https:'||u.username||u.password||sourceLinks.has(u.href.replace(/\/$/,'')))throw Error('Invalid or duplicate source URL');
  sourceLinks.add(u.href.replace(/\/$/,''));
  const icon=item.name.split(/\s+/).slice(0,2).map(w=>w[0]).join('').toUpperCase();
  return '<li><span class="source-icon" aria-hidden="true">'+esc(icon)+'</span><div class="source-text"><a class="source-name" href="'+esc(item.url)+'" target="_blank" rel="noopener noreferrer">'+esc(item.name)+'</a><small class="source-description">'+esc(item.fr)+'</small></div></li>';
}).join('')+'</ul></section>').join('');
if(!sourceNames.size||!sources.includes('<div id="catalog"></div>'))throw Error('Missing source catalogue mount');
const staticSources=sources.replace('<div id="catalog"></div>','<div id="catalog">'+sourceCards+'</div>')
  .replace('</title>','</title><link rel="canonical" href="'+sourcesUrl+'"><meta name="description" content="Sources musicales, labels, médias et utilisation de l’intelligence artificielle par Post-Punk Daily.">');
writeFileSync(sourcesPath,protect(staticSources));
const urls=[base,...sorted.map(b=>urlFor(b)),base+'en/',...sorted.filter(english).map(b=>urlFor(b,'en')),privacyUrl,sourcesUrl];
// Do not invent modification dates.
writeFileSync(join(root,'sitemap.xml'),'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+urls.map(u=>'  <url><loc>'+esc(u)+'</loc></url>').join('\n')+'\n</urlset>\n');
writeFileSync(join(root,'data','artists.json'),JSON.stringify([...seen],null,2)+'\n');
writeFileSync(join(root,'data','artists-meta.json'),JSON.stringify(bands.map(b=>({id:b.id,name:b.name,date:b.date,genres:genres(b),country:b.country||''})),null,2)+'\n');
console.log('Generated '+seen.size+' French and '+sorted.filter(english).length+' English artist pages, static content, sitemap and CSP.');


