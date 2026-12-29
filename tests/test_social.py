import os
import json
import tempfile
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts/social"))
import catalog
import publish

class LedgerMock:
    def __init__(self):
        self.rows={}
    def call(self,action,**kw):
        key=kw["artist_id"],kw["network"]
        if action=="prepare":
            return self.rows.setdefault(key,{"state":"manual" if key[1]=="whatsapp" else "pending"}).copy()
        row=self.rows[key]
        if action=="claim":
            if row["state"] not in ("pending","retry"):return {"state":row["state"]}
            row.update(state="sending",claim="mock")
            return row.copy()
        if action=="finish":
            assert row["claim"]==kw["claim"]
            row.update(state=kw["state"],remote_id=kw["remote_id"])
            return row.copy()
        raise AssertionError(action)

class SocialTests(unittest.TestCase):
    def setUp(self):
        self.a=catalog.catalog()[-1];self.l=LedgerMock()
    def test_only_discoveries_and_unique(self):
        rows=catalog.catalog()
        self.assertEqual(len(rows),len({x["id"] for x in rows}))
        self.assertTrue(all("/artistes/" in x["url"] and x["image"].endswith(".jpg") for x in rows))
        self.assertFalse(any("suggestedBy" in x for x in rows))
    def test_public_suggestion_credit_and_invalid_nickname(self):
        # Only the approved nickname in the already public artist entry is used.
        a={"id":"synthetic-credit","name":"Synthetic","date":"2026-12-19","city":"Rennes","country":"France","genres":["Post-punk"],"desc":"A synthetic discovery.","suggestedBy":"Punk Fan"}
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"index.html"
            p.write_text("const bands="+json.dumps([a])+";",encoding="utf-8")
            result=catalog.catalog(p)[0]
            self.assertIn("Proposé par : Punk Fan",result["whatsapp"])
            self.assertIn("Proposé par : Punk Fan",result["text"])
            self.assertNotIn("suggestedBy",result)
            a["suggestedBy"]="<script>"
            p.write_text("const bands="+json.dumps([a])+";",encoding="utf-8")
            with self.assertRaises(ValueError):catalog.catalog(p)
    def test_no_backfill_no_future_and_matching_deploy(self):
        self.assertEqual(publish.eligible([self.a],[self.a],"9999-01-01","9999-01-02"),[])
        self.assertEqual(publish.eligible([self.a],[self.a],"2000-01-01","2000-01-02"),[])
        self.assertEqual(publish.eligible([self.a],[],self.a["date"],self.a["date"]),[])
        self.assertEqual(publish.eligible([self.a],[dict(self.a,text="different")],self.a["date"],self.a["date"]),[])
        self.assertEqual(publish.eligible([self.a],[self.a],self.a["date"],self.a["date"]),[self.a])
    def test_duplicate_prevented(self):
        count=[]
        adapters={"facebook":lambda a:count.append(a) or "123"}
        self.assertEqual(publish.run_one(self.a,"facebook",self.l,adapters),"published")
        self.assertEqual(publish.run_one(self.a,"facebook",self.l,adapters),"published")
        self.assertEqual(len(count),1)
    def test_uncertain_never_retry(self):
        count=[]
        def unsure(a):
            count.append(a);raise publish.Outcome("uncertain","publish_not_confirmed")
        for _ in range(2):
            self.assertEqual(publish.run_one(self.a,"facebook",self.l,{"facebook":unsure}),"uncertain")
        self.assertEqual(len(count),1)
    def test_crash_after_claim_never_replay(self):
        self.l.call("prepare",artist_id=self.a["id"],network="facebook")
        self.l.call("claim",artist_id=self.a["id"],network="facebook")
        self.assertEqual(publish.run_one(self.a,"facebook",self.l,{}),"sending")
    def test_retry_explicit_safe_failure(self):
        def retry(a):raise publish.Outcome("retry","rate_limited")
        self.assertEqual(publish.run_one(self.a,"facebook",self.l,{"facebook":retry}),"retry")
        self.assertEqual(publish.run_one(self.a,"facebook",self.l,{"facebook":lambda a:"123"}),"published")
    def test_whatsapp_manual_only(self):
        self.assertEqual(publish.run_one(self.a,"whatsapp",self.l,{}),"manual")
    def test_whatsapp_gate_and_no_duplicate(self):
        calls=[]
        adapters={"facebook":lambda a:calls.append(a) or "123"}
        self.assertEqual(publish.run_cycle(self.a,{"facebook"},self.l,adapters),["manual"])
        self.assertEqual(calls,[])
        self.l.rows[(self.a["id"],"whatsapp")]["state"]="published"
        self.assertEqual(publish.run_cycle(self.a,{"facebook"},self.l,adapters),["published"])
        self.assertEqual(publish.run_cycle(self.a,{"facebook"},self.l,adapters),["published"])
        self.assertEqual(len(calls),1)
    def test_simulation_no_http(self):
        with patch.object(sys,"argv",["publish.py"]),patch.object(publish,"request",side_effect=AssertionError):
            self.assertEqual(publish.main(),0)
    def test_live_requires_opt_in(self):
        with patch.object(sys,"argv",["publish.py","--live"]),patch.dict(os.environ,{"PPD_SOCIAL_LIVE":"false"}),patch.object(publish,"request",side_effect=AssertionError):
            with self.assertRaises(ValueError):publish.main()
    @patch.dict(os.environ,{"PPD_META_VERSION":"v24.0"})
    def test_ambiguous_network(self):
        with patch.object(publish,"request",side_effect=publish.Transport()):
            with self.assertRaises(publish.Outcome) as err:publish.graph("1/photos","mock",{},True)
            self.assertEqual(err.exception.state,"uncertain")
            with self.assertRaises(publish.Outcome) as err:publish.graph("1/media","mock",{})
            self.assertEqual(err.exception.state,"retry")
    @patch.dict(os.environ,{"PPD_META_VERSION":"v24.0","PPD_IG_USER_ID":"1","PPD_IG_TOKEN":"mock"})
    def test_ig_two_steps_with_poll(self):
        with patch.object(publish,"graph",side_effect=[{"id":"12"},{"status_code":"FINISHED"},{"id":"34"}]) as g:
            self.assertEqual(publish.publish_instagram(self.a),"34")
            self.assertEqual(g.call_args_list[-1].args[0],"1/media_publish")
            self.assertEqual(g.call_args_list[-1].args[2],{"creation_id":"12"})
            self.assertTrue(g.call_args_list[-1].args[3])
    @patch.dict(os.environ,{"PPD_META_VERSION":"v24.0","PPD_FB_PAGE_ID":"1","PPD_FB_TOKEN":"mock"})
    def test_fb_photo_post_id(self):
        with patch.object(publish,"graph",return_value={"id":"12","post_id":"1_12"}) as g:
            with self.assertRaises(publish.Outcome): publish.publish_facebook(self.a)
            g.assert_not_called()
            photo=dict(self.a,image="https://example.org/verified-photo.jpg")
            self.assertEqual(publish.publish_facebook(photo),"1_12")
            self.assertEqual(g.call_args.args[2]["url"],photo["image"])
            self.assertTrue(g.call_args.args[3])
    def test_no_remote_identifier_ambiguous(self):
        with self.assertRaises(publish.Outcome) as err:publish.object_id({},True)
        self.assertEqual(err.exception.state,"uncertain")

if __name__=="__main__":unittest.main()
