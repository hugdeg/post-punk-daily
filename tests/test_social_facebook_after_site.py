import os
import sys
import unittest
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts/social"))
from facebook_after_site import recover_pending, displayed_photo, actual_photo, candidates, approved_photo, dispatch, check_live, PAGE, github_id_token, GitHubLedger, OIDC_AUDIENCE, push_explicit_artist, replace_barrio, REPLACE_OLD, REPLACE_ARTIST, REPLACE_SHA

A={"id":"example","name":"Example","date":"2026-12-27","text":"Discovery","url":"https://post-punk-daily.deghorain.com/artistes/example/","whatsapp":"share"}
INFO={"kind":"photo","url":"https://example.org/photo.jpg"}
RIGHT={"artist":"example","status":"authorized","credit":"Artist promo","facebook":{"url":INFO["url"],"permission_evidence":"Explicit social use permission (test fixture)"}}
class Ledger:
    def __init__(self,state="pending"): self.calls=[]; self.state=state
    def call(self,action,**kw):
        self.calls.append((action,kw))
        if action=="prepare": return {"state":self.state}
        if action=="claim_site": return {"state":"sending","claim":"test"}
        if action=="finish": return {"state":kw["state"]}
        raise AssertionError(action)

class Tests(unittest.TestCase):
    @patch.dict(os.environ,{"ACTIONS_ID_TOKEN_REQUEST_URL":"https://pipelines.actions.githubusercontent.com/idtoken?api-version=2.0","ACTIONS_ID_TOKEN_REQUEST_TOKEN":"synthetic"})
    def test_oidc_token_and_ledger_scope(self):
        token="a"*100+".b.c"
        with patch("facebook_after_site.request",return_value={"value":token}) as request:
            self.assertEqual(github_id_token(),token)
            self.assertIn("audience=urn%3Appd%3Afacebook%3Aledger%3Av1",request.call_args.args[0])
            self.assertEqual(request.call_args.kwargs["token"],"synthetic")
        with patch("facebook_after_site.github_id_token",return_value=token),patch("facebook_after_site.request",return_value={"ok":True}) as request:
            self.assertEqual(GitHubLedger().call("probe"),{"ok":True})
            self.assertEqual(request.call_args.kwargs["extra"],{"X-PPD-OIDC":token})
        with patch.dict(os.environ,{"ACTIONS_ID_TOKEN_REQUEST_URL":"https://example.invalid/idtoken"}),patch("facebook_after_site.request") as request:
            with self.assertRaises(ValueError): github_id_token()
            request.assert_not_called()

    def test_read_only_recovery_retries_transient_errors_never_writes(self):
        from publish import Transport
        for action in ("probe", "pending_site"):
            with patch("facebook_after_site.github_id_token",return_value="test"),patch("facebook_after_site.request",side_effect=[Transport(503),Transport(),{"artists":[]}]) as request,patch("facebook_after_site.time.sleep") as sleep:
                self.assertEqual(GitHubLedger().call(action),{"artists":[]})
                self.assertEqual(request.call_count,3)
                self.assertEqual(sleep.call_count,2)
        for action in ("prepare", "claim_site", "finish", "pending_site"):
            status=403 if action=="pending_site" else 503
            with patch("facebook_after_site.github_id_token",return_value="test"),patch("facebook_after_site.request",side_effect=Transport(status)) as request,patch("facebook_after_site.time.sleep") as sleep:
                with self.assertRaises(Transport): GitHubLedger().call(action)
                self.assertEqual(request.call_count,1)
                sleep.assert_not_called()
        with patch("facebook_after_site.github_id_token",return_value="test"),patch("facebook_after_site.request",side_effect=Transport(503)) as request,patch("facebook_after_site.time.sleep"):
            with self.assertRaises(Transport): GitHubLedger().call("pending_site")
            self.assertEqual(request.call_count,3)

    def test_explicit_recovery_after_day_boundary(self):
        message="Approve rights\n\nPPD-Facebook-Artist: example\n"
        self.assertEqual(push_explicit_artist(message),"example")
        self.assertEqual(push_explicit_artist("Ordinary fix"),"")
        self.assertEqual(candidates([A],"push",{"example"},"example","2026-12-29"),[A])
        self.assertEqual(candidates([A],"schedule",set(),"example","2026-12-29"),[])
        with self.assertRaises(ValueError): push_explicit_artist(message+"PPD-Facebook-Artist: other")
        with self.assertRaises(ValueError): push_explicit_artist("PPD-Facebook-Artist: ../other")
        with self.assertRaises(ValueError): candidates([A,dict(A,id="other")],"push",{"example"},"example","2026-12-29")

    def test_select(self):
        for event,old,explicit in [("schedule",set(),""),("workflow_dispatch",set(),"")]:
            self.assertEqual(candidates([A],event,old,explicit,"2026-12-27"),[])
        self.assertEqual(candidates([A],"push",set(),"","2026-12-27"),[A])
        self.assertEqual(candidates([A],"workflow_dispatch",set(),"example","2026-12-27"),[A])
        self.assertEqual(candidates([dict(A,date="2026-12-25")],"push",set(),"","2026-12-27"),[])
        self.assertEqual(candidates([A],"push",set(),"","2026-12-26"),[])
        with self.assertRaises(ValueError): candidates([A,dict(A,id="other")],"push",set(),"","2026-12-27")

    def test_repair_push_same_day_only(self):
        old = dict(A,id="older",date="2026-12-26")
        self.assertEqual(candidates([old,A],"push",{"older","example"},"","2026-12-27"),[A])
        self.assertEqual(candidates([old,A],"push",{"older","example"},"","2026-12-28"),[])
        self.assertEqual(candidates([old,A],"schedule",set(),"","2026-12-27"),[])
        with self.assertRaises(ValueError):
            candidates([A,dict(A,id="other")],"push",{"example","other"},"","2026-12-27")
        # A same-day repair cannot resend an artist whose ledger is terminal.
        for state in ("published","sending","uncertain","blocked"):
            ledger=Ledger(state)
            self.assertEqual(dispatch(A,None,INFO,ledger),state)
            self.assertEqual([x[0] for x in ledger.calls],["prepare"])

    def test_facebook_uses_actual_site_photo_not_whatsapp_card(self):
        import json, io
        from PIL import Image
        photo={"url":INFO["url"],"source":"https://example.org/press","credit":"Original photographer"}
        bands=json.dumps([dict(A,photo=photo)])
        html='<link rel="canonical" href="'+A["url"]+'"><meta property="og:image" content="https://post-punk-daily.deghorain.com/data/social/example.jpg"><article id="example"><img class="artist-photo" src="'+photo["url"]+'"><a class="photo-credit" href="'+photo["source"]+'">Original photographer</a></article><script>const bands='+bands+';const photos={};const photo=1;</script>'
        pending={"artist":"example","status":"pending_editor_approved",**photo,"permission_evidence":None}
        self.assertEqual(displayed_photo(A,html),(photo,photo["url"]))
        with self.assertRaises(ValueError): displayed_photo(A,html.replace('class="artist-photo"','class="other"'))
        with self.assertRaises(ValueError): displayed_photo(A,html.replace('src="'+photo["url"]+'"','src="https://other.example/replacement.jpg"'))
        buf=io.BytesIO()
        Image.effect_noise((1000,1000),100).convert("RGB").save(buf,format="JPEG",quality=95)
        self.assertGreater(len(buf.getvalue()),300000)
        with patch("facebook_after_site.public_asset",side_effect=[(html.encode(),"text/html"),(buf.getvalue(),"image/jpeg")]):
            selected,info=actual_photo(A,[pending])
        self.assertEqual(selected["image"],photo["url"])
        self.assertGreater(info["bytes"],300000)
        with patch("facebook_after_site.public_asset",side_effect=[(html.encode(),"text/html"),(buf.getvalue(),"image/jpeg")]):
            self.assertIsNone(actual_photo(A,[dict(pending,credit="Different photographer")])[0])

    @patch.dict(os.environ,{"PPD_FB_PAGE_ID":PAGE,"PPD_FB_TOKEN":"test"})
    def test_pending_base_caption_is_reused_after_photo_verified(self):
        from publish import Transport
        class OldLedger(Ledger):
            def call(self,action,**kw):
                if action=="prepare" and kw["message"]!=A["text"]:
                    raise Transport(409)
                return super().call(action,**kw)
        photo=approved_photo(A,[RIGHT],INFO)
        self.assertEqual(dispatch(A,photo,INFO,OldLedger(),lambda *_:None,lambda *_:dict(state="published",code="confirmed_fb_photo",remote_id="123")),"published")

    @patch.dict(os.environ,{"PPD_FB_PAGE_ID":PAGE,"PPD_FB_TOKEN":"test"})
    def test_recovery_only_uses_list_and_does_not_block_other_items(self):
        class RecoveryLedger(Ledger):
            def call(self,action,**kw):
                if action=="probe": return {"ok":True,"credential":"github-oidc"}
                if action=="pending_site": return {"artists":["example","second"]}
                return super().call(action,**kw)
        second=dict(A,id="second",url=A["url"].replace("example","second"))
        ledger=RecoveryLedger()
        with patch("facebook_after_site.GitHubLedger",return_value=ledger),patch("facebook_after_site.catalog",return_value=[A,second]),patch("facebook_after_site.request",return_value=[A,second]),patch("facebook_after_site.read_graph",return_value={"id":PAGE}),patch("facebook_after_site.Path.read_text",return_value="[]"),patch("facebook_after_site.actual_photo",side_effect=[TimeoutError(),(dict(second,image=INFO["url"]),INFO)]),patch("facebook_after_site.dispatch",side_effect=["pending","published"]) as dispatch_mock:
            self.assertEqual(recover_pending(),1)
            self.assertEqual(dispatch_mock.call_count,2)

    def test_live(self):
        check_live(A,[dict(A,whatsapp="other")])
        with self.assertRaises(ValueError): check_live(A,[dict(A,text="changed")])

    def test_rights(self):
        self.assertIsNone(approved_photo(A,[],INFO))
        self.assertIsNone(approved_photo(A,[RIGHT],dict(INFO,kind="card")))
        self.assertIsNone(approved_photo(A,[RIGHT],dict(INFO,url="https://example.org/other.jpg")))
        self.assertIsNone(approved_photo(A,[dict(RIGHT,status="pending_editor_approved")],INFO))
        self.assertEqual(approved_photo(A,[RIGHT],INFO)["image"],INFO["url"])

    @patch.dict(os.environ,{"PPD_FB_PAGE_ID":PAGE,"PPD_FB_TOKEN":"test"})
    def test_pending_photo_publishes_actual_credited_image(self):
        pending={"artist":"example","status":"pending_editor_approved","url":INFO["url"],
                 "source":"https://example.org/press","credit":"Original photographer","permission_evidence":None}
        photo=approved_photo(A,[pending],INFO)
        self.assertEqual(photo["image"],INFO["url"])
        self.assertTrue(photo["text"].endswith("Photo : Original photographer"))
        ledger=Ledger(); sent=[]
        self.assertEqual(dispatch(A,photo,INFO,ledger,lambda *_:None,lambda a,t:sent.append(a) or dict(state="published",code="confirmed_fb_photo",remote_id="123")),"published")
        self.assertEqual(sent,[photo])
        self.assertEqual([x[0] for x in ledger.calls],["prepare","claim_site","finish"])
        self.assertIsNone(pending["permission_evidence"])
        self.assertIsNotNone(approved_photo(A,[dict(pending,status="authorized",permission_evidence="Site permission")],INFO))
        self.assertIsNone(approved_photo(A,[dict(pending,facebook={"status":"refused"})],INFO))
        for bad in [dict(pending,status="refused"),dict(pending,credit=""),dict(pending,source=""),dict(pending,url="https://elsewhere.org/other.jpg"),dict(pending,url="https://post-punk-daily.deghorain.com/data/social/example.jpg")]:
            self.assertIsNone(approved_photo(A,[bad],INFO))
        self.assertIsNone(approved_photo(A,[pending],dict(INFO,kind="card")))
        local=dict(pending,url="https://post-punk-daily.deghorain.com/data/artist-photos/example.jpg")
        self.assertIsNone(approved_photo(A,[local],dict(INFO,url=local["url"])))
        self.assertIsNone(approved_photo(A,[pending,pending],INFO))

    def test_hosted_copy_requires_same_explicit_social_permission(self):
        digest="a"*64
        hosted=dict(INFO,url="https://post-punk-daily.deghorain.com/data/artist-photos/example-"+digest[:16]+".jpg",source_url=INFO["url"],sha256=digest)
        right=dict(RIGHT,url=INFO["url"])
        self.assertEqual(approved_photo(A,[right],hosted)["image"],hosted["url"])
        self.assertIsNone(approved_photo(A,[dict(right,facebook={})],hosted))
        self.assertIsNone(approved_photo(A,[dict(right,url="https://wrong.example/photo.jpg")],hosted))
        self.assertIsNone(approved_photo(A,[right],dict(hosted,sha256="b"*64)))

    @patch.dict(os.environ,{"PPD_FB_PAGE_ID":PAGE,"PPD_FB_TOKEN":"test"})
    def test_link_without_photo(self):
        ledger=Ledger()
        def forbidden(*args): raise AssertionError("Unexpected photo call")
        sent=[]
        self.assertEqual(dispatch(A,None,INFO,ledger,forbidden,forbidden,lambda a,t: sent.append(a) or dict(state="published",code="confirmed_fb_link",remote_id="123")),"pending")
        self.assertEqual(sent,[])
        self.assertEqual([x[0] for x in ledger.calls],["prepare"])

    @patch.dict(os.environ,{"PPD_FB_PAGE_ID":PAGE,"PPD_FB_TOKEN":"test"})
    def test_unavailable_asset_never_falls_back_to_link(self):
        photo=approved_photo(A,[RIGHT],INFO)
        def unavailable(*_): raise TimeoutError("synthetic")
        def forbidden(*_): raise AssertionError("Unexpected photo upload")
        self.assertEqual(dispatch(A,photo,INFO,Ledger(),unavailable,forbidden,forbidden),"blocked")

    @patch.dict(os.environ,{"PPD_FB_PAGE_ID":PAGE,"PPD_FB_TOKEN":"test"})
    def test_no_refusal_can_fallback(self):
        photo=approved_photo(A,[RIGHT],INFO)
        for state,code,wanted in [("blocked","provider_blocked",False),("uncertain","sent_not_readback_verified",False),("blocked","all_page_posts_reads_failed",False)]:
            calls=[]
            result=dispatch(A,photo,INFO,Ledger(),lambda *_:None,lambda *_:dict(state=state,code=code),lambda *_:calls.append("link") or dict(state="published",code="confirmed_fb_link",remote_id="123"))
            self.assertEqual(bool(calls),wanted)
            self.assertEqual(result,"published" if wanted else state)

    def test_no_replay(self):
        for state in ("published","sending","uncertain","blocked"):
            ledger=Ledger(state)
            self.assertEqual(dispatch(A,None,INFO,ledger),state)
            self.assertEqual(len(ledger.calls),1)

    @patch.dict(os.environ,{"PPD_FB_PAGE_ID":PAGE,"PPD_FB_TOKEN":"test"})
    def test_send(self):
        photo=approved_photo(A,[RIGHT],INFO)
        for outcome in [dict(state="published",code="confirmed_fb_photo",remote_id="123"),dict(state="uncertain",code="published_photo_not_verified",remote_id="123")]:
            ledger=Ledger(); sent=[]
            self.assertEqual(dispatch(A,photo,INFO,ledger,lambda *x: None,lambda a,t: sent.append(a) or outcome),outcome["state"])
            self.assertEqual(sent,[photo])
            self.assertEqual([x[0] for x in ledger.calls],["prepare","claim_site","finish"])
            self.assertEqual(ledger.calls[-1][1]["remote_id"],"123" if outcome["state"]=="published" else None)


    @patch.dict(os.environ,{"GITHUB_EVENT_NAME":"push","GITHUB_RUN_ATTEMPT":"1","PPD_META_VERSION":"v24.0"})
    def test_replace_verifies_new_before_delete(self):
        a=dict(A,id=REPLACE_ARTIST,date="2026-12-29")
        photo=dict(a,image=INFO["url"])
        old={"id":REPLACE_OLD,"message":a["url"]}
        new={"id":"123_456","message":a["url"],"attachments":{"data":[{"type":"photo","media":{"image":{"src":"https://example.org/photo.jpg"}}}]}}
        sequence=[]
        def read(path,token):
            if path.startswith(REPLACE_OLD):return old
            if path.startswith("123_456"):
                sequence.append("verified")
                return new
            return {"data":[new] if "deleted" in sequence else [old]}
        from unittest.mock import MagicMock
        response=MagicMock()
        response.__enter__.return_value.read.return_value=b'{"success":true}'
        def delete(*args,**kwargs):
            self.assertIn("verified",sequence)
            sequence.append("deleted")
            return response
        with patch("facebook_after_site.website_photo_url",return_value=INFO["url"]),patch("facebook_after_site.verify_asset"),patch("facebook_after_site.read_graph",side_effect=read),patch("facebook_after_site.publish_facebook",return_value="123_456") as send,patch("facebook_after_site.OPENER.open",side_effect=delete):
            self.assertEqual(replace_barrio(a,photo,dict(INFO,sha256=REPLACE_SHA),"test"),0)
            send.assert_called_once_with(photo)
        self.assertEqual(sequence,["verified","deleted"])

if __name__=="__main__": unittest.main()
