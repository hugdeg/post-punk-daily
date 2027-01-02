"""PPD playlist reconciliation — public catalogue metadata only, never audio."""
import argparse
import csv
import json
import os
import re
import time
import unicodedata
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse, urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler

DEEZER = "https://api.deezer.com"
YT = "https://www.googleapis.com/youtube/v3"
MASTER = "16120901463"
YOUTUBE_PLAYLIST = "PLZNxJOLMOIko"
# Exact provider matches verified in playlist membership through Soundiiz.
# The Lines: Soul Jazz Records compilation, 3:25, confirmed 2026-12-27.
VERIFIED_DEEZER = {"the-lines-london": ("2617018692", "400328")}
VERIFIED_VIDEOS = {"static-caravan-leeds": "uZOQCi-Oduc", "the-lines-london": "XoyDyzBIhmQ"}
SELECTIONS_PATH = Path(__file__).resolve().parents[1] / "data/playlist-selections.json"
SELECTIONS = json.loads(SELECTIONS_PATH.read_text(encoding="utf-8")) if SELECTIONS_PATH.exists() else {}
START = "2026-12-24"  # Earlier editorial entries are audited, not automatically inserted.


class APIError(Exception):
    def __init__(self, message, kind="unknown"):
        super().__init__(message)
        self.kind = kind


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def api(url, params=None, *, body=None, bearer=None, form=False):
    """Retry safe reads only; never retry a playlist mutation blindly or log secrets."""
    host = urlparse(url).hostname
    if host not in ("api.deezer.com", "www.googleapis.com", "oauth2.googleapis.com"):
        raise APIError("unexpected API host")
    headers = {"Accept": "application/json", "User-Agent": "PPD-playlist-reconciler/1"}
    if bearer:
        headers["Authorization"] = "Bearer " + bearer
    if body is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded" if form else "application/json"
        body = (urlencode(body) if form else json.dumps(body)).encode()
    if params:
        url += "?" + urlencode(params)
    # GET and OAuth refresh are safe to retry. Playlist POST is not.
    attempts = 3 if body is None or host == "oauth2.googleapis.com" else 1
    for attempt in range(attempts):
        try:
            with build_opener(NoRedirect()).open(Request(url, data=body, headers=headers), timeout=15) as response:
                raw = response.read(4_000_001)
                if len(raw) > 4_000_000:
                    raise APIError("response too large")
                data = json.loads(raw)
            if isinstance(data, dict) and "error" in data:
                provider_error = data["error"]
                # Deezer can return authorization errors with HTTP 200.
                if isinstance(provider_error, dict) and provider_error.get("code") in (200, 300):
                    raise APIError("provider authorization rejected", "auth")
                raise APIError("provider rejected request")
            return data
        except HTTPError as exc:
            kind = "auth" if exc.code in (401, 403) or (host == "oauth2.googleapis.com" and exc.code == 400) else "transient" if exc.code in (408, 429, 500, 502, 503, 504) else "unknown"
        except (URLError, TimeoutError, OSError):
            kind = "transient"
        except (ValueError, TypeError):
            kind = "unknown"
        if kind != "transient" or attempt + 1 == attempts:
            raise APIError("provider unavailable or authorization rejected", kind) from None
        time.sleep(2 ** attempt)
    raise APIError("provider unavailable", "transient")


def norm(s):
    return "".join(c for c in unicodedata.normalize("NFKD", str(s)).casefold() if c.isalnum())


def catalogue(path):
    match = re.search(r"const bands=(\[.*?\]);", Path(path).read_text(), re.S)
    if not match:
        raise ValueError("published catalogue not found")
    return json.loads(match[1])


