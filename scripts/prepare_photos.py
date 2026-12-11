"""Download configured press images with attribution into the published artifact."""
import json, pathlib, urllib.request, re
root = pathlib.Path("public")
path = root / "index.html"
html = path.read_text(encoding="utf-8")
match = re.search(r'const photos=(\{.*?\});const photo=', html)
if not match:
    raise SystemExit("Photo configuration missing")
photos = json.loads(match.group(1))
for artist, photo in photos.items():
    # Attribution alone does not establish permission. Only cache explicitly approved assets.
    if not photo.get("reuse_authorized", False):
        print(f"::warning::{artist}: reuse permission unconfirmed; retaining source link")
        continue
    try:
        req = urllib.request.Request(photo["url"], headers={"User-Agent":"Post-Punk-Daily/1.0"})
        with urllib.request.urlopen(req, timeout=30) as response:
            data = response.read(8_000_001)
            mime = response.headers.get_content_type()
        if len(data)>8_000_000 or mime not in ("image/jpeg","image/png","image/webp"):
            raise ValueError("Invalid image format or size")
        ext = {"image/jpeg":"jpg","image/png":"png","image/webp":"webp"}[mime]
        if not (data.startswith(b"\xff\xd8\xff") if ext=="jpg" else data.startswith(b"\x89PNG\r\n\x1a\n") if ext=="png" else data[:4]==b"RIFF" and data[8:12]==b"WEBP"):
            raise ValueError("Invalid image signature")
        dest = pathlib.Path("images") / (artist+"."+ext)
        (root/dest).parent.mkdir(exist_ok=True)
        (root/dest).write_bytes(data)
        photo["url"] = dest.as_posix()
        print(f"Downloaded {artist}")
    except Exception as exc:
        print(f"::warning::{artist}: {exc}")
html = html[:match.start(1)] + json.dumps(photos, ensure_ascii=False) + html[match.end(1):]
path.write_text(html, encoding="utf-8")
