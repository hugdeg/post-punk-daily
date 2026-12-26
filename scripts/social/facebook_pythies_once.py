"""One explicitly authorized Pythies Facebook photo; never scheduled or retried."""
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
from urllib.request import Request
from zoneinfo import ZoneInfo
from catalog import BASE, catalog
from publish import OPENER, request, meta_id, required, publish_facebook
from facebook_static_caravan_once import PAGE, read_graph, run, result

ARTIST = "pythies-paris"
DAY = "2026-12-26"
AUTH = ARTIST + ":" + DAY + ":facebook"
PHOTO_PATH = "data/whatsapp-photos/pythies-paris.jpg"
PHOTO_BLOB = "87ebb5839159b24fd5e39af3de66454b2814fc23"
CREDIT = "Photo promotionnelle : © Pythies Lise L promo · Mudwaves."

def git_blob(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest()

def select_artist(local, live, photo):
    items = [a for a in local if a["id"] == ARTIST and a["date"] == DAY]
    if not isinstance(live,list):
        raise ValueError("Invalid live manifest")
    matches=[a for a in live if isinstance(a,dict) and a.get("id")==ARTIST]
    # The generated WhatsApp link gains preview/version/UTM parameters at build time.
    # Require exact parity for every other catalog field, including the Facebook caption and URL.
    if len(items)!=1 or len(matches)!=1 or {k:v for k,v in items[0].items() if k!="whatsapp"}!={k:v for k,v in matches[0].items() if k!="whatsapp"}:
        raise ValueError("Deployed discovery does not match")
    if git_blob(photo) != PHOTO_BLOB or not photo.startswith(b"\xff\xd8"):
        raise ValueError("Approved photo does not match")
    a = dict(items[0])
    a["image"] = BASE + PHOTO_PATH
    a["text"] = a["text"] + "\n\n" + CREDIT
    return a

def check_assets(a):
    for key, ctype in (("url","text/html"),("image","image/jpeg")):
        req=Request(a[key],headers={"User-Agent":"Post-Punk-Daily/1"})
        with OPENER.open(req,timeout=25) as resp:
            body=resp.read(4_000_001)
            if resp.status!=200 or resp.headers.get_content_type()!=ctype or len(body)>4_000_000:
                raise ValueError("Invalid live asset")
        if key=="url" and b"Pythies" not in body:
            raise ValueError("Incorrect artist page")
        if key=="image" and git_blob(body)!=PHOTO_BLOB:
            raise ValueError("Live photo differs from approved image")

def confirm_photo(a,token,query=read_graph,send=publish_facebook):
    outcome=run(a,token,query,send)
    if outcome["state"]!="published":
        return outcome
    if outcome["code"]=="verified_existing":
        return result("uncertain","existing_post_review_required",outcome["remote_id"],outcome.get("permalink"))
    try:
        details=query(outcome["remote_id"]+"?fields=id,message,attachments{type,media}",token)
        attachments=details.get("attachments",{}).get("data",[])
        photo=any(x.get("type")=="photo" and x.get("media",{}).get("image",{}).get("src") for x in attachments)
        if str(details.get("id",""))!=outcome["remote_id"] or a["url"] not in (details.get("message") or "") or not photo:
            raise ValueError("Photo attachment unconfirmed")
    except Exception:
        return result("uncertain","published_photo_not_verified",outcome["remote_id"],outcome.get("permalink"))
    outcome["code"]="confirmed_fb_photo"
    return outcome

def main():
    try:
        if os.environ.get("GITHUB_REPOSITORY")!="hugdeg/post-punk-daily" or os.environ.get("GITHUB_REF")!="refs/heads/main" or os.environ.get("GITHUB_EVENT_NAME")!="push" or os.environ.get("GITHUB_RUN_ATTEMPT")!="1" or os.environ.get("PPD_ONEOFF_AUTHORIZED")!=AUTH:
            raise ValueError("One-off guard")
        if dt.datetime.now(ZoneInfo("Europe/Paris")).date().isoformat()!=DAY or meta_id("PPD_FB_PAGE_ID")!=PAGE:
            raise ValueError("Date or Page guard")
        token=required("PPD_FB_TOKEN")
        a=select_artist(catalog(),request(BASE+"data/social-publications.json"),Path(PHOTO_PATH).read_bytes())
        check_assets(a)
    except Exception:
        outcome=result("blocked","configuration_or_live_photo_mismatch")
    else:
        outcome=confirm_photo(a,token)
    print("PPD_ONEOFF_RESULT "+json.dumps(outcome,ensure_ascii=False))
    return 0 if outcome["state"]=="published" else 1

if __name__=="__main__":
    raise SystemExit(main())
