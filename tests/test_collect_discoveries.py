import datetime as dt, sys, unittest, json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from collect_discoveries import FeedLinks,parse_feed,select,UTC,canonical,SafeRedirect,agenda_rows,select_watch,musicbrainz_release_rows
NOW=dt.datetime(2026,12,23,12,tzinfo=UTC)
def rss(items):
    return ('<rss version="2.0"><channel>'+items+'</channel></rss>').encode()
class CollectorTests(unittest.TestCase):
    def test_excluded_source(self):
        configs=json.loads((Path(__file__).resolve().parents[1]/'scripts/rss_sources.json').read_text())
        self.assertFalse(any('post-punk.com' in x['site'].lower() for x in configs))
    def test_rss_recent_matching_and_tracking_removed(self):
        body=rss('<item><title>Test post-punk single</title><link>https://example.test/a?utm_source=x&amp;id=2</link><pubDate>Tue, 22 Dec 2026 10:00:00 GMT</pubDate><description>Art punk</description></item><item><title>Old post-punk</title><link>https://example.test/old</link><pubDate>Tue, 1 Dec 2026 10:00:00 GMT</pubDate></item><item><title>Undated</title><link>https://example.test/b</link></item><item><title>Other</title><link>https://example.test/other</link><pubDate>Tue, 22 Dec 2026 10:00:00 GMT</pubDate></item>')
        rows,n,undated=parse_feed(body,'https://example.test/feed','test',NOW,14)
        self.assertEqual((len(rows),n,undated),(1,4,1))
        self.assertEqual(rows[0]['url'],'https://example.test/a?id=2')
        self.assertIn('art punk',rows[0]['genres_signals'])
        self.assertNotIn('description',rows[0])
    def test_watch_without_genre_and_regional_concert(self):
        template='<item><title>{}</title><link>https://example.test/{}</link><pubDate>Tue, 22 Dec 2026 10:00:00 GMT</pubDate></item>'
        body=rss(''.join(template.format(t,i) for i,t in enumerate(['Fixture album out now','Fixture concert Rennes','Fixture concert London','Unrelated news'])))
        watch=[];rows,n,_=parse_feed(body,'https://example.test/feed','test',NOW,14,watch)
        self.assertEqual(len(rows),0);self.assertEqual([x['kind'] for x in watch],['album','concert'])
        self.assertEqual(len(select_watch(watch+watch)),2)
    def test_agenda_links(self):
        rows=agenda_rows(b'<h2><a href="/concert/a">Fixture band</a></h2><a href="https://evil.test/event">Outside</a><a href="/agenda">Agenda</a><a href="javascript:alert(1)">Unsafe</a>', 'https://example.test/agenda','Venue')
        self.assertEqual(len(rows),1);self.assertEqual(rows[0]['title'],'Fixture band');self.assertIsNone(rows[0]['published'])
    def test_musicbrainz_exact_credits_and_dates(self):
        item={'id':'12345678-1234-1234-1234-123456789abc','primary-type':'EP','first-release-date':'2027-01-22','title':'Example release','artist-credit':[{'name':'Fixture Band'}]}
        report={'release-groups':[item,{**item,'artist-credit':[{'name':'Fixture Band Two'}]},{**item,'first-release-date':'2027'},{**item,'primary-type':'Single'}]}
        rows=musicbrainz_release_rows(report,'Fixture Band',NOW)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['evidence'],'musicbrainz')
        self.assertIn('Fixture Band',rows[0]['title'])
    def test_atom_and_reject_external_links(self):
        body=b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Shoegaze test</title><link href="/a"/><updated>2026-12-22T10:00:00Z</updated></entry><entry><title>Post-punk outside</title><link href="https://other.test/x"/><updated>2026-12-22T10:00:00Z</updated></entry></feed>'
        rows,_,_=parse_feed(body,'https://example.test/feed','test',NOW,14)
        self.assertEqual(len(rows),1)
    def test_xml_and_invalid_urls(self):
        with self.assertRaises(ValueError): parse_feed(b'<!DOCTYPE foo><rss/>','https://example.test','test',NOW,14)
        with self.assertRaises(ValueError): canonical('http://example.test/')
        with self.assertRaises(ValueError): SafeRedirect('example.test').redirect_request(None,None,302,'',{},'https://other.test/x')
    def test_autodiscovery(self):
        p=FeedLinks();p.feed('<link rel="alternate" type="application/rss+xml" href="/feed"><link rel="stylesheet" href="/style">')
        self.assertEqual(p.links,['/feed'])
    def test_catalogue_and_dedup(self):
        a={'title':'Known Band – single','url':'https://example.test/a','source':'A','score':10,'published':'2026-12-22T00:00:00+00:00'}
        b={**a,'title':'New Band – single','url':'https://example.test/b','score':2}
        rows=select([a,a.copy(),b],['Known Band'])
        self.assertEqual(len(rows),2);self.assertEqual(rows[0]['title'],b['title']);self.assertEqual(rows[1]['published_catalogue_hint'],['Known Band'])
if __name__=='__main__': unittest.main()
