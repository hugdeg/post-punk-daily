import os
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts'))
import sync_playlists as s

B = {"name":"Static Caravan", "id":"static-caravan-leeds", "date":"2026-12-24",
     "bandcamp":"https://staticcaravan.bandcamp.com/track/british-rail-class-170-turbostar",
     "desc":"À découvrir avec « British Rail Class 170 Turbostar »."}
TRACK = {"id":123,"title":"British Rail Class 170 Turbostar","artist":{"name":"Static Caravan","id":45}}

class Playlists(unittest.TestCase):
    def test_official_youtube_destination(self):
        from pathlib import Path
        from soundiiz_mac import PLAYLISTS
        root = Path(__file__).resolve().parents[1]
        self.assertEqual(s.YOUTUBE_PLAYLIST, "PLZNxJOLMOIko")
        self.assertTrue(PLAYLISTS["youtube"].endswith("/" + s.YOUTUBE_PLAYLIST))
        self.assertIn('id="ppd-youtube-playlist" href="https://www.youtube.com/playlist?list=' + s.YOUTUBE_PLAYLIST + '"', (root / "index.html").read_text(encoding="utf-8"))
        self.assertNotIn("PPD_YOUTUBE_PLAYLIST_ID", (root / ".github/workflows/playlists.yml").read_text(encoding="utf-8"))
    def test_title(self):
        self.assertEqual(s.track_title(B), TRACK["title"])
        self.assertIsNone(s.track_title({**B,"bandcamp":"https://test.bandcamp.com/album/album"}))
    def test_editorial_playlist_title_overrides_player(self):
        b={"id":"barrio-dinamita-alicante","name":"Barrio Dinamita","date":"2026-12-29","bandcamp":"https://flexidiscos.bandcamp.com/track/nueva-era","youtubeId":"abcdefghijk"}
        self.assertEqual(s.track_title(b),"Una Cruz con su sangre")
        self.assertEqual(s.youtube_state(b,set(),"PLtest","token",True),"video_officielle_non_identifiee")
    def test_slug_suffix_not_title(self):
        b={"id":"the-rats-ghent","bandcamp":"https://therrrrats.bandcamp.com/track/boxing-day-4"}
        self.assertEqual(s.track_title(b),"Boxing Day")
    def test_explicit_nonquoted_track_title(self):
        b={"bandcamp":"https://test.bandcamp.com/track/which-way-to-go","desc":"À écouter : Which Way To Go."}
        self.assertEqual(s.track_title(b),"Which Way To Go")
    def test_duplicates(self):
        with patch.object(s,"api") as api:
            self.assertEqual(s.deezer_state(B,TRACK["title"],[TRACK],"token",True),"present_verifie")
            api.assert_not_called()
    def test_unmatched_and_blocked(self):
        with patch.object(s,"api",return_value={"data":[]}):
            self.assertEqual(s.deezer_state(B,TRACK["title"],[],None,True),"aucune_correspondance_exacte")
        self.assertEqual(s.deezer_state(B,TRACK["title"],None,None,True),"lecture_impossible")
    def test_exact_artist(self):
        other = {**TRACK, "artist":{"name":"Static Caravan Records","id":54}}
        self.assertEqual(s.exact_deezer(B,TRACK["title"],[other]),[])
    def test_no_authorization(self):
        with patch.object(s,"api",return_value={"data":[TRACK]}) as api:
            self.assertEqual(s.deezer_state(B,TRACK["title"],[],None,True),"autorisation_requise")
            self.assertEqual(api.call_count,1)
    def test_verify_write(self):
        with patch.object(s,"api",side_effect=[{"data":[TRACK]},True]), patch.object(s,"deezer_list",return_value=[TRACK]):
            self.assertEqual(s.deezer_state(B,TRACK["title"],[],"token",True),"ajoute_verifie")
    def test_the_lines_exact_provider_match(self):
        b = {"name":"The Lines","id":"the-lines-london","date":"2026-12-27","desc":"Écouter « White Night »."}
        track = {"id":2617018692,"title":"White Night","artist":{"name":"The Lines","id":400328}}
        wrong = {**track,"id":888888}
        self.assertEqual(s.exact_deezer(b,"White Night",[wrong,track]),["2617018692"])
        with patch.object(s,"api") as api:
            self.assertEqual(s.deezer_state(b,"White Night",[track],"token",True),"present_verifie")
            self.assertEqual(s.youtube_state(b,{"XoyDyzBIhmQ"},"PLtest","token",True),"present_verifie")
            api.assert_not_called()
        with patch.object(s,"api",return_value=track) as api:
            self.assertEqual(s.deezer_state(b,"White Night",[wrong],None,True),"autorisation_requise")
            api.assert_called_once_with(s.DEEZER + "/track/2617018692")
    def test_no_unverified_video(self):
        self.assertEqual(s.youtube_state({**B,"id":"unknown"},set(),"PLtest","token",True),"video_officielle_non_identifiee")
    def test_youtube_duplicate(self):
        b = {**B,"youtubeId":"abcdefghijk"}
        with patch.object(s,"api") as api:
            self.assertEqual(s.youtube_state(b,{"abcdefghijk"},"PLtest","token",True),"present_verifie")
            api.assert_not_called()
    def test_youtube_verifies_write(self):
        b = {**B,"youtubeId":"abcdefghijk"}
        with patch.object(s,"api",side_effect=[{"items":[{"status":{"privacyStatus":"public"}}]},{}]), patch.object(s,"youtube_list",return_value={"abcdefghijk"}):
            self.assertEqual(s.youtube_state(b,set(),"PLtest","token",True),"ajoute_verifie")


