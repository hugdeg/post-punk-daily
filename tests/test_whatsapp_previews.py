"""Offline regression tests, no network requests or real photo copies."""
import io
import json
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import whatsapp_previews as wa

def jpeg(size=(500,500)):
    out = io.BytesIO()
    Image.new("RGB", size, "#cc3333").save(out, "JPEG")
    return out.getvalue()

class PreviewTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        card = self.root / "data/social/test.jpg"
        card.parent.mkdir(parents=True)
        card.write_bytes(jpeg())
        self.photo = {"url":"https://example.com/photo.jpg"}
    def test_editor_supplied_photo_has_priority(self):
        target = self.root / "data/whatsapp-photos/test.jpg"
        target.parent.mkdir(parents=True)
        target.write_bytes(jpeg((1062,980)))
        def fail(*_):
            self.fail("External photo should not be fetched")
        result = wa.select_preview(self.root, "test", self.photo, fail)
        self.assertEqual(result["url"], wa.BASE + "data/whatsapp-photos/test.jpg")
        self.assertEqual(result["kind"], "photo")
        self.assertEqual((result["width"], result["height"]), (1062,980))
        target.write_bytes(b"bad")
        result=wa.select_preview(self.root, "test", self.photo, lambda *_:(jpeg(),"image/jpeg"))
        self.assertEqual(result["url"],self.photo["url"])
        self.assertEqual(result["kind"],"photo")
        def unavailable(*_): raise TimeoutError("synthetic")
        result=wa.select_preview(self.root, "test", self.photo, unavailable)
        self.assertEqual(result["kind"],"card")
    def test_editorial_only_photo_keeps_original_branded_preview(self):
        def fail(*_):
            self.fail("Editorial-only photo should not be fetched for social preview")
        result=wa.select_preview(self.root,"test",{**self.photo,"editorial_only":True},fail)
        self.assertEqual(result["kind"],"card")
        self.assertEqual(result["url"],wa.BASE+"data/social/test.jpg")
    def test_image_fetch_negotiates_jpeg_and_png(self):
        with patch.object(wa, "fetch", return_value=(jpeg(), "image/jpeg")) as fetch:
            result = wa.select_preview(self.root, "test", self.photo)
            fetch.assert_called_once_with(self.photo["url"], wa.MAX_BYTES,
                                          accept="image/jpeg,image/png;q=0.9")
        self.assertEqual(result["kind"], "photo")
        self.assertEqual(result["type"], "image/jpeg")
        self.assertEqual(result["url"], self.photo["url"])
    def test_external_photo_preferred_without_copying(self):
        before = list(self.root.rglob("*"))
        result = wa.select_preview(self.root, "test", self.photo, lambda *_:(jpeg(),"image/jpeg"))
        self.assertEqual(result["url"], self.photo["url"])
        self.assertEqual(result["kind"], "photo")
        self.assertEqual(list(self.root.rglob("*")), before)
    def test_oversize_or_bad_mime_uses_own_card(self):
        for response in [(b"x"*(wa.MAX_BYTES+1),"image/jpeg"),(jpeg(),"text/html"),(jpeg((100,100)),"image/jpeg")]:
            result=wa.select_preview(self.root,"test",self.photo,lambda *_:response)
            self.assertEqual(result["kind"],"card")
            self.assertEqual(result["url"],wa.BASE+"data/social/test.jpg")
    def test_unreachable_uses_own_card(self):
        def fail(*_):
            raise TimeoutError("synthetic")
        result=wa.select_preview(self.root,"test",self.photo,fail)
        self.assertEqual(result["kind"],"card")
    def test_fallback_is_valid_card_but_not_verified_photo(self):
        # A site can be public and valid even while its photo preview is unavailable.
        def unavailable(*_): raise TimeoutError("synthetic")
        card=wa.select_preview(self.root,"test",self.photo,unavailable)
        manifest=self.root / wa.MANIFEST
        manifest.write_text(json.dumps({"test":card}),encoding="utf-8")
        page=self.root/"artistes/test/index.html"
        page.parent.mkdir(parents=True)
        url=wa.BASE+"artistes/test/"
        fields={"og:url":url,"og:image":card["url"],"og:image:secure_url":card["url"],"og:image:type":card["type"],"og:image:width":str(card["width"]),"og:image:height":str(card["height"]),"og:title":"Test","og:description":"Test","og:image:alt":"Test"}
        page.write_text('<head><link rel="canonical" href="'+url+'">'+''.join(f'<meta property="{k}" content="{v}">' for k,v in fields.items())+'</head>',encoding="utf-8")
        wa.verify(root=self.root,artist="test")
        with self.assertRaisesRegex(ValueError,"artist photo unavailable"):
            wa.verify(root=self.root,artist="test",require_photo=True)
        with self.assertRaisesRegex(ValueError,"artist photo unavailable"):
            wa.verify(root=self.root,latest=True,require_photo=True)
    def test_verified_metadata_and_cache_version(self):
        info=wa.select_preview(self.root,"test",self.photo,lambda *_:(jpeg(),"image/jpeg"))
        url=wa.BASE+"artistes/test/"
        fields={"og:url":url,"og:image":info["url"],"og:image:secure_url":info["url"],"og:image:type":"image/jpeg","og:image:width":"500","og:image:height":"500","og:title":"Test","og:description":"Test","og:image:alt":"Test"}
        html='<head><link rel="canonical" href="'+url+'">'+''.join(f'<meta property="{k}" content="{v}">' for k,v in fields.items())+'</head>'
        wa.verify_page(html.encode(),url,info)
        with self.assertRaises(ValueError):
            wa.verify_page(html.replace('content="500"','content="100"').encode(),url,info)
        self.assertIn("preview="+info["sha256"][:12],wa.share_url("test",info))
        self.assertIn("/en/artistes/test/",wa.share_url("test",info,"en"))
if __name__=="__main__":
    unittest.main()