def track_title(b):
    selected = SELECTIONS.get(b.get("id"), {})
    if selected.get("title"):
        return selected["title"]
    # For exact track URLs only; album links are not songs.
    p = urlparse(b.get("bandcamp") or "")
    m = re.fullmatch(r"/track/([a-z0-9-]+)", p.path)
    if p.scheme != "https" or not p.hostname or not p.hostname.endswith(".bandcamp.com") or not m:
        # An explicit editorial track recommendation remains authoritative when
        # the player links to an album; never infer a title from an album slug.
        if p.scheme == "https" and p.hostname and p.hostname.endswith(".bandcamp.com") and p.path.startswith("/album/"):
            titles = [t.strip().strip("«»“”").strip() for t in re.findall(r"(?:À écouter\s*[:：]|À découvrir avec\s*[:：])\s*([^.!?]+)[.!?]?", b.get("desc", "")) if t.strip()]
            if len(titles) == 1 and len(titles[0]) <= 300:
                return titles[0]
        return None
    slug = m[1]
    # Prefer editorial typography over the URL slug, where they agree.
    for title in re.findall(r'«\s*([^»]+?)\s*»|“([^”]+)”', b.get("desc", "")):
        for t in title:
            if t and norm(t) == norm(slug):
                return t
    for t in re.findall(r"(?:À écouter\s*[:：]|À découvrir avec\s*[:：])\s*([^.!?]+)[.!?]?", b.get("desc", "")):
        if norm(t) == norm(slug): return t.strip()
    return slug.replace("-", " ")


def exact_deezer(b, title, rows):
    artist_url = (b.get("socials") or {}).get("deezer", "")
    m = re.fullmatch(r"https://(?:www\.)?deezer\.com/(?:[a-z]{2}/)?artist/(\d+)/?", artist_url)
    matches = {}
    approved = VERIFIED_DEEZER.get(b.get("id"))
    selected_id=SELECTIONS.get(b.get("id"),{}).get("deezerTrackId")
    for r in rows:
        a = r.get("artist") or {}
        if norm(a.get("name", "")) != norm(b["name"]) or norm(r.get("title", "")) != norm(title):
            continue
        if m and str(a.get("id")) != m[1]:
            continue
        if approved and (str(r.get("id")), str(a.get("id"))) != approved:
            continue
        if selected_id and str(r.get("id"))!=selected_id:
            continue
        if str(r.get("id", "")).isdigit():
            matches[str(r["id"])] = r
    return list(matches)


def deezer_list(token):
    rows = []
    for index in range(0, 10000, 100):
        p = {"index": index, "limit": 100}
        if token:
            p["access_token"] = token
        d = api(f"{DEEZER}/playlist/{MASTER}/tracks", p)
        batch = d["data"]
        rows += batch
        if not d.get("next"):
            return rows
        if not batch:
            break
    raise APIError("incomplete playlist")


def deezer_state(b, title, rows, token, apply):
    if not title:
        return "titre_non_identifie"
    if rows is None:
        return "lecture_impossible"
    if exact_deezer(b, title, rows):
        return "present_verifie"
    try:
        approved = VERIFIED_DEEZER.get(b.get("id"))
        selected_id=SELECTIONS.get(b.get("id"),{}).get("deezerTrackId")
        if approved or selected_id:
            results = {"data": [api(DEEZER + "/track/" + (approved[0] if approved else selected_id))]}
        else:
            results = api(DEEZER + "/search/track", {"q": f'artist:"{b["name"]}" track:"{title}"', "limit": 50})
        ids = exact_deezer(b, title, results["data"])
        if not ids:
            return "aucune_correspondance_exacte"
        if len(ids) != 1 or results.get("next"):
            return "correspondance_ambigue"
        # Historic entries are not backfilled automatically. A new match also needs
        # exact title typography from editorial evidence (not only a URL slug).
        editorial = norm(title) in [norm(t) for pair in re.findall(r'«\s*([^»]+?)\s*»|“([^”]+)”', b.get("desc", "")) for t in pair if t]
        selected=SELECTIONS.get(b.get("id"),{})
        editorial=editorial or norm(selected.get("title",""))==norm(title) or any(
            norm(t)==norm(title) for t in re.findall(r"(?:À écouter\s*[:：]|À découvrir avec\s*[:：])\s*([^.!?]+)[.!?]?", b.get("desc","")))
        if not (token and apply and b["date"] >= START and editorial):
            return "a_ajouter" if token else "autorisation_requise"
        try:
            api(f"{DEEZER}/playlist/{MASTER}/tracks", body={"songs": ids[0], "access_token": token}, form=True)
        except APIError as exc:
            if exc.kind == "auth":
                return "autorisation_requise"
            # The write may have succeeded despite a lost response. Verify only.
        updated = deezer_list(token)
        rows[:] = updated
        return "ajoute_verifie" if ids[0] in {str(x.get("id")) for x in updated} else "ajout_non_confirme"
    except APIError as exc:
        return "autorisation_requise" if exc.kind == "auth" else "operation_non_confirmee"
    except (KeyError, TypeError):
        return "operation_non_confirmee"


