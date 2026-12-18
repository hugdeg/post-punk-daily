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
            page.route("https://**/*",mock)
            page.goto(url,wait_until="domcontentloaded")
            page.wait_for_selector("#cards article")
            page.wait_for_timeout(500)
            assert page.locator("#cards article").count()==expected, "Artist cards missing"
            assert page.locator("#cards iframe").count()>0, "No player"
            assert page.locator(".ppd-community").count()==expected, "Voting controls missing"
            assert page.evaluate("window.__cspViolations")==[], page.evaluate("window.__cspViolations")
            page.evaluate("()=>{const s=document.createElement('script');s.textContent='window.__unexpectedScript=true';document.body.append(s)}")
            page.wait_for_timeout(100)
            assert page.evaluate("window.__unexpectedScript!==true"), "Unexpected script executed"
            assert any("script-src" in s for s in page.evaluate("window.__cspViolations")), "CSP block not observed"
            print("PASS",url,expected,"cards, player, voting controls; injected script blocked")
            page.close()
        browser.close()
finally:
    server.shutdown()
