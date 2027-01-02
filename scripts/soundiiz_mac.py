"""Optional local UI worker. The owner signs into Soundiiz once in a private browser profile."""
import argparse
import json
import re
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.request import urlopen
from sync_playlists import catalogue, track_title, norm, START, SELECTIONS

HOME = "https://soundiiz.com/webapp/home"
PLAYLISTS = {
    "deezer": "https://soundiiz.com/webapp/playlist/deezer/16120901463",
    "youtube": "https://soundiiz.com/webapp/playlist/youtube/PLZNxJOLMOIko",
}
STATE = Path.home() / "Library/Application Support/Post-Punk-Daily/Playlists"
SITE = "https://post-punk-daily.deghorain.com/"
# Matching names exposed by Soundiiz's accessible search controls.
def exact_option(label, artist, title):
    if not label.startswith("Select : "):
        return False
    return norm(label.removeprefix("Select : ")) == norm(title + ", " + artist)


def open_playlist(page, platform):
    page.goto(PLAYLISTS[platform], wait_until="domcontentloaded", timeout=35000)
    page.get_by_role("button", name="Add track", exact=True).wait_for(timeout=35000)
    page.get_by_role("heading", name="Playlist details").wait_for(timeout=20000)
    # Wait until asynchronous playlist rows exist before looking for duplicates.
    page.get_by_role("link", name="Deezer" if platform == "deezer" else "YouTube", exact=True).nth(1).wait_for(timeout=20000)


def present(page, artist, title):
    # The detail view exposes the track title and artist per row. In uncertain
    # layouts treat an exact title as possible duplicate and avoid adding.
    links = page.get_by_role("link").all()
    for link in links:
        s = link.inner_text().strip()
        if norm(s) in (norm(title), norm(artist + " " + title), norm(title + " " + artist)):
            return True
    return False


def reconcile(page, platform, band):
    title = track_title(band)
    if not title:
        return "titre_non_identifie"
    open_playlist(page, platform)
    if present(page, band["name"], title):
        return "titre_deja_present"
    page.get_by_role("button", name="Add track", exact=True).click()
    search = page.get_by_role("textbox", name="Track or URL")
    search.fill(band["name"] + " " + title)
    search.press("Enter")
    dialog = page.get_by_role("dialog")
    # Soundiiz renders results only after the external provider has responded.
    try:
        dialog.get_by_role("button", name=re.compile(r"^Select : ")).first.wait_for(timeout=20000)
    except Exception:
        return "aucun_resultat_ou_recherche_indisponible"
    candidates = []
    for option in dialog.get_by_role("button", name=re.compile(r"^Select : ")).all():
        label = option.get_attribute("aria-label") or ""
        if exact_option(label, band["name"], title):
            candidates.append(option)
    if len(candidates) != 1:
        return "aucune_correspondance_unique"
    candidates[0].click()
    # Do not retry an uncertain write; re-open and verify on the next run.
    try:
        dialog.wait_for(state="hidden", timeout=25000)
    except Exception:
        return "ajout_non_confirme"
    open_playlist(page, platform)
    return "ajout_verifie" if present(page, band["name"], title) else "ajout_non_confirme"


def refresh_selections():
    """The deployed catalogue and its editorial playlist selection must agree."""
    with urlopen(SITE + "data/playlist-selections.json", timeout=20) as response:
        raw = response.read(200_001)
    if len(raw) > 200_000:
        raise ValueError("playlist selection limit")
    incoming = json.loads(raw)
    if not isinstance(incoming, dict) or len(incoming) > 1000:
        raise ValueError("playlist selection format")
    for aid, selection in incoming.items():
        if not isinstance(aid, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", aid) or not isinstance(selection, dict):
            raise ValueError("playlist selection identity")
        title = selection.get("title")
        if not isinstance(title, str) or not title.strip() or len(title) > 300:
            raise ValueError("playlist selection title")
    SELECTIONS.clear()
    SELECTIONS.update(incoming)


CONFIRMED = ("ajout_verifie", "titre_deja_present")


def recover_row(band, old, today, attempt):
    """Retry only missing destinations, at most three times per day and title.

    A change of editorial title invalidates earlier evidence. Reconciliation
    always reopens the actual playlist before it attempts a write.
    """
    title = track_title(band)
    same_title = old.get("track") == title
    same_day = same_title and old.get("checked_date") == str(today)
    row = {"id": band["id"], "name": band["name"], "track": title,
           "checked_date": str(today), "attempts": {}}
    for platform in PLAYLISTS:
        count = old.get("attempts", {}).get(platform, 0) if same_day else 0
        if same_day and (old.get(platform) in CONFIRMED or count >= 3):
            row[platform] = old[platform]
            row["attempts"][platform] = count
            continue
        row["attempts"][platform] = count + 1
        try:
            row[platform] = attempt(platform, band)
        except Exception:
            row[platform] = "session_ou_service_indisponible"
    return row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--login", action="store_true", help="open a private local browser for the owner to connect")
    args = parser.parse_args()
    from playwright.sync_api import sync_playwright
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    STATE.chmod(0o700)
    lock = STATE / "running.lock"
    try:
        lock.mkdir()
    except FileExistsError:
        print("Une exécution est déjà en cours. Si elle a été interrompue, retirer running.lock après vérification.")
        return 1
    try:
        with sync_playwright() as pw:
            context = pw.chromium.launch_persistent_context(str(STATE / "browser"), headless=not args.login,
                                                            args=["--mute-audio"])
            try:
                page = context.pages[0] if context.pages else context.new_page()
                if args.login:
                    page.goto(HOME)
                    input("Connecter Soundiiz, Deezer et YouTube dans cette fenêtre, puis appuyer sur Entrée ici. ")
                    return 0
                # Only approved articles already deployed to the public site are eligible.
                with urlopen(SITE, timeout=20) as response:
                    data = response.read(2_000_001)
                if len(data) > 2_000_000:
                    raise RuntimeError("site content limit")
                local = STATE / "published.html"
                local.write_bytes(data)
                bands = catalogue(local)
                # Refuse writes when the live editorial selection cannot be read;
                # a stale installed copy must not add the wrong track.
                refresh_selections()
                today = datetime.now(timezone.utc).date()
                # Retry recent titles daily; older entries are not silently backfilled.
                cutoff = max(START, (today - timedelta(days=7)).isoformat())
                selected = [b for b in bands if b.get("date", "") >= cutoff]
                log = STATE / "last-report.json"
                previous = json.loads(log.read_text()) if log.exists() else {}
                prior = {r["id"]: r for r in previous.get("rows", [])}
                results = []
                for b in sorted(selected, key=lambda x:x["date"]):
                    old = prior.get(b["id"], {})
                    row = recover_row(b, old, today, lambda platform, band: reconcile(page, platform, band))
                    results.append(row)
                    log.write_text(json.dumps({"rows":results}, ensure_ascii=False, indent=2))
                print(json.dumps(results, ensure_ascii=False))
                return 0 if all(r.get(p) in ("ajout_verifie", "titre_deja_present") for r in results for p in PLAYLISTS) else 2
            finally:
                context.close()
    finally:
        lock.rmdir()

if __name__ == "__main__":
    sys.exit(main())
