"""Public HTML metadata collection, no audio downloads or private APIs."""
import datetime as dt
import json
import re
import time
import urllib.parse as u
import urllib.request as req
import urllib.error
import urllib.robotparser
from html.parser import HTMLParser

AGENT="Post-Punk-Daily-Metadata/3.4.0"
BLOCKED_EXT=re.compile(r"\.(?:mp3|wav|flac|ogg|m4a|aac|zip|pdf|jpg|jpeg|png|gif|webp|svg|mp4|webm|css|js)$",re.I)
BAD_PATH=re.compile(r"(?:^|/)(?:cart|checkout|login|account|search|privacy|terms|contact|about|tag|category|author|feed|wp-admin|merch)(?:/|$)",re.I)
NEW_PAGE=re.compile(r"^/(?:music|releases|records|catalog(?:ue)?|discography|new(?:-releases)?|news|collections/(?:new|releases|all)|line-?up|program(?:me|mation)?)/?$",re.I)
RELEASE=re.compile(r"/(?:album|track|release|releases|new-releases|record|records|products|shop/p)/[^/]+",re.I)
PAGINATION=re.compile(r"/(?:page[:/-]?\d+|pagination)(?:/|$)",re.I)
NAV_RELEASE=re.compile(r"/releases/(?:lp|seven|live|news|hall-of-fame)/?$",re.I)
CHALLENGE_TITLE=re.compile(r"^(?:client challenge|just a moment[.!…]*|attention required[!\s]*|access denied|verify you are human|checking your browser|security check|captcha)(?:\s*[-|].*)?$",re.I)
NAV_TITLE=re.compile(r"^(?:live|news|(?:new )?releases?|catalog(?:ue)?|shop|lp|7[\"″]?|hall of fame)\s*(?:[|–—-].*)?$",re.I)
ARTICLE=re.compile(r"/(?:news|reviews?|features?|articles?|artists?|episodes?|line-?up|program(?:me|mation)?)/[^/]+|/20\d\d/\d\d/",re.I)
SOCIAL={"facebook.com","instagram.com","youtube.com","youtu.be","spotify.com","apple.com","tiktok.com","soundcloud.com","twitter.com","x.com","bsky.app","linktr.ee","deezer.com"}

def host(url):
    h=(u.urlsplit(url).hostname or "").lower()
    return h[4:] if h.startswith("www.") else h
def is_bandcamp(url):
    h=host(url)
    return h.endswith(".bandcamp.com") and h not in {"www.bandcamp.com","get.bandcamp.com","daily.bandcamp.com","blog.bandcamp.com"}

class Blocked(RuntimeError): pass

class HTMLFetcher:
    """Respect robots.txt, public HTTPS checks, content type and per-host pacing."""
    def __init__(self, public_url):
        self.public_url=public_url; self.robots={}; self.last={}
    def _robots(self,url):
        origin=u.urlunsplit(("https",u.urlsplit(url).netloc,"","",""))
        if origin in self.robots: return self.robots[origin]
        robot_url=self.public_url(origin+"/robots.txt")
        owner=self
        class RobotsRedirect(req.HTTPRedirectHandler):
            def redirect_request(self,request,fp,code,msg,headers,newurl):
                clean=owner.public_url(newurl)
                if u.urlsplit(clean).path!="/robots.txt": raise Blocked("Redirection robots.txt non standard")
                return super().redirect_request(request,fp,code,msg,headers,clean)
        rp=urllib.robotparser.RobotFileParser(); rp.set_url(robot_url)
        try:
            with req.build_opener(RobotsRedirect()).open(req.Request(robot_url,headers={"User-Agent":AGENT,"Accept":"text/plain"}),timeout=15) as response:
                raw=response.read(500001)
                if len(raw)>500000: raise Blocked("robots.txt trop volumineux")
                if raw.lstrip().lower().startswith((b"<!doctype html",b"<html")): raise Blocked("robots.txt renvoie une page HTML")
                rp.parse(raw.decode("utf-8",errors="replace").splitlines())
        except urllib.error.HTTPError as e:
            if e.code in {404,410}: rp.allow_all=True
            else: raise Blocked("robots.txt HTTP "+str(e.code)) from None
        except OSError: raise Blocked("robots.txt inaccessible") from None
        self.robots[origin]=rp
        return rp
    def check(self,url):
        url=self.public_url(url)
        if BLOCKED_EXT.search(u.urlsplit(url).path): raise Blocked("Ressource non HTML ignorée")
        rp=self._robots(url)
        if not rp.can_fetch(AGENT,url): raise Blocked("robots.txt interdit cette page")
        rate=rp.request_rate(AGENT) or rp.request_rate("*")
        delay=max(1,rp.crawl_delay(AGENT) or rp.crawl_delay("*") or 0, rate.seconds/rate.requests if rate and rate.requests else 0)
        if delay>30: raise Blocked("Délai robots.txt élevé : contrôle manuel")
        key=host(url)
        time.sleep(max(0,delay-(time.monotonic()-self.last.get(key,0))))
        self.last[key]=time.monotonic()
        return url
    def __call__(self,url):
        url=self.check(url)
        owner=self
        class CheckedRedirect(req.HTTPRedirectHandler):
            def redirect_request(self,request,fp,code,msg,headers,newurl):
                return super().redirect_request(request,fp,code,msg,headers,owner.check(newurl))
        try:
            with req.build_opener(CheckedRedirect()).open(req.Request(url,headers={"User-Agent":AGENT,"Accept":"text/html, application/xhtml+xml"}),timeout=20) as response:
                if response.headers.get_content_type() not in {"text/html","application/xhtml+xml"}:
                    raise Blocked("Type de contenu non HTML")
                raw=response.read(3_000_001)
                if len(raw)>3_000_000: raise Blocked("Page HTML trop volumineuse")
                return response.geturl(),raw
        except urllib.error.HTTPError as e:
            if e.code in {401,403,429}: raise Blocked("HTTP "+str(e.code)) from None
            raise