def youtube_access():
    vals = [os.getenv(k) for k in ("PPD_YOUTUBE_CLIENT_ID", "PPD_YOUTUBE_CLIENT_SECRET", "PPD_YOUTUBE_REFRESH_TOKEN")]
    if not all(vals):
        return None
    return api("https://oauth2.googleapis.com/token", body=dict(zip(("client_id", "client_secret", "refresh_token"), vals)) | {"grant_type": "refresh_token"}, form=True)["access_token"]


def youtube_list(playlist, bearer):
    ids, page = set(), None
    for _ in range(200):
        p = {"playlistId": playlist, "part": "contentDetails", "maxResults": 50}
        if page:
            p["pageToken"] = page
        d = api(YT + "/playlistItems", p, bearer=bearer)
        ids.update(x["contentDetails"]["videoId"] for x in d["items"])
        page = d.get("nextPageToken")
        if not page:
            return ids
    raise APIError("incomplete YouTube playlist")


def youtube_state(b, ids, playlist, bearer, apply):
    selected=SELECTIONS.get(b.get("id"),{})
    # If the chosen playlist track differs from the player, never use that
    # player's video as a substitute for the chosen track.
    video=selected.get("youtubeId") if selected else b.get("youtubeId") or VERIFIED_VIDEOS.get(b.get("id"))
    if not video or not re.fullmatch(r"[A-Za-z0-9_-]{11}", video):
        return "video_officielle_non_identifiee"
    if not playlist or not bearer:
        return "configuration_requise"
    if ids is None:
        return "lecture_impossible"
    if video in ids:
        return "present_verifie"
    if not apply or b["date"] < START:
        return "a_ajouter"
    try:
        # Only the published, approved exact video, never search-result guesses.
        d = api(YT + "/videos", {"id": video, "part": "status"}, bearer=bearer)
        if not any(x.get("status", {}).get("privacyStatus") in ("public", "unlisted") for x in d["items"]):
            return "video_indisponible"
        try:
            api(YT + "/playlistItems?part=snippet", body={"snippet": {"playlistId": playlist, "resourceId": {"kind": "youtube#video", "videoId": video}}}, bearer=bearer)
        except APIError as exc:
            if exc.kind == "auth":
                return "autorisation_requise"
            # A lost response is not permission to insert another copy.
        updated = youtube_list(playlist, bearer)
        ids.update(updated)
        return "ajoute_verifie" if video in updated else "ajout_non_confirme"
    except APIError as exc:
        return "autorisation_requise" if exc.kind == "auth" else "operation_non_confirmee"
    except (KeyError, TypeError):
        return "operation_non_confirmee"


