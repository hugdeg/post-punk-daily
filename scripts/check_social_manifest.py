"""Verify deployed public social manifest/cards against the exact built artifact.
No network publication, no authenticated calls, read-only HTTPS GETs.
"""
import argparse, concurrent.futures, hashlib, io, json, time, urllib.request
from pathlib import Path
from PIL import Image

BASE="https://post-punk-daily.deghorain.com/"
ROOT=Path("public")

def fetch(path, max_bytes=2_000_000):
    request=urllib.request.Request(BASE+path,headers={"Cache-Control":"no-cache","User-Agent":"PostPunkDaily-Monitor/1.0"})
    with urllib.request.urlopen(request,timeout=15) as result:
        if result.status!=200 or result.url!=BASE+path:
            raise ValueError("Unexpected response: "+path)
        data=result.read(max_bytes+1)
        if len(data)>max_bytes:
            raise ValueError("Oversized response: "+path)
        return data

def verify(read):
    path="data/social-publications.json"
    published=json.loads(read(path))
    expected=json.loads((ROOT/path).read_text(encoding="utf-8"))
    assert published and published==expected,"Published catalog differs from deployment artifact"
    def card(artist):
        path="data/social/"+artist["id"]+".jpg"
        assert artist["image"]==BASE+path,"Invalid public card URL"
        actual=read(path)
        assert hashlib.sha256(actual).digest()==hashlib.sha256((ROOT/path).read_bytes()).digest(),"Card differs from deployment: "+artist["id"]
        with Image.open(io.BytesIO(actual)) as im:
            assert im.format=="JPEG" and im.size==(1080,1080),"Invalid social card: "+artist["id"]
            im.verify()
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        list(executor.map(card,published))
    print("PASS social manifest and",len(published),"JPEG cards (1080x1080) match deployment")

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--live",action="store_true")
    args=parser.parse_args()
    for attempt in range(3 if args.live else 1):
        try:
            verify(fetch if args.live else lambda p:(ROOT/p).read_bytes())
            break
        except Exception as exc:
            if not args.live or attempt==2:
                raise
            print("Propagation check:",str(exc))
            time.sleep(20)
