import datetime as dt
import unittest
from unittest.mock import Mock, patch
import vivier as v
import webcollector as w

ROW={"url":"https://candidate.example.org/","name":"Candidate","kind":"media","state":"candidate","description":"Description originale","origin":"user"}
FEED=b'<rss><channel><item><title>A new post-punk band</title><link>https://candidate.example.org/a</link></item><item><title>Another dance-punk release</title><link>https://candidate.example.org/b</link></item></channel></rss>'
EMPTY=b'<rss><channel><item><title>Unrelated sports</title><link>https://candidate.example.org/a</link></item></channel></rss>'
def result(leads=(),links=0):
    return {"leads":list(leads),"links_found":links,"attempted":links,"item_errors":[]}

class SourceQualificationTests(unittest.TestCase):
    def setup_client(self,rows=None):
        c=Mock()
        c.rows.return_value=rows if rows is not None else [dict(ROW)]
        c.call.return_value=[dict(ROW)]
        return c

    def test_strong_evidence_approves_and_enables_verified_feed(self):
        c=self.setup_client()
        with patch.object(v,"fetch_feed",return_value=(ROW["url"]+"feed",FEED)),patch.object(w,"collect_catalog",return_value=result()):
            r=v.qualify_sources(c)
        self.assertEqual(r["approved"],1)
        body=c.call.call_args.args[2]
        self.assertEqual(body["state"],"approved")
        self.assertTrue(body["poll_enabled"])
        self.assertFalse(body["web_enabled"])
        self.assertIn("Description originale",body["description"])
        self.assertIn("https://candidate.example.org/a",body["description"])
        self.assertEqual(c.call.call_args.args[3]["state"],"eq.candidate")

    def test_html_only_can_approve(self):
        c=self.setup_client()
        items=[(ROW["url"]+x,{"title":"Post-punk news "+x,"genres":["post-punk"]}) for x in ("a","b")]
        with patch.object(v,"fetch_feed",side_effect=ValueError("no RSS")),patch.object(w,"collect_catalog",return_value=result(items,2)):
            r=v.qualify_sources(c)
        self.assertEqual(r["approved"],1)
        body=c.call.call_args.args[2]
        self.assertFalse(body["poll_enabled"])
        self.assertTrue(body["web_enabled"])

    def test_irrelevant_feed_remains_candidate(self):
        c=self.setup_client()
        with patch.object(v,"fetch_feed",return_value=(ROW["url"]+"feed",EMPTY)),patch.object(w,"collect_catalog",return_value=result()):
            r=v.qualify_sources(c)
        self.assertEqual(r["review"],1)
        body=c.call.call_args.args[2]
        self.assertEqual(body["state"],"candidate")
        self.assertFalse(body["poll_enabled"])
        self.assertFalse(body["web_enabled"])

    def test_duplicate_evidence_not_enough(self):
        c=self.setup_client()
        item=(ROW["url"]+"a",{"title":"A new post-punk band","genres":["post-punk"]})
        feed=FEED.split(b'<item><title>Another')[0]+b'</channel></rss>'
        with patch.object(v,"fetch_feed",return_value=(ROW["url"]+"feed",feed)),patch.object(w,"collect_catalog",return_value=result([item],1)):
            self.assertEqual(v.qualify_sources(c)["review"],1)

    def test_blocked_and_no_rss_no_exclusion(self):
        c=self.setup_client()
        with patch.object(v,"fetch_feed",side_effect=RuntimeError("DNS inaccessible")),patch.object(w,"collect_catalog",side_effect=w.Blocked("robots.txt interdit")):
            r=v.qualify_sources(c)
        self.assertEqual(r["review"],1)
        self.assertEqual(c.call.call_args.args[2]["web_state"],"blocked")

    def test_recent_candidates_and_existing_decisions_not_reprocessed(self):
        c=self.setup_client([{**ROW,"state":"approved"},{**ROW,"state":"excluded"},{**ROW,"last_checked_at":v.now()}])
        with patch.object(v,"fetch_feed") as f,patch.object(w,"collect_catalog") as h:
            self.assertEqual(v.qualify_sources(c)["tested"],0)
        f.assert_not_called(); h.assert_not_called(); c.call.assert_not_called()

    def test_concurrent_review_not_overwritten(self):
        c=self.setup_client(); c.call.return_value=[]
        with patch.object(v,"fetch_feed",return_value=(ROW["url"]+"feed",FEED)),patch.object(w,"collect_catalog",return_value=result()):
            r=v.qualify_sources(c)
        self.assertEqual(r["results"][0]["status"],"concurrent-change")

    def test_probe_uses_corrected_web_url_and_priority(self):
        c=self.setup_client([{**ROW,"state":"approved","feed_state":"unknown","web_enabled":True,"poll_enabled":False,"origin":"research","url":"https://aaa.example.org/"},
                             {**ROW,"state":"approved","feed_state":"unknown","web_enabled":True,"poll_enabled":False,"web_url":"https://candidate.example.org/corrected"}])
        with patch.object(v,"fetch_feed",return_value=(ROW["url"]+"feed",FEED)) as f:
            v.probe_sources(c,1,fresh_only=True)
        f.assert_called_once_with("https://candidate.example.org/corrected")

    def test_maintenance_failure_does_not_prevent_other_operation(self):
        with patch.object(v,"qualify_sources",side_effect=RuntimeError("offline")),patch.object(v,"probe_sources",return_value={"tested":1}):
            r=v.maintain_sources(Mock())
        self.assertEqual(r["qualification"]["error"],"offline")
        self.assertEqual(r["rss_probe"]["tested"],1)

if __name__=="__main__": unittest.main()
