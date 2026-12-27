"""Synthetic tests of build-time photo fallback; no external network or copies."""
import io
import hashlib
import json
import os
import pathlib
import re
import runpy
import tempfile
import unittest
from unittest.mock import patch
from PIL import Image

SCRIPT=pathlib.Path(__file__).resolve().parents[1]/"scripts"/"prepare_photos.py"
PRIMARY={"url":"https://first.example/image.jpg","credit":"First credit","source":"https://first.example/artist","creditEn":"First EN"}
SECOND={"url":"https://second.example/image.jpg","credit":"Second credit","source":"https://second.example/artist","creditEn":"Second EN"}
class Response(io.BytesIO):
    class Headers:
        def get_content_type(self): return "image/jpeg"
    headers=Headers()

class PhotoFallbackTest(unittest.TestCase):
    def run_case(self, working, *, large=False, authorized=False):
        image=io.BytesIO()
        Image.new("RGB",(200,200)).save(image,format="JPEG")
        data=image.getvalue()+(b"\x00"*8_000_000 if large else b"")
        attempts=[]
        def fetch(req,timeout):
            attempts.append(req.full_url)
            if req.full_url not in working:
                raise TimeoutError("synthetic")
            return Response(data)
        with tempfile.TemporaryDirectory() as d:
            old=os.getcwd()
            try:
                os.chdir(d)
                pathlib.Path("public").mkdir()
                if authorized:
                    pathlib.Path("docs").mkdir()
                    pathlib.Path("docs/photo-rights.json").write_text(json.dumps([{"artist":"artist", **PRIMARY, "status":"authorized", "permission_evidence":"Synthetic", "local_hosting":True}]))
                path=pathlib.Path("public/index.html")
                path.write_text("const photos="+json.dumps({"artist":{**PRIMARY,"externalFallback":SECOND}})+";const photo=")
                with patch("urllib.request.urlopen",side_effect=fetch),patch.dict(os.environ,{},clear=True):
                    runpy.run_path(str(SCRIPT),run_name="__main__")
                result=json.loads(re.search(r'const photos=(\{.*?\});const photo=',path.read_text()).group(1))["artist"]
                self.assertEqual(list(pathlib.Path("public").iterdir()),[path])
                return result,attempts
            finally: os.chdir(old)
    def test_large_photo_requires_exact_authorization(self):
        actual,attempts=self.run_case({PRIMARY["url"]},large=True,authorized=True)
        self.assertEqual(attempts,[PRIMARY["url"]])
        self.assertEqual(actual,{**PRIMARY,"externalFallback":SECOND})
        actual,attempts=self.run_case({PRIMARY["url"]},large=True,authorized=False)
        self.assertEqual(attempts,[PRIMARY["url"],SECOND["url"]])
    def test_authorized_supplied_original_is_read_from_build(self):
        img=io.BytesIO()
        Image.new("RGB",(200,200)).save(img,format="JPEG")
        data=img.getvalue()
        digest=hashlib.sha256(data).hexdigest()
        rel="data/artist-photos/artist-"+digest[:16]+".jpg"
        url="https://post-punk-daily.deghorain.com/"+rel
        photo={"url":url,"source":url,"credit":"Fixture"}
        with tempfile.TemporaryDirectory() as d:
            old=os.getcwd()
            try:
                os.chdir(d)
                p=pathlib.Path("public")/rel
                p.parent.mkdir(parents=True)
                p.write_bytes(data)
                path=pathlib.Path("public/index.html")
                catalog="const photos="+json.dumps({"artist":photo})+";const photo="
                path.write_text(catalog)
                pathlib.Path("docs").mkdir()
                registry=pathlib.Path("docs/photo-rights.json")
                registry.write_text(json.dumps([{"artist":"artist",**photo,"status":"authorized","permission_evidence":"Synthetic","local_hosting":True}]))
                with patch("urllib.request.urlopen",side_effect=AssertionError("network not allowed")),patch.dict(os.environ,{},clear=True):
                    runpy.run_path(str(SCRIPT),run_name="__main__")
                    self.assertEqual(json.loads(re.search(r'const photos=(\{.*?\});const photo=',path.read_text()).group(1))["artist"],photo)
                    path.write_text(catalog)
                    p.write_bytes(data+b"x")
                    with self.assertRaises(ValueError):
                        runpy.run_path(str(SCRIPT),run_name="__main__")
            finally: os.chdir(old)
    def test_primary_success(self):
        actual,attempts=self.run_case({PRIMARY["url"]})
        self.assertEqual(attempts,[PRIMARY["url"]])
        self.assertEqual(actual,{**PRIMARY,"externalFallback":SECOND})
    def test_secondary_success_swaps_all_attribution(self):
        actual,attempts=self.run_case({SECOND["url"]})
        self.assertEqual(attempts,[PRIMARY["url"],SECOND["url"]])
        self.assertEqual(actual,{**SECOND,"externalFallback":PRIMARY})
    def test_both_fail_preserves_registered_urls_for_browser(self):
        actual,attempts=self.run_case(set())
        self.assertEqual(attempts,[PRIMARY["url"],SECOND["url"]])
        self.assertEqual(actual,{**PRIMARY,"externalFallback":SECOND})

if __name__=="__main__": unittest.main()
