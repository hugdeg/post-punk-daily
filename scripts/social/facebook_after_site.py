"""Publish one newly deployed discovery on Facebook; fail closed, no historical replay."""
import datetime as dt
import json
import os
import re
import subprocess
import sys
from urllib.parse import urlsplit, parse_qsl, urlencode, urlunsplit, urljoin
from pathlib import Path
from zoneinfo import ZoneInfo
from catalog import BASE, catalog
from publish import request, required, meta_id, WORKER, Transport
from facebook_pythies_once import confirm_photo
from facebook_static_caravan_once import PAGE, read_graph, run
from publish import publish_facebook, OPENER, GRAPH
from urllib.request import Request
import time

START = "2026-12-26"
OIDC_AUDIENCE = "urn:ppd:facebook:ledger:v1"

def github_id_token():
    url = urlsplit(required("ACTIONS_ID_TOKEN_REQUEST_URL"))
    host = url.hostname or ""
    if url.scheme != "https" or not host.endswith(".actions.githubusercontent.com") or url.username or url.password or url.port not in (None,443) or url.fragment:
        raise ValueError("Invalid OIDC issuer URL")
    params = [(k,v) for k,v in parse_qsl(url.query,keep_blank_values=True) if k != "audience"]
    params.append(("audience", OIDC_AUDIENCE))
    result = request(urlunsplit((url.scheme,url.netloc,url.path,urlencode(params),"")),token=required("ACTIONS_ID_TOKEN_REQUEST_TOKEN"))
    token = result.get("value") if isinstance(result,dict) else None
    if not isinstance(token,str) or not 100<len(token)<=16000 or not re.fullmatch(r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+",token):
        raise ValueError("Invalid OIDC token")
    return token

class GitHubLedger:
    def call(self,action,**kw):
        # Only read-only calls can safely retry an unavailable upstream.
        # Claims and writes must never be replayed automatically.
        attempts = 3 if action in ("probe", "pending_site") else 1
        for attempt in range(attempts):
            try:
                return request(WORKER,dict(action=action,**kw),extra={"X-PPD-OIDC":github_id_token()})
            except Transport as exc:
                transient = exc.status is None or exc.status in (408,429) or 500 <= exc.status < 600
                if not transient or attempt+1 == attempts:
                    raise
                print("Facebook recovery: retrying read-only " + action)
                time.sleep(2**attempt)

def push_explicit_artist(message):
    # A narrowly scoped one-off request from the authorized main-branch commit.
    lines=[x for x in message.splitlines() if x.startswith("PPD-Facebook-Artist:")]
    if not lines:
        return ""
    if len(lines)!=1 or not re.fullmatch(r"PPD-Facebook-Artist: [a-z0-9]+(?:-[a-z0-9]+)*",lines[0]) or len(lines[0].split(": ",1)[1])>100:
        raise ValueError("Invalid explicit Facebook request")
    return lines[0].split(": ",1)[1]

def candidates(local, event, previous, explicit, today):
    if event == "push" and explicit:
        items = [a for a in local if a["id"] == explicit]
        if len(items)!=1 or any(a["id"] not in previous and a["id"]!=explicit for a in local):
            raise ValueError("Ambiguous one-off Facebook request")
    elif event == "push":
        items = [a for a in local if a["id"] not in previous]
        # An earlier push can add the artist but fail before deployment. A
        # subsequent repair push must still process that same day's artist;
        # the persistent ledger refuses replay of published/uncertain/sending
        # or blocked entries. No historical fallback on schedules or later days.
        if not items:
            items = [a for a in local if a["date"] == today and a["id"] in previous]
    elif event == "workflow_dispatch" and explicit:
        items = [a for a in local if a["id"] == explicit]
        if len(items) != 1:
            raise ValueError("Unknown explicit artist")
    else:
        return []
    items = [a for a in items if START <= a["date"] <= today]
    if len(items) > 1:
        raise ValueError("Multiple new artists; review required")
    return items

def previous_ids(sha):
    if not re.fullmatch(r"[a-f0-9]{40}", sha or "") or sha == "0"*40:
        raise ValueError("Missing previous commit")
    html = subprocess.check_output(["git","show",sha+":index.html"], text=True)
    literal = re.search(r"const bands=(\[[\s\S]*?\]);", html)
    if not literal: raise ValueError("Missing previous catalog")
    return {entry["id"] for entry in json.loads(literal[1])}

def check_live(a, live):
    def stable(x): return {k:v for k,v in x.items() if k != "whatsapp"}
    matches = [x for x in live if x.get("id") == a["id"]]
    if len(matches) != 1 or stable(matches[0]) != stable(a):
        raise ValueError("Live artist mismatch")

def approved_photo(a, rights, info):
    """Eligible authentic site photo; rights status is tracked but pending is not a Facebook gate.
    Editorial instruction 30/12/2026: publish the verified credited photo without
    waiting for the photographer's response. Never treat pending as a licence,
    copy it into the site repository, or use a generated substitute.
    """
    if info.get("kind") != "photo":
        return None
    source = info.get("source_url")
    digest = info.get("sha256","")
    hosted = isinstance(source,str) and re.fullmatch(r"[a-f0-9]{64}",digest or "") and any(info.get("url")==BASE+"data/artist-photos/"+a["id"]+"-"+digest[:16]+"."+ext for ext in ("jpg","png","webp"))
    def usable(row):
        if row.get("artist")!=a["id"] or not isinstance(row.get("credit"),str) or not row["credit"].strip():
            return False
        social=row.get("facebook")
        if row.get("status")=="authorized" and isinstance(social,dict) and isinstance(social.get("permission_evidence"),str) and social["permission_evidence"].strip() and (social.get("url")==info.get("url") or (hosted and row.get("url")==source and social.get("url")==source)):
            return True
        # The public URL must exactly match the actual site photo; no pending
        # local replica, missing provenance, or rejected/withdrawn permission.
        parsed=urlsplit(str(row.get("source") or ""))
        photo_url=urlsplit(str(row.get("url") or ""))
        return ((row.get("status")=="pending_editor_approved" and row.get("permission_evidence") is None or row.get("status")=="authorized")
                and not (isinstance(social,dict) and social.get("status") in ("refused","withdrawn"))
                and row.get("url")==info.get("url") and not str(row.get("url","")).startswith(BASE)
                and parsed.scheme=="https" and bool(parsed.hostname) and not parsed.username and not parsed.password
                and photo_url.scheme=="https" and bool(photo_url.hostname) and not photo_url.username and not photo_url.password)
    rows = [r for r in rights if usable(r)]
    if len(rows)!=1: return None
    return dict(a, image=info["url"], text=a["text"]+"\n\nPhoto : "+rows[0]["credit"])

def verify_asset(a, info):
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    from whatsapp_previews import fetch, image_info, verify_page, share_url, MAX_BYTES
    verify_page(fetch(share_url(a["id"],info),2_000_000)[0],a["url"],info)
    actual=image_info(*fetch(info["url"],MAX_BYTES))
    if any(actual[k]!=info[k] for k in ("type","width","height","sha256","bytes")):
        raise ValueError("Published photo changed")

# Facebook accepts a larger photo than WhatsApp. Never take the OG card as
# evidence of what is displayed on an artist's actual page.
FACEBOOK_PHOTO_LIMIT = 4_000_000

def public_asset(url, limit, content_types):
    parsed=urlsplit(url)
    if parsed.scheme!="https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Invalid public asset")
    req=Request(url,headers={"User-Agent":"Mozilla/5.0 (compatible; Post-Punk-Daily/1.0)","Accept-Encoding":"identity","Cache-Control":"no-cache"})
    with OPENER.open(req,timeout=20) as response:
        mime=response.headers.get_content_type()
        data=response.read(limit+1)
        if response.status!=200 or mime not in content_types or not 0<len(data)<=limit:
            raise ValueError("Invalid public response")
        return data,mime

