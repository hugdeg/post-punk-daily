import datetime as dt
import sqlite3
import tempfile
import os
from pathlib import Path
import unittest
from unittest.mock import Mock, patch
import vivier as v
import webcollector as w

class VivierTest(unittest.TestCase):
    def setUp(self):
        self.conn=sqlite3.connect(":memory:")
        self.conn.execute("create table ppd_outbox_v3(url text primary key,payload text not null,revision integer not null)")
        self.xml=b'<rss><channel><item><title>A new post-punk band</title><link>https://example.org/a?utm_source=x</link></item><item><title>Hardcore post-punk</title><link>https://example.org/b</link></item><item><title>Post-punk</title><link>https://post-punk.com/c</link></item></channel></rss>'
        self.lead=list(v.parse_feed(self.xml,"https://example.org/feed"))[0]

    def test_feed_and_canonical(self):
        self.assertEqual(len(list(v.parse_feed(self.xml,"https://example.org/feed"))),1)
        self.assertEqual(self.lead["url"],"https://example.org/a")
        with self.assertRaises(ValueError): v.canonical("https://www.post-punk.com/a")
    def test_outbox_retry_and_dedup(self):
        v.enqueue(self.conn,self.lead)
        v.enqueue(self.conn,{**self.lead,"sources":["https://other.example/feed"]})
        client=Mock(); client.call.side_effect=RuntimeError("offline")
        with self.assertRaises(RuntimeError): v.sync(self.conn,client)
        self.assertEqual(self.conn.execute("select count(*) from ppd_outbox_v3").fetchone()[0],1)
        client.call.side_effect=None; client.call.return_value=1
        self.assertEqual(v.sync(self.conn,client),1)
        payload=client.call.call_args.args[2]["p_leads"][0]
        self.assertEqual(len(payload["sources"]),2)
        self.assertNotIn("editorial_status",payload)
        self.assertEqual(v.sync(self.conn,client),0)
    def test_incomplete_ack(self):
        v.enqueue(self.conn,self.lead)
        client=Mock(); client.call.return_value=0
        with self.assertRaises(RuntimeError): v.sync(self.conn,client)
        self.assertEqual(self.conn.execute("select count(*) from ppd_outbox_v3").fetchone()[0],1)
    def test_activity(self):
        base=dict(editorial_status="ready",artist_key="sample-band",artist_name="Sample Band",activity_evidence="https://example.org/proof",activity_checked_at="2026-12-28T00:00:00Z")
        active={**base,"activity_status":"active","activity_kind":"new-release","activity_date":"2026-12-01"}
        date=dt.date(2026,12,28)
        self.assertTrue(v.eligible(active,date))
        self.assertFalse(v.eligible({**active,"activity_date":"2025-01-01"},date))
        self.assertFalse(v.eligible({**active,"activity_status":"unknown"},date))
        self.assertFalse(v.eligible({**active,"activity_evidence":None},date))
        self.assertTrue(v.eligible({**base,"activity_status":"inactive","activity_kind":"disbanded"},date))
        self.assertFalse(v.eligible({**base,"activity_status":"inactive","activity_kind":"new-release"},date))
    def test_thresholds(self):
        groups={"active":dict.fromkeys(range(12)),"inactive":dict.fromkeys(range(2))}
        self.assertEqual(v.status(groups)["ready"],14)
        self.assertFalse(v.status(groups)["alert"])
        self.assertTrue(v.status({"active":dict.fromkeys(range(6)),"inactive":{"x":None}})["alert"])
        self.assertTrue(v.status({"active":dict.fromkeys(range(12)),"inactive":{}})["alert"])
    def test_priority_and_weekday(self):
        c=Mock()
        c.call.return_value=[{"id":"suggestion","artist_name":"Example"}]
        self.assertEqual(v.next_candidate(c,dt.date(2026,12,28))["source"],"community")
        c.call.return_value=[]
        c.rows.side_effect=[[],[]]
        self.assertEqual(v.next_candidate(c,dt.date(2026,12,27))["required_activity"],"inactive")
        c.rows.side_effect=[[],[]]
        self.assertEqual(v.next_candidate(c,dt.date(2026,12,28))["required_activity"],"active")

class ConfigTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"vivier.ini"
        self.path.write_text("[supabase]\nurl = https://exampleProject.supabase.co\nsecret_key = sb_secret_test_only\n[sqlite]\npath = ~/test.sqlite3\n".replace("exampleProject","exampleproject"))
        self.path.chmod(0o600)
    def test_file_loaded(self):
        with patch.dict(os.environ,{},clear=True):
            cfg=v.load_config(self.path)
            self.assertEqual(v.Client(cfg).key,"sb_secret_test_only")
            self.assertEqual(v.Client(cfg).base,"https://exampleproject.supabase.co")
            self.assertEqual(v.resolve_db(None,cfg),"~/test.sqlite3")
    def test_permissions(self):
        self.path.chmod(0o644)
        with self.assertRaisesRegex(RuntimeError,"chmod 600"):
            v.load_config(self.path)
    def test_overrides(self):
        with patch.dict(os.environ,{"SUPABASE_SECRET_KEY":"sb_secret_env_test","PPD_VIVIER_DB":"/environment/db"},clear=True):
            cfg=v.load_config(self.path)
            self.assertEqual(v.Client(cfg).key,"sb_secret_env_test")
            self.assertEqual(v.resolve_db(None,cfg),"/environment/db")
            self.assertEqual(v.resolve_db("/cli/db",cfg),"/cli/db")
    def test_missing_explicit_file(self):
        with self.assertRaisesRegex(RuntimeError,"introuvable"):
            v.load_config(self.path.parent/"missing.ini")
    def test_placeholder(self):
        with patch.dict(os.environ,{},clear=True):
            with self.assertRaisesRegex(RuntimeError,"Renseigner"):
                v.Client({"secret_key":"A_REMPLACER"})
    def test_invalid_ini_does_not_expose_secret(self):
        self.path.write_text("sb_secret_test_only\n")
        with self.assertRaises(RuntimeError) as error:
            v.load_config(self.path)
        self.assertNotIn("sb_secret_test_only",str(error.exception))
    def test_default_reads_env_only_if_config_absent(self):
        with patch.dict(os.environ,{"SUPABASE_SECRET_KEY":"sb_secret_env_test"},clear=True), patch.object(v,"DEFAULT_CONFIG",str(self.path.parent/"missing.ini")):
            self.assertEqual(v.Client(v.load_config()).key,"sb_secret_env_test")


class SourcesTest(unittest.TestCase):
    def test_extract_candidates_from_article_only(self):
        raw=b'''<html><nav><a href="https://bad.example/">Fake Records</a></nav>
        <main><article><a href="https://new-label.org/">New Label Records</a>
        <a href="https://new-label.org/?utm_source=abc">New Label Records</a>
        <a href="https://known.example/review">Known Magazine</a>
        <a href="https://post-punk.com/">Forbidden Magazine</a>
        <a href="https://youtube.com/watch?v=abc">Video Records</a>
        <a href="https://excluded.example/other">Old Records</a>
        <a href="https://example.org/">Unrelated link</a></article></main></html>'''
        catalog=[{"url":"https://known.example/","name":"Known Magazine","kind":"media","state":"approved"},
                 {"url":"https://excluded.example/","name":"Old Records","kind":"label","state":"excluded"}]
        result=v.source_candidates(raw,"https://news.example/article",catalog)
        self.assertEqual(set(result),{"https://new-label.org/","https://known.example/"})
        self.assertEqual(result["https://new-label.org/"],("New Label Records","label",False))
        self.assertTrue(result["https://known.example/"][2])
    def test_register_does_not_override_source_state(self):
        client=Mock(); client.call.return_value=[{"url":"https://news.example/lead"}]
        v.register_source(client,"https://example.org/","Example Records","label","manual",
                          "https://news.example/lead","test-band","https://news.example/lead","label")
        calls=client.call.call_args_list
        self.assertEqual(calls[1].args[2]["state"],"candidate")
        self.assertEqual(calls[1].kwargs["prefer"],"resolution=ignore-duplicates,return=minimal")
        self.assertEqual(calls[2].args[2]["entity_type"],"lead")
        self.assertEqual(calls[3].args[2]["entity_type"],"artist")
    def test_probe_approved_only_and_detailed_errors(self):
        client=Mock()
        client.rows.return_value=[
            {"url":"https://one.example/","name":"One","kind":"label","state":"approved","feed_state":"unknown"},
            {"url":"https://two.example/","name":"Two","kind":"media","state":"candidate","feed_state":"unknown"},
            {"url":"https://three.example/","name":"Three","kind":"media","state":"approved","feed_state":"unknown"}]
        from urllib.error import HTTPError
        with patch.object(v,"fetch_feed",side_effect=[("https://one.example/feed/",b"ok"),HTTPError("https://three.example/",403,"forbidden",{},None)]):
            result=v.probe_sources(client,15)
        self.assertEqual(result["tested"],2)
        self.assertEqual(result["results"][1]["error"],"HTTP 403")
        self.assertEqual(client.call.call_args_list[0].args[2]["feed_state"],"working")
        self.assertTrue(client.call.call_args_list[0].args[2]["poll_enabled"])
        self.assertEqual(client.call.call_args_list[1].args[2]["feed_state"],"error")
    def test_public_dns_guard(self):
        with patch.object(v.socket,"getaddrinfo",return_value=[(2,1,6,"",("127.0.0.1",443))]):
            with self.assertRaisesRegex(ValueError,"non publique"):
                v.public_url("https://example.org/")
        with self.assertRaises(ValueError): v.public_url("https://example.org:8443/")
    def test_collect_reads_catalogue(self):
        client=Mock(); client.rows.return_value=[
            {"url":"https://example.org/","name":"One","state":"approved","poll_enabled":True,"feed_url":"https://example.org/feed"},
            {"url":"https://excluded.example/","name":"Excluded","state":"excluded","poll_enabled":True}]
        conn=sqlite3.connect(":memory:")
        conn.execute("create table ppd_outbox_v3(url text primary key,payload text not null,revision integer not null)")
        client.call.side_effect=lambda *a,**kw: len(a[2]["p_leads"]) if a[0]=="rpc/ppd_vivier_ingest" else None
        raw=b'<rss><channel><item><title>Post-punk debut</title><link>https://example.org/article</link></item></channel></rss>'
        with patch.object(v,"fetch_feed",return_value=("https://example.org/feed",raw)) as fetch:
            result=v.collect(conn,None,client)
        fetch.assert_called_once_with("https://example.org/feed")
        self.assertEqual((result["collected"],result["synced"],result["pending"]),(1,1,0))
        self.assertFalse(result["errors"])
        self.assertTrue(any(x.args[0]==v.LINK_TABLE for x in client.call.call_args_list))

