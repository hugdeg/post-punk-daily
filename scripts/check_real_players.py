"""Live provider diagnostic on a local copy of the exact site build.
The site's own API is mocked: no actual votes, proposals, audience events or publication.
Only the provider embeds are real; a provider refusal is UNKNOWN, not an app PASS.
"""
import functools, http.server, pathlib, re, threading
from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

root=pathlib.Path("public").resolve()
server=http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(http.server.SimpleHTTPRequestHandler,directory=str(root)))
threading.Thread(target=server.serve_forever,daemon=True).start()
base=f"http://127.0.0.1:{server.server_port}/"

class ProviderUnavailable(Exception):
    pass

def site_api(route):
    headers={"Access-Control-Allow-Origin":"*","Access-Control-Allow-Headers":"*","Access-Control-Allow-Methods":"GET,POST,OPTIONS"}
    route.fulfill(status=204 if route.request.method=="OPTIONS" else 200,headers=headers,content_type="application/json",body='' if route.request.method=="OPTIONS" else '{"results":[],"comments":[],"votes":[]}')

def media_play(page,frame,provider):
    # Interact with the visible, native provider control only.
    try:
        if provider=="bandcamp":
            frame.locator("#big_play_button").click(timeout=15000)
            media=frame.locator("audio").first
        else:
            # YouTube shows either the large overlay or the normal native control.
            frame.locator("button.ytp-large-play-button:visible,button.ytp-play-button:visible").first.click(timeout=15000)
            media=frame.locator("video").first
        # A media element must actually advance; frame HTTP status alone is not enough.
        media.wait_for(state="attached",timeout=12000)
        for _ in range(12):
            state=media.evaluate("(e)=>({paused:e.paused,t:e.currentTime,ready:e.readyState,error:e.error?.code||null})",timeout=3000)
            if state["error"]:raise ProviderUnavailable(f"{provider} media error {state['error']}")
            if not state["paused"] and state["t"]>0.5 and state["ready"]>=2:
                print("PPD_REAL_PLAYING",provider,round(state["t"],2),"ready",state["ready"],flush=True)
                return
            page.wait_for_timeout(750)
        raise ProviderUnavailable(f"{provider} media did not advance")
    except PWTimeout:
        # Third-party errors or missing controls are not proof that the app is broken.
        # Record only native visible errors, not entire provider DOM or session data.
        detail=""
        if provider=="youtube":
            try:
                notice=frame.locator(".ytp-error:visible,.ytp-error-content-wrap:visible").first
                if notice.count():detail="; "+re.sub(r"\s+"," ",notice.inner_text(timeout=2000))[:220]
            except Exception:pass
        raise ProviderUnavailable(f"{provider} native control or media unavailable{detail}")

try:
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True)
        page=browser.new_page(locale="fr-FR",viewport={"width":1280,"height":900})
        try:
            page.route(re.compile(r"https://[^/]+\.supabase\.co/"),site_api)
            # Use the known built-in YouTube fallback on the local copy, not a change to public discovery data.
            page.route("**/data/players.json",lambda r:r.fulfill(status=200,content_type="application/json",body="{}"))
            page.goto(base,wait_until="domcontentloaded")
            page.wait_for_selector("#cards article",timeout=10000)
            bc=page.locator('iframe[src*="bandcamp.com/EmbeddedPlayer"]').first
            yt=page.locator('iframe[src*="youtube-nocookie.com/embed"]').first
            if not bc.count() or not yt.count():
                raise AssertionError("Local mixed-provider fixture missing")
            # Identify both actual frame elements before activating the next.
            bc.scroll_into_view_if_needed()
            media_play(page,bc.content_frame,"bandcamp")
            old=bc.element_handle()
            yt.scroll_into_view_if_needed()
            # Hover selects the visible destination in our app. Test destruction of
            # the previous real browsing context separately from provider playback.
            yt.hover(timeout=5000)
            page.wait_for_function("(el)=>!el.isConnected",arg=old,timeout=5000)
            print("PPD_REAL_ISOLATION Bandcamp frame destroyed on YouTube selection",flush=True)
            media_play(page,yt.content_frame,"youtube")
            old=yt.element_handle()
            bc.scroll_into_view_if_needed()
            bc.hover(timeout=5000)
            page.wait_for_function("(el)=>!el.isConnected",arg=old,timeout=5000)
            print("PPD_REAL_ISOLATION YouTube frame destroyed on Bandcamp selection",flush=True)
            media_play(page,bc.content_frame,"bandcamp")
            assert page.locator('.ppd-player-slot[data-selected="true"]').count()==1
            print("PPD_REAL_PLAYERS_PASS Bandcamp to YouTube to Bandcamp; media advanced and previous frame removed",flush=True)
        except ProviderUnavailable as exc:
            print("PPD_REAL_PLAYERS_UNKNOWN",str(exc),flush=True)
        finally:
            page.close();browser.close()
finally:
    server.shutdown()