class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True); self.links=[]; self.anchor=None; self.scope=0; self.skip=0
        self.meta={}; self.jsonld=[]; self.ld=None; self.text=[]; self.title=[]; self.in_title=False
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag in {"article","main"}: self.scope+=1
        if tag in {"script","style"}: self.skip+=1
        if tag=="script" and a.get("type","").lower()=="application/ld+json": self.ld=[]
        if tag=="title": self.in_title=True
        if tag=="meta":
            key=(a.get("property") or a.get("name") or "").lower()
            if key and a.get("content"): self.meta.setdefault(key,a["content"])
        if tag=="a" and a.get("href"): self.anchor=[a["href"],[],self.scope>0]
    def handle_data(self,data):
        if self.ld is not None: self.ld.append(data)
        if self.skip: return
        if self.in_title: self.title.append(data)
        if self.anchor: self.anchor[1].append(data)
        if self.scope and len(self.text)<4000: self.text.append(data)
    def handle_endtag(self,tag):
        if tag=="a" and self.anchor:
            self.links.append((self.anchor[0]," ".join(" ".join(self.anchor[1]).split()),self.anchor[2]))
            self.anchor=None
        if tag in {"script","style"} and self.skip: self.skip-=1
        if tag=="script" and self.ld is not None:
            try: self.jsonld.append(json.loads("".join(self.ld)))
            except (ValueError,TypeError): pass
            self.ld=None
        if tag=="title": self.in_title=False
        if tag in {"article","main"} and self.scope: self.scope-=1

def parse(raw):
    p=Page(); p.feed(raw.decode("utf-8",errors="replace")); return p

def checked_page(raw):
    p=parse(raw)
    title=" ".join(p.title).strip()
    if CHALLENGE_TITLE.fullmatch(title) or CHALLENGE_TITLE.fullmatch(p.meta.get("og:title","").strip()):
        raise Blocked("Page de contrôle d’accès détectée")
    # Standard challenge-only documents: never attempt solving or retrying them.
    if not p.links and re.search(rb"(?:challenge-platform|cf-chl-|_cf_chl_opt|captcha-delivery)",raw,re.I):
        raise Blocked("Page de contrôle d’accès détectée")
    return p

def safe_link(base,href,canonical):
    try:
        url=canonical(u.urljoin(base,href))
        p=u.urlsplit(url)
        if p.port not in (None,443) or BLOCKED_EXT.search(p.path) or BAD_PATH.search(p.path) or PAGINATION.search(p.path) or NAV_RELEASE.search(p.path): return None
        if any(host(url)==x or host(url).endswith("."+x) for x in SOCIAL): return None
        # Drop arbitrary query params on the recognized public pages.
        path=re.sub(r"/collections/[^/]+/products/","/products/",p.path)
        return u.urlunsplit((p.scheme,p.netloc,path,"",""))
    except (ValueError,TypeError): return None

def catalog_links(page,base,kind,canonical):
    candidates={}; hubs={}
    for href,title,scoped in page.links:
        url=safe_link(base,href,canonical)
        if not url or url==base: continue
        path=u.urlsplit(url).path
        same=host(url)==host(base)
        bc=is_bandcamp(url)
        if kind=="label":
            # Official independent catalogues also use Squarespace, Limited Run,
            # and Magento product paths. Generic merchandise, paging and nav are ignored.
            slovenly=host(base).endswith("slovenly.com") and same and path.endswith(".html") and bool(re.search(r"\b(?:LP|EP|vinyl|CD|7inch|10inch|12inch)\b",title,re.I))
            if (same or bc) and (RELEASE.search(path) or slovenly):
                if not re.search(r"\b(?:subscription|gift card)\b",title,re.I):
                    candidates.setdefault(url,title)
            elif (same and NEW_PAGE.fullmatch(path)) or (bc and path.rstrip("/") in {"","/music"}):
                # Prefer actual catalog links over arbitrary navigation.
                if bc and not path.rstrip("/"): url=url.rstrip("/")+"/music"
                hubs.setdefault(url,title)
        elif same:
            if NEW_PAGE.fullmatch(path): hubs.setdefault(url,title)
            elif (ARTICLE.search(path) or (scoped and len(title)>=24)) and len(title)>=8:
                candidates.setdefault(url,title)
    return candidates,hubs

