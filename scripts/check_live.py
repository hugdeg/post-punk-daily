"""Read-only live availability and latency probes for Post-Punk Daily."""
import json, os, re, time, urllib.request, urllib.error
from datetime import datetime, timezone
from pathlib import Path
BASE="https://post-punk-daily.deghorain.com/"
API="https://gyyhspebogiqwberxnid.supabase.co/functions/v1/ppd-community"
KEY="sb_publishable_Zza517tGyNv0vLfckKew8A_oDjgFvum" # public key, no secret
UA="PostPunkDaily-Monitor/1.0"
results=[]
def fetch(url, headers=None, cap=2_000_000):
    begin=time.monotonic()
    with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":UA, "Accept-Encoding":"identity",**(headers or {})}),timeout=15) as res:
        first=time.monotonic()-begin
        raw=res.read(cap+1)
        if len(raw)>cap: raise ValueError("response exceeds probe size")
        if res.status!=200: raise ValueError("HTTP "+str(res.status))
        if not res.url.startswith("https://"): raise ValueError("HTTPS required")
        return raw,round(first*1000),round((time.monotonic()-begin)*1000)
def probe(name,url,check,headers=None):
    attempt_errors=[]
    for i in range(2):
        try:
            raw,ttfb,elapsed=fetch(url,headers)
            value=check(raw)
            if elapsed>4000 and i==0: attempt_errors.append("slow initial response");time.sleep(2);continue
            state="slow" if elapsed>4000 else "ok"
            results.append(dict(name=name,status=state,ttfb_ms=ttfb,elapsed_ms=elapsed,attempts=i+1,previous=attempt_errors))
            return value
        except Exception as exc:
            attempt_errors.append(str(exc)[:160])
            if i==0: time.sleep(2)
    results.append(dict(name=name,status="fail",attempts=2,detail="; ".join(attempt_errors)))
def html_with(*markers):
    def check(raw):
        html=raw.decode()
        if not all(m in html for m in markers): raise ValueError("HTML markers missing")
        return True
    return check
def manifest(raw):
    a=json.loads(raw)
    if not isinstance(a,list) or not a or len(set(a))!=len(a) or not all(isinstance(x,str) and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*",x) for x in a): raise ValueError("invalid artist manifest")
    return a
def community(raw):
    data=json.loads(raw)
    if not isinstance(data.get("results"),list) or not isinstance(data.get("comments"),list): raise ValueError("invalid API shape")
    # Do not record votes, comments or individual data in the report.
    return True
probe("journal",BASE,html_with("Post-Punk Daily",'id="cards"',"Content-Security-Policy"))
probe("confidentialite",BASE+"confidentialite/",html_with("Confidentialité et droits"))
probe("administration",BASE+"analytics/",html_with('id="loginForm"','id="mfaPanel"','noindex,nofollow'))
ids=probe("catalogue",BASE+"data/artists.json",manifest)
if ids:
    probe("fiche récente",BASE+"artistes/"+ids[0]+"/",html_with('data-artist="'+ids[0]+'"',"og:image","Content-Security-Policy"))
probe("API communauté",API,community,{"apikey":KEY,"Origin":"https://post-punk-daily.deghorain.com"})
probe("script communauté",BASE+"data/community.js",lambda b: True if b"PPDCommunity" in b else (_ for _ in ()).throw(ValueError("script missing")))
report={"utc":datetime.now(timezone.utc).isoformat(),"kind":"availability","results":results}
Path("monitoring").mkdir(exist_ok=True)
Path("monitoring/availability.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n")
summary=["## Disponibilité du site (mesure synthétique depuis GitHub)", "", "| Contrôle | État | Temps total |", "|---|---|---:|"]
for r in results:
    detail=r.get("detail","")
    state=r["status"]
    summary.append(f"| {r['name']} | {state} | {r.get('elapsed_ms','—')} ms |")
    print("PPD_PROBE",r["name"],state,r.get("elapsed_ms","—"),detail)
if os.environ.get("GITHUB_STEP_SUMMARY"):
    with open(os.environ["GITHUB_STEP_SUMMARY"],"a") as out:out.write("\n".join(summary)+"\n")
if any(r["status"] in ("fail","slow") for r in results): raise SystemExit(1)
