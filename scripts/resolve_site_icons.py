"""Resolve public site favicons at build time; visitors never contact a favicon provider."""
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
from urllib.parse import urlparse, urljoin
from urllib.request import build_opener, HTTPRedirectHandler, Request
import base64, ipaddress, json, re, socket, sys
from PIL import Image, ImageOps

Image.MAX_IMAGE_PIXELS = 4_000_000
LIMIT = 1_000_000
def safe(url):
    p=urlparse(url)
    if p.scheme!="https" or not p.hostname or p.username or p.password or p.port not in (None,443):
        raise ValueError("Only public HTTPS")
    for addr in socket.getaddrinfo(p.hostname,443,type=socket.SOCK_STREAM):
        if not ipaddress.ip_address(addr[4][0]).is_global:
            raise ValueError("Non-public address")
    return url
class Redirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        safe(newurl)
        return super().redirect_request(req,fp,code,msg,headers,newurl)
opener=build_opener(Redirect())
def get(url):
    with opener.open(Request(safe(url),headers={"User-Agent":"Post-Punk Daily favicon resolver/1.0","Accept":"*/*"}),timeout=5) as r:
        return r.read(LIMIT+1),r.geturl()
class Icons(HTMLParser):
    def __init__(self):
        super().__init__();self.icons=[]
    def handle_starttag(self,tag,attrs):
        if tag!="link":return
        a=dict(attrs)
        rel=a.get("rel","").lower().split()
        href=a.get("href","")
        if href and any(x=="icon" or x.startswith("apple-touch-icon") for x in rel):
            score=2 if "apple-touch-icon" in rel else 1
            if a.get("type","")=="image/svg+xml" or href.lower().split("?")[0].endswith(".svg"):score=-1
            self.icons.append((score,href))
def image(url):
    raw,_=get(url)
    if len(raw)>LIMIT:raise ValueError("Oversized icon")
    with Image.open(BytesIO(raw)) as im:
        if im.format not in {"PNG","ICO","JPEG","WEBP","GIF"}:raise ValueError("Unsupported icon")
        if im.width<8 or im.height<8:raise ValueError("Too small")
        im=im.convert("RGBA")
        im.thumbnail((48,48),Image.Resampling.LANCZOS)
        opaque=[(r+g+b)/3 for r,g,b,a in im.getdata() if a>180]
        bg=(30,30,30,255) if opaque and sum(opaque)/len(opaque)>220 else (255,255,255,255)
        out=Image.new("RGBA",(64,64),bg)
        out.alpha_composite(im,((64-im.width)//2,(64-im.height)//2))
        buf=BytesIO();out.convert("RGB").save(buf,"PNG",optimize=True)
        return "data:image/png;base64,"+base64.b64encode(buf.getvalue()).decode("ascii")
def find(item):
    host,url=item
    root="https://"+host+"/"
    candidates=[]
    # Inspect the actual source first, then try the host's default favicon.
    try:
        raw,final=get(url);parser=Icons();parser.feed(raw.decode("utf-8","replace"))
        candidates=[urljoin(final,v) for score,v in sorted(parser.icons,reverse=True) if score>=0]
    except Exception:pass
    candidates=list(dict.fromkeys(candidates+[root+"favicon.ico",root+"apple-touch-icon.png"]))[:4]
    for u in candidates:
        try:return host,image(u)
        except Exception:pass
    return host,None

def collect(html):
    def literal(name,default):
        m=re.search(r"const "+name+r"=(\[[\s\S]*?\]|\{[\s\S]*?\});",html)
        return json.loads(m.group(1)) if m else default
    bands=literal("bands",[]);socials=literal("verifiedSocials",{});old=literal("artistSocials",{});sources=literal("verifiedSources",{})
    urls=[]
    for b in bands:
        l={**old.get(b["id"],{}),**b.get("socials",{}),**socials.get(b["id"],{})}
        urls.extend([l.get("web"),l.get("links"),l.get("apple")])
        ss=sources.get(b["id"],[])+b.get("sources",[])
        urls.extend(s.get("url") for s in ss)
        if not ss:urls.extend([b.get("infoUrl"),b.get("source"),(b.get("photo") or {}).get("source")])
    result={}
    for url in urls:
        if not isinstance(url,str):continue
        p=urlparse(url)
        if p.scheme=="https" and p.hostname:result.setdefault(p.hostname,url)
    return result

def collect_registry(html):
    match=re.search(r"const groups=(\[[\s\S]*?\]);",html)
    if not match:raise RuntimeError("Missing sources registry")
    hosts={}
    for group in json.loads(match.group(1)):
        for item in group["items"]:
            url=item.get("url")
            if isinstance(url,str):
                p=urlparse(url)
                if p.scheme=="https" and p.hostname:hosts.setdefault(p.hostname,url)
    return hosts

def main():
    root=Path(sys.argv[1]) if len(sys.argv)>1 else Path("public")
    index=root/"index.html";cache=root/"data/site-icons.json"
    html=index.read_text(encoding="utf-8")
    registry=root/"sources/index.html"
    registry_html=registry.read_text(encoding="utf-8") if registry.exists() else None
    artist_hosts=collect(html);source_hosts=collect_registry(registry_html) if registry_html else {}
    hosts={**artist_hosts,**source_hosts};saved=json.loads(cache.read_text()) if cache.exists() else {}
    saved={k:v for k,v in saved.items() if k in hosts and isinstance(v,str) and v.startswith("data:image/png;base64,")}
    with ThreadPoolExecutor(max_workers=8) as ex:
        for host,icon in ex.map(find,[(k,v) for k,v in hosts.items() if k not in saved]):
            if icon:saved[host]=icon
            print("PPD favicon",host,"resolved" if icon else "generic fallback",flush=True)
    cache.parent.mkdir(parents=True,exist_ok=True)
    cache.write_text(json.dumps(saved,sort_keys=True,separators=(",",":"))+"\n",encoding="utf-8")
    updated,n=re.subn(r"const siteFavicons=\{[^\n]*\};",lambda _: "const siteFavicons="+json.dumps({k:v for k,v in saved.items() if k in artist_hosts},sort_keys=True,separators=(",",":"))+";",html,count=1)
    if n!=1:raise RuntimeError("Missing favicon placeholder")
    index.write_text(updated,encoding="utf-8")
    if registry_html is not None:
        placeholder="const sourceFavicons={};"
        if registry_html.count(placeholder)!=1:raise RuntimeError("Missing source favicon placeholder")
        local_icons={k:v for k,v in saved.items() if k in source_hosts}
        registry.write_text(registry_html.replace(placeholder,"const sourceFavicons="+json.dumps(local_icons,sort_keys=True,separators=(",",":"))+";",1),encoding="utf-8")
    print("Favicons:",len(saved),"/",len(hosts),flush=True)
if __name__=="__main__":main()
