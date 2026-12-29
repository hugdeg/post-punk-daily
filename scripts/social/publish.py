"""Fail-closed, opt-in publication worker. Standard library only."""
import argparse
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo
from catalog import BASE, catalog

NETWORKS = {"facebook","instagram","whatsapp"}
WORKER = "https://gyyhspebogiqwberxnid.supabase.co/functions/v1/ppd-social-worker"
GRAPH = "https://graph.facebook.com/"
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None
OPENER = urllib.request.build_opener(NoRedirect)
class Transport(Exception):
    def __init__(self,status=None): self.status=status
class Outcome(Exception):
    def __init__(self,state,code): self.state,self.code=state,code

def request(url, data=None, token=None, form=False, extra=None):
    headers={"Accept":"application/json","User-Agent":"Post-Punk-Daily/1"}
    if token: headers["Authorization"]="Bearer "+token
    if extra: headers.update(extra)
    if data is not None:
        headers["Content-Type"]="application/x-www-form-urlencoded" if form else "application/json"
        data=(urllib.parse.urlencode(data) if form else json.dumps(data)).encode()
    try:
        with OPENER.open(urllib.request.Request(url,data=data,headers=headers),timeout=25) as r:
            return json.loads(r.read(2_000_001))
    except urllib.error.HTTPError as e: raise Transport(e.code) from None
    except (OSError,ValueError) as e: raise Transport() from None

def required(name):
    value=os.environ.get(name,"").strip()
    if not value: raise ValueError("Missing configuration: "+name)
    return value

def graph(path,token,body=None,mutating=False):
    version=required("PPD_META_VERSION")
    if not re.fullmatch(r"v\d{1,2}\.\d",version): raise ValueError("Invalid Graph version")
    try:
        result=request(GRAPH+version+"/"+path,body,token,form=True)
    except Transport as e:
        if e.status==429: raise Outcome("retry","rate_limited") from None
        # A timeout, malformed response or upstream failure AFTER a publish may have accepted it.
        if mutating and (e.status is None or e.status>=500 or e.status<400 or e.status==408):
            raise Outcome("uncertain","publish_not_confirmed") from None
        if e.status is None or e.status>=500:
            raise Outcome("retry","prepare_unavailable") from None
        raise Outcome("blocked","provider_rejected") from None
    if not isinstance(result,dict) or "error" in result:
        raise Outcome("uncertain" if mutating else "blocked","unexpected_response")
    return result

def object_id(data,mutating):
    value=str(data.get("id",""))
    if not re.fullmatch(r"[0-9_]{1,100}",value):
        raise Outcome("uncertain" if mutating else "blocked","missing_remote_id")
    return value

def meta_id(name):
    v=required(name)
    if not re.fullmatch(r"[0-9]{1,50}",v): raise ValueError("Invalid account ID: "+name)
    return v

def publish_facebook(a):
    if a["image"].startswith(BASE+"data/social/"):
        raise Outcome("blocked","replacement_image_forbidden")
    page=meta_id("PPD_FB_PAGE_ID");token=required("PPD_FB_TOKEN")
    result=graph(page+"/photos",token,{"url":a["image"],"caption":a["text"],"published":"true"},True)
    # Facebook photo response may carry a separate post_id; prefer it when available.
    return object_id({"id":result.get("post_id") or result.get("id")},True)

def publish_instagram(a):
    account=meta_id("PPD_IG_USER_ID");token=required("PPD_IG_TOKEN")
    container=object_id(graph(account+"/media",token,{"image_url":a["image"],"caption":a["text"]}),False)
    for _ in range(12):
        status=graph(container+"?fields=status_code",token).get("status_code")
        if status=="FINISHED": break
        if status not in ("IN_PROGRESS",): raise Outcome("blocked","container_rejected")
        time.sleep(5)
    else: raise Outcome("retry","container_not_ready")
    return object_id(graph(account+"/media_publish",token,{"creation_id":container},True),True)

ADAPTERS={"facebook":publish_facebook,"instagram":publish_instagram}

class Ledger:
    def __init__(self,secret): self.secret=secret
    def call(self,action,**kw):
        try:
            return request(WORKER,dict(action=action,**kw),extra={"X-PPD-Worker":self.secret})
        except Transport: raise RuntimeError("Publication ledger unavailable") from None

def run_one(a, network, ledger, adapters=ADAPTERS):
    record=ledger.call("prepare",artist_id=a["id"],artist_name=a["name"],discovery_date=a["date"],
                       network=network, message=a["whatsapp"] if network=="whatsapp" else a["text"])
    if network=="whatsapp": return record["state"]
    claim=ledger.call("claim",artist_id=a["id"],network=network)
    if not claim.get("claim"): return claim["state"]
    claim_id=claim["claim"]
    try:
        remote=adapters[network](a)
        state,code="published","confirmed"
    except Outcome as e:
        state,code,remote=e.state,e.code,None
    except ValueError:
        state,code,remote="blocked","configuration",None
    except Exception:
        state,code,remote="uncertain","unexpected_failure",None
    done=ledger.call("finish",artist_id=a["id"],network=network,claim=claim_id,
                     state=state,code=code,remote_id=remote)
    return done["state"]

def run_cycle(a, channels, ledger, adapters=ADAPTERS):
    # The same discovery's manually confirmed WhatsApp publication is the sole
    # trigger for external network distribution. Creating the manual row is safe.
    whatsapp=run_one(a,"whatsapp",ledger,adapters)
    if whatsapp!="published":
        return [whatsapp]
    return [run_one(a,channel,ledger,adapters) for channel in sorted(channels-{"whatsapp"})]

def eligible(local,live,start,today):
    if not isinstance(live,list): raise ValueError("Invalid published manifest")
    by_id={x["id"]:x for x in live if isinstance(x,dict) and isinstance(x.get("id"),str)}
    if len(by_id)!=len(live): raise ValueError("Invalid published manifest")
    return [a for a in local if start<=a["date"]<=today and by_id.get(a["id"])==a]

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--live",action="store_true",help="External side effects (requires explicit opt-in)")
    args=parser.parse_args()
    local=catalog()
    if not args.live:
        print(f"Simulation only: {len(local)} discovery records validated; no network calls.")
        return 0
    if os.environ.get("PPD_SOCIAL_LIVE")!="true": raise ValueError("Live publication disabled")
    start=dt.date.fromisoformat(required("PPD_SOCIAL_START_DATE")).isoformat()
    today=dt.datetime.now(ZoneInfo("Europe/Paris")).date().isoformat()
    channels=set(required("PPD_SOCIAL_NETWORKS").split(","))
    if not channels or channels-NETWORKS: raise ValueError("Unsupported network configuration")
    if channels & ADAPTERS.keys():
        required("PPD_META_VERSION")
    # Use deployed data only; disagreement with checked-out main fails closed for this discovery.
    live=request(BASE+"data/social-publications.json")
    ledger=Ledger(required("PPD_SOCIAL_WORKER_TOKEN"))
    failures=0
    for a in eligible(local,live,start,today):
        states=run_cycle(a,channels,ledger)
        failures+=sum(state in ("blocked","uncertain","sending","retry") for state in states)
    print("Publication cycle requires administrator review." if failures else "Publication cycle complete; see private administration for details.")
    return 1 if failures else 0

if __name__=="__main__":
    try: sys.exit(main())
    except (RuntimeError,ValueError,Transport):
        print("Publication stopped: configuration, manifest or ledger unavailable.",file=sys.stderr)
        sys.exit(1)
