"""Check actual rendered artist images on the published website."""
import json, os, re, sys, time, urllib.request, urllib.parse
from playwright.sync_api import sync_playwright

base = sys.argv[1]
summary = []
failed = False
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(locale="fr-FR")
    responses = {}
    page.on("response", lambda r: responses.update({r.url: (r.status, r.headers.get("content-type",""))}))
    expected = open("public/index.html", encoding="utf-8").read()
    photos = json.loads(re.search(r'const photos=(\{.*?\});const photo=', expected).group(1))
    for attempt in range(4):
        page.goto(base + "?verify=" + str(time.time_ns()), wait_until="domcontentloaded", timeout=60000)
        if all(page.locator("#"+a+" .photo-credit").count() for a in photos):
            break
        time.sleep(5)
    for artist, photo in photos.items():
        try:
            card = page.locator("#"+artist)
            card.scroll_into_view_if_needed(timeout=10000)
            img = card.locator("img.artist-photo")
            img.wait_for(state="visible",timeout=20000)
            result = img.evaluate("(i) => ({url:i.currentSrc, width:i.naturalWidth,height:i.naturalHeight,complete:i.complete})")
            if not result["complete"] or not result["width"] or not result["height"]:
                raise ValueError("Image not decoded")
            credit = card.locator(".photo-credit").inner_text()
            if credit != photo["credit"]:
                raise ValueError("Credit missing or incorrect")
            url = result["url"]
            status, mime = responses.get(url, (None, ""))
            if status is None or status >= 400 or not mime.startswith("image/"):
                raise ValueError(f"Image HTTP={status}, MIME={mime}")
            req = urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"})
            with urllib.request.urlopen(req,timeout=20) as r:
                size=len(r.read(8_000_001))
            if not 0 < size <= 8_000_000:
                raise ValueError("Invalid image size")
            msg=f"OK — HTTP {status}, {mime}, {result['width']}×{result['height']}, {size} bytes, credit present"
        except Exception as exc:
            failed=True
            msg="FAIL — "+str(exc).replace("\n"," ")[:350]
            print(f"::warning::{artist}: {msg}")
        summary.append((artist,msg))
    browser.close()
with open(os.environ["GITHUB_STEP_SUMMARY"],"a",encoding="utf-8") as out:
    out.write("## Published artist photo checks\n\n")
    for artist,msg in summary:
        out.write(f"- **{artist}**: {msg}\n")
if failed:
    sys.exit(1)
