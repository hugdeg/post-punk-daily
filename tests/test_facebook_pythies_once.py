import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts/social"))
from unittest import TestCase
from unittest.mock import Mock,patch
from facebook_pythies_once import confirm_photo,select_artist,PAGE,ARTIST,DAY,PHOTO_PATH,git_blob
from catalog import BASE
A={"id":ARTIST,"date":DAY,"url":BASE+"artistes/"+ARTIST+"/","name":"Pythies","text":"Pythies","image":BASE+"data/social/"+ARTIST+".jpg"}
POST={"id":PAGE+"_123","message":"Pythies "+A["url"],"permalink_url":"https://www.facebook.com/"+PAGE+"/posts/123"}
WITH_PHOTO={**POST,"attachments":{"data":[{"type":"photo","media":{"image":{"src":"https://example.invalid/photo"}}}]}}
class TestPythies(TestCase):
 def test_select_exact_approved_photo(self):
    photo=b"\xff\xd8synthetic"
    with patch("facebook_pythies_once.PHOTO_BLOB",git_blob(photo)):
      a=select_artist([A],[A],photo)
      self.assertEqual(a["image"],BASE+PHOTO_PATH)
      self.assertIn("Pythies Lise L promo",a["text"])
      self.assertEqual(select_artist([A],[{**A,"whatsapp":"utm preview"}],photo)["image"],BASE+PHOTO_PATH)
      with self.assertRaises(ValueError): select_artist([A],[{**A,"text":"wrong"}],photo)
      with self.assertRaises(ValueError): select_artist([A],[A],b"different")
 def test_post_with_photo(self):
    query=Mock(side_effect=[{"id":PAGE},{"data":[]},POST,WITH_PHOTO]);send=Mock(return_value=POST["id"])
    self.assertEqual(confirm_photo(A,"fake",query,send)["code"],"confirmed_fb_photo")
    send.assert_called_once_with(A)
 def test_missing_attachment_no_retry(self):
    query=Mock(side_effect=[{"id":PAGE},{"data":[]},POST,POST]);send=Mock(return_value=POST["id"])
    self.assertEqual(confirm_photo(A,"fake",query,send)["state"],"uncertain")
    send.assert_called_once()
 def test_existing_post_no_send(self):
    query=Mock(side_effect=[{"id":PAGE},{"data":[POST]}]);send=Mock()
    self.assertEqual(confirm_photo(A,"fake",query,send)["code"],"existing_post_review_required")
    send.assert_not_called()