class WebCollectionTest(unittest.TestCase):
    def setUp(self):
        self.row={"url":"https://samplelabel.bandcamp.com/","web_url":"https://samplelabel.bandcamp.com/music",
                  "name":"Test label","kind":"label","state":"approved","web_enabled":True}
        self.catalog=b'<main><a href="https://artist.bandcamp.com/album/new">New album <span>Artist</span></a><a href="/track/older">Older single</a><a href="/merch">Merch</a><a href="https://artist.bandcamp.com/file.mp3">Audio</a></main>'
        self.detail=b'<html><head><meta property="og:title" content="New album"><script type="application/ld+json">{"@type":"MusicAlbum","name":"New album","byArtist":{"name":"Artist"},"genre":["post-punk"],"datePublished":"2026-12-01"}</script></head></html>'
    def test_bandcamp_release_links_and_metadata(self):
        fetch=Mock(side_effect=[(self.row["web_url"],self.catalog),("https://artist.bandcamp.com/album/new",self.detail)])
        result=w.collect_catalog(self.row,fetch,v.canonical,v.genres,lambda url:False,1)
        self.assertEqual(fetch.call_count,2)
        self.assertEqual(result["links_found"],2)
        url,lead=result["leads"][0]
        self.assertEqual(url,"https://artist.bandcamp.com/album/new")
        self.assertEqual(lead["title"],"Artist — New album")
        self.assertEqual(lead["published"],"2026-12-01")
        self.assertEqual(lead["genres"],["post-punk"])
    def test_unknown_genre_label_kept_raw(self):
        p=w.parse(b'<title>Independent album</title>')
        self.assertEqual(w.metadata(p,"","https://example.org/album/one","label",v.genres)["genres"],[])
        self.assertIsNone(w.metadata(p,"","https://example.org/news/one","media",v.genres))
    def test_seen_release_not_refetched(self):
        older="https://samplelabel.bandcamp.com/track/older"
        fetch=Mock(side_effect=[(self.row["web_url"],self.catalog),(older,b"<title>Older single</title>")])
        r=w.collect_catalog(self.row,fetch,v.canonical,v.genres,lambda url:"/album/new" in url,1)
        self.assertEqual(r["attempted"],1)
        self.assertEqual(r["leads"][0][0],older)
    def test_html_catalog_hub(self):
        row={"url":"https://label.example/","name":"Label","kind":"label"}
        fetch=Mock(side_effect=[(row["url"],b'<main><a href="/releases">Releases</a></main>'),
                                ("https://label.example/releases",b'<main><a href="/release/a">New release</a></main>'),
                                ("https://label.example/release/a",self.detail)])
        r=w.collect_catalog(row,fetch,v.canonical,v.genres,lambda url:False,2)
        self.assertEqual(len(r["leads"]),1)
    def test_robots_refused_no_page_fetch(self):
        fetcher=w.HTMLFetcher(lambda u:u)
        rp=Mock(); rp.can_fetch.return_value=False
        with patch.object(fetcher,"_robots",return_value=rp),patch.object(w.req,"build_opener") as opener:
            with self.assertRaises(w.Blocked): fetcher("https://example.org/music")
        opener.assert_not_called()
    def test_web_path_without_rss_syncs_raw(self):
        c=Mock()
        c.rows.return_value=[{**self.row,"poll_enabled":False,"feed_state":"error"}]
        c.call.side_effect=lambda *a,**kw: len(a[2]["p_leads"]) if a[0]=="rpc/ppd_vivier_ingest" else None
        conn=sqlite3.connect(":memory:")
        conn.execute("create table ppd_outbox_v3(url text primary key,payload text not null,revision integer not null)")
        lead="https://artist.bandcamp.com/album/new"
        response={"leads":[(lead,{"title":"Test","published":None,"genres":[]})],"observations":[(lead,"raw")],"links_found":1,"attempted":1,"item_errors":[],"page":self.row["web_url"]}
        with patch.object(w,"collect_catalog",return_value=response) as mocked:
            result=v.collect(conn,None,c,kind="label",web_only=True)
        mocked.assert_called_once()
        self.assertEqual((result["collected"],result["synced"],result["pending"]),(1,1,0))
        rpc=next(x for x in c.call.call_args_list if x.args[0]=="rpc/ppd_vivier_ingest")
        self.assertNotIn("editorial_status",rpc.args[2]["p_leads"][0])
        self.assertEqual(rpc.args[2]["p_leads"][0]["genres"],[])
        self.assertTrue(any(x.args[0]==v.LINK_TABLE for x in c.call.call_args_list))
    def test_content_audio_url_never_fetched(self):
        self.assertIsNone(w.safe_link("https://samplelabel.bandcamp.com/music","https://samplelabel.bandcamp.com/song.mp3",v.canonical))
        fetcher=w.HTMLFetcher(lambda u:u)
        with patch.object(fetcher,"_robots") as r:
            with self.assertRaises(w.Blocked): fetcher("https://samplelabel.bandcamp.com/song.mp3")
        r.assert_not_called()

