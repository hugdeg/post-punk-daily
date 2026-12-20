import functools, http.server, threading, pathlib, os, json, re
from playwright.sync_api import sync_playwright, expect
root=pathlib.Path("public").resolve()
bands=json.loads(re.search(r"const bands=(\[[\s\S]*?\]);", (root/"index.html").read_text(encoding="utf-8")).group(1))
latest=max(bands,key=lambda band: band["date"])
server=http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(http.server.SimpleHTTPRequestHandler,directory=str(root)))
threading.Thread(target=server.serve_forever,daemon=True).start()
base=f"http://127.0.0.1:{server.server_port}/"
def block(route):
    if route.request.url.startswith(base): route.continue_()
    elif "supabase" in route.request.url: route.fulfill(status=200,content_type="application/json",body='{"results":[],"votes":[]}')
    else: route.abort()
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv("PPD_TEST_CHROMIUM") or None, args=["--no-sandbox"])
    for locale,lang,heading in [("fr-FR","fr","Le journal des découvertes"),("en-US","en","The discovery journal")]:
        ctx=browser.new_context(locale=locale,viewport={"width":390,"height":844})
        ctx.route("**/*",block)
        page=ctx.new_page()
        errors=[]
        page.on("pageerror",lambda e: errors.append(str(e)))
        page.goto(base)
        expect(page.locator("html")).to_have_attribute("lang",lang)
        expect(page.locator("#heading")).to_have_text(heading)
        expect(page.locator("header .eyebrow").first).to_have_text("Independent music discovery journal" if lang=="en" else "Journal indépendant de découvertes musicales")
        expected_desc="Independent music journal: discover a post-punk, punk, new wave, cold wave or garage band from around the world every day. Listen and share." if lang=="en" else "Journal musical indépendant : découvrez chaque jour un groupe post-punk, punk, new wave, cold wave ou garage du monde entier. Écoutez et partagez."
        for selector in ('meta[name="description"]', 'meta[property="og:description"]', 'meta[name="twitter:description"]'):
            expect(page.locator(selector)).to_have_attribute("content",expected_desc)
        expect(page.locator("#cards article").first.locator(".editorial")).to_contain_text(latest["descEn" if lang=="en" else "desc"].replace("*",""))
        expect(page.locator("#cards article").first.locator(".ppd-community")).to_be_visible()
        expect(page.locator("#ppd-suggestion-panel")).to_be_hidden()
        page.locator("[data-language='en']").click()
        expect(page.locator("html")).to_have_attribute("lang","en")
        expect(page.locator("#heading")).to_have_text("The discovery journal")
        page.locator("#menu-toggle").click()
        expect(page.locator("#menu-toggle")).to_have_attribute("aria-expanded","true")
        expect(page.locator("#nav [data-page='all']")).to_be_visible()
        page.locator("#nav [data-page='all']").click()
        expect(page.locator("#heading")).to_have_text("The discovery journal")
        page.locator("[data-language='fr']").click()
        expect(page.locator("#heading")).to_have_text("Le journal des découvertes")
        page.goto(base+"confidentialite/")
        expect(page.locator("h1")).to_have_text("Confidentialité et droits")
        page.locator("[data-language='en']").click()
        expect(page.locator("h1")).to_have_text("Privacy and rights")
        expect(page.locator("#audience-status")).to_contain_text("enabled")
        page.goto(base+"artistes/plum-chicago/")
        expect(page.locator("html")).to_have_attribute("lang","en")
        expect(page.locator("#cards article")).to_have_count(1)
        expect(page.locator("#cards .editorial")).to_contain_text("joy of dancing")
        assert not errors, errors
        ctx.close()
    browser.close()
server.shutdown()
print("FR/EN: browser detection, explicit choice, persistence, album views, privacy and artist pages OK")
