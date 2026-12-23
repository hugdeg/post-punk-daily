#!/usr/bin/env python3
"""Read publisher-declared feeds. Public headlines/links only; no AI or database writes."""
import time, uuid, argparse, concurrent.futures, datetime as dt, email.utils, html, json, re, sys, unicodedata
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit, parse_qsl, urlencode
from urllib.request import build_opener, HTTPRedirectHandler, Request
import xml.etree.ElementTree as ET

UTC = dt.timezone.utc
MAX_BYTES = 2_000_000
GENRES = {
    'post-punk': r'\bpost[-\s‐‑–]?punk\b',
    'art punk': r'\bart[-\s]?punk\b',
    'dance-punk': r'\bdance[-\s]?punk\b',
    'garage punk/rock': r'\bgarage[-\s]?(?:punk|rock)\b',
    'noise rock': r'\bnoise[-\s]?rock\b',
    'no wave': r'\bno[-\s]?wave\b',
    'cold/dark wave': r'\b(?:cold|dark)[-\s]?wave\b',
    'shoegaze': r'\bshoegaz(?:e|ing)\b',
    'new wave': r'\bnew[-\s]?wave\b',
    'punk': r'\bpunk\b',
}
def normalize_host(url):
    u=urlsplit(url)
    if u.scheme!='https' or not u.hostname or u.username or u.password or u.port not in (None,443):
        raise ValueError('unsafe/non-HTTPS URL')
    return u.hostname.lower().removeprefix('www.')
def safe_url(url, host):
    return normalize_host(url)==host
class SafeRedirect(HTTPRedirectHandler):
    def __init__(self,host): self.host=host
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if not safe_url(newurl,self.host): raise ValueError('cross-host or insecure redirect')
        return super().redirect_request(req,fp,code,msg,headers,newurl)
def download(url, host):
    if not safe_url(url,host): raise ValueError('unexpected host')
    req=Request(url,headers={'User-Agent':'Post-Punk-Daily/1.0 RSS reader (https://post-punk-daily.deghorain.com/)', 'Accept':'application/rss+xml, application/atom+xml, application/xml, text/xml, text/html'})
    with build_opener(SafeRedirect(host)).open(req,timeout=12) as res:
        if not safe_url(res.geturl(),host): raise ValueError('unexpected redirect')
        body=res.read(MAX_BYTES+1)
        if len(body)>MAX_BYTES: raise ValueError('response too large')
        return body, res.geturl()
class FeedLinks(HTMLParser):
    def __init__(self): super().__init__();self.links=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='link' and 'alternate' in (a.get('rel') or '').lower().split() and (a.get('type') or '').lower() in ('application/rss+xml','application/atom+xml') and a.get('href'):
            self.links.append(a['href'])
def clean_text(s):
    return ' '.join(html.unescape(re.sub(r'<[^>]+>',' ',s or '')).split())
def local(tag): return tag.rsplit('}',1)[-1]
def first_text(elem,names):
    for child in elem:
        if local(child.tag) in names:
            return ''.join(child.itertext())
    return ''
def parse_date(s):
    for parser in (email.utils.parsedate_to_datetime,lambda x:dt.datetime.fromisoformat(x.replace('Z','+00:00'))):
        try:
            d=parser(s)
            if d.tzinfo: return d.astimezone(UTC)
        except (ValueError,TypeError,OverflowError): pass
    return None
def canonical(url):
    u=urlsplit(url)
    normalize_host(url)
    q=[(k,v) for k,v in parse_qsl(u.query,keep_blank_values=True) if not k.lower().startswith('utm_') and k.lower() not in ('fbclid','gclid')]
    return urlunsplit(('https',u.netloc.lower(),u.path or '/',urlencode(q), ''))
