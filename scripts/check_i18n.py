import functools, http.server, threading, pathlib, os, json, re
from playwright.sync_api import sync_playwright, expect
root=pathlib.Path("public").resolve()
bands=json.loads(re.search(r"const bands=(\[[\s\S]*?\]);", (root/"index.html").read_text(encoding="utf-8")).group(1))
latest=max(bands,key=lambda band: band["date"])
source_groups=json.loads(re.search(r"const groups=(\[[\s\S]*?\]);const sourceFavicons=", (root/"sources"/"index.html").read_text(encoding="utf-8")).group(1))
source_items=[item for group in source_groups for item in group["items"]]
source_count=len(source_items)
assert source_count>0, "Empty source catalogue"
assert all(item.get("name") and item.get("fr") and item.get("en") for item in source_items), "Incomplete bilingual source"
assert len({item["name"].casefold() for item in source_items})==source_count, "Duplicate source name"
source_urls=[item["url"].rstrip("/") for item in source_items if item.get("url")]
assert len(set(source_urls))==len(source_urls), "Duplicate source URL"
server=http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(http.server.SimpleHTTPRequestHandler,directory=str(root)))
threading.Thread(target=server.serve_forever,daemon=True).start()
base=f"http://127.0.0.1:{server.server_port}/"
def block(route):
    if route.request.url.startswith(base): route.continue_()
    elif "ppd-suggestions" in route.request.url:
        if route.request.method=="OPTIONS":
            route.fulfill(status=204,headers={"Access-Control-Allow-Origin":"*","Access-Control-Allow-Headers":"*","Access-Control-Allow-Methods":"POST,OPTIONS"})
        else:
            assert route.request.method=="POST"
            assert route.request.post_data_json=={"name":"Synthetic artist","nickname":"PunkFan","url":"","website":""}
            route.fulfill(status=202,headers={"Access-Control-Allow-Origin":"*"},content_type="application/json",body='{"ok":true}')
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
        # The visible editorial uses the localized WhatsApp text when supplied.
        editorial = (latest.get("whatsappMessageEn") or latest.get("descEn")) if lang=="en" else None
        editorial = editorial or latest.get("whatsappMessage") or latest["desc"]
        editorial = re.sub(r"(?:\n[ \t]*(?:🎧|🎵[ \t]*À écouter[ \t]*:?)?[ \t]*)*https://[^\s]+[ \t]*$", "", editorial).rstrip()
        expect(page.locator("#cards article").first.locator(".editorial")).to_contain_text(editorial.replace("*",""))
        expect(page.locator("#cards article").first.locator(".ppd-community")).to_be_visible()
        expect(page.locator("#ppd-suggestion-panel")).to_be_visible()
        panel=page.locator("#ppd-suggestion-panel")
        panel.locator("summary").click()
        expect(page.locator("#ppd-suggestion-name")).to_be_visible()
        page.locator("#ppd-suggestion-name").fill("Synthetic artist")
        page.locator("#ppd-suggestion-nickname").fill("PunkFan")
        page.locator("#ppd-suggestion-remember").uncheck()
        page.locator("#ppd-suggestion-form button[type=submit]").click()
        expect(page.locator("#ppd-suggestion-status")).to_contain_text("Thank you!" if lang=="en" else "Merci !")
        panel.locator("summary").click()
        page.locator("[data-language='en']").click()
        expect(page).to_have_url(re.compile(re.escape(base)+"en/.*"))
        expect(page.locator("html")).to_have_attribute("lang","en")
        expect(page.locator("#heading")).to_have_text("The discovery journal")
        page.locator("#menu-toggle").click()
        expect(page.locator("#menu-toggle")).to_have_attribute("aria-expanded","true")
        expect(page.locator("#nav [data-page='all']")).to_be_visible()
        page.locator("#nav [data-page='all']").click()
        expect(page.locator("#heading")).to_have_text("The discovery journal")
        page.locator("[data-language='fr']").click()
        expect(page.locator("#heading")).to_have_text("Le journal des découvertes")
        # Sources must be reachable through the real mobile menu and share the site language.
        if page.locator("#menu-toggle").get_attribute("aria-expanded")!="true":
            page.locator("#menu-toggle").click()
        page.locator("#ppd-sources-menu").click()
        expect(page).to_have_url(base+"sources/")
        expect(page.locator("h1")).to_have_text("Sources et intelligence artificielle")
        expect(page.locator("header .ppd-brand-logo")).to_be_visible()
        expect(page.locator("header .ppd-brand-description")).to_have_text("Journal indépendant de découvertes musicales")
        page.locator("#menu-toggle").click()
        expect(page.locator("#navigation-panel a[aria-current=page]")).to_have_text("Sources")
        page.keyboard.press("Escape")
        expect(page.locator("#navigation-panel")).to_be_hidden()
        expect(page.locator("#intro")).to_contain_text(f"{source_count} sources")
        expect(page.locator("#catalog li")).to_have_count(source_count)
        expect(page.locator("#catalog .source-description")).to_have_count(source_count)
        expect(page.locator("#catalog .source-icon")).to_have_count(source_count)
        assert all(x.strip() for x in page.locator("#catalog .source-description").all_text_contents())
        expect(page.locator("#catalog li").filter(has=page.get_by_role("link",name="Bandcamp",exact=True)).locator(".source-description")).to_have_text("Écoute et achat de musique indépendante")
        assert page.locator("#catalog img").count()>0, "No resolved source favicon"
        assert all(x.startswith("data:image/png;base64,") for x in page.locator("#catalog img").evaluate_all("(imgs)=>imgs.map(i=>i.src)"))
        page.locator("#en").click()
        expect(page.locator("h1")).to_have_text("Sources and generative AI")
        expect(page.locator("#intro")).to_contain_text(f"{source_count} music discovery sources")
        expect(page.locator("#catalog .source-description")).to_have_count(source_count)
        expect(page.locator("#catalog li").filter(has=page.get_by_role("link",name="Bandcamp",exact=True)).locator(".source-description")).to_have_text("Independent music streaming and purchases")
        page.locator("#back").click()
        expect(page.locator("#heading")).to_have_text("The discovery journal")
        page.locator("[data-language='fr']").click()
        expect(page.locator("#heading")).to_have_text("Le journal des découvertes")
        page.goto(base+"confidentialite/")
        expect(page.locator("h1")).to_have_text("Confidentialité et droits")
        expect(page.locator('main a[href="mailto:post-punk-daily@deghorain.com"]')).to_have_text("post-punk-daily@deghorain.com")
        expect(page.locator('main a[href^="mailto:post-punk-daily@deghorain.com?subject="]')).to_have_count(1)
        expect(page.locator('main a[href^="mailto:hugues@deghorain.com"]')).to_have_count(0)
        page.locator("[data-language='en']").click()
        expect(page.locator("h1")).to_have_text("Privacy and rights")
        expect(page.locator('main a[href="mailto:post-punk-daily@deghorain.com"]')).to_have_text("post-punk-daily@deghorain.com")
        expect(page.locator('main a[href^="mailto:post-punk-daily@deghorain.com?subject="]')).to_have_count(1)
        expect(page.locator('main a[href^="mailto:hugues@deghorain.com"]')).to_have_count(0)
        expect(page.locator("header .ppd-brand-logo")).to_be_visible()
        expect(page.locator("header .ppd-brand-description")).to_have_text("Independent music discovery journal")
        page.locator("#menu-toggle").click()
        expect(page.locator("#navigation-panel a[aria-current=page]")).to_have_text("Privacy")
        page.keyboard.press("Escape")
        expect(page.locator("#navigation-panel")).to_be_hidden()
        expect(page.locator("#audience-status")).to_contain_text("enabled")
        page.goto(base+"artistes/plum-chicago/")
        expect(page.locator("html")).to_have_attribute("lang","en")
        expect(page.locator("#cards article")).to_have_count(1)
        expect(page.locator("#ppd-suggestion-panel")).to_be_hidden()
        expect(page.locator("#cards .editorial")).to_contain_text("joy of dancing")
        # Direct English URL overrides French browser preference; switch to canonical counterpart.
        page.goto(base+"en/artistes/plum-chicago/")
        expect(page.locator("html")).to_have_attribute("lang","en")
        expect(page.locator("link[rel=canonical]")).to_have_attribute("href","https://post-punk-daily.deghorain.com/en/artistes/plum-chicago/")
        expect(page.locator("#cards .editorial")).to_contain_text("joy of dancing")
        page.locator("[data-language='fr']").click()
        expect(page).to_have_url(re.compile(re.escape(base)+"artistes/plum-chicago/.*"))
        expect(page.locator("html")).to_have_attribute("lang","fr")
        page.goto(base+"en/")
        expect(page.locator("html")).to_have_attribute("lang","en")
        expect(page.locator("#heading")).to_have_text("The discovery journal")
        assert "/en/artistes/" in page.locator(".artist-title-link").first.get_attribute("href")
        assert not errors, errors
        ctx.close()
    browser.close()
server.shutdown()
print("FR/EN: browser detection, explicit choice, persistence, album views, privacy and artist pages OK")
