"""Validate artist photos and resolve only explicitly approved alternatives."""
import json, pathlib, urllib.request, urllib.parse, re, io, os, hashlib
from PIL import Image
root = pathlib.Path("public")
path = root / "index.html"
html = path.read_text(encoding="utf-8")
match = re.search(r'const photos=(\{.*?\});const photo=', html)
if not match:
    raise SystemExit("Photo configuration missing")
photos = json.loads(match.group(1))
report = []
DEFAULT_LIMIT = 8_000_000
AUTHORIZED_LIMIT = 32_000_000
rights_path = pathlib.Path("docs/photo-rights.json")
rights = json.loads(rights_path.read_text(encoding="utf-8")) if rights_path.is_file() else []
def authorized(artist, candidate):
    rows = [r for r in rights if r.get("artist") == artist and all(r.get(k) == candidate.get(k) for k in ("url", "source", "credit"))]
    return len(rows) == 1 and rows[0].get("status") == "authorized" and isinstance(rows[0].get("permission_evidence"), str) and bool(rows[0]["permission_evidence"].strip()) and rows[0].get("local_hosting") is not False
def fetch(url, approved=False, artist=None):
    if urllib.parse.urlparse(url).scheme != "https":
        raise ValueError("HTTPS required")
    limit = AUTHORIZED_LIMIT if approved else DEFAULT_LIMIT
    public_prefix = "https://post-punk-daily.deghorain.com/data/artist-photos/"
    if url.startswith(public_prefix):
        name = url.removeprefix(public_prefix)
        local = re.fullmatch(r"([a-z0-9]+(?:-[a-z0-9]+)*)-([a-f0-9]{16})\.(jpg|png|webp)", name)
        if not approved or not local or local[1] != artist:
            raise ValueError("Unapproved or invalid local artist photo")
        target = root / "data/artist-photos" / name
        if target.stat().st_size > limit:
            raise ValueError("Local image exceeds size budget")
        data = target.read_bytes()
        if hashlib.sha256(data).hexdigest()[:16] != local[2]:
            raise ValueError("Local image digest mismatch")
        mime = {"jpg":"image/jpeg","png":"image/png","webp":"image/webp"}[local[3]]
    else:
        req = urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0 (compatible; Post-Punk-Daily/1.0)"})
        with urllib.request.urlopen(req, timeout=15) as response:
            data = response.read(limit + 1)
            mime = response.headers.get_content_type()
    if not 0 < len(data) <= limit:
        raise ValueError("Invalid image size (limit "+str(limit)+" bytes)")
    formats = {"JPEG":("image/jpeg","jpg"),"PNG":("image/png","png"),"WEBP":("image/webp","webp")}
    with Image.open(io.BytesIO(data)) as im:
        detected = formats.get(im.format)
        if not detected or (mime != detected[0] and not (approved and mime in ("application/octet-stream", "image/jpg"))):
            raise ValueError("Invalid image format or MIME")
        if im.width < 160 or im.height < 160 or im.width * im.height > 40_000_000:
            raise ValueError("Invalid dimensions")
        im.verify()
    return data, detected[1]
for artist, photo in photos.items():
    original = {k: photo[k] for k in ("url","credit","source","creditEn") if k in photo}
    fallback = photo.get("externalFallback")
    candidates = [dict(photo)] + ([fallback] if fallback else []) + [c for c in photo.get("alternatives",[]) if c.get("reuse_authorized") and c.get("credit") and c.get("source")]
    errors = []
    for candidate in candidates:
        try:
            if not candidate.get("credit") or not candidate.get("source"):
                raise ValueError("Missing attribution")
            data, ext = fetch(candidate["url"], approved=authorized(artist, candidate), artist=artist)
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
                status = "Verified authorized local original" if candidate["url"].startswith("https://post-punk-daily.deghorain.com/data/artist-photos/") else "Verified external image"
            break
        except Exception as exc:
            if candidate["url"].startswith("https://post-punk-daily.deghorain.com/data/artist-photos/"):
                raise ValueError("Invalid registered local artist photo: "+artist) from exc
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
