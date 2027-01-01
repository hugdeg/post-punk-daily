"""One private prepared discovery per run; replay-safe Git + independent site proof."""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit, parse_qsl, urlencode, urlunsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from playlist_after_site import live_html
from check_artist_permalink import verify, BASE
from sync_playlists import catalogue

WORKER = "https://gyyhspebogiqwberxnid.supabase.co/functions/v1/ppd-publication-worker"
AUDIENCE = "urn:ppd:publication:queue:v1"
REPO = "hugdeg/post-punk-daily"
EDITORIAL = {"index.html", "docs/editorial-review.json", "docs/photo-rights.json"}

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs): return None

def request(url, headers, body=None):
    if body is not None:
        headers={**headers,"Content-Type":"application/json"}
        body=json.dumps(body).encode()
    with build_opener(NoRedirect()).open(Request(url,headers=headers,data=body),timeout=20) as r:
        raw=r.read(100_001)
        if len(raw)>100_000: raise ValueError("Unexpected response size")
        return json.loads(raw)

def token():
    url=urlsplit(os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"])
    if url.scheme!="https" or not (url.hostname or "").endswith(".actions.githubusercontent.com") or url.username or url.password or url.port not in (None,443) or url.fragment:
        raise ValueError("Unexpected GitHub OIDC endpoint")
    query=[(k,v) for k,v in parse_qsl(url.query,keep_blank_values=True) if k!="audience"]
    query.append(("audience",AUDIENCE))
    result=request(urlunsplit((url.scheme,url.netloc,url.path,urlencode(query),"")),
                   {"Authorization":"Bearer "+os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]})
    value=result.get("value")
    if not isinstance(value,str) or not re.fullmatch(r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+",value) or len(value)>16000:
        raise ValueError("Invalid OIDC response")
    return value

def call(action,**kwargs):
    return request(WORKER,{"X-PPD-OIDC":token()},{"action":action,**kwargs})

def cmd(*args):
    return subprocess.check_output(args,text=True,stderr=subprocess.PIPE,timeout=120).strip()

def live(artist,bands):
    try:
        verify(artist,live_html(artist),bands)
        return True
    except (OSError,ValueError):
        return False

def run_job(job, *, finish, git=cmd, check=live, get_catalogue=lambda:catalogue("index.html")):
    aid=job.get("artist_id")
    if not isinstance(aid,str) or len(aid)>100 or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*",aid): raise ValueError("Bad artist ID")
    payload=job.get("payload")
    if not isinstance(payload,dict) or payload.get("artist",{}).get("id")!=aid:
        raise ValueError("Payload identity mismatch")
    state=job["state"]
    sha=job.get("commit_sha")
    def done(code,new_state=None):
        result=finish("finish",artist_id=aid,lease=job["lease"],state=new_state or state,commit_sha=sha,code=code)
        return {**result,"code":code}
    try:
        # Never use a stale checkout or overwrite a concurrent main update.
        git("git","fetch","origin","main")
        git("git","reset","--hard","origin/main")
        if git("git","status","--porcelain","--untracked-files=no"): return done("dirty_checkout","blocked")
        bands=get_catalogue()
        found=[x for x in bands if x.get("id")==aid]
        if len(found)>1: return done("duplicate_identity","blocked")
        if found:
            if state=="committed" and sha:
                try: git("git","merge-base","--is-ancestor",sha,"HEAD")
                except subprocess.CalledProcessError: return done("commit_missing","blocked")
            elif found[0]!=payload["artist"]:
                # An edited/other payload needs an explicit reconciliation.
                return done("payload_conflict","blocked")
        else:
            if state=="committed": return done("committed_artist_missing","blocked")
            date=payload["artist"].get("date")
            if date and any(x.get("date")==date for x in bands): return done("date_conflict","blocked")
            with tempfile.TemporaryDirectory() as tmp:
                p=Path(tmp)/"approved.json"
                p.write_text(json.dumps(payload,ensure_ascii=False),encoding="utf-8")
                try: git("node","scripts/import_discovery.mjs",str(p))
                except subprocess.CalledProcessError: return done("import_rejected","blocked")
            changed=set(git("git","diff","--name-only").splitlines())
            if changed!=EDITORIAL: return done("unexpected_changes","blocked")
            git("git","config","user.name","github-actions[bot]")
            git("git","config","user.email","41898282+github-actions[bot]@users.noreply.github.com")
            git("git","add",*sorted(EDITORIAL))
            git("git","commit","-m","Publish approved queued discovery: "+aid)
            # If push response is lost, the next run sees identical data in main.
            git("git","push","origin","HEAD:main")
            bands=get_catalogue()
        sha=git("git","rev-parse","HEAD")
        state="committed"
        if check(aid,bands):
            return done("canonical_page_verified","verified")
        active=json.loads(git("gh","run","list","--workflow","pages.yml","--branch","main","--limit","30","--json","status,headSha"))
        if any(r.get("status")!="completed" for r in active):
            return done("pages_already_active")
        if git("git","ls-remote","origin","refs/heads/main").split()[0]!=sha:
            return done("main_changed")
        # A GITHUB_TOKEN push does not trigger a push workflow. Explicit dispatch
        # is harmless to the git history; the Facebook ledger prevents re-posts.
        git("gh","workflow","run","pages.yml","--ref","main","--repo",REPO,"-f","facebook_artist="+aid)
        return done("pages_dispatched")
    except (OSError,ValueError,KeyError,subprocess.SubprocessError):
        return done("technical_retry")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--probe",action="store_true")
    parser.add_argument("--playlist-report",type=Path)
    parser.add_argument("--playlist-pending",type=Path)
    args=parser.parse_args()
    if os.environ.get("GITHUB_REPOSITORY")!=REPO or os.environ.get("GITHUB_REF")!="refs/heads/main":
        raise ValueError("Repository guard")
    if args.probe:
        if call("probe")!={"ok":True}: raise ValueError("OIDC probe failed")
        print("Publication worker OIDC verified")
        return 0
    if args.playlist_pending:
        ids=call("playlist_pending").get("ids")
        if not isinstance(ids,list) or len(ids)>10 or any(not isinstance(x,str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*",x) or len(x)>100 for x in ids): raise ValueError("Invalid pending IDs")
        args.playlist_pending.write_text(json.dumps(ids))
        return 0
    if args.playlist_report:
        rows=json.loads(args.playlist_report.read_text())["rows"]
        if not rows:return 0
        if call("playlist",rows=rows).get("count")!=len(rows): raise ValueError("Playlist ledger not confirmed")
        return 0
    if os.environ.get("GITHUB_EVENT_NAME") not in ("push","schedule","workflow_dispatch"):
        raise ValueError("Queue execution requires authorized main run")
    job=call("claim")
    if job["state"] in ("empty","waiting"):
        print("Publication queue:",job["state"]);return 0
    if job["state"]=="preparation_required":
        print("::error::Approved discovery has no durable prepared payload; editorial preparation required. No publication attempted.")
        return 1
    if job["state"]=="blocked":
        print("::error::Publication queue blocked; inspect the private dashboard.")
        return 1
    result=run_job(job,finish=call)
    print("Publication queue result:",result["state"],result.get("code",""))
    if result["state"]!="verified": print("::warning::Discovery remains pending; durable state retained.")
    return 0 if result["state"] in ("verified","committed","prepared") and result.get("code")!="technical_retry" else 1

if __name__=="__main__":
    try: sys.exit(main())
    except Exception:
        print("::error::Publication worker unavailable; persistent queue preserved.",file=sys.stderr)
        sys.exit(1)
