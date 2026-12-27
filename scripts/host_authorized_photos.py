"""Mirror only the exact authorized artist photos into GitHub Pages build output."""
import hashlib
import io
import json
import re
import sys
import urllib.request
from urllib.parse import urlsplit
from pathlib import Path
from PIL import Image

BASE="https://post-punk-daily.deghorain.com/"
LIMIT=32_000_000  # This downloader runs only for exact authorized photos.
FORMATS={"JPEG":("image/jpeg","jpg"),"PNG":("image/png","png"),"WEBP":("image/webp","webp")}
def https(url):
    try:
        p=urlsplit(url)
        return p.scheme=="https" and bool(p.hostname) and not p.username and not p.password
    except (TypeError,ValueError):
        return False

def fetch(url):
    if not https(url): raise ValueError("Invalid source URL")
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 (compatible; Post-Punk-Daily/1.0)","Accept":"image/jpeg,image/png,image/webp","Accept-Encoding":"identity"})
    with urllib.request.urlopen(req,timeout=20) as r:
        if r.status!=200 or not https(r.url): raise ValueError("Invalid response")
        return r.read(LIMIT+1),r.headers.get_content_type()

def image_extension(data,mime):
    if not 0<len(data)<=LIMIT: raise ValueError("Invalid image size")
    with Image.open(io.BytesIO(data)) as im:
        if im.format not in FORMATS or (FORMATS[im.format][0]!=mime and mime not in ("application/octet-stream","image/jpg")) or min(im.size)<160 or im.width*im.height>40_000_000:
            raise ValueError("Invalid image format or dimensions")
        ext=FORMATS[im.format][1]
        im.verify()
    return ext

def serialize(obj):
    out=json.dumps(obj,ensure_ascii=False,separators=(",",":"))
    for c in "<>&;":
        out=out.replace(c,"\\u%04x"%ord(c))
    return out

def host(root,rights,retrieve=fetch):
    path=root/"index.html";html=path.read_text(encoding="utf-8")
    bmatch=re.search(r"const bands=(\[[\s\S]*?\]);",html)
    pmatch=re.search(r"const photos=(\{[\s\S]*?\});const photo=",html)
    if not bmatch or not pmatch: raise ValueError("Missing catalogue")
    bands=json.loads(bmatch[1]);photos=json.loads(pmatch[1]);report={}
    for b in bands:
        slug=b["id"]
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*",slug): raise ValueError("Invalid artist ID")
        p=b.get("photo") or photos.get(slug)
        if not p or not p.get("url"): continue
        url=p["url"]
        rows=[r for r in rights if r.get("artist")==slug and r.get("url")==url and r.get("source")==p.get("source") and r.get("credit")==p.get("credit")]
        if len(rows)!=1: continue
        row=rows[0]
        if row.get("status")!="authorized" or not isinstance(row.get("permission_evidence"),str) or not row["permission_evidence"].strip() or row.get("local_hosting") is False:
            continue
        if not https(url): continue
        try:
            if url.startswith(BASE):
                name=url.removeprefix(BASE+"data/artist-photos/") if url.startswith(BASE+"data/artist-photos/") else ""
                local=re.fullmatch(r"([a-z0-9]+(?:-[a-z0-9]+)*)-([a-f0-9]{16})\.(jpg|png|webp)",name)
                if not local or local[1]!=slug: raise ValueError("Invalid local photo path")
                dest=root/"data/artist-photos"/name
                if dest.stat().st_size>LIMIT: raise ValueError("Invalid image size")
                data=dest.read_bytes()
                if hashlib.sha256(data).hexdigest()[:16]!=local[2]: raise ValueError("Local photo hash mismatch")
                if row.get("sha256") and hashlib.sha256(data).hexdigest()!=row["sha256"]: raise ValueError("Original photo hash mismatch")
                mime=next(kind for kind,ext in FORMATS.values() if ext==local[3])
            else:
                data,mime=retrieve(url)
            ext=image_extension(data,mime)
            digest=hashlib.sha256(data).hexdigest()
            rel="data/artist-photos/"+slug+"-"+digest[:16]+"."+ext
            dest=root/rel;dest.parent.mkdir(parents=True,exist_ok=True)
            if not url.startswith(BASE): dest.write_bytes(data)
            p["originalUrl"]=url;p["url"]=BASE+rel
            canonical_mime=next(kind for kind,extension in FORMATS.values() if extension==ext)
            report[slug]={"url":p["url"],"source_url":url,"sha256":digest,"bytes":len(data),"type":canonical_mime}
            print("Hosted authorized photo:",slug)
        except Exception:
            if url.startswith(BASE): raise
            print("::warning::"+slug+": authorized photo could not be mirrored; remote link retained")
    for match,obj in sorted([(bmatch,bands),(pmatch,photos)],key=lambda x:x[0].start(1),reverse=True):
        html=html[:match.start(1)]+serialize(obj)+html[match.end(1):]
    path.write_text(html,encoding="utf-8")
    (root/"data").mkdir(exist_ok=True)
    (root/"data/photo-hosting.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print("Hosted",len(report),"authorized artist photo(s).")
    return report

def verify(root,live=False,retrieve=fetch):
    report=json.loads((root/"data/photo-hosting.json").read_text(encoding="utf-8"))
    for slug,row in report.items():
        url=row["url"]
        if not url.startswith(BASE+"data/artist-photos/"+slug+"-"): raise ValueError("Invalid hosted photo URL")
        data,mime=retrieve(url) if live else ((root/url.removeprefix(BASE)).read_bytes(),row["type"])
        if hashlib.sha256(data).hexdigest()!=row["sha256"] or len(data)!=row["bytes"] or mime!=row["type"]:
            raise ValueError("Hosted photo integrity failure: "+slug)
        image_extension(data,mime)
    print("Verified",len(report),"hosted photos", "online" if live else "in build")

if __name__=="__main__":
    if "--verify-live" in sys.argv: verify(Path("public"),live=True)
    else:
        host(Path("public"),json.loads(Path("docs/photo-rights.json").read_text(encoding="utf-8")))
        verify(Path("public"))
