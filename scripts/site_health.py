"""Read-only public checks; repair only Bandcamp IDs derived from the official track/album."""
import argparse, concurrent.futures, html, ipaddress, json, pathlib, re, socket, time
from html.parser import HTMLParser
from urllib.parse import urlsplit, urlencode
from urllib.request import Request, urlopen, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError

ROOT="https://post-punk-daily.deghorain.com/"
MAX_BYTES=2_000_000
UA="PostPunkDaily/1.0 (public link and player verification)"
def literal(page,name,default=None):
    m=re.search(r"\bconst\s+"+re.escape(name)+r"\s*=\s*",page)
    if not m:
        if default is not None: return default
        raise ValueError("Missing "+name)
    return json.JSONDecoder().raw_decode(page[m.end():])[0]

def safe(url):
    u=urlsplit(url)
    if u.scheme!="https" or not u.hostname or u.username or u.password or u.port not in (443,None):
        raise ValueError("not a public HTTPS URL")
    addresses=socket.getaddrinfo(u.hostname,443,type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
        raise ValueError("non-public destination")
class SafeRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        safe(newurl)
        return super().redirect_request(req,fp,code,msg,headers,newurl)
def request(url,body=False):
    for attempt in range(2):
        try:
            safe(url)
            with build_opener(SafeRedirect()).open(Request(url,headers={"User-Agent":UA,"Accept":"*/*"}),timeout=12) as res:
                data=res.read(MAX_BYTES+1 if body else 1)
                if body and len(data)>MAX_BYTES: return "unknown",None,"response too large"
                # An HTTP success is not a guarantee of playability or an authenticated profile.
                return "ok",data if body else None,str(res.status)
        except HTTPError as e:
            status=e.code
            if attempt==0 and status in (404,410,500,502,503,504): time.sleep(2);continue
            return ("broken" if status in (404,410) else "unknown"),None,"HTTP "+str(status)
        except (URLError,TimeoutError,OSError,ValueError) as e:
            if attempt==0: time.sleep(1);continue
            return "unknown",None,type(e).__name__
    return "unknown",None,"request failed"

class Metadata(HTMLParser):
    def __init__(self):
        super().__init__();self.meta={};self.tralbum=[];self.embed_urls=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="meta": self.meta[a.get("property") or a.get("name")]=a.get("content","")
        if a.get("data-tralbum"): self.tralbum.append(a["data-tralbum"])
        # Only trust actual Bandcamp embed URLs explicitly exposed in provider markup.
        if tag in ("iframe","link","meta"):
            for k in ("src","href","content"):
                if a.get(k):self.embed_urls.append(a[k])
        if a.get("data-embed"):self.embed_urls.append(a["data-embed"])
def embed_id(page,kind,primary_only=False):
    p=Metadata();p.feed(page)
    def from_url(raw):
        try:
            u=urlsplit(html.unescape(raw))
        except ValueError:
            return None
        if u.scheme=="https" and u.hostname=="bandcamp.com" and u.path.startswith("/EmbeddedPlayer/"):
            m=re.search(r"/"+kind+r"=(\d+)(?:/|$)",u.path)
            if m:return m[1]
        return None
    ids=set()
    for raw in [p.meta.get(prop,"") for prop in ("og:video:secure_url","og:video","og:video:url","twitter:player")]:
        ident=from_url(raw)
        if ident:ids.add(ident)
    for value in p.tralbum:
        try:
            current=json.loads(value).get("current") or {}
            if current.get("id") and current.get("type") in (kind,kind[0]) and str(current["id"]).isdigit():ids.add(str(current["id"]))
        except (ValueError,TypeError,AttributeError):pass
    if ids:return next(iter(ids)) if len(ids)==1 else None
    if primary_only:return None
    for raw in p.embed_urls:
        ident=from_url(raw)
        if ident:ids.add(ident)
    # Escaped URLs in provider markup: do not repair when multiple IDs are present.
    normalized=html.unescape(page).replace(r"\/","/")
    for url in re.findall(r"https://bandcamp\.com/EmbeddedPlayer/[^\s\"<>]+",normalized):
        ident=from_url(url)
        if ident:ids.add(ident)
    return next(iter(ids)) if len(ids)==1 else None
def embed_key(url):
    if not isinstance(url,str) or not re.match(r"^https://bandcamp\.com/EmbeddedPlayer/",url):return None
    ids=re.findall(r"/(album|track)=(\d+)",url)
    return frozenset(ids) if ids else None
def same_embed(left,right):
    a,b=embed_key(left),embed_key(right)
    # A track-specific player can also include its parent album ID.
    return bool(a and b and (a==b or (a<=b and any(k=="track" for k,v in a)) or (b<=a and any(k=="track" for k,v in b))))
def resolve_one(b, public_request=request):
    # Prefer the declared official release, then the discovery track. On a
    # track page use a parent album only when explicitly identified by Bandcamp.
    candidates=list(dict.fromkeys(u for u in (b.get("albumUrl"),b.get("bandcamp")) if isinstance(u,str) and re.fullmatch(r"https://[a-z0-9-]+\.bandcamp\.com/(track|album)/[^/?#]+",u)))
    candidates.sort(key=lambda u: "/album/" not in u)
    last=("unknown",None,"no direct Bandcamp URL")
    for url in candidates:
        kind=urlsplit(url).path.split("/")[1]
        status,raw,why=public_request(url,True)
        if status!="ok":
            last=(status,None,why);continue
        page=raw.decode("utf-8","replace")
        kinds=("album","track") if kind=="track" else ("album",)
        for preferred in kinds:
            ident=embed_id(page,preferred,primary_only=(kind=="track" and preferred=="album"))
            if not ident:
                last=("unknown",None,"official "+preferred+" ID absent");continue
            candidate=f"https://bandcamp.com/EmbeddedPlayer/{preferred}={ident}/size=small/bgcol=333333/linkcol=6bc5d6/transparent=true/"
            status,_,why=public_request(candidate)
            if status=="ok":return status,candidate,preferred+": "+why
            last=(status,None,why)
    return last

def parallel(items,func):
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:return list(pool.map(func,items))
def resolve_local():
    source=pathlib.Path("index.html").read_text()
    bands=literal(source,"bands")
    target=pathlib.Path("data/players.json")
    old=json.loads(target.read_text()) if target.exists() else {}
    # Reuse previously published IDs only if the corresponding official source has not changed.
    status,previous,_=request(ROOT,True)
    pstatus,pmap,_=request(ROOT+"data/players.json",True)
    if status==pstatus=="ok":
        try:
            previous_bands={b["id"]:(b.get("bandcamp"),b.get("albumUrl")) for b in literal(previous.decode("utf-8","replace"),"bands")}
            previous_map=json.loads(pmap)
            if isinstance(previous_map,dict):
                for b in bands:
                    aid=b["id"]
                    if previous_bands.get(aid)==(b.get("bandcamp"),b.get("albumUrl")) and embed_key(previous_map.get(aid)):old[aid]=previous_map[aid]
        except (ValueError,TypeError,KeyError):pass
    output={b["id"]:old[b["id"]] for b in bands if embed_key(old.get(b["id"]))}
    for b,(status,candidate,why) in zip(bands,parallel(bands,resolve_one)):
        if candidate:
            existing=output.get(b["id"],"")
            if "/album=" in candidate or "/album=" not in existing:output[b["id"]]=candidate
        print("PPD_PLAYER",b["id"],status,why)
    target.write_text(json.dumps(output,indent=2,sort_keys=True)+"\n")
    print("PPD_PLAYER_SUMMARY",len(output),"/",len(bands))

def photo_checks(b,photos):
    p=b.get('photo') or photos.get(b['id']) or {}
    result=[]
    if p.get('url'): result.append(('photo',p['url']))
    f=p.get('externalFallback') or {}
    if f.get('url') and f['url']!=p.get('url'): result.append(('photo-fallback',f['url']))
    return result

def probe_grouped(urls, public_request, parallel_map=parallel):
    # Limit third-party requests by hostname; do not retry or continue hammering a rate-limited host.
    groups={}
    for url in urls: groups.setdefault(urlsplit(url).hostname,[]).append(url)
    def group(group_urls):
        rows=[]; limited=False
        for url in group_urls:
            if limited:
                rows.append((url,"unknown","host rate-limited; deferred"));continue
            state,_,why=public_request(url)
            rows.append((url,state,why))
            if why=="HTTP 429" and urlsplit(url).hostname!=urlsplit(ROOT).hostname: limited=True
        return rows
    return [row for rows in parallel_map(list(groups.values()),group) for row in rows]

def cached_public_request():
    # A full successful official-page fetch also proves its HTTP availability.
    # Cache only successful body responses; no stale results across executions.
    import threading
    cache={};lock=threading.Lock()
    def fetch(url,body=False):
        with lock:
            hit=cache.get(url)
        if hit is not None:
            state,raw,why=hit
            return state,raw if body else None,why
        state,raw,why=request(url,body)
        if state=="ok" and body:
            with lock: cache[url]=(state,raw,why)
        return state,raw,why
    return fetch

def monitor():
    checks={}
    public_request=cached_public_request()
    def add(key,url,kind):
        if isinstance(url,str) and url.startswith("https://"):checks.setdefault(url,[]).append((key,kind))
    results=[]
    def result(key,url,kind,status,detail):
        results.append({"key":key,"url":url,"kind":kind,"status":status,"detail":detail})
    def live_json(path):
        status,raw,why=request(ROOT+path,True)
        try:
            if status!="ok":raise ValueError(why)
            val=json.loads(raw)
            result(path,ROOT+path,"internal","ok",why);return val
        except (ValueError,TypeError,UnicodeDecodeError):
            result(path,ROOT+path,"internal","broken","inaccessible or invalid JSON: "+why);return None
    status,raw,why=request(ROOT,True)
    if status!="ok":
        result("homepage",ROOT,"internal","broken",why);return finish(results,[])
    page=raw.decode("utf-8","replace")
    try:
        bands=literal(page,"bands")
        if not isinstance(bands,list) or not bands:raise ValueError("empty artists")
    except (ValueError,TypeError):
        result("homepage",ROOT,"internal","broken","artist list absent/invalid");return finish(results,[])
    result("homepage",ROOT,"internal","ok",why)
    players=live_json("data/players.json") or {}
    if not isinstance(players,dict):
        result("players-schema",ROOT+"data/players.json","internal","broken","not an object");players={}
    photos=literal(page,"photos",{})
    fixed=literal(page,"verifiedEmbeds",{})
    social=literal(page,"artistSocials",{})
    verified=literal(page,"verifiedSocials",{})
    sources=literal(page,"verifiedSources",{})
    for path in ("confidentialite/","analytics/","sitemap.xml"):add(path,ROOT+path,"internal")
    for kind in ("albums","concerts"):
        feed=live_json("data/"+kind+".json")
        if feed is not None and not isinstance(feed,list):
            result(kind+"-schema",ROOT+"data/"+kind+".json","internal","broken","not an array");continue
        for row in feed or []:
            for field in ("url","source"):add(kind+":"+str(row.get("artist"))+":"+field,row.get(field),"external")
    fixes=[]
    fallback_yt={"the-sick-man-of-europe":"MFmZM7AMEUE","bureau-de-change":"lMYkeghqoXI","zipper-melbourne":"BOLGc1qLnIY"}
    resolved=parallel(bands,lambda b:resolve_one(b,public_request))
    for b,(state,candidate,detail) in zip(bands,resolved):
        aid=b["id"]
        add(aid+":page",ROOT+"artistes/"+aid+"/","internal")
        for field in ("bandcamp","albumUrl","source","infoUrl"):add(aid+":"+field,b.get(field),"external")
        for key,url in photo_checks(b,photos):add(aid+":"+key,url,"photo")
        for key,url in {**social.get(aid,{}),**b.get("socials",{}),**verified.get(aid,{})}.items():add(aid+":"+key,url,"external")
        for src in sources.get(aid,[]): add(aid+":source",src.get("url"),"external")
        # Must match the player selection in index.html.
        selected=players.get(aid) or b.get("embed") or fixed.get(aid)
        video=b.get("youtubeId") or fallback_yt.get(aid)
        if candidate:
            result(aid+":official-embed",b["bandcamp"],"player","ok",detail)
            if not same_embed(selected,candidate):
                result(aid+":player-id",candidate,"player","repairable","published player differs from official verified ID")
                fixes.append(aid)
        elif b.get("bandcamp"):
            result(aid+":official-embed",b["bandcamp"],"player",state,detail)
        if embed_key(selected):add(aid+":embedded-player",selected,"player")
        elif video and re.fullmatch(r"[\w-]{11}",video):
            add(aid+":youtube-player","https://www.youtube.com/oembed?"+urlencode({"url":"https://www.youtube.com/watch?v="+video,"format":"json"}),"player")
        else:result(aid+":player",ROOT+"artistes/"+aid+"/","player","broken","no embedded player")
        if video and re.fullmatch(r"[\w-]{11}",video):add(aid+":youtube","https://www.youtube.com/oembed?"+urlencode({"url":"https://www.youtube.com/watch?v="+video,"format":"json"}),"external")
    for url,state,why in probe_grouped(list(checks),public_request):
        for key,kind in checks[url]:
            result(key,url,kind,("broken" if kind=="internal" and state!="ok" else state),why)
    return finish(results,fixes)

def finish(results,fixes):
    results.sort(key=lambda r:(r["kind"],r["key"],r["url"]))
    summary={s:sum(r["status"]==s for r in results) for s in ("ok","broken","unknown","repairable")}
    report={"summary":summary,"repair_artists":sorted(set(fixes)),"checks":results}
    pathlib.Path("monitoring").mkdir(exist_ok=True)
    pathlib.Path("monitoring/health.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    print("PPD_HEALTH_SUMMARY",json.dumps(summary))
    reasons={}
    for r in results:
        if r["status"]=="unknown":reasons[r["detail"]]=reasons.get(r["detail"],0)+1
    print("PPD_HEALTH_UNKNOWN_REASONS",json.dumps(reasons,sort_keys=True))
    by_kind={}
    for r in results:
        counts=by_kind.setdefault(r["kind"],{s:0 for s in ("ok","broken","unknown","repairable")})
        counts[r["status"]]+=1
    print("PPD_HEALTH_BY_KIND",json.dumps(by_kind,sort_keys=True))
    print("PPD_HEALTH_DISTINCT_UNKNOWN_URLS",len({r["url"] for r in results if r["status"]=="unknown"}))
    by_host={}
    for r in results:
        if r["status"]=="unknown":
            host=urlsplit(r["url"]).hostname or "unknown-host"
            reasons=by_host.setdefault(host,{})
            reasons[r["detail"]]=reasons.get(r["detail"],0)+1
    print("PPD_HEALTH_UNKNOWN_BY_HOST",json.dumps(by_host,sort_keys=True))
    for r in results:
        if r["status"]!="ok":print("PPD_HEALTH_"+r["status"].upper(),r["key"],r["detail"])
    return report

def self_test():
    assert literal('const bands=[{"id":"a","photo":{"url":"x"}}];',"bands")[0]["id"]=="a"
    assert embed_id('<meta property="og:video" content="https://bandcamp.com/EmbeddedPlayer/track=123/aaa">',"track")=="123"
    assert embed_id('<div data-tralbum="{&quot;current&quot;:{&quot;id&quot;:42,&quot;type&quot;:&quot;album&quot;}}"></div>',"album")=="42"
    assert embed_id('<iframe src="https://bandcamp.com/EmbeddedPlayer/album=5/track=17/layout=small/"></iframe>',"track")=="17"
    assert embed_id('<meta property="og:video:url" content="https://bandcamp.com/EmbeddedPlayer/album=5/">',"album")=="5"
    assert embed_id('<meta property="og:video" content="https://example.invalid/EmbeddedPlayer/track=3/">',"track") is None
    assert embed_id('<iframe src="https://bandcamp.com/EmbeddedPlayer/album=5/"></iframe>',"track") is None
    assert embed_id('<iframe src="https://bandcamp.com/EmbeddedPlayer/track=5/"></iframe><iframe src="https://bandcamp.com/EmbeddedPlayer/track=6/"></iframe>',"track") is None
    assert same_embed("https://bandcamp.com/EmbeddedPlayer/track=3/","https://bandcamp.com/EmbeddedPlayer/album=2/track=3/")
    assert not same_embed("https://bandcamp.com/EmbeddedPlayer/album=2/","https://bandcamp.com/EmbeddedPlayer/track=3/")
    assert not embed_key("https://example.com/EmbeddedPlayer/track=3/")
    assert photo_checks({"id":"a"},{"a":{"url":"https://example.com/a","externalFallback":{"url":"https://example.net/a"}}})==[("photo","https://example.com/a"),("photo-fallback","https://example.net/a")]
    assert photo_checks({"id":"a","photo":{"url":"https://example.com/direct"}},{"a":{"url":"https://example.com/legacy"}})==[("photo","https://example.com/direct")]
    assert photo_checks({"id":"missing"},{})==[]
    # Album release is preferred even when the discovery links to one track.
    def release_mock(url,body=False):
        if "/album/example" in url:return "ok",b'<meta property="og:video" content="https://bandcamp.com/EmbeddedPlayer/album=42/">',"200"
        if "/track/example" in url:return "ok",b'<meta property="og:video" content="https://bandcamp.com/EmbeddedPlayer/album=42/track=7/">',"200"
        return "ok",b"","200"
    release={"albumUrl":"https://artist.bandcamp.com/album/example","bandcamp":"https://artist.bandcamp.com/track/example"}
    assert "/album=42/" in resolve_one(release,release_mock)[1]
    assert "/album=42/" in resolve_one({"bandcamp":release["bandcamp"]},release_mock)[1]
    assert embed_id('<iframe src="https://bandcamp.com/EmbeddedPlayer/album=5/"></iframe>',"album",primary_only=True) is None
    calls=[]
    def mock(url,body=False):
        calls.append(url)
        return ("unknown",None,"HTTP 429") if url.endswith("/one") else ("ok",None,"200")
    probes=probe_grouped(["https://example.com/one","https://example.com/two","https://example.net/three"],mock,lambda items,f:list(map(f,items)))
    assert probes==[("https://example.com/one","unknown","HTTP 429"),("https://example.com/two","unknown","host rate-limited; deferred"),("https://example.net/three","ok","200")]
    assert calls==["https://example.com/one","https://example.net/three"]
    print("PPD_HEALTH self-tests passed")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=("resolve","monitor","self-test"));a=p.parse_args()
    {"resolve":resolve_local,"monitor":monitor,"self-test":self_test}[a.mode]()