ALBUM_SIGNAL = r'\b(?:albums?|EPs?|LPs?|full[- ]length|long[- ]player|disques?|release party|sortie de disque)\b'
CONCERT_SIGNAL = r'\b(?:concerts?|gig[s]?|tour(?:ing|née|s)?|live dates?|shows?|festival[s]?)\b'
BRETAGNE_SIGNAL = r'\b(?:Bretagne|Brittany|Rennes|Brest|Lorient|Vannes|Saint[- ]Brieuc|Saint[- ]Malo|Quimper|Morlaix|Lannion|Fougères|Dinan|Guingamp|Pontivy|Carhaix|Saint[- ]Avé)\b'
def watch_rows(title,link,source,stamp,text):
    rows=[]
    for kind,match in [('album',re.search(ALBUM_SIGNAL,text,re.I)),('concert',re.search(CONCERT_SIGNAL,text,re.I) and re.search(BRETAGNE_SIGNAL,text,re.I))]:
        if match: rows.append({'kind':kind,'title':title,'url':link,'source':source,'published':stamp.isoformat(),'evidence':'press'})
    return rows
def parse_feed(body,base,source,now,days,watch=None):
    if re.search(br'<!\s*(DOCTYPE|ENTITY)',body,re.I): raise ValueError('XML DTD forbidden')
    root=ET.fromstring(body)
    if local(root.tag) not in ('rss','feed','RDF'): raise ValueError('not an RSS/Atom document')
    records=[]; undated=0; raw_count=0
    for e in root.iter():
        if local(e.tag) not in ('item','entry'): continue
        raw_count+=1
        title=clean_text(first_text(e,{'title'}))[:240]
        link=''
        for child in e:
            if local(child.tag)=='link' and child.attrib.get('rel','alternate')=='alternate':
                link=child.attrib.get('href') or (child.text or '')
                if link: break
        if not title or not link: continue
        try:
            link=canonical(urljoin(base,link))
            if not safe_url(link,normalize_host(base)): continue
        except ValueError: continue
        stamp=parse_date(first_text(e,{'pubDate','published','updated','date'}))
        if not stamp: undated+=1; continue
        if stamp<now-dt.timedelta(days=days) or stamp>now+dt.timedelta(days=1): continue
        tags=[clean_text(x.attrib.get('term') or ''.join(x.itertext())) for x in e if local(x.tag)=='category']
        description=clean_text(first_text(e,{'description','summary','content','encoded'}))[:8000]
        text=title+' '+ ' '.join(tags)+' '+description
        matched=[name for name,pattern in GENRES.items() if re.search(pattern,text,re.I)]
        if watch is not None: watch.extend(watch_rows(title,link,source,stamp,text))
        if not matched: continue
        specific=[g for g in matched if g!='punk']
        score=3*len(specific)+(1 if 'punk' in matched else 0)+sum(bool(re.search(GENRES[g],title,re.I)) for g in specific)
        records.append({'title':title,'url':link,'source':source,'published':stamp.isoformat(),'genres_signals':matched,'score':score})
    return records,raw_count,undated
def collect_one(config,now,days):
    name=config['name']; host=normalize_host(config['site']);feed=config.get('feed')
    info={'source':name,'site':config['site'],'feed':feed,'status':'unknown'}
    try:
        if not feed:
            page,base=download(config['site'],host)
            parser=FeedLinks();parser.feed(page.decode('utf-8','replace'))
            choices=[]
            for link in parser.links:
                try:
                    candidate=urljoin(base,link)
                    if safe_url(candidate,host) and candidate not in choices: choices.append(candidate)
                except ValueError: pass
            if not choices: return {**info,'status':'no_declared_feed'},[],[]
            feed=choices[0];info['feed']=feed
        watch=[]; body,base=download(feed,host); rows,n,undated=parse_feed(body,base,name,now,days,watch)
        return {**info,'status':'ok','entries':n,'undated':undated,'matches':len(rows)},rows,watch
    except Exception as e:
        # Only class and bounded diagnostics, no response body or credentials.
        return {**info,'status':'unavailable','error':type(e).__name__},[],[]
class AgendaLinks(HTMLParser):
    """Only links explicitly present on official agenda; never infer event dates."""
    def __init__(self): super().__init__(convert_charrefs=True); self.links=[]; self.current=None; self.heading=0
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if re.fullmatch(r'h[1-6]',tag):
            self.heading+=1
            if self.current is not None: self.current['heading']=True
        if tag=='a':
            self.current={'url':a.get('href') or '', 'title':[], 'heading':bool(self.heading)}
    def handle_data(self,data):
        if self.current is not None: self.current['title'].append(data)
    def handle_endtag(self,tag):
        if re.fullmatch(r'h[1-6]',tag): self.heading=max(0,self.heading-1)
        if tag=='a' and self.current is not None:
            c=self.current; self.current=None
            title=' '.join(' '.join(c['title']).split())[:240]
            if title and c['url']: self.links.append((c['url'],title,c['heading']))
