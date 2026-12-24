"""One authorized Facebook publication, 24 December 2026 only; never scheduled."""
import datetime as dt
import json
import os
import re
import time
from urllib.parse import urlparse
from zoneinfo import ZoneInfo
from catalog import BASE, catalog
from publish import OPENER, request, graph, meta_id, required, publish_facebook, Outcome, eligible
from urllib.request import Request

ARTIST = "static-caravan-leeds"
DAY = "2026-12-24"
PAGE = "1480505201818687"
AUTH = "static-caravan-leeds:2026-12-24:facebook"
def result(state, code, remote_id=None, permalink=None):
    return dict(state=state, code=code, remote_id=remote_id, permalink=permalink)

def matching_posts(data, a):
    if not isinstance(data, dict) or not isinstance(data.get("data"), list):
        raise ValueError("Invalid feed response")
    matches = []
    for row in data["data"]:
        if not isinstance(row, dict):
            raise ValueError("Invalid feed item")
        message = row.get("message") or ""
        if a["url"] in message:
            if not re.fullmatch(r"[0-9_]{1,100}", str(row.get("id",""))):
                raise ValueError("Invalid post ID")
            matches.append(row)
    return matches

def confirmed(row, code):
    link = row.get("permalink_url")
    if link:
        u=urlparse(link)
        if u.scheme != "https" or u.hostname not in ("facebook.com","www.facebook.com","m.facebook.com") or u.username or u.password:
            link=None
    return result("published", code, str(row["id"]), link)

def run(a, token, query=graph, send=publish_facebook, sleeper=time.sleep):
    # This GET proves a page-scoped token, not just a readable page.
    try:
        if str(query("me?fields=id",token).get("id","")) != PAGE:
            return result("blocked","page_token_mismatch")
        feed_path=PAGE+"/feed?fields=id,message,permalink_url&limit=100"
        feed=query(feed_path,token)
        matches=matching_posts(feed,a)
        if len(matches)==1:
            return confirmed(matches[0],"verified_existing")
        if len(matches)>1:
            return result("uncertain","multiple_existing_posts")
        if any(a["name"].casefold() in (row.get("message") or "").casefold() for row in feed["data"]):
            return result("uncertain","possible_existing_post")
    except Exception:
        return result("blocked","read_only_precheck_failed")
    remote=None
    try:
        # The only mutating operation; never retry a POST.
        remote=send(a)
    except Outcome as e:
        return result("blocked" if e.state=="blocked" else "uncertain", "provider_"+e.state)
    except Exception:
        return result("uncertain","send_not_confirmed")
    # Only GETs are retried to allow Graph eventual consistency.
    for n in range(5):
        if n: sleeper(5)
        try:
            direct=query(remote+"?fields=id,message,permalink_url",token)
            if str(direct.get("id",""))==remote and a["url"] in (direct.get("message") or ""):
                return confirmed(direct,"confirmed_fb_read")
        except Exception:
            pass
        try:
            matches=matching_posts(query(feed_path,token),a)
            if len(matches)==1:
                return confirmed(matches[0],"confirmed_fb_feed")
            if len(matches)>1:
                return result("uncertain","multiple_matching_posts",remote)
        except Exception:
            pass
    return result("uncertain","sent_not_readback_verified",remote)

def check_assets(a):
    # Do not publish a URL or card not actually served by Pages.
    for key,ctype,marker in (("url","text/html",b"Static Caravan"),("image","image/jpeg",b"\xff\xd8")):
        req=Request(a[key],headers={"User-Agent":"Post-Punk-Daily/1"})
        with OPENER.open(req,timeout=25) as resp:
            body=resp.read(4_000_001)
            if resp.status!=200 or resp.headers.get_content_type()!=ctype or len(body)>4_000_000 or marker not in body:
                raise ValueError("Invalid deployed asset")

def main():
    try:
        if os.environ.get("GITHUB_REPOSITORY")!="hugdeg/post-punk-daily" or os.environ.get("GITHUB_REF")!="refs/heads/main" or os.environ.get("GITHUB_EVENT_NAME")!="push" or os.environ.get("GITHUB_RUN_ATTEMPT")!="1" or os.environ.get("PPD_ONEOFF_AUTHORIZED")!=AUTH:
            raise ValueError("One-off guard")
        if dt.datetime.now(ZoneInfo("Europe/Paris")).date().isoformat()!=DAY:
            raise ValueError("Date guard")
        if meta_id("PPD_FB_PAGE_ID")!=PAGE:
            raise ValueError("Page guard")
        token=required("PPD_FB_TOKEN")
        local=[a for a in catalog() if a["id"]==ARTIST and a["date"]==DAY]
        if len(local)!=1:
            raise ValueError("Artist guard")
        live=request(BASE+"data/social-publications.json")
        if eligible(local,live,DAY,DAY)!=local:
            raise ValueError("Deployed manifest mismatch")
        check_assets(local[0])
    except Exception:
        outcome=result("blocked","configuration_or_deployed_assets")
    else:
        outcome=run(local[0],token)
    print("PPD_ONEOFF_RESULT "+json.dumps(outcome,ensure_ascii=False))
    return 0 if outcome["state"]=="published" else 1

if __name__=="__main__":
    raise SystemExit(main())
