"""Publish one newly deployed discovery on Facebook; fail closed, no historical replay."""
import datetime as dt
import json
import os
import re
import subprocess
import sys
from urllib.parse import urlsplit, parse_qsl, urlencode, urlunsplit
from pathlib import Path
from zoneinfo import ZoneInfo
from catalog import BASE, catalog
from publish import Ledger, request, required, meta_id, WORKER, graph, object_id
from facebook_pythies_once import confirm_photo
from facebook_static_caravan_once import PAGE, read_graph, run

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
        return request(WORKER,dict(action=action,**kw),extra={"X-PPD-OIDC":github_id_token()})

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
    if info.get("kind") != "photo":
        return None
    source = info.get("source_url")
    digest = info.get("sha256","")
    hosted = isinstance(source,str) and re.fullmatch(r"[a-f0-9]{64}",digest or "") and any(info.get("url")==BASE+"data/artist-photos/"+a["id"]+"-"+digest[:16]+"."+ext for ext in ("jpg","png","webp"))
    rows = [r for r in rights if r.get("artist")==a["id"] and
            r.get("status")=="authorized" and isinstance(r.get("facebook"),dict) and
            (r["facebook"].get("url")==info.get("url") or (hosted and r.get("url")==source and r["facebook"].get("url")==source)) and
            isinstance(r["facebook"].get("permission_evidence"),str) and
            r["facebook"]["permission_evidence"].strip() and
            isinstance(r.get("credit"),str) and r["credit"].strip()]
    if len(rows)!=1: return None
    return dict(a, image=info["url"], text=a["text"]+"\n\nPhoto : "+rows[0]["credit"])

def verify_asset(a, info):
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    from whatsapp_previews import fetch, image_info, verify_page, share_url, MAX_BYTES
    verify_page(fetch(share_url(a["id"],info),2_000_000)[0],a["url"],info)
    actual=image_info(*fetch(info["url"],MAX_BYTES))
    if any(actual[k]!=info[k] for k in ("type","width","height","sha256","bytes")):
        raise ValueError("Published photo changed")

def publish_link(a):
    # No photo upload; Meta may render its normal link preview.
    page=meta_id("PPD_FB_PAGE_ID")
    token=required("PPD_FB_TOKEN")
    result=graph(page+"/feed",token,{"message":a["text"],"link":a["url"],"published":"true"},True)
    return object_id(result,True)

def confirm_link(a, token, query=read_graph, send=publish_link):
    outcome=run(a,token,query,send)
    if outcome["state"]=="published" and outcome["code"]!="verified_existing":
        outcome["code"]="confirmed_fb_link"
    return outcome

def dispatch(a, photo, info, ledger, verify=verify_asset, send=confirm_photo, send_link=confirm_link):
    common=dict(artist_id=a["id"],network="facebook")
    record=ledger.call("prepare",**common,artist_name=a["name"],discovery_date=a["date"],
                       message=(photo or a)["text"])
    if record["state"]!="pending": return record["state"]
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
            # Never upload an unapproved or unverifiable asset. Use the same
            # verified artist permalink in a normal text/link post instead.
            use_photo=photo is not None
            if use_photo:
                try: verify(a,info)
                except Exception:
                    use_photo=False
                    print("Facebook: photo verification unavailable; using link without photo upload.")
            result=send(photo,token) if use_photo else send_link(a,token)
            # A definite Graph refusal is the only post-send failure permitting a
            # fallback; an uncertain result must never cause a second mutation.
            if use_photo and result["state"]=="blocked" and result["code"]=="provider_blocked":
                result=send_link(a,token)
            state,code=result["state"],result["code"]
            if state=="published": remote=result["remote_id"]
            elif state=="retry": state="blocked"
        except Exception:
            state,code="uncertain","unexpected_failure"
    return ledger.call("finish",**common,claim=claim["claim"],state=state,
                       code=code,remote_id=remote)["state"]

def main():
    if os.environ.get("GITHUB_REPOSITORY")!="hugdeg/post-punk-daily" or os.environ.get("GITHUB_REF")!="refs/heads/main":
        raise ValueError("Repository guard")
    event=os.environ.get("GITHUB_EVENT_NAME")
    previous=previous_ids(os.environ.get("PPD_BEFORE")) if event=="push" else set()
    explicit=push_explicit_artist(subprocess.check_output(["git","log","-1","--format=%B"],text=True)) if event=="push" else os.environ.get("PPD_ARTIST")
    items=candidates(catalog(),event,previous,explicit,dt.datetime.now(ZoneInfo("Europe/Paris")).date().isoformat())
    if not items:
        print("Facebook: no new discovery; no external write.")
        return 0
    a=items[0]
    check_live(a,request(BASE+"data/social-publications.json"))
    try:
        info=request(BASE+"data/whatsapp-previews.json")[a["id"]]
        if not isinstance(info,dict): raise ValueError("Invalid preview")
    except Exception:
        print("Facebook: preview unavailable; using link without photo upload.")
        info={}
    rights=json.loads(Path("docs/photo-rights.json").read_text())
    photo=approved_photo(a,rights,info)
    # Prove the federated trust before any ledger mutation. A missing photo
    # right is not a terminal attempt; permission may arrive after today.
    ledger=GitHubLedger()
    try:
        if ledger.call("probe")!={"ok":True,"credential":"github-oidc"}:
            raise ValueError("OIDC probe failed")
    except Exception:
        print("Facebook: GitHub OIDC authentication probe failed; no ledger or Meta write.",file=sys.stderr)
        return 1
    print("Facebook: GitHub OIDC ledger authenticated.")
    # Read-only verification even while photographic permission is pending.
    try:
        if meta_id("PPD_FB_PAGE_ID")!=PAGE or str(read_graph("me?fields=id",required("PPD_FB_TOKEN")).get("id",""))!=PAGE:
            raise ValueError("Wrong Page")
    except Exception:
        print("Facebook: read-only Page authentication failed; no write.",file=sys.stderr)
        return 1
    print("Facebook: Page token authenticated by read-only GET.")
    state=dispatch(a,photo,info,ledger)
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
