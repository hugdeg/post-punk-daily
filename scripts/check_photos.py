"""Check actual rendered artist images on the published website."""
import json, os, re, sys, time, urllib.request, urllib.parse
from playwright.sync_api import sync_playwright

base = sys.argv[1]
summary = []
failed = False
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(locale="fr-FR")
    page.add_init_script("if(location.hostname==='post-punk-daily.deghorain.com')localStorage.setItem('ppd-audience',JSON.stringify({value:'no',version:3,at:Date.now()}))")
    page.route("https://gyyhspebogiqwberxnid.supabase.co/**",lambda r:r.abort() if r.request.method not in ("GET","OPTIONS") else r.continue_())
    responses = {}
    def record_response(response):
        # currentSrc remains the requested URL even when the browser follows redirects.
        # Associate the final response with each URL in its actual request chain.
        value = (response.status, response.headers.get("content-type", ""))
        request = response.request
        while request:
            responses[request.url] = value
            request = request.redirected_from
    page.on("response", record_response)
    expected = open("public/index.html", encoding="utf-8").read()
    photos = json.loads(re.search(r'const photos=(\{.*?\});const photo=', expected).group(1))
    bands=json.loads(re.search(r'const bands=(\[.*?\]);',expected).group(1))
    photos={b["id"]:b.get("photo") or photos[b["id"]] for b in bands}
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
            page.wait_for_function("(id)=>{const i=document.querySelector('#'+id+' img.artist-photo');return i&&i.complete&&i.naturalWidth>0}",arg=artist,timeout=10000)
            result = img.evaluate("(i) => ({url:i.currentSrc, width:i.naturalWidth,height:i.naturalHeight,complete:i.complete})")
            if not result["complete"] or not result["width"] or not result["height"]:
                raise ValueError("Image not decoded")
            credit = card.locator(".photo-credit").inner_text()
            url = result["url"]
            fallback = photo.get("externalFallback")
            expected_photo = fallback if fallback and url == fallback["url"] else photo
            if credit != expected_photo["credit"] or card.locator(".photo-credit").get_attribute("href") != expected_photo["source"]:
                raise ValueError("Credit/source missing or incorrect")
            status, mime = responses.get(url, (None, ""))
            if status is None or not 200 <= status < 300 or not mime.startswith("image/"):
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
        print("PPD_PHOTO",artist,msg,flush=True)
        summary.append((artist,msg))
    browser.close()
with open(os.environ["GITHUB_STEP_SUMMARY"],"a",encoding="utf-8") as out:
    out.write("## Published artist photo checks\n\n")
    for artist,msg in summary:
        out.write(f"- **{artist}**: {msg}\n")
if failed:
    sys.exit(1)
