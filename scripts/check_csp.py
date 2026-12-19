"""Pre-deployment browser smoke test for journal CSP; no production writes."""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from threading import Thread
from functools import partial
from pathlib import Path
from playwright.sync_api import sync_playwright
import base64, json

root = Path("public").resolve()
artists = json.loads((root / "data/artists.json").read_text())
assert len(artists)>0
server = ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=str(root)))
Thread(target=server.serve_forever,daemon=True).start()
base=f"http://127.0.0.1:{server.server_port}/"
png=base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/r9sAAAAASUVORK5CYII=")
def mock(route):
    # Mock external networks only. All local scripts/data are real deployment files.
    if "supabase.co" in route.request.url:
        route.fulfill(status=200,headers={"Access-Control-Allow-Origin":"*","Access-Control-Allow-Headers":"*","Access-Control-Allow-Methods":"GET,POST,OPTIONS"},content_type="application/json",body='{"results":[],"comments":[]}')
    elif route.request.resource_type=="document":
        route.fulfill(status=200,content_type="text/html",body="<html>Mock player</html>")
    else:
        route.fulfill(status=200,content_type="image/png",body=png)

try:
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True)
        for url,expected,width in [(base,len(artists),390),(base+"artistes/"+artists[0]+"/",1,1280)]:
            page=browser.new_page(viewport={"width":width,"height":844})
            page.add_init_script("window.__cspViolations=[];document.addEventListener('securitypolicyviolation',e=>window.__cspViolations.push(e.violatedDirective+' '+e.blockedURI));")
            provider_requests=[]; event_requests=[]
            def capture(req):
                if req.resource_type=="document" and ("bandcamp.com" in req.url or "youtube" in req.url): provider_requests.append(req.url)
                if req.method=="POST" and "ppd-community" in req.url and req.post_data and '"action":"aggregate"' in req.post_data: event_requests.append(json.loads(req.post_data))
            page.on("request",capture)
            page.route("https://**/*",mock)
            page.goto(url,wait_until="domcontentloaded")
            page.wait_for_selector("#cards article")
            page.wait_for_timeout(500)
            assert page.locator("#cards article").count()==expected, "Artist cards missing"
            assert page.locator("#cards iframe").count()==0 and not provider_requests, "Player loaded before consent"
            assert event_requests and all("token" not in r for r in event_requests), "Anonymous audience missing or identifier sent"
            assert page.locator("#ppd-audience-panel").is_hidden() and page.locator("#ppd-media-panel").is_hidden()
            page.locator("#ppd-audience-settings").click()
            page.locator("#ppd-audience-no").click()
            event_requests.clear()
            assert page.locator(".ppd-media-note,.ppd-media-policy,.ppd-media-direct,.ppd-media-control").count()==0, "Per-card warnings or opening links returned"
            page.locator(".ppd-player-start").first.click()
            page.wait_for_selector("#cards iframe")
            assert page.locator("#cards iframe").count()==expected, "Players not displayed together"
            assert page.locator('.ppd-player-slot[data-selected="true"]').count()==1
            if expected>1:
                assert page.locator('.ppd-player-slot[data-selected="false"] iframe[inert]').count()==expected-1
                current=page.locator('.ppd-player-slot[data-selected="true"] iframe').element_handle()
                page.locator(".ppd-player-select:visible").first.click()
                assert not current.evaluate("(el)=>el.isConnected"), "Previous player survived switching"
                assert page.locator('.ppd-player-slot[data-selected="true"]').count()==1
                assert page.locator('#cards iframe').count()==expected
            page.reload(wait_until="domcontentloaded")
            page.wait_for_selector("#cards iframe")
            assert page.locator("#cards iframe").count()==expected, "Saved permission did not show players on load"
            assert page.locator("#ppd-media-panel").is_hidden()
            page.locator("#ppd-media-settings").click()
            page.locator("#ppd-media-no").click()
            assert page.locator("#cards iframe").count()==0, "Players not removed on withdrawal"
            page.reload(wait_until="domcontentloaded")
            page.wait_for_selector("#cards article")
            assert page.locator("#cards iframe").count()==0, "Refusal not retained"
            assert not event_requests, "Audience collected despite refusal"
            assert page.locator(".ppd-community").count()==expected, "Voting controls missing"
            assert page.evaluate("window.__cspViolations")==[], page.evaluate("window.__cspViolations")
            page.evaluate("()=>{const s=document.createElement('script');s.textContent='window.__unexpectedScript=true';document.body.append(s)}")
            page.wait_for_timeout(100)
            assert page.evaluate("window.__unexpectedScript!==true"), "Unexpected script executed"
            assert any("script-src" in s for s in page.evaluate("window.__cspViolations")), "CSP block not observed"
            print("PASS",url,expected,"cards, consent gate, voting controls; injected script blocked")
            page.close()
        # The privacy page exposes direct independent choices without tracking.
        page=browser.new_page(viewport={"width":390,"height":844})
        page.route("https://**/*",mock)
        page.goto(base+"confidentialite/",wait_until="domcontentloaded")
        assert "activée" in page.locator("#audience-status").inner_text()
        page.locator("#audience-toggle").click()
        assert "désactivée" in page.locator("#audience-status").inner_text()
        page.locator("#media-disable").click()
        assert "désactivés" in page.locator("#media-status").inner_text()
        page.goto(base,wait_until="domcontentloaded")
        page.wait_for_selector("#cards article")
        assert page.locator("#cards iframe").count()==0
        assert page.locator("#ppd-audience-panel").is_hidden()
        page.close()
        # Force the historical fallback map; Agatha/Bart then use YouTube while
        # several other cards use Bandcamp. Exercise both switch directions.
        page=browser.new_page(viewport={"width":390,"height":844})
        page.route("https://**/*",mock)
        page.route("**/data/players.json",lambda r:r.fulfill(status=200,content_type="application/json",body="{}"))
        page.goto(base,wait_until="networkidle")
        page.locator(".ppd-player-start").first.click()
        bc=page.locator('iframe[src*="bandcamp.com/EmbeddedPlayer"]').first
        yt=page.locator('iframe[src*="youtube-nocookie.com/embed"]').first
        assert bc.count() and yt.count(), "Mixed service fixtures missing"
        if bc.locator("..").get_attribute("data-selected")!="true":
            bc.locator("..").locator(".ppd-player-select").click()
        old=bc.element_handle()
        yt.locator("..").locator(".ppd-player-select").click()
        assert not old.evaluate("(el)=>el.isConnected"), "Bandcamp not stopped when selecting YouTube"
        assert yt.locator("..").get_attribute("data-selected")=="true"
        old=yt.element_handle()
        bc.locator("..").locator(".ppd-player-select").click()
        assert not old.evaluate("(el)=>el.isConnected"), "YouTube not stopped when selecting Bandcamp"
        assert bc.locator("..").get_attribute("data-selected")=="true"
        assert page.locator('.ppd-player-slot[data-selected="true"]').count()==1
        print("PASS cross-provider exclusivity: Bandcamp → YouTube → Bandcamp")
        page.close()
        browser.close()
finally:
    server.shutdown()