def run(bands, apply):
    deezer_token = os.getenv("PPD_DEEZER_ACCESS_TOKEN")
    playlist = YOUTUBE_PLAYLIST
    if playlist and not re.fullmatch(r"[A-Za-z0-9_-]{10,100}", playlist):
        playlist = None
    try:
        deezer_rows = deezer_list(deezer_token)
    except (APIError, KeyError, TypeError):
        # A bad write token must not hide membership in the public playlist.
        try:
            deezer_rows = deezer_list(None) if deezer_token else None
        except (APIError, KeyError, TypeError):
            deezer_rows = None
    yt_auth_error = False
    yt_access_failure = False
    try:
        bearer = youtube_access() if playlist else None
        yt_ids = youtube_list(playlist, bearer) if bearer else None
    except APIError as exc:
        yt_auth_error = exc.kind == "auth"
        yt_access_failure = not yt_auth_error
        bearer, yt_ids = None, None
    except (KeyError, TypeError):
        yt_access_failure = True
        bearer, yt_ids = None, None
    rows = []
    for b in sorted(bands, key=lambda x: x["date"]):
        title = track_title(b)
        dz = deezer_state(b, title, deezer_rows, deezer_token, apply)
        yt = youtube_state(b, yt_ids, playlist, bearer, apply)
        if yt_auth_error and yt == "configuration_requise":
            yt = "autorisation_requise"
        if yt_access_failure and yt == "configuration_requise":
            yt = "operation_non_confirmee"
        rows.append({"id": b["id"], "date": b["date"], "artist": b["name"], "track": title,
                     "deezer": dz, "youtube": yt,
                     "soundiiz": "destination_presente_mecanisme_non_verifie" if dz in ("present_verifie", "ajoute_verifie") and yt in ("present_verifie", "ajoute_verifie") else "sync_non_verifiee"})
    return rows


