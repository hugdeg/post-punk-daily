"""Daily real-browser media and source checks. No analytics, votes, or publishing."""
import json, os, re, sys, time, socket, ipaddress, urllib.request, urllib.error, urllib.parse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from playwright.sync_api import sync_playwright
BASE="https://post-punk-daily.deghorain.com/"
UA="Mozilla/5.0 (compatible; PostPunkDaily-Monitor/1.0)"
results=[]; links=defaultdict(set)
def record(kind,name,status,detail="",url=None):
    item=dict(kind=kind,name=name,status=status,detail=str(detail)[:250])
    if url:item["url"]=url
    results.append(item)
    print("PPD_DETAIL",kind,name,status,str(detail)[:200],flush=True)
def safe_url(url):
    u=urllib.parse.urlsplit(url)
    if u.scheme!="https" or not u.hostname or u.username or u.password or u.port not in (None,443):raise ValueError("non-public HTTPS URL")
    addresses=socket.getaddrinfo(u.hostname,443,type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):raise ValueError("non-public address")
    return url
class HTTPSRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        safe_url(newurl)
        return super().redirect_request(req,fp,code,msg,headers,newurl)
# Public sources only: no social posting URLs, no authentication, no cookie jar.
opener=urllib.request.build_opener(HTTPSRedirect())
def http_status(url):
    try:
        safe_url(url)
        with opener.open(urllib.request.Request(url,headers={"User-Agent":UA,"Accept":"text/html,*/*;q=0.8"}),timeout=10) as r:
            r.read(2048)
            return r.status,r.url
    except urllib.error.HTTPError as e:return e.code,e.url
    except Exception as e:return None,str(e)[:160]
def check_link(item):
    url,artists=item
    code,detail=http_status(url)
    if code in (404,410) or code is None or (code is not None and code>=500):
        time.sleep(1.5);code,detail=http_status(url)
    host=urllib.parse.urlsplit(url).hostname or ""
    social=any(host==x or host.endswith("."+x) for x in ("instagram.com","facebook.com","x.com","twitter.com","tiktok.com","spotify.com","youtube.com","youtu.be","deezer.com","soundcloud.com","bsky.app","music.apple.com","qobuz.com"))
    if code is not None and 200<=code<300:
        if re.search(r"/(?:login|signin|sign-in|accounts/login)(?:/|\?|$)",detail,re.I):
            return ("indeterminate","Login required",url,artists)
        return ("ok","HTTP "+str(code),url,artists)
    if code in (404,410) and not social:return ("fail","HTTP "+str(code)+" twice",url,artists)
    if code in (404,410):return ("indeterminate","Social platform HTTP "+str(code)+"; verify manually",url,artists)
    return ("indeterminate","HTTP "+str(code) if code is not None else "Network/DNS: "+detail,url,artists)
def feed(name):
    with urllib.request.urlopen(BASE+"data/"+name+".json",timeout=15) as r:
        return json.load(r)
