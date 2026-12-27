"""Verify the new artist page without depending on external photo URLs."""
import re
import sys
import json
from html.parser import HTMLParser
from pathlib import Path

BASE = "https://post-punk-daily.deghorain.com/"

class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.canonicals=[]
        self.titles=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="link" and a.get("rel")=="canonical":
            self.canonicals.append(a.get("href"))
        if tag=="meta" and a.get("property")=="og:title":
            self.titles.append(a.get("content",""))

def verify(artist,html,catalogue):
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*",artist) or len(artist)>100:
        raise ValueError("Invalid artist")
    matches=[b for b in catalogue if b["id"]==artist]
    if len(matches)!=1:
        raise ValueError("Missing or ambiguous artist")
    parser=Page()
    parser.feed(html)
    if parser.canonicals!=[BASE+"artistes/"+artist+"/"] or len(parser.titles)!=1 or matches[0]["name"] not in parser.titles[0]:
        raise ValueError("Incorrect live page")
    print("PASS artist permalink:",artist)

if __name__=="__main__":
    artist,page=sys.argv[1:]
    bands=json.loads(re.search(r"const bands=(\[[\s\S]*?\]);",Path("index.html").read_text(encoding="utf-8"))[1])
    verify(artist,Path(page).read_text(encoding="utf-8"),bands)