class Recovery(unittest.TestCase):
    def test_album_explicit_recommendation(self):
        b = {**B, "bandcamp": "https://test.bandcamp.com/album/album", "desc": "À écouter : Exact Song."}
        self.assertEqual(s.track_title(b), "Exact Song")
        self.assertIsNone(s.track_title({**b, "desc": "Un album."}))
        self.assertIsNone(s.track_title({**b, "desc": "À écouter : A. À écouter : B."}))

    def test_retry_safe_get_but_never_retry_post(self):
        from urllib.error import URLError
        from unittest.mock import MagicMock
        opener = MagicMock()
        response = MagicMock()
        response.__enter__.return_value.read.return_value = b'{"ok":true}'
        opener.open.side_effect = [URLError("temporary"), response]
        with patch.object(s, "build_opener", return_value=opener), patch.object(s.time, "sleep"):
            self.assertEqual(s.api(s.DEEZER + "/track/123"), {"ok": True})
            self.assertEqual(opener.open.call_count, 2)
        opener.reset_mock(side_effect=True)
        opener.open.side_effect = URLError("temporary")
        with patch.object(s, "build_opener", return_value=opener), patch.object(s.time, "sleep"):
            with self.assertRaises(s.APIError) as err:
                s.api(s.DEEZER + "/playlist/123/tracks", body={"songs":"123"}, form=True)
            self.assertEqual(err.exception.kind, "transient")
            self.assertEqual(opener.open.call_count, 1)

    def test_lost_deezer_write_response_checks_membership_without_second_write(self):
        with patch.object(s, "api", side_effect=[{"data":[TRACK]}, s.APIError("lost", "transient")]) as api, patch.object(s, "deezer_list", return_value=[TRACK]):
            self.assertEqual(s.deezer_state(B,TRACK["title"],[],"token",True),"ajoute_verifie")
            self.assertEqual(api.call_count,2)

    def test_lost_youtube_write_response_checks_membership_without_second_write(self):
        b = {**B, "youtubeId": "abcdefghijk"}
        with patch.object(s, "api", side_effect=[{"items":[{"status":{"privacyStatus":"public"}}]},s.APIError("lost","transient")]) as api, patch.object(s, "youtube_list", return_value={"abcdefghijk"}):
            self.assertEqual(s.youtube_state(b,set(),"PLtest","token",True),"ajoute_verifie")
            self.assertEqual(api.call_count, 2)

    def test_owner_actions_are_deduplicated_and_explicit(self):
        row = {"id":"test-city","artist":"Test","track":"Song","deezer":"autorisation_requise","youtube":"video_officielle_non_identifiee","soundiiz":"sync_non_verifiee"}
        with patch.dict(os.environ, {}, clear=True):
            actions = s.next_actions([row, {**row, "id":"other-city"}])
        self.assertIn("deezer_authorization", actions)
        self.assertIn("youtube_authorization", actions)
        self.assertIn("identify:test-city", actions)
        self.assertIn("soundiiz_check", actions)
        self.assertEqual(len(actions), 5)