try:
    ids=feed("artists")
    assert isinstance(ids,list) and ids and len(ids)==len(set(ids))
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True)
        context=browser.new_context(viewport={"width":1280,"height":900})
        # Refuse anonymous audience measurement before the first script runs.
        # Apply the mutation guard to every page in this isolated context.
        context.add_init_script("""if (location.origin === 'https://post-punk-daily.deghorain.com') {
          localStorage.setItem('ppd-audience', JSON.stringify({value:'no',version:3,at:Date.now()}));
        }""")
        context.route("https://gyyhspebogiqwberxnid.supabase.co/**",lambda r:r.abort() if r.request.method not in ("GET","OPTIONS") else r.continue_())
        page=context.new_page()
        responses={}
        page.on("response", lambda r:responses.update({r.url:(r.status,r.headers.get("content-type",""))}))
        start=time.monotonic()
        page.goto(BASE+"?ppd_monitor="+str(int(time.time())),wait_until="domcontentloaded",timeout=45000)
        page.wait_for_selector("#cards article",timeout=15000)
        found=page.locator("#cards article").evaluate_all("(a)=>a.map(x=>x.id)")
        record("browser","journal","ok" if set(found)==set(ids) else "fail",f"{len(found)}/{len(ids)} cards; DOM {round((time.monotonic()-start)*1000)} ms")
        choice=page.evaluate("JSON.parse(localStorage.getItem('ppd-audience') || 'null')?.value")
        record("privacy","audience opt-out","ok" if choice=="no" else "fail","Measurement disabled before navigation; writes blocked")
        # Players are intentionally present on a fresh page; never click Play.
        player_count=page.locator("#cards iframe.player-frame").count()
        record("browser","players by default","ok" if player_count==len(ids) else "fail",f"{player_count}/{len(ids)} rendered")
        for artist in ids:
            card=page.locator("#"+artist)
            if not card.count():
                record("photo",artist,"fail","Card absent");record("player",artist,"fail","Card absent");continue
            # Read real rendered links but exclude share actions.
            # Match both supported locales, explicitly excluding sharing rows.
            # Report missing artist source rows instead of silently checking only
            # photo credits when the browser defaults to English.
            artist_links=card.evaluate("""a=>{const out=[];for(const row of a.querySelectorAll('.tool-row')){const title=row.querySelector('.tool-heading')?.textContent.trim();if(['Réseaux & plateformes','En savoir plus','Socials & streaming','More information'].includes(title))for(const x of row.querySelectorAll('a[href]'))if(x.href.startsWith('https://'))out.push(x.href)}return [...new Set(out)]}""")
            record("link_coverage",artist,"ok" if artist_links else "fail",f"{len(artist_links)} source and platform links")
            for link in artist_links+card.locator("a.photo-credit,a.ppd-media-direct").evaluate_all("a=>a.map(x=>x.href)"):
                if link.startswith("https://"):links[link].add(artist)
            try:
                card.scroll_into_view_if_needed(timeout=8000)
                img=card.locator("img.artist-photo")
                img.wait_for(state="visible",timeout=10000)
                page.wait_for_function("(id)=>{const i=document.querySelector('#'+id+' img.artist-photo');return i&&i.complete&&i.naturalWidth>0}",arg=artist,timeout=10000)
                data=img.evaluate("i=>({url:i.currentSrc,w:i.naturalWidth,h:i.naturalHeight})")
                credit=card.locator(".photo-credit").inner_text(timeout=3000).strip()
                if not credit or data["w"]<160 or data["h"]<160:raise ValueError("Credit missing or image too small")
                record("photo",artist,"ok",f"{data['w']}×{data['h']}; credit present",data["url"])
            except Exception as e:record("photo",artist,"fail",str(e))
            try:
                frame=card.locator("iframe.player-frame")
                frame.wait_for(state="visible",timeout=8000)
                frame.scroll_into_view_if_needed(timeout=8000)
                src=frame.get_attribute("src")
                if not src or not(src.startswith("https://bandcamp.com/EmbeddedPlayer/") or src.startswith("https://www.youtube-nocookie.com/embed/")):raise ValueError("Unexpected player source")
                # Navigation to the official embed, not playback. No audio is started.
                deadline=time.monotonic()+12
                while src not in responses and time.monotonic()<deadline:page.wait_for_timeout(250)
                code=responses.get(src,(None,""))[0]
                if code is not None and 200<=code<300:
                    record("player",artist,"ok","Embed HTTP "+str(code)+"; playback not tested",src)
                elif code in (404,410):record("player",artist,"fail","Embed HTTP "+str(code),src)
                else:record("player",artist,"indeterminate","Embed HTTP "+str(code)+"; provider/network",src)
            except Exception as e:record("player",artist,"fail",str(e))
        # Verify the actual privacy page in a second tab of the same isolated
        # context. Disabling players must remove iframes, enabling restores them.
        try:
            settings=context.new_page()
            settings.goto(BASE+"confidentialite/",wait_until="domcontentloaded",timeout=30000)
            settings.locator("#media-disable").click(timeout=8000)
            page.reload(wait_until="domcontentloaded",timeout=45000)
            page.wait_for_selector("#cards article",timeout=15000)
            page.wait_for_function("document.querySelectorAll('#cards iframe.player-frame').length === 0",timeout=10000)
            record("privacy","external players disabled","ok","No player iframe after withdrawal")
            settings.locator("#media-enable").click(timeout=8000)
            page.reload(wait_until="domcontentloaded",timeout=45000)
            page.wait_for_selector("#cards article",timeout=15000)
            page.wait_for_function("n=>document.querySelectorAll('#cards iframe.player-frame').length === n",arg=player_count,timeout=10000)
            record("privacy","external players re-enabled","ok",f"{player_count} iframes restored, no audio started")
            settings.close()
        except Exception as e:record("privacy","external player preference","fail",str(e))
        context.close()
        browser.close()
    for name in ("albums","concerts"):
        try:
            for row in feed(name):
                for key in ("url","source"):
                    val=row.get(key,"")
                    if isinstance(val,str) and val.startswith("https://"):links[val].add(name+": "+str(row.get("artist","")))
        except Exception as e:record("feed",name,"indeterminate",str(e))
    if len(links)>300:
        record("links","coverage","indeterminate",f"{len(links)} links; first 300 checked; expand monitoring")
    with ThreadPoolExecutor(max_workers=5) as pool:
        for state,detail,url,artists in pool.map(check_link,list(links.items())[:300]):
            record("link",", ".join(sorted(artists)),state,detail,url)
except Exception as exc:
    record("browser","global","fail",str(exc))
finally:
    counts={k:{s:sum(r["kind"]==k and r["status"]==s for r in results) for s in ("ok","fail","indeterminate")} for k in sorted({r["kind"] for r in results})}
    Path("monitoring").mkdir(exist_ok=True)
    Path("monitoring/full.json").write_text(json.dumps({"utc":datetime.now(timezone.utc).isoformat(),"kind":"full","counts":counts,"results":results},ensure_ascii=False,indent=2)+"\n")
    lines=["## Contrôle quotidien des médias et liens","", "| Type | OK | Échec | Indéterminé |","|---|---:|---:|---:|"]
    for k,c in counts.items():lines.append(f"| {k} | {c['ok']} | {c['fail']} | {c['indeterminate']} |")
    lines+=["","### Anomalies et contrôles non concluants"]
    for r in results:
        if r["status"]!="ok":lines.append(f"- {r['kind']} — {r['name']} : {r['status']} — {r['detail']}"+(f" — {r['url']}" if r.get("url") else ""))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"],"a") as out:out.write("\n".join(lines)+"\n")
    print("PPD_SUMMARY",json.dumps(counts,ensure_ascii=False))
if any(r["status"]=="fail" for r in results):sys.exit(1)
