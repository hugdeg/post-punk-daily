import io
import hashlib
import json
import pathlib
import re
import sys
import tempfile
import unittest
from PIL import Image
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"scripts"))
from host_authorized_photos import host,BASE,verify,image_extension,LIMIT

class Tests(unittest.TestCase):
    def test_authorized_high_resolution_file_keeps_original_and_checks_format(self):
        image=io.BytesIO()
        Image.new("RGB",(250,250)).save(image,format="JPEG")
        data=image.getvalue()+b"\x00"*8_000_000
        self.assertGreater(len(data),8_000_000)
        self.assertEqual(image_extension(data,"image/jpeg"),"jpg")
        self.assertEqual(image_extension(data,"application/octet-stream"),"jpg")
        with self.assertRaises(ValueError):
            image_extension(data,"text/html")
        with self.assertRaises(ValueError):
            image_extension(b"x"*(LIMIT+1),"image/jpeg")
    def test_supplied_original_is_verified_without_network(self):
        image=io.BytesIO()
        Image.new("RGB",(250,250)).save(image,format="JPEG")
        data=image.getvalue()
        digest=hashlib.sha256(data).hexdigest()
        rel="data/artist-photos/test-"+digest[:16]+".jpg"
        photo={"url":BASE+rel,"source":BASE+rel,"credit":"Fixture","editorial_only":True}
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d)
            p=root/"index.html";p.write_text("const bands="+json.dumps([{"id":"test"}])+";const photos="+json.dumps({"test":photo})+";const photo=")
            target=root/rel;target.parent.mkdir(parents=True);target.write_bytes(data)
            row={"artist":"test",**photo,"status":"authorized","permission_evidence":"Synthetic","sha256":digest}
            def no_network(*_): self.fail("Local original must not be fetched remotely")
            result=host(root,[row],no_network)
            self.assertEqual(result["test"]["sha256"],digest)
            self.assertEqual(target.read_bytes(),data)
            verify(root)
            target.write_bytes(data+b"x")
            with self.assertRaises(ValueError): host(root,[row],no_network)
    def test_exact_permission_only_for_both_catalogue_shapes(self):
        image=io.BytesIO();Image.new("RGB",(250,250)).save(image,format="JPEG");data=image.getvalue()
        def photo(slug):
            return {"url":f"https://example.org/{slug}.jpg","source":"https://example.org/","credit":"Fixture"}
        bands=[{"id":s,"photo":photo(s)} for s in ("inline","pending","denied","mismatch","failed")]
        bands.append({"id":"legacy"})
        photos={"legacy":photo("legacy")}
        def rights(s,status="authorized",**kw):
            return {"artist":s,**photo(s),"status":status,"permission_evidence":"Synthetic",**kw}
        rows=[rights("inline"),rights("legacy"),rights("pending","pending_editor_approved"),rights("denied",local_hosting=False),rights("failed"),dict(rights("mismatch"),credit="Different")]
        calls=[]
        def retrieve(url):
            calls.append(url)
            if url.endswith("/failed.jpg"):raise TimeoutError()
            return data,"image/jpeg"
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d)
            p=root/"index.html";p.write_text("const bands="+json.dumps(bands)+";const photos="+json.dumps(photos)+";const photo=")
            result=host(root,rows,retrieve)
            self.assertEqual(set(result),{"inline","legacy"})
            self.assertEqual(set(calls),{photo(s)["url"] for s in ("inline","legacy","failed")})
            for a,x in result.items():
                self.assertEqual((root/x["url"].removeprefix(BASE)).read_bytes(),data)
                self.assertEqual(x["source_url"],photo(a)["url"])
            output=p.read_text()
            b=json.loads(re.search(r"const bands=(\[[\s\S]*?\]);",output)[1])
            m=json.loads(re.search(r"const photos=(\{[\s\S]*?\});const photo=",output)[1])
            self.assertEqual(b[0]["photo"]["url"],result["inline"]["url"])
            self.assertEqual(b[0]["photo"]["originalUrl"],photo("inline")["url"])
            self.assertEqual(b[0]["photo"]["credit"],"Fixture")
            self.assertEqual(m["legacy"]["url"],result["legacy"]["url"])
            for row in b[1:5]:self.assertEqual(row["photo"],photo(row["id"]))
            self.assertEqual(json.loads((root/"data/photo-hosting.json").read_text()),result)
            verify(root)
            verify(root,live=True,retrieve=lambda url:(data,"image/jpeg"))
            with self.assertRaises(ValueError):verify(root,live=True,retrieve=lambda url:(b"wrong","image/jpeg"))
if __name__=="__main__":unittest.main()