def agenda_rows(body,base,source):
    p=AgendaLinks();p.feed(body.decode('utf-8','replace')); candidates={}
    for href,title,heading in p.links:
        try:
            link=canonical(urljoin(base,href))
            if not safe_url(link,normalize_host(base)) or not urlsplit(link).path.strip('/') or link==canonical(base) or urlsplit(link).path==urlsplit(base).path: continue
        except ValueError: continue
        if href.startswith(('#','?')) or len(title)<4: continue
        if re.fullmatch(r'(?:voir plus|en savoir plus|billetterie|réserver|acheter|agenda|accueil|contact|menu|archives|actualités|infos pratiques|programmation)',title,re.I): continue
        if link not in candidates or (heading and not candidates[link][0]): candidates[link]=(heading,{'kind':'concert','title':title,'url':link,'source':source,'published':None,'evidence':'venue'})
    return [v[1] for v in sorted(candidates.values(),key=lambda x:not x[0])][:60]
def collect_agenda(config):
    name=config['name']; info={'source':name,'site':config['site'],'status':'unknown'}
    try:
        body,base=download(config['site'],normalize_host(config['site']))
        rows=agenda_rows(body,base,name)
        return {**info,'status':'ok' if rows else 'no_links','matches':len(rows)},rows
    except Exception as e: return {**info,'status':'unavailable','error':type(e).__name__},[]
def musicbrainz_release_rows(data,artist,now):
    rows=[]
    for group in data.get('release-groups',[]):
        if not isinstance(group,dict) or group.get('primary-type') not in ('Album','EP'): continue
        credits=group.get('artist-credit',[])
        names=[x.get('name') or (x.get('artist') or {}).get('name') or '' for x in credits if isinstance(x,dict)]
        if not any(norm(x)==norm(artist) for x in names): continue
        date=group.get('first-release-date','')
        try:
            if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',date): continue
            stamp=dt.date.fromisoformat(date)
            if not now.date()-dt.timedelta(days=14)<=stamp<=now.date()+dt.timedelta(days=90): continue
            rgid=str(uuid.UUID(group['id']))
        except (ValueError,TypeError,KeyError): continue
        title=group.get('title')
        if not isinstance(title,str) or not title.strip(): continue
        rows.append({'kind':'album','title':(artist+' — '+clean_text(title)+' ('+group['primary-type']+')')[:240],
            'url':'https://musicbrainz.org/release-group/'+rgid,'source':'MusicBrainz · catalogue public',
            'published':dt.datetime.combine(stamp,dt.time(),UTC).isoformat(),'evidence':'musicbrainz'})
    return rows
def collect_musicbrainz(artists,now):
    # All public catalogue artists are eligible; never query a private follow list.
    names=sorted(set(a for a in artists if isinstance(a,str) and 1<=len(a)<=160))
    limit=25; start=(now.date().toordinal()*limit)%len(names) if names else 0
    batch=(names+names)[start:start+min(limit,len(names))]
    rows=[]; succeeded=0
    startdate=(now.date()-dt.timedelta(days=14)).isoformat()
    enddate=(now.date()+dt.timedelta(days=90)).isoformat()
    for i,artist in enumerate(batch):
        if i: time.sleep(1.1)
        safe=artist.replace('\\','\\\\').replace('"','\\"')
        query=f'artist:"{safe}" AND firstreleasedate:[{startdate} TO {enddate}] AND (primarytype:album OR primarytype:ep)'
        url='https://musicbrainz.org/ws/2/release-group?'+urlencode({'query':query,'fmt':'json','limit':20})
        try:
            body,_=download(url,'musicbrainz.org')
            data=json.loads(body)
            if not isinstance(data.get('release-groups'),list): raise ValueError('invalid MusicBrainz result')
            rows.extend(musicbrainz_release_rows(data,artist,now));succeeded+=1
        except Exception as e:
            # Do not keep hammering a service returning rate-limits or global failures.
            if getattr(e,'code',None) in (429,503): break
    return {'source':'MusicBrainz · catalogue public','site':'https://musicbrainz.org/','status':'ok' if succeeded==len(batch) and batch else ('partial' if succeeded else 'unavailable'),'checked':succeeded,'planned':len(batch),'matches':len(rows)},rows