def displayed_photo(a, html):
    from html.parser import HTMLParser
    class Page(HTMLParser):
        def __init__(self):
            super().__init__()
            self.canonical=[]
            self.artist=False
            self.images=[]
            self.credits=[]
        def handle_starttag(self, tag, attrs):
            x=dict(attrs)
            if tag=="link" and x.get("rel")=="canonical":
                self.canonical.append(x.get("href"))
            if tag=="article":
                self.artist=x.get("id")==a["id"]
            if self.artist and tag=="img" and "artist-photo" in x.get("class","").split():
                self.images.append(x.get("src"))
            if self.artist and tag=="a" and "photo-credit" in x.get("class","").split():
                self.credits.append(x.get("href"))
        def handle_endtag(self,tag):
            if tag=="article": self.artist=False
    page=Page()
    page.feed(html)
    if page.canonical!=[a["url"]] or len(page.images)!=1 or len(page.credits)!=1:
        raise ValueError("Missing canonical artist photo")
    bands=json.loads(re.search(r"const bands=(\[[\s\S]*?\]);",html)[1])
    photos=json.loads(re.search(r"const photos=(\{[\s\S]*?\});const photo=",html)[1])
    band=next(b for b in bands if b["id"]==a["id"])
    photo=band.get("photo") or photos.get(a["id"]) or {}
    url=urljoin(BASE,photo.get("url") or "")
    if (url==BASE or url!=urljoin(BASE,page.images[0] or "") or photo.get("source")!=page.credits[0] or
        photo.get("editorial_only") is True or not photo.get("credit") or url.startswith(BASE+"data/social/")):
        raise ValueError("Actual site photo mismatch")
    return photo,url

