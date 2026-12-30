import os
import sys
import unittest
from unittest.mock import Mock
sys.path.insert(0,os.path.join(os.path.dirname(__file__),'..','scripts'))
import publication_worker as w

ID="synthetic-city"
SHA="a"*40
B={"id":ID,"name":"Synthetic"}
BASE={"state":"prepared","artist_id":ID,"lease":"fixture","payload":{"artist":B},"commit_sha":None}

class Worker(unittest.TestCase):
    def run_fixture(self,job=BASE,bands=None,live=True,active=False,conflict=False):
        calls=[]
        def git(*args):
            calls.append(args)
            if args[:2]==("git","status"):return ""
            if args[:2]==("git","rev-parse"):return SHA
            if args[:2]==("git","ls-remote"):return SHA+"\trefs/heads/main"
            if args[:3]==("gh","run","list"):return '[{"status":"in_progress"}]' if active else '[]'
            return ""
        finish=Mock(side_effect=lambda *a,**kw:{"state":kw["state"],"code":kw["code"]})
        result=w.run_job(job,finish=finish,git=git,check=lambda *_:live,get_catalogue=lambda:bands if bands is not None else [B])
        return result,calls,finish
    def test_live_existing_no_push_or_dispatch(self):
        r,c,f=self.run_fixture()
        self.assertEqual(r,{"state":"verified","code":"canonical_page_verified"})
        self.assertFalse(any(x[:2] in (("git","push"),("gh","workflow")) for x in c))
    def test_commit_exists_but_site_not_live(self):
        r,c,f=self.run_fixture(live=False)
        self.assertEqual(r,{"state":"committed","code":"pages_dispatched"})
        self.assertEqual(sum(x[:3]==("gh","workflow","run") for x in c),1)
    def test_active_deploy_no_duplicate(self):
        r,c,f=self.run_fixture(live=False,active=True)
        self.assertEqual(r["code"],"pages_already_active")
        self.assertFalse(any(x[:2]==("gh","workflow") for x in c))
    def test_conflicting_existing_data_blocked(self):
        r,c,f=self.run_fixture(bands=[{**B,"name":"Different"}])
        self.assertEqual(r["state"],"blocked")
        self.assertEqual(r["code"],"payload_conflict")
    def test_committed_missing_blocks_no_reimport(self):
        r,c,f=self.run_fixture(job={**BASE,"state":"committed","commit_sha":SHA},bands=[])
        self.assertEqual(r["code"],"committed_artist_missing")
    def test_second_discovery_same_day_never_push(self):
        job={**BASE,"payload":{"artist":{**B,"date":"2026-12-30"}}}
        r,c,f=self.run_fixture(job=job,bands=[{"id":"other","date":"2026-12-30"}])
        self.assertEqual(r["code"],"date_conflict")
        self.assertFalse(any(x[0]=="node" or x[:2]==("git","push") for x in c))
    def test_invalid_identity_never_finish(self):
        f=Mock()
        with self.assertRaises(ValueError):w.run_job({**BASE,"artist_id":"../bad"},finish=f)
        f.assert_not_called()
    def test_import_only_three_files(self):
        calls=[];found=[False]
        def git(*args):
            calls.append(args)
            if args[:2]==("git","status"):return ""
            if args[:2]==("git","diff"):return "\n".join(sorted(w.EDITORIAL))
            if args[:2]==("git","push"):found[0]=True
            if args[:2]==("git","rev-parse"):return SHA
            return ""
        f=Mock(side_effect=lambda *a,**kw:kw)
        r=w.run_job(BASE,finish=f,git=git,check=lambda *_:True,get_catalogue=lambda:[B] if found[0] else [])
        self.assertEqual(r["state"],"verified")
        self.assertEqual(sum(x[:2]==("git","push") for x in calls),1)
        self.assertEqual(sum(x[:1]==("node",) for x in calls),1)
if __name__=="__main__":unittest.main()
