"""Public discovery catalog and original social cards; no private data or remote photos."""
import datetime as dt
import json
import re
import unicodedata
from pathlib import Path

BASE = "https://post-punk-daily.deghorain.com/"
ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")

def catalog(source=Path("index.html")):
    literal = re.search(r"const bands=(\[[\s\S]*?\]);", source.read_text(encoding="utf-8"))
    if not literal:
        raise ValueError("Missing discovery catalog")
    bands = json.loads(literal[1])
    out, seen = [], set()
    for b in bands:
        slug = b["id"]
        if not ID.fullmatch(slug) or len(slug) > 100 or slug in seen:
            raise ValueError("Invalid/duplicate artist ID")
        seen.add(slug)
        date = dt.date.fromisoformat(b["date"]).isoformat()
        name = b["name"].strip()
        desc = re.sub(r"\s+", " ", b["desc"].replace("*", "")).strip()
        genre = " / ".join(b["genres"])
        origin = ", ".join(filter(None, (b.get("city"), b.get("country"))))
        if not (name and desc and genre and origin) or len(name)>140:
            raise ValueError("Incomplete discovery " + slug)
        url = BASE + "artistes/" + slug + "/"
        nick = b.get("suggestedBy")
        credit = ""
        if nick is not None:
            if not isinstance(nick,str) or not 2<=len(nick)<=32 or nick!=nick.strip() or unicodedata.category(nick[0])[0] not in "LN" or not all(unicodedata.category(c)[0] in "LN" or c in " _-" for c in nick) or not any(unicodedata.category(c)[0]=="L" for c in nick):
                raise ValueError("Invalid public suggestion nickname: " + slug)
            credit = "\n\nProposé par : "+nick
        text = f"🎧 {name}\n{genre} • {origin}\n\n{desc}{credit}\n\nÉcoutez : {url}\n\n#PostPunkDaily #PostPunk #DecouverteMusicale"
        if len(text)>2000:
            raise ValueError("Caption too long: " + slug)
        out.append(dict(id=slug, date=date, name=name, genre=genre, origin=origin,
                        text=text, url=url, image=BASE+"data/social/"+slug+".jpg",
                        whatsapp=f"*{name}*\n{genre} • {origin}\n\n{desc}{credit}\n\n🎧 {url}"))
    return sorted(out, key=lambda a: (a["date"], a["id"]))

def make_card(artist, target):
    from PIL import Image, ImageDraw, ImageFont
    fonts = Path("/usr/share/fonts/truetype/dejavu")
    def font(n, bold=False):
        return ImageFont.truetype(str(fonts / ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")), n)
    image = Image.new("RGB", (1080, 1080), "#151515")
    d = ImageDraw.Draw(image)
    d.rectangle((0,0,1080,18), fill="#ff594d")
    d.text((76,76), "POST-PUNK DAILY.", font=font(45, True), fill="#ff594d")
    d.line((76,156,1004,156),fill="#686868",width=2)
    d.text((76,205), "DÉCOUVERTE MUSICALE", font=font(31,True),fill="#d0d0d0")
    def fit_lines(text, max_size, min_size, max_width, max_lines, bold):
        for size in range(max_size,min_size-1,-2):
            f=font(size,bold)
            rows=[]; line=""
            for word in text.split():
                test=(line+" "+word).strip()
                if d.textlength(test,font=f)>max_width and line:
                    rows.append(line); line=word
                else: line=test
            if line: rows.append(line)
            if len(rows)<=max_lines and all(d.textlength(row,font=f)<=max_width for row in rows):
                return rows,f,size
        raise ValueError("Text does not fit social card: "+artist["id"])
    rows,f,size=fit_lines(artist["name"],110,32,925,3,True)
    y=300
    for row in rows:
        d.text((76,y),row,font=f,fill="#f7f5ee",anchor="lt")
        y+=size+18
    y=max(y+38,700)
    for value,color in [(artist["genre"],"#ff594d"),(artist["origin"],"#e5e5e5")]:
        rows,f,size=fit_lines(value,40,22,925,2,False)
        for row in rows:
            d.text((76,y),row,font=f,fill=color,anchor="lt");y+=size+8
        y+=10
    if y>955: raise ValueError("Card content too tall: "+artist["id"])
    d.line((76,962,1004,962),fill="#686868",width=2)
    d.text((76,992),"post-punk-daily.deghorain.com",font=font(30),fill="#e5e5e5")
    target.parent.mkdir(parents=True,exist_ok=True)
    image.save(target, "JPEG", quality=92, optimize=True)

def build(root=Path("public")):
    entries=catalog(root/"index.html")
    for a in entries:
        make_card(a,root/"data"/"social"/(a["id"]+".jpg"))
    (root/"data"/"social-publications.json").write_text(json.dumps(entries,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"Social assets generated: {len(entries)}")

if __name__=="__main__":
    build()