def actual_photo(a, rights):
    import hashlib, io
    from PIL import Image
    html=public_asset(a["url"],2_000_000,{"text/html"})[0].decode("utf-8")
    photo,url=displayed_photo(a,html)
    data,mime=public_asset(url,FACEBOOK_PHOTO_LIMIT,{"image/jpeg","image/png"})
    with Image.open(io.BytesIO(data)) as im:
        if {"JPEG":"image/jpeg","PNG":"image/png"}.get(im.format)!=mime or min(im.size)<160 or im.width*im.height>40_000_000:
            raise ValueError("Invalid Facebook photo")
        im.verify()
    info=dict(kind="photo",url=url,sha256=hashlib.sha256(data).hexdigest(),type=mime,bytes=len(data))
    if photo.get("originalUrl"): info["source_url"]=photo["originalUrl"]
    matched=[r for r in rights if r.get("credit")==photo["credit"] and r.get("source")==photo["source"]]
    return approved_photo(a,matched,info),info

def dispatch(a, photo, info, ledger, verify=verify_asset, send=confirm_photo, send_link=None):
    common=dict(artist_id=a["id"],network="facebook")
    try:
        record=ledger.call("prepare",**common,artist_name=a["name"],discovery_date=a["date"],
                           message=(photo or a)["text"])
    except Exception as exc:
        # A previous safe wait may have registered only the uncredited base
        # caption. Reuse that exact row; do not reset attempts or claims.
        from publish import Transport
        if not photo or not isinstance(exc,Transport) or exc.status!=409: raise
        record=ledger.call("prepare",**common,artist_name=a["name"],discovery_date=a["date"],message=a["text"])
    if record["state"]!="pending": return record["state"]
    if photo is None:
        print("Facebook: pending — no verified authentic website photograph; no Meta write.")
        return "pending"
    claim=ledger.call("claim_site",**common,site_url=a["url"])
    if not claim.get("claim"): return claim["state"]
    remote=None
    try:
        if meta_id("PPD_FB_PAGE_ID")!=PAGE: raise ValueError("Wrong Page")
        token=required("PPD_FB_TOKEN")
    except Exception:
        state,code="blocked","facebook_configuration"
    else:
        try:
            verify(a,info)
        except Exception:
            state,code="blocked","website_photo_unverified"
        else:
            try:
                result=send(photo,token)
                state,code=result["state"],result["code"]
                if state=="published": remote=result["remote_id"]
                elif state=="retry": state="blocked"
            except Exception:
                state,code="uncertain","unexpected_failure"
    return ledger.call("finish",**common,claim=claim["claim"],state=state,
                       code=code,remote_id=remote)["state"]