def next_actions(rows):
    """Deduplicate actionable blockers independently of network retry status."""
    actions = {}
    ok = ("present_verifie", "ajoute_verifie")
    if any(r["deezer"] not in ok for r in rows):
        if not os.getenv("PPD_DEEZER_ACCESS_TOKEN") or any(r["deezer"] == "autorisation_requise" for r in rows):
            actions["deezer_authorization"] = "Intervention propriétaire : autoriser l’écriture sur Deezer maître 16120901463 et enregistrer PPD_DEEZER_ACCESS_TOKEN dans les secrets GitHub, ou utiliser Soundiiz connecté. Ne jamais transmettre de jeton en clair."
    if any(r["youtube"] not in ok for r in rows):
        keys = ("PPD_YOUTUBE_CLIENT_ID", "PPD_YOUTUBE_CLIENT_SECRET", "PPD_YOUTUBE_REFRESH_TOKEN")
        if not all(os.getenv(k) for k in keys) or any(r["youtube"] == "autorisation_requise" for r in rows):
            actions["youtube_authorization"] = "Intervention propriétaire : autoriser le compte YouTube PPD pour PLZNxJOLMOIko (OAuth GitHub ou connexion Soundiiz, une seule voie d’écriture)."
    for r in rows:
        if r["deezer"] in ("titre_non_identifie", "aucune_correspondance_exacte", "correspondance_ambigue") or r["youtube"] in ("video_officielle_non_identifiee", "video_indisponible"):
            actions["identify:" + r["id"]] = "Recherche autonome de métadonnées exactes : " + r["artist"] + " — " + (r["track"] or "titre à identifier") + ". Ne demander un choix éditorial que si l’identité reste ambiguë après recherche."
    if any(r["soundiiz"] == "sync_non_verifiee" for r in rows):
        actions["soundiiz_check"] = "Vérifier la connexion et la synchronisation Deezer 16120901463 vers YouTube PLZNxJOLMOIko dans Soundiiz. Aucun abonnement ni remplacement forcé."
    return actions


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalogue", default="index.html")
    parser.add_argument("--output", default="monitoring/playlists")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--artist", help="ID de la seule découverte publiée")
    parser.add_argument("--recent", type=int, choices=range(1,8), help="Rattrapage des découvertes récentes, permaliens vérifiés")
    parser.add_argument("--pending-file",type=Path,help="Au plus dix ID anciens du registre privé")
    args = parser.parse_args()
    if args.pending_file and not args.recent: parser.error("--pending-file requires --recent")
    pending=json.loads(args.pending_file.read_text()) if args.pending_file else []
    if not isinstance(pending,list) or len(pending)>10 or any(not isinstance(x,str) or len(x)>100 or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*",x) for x in pending): parser.error("Invalid pending IDs")
    bands = catalogue(args.catalogue)
    if args.artist:
        bands = [b for b in bands if b.get("id") == args.artist]
        if len(bands) != 1:
            parser.error("Artist ID absent or ambiguous in public catalogue")
    if args.artist and args.recent:
        parser.error("Choose either --artist or --recent")
    unverified=[]
    if args.recent:
        from playlist_after_site import live_html
        from check_artist_permalink import verify
        from zoneinfo import ZoneInfo
        today=datetime.now(ZoneInfo("Europe/Paris")).date()
        start=max(START,(today-timedelta(days=args.recent-1)).isoformat())
        checked=[]
        # Prioritize the immediate seven-day window; cap the entire report at 20.
        candidates=[b for b in bands if start <= b["date"] <= today.isoformat()]
        older={b["id"]:b for b in bands if START<=b["date"]<start}
        candidates+= [older[x] for x in dict.fromkeys(pending) if x in older]
        for b in candidates[:20]:
            if START <= b["date"] <= today.isoformat():
                try:
                    verify(b["id"],live_html(b["id"]),bands)
                    checked.append(b)
                except (OSError,ValueError):
                    print("::warning::Permalink unavailable; no playlist write for "+b["id"])
                    unverified.append({"id":b["id"],"date":b["date"],"artist":b["name"],"track":track_title(b),"deezer":"permalink_non_verifie","youtube":"permalink_non_verifie","soundiiz":"sync_non_verifiee"})
        bands=checked
    if args.apply and not (args.artist or args.recent):
        parser.error("--apply requires --artist or bounded --recent")
    rows = run(bands, args.apply)+unverified
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    actions = next_actions(rows)
    (out / "report.json").write_text(json.dumps({"checked": datetime.now(timezone.utc).isoformat(), "rows": rows, "next_actions": actions}, ensure_ascii=False, indent=2))
    # A transportable metadata list, never a command to overwrite a playlist.
    with (out / "soundiiz-tracklist.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["title", "artist"])
        for r in rows:
            if r["track"]:
                # Avoid spreadsheet formula injection.
                writer.writerow(["'" + s if s.startswith(("=", "+", "-", "@", "\t", "\r")) else s for s in (r["track"], r["artist"])])
    summary = "## Playlists PPD – contrôle indépendant\n\n| Découverte | Deezer | YouTube | Soundiiz |\n|---|---|---|---|\n"
    for r in reversed(rows):
        safe = r["artist"].replace("|", "/").replace("\n", " ")
        summary += f'| {safe} | {r["deezer"]} | {r["youtube"]} | {r["soundiiz"]} |\n'
    summary += "\nSoundiiz : aucune API gratuite ; contrôler la configuration de la synchronisation dans Soundiiz. Une présence sur les deux plateformes ne prouve pas le mécanisme de synchronisation.\n"
    if actions:
        summary += "\n### Actions de reprise (regroupées, sans secrets)\n\n"
        for key, instructions in actions.items():
            summary += "- " + instructions.replace("\n", " ") + "\n"
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
            f.write(summary)
    print(summary)
    newest = max((r["date"] for r in rows), default="")
    if any((args.recent or r["date"] == newest) and (r["deezer"] not in ("present_verifie", "ajoute_verifie") or r["youtube"] not in ("present_verifie", "ajoute_verifie")) for r in rows):
        print("::warning::Une ou plusieurs destinations non confirmées. Consulter le rapport.")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