def select_watch(rows):
    unique={}
    for r in rows: unique.setdefault((r['kind'],r['url']),r)
    # Reserve room for both kinds; no genre prerequisite and no private watch list.
    albums=[r for r in unique.values() if r['kind']=='album']
    concerts=[r for r in unique.values() if r['kind']=='concert']
    albums.sort(key=lambda r:r['published'] or '',reverse=True)
    return albums[:200]+concerts[:400]
def norm(s): return ' '.join(re.findall(r'\w+',unicodedata.normalize('NFKD',s).casefold(),re.UNICODE))
def select(rows,known,max_items=20):
    unique={}
    for row in rows:
        key=row['url']
        if key not in unique or row['score']>unique[key]['score']: unique[key]=row
    for row in unique.values():
        title=' '+norm(row['title'])+' '
        row['published_catalogue_hint']=[a for a in known if len(norm(a))>=4 and ' '+norm(a)+' ' in title]
    # Weak signals and catalogue matches are flagged, not proof of identity.
    ranked=sorted(unique.values(),key=lambda x:(bool(x['published_catalogue_hint']),-x['score'],-dt.datetime.fromisoformat(x['published']).timestamp(),x['url']))
    limited=[];per_source={}
    for row in ranked:
        if per_source.get(row['source'],0)>=4: continue
        limited.append(row);per_source[row['source']]=per_source.get(row['source'],0)+1
        if len(limited)>=max_items: break
    return limited
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--days',type=int,default=14);parser.add_argument('--out',default='monitoring/rss-discoveries.json');args=parser.parse_args()
    if not 1<=args.days<=30: parser.error('days must be 1..30')
    now=dt.datetime.now(UTC)
    configs=json.loads(Path('scripts/rss_sources.json').read_text())
    # Public site catalogue only; private editorial exclusions stay in Supabase.
    bands=json.loads(re.search(r'const bands=(\[[\s\S]*?\]);',Path('index.html').read_text())[1])
    known=[b['name'] for b in bands]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        results=list(pool.map(lambda c:collect_one(c,now,args.days),configs))
    sources=[r[0] for r in results];rows=[r for _,rr,_ in results for r in rr];selected=select(rows,known)
    agendas=json.loads(Path('scripts/watch_venues.json').read_text())
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        aresults=list(pool.map(collect_agenda,agendas))
    mb_info,mb_rows=collect_musicbrainz(known,now)
    watch=select_watch(mb_rows+[r for _,_,ww in results for r in ww]+[r for _,rr in aresults for r in rr])
    watch_sources=[r[0] for r in aresults]
    out={'generated_at':now.isoformat(),'window_days':args.days,'sources':sources,'candidates':selected,'watch':watch,'watch_sources':watch_sources,'release_sources':[mb_info],'warning':'Pistes éditoriales non vérifiées : pas de preuve de statut actif, d’identité ou de décision éditoriale.'}
    path=Path(args.out);path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
    print(f"RSS : {sum(s['status']=='ok' for s in sources)}/{len(sources)} flux, {len(selected)} pistes (non validées).")
    # JSON is a public artifact; do not dump article bodies.
    for s in sources: print(s['source']+': '+s['status'])
    print(f"MusicBrainz: {mb_info['checked']}/{mb_info['planned']} artists, {len(mb_rows)} release leads.")
    print(f"Watch: {sum(s['status']=='ok' for s in watch_sources)}/{len(watch_sources)} agendas; {sum(r['kind']=='album' for r in watch)} album/EP signals, {sum(r['kind']=='concert' for r in watch)} concert links.")
    return 0 if any(s['status']=='ok' for s in sources) else 1
if __name__=='__main__': sys.exit(main())
