"""Validate artist photos and resolve only explicitly approved alternatives."""
import json, pathlib, urllib.request, urllib.parse, re, io, os
from PIL import Image
root = pathlib.Path("public")
path = root / "index.html"
html = path.read_text(encoding="utf-8")
match = re.search(r'const photos=(\{.*?\});const photo=', html)
if not match:
    raise SystemExit("Photo configuration missing")
photos = json.loads(match.group(1))
report = []
def fetch(url):
    if urllib.parse.urlparse(url).scheme != "https":
        raise ValueError("HTTPS required")
    req = urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0 (compatible; Post-Punk-Daily/1.0)"})
    with urllib.request.urlopen(req, timeout=15) as response:
        data = response.read(8_000_001)
        mime = response.headers.get_content_type()
    if not 0 < len(data) <= 8_000_000 or mime not in ("image/jpeg","image/png","image/webp"):
        raise ValueError("Invalid image format or size")
    with Image.open(io.BytesIO(data)) as im:
        if im.width < 160 or im.height < 160 or im.width * im.height > 40_000_000:
            raise ValueError("Invalid dimensions")
        im.verify()
    return data, {"image/jpeg":"jpg","image/png":"png","image/webp":"webp"}[mime]
for artist, photo in photos.items():
    original = {k: photo[k] for k in ("url","credit","source","creditEn") if k in photo}
    fallback = photo.get("externalFallback")
    candidates = [dict(photo)] + ([fallback] if fallback else []) + [c for c in photo.get("alternatives",[]) if c.get("reuse_authorized") and c.get("credit") and c.get("source")]
    errors = []
    for candidate in candidates:
        try:
            if not candidate.get("credit") or not candidate.get("source"):
                raise ValueError("Missing attribution")
            data, ext = fetch(candidate["url"])
            photo.update({k:candidate[k] for k in ("url","credit","source")})
            if candidate is fallback:
                photo["externalFallback"] = original
                if candidate.get("creditEn"):
                    photo["creditEn"] = candidate["creditEn"]
                else:
                    photo.pop("creditEn", None)
            if candidate.get("reuse_authorized"):
                dest = pathlib.Path("images") / (artist+"."+ext)
                (root/dest).parent.mkdir(exist_ok=True)
                (root/dest).write_bytes(data)
                photo["url"] = dest.as_posix()
                status = "Verified and copied locally"
            else:
                status = "Verified external image; reuse permission unconfirmed"
            break
        except Exception as exc:
            errors.append(str(exc))
    else:
        status = "Unavailable — source link retained; no substitute misidentified"
        print(f"::warning::{artist}: {status}; {'; '.join(errors)}")
        # A registered second host still deserves a real browser attempt;
        # a build-time failure is not proof that both public images are gone.
        if not fallback:
            photo["url"] = ""
    report.append(f"- **{artist}**: {status}")
html = html[:match.start(1)] + json.dumps(photos, ensure_ascii=False) + html[match.end(1):]
path.write_text(html, encoding="utf-8")
if os.environ.get("GITHUB_STEP_SUMMARY"):
    with open(os.environ["GITHUB_STEP_SUMMARY"],"a",encoding="utf-8") as out:
        out.write("## Image preparation\n\n"+"\n".join(report)+"\n")
