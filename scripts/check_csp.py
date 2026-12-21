"""Pre-deployment browser smoke test for journal CSP; no production writes."""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from threading import Thread
from functools import partial
from pathlib import Path
from playwright.sync_api import sync_playwright
import base64, json, re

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
        route.fulfill(status=200,content_type="text/html",body="""<html><body style="margin:0"><button style="height:40px;width:100%" onclick="this.textContent='Playing'">Play</button></body></html>""")
    else:
        route.fulfill(status=200,content_type="image/png",body=png)

try:
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True)
        for url,expected,width in [(base,len(artists),390),(base+"artistes/"+artists[0]+"/",1,1280)]:
            page=browser.new_page(locale="fr-FR",viewport={"width":width,"height":844})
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
            apple_ids=set(["plum-chicago","schonwald","position-nuit","zipper-melbourne","agatha-is-dead-berlin","turquoise-bruxelles","bart-and-the-brats","necklace-johannesburg","glittering-insects","bureau-de-change","the-sick-man-of-europe"])
            visible_ids=page.locator("#cards article").evaluate_all("(els)=>els.map(e=>e.id)")
            for artist in apple_ids.intersection(visible_ids):
                apple=page.locator("#"+artist+" .social.apple")
                assert apple.count()==1, "Apple Music profile missing for "+artist
                assert apple.get_attribute("href").startswith("https://music.apple.com/") and "/artist/" in apple.get_attribute("href"), "Invalid Apple Music profile"
            icons=page.locator("#cards img.site-favicon")
            assert icons.count()>0, "No site favicons displayed"
            assert icons.evaluate_all("(els)=>els.every(e=>e.src.startsWith(\"data:image/png;base64,\") && e.complete && e.naturalWidth>0)"), "Invalid or external favicon"
            flags=page.locator("#cards article .country-flag[aria-hidden=true]")
            assert flags.count()==expected, "Missing country flag"
            assert all(len(f)==2 and all(0x1F1E6<=ord(c)<=0x1F1FF for c in f) for f in flags.all_text_contents()), "Invalid country flag"
            assert page.locator("#cards iframe").count()==expected, "Players not displayed by default"
            assert page.locator(".ppd-player-start,#ppd-media-panel,#ppd-media-settings").count()==0, "Activation controls returned"
            assert event_requests and all("token" not in r for r in event_requests), "Anonymous audience missing or identifier sent"
            assert page.locator("#ppd-audience-panel").is_hidden()
            page.locator("#ppd-audience-settings").click()
            page.locator("#ppd-audience-no").click()
            event_requests.clear()
            assert page.locator(".ppd-media-note,.ppd-media-policy,.ppd-media-direct,.ppd-media-control").count()==0, "Per-card warnings or opening links returned"
            page.wait_for_selector("#cards iframe")
            assert page.locator("#cards iframe").count()==expected, "Players not displayed together"
            assert page.locator("#cards iframe[inert], .ppd-player-select").count()==0, "Native controls obstructed"
            # One real click inside the provider frame, not a parent selection overlay.
            first=page.locator("#cards iframe").first
            first.content_frame.locator("button").click()
            assert first.content_frame.locator("button").inner_text()=="Playing"
            if expected>1:
                current=first.element_handle()
                second=page.locator("#cards iframe").nth(1)
                second.content_frame.locator("button").click()
                assert second.content_frame.locator("button").inner_text()=="Playing"
                page.wait_for_function("(el)=>!el.isConnected",arg=current)
                assert first.content_frame.locator("button").inner_text()=="Play"
                assert page.locator('#cards iframe').count()==expected
            page.reload(wait_until="domcontentloaded")
            page.wait_for_selector("#cards iframe")
            assert page.locator("#cards iframe").count()==expected, "Saved permission did not show players on load"
            page.goto(base+"confidentialite/",wait_until="domcontentloaded")
            assert "activés" in page.locator("#media-status").inner_text()
            page.locator("#media-disable").click()
            assert "désactivés" in page.locator("#media-status").inner_text()
            provider_requests.clear()
            page.goto(url,wait_until="domcontentloaded")
            page.wait_for_selector("#cards article")
            assert page.locator("#cards iframe").count()==0, "Players not removed on withdrawal"
            page.reload(wait_until="domcontentloaded")
            page.wait_for_selector("#cards article")
            assert page.locator("#cards iframe").count()==0 and not provider_requests, "Refusal not retained or external request made"
            assert not event_requests, "Audience collected despite refusal"
            assert page.locator(".ppd-community").count()==expected, "Voting controls missing"
            assert page.evaluate("window.__cspViolations")==[], page.evaluate("window.__cspViolations")
            page.evaluate("()=>{const s=document.createElement('script');s.textContent='window.__unexpectedScript=true';document.body.append(s)}")
            page.wait_for_timeout(100)
            assert page.evaluate("window.__unexpectedScript!==true"), "Unexpected script executed"
            assert any("script-src" in s for s in page.evaluate("window.__cspViolations")), "CSP block not observed"
            print("PASS",url,expected,"cards, default players, opt-out, voting controls; injected script blocked")
            page.close()
        # Force the credited alternate image and then a double failure, using real rendered HTML and synthetic HTTP responses.
        photos=json.loads(re.search(r'const photos=(\{.*?\});const photo=',(root/"index.html").read_text()).group(1))
        photo=photos["bureau-de-change"]
        alternate=photo["externalFallback"]
        for path in ("artistes/bureau-de-change/","en/artistes/bureau-de-change/"):
            for double_fail in (False,True):
                page=browser.new_page(locale="fr-FR",viewport={"width":390,"height":844})
                page.route("https://**/*",mock)
                page.route(re.compile("^"+re.escape(photo["url"])+"$"),lambda r:r.fulfill(status=503,body="unavailable"))
                if double_fail:
                    page.route(re.compile("^"+re.escape(alternate["url"])+"$"),lambda r:r.fulfill(status=503,body="unavailable"))
                page.goto(base+path,wait_until="domcontentloaded")
                card=page.locator("#bureau-de-change")
                page.wait_for_function("(u)=>document.querySelector('#bureau-de-change .photo-credit')?.href===u",arg=alternate["source"])
                expected_credit=alternate["creditEn"] if path.startswith("en/") else alternate["credit"]
                assert card.locator(".photo-credit").inner_text()==expected_credit
                if double_fail:
                    card.locator(".cover a").wait_for(state="visible")
                    assert card.locator(".cover a").get_attribute("href")==alternate["source"]
                    assert card.locator("img.artist-photo").count()==0
                else:
                    page.wait_for_function("(u)=>{const i=document.querySelector('#bureau-de-change img.artist-photo');return i?.currentSrc===u&&i.complete&&i.naturalWidth>0}",arg=alternate["url"])
                page.close()
        print("PASS external photo fallback and matching FR/EN attribution, including double failure (synthetic)")
        # The privacy page exposes direct independent choices without tracking.
        page=browser.new_page(locale="fr-FR",viewport={"width":390,"height":844})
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
        page.goto(base+"confidentialite/",wait_until="domcontentloaded")
        page.locator("#media-enable").click()
        page.goto(base,wait_until="domcontentloaded")
        page.wait_for_selector("#cards iframe")
        assert page.locator("#cards iframe").count()==len(artists)
        page.close()
        # Exercise true cross-origin native clicks in both directions. No parent overlays.
        def switch_providers(engine, touch):
            page=engine.new_page(locale="fr-FR",viewport={"width":390,"height":844},has_touch=touch,is_mobile=touch)
            page.route("https://**/*",mock)
            page.route("**/data/players.json",lambda r:r.fulfill(status=200,content_type="application/json",body="{}"))
            page.goto(base,wait_until="networkidle")
            bc=page.locator('iframe[src*="bandcamp.com/EmbeddedPlayer"]').first
            yt=page.locator('iframe[src*="youtube-nocookie.com/embed"]').first
            assert bc.count() and yt.count(), "Mixed service fixtures missing"
            def play(frame):
                # Offscreen lazy iframes only load once scrolled into view.
                frame.scroll_into_view_if_needed()
                button=frame.content_frame.locator("button")
                if touch: button.tap()
                else: button.click()
                assert button.inner_text()=="Playing", "Native Play required another click"
            play(bc)
            old=bc.element_handle()
            play(yt)
            page.wait_for_function("(el)=>!el.isConnected",arg=old)
            old=yt.element_handle()
            play(bc)
            page.wait_for_function("(el)=>!el.isConnected",arg=old)
            assert page.locator('.ppd-player-slot[data-selected="true"]').count()==1
            print("PASS native one-click cross-provider exclusivity", "touch" if touch else "mouse", engine.browser_type.name)
            page.close()
        switch_providers(browser,False)
        switch_providers(browser,True)
        webkit=p.webkit.launch(headless=True)
        switch_providers(webkit,True)
        webkit.close()
        browser.close()
finally:
    server.shutdown()