def objects(obj):
    if isinstance(obj,list):
        for v in obj: yield from objects(v)
    elif isinstance(obj,dict):
        yield obj
        if "@graph" in obj: yield from objects(obj["@graph"])

def metadata(page,hint,url,kind,genres_fn):
    title=page.meta.get("og:title") or page.meta.get("twitter:title") or " ".join(page.title).strip() or hint
    tags=[]; artist=None; release_date=None
    for doc in page.jsonld:
        for obj in objects(doc):
            types=obj.get("@type",[])
            types=[types] if isinstance(types,str) else types
            valid=set(types)&{"MusicAlbum","MusicRecording","Article","NewsArticle","BlogPosting","MusicRelease"}
            if not valid: continue
            if isinstance(obj.get("name"),str): title=obj["name"]
            headline=obj.get("headline")
            if isinstance(headline,str): title=headline
            by=obj.get("byArtist")
            if isinstance(by,dict) and isinstance(by.get("name"),str): artist=by["name"]
            for key in ("genre","keywords"):
                val=obj.get(key)
                if isinstance(val,str): tags.append(val)
                elif isinstance(val,list): tags.extend(v for v in val if isinstance(v,str))
            value=obj.get("datePublished") or obj.get("dateReleased")
            if isinstance(value,str):
                try: release_date=dt.date.fromisoformat(value[:10]).isoformat()
                except ValueError: pass
    text=" ".join([title or "",hint or "",page.meta.get("description",""),page.meta.get("og:description",""),page.meta.get("keywords",""),*tags,*page.text[:4000]])
    g=genres_fn(text)
    if not title or CHALLENGE_TITLE.fullmatch(title.strip()) or NAV_TITLE.fullmatch(title.strip()) or re.search(r"\b(?:404|page not found|access denied|sign in)\b",title,re.I): return None
    if re.search(r"\b(?:t[- ]?shirt|hoodie|tote bag|gift card|merchandise|poster|cassette case|subscription)\b",title,re.I): return None
    if PAGINATION.search(u.urlsplit(url).path) or NAV_RELEASE.search(u.urlsplit(url).path): return None
    if re.search(r"\b(?:hardcore punk|death metal|black metal|metalcore)\b"," ".join(tags+[title]),re.I) and not g: return None
    if not g and kind!="label": return None
    if artist and artist.casefold() not in title.casefold(): title=artist+" — "+title
    # Label releases without genre data are useful RAW leads, not verified post-punk.
    return {"title":title[:300],"published":release_date,"genres":g}

def collect_catalog(row,fetch,canonical,genres_fn,already_seen,per_source=6):
    """Inspect one catalogue and up to two advertised hubs, then bounded item pages.
    Returns metadata only; no audio or artwork is fetched."""
    base=row.get("web_url") or row["url"]; kind=row["kind"]
    if is_bandcamp(base) and u.urlsplit(base).path.rstrip("/")=="": base=base.rstrip("/")+"/music"
    final,raw=fetch(base); p=checked_page(raw)
    items,hubs=catalog_links(p,final,kind,canonical)
    for url in list(hubs)[:2]:
        if url==final: continue
        try:
            target,data=fetch(url); more,_=catalog_links(checked_page(data),target,kind,canonical)
            for k,v in more.items(): items.setdefault(k,v)
        except (OSError,ValueError,RuntimeError): continue
    results=[]; observations=[]; errors=[]; attempted=0
    for url,hint in items.items():
        if already_seen(url): continue
        if attempted>=per_source: break
        attempted+=1
        try:
            final_item,data=fetch(url)
            if host(final_item)!=host(url): raise Blocked("Redirection hors du site de la sortie")
            if NEW_PAGE.fullmatch(u.urlsplit(final_item).path) or final_item.rstrip("/")==final.rstrip("/"):
                observations.append((url,"ignored")); continue
            info=metadata(checked_page(data),hint,final_item,kind,genres_fn)
            observations.append((url,"raw" if info else "ignored"))
            if info: results.append((canonical(final_item),info))
        except (OSError,ValueError,RuntimeError) as e:
            errors.append({"url":url,"error":str(e)[:180] if isinstance(e,Blocked) else type(e).__name__,"blocked":isinstance(e,Blocked)})
            if isinstance(e,Blocked): observations.append((url,"blocked"))
    return {"leads":results,"observations":observations,"links_found":len(items),"attempted":attempted,"item_errors":errors,"page":final}
