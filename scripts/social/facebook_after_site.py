"""Publish one newly deployed discovery on Facebook; fail closed, no historical replay."""
import datetime as dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from zoneinfo import ZoneInfo
from catalog import BASE, catalog
from publish import Ledger, request, required, meta_id
from facebook_pythies_once import confirm_photo
from facebook_static_caravan_once import PAGE

START = "2026-12-26"

def candidates(local, event, previous, explicit, today):
    if event == "push":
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

def dispatch(a, photo, info, ledger, verify=verify_asset, send=confirm_photo):
    common=dict(artist_id=a["id"],network="facebook")
    record=ledger.call("prepare",**common,artist_name=a["name"],discovery_date=a["date"],
                       message=(photo or a)["text"])
    if record["state"]!="pending": return record["state"]
    claim=ledger.call("claim_site",**common,site_url=a["url"])
    if not claim.get("claim"): return claim["state"]
    remote=None
    if photo is None:
        state,code="blocked","photo_rights_unconfirmed"
    else:
        try:
            verify(a,info)
            if meta_id("PPD_FB_PAGE_ID")!=PAGE: raise ValueError("Wrong Page")
            token=required("PPD_FB_TOKEN")
        except Exception:
            state,code="blocked","live_photo_or_configuration"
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

def main():
    if os.environ.get("GITHUB_REPOSITORY")!="hugdeg/post-punk-daily" or os.environ.get("GITHUB_REF")!="refs/heads/main":
        raise ValueError("Repository guard")
    event=os.environ.get("GITHUB_EVENT_NAME")
    previous=previous_ids(os.environ.get("PPD_BEFORE")) if event=="push" else set()
    items=candidates(catalog(),event,previous,os.environ.get("PPD_ARTIST"),dt.datetime.now(ZoneInfo("Europe/Paris")).date().isoformat())
    if not items:
        print("Facebook: no new discovery; no external write.")
        return 0
    a=items[0]
    check_live(a,request(BASE+"data/social-publications.json"))
    info=request(BASE+"data/whatsapp-previews.json")[a["id"]]
    rights=json.loads(Path("docs/photo-rights.json").read_text())
    photo=approved_photo(a,rights,info)
    state=dispatch(a,photo,info,Ledger(required("PPD_SOCIAL_WORKER_TOKEN")))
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
