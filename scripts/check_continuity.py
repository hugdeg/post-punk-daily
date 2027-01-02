"""Browser smoke test: local build, synthetic content, no authentication/network/publication."""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from threading import Thread
from functools import partial
from pathlib import Path
import json
from playwright.sync_api import sync_playwright

root = Path("public").resolve()
server = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(root)))
Thread(target=server.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{server.server_port}/"
try:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        for width in (390, 1280):
            page = browser.new_page(viewport={"width": width, "height": 844}, has_touch=width==390)
            network = []
            def deny(route):
                network.append(route.request.url)
                route.abort()
            page.route("https://**/*", deny)
            page.goto(base+"analytics/", wait_until="domcontentloaded")
            # Reveal the local UI for testing only; no session, MFA bypass or production calls.
            page.evaluate("document.getElementById('login').hidden=true;document.getElementById('dash').hidden=false")
            page.locator("#rubric-discoveryPublish").click()
            page.locator("#continuityGuide summary").click()
            page.locator("#continuityRefresh").click()
            assert "version" in page.locator("#continuityPrompt").input_value()
            page.locator("#manualSection summary").click()
            values = {
                "name":"Synthetic Browser Fixture", "city":"Montréal", "country":"Canada", "genres":"Post-punk",
                "listen":"https://synthetic-browser.bandcamp.com/track/test",
                "desc":"Un exemple fictif pour un test de formulaire uniquement.",
                "descEn":"A fictional example exclusively for a local form test.",
                "photoUrl":"https://example.com/fixture.jpg","photoSource":"https://example.com/fixture",
                "credit":"Synthetic credit only","listenSupport":"Synthetic listening evidence",
                "source":"https://example.com/fixture","sourceSupport":"Synthetic source evidence","reviewNote":"Synthetic only; never publish."
            }
            for name, value in values.items():
                page.locator(f'#manualDiscovery [name="{name}"]').fill(value)
            page.locator('#manualDiscovery [name="verified"]').check()
            page.locator('#manualDiscovery button[type="submit"]').click()
            payload = json.loads(page.locator("#discoveryJson").input_value())
            assert payload["artist"]["id"] == "synthetic-browser-fixture-montreal"
            assert payload["photoRights"]["permission_evidence"] is None
            assert "Rien n’a été envoyé" in page.locator("#manualStatus").inner_text()
            assert page.locator("#manualDiscovery").evaluate("(e)=>e.scrollWidth<=e.clientWidth+1"), "Manual form overflow"
            assert not network, f"Unexpected outbound network request: {network}"
            page.close()
            print(f"PASS continuity browser {width}px — local preparation only")
        browser.close()
finally:
    server.shutdown()