def website_photo_url(artist):
    html=Path("index.html").read_text(encoding="utf-8")
    bands=json.loads(re.search(r"const bands=(\[[\s\S]*?\]);",html)[1])
    photos=json.loads(re.search(r"const photos=(\{[\s\S]*?\});const photo=",html)[1])
    band=next(b for b in bands if b["id"]==artist)
    photo=band.get("photo") or photos.get(artist) or {}
    return urljoin(BASE,photo.get("url") or "")

# One explicitly authorized replacement, scoped to this exact previous post and photo.
REPLACE_ARTIST="barrio-dinamita-alicante"
REPLACE_OLD="1480505201818687_122107664523590822"
REPLACE_SHA="2206f3d22e452f3bc86060e4fb620108c29247230be43d1f26afe0ef7ac119b2"
REPLACE_MARKER="PPD-Facebook-Replace: "+REPLACE_OLD
def replace_barrio(a,photo,info,token):
    if (a["id"]!=REPLACE_ARTIST or a["date"]!="2026-12-29" or
        os.environ.get("GITHUB_EVENT_NAME")!="push" or os.environ.get("GITHUB_RUN_ATTEMPT")!="1" or
        not photo or info.get("sha256")!=REPLACE_SHA or photo["image"]!=website_photo_url(a["id"])):
        raise ValueError("Replacement guard")
    verify_asset(a,info)
    old=read_graph(REPLACE_OLD+"?fields=id,message,attachments{type,media}",token)
    if str(old.get("id"))!=REPLACE_OLD or a["url"] not in (old.get("message") or ""):
        raise ValueError("Old post mismatch")
    feed=read_graph(PAGE+"/posts?fields=id,message,permalink_url&limit=50",token)
    matches=[p for p in feed["data"] if a["url"] in (p.get("message") or "")]
    if len(matches)!=1 or str(matches[0]["id"])!=REPLACE_OLD:
        raise ValueError("Possible duplicate; manual review required")
    # Upload once. No substitute image and no retry on uncertain POST.
    remote=publish_facebook(photo)
    if remote==REPLACE_OLD: raise ValueError("Unexpected post ID")
    print("PPD_REPLACEMENT_SENT "+remote)
    confirmed=False
    for _ in range(6):
        try:
            details=read_graph(remote+"?fields=id,message,permalink_url,attachments{type,media}",token)
            confirmed=(str(details.get("id"))==remote and a["url"] in (details.get("message") or "") and
                any(x.get("type")=="photo" and x.get("media",{}).get("image",{}).get("src") for x in details.get("attachments",{}).get("data",[])))
            if confirmed: break
        except Exception: pass
        time.sleep(5)
    if not confirmed: raise ValueError("New photo not confirmed; old post retained")
    print("PPD_REPLACEMENT_PHOTO_CONFIRMED "+remote)
    # Remove the old link-only post only after the new image post is confirmed.
    version=required("PPD_META_VERSION")
    if not re.fullmatch(r"v\d{1,2}\.\d",version): raise ValueError("Graph version")
    req=Request(GRAPH+version+"/"+REPLACE_OLD,method="DELETE",
                headers={"Authorization":"Bearer "+token,"Accept":"application/json"})
    with OPENER.open(req,timeout=25) as response:
        if json.loads(response.read(100000)).get("success") is not True: raise ValueError("Old deletion unconfirmed")
    remaining=read_graph(PAGE+"/posts?fields=id,message,permalink_url&limit=50",token)
    matches=[p for p in remaining["data"] if a["url"] in (p.get("message") or "")]
    if len(matches)!=1 or str(matches[0]["id"])!=remote: raise ValueError("Replacement feed unconfirmed")
    print("PPD_REPLACEMENT_CONFIRMED "+remote)
    return 0

