"""One authorized Facebook publication, 24 December 2026 only; never scheduled."""
import datetime as dt
import json
import os
import re
import time
from urllib.parse import urlparse
from zoneinfo import ZoneInfo
from catalog import BASE, catalog
from publish import OPENER, request, graph, meta_id, required, publish_facebook, Outcome, eligible, GRAPH
from urllib.request import Request
from urllib.error import HTTPError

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

def read_graph(path,token):
    """GET only; log numeric provider codes, never error text, token, or payload."""
    version=required("PPD_META_VERSION")
    if not re.fullmatch(r"v\d{1,2}\.\d",version):
        raise ValueError("Invalid Graph version")
    req=Request(GRAPH+version+"/"+path,headers={"Authorization":"Bearer "+token,
        "Accept":"application/json","User-Agent":"Post-Punk-Daily/1"})
    try:
        with OPENER.open(req,timeout=25) as response:
            value=json.loads(response.read(2_000_001))
        if not isinstance(value,dict) or "error" in value: raise ValueError("Invalid Graph response")
        return value
    except HTTPError as e:
        try:
            err=json.loads(e.read(100_000)).get("error",{})
        except Exception:
            err={}
        code=err.get("code") if isinstance(err.get("code"),int) else None
        sub=err.get("error_subcode") if isinstance(err.get("error_subcode"),int) else None
        print("Read-only Graph status="+str(e.code)+" code="+str(code)+" subcode="+str(sub))
        raise ValueError("Graph GET rejected") from None

def run(a, token, query=read_graph, send=publish_facebook, sleeper=time.sleep):
    try:
        if str(query("me?fields=id",token).get("id","")) != PAGE:
            return result("blocked","page_token_mismatch")
    except Exception:
        return result("blocked","page_identity_get_failed")
    # Prefer authored Page posts, falling back to the Page feed only before mutation.
    for feed_path in (PAGE+"/posts?fields=id,message,permalink_url&limit=25",
                      PAGE+"/feed?fields=id,message,permalink_url&limit=25",
                      "me/posts?fields=id,message,permalink_url&limit=25"):
        try:
            feed=query(feed_path,token)
            matches=matching_posts(feed,a)
            possible=any(a["name"].casefold() in (row.get("message") or "").casefold() for row in feed["data"])
        except Exception:
            continue
        break
    else:
        return result("blocked","all_page_posts_reads_failed")
    if len(matches)==1:
        return confirmed(matches[0],"verified_existing")
    if len(matches)>1:
        return result("uncertain","multiple_existing_posts")
    if possible:
        return result("uncertain","possible_existing_post")
    remote=None
    try:
        # The only mutating operation; never retry a POST.
        remote=send(a)
    except Outcome as e:
        if e.state=="blocked":
            return result("blocked","provider_blocked")
    except Exception:
        pass
    # Only GETs are retried to allow Graph eventual consistency.
    for n in range(5):
        if n: sleeper(5)
        try:
            if remote:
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