class LocalWorker(unittest.TestCase):
    def test_exact_result(self):
        from soundiiz_mac import exact_option
        self.assertTrue(exact_option("Select : British Rail Class 170 Turbostar, Static Caravan", "Static Caravan", "British Rail Class 170 Turbostar"))
        self.assertFalse(exact_option("Select : British Rail Class 170 Turbostar (live), Static Caravan", "Static Caravan", "British Rail Class 170 Turbostar"))
        self.assertFalse(exact_option("Select : British Rail Class 170 Turbostar, Other Artist", "Static Caravan", "British Rail Class 170 Turbostar"))

class LocalRecovery(unittest.TestCase):
    def test_only_failed_destination_retried_and_budget_limited(self):
        from soundiiz_mac import recover_row
        old = {"track": TRACK["title"], "checked_date":"2027-01-02", "deezer":"titre_deja_present", "youtube":"session_ou_service_indisponible", "attempts":{"deezer":1,"youtube":2}}
        result = recover_row(B, old, "2027-01-02", lambda platform, b: "ajout_non_confirme")
        self.assertEqual(result["deezer"], "titre_deja_present")
        self.assertEqual(result["attempts"], {"deezer":1,"youtube":3})
        called = []
        again = recover_row(B, result, "2027-01-02", lambda platform,b: called.append(platform))
        self.assertEqual(called, [])
        self.assertEqual(again["youtube"], "ajout_non_confirme")

    def test_edited_title_invalidates_prior_local_attempts(self):
        from soundiiz_mac import recover_row
        old = {"track":"Old song", "checked_date":"2027-01-02", "deezer":"titre_deja_present", "youtube":"titre_deja_present", "attempts":{"deezer":3,"youtube":3}}
        called = []
        def check(platform, band):
            called.append(platform)
            return "titre_deja_present"
        result = recover_row(B, old, "2027-01-02", check)
        self.assertEqual(called, ["deezer","youtube"])
        self.assertEqual(result["track"], TRACK["title"])
        self.assertEqual(result["attempts"], {"deezer":1,"youtube":1})

class TargetedPublication(unittest.TestCase):
    def test_only_published_artist(self):
        other = {**B, "id": "other"}
        with tempfile.TemporaryDirectory() as out, patch.object(sys, "argv", ["sync_playlists", "--apply", "--artist", B["id"], "--output", out]), patch.object(s, "catalogue", return_value=[B, other]), patch.object(s, "run", return_value=[]) as run:
            self.assertEqual(s.main(), 0)
            run.assert_called_once_with([B], True)
    def test_no_bulk_apply(self):
        with patch.object(sys, "argv", ["sync_playlists", "--apply"]), patch.object(s, "catalogue", return_value=[B]), patch.object(s, "run") as run:
            with self.assertRaises(SystemExit):
                s.main()
            run.assert_not_called()
    def test_unknown_artist_fails_closed(self):
        with patch.object(sys, "argv", ["sync_playlists", "--apply", "--artist", "unknown"]), patch.object(s, "catalogue", return_value=[B]), patch.object(s, "run") as run:
            with self.assertRaises(SystemExit):
                s.main()
            run.assert_not_called()

if __name__ == "__main__":
    unittest.main()