def recover_pending():
    ledger=GitHubLedger()
    if ledger.call("probe")!={"ok":True,"credential":"github-oidc"}: raise ValueError("OIDC probe failed")
    ids=ledger.call("pending_site").get("artists")
    if not isinstance(ids,list) or len(ids)>4 or len(set(ids))!=len(ids) or any(not isinstance(x,str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*",x) for x in ids):
        raise ValueError("Invalid pending sites")
    if not ids:
        print("Facebook recovery: no pending verified site publication.")
        return 0
    local={x["id"]:x for x in catalog()}
    live=request(BASE+"data/social-publications.json")
    rights=json.loads(Path("docs/photo-rights.json").read_text())
    if meta_id("PPD_FB_PAGE_ID")!=PAGE or str(read_graph("me?fields=id",required("PPD_FB_TOKEN")).get("id",""))!=PAGE:
        raise ValueError("Wrong Page")
    failed=False
    for artist in ids:
        try:
            a=local[artist]
            check_live(a,live)
            try:
                photo,info=actual_photo(a,rights)
            except Exception:
                photo,info=None,{}
            state=dispatch(a,photo,info,ledger,verify=lambda *_:None)
            print("Facebook recovery — "+artist+": "+state)
            failed |= state!="published"
        except Exception as exc:
            print("Facebook recovery — "+artist+": deferred ("+type(exc).__name__+")")
            failed=True
    return int(failed)

def main():
    if os.environ.get("GITHUB_REPOSITORY")!="hugdeg/post-punk-daily" or os.environ.get("GITHUB_REF")!="refs/heads/main":
        raise ValueError("Repository guard")
    event=os.environ.get("GITHUB_EVENT_NAME")
    if event=="schedule": return recover_pending()
    previous=previous_ids(os.environ.get("PPD_BEFORE")) if event=="push" else set()
    message=subprocess.check_output(["git","log","-1","--format=%B"],text=True) if event=="push" else ""
    explicit=push_explicit_artist(message) if event=="push" else os.environ.get("PPD_ARTIST")
    items=candidates(catalog(),event,previous,explicit,dt.datetime.now(ZoneInfo("Europe/Paris")).date().isoformat())
    if not items:
        print("Facebook: no new discovery; no external write.")
        return 0
    a=items[0]
    check_live(a,request(BASE+"data/social-publications.json"))
    rights=json.loads(Path("docs/photo-rights.json").read_text())
    if REPLACE_MARKER in message.splitlines():
        # Preserve the exact digest guard on the retired, one-off replacement.
        info=request(BASE+"data/whatsapp-previews.json")[a["id"]]
        photo=approved_photo(a,rights,info) if info.get("url")==website_photo_url(a["id"]) else None
    else:
        try:
            photo,info=actual_photo(a,rights)
        except Exception as exc:
            print("Facebook: site photograph not verified ("+type(exc).__name__+"); pending, no Meta write.")
            photo,info=None,{}
    # Prove the federated trust before any ledger mutation. A pending rights
    # decision does not delay a verified authentic site photograph.
    ledger=GitHubLedger()
    try:
        if ledger.call("probe")!={"ok":True,"credential":"github-oidc"}:
            raise ValueError("OIDC probe failed")
    except Exception:
        print("Facebook: GitHub OIDC authentication probe failed; no ledger or Meta write.",file=sys.stderr)
        return 1
    print("Facebook: GitHub OIDC ledger authenticated.")
    # Read-only verification before any attempt, regardless of permission status.
    try:
        if meta_id("PPD_FB_PAGE_ID")!=PAGE or str(read_graph("me?fields=id",required("PPD_FB_TOKEN")).get("id",""))!=PAGE:
            raise ValueError("Wrong Page")
    except Exception:
        print("Facebook: read-only Page authentication failed; no write.",file=sys.stderr)
        return 1
    print("Facebook: Page token authenticated by read-only GET.")
    if REPLACE_MARKER in message.splitlines():
        return replace_barrio(a,photo,info,required("PPD_FB_TOKEN"))
    state=dispatch(a,photo,info,ledger,verify=lambda *_:None) # actual_photo checked before claim
    msg=f"Facebook — {a['id']}: {state}"
    print(msg)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"],"a") as out: out.write(msg+"\n")
    return 0 if state=="published" else 1

if __name__=="__main__":
    try: sys.exit(main())
    except Exception:
        print("Facebook: stopped; inspect private ledger and configuration before manual review.",file=sys.stderr)
        sys.exit(1)
