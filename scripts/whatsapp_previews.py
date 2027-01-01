"""Build and verify crawler-readable WhatsApp previews. Hosting is handled separately by the rights gate."""
import argparse
import hashlib
import io
import json
import re
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlencode
from PIL import Image

BASE = "https://post-punk-daily.deghorain.com/"
ROOT = Path("public")
MANIFEST = "data/whatsapp-previews.json"
# Conservative internal compatibility budget, not an official WhatsApp guarantee.
MAX_BYTES = 300_000
UA = "WhatsApp/2.24.0"
FORMATS = {"JPEG": "image/jpeg", "PNG": "image/png"}

def public_https(url):
    u = urlsplit(url)
    return u.scheme == "https" and bool(u.hostname) and not u.username and not u.password

def fetch(url, limit, accept="*/*"):
    if not public_https(url):
        raise ValueError("HTTPS required")
    request = urllib.request.Request(url, headers={
        "User-Agent": UA, "Accept": accept,
        "Accept-Encoding": "identity", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(request, timeout=15) as result:
        if result.status != 200 or not public_https(result.url):
            raise ValueError("Invalid HTTP response")
        data = result.read(limit + 1)
        if not 0 < len(data) <= limit:
            raise ValueError("Response exceeds compatibility budget")
        return data, result.headers.get_content_type()

def fetch_image(url, limit):
    # Some image CDNs negotiate WebP even for a .jpg URL. Request the formats
    # supported by the preview manifest while leaving page requests unchanged.
    # This fetch does not copy or rehost an editorial photograph.
    return fetch(url, limit, accept="image/jpeg,image/png;q=0.9")

def image_info(data, mime):
    if not 0 < len(data) <= MAX_BYTES:
        raise ValueError("Image exceeds compatibility budget")
    with Image.open(io.BytesIO(data)) as im:
        w, h = im.size
        if FORMATS.get(im.format) != mime or min(w, h) < 200 or max(w, h) > 3 * min(w, h) or w * h > 40_000_000:
            raise ValueError("Image format or dimensions unsuitable")
        im.verify()
    return dict(type=mime, width=w, height=h, sha256=hashlib.sha256(data).hexdigest(),
                bytes=len(data))

def local_image(root, url):
    path = root / url.removeprefix(BASE)
    mime = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png"}.get(path.suffix.lower())
    return image_info(path.read_bytes(), mime)

def select_preview(root, artist, photo, retrieve=fetch_image):
    # Explicit editorial previews retain priority. A corrupt file must not
    # prevent publication of an otherwise valid page; log the incident and try
    # the existing original artwork, then the original PPD preview card.
    supplied = "data/whatsapp-photos/" + artist + ".jpg"
    if (root / supplied).is_file():
        url = BASE + supplied
        try:
            return dict(url=url, kind="photo", **local_image(root, url))
        except Exception:
            print(f"::warning::{artist}: supplied preview unusable; trying existing preview fallback")
    # An editorial-only permission must not create a new social preview.
    if photo and photo.get("editorial_only") is True:
        url = BASE + "data/social/" + artist + ".jpg"
        return dict(url=url, kind="card", **local_image(root, url))
    original = urljoin(BASE, photo.get("url") or "") if photo else ""
    if original and original != BASE and public_https(original):
        try:
            info = local_image(root, original) if original.startswith(BASE) else image_info(*retrieve(original, MAX_BYTES))
            result = dict(url=original, kind="photo", **info)
            if original.startswith(BASE+"data/artist-photos/") and public_https(photo.get("originalUrl") or ""):
                result["source_url"] = photo["originalUrl"]
            return result
        except Exception as exc:
            print(f"::warning::{artist}: external/artist image unsuitable for WhatsApp ({exc}); using original PPD card")
    # Existing original branded card, not a copy or derivative of the artist photo.
    url = BASE + "data/social/" + artist + ".jpg"
    return dict(url=url, kind="card", **local_image(root, url))

def share_url(artist, info, lang="fr"):
    path = ("en/" if lang == "en" else "") + "artistes/" + artist + "/"
    return BASE + path + "?" + urlencode(dict(utm_source="whatsapp", utm_medium="social",
        utm_campaign="decouvertes", preview=info["sha256"][:12]))

def build(root=ROOT, retrieve=fetch_image):
    html = (root / "index.html").read_text(encoding="utf-8")
    bands = json.loads(re.search(r"const bands=(\[[\s\S]*?\]);", html)[1])
    photos = json.loads(re.search(r"const photos=(\{[\s\S]*?\});const photo=", html)[1])
    def choose(b):
        artist = b["id"]
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", artist):
            raise ValueError("Invalid artist ID")
        # Recent mobile imports embed photo in band; older ones use the registry.
        return artist, select_preview(root, artist, b.get("photo") or photos.get(artist), retrieve)
    with ThreadPoolExecutor(max_workers=4) as pool:
        previews = dict(pool.map(choose, bands))
    (root / MANIFEST).write_text(json.dumps(previews, indent=2) + "\n", encoding="utf-8")
    # The existing social manifest remains the source of manual WhatsApp messages.
    manifest = root / "data/social-publications.json"
    entries = json.loads(manifest.read_text(encoding="utf-8"))
    for entry in entries:
        entry["whatsapp"] = entry["whatsapp"].removesuffix(entry["url"]) + share_url(entry["id"], previews[entry["id"]])
    manifest.write_text(json.dumps(entries, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for artist, info in previews.items():
        print(f"WhatsApp {artist}: {info['kind']} {info['width']}x{info['height']} {info['bytes']} bytes")

class Head(HTMLParser):
    def __init__(self, data):
        super().__init__()
        self.in_head = False
        self.meta = {}
        self.canonical = None
        self.feed(data.decode("utf-8"))
    def handle_starttag(self, tag, attrs):
        if tag == "head":
            self.in_head = True
        if not self.in_head:
            return
        a = dict(attrs)
        if tag == "meta" and a.get("property", "").startswith("og:"):
            k = a["property"]
            if k in self.meta:
                raise ValueError("Duplicate " + k)
            self.meta[k] = a.get("content", "")
        if tag == "link" and a.get("rel") == "canonical":
            self.canonical = a.get("href")
    def handle_endtag(self, tag):
        if tag == "head":
            self.in_head = False

def verify_page(data, canonical, info):
    page = Head(data)
    expected = {"og:url": canonical, "og:image": info["url"],
        "og:image:secure_url": info["url"], "og:image:type": info["type"],
        "og:image:width": str(info["width"]), "og:image:height": str(info["height"])}
    if page.canonical != canonical or any(page.meta.get(k) != v for k, v in expected.items()):
        raise ValueError("Wrong or incomplete preview: " + canonical)
    if not all(page.meta.get(key) for key in ("og:title", "og:description", "og:image:alt")):
        raise ValueError("Missing preview text: " + canonical)

def verify(root=ROOT, live=False, artist=None, latest=False, require_photo=False):
    if artist and not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", artist):
        raise ValueError("Invalid artist ID")
    if live:
        previews = json.loads(fetch(BASE + MANIFEST, 1_000_000)[0])
        if (root / MANIFEST).exists() and previews != json.loads((root / MANIFEST).read_text(encoding="utf-8")):
            raise ValueError("Published preview manifest differs from build")
    else:
        previews = json.loads((root / MANIFEST).read_text(encoding="utf-8"))
    ids = [artist] if artist else list(previews)[:1] if latest else list(previews)
    if not ids:
        raise ValueError("Empty catalog")
    def one(a):
        info = previews[a]
        for lang in ("fr", "en"):
            path = ("en/" if lang == "en" else "") + "artistes/" + a + "/"
            target = root / path / "index.html"
            # French always exists; English only when generated.
            if lang == "en" and not target.exists():
                continue
            data = fetch(share_url(a, info, lang), 2_000_000)[0] if live else target.read_bytes()
            verify_page(data, BASE + path, info)
        if live:
            actual = image_info(*fetch_image(info["url"], MAX_BYTES))
        elif info["url"].startswith(BASE):
            actual = local_image(root, info["url"])
        else:
            actual = info  # External image already probed in build.
        if any(actual[k] != info[k] for k in ("type", "width", "height", "sha256", "bytes")):
            raise ValueError("Image changed since build: " + a)
        if info["kind"] != "photo":
            print(f"::warning::WhatsApp {a}: fallback card only; artist photo not verified")
            if require_photo:
                raise ValueError("WhatsApp artist photo unavailable: " + a)
        else:
            print(f"PASS WhatsApp {a}: photo {info['width']}x{info['height']} {info['bytes']} bytes {share_url(a, info)}")
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(one, ids))

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["build", "check", "live"])
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--artist")
    target.add_argument("--latest", action="store_true", help="Check first (latest) discovery in the catalogue preview manifest")
    parser.add_argument("--require-photo", action="store_true", help="Treat fallback card as a photo incident")
    args = parser.parse_args()
    if args.mode == "build":
        build()
    else:
        for attempt in range(3 if args.mode == "live" else 1):
            try:
                verify(live=args.mode == "live", artist=args.artist, latest=args.latest, require_photo=args.require_photo)
                break
            except Exception:
                if args.mode != "live" or attempt == 2:
                    raise
                time.sleep(15)