class QualityTest(unittest.TestCase):
    def test_challenge_document_is_not_a_release(self):
        html=b'<html><head><title>Client Challenge</title></head><body>Please verify</body></html>'
        with self.assertRaises(w.Blocked): w.checked_page(html)
        self.assertIsNone(w.metadata(w.parse(html),"album","https://label.bandcamp.com/album/album","label",v.genres))
    def test_navigation_and_canonical_product(self):
        base="https://example.org/"
        for url in ["/releases/page:2","/releases/live/","/releases/news/","/releases/lp/"]:
            self.assertIsNone(w.safe_link(base,url,v.canonical))
        alias=w.safe_link(base,"/collections/new/products/great-lp",v.canonical)
        self.assertEqual(alias,"https://example.org/products/great-lp")
        self.assertIsNone(w.metadata(w.parse(b"<title>Record of the Month Vinyl Subscription | Label</title>"),"","https://example.org/products/sub","label",v.genres))
    def test_quarantined_ready_not_eligible(self):
        row={"technical_state":"quarantined","editorial_status":"ready","artist_key":"test","artist_name":"Test",
            "activity_status":"active","activity_kind":"new-release","activity_date":"2026-12-01",
            "activity_checked_at":"2026-12-28T00:00:00Z","activity_evidence":"https://example.org"}
        self.assertFalse(v.eligible(row,dt.date(2026,12,28)))
    def test_challenge_item_never_added_and_marked_blocked(self):
        row={"url":"https://label.example/","name":"Label","kind":"label"}
        fetch=Mock(side_effect=[(row["url"],b'<main><a href="/album/a">Album</a></main>'),
                                ("https://label.example/album/a",b'<title>Client Challenge</title>')])
        r=w.collect_catalog(row,fetch,v.canonical,v.genres,lambda url:False,6)
        self.assertEqual(r["leads"],[])
        self.assertTrue(r["item_errors"][0]["blocked"])
        self.assertEqual(r["observations"],[("https://label.example/album/a","blocked")])

if __name__=="__main__": unittest.main()
