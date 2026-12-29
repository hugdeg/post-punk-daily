"""Resolve a single approved discovery and verify its live permalink before dispatch."""
import json
import os
import re
import time
import urllib.request
from pathlib import Path
from check_artist_permalink import verify, BASE

def select_target(event, verified_artist="", explicit_artist=""):
    # Scheduled builds and technical pushes must not rewrite history.
    artist = verified_artist if event == "push" else explicit_artist if event == "workflow_dispatch" else ""
    if artist and (len(artist)>100 or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", artist)):
        raise ValueError("Invalid playlist target")
    return artist

def live_html(artist):
    url=BASE+"artistes/"+artist+"/"
    req=urllib.request.Request(url,headers={"User-Agent":"Post-Punk-Daily/playlist-live-proof","Cache-Control":"no-cache"})
    with urllib.request.urlopen(req,timeout=25) as response:
        if response.geturl()!=url or response.status!=200:
            raise ValueError("Unexpected permalink response")
        raw=response.read(2_000_001)
        if len(raw)>2_000_000: raise ValueError("Artist page too large")
        return raw.decode("utf-8")

def verified_target(event, verified_artist, explicit_artist, catalogue, fetch=live_html, attempts=4, pause=time.sleep):
    artist=select_target(event,verified_artist,explicit_artist)
    if not artist:return ""
    for i in range(attempts):
        try:
            verify(artist,fetch(artist),catalogue)
            return artist
        except (OSError,ValueError):
            if i==attempts-1:raise
            pause(4)

def main():
    event=os.environ.get("GITHUB_EVENT_NAME","")
    verified=os.environ.get("PPD_VERIFIED_ARTIST","")
    explicit=os.environ.get("PPD_EXPLICIT_ARTIST","")
    artist=select_target(event,verified,explicit)
    if not artist:
        print("No new discovery in this deployment; playlists unchanged.")
        return
    catalogue=json.loads(re.search(r"const bands=(\[[\s\S]*?\]);",Path("index.html").read_text(encoding="utf-8"))[1])
    artist=verified_target(event,verified,explicit,catalogue)
    with open(os.environ["GITHUB_OUTPUT"],"a") as out:out.write("artist="+artist+"\n")
    with open(os.environ["GITHUB_STEP_SUMMARY"],"a") as out:out.write("### Fiche publiée\n\n"+BASE+"artistes/"+artist+"/\n")
if __name__=="__main__":main()
