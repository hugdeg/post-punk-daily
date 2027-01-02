"""Keyboard-only walkthrough on the local generated site, no external traffic."""
import json
import os
import re
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright, expect
root = Path(sys.argv[1] if len(sys.argv)>1 else "public").resolve()
class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args): pass
server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=str(root)))
Thread(target=server.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{server.server_port}/"
def tab_to(page, selector, maximum=30):
    for _ in range(maximum):
        page.keyboard.press("Tab")
        if page.evaluate("(s)=>document.activeElement.matches(s)", selector):
            check_focus(page, selector)
            return
    raise AssertionError("Keyboard route did not reach "+selector)
def check_focus(page, selector):
    info=page.evaluate("""(s)=>{const a=document.activeElement,r=a.getBoundingClientRect(),c=getComputedStyle(a);return {matches:a.matches(s),visible:a.matches(':focus-visible'),outline:c.outlineStyle,width:parseFloat(c.outlineWidth),shadow:c.boxShadow,onscreen:r.width>0&&r.height>0&&r.bottom>0&&r.top<innerHeight&&r.right>0&&r.left<innerWidth}}""", selector)
    assert info["matches"] and info["visible"] and info["onscreen"], f"Focus missing or offscreen {selector}: {info}"
    assert (info["outline"] not in ("none","hidden") and info["width"]>=1) or info["shadow"]!="none", f"No rendered focus styling {selector}: {info}"
    if selector=="#catalog a.source-name": assert info["width"]>=3, "Source link focus outline too thin"
def go(page, path):
    page.goto(base+path, wait_until="networkidle")
    # New navigation starts at the beginning of the document.
def tab_order(page, selectors):
    for selector in selectors: tab_to(page, selector)
def out(name, width, lang):
    print("PPD_KEYBOARD",width,lang,name,"PASS",flush=True)
try:
    with sync_playwright() as pw:
        launch={"headless":True}
        if os.environ.get("CHROMIUM_PATH"): launch["executable_path"]=os.environ["CHROMIUM_PATH"]
        browser=pw.chromium.launch(**launch)
        for width in (390,1280):
            for lang in ("fr","en"):
                context=browser.new_context(viewport={"width":width,"height":900},locale=("fr-FR" if lang=="fr" else "en-GB"),accept_downloads=False)
                # No authentication, votes, external frames or audience requests.
                context.route("**/*",lambda route: route.continue_() if route.request.url.startswith(base) else route.abort())
                page=context.new_page()
                page.add_init_script("localStorage.setItem('ppd-audience',JSON.stringify({value:'no',version:3}));")
                go(page,"en/" if lang=="en" else "")
                expect(page.locator("html")).to_have_attribute("lang",lang)
                tab_to(page,".skip-link");page.keyboard.press("Enter")
                expect(page.locator("#heading")).to_be_focused()
                go(page,"en/" if lang=="en" else "")
                if width<=760:
                    tab_to(page,"#menu-toggle")
                    page.keyboard.press("Enter")
                    expect(page.locator("#menu-toggle")).to_have_attribute("aria-expanded","true")
                    page.keyboard.press("Escape");check_focus(page,"#menu-toggle")
                    expect(page.locator("#menu-toggle")).to_have_attribute("aria-expanded","false")
                    page.keyboard.press("Enter")
                tab_to(page,"#ppd-sources-menu")
                page.keyboard.press("Enter")
                expect(page.locator("#catalog .source-name").first).to_be_visible()
                expect(page.locator("html")).to_have_attribute("lang",lang)
                tab_to(page,"#catalog a.source-name")
                page.keyboard.press("Shift+Tab")
                assert not page.evaluate("()=>document.activeElement===document.body"),"Reverse Tab fell out of document"
                page.keyboard.press("Tab");check_focus(page,"#catalog a.source-name")
                out("journal → sources, focus aller/retour",width,lang)
                go(page,"confidentialite/")
                expect(page.locator("html")).to_have_attribute("lang",lang)
                tab_to(page,"#audience-toggle",50)
                before=page.locator("#audience-status").inner_text()
                page.keyboard.press("Space")
                expect(page.locator("#audience-status")).not_to_have_text(before)
                check_focus(page,"#audience-toggle")
                page.keyboard.press("Space")
                expect(page.locator("#audience-status")).to_have_text(before)
                out("confidentialité, activation/désactivation locale et focus",width,lang)
                go(page,"analytics/")
                tab_order(page,["#email","#password","#rememberSession","#loginForm button"])
                page.keyboard.press("Shift+Tab");check_focus(page,"#rememberSession")
                page.keyboard.press("Shift+Tab");check_focus(page,"#password")
                page.keyboard.press("Shift+Tab");check_focus(page,"#email")
                out("administration, ordre du formulaire sans connexion",width,lang)
                context.close()
        browser.close()
finally:
    server.shutdown()
