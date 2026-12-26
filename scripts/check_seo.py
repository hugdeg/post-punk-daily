"""Validate SEO of generated or deployed static public pages (no external writes)."""
import argparse, json, os, re, time, urllib.request, xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, urljoin
BASE = "https://post-punk-daily.deghorain.com/"
NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
class Page(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.meta = {}; self.canonical = []; self.titles = []; self.links = []
        self.articles = []; self.images = []; self.graph = []; self.edit = []; self.alternates = {}; self.lang = None
        self.capture = None; self.buf = []; self.base = []
        self.feed(html)
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html": self.lang = a.get("lang")
        if tag == "base" and a.get("href"): self.base.append(a["href"])
        if tag == "link" and a.get("rel") == "alternate" and a.get("hreflang"): self.alternates[a["hreflang"]] = a.get("href")
        if tag == "meta": self.meta[a.get("property") or a.get("name")] = a.get("content", "")
        if tag == "link" and a.get("rel") == "canonical": self.canonical.append(a.get("href"))
        if tag == "a": self.links.append(a.get("href"))
        if tag == "article": self.articles.append(a.get("id"))
        if tag == "img" and a.get("class") == "artist-photo": self.images.append(a.get("src"))
        if tag == "title" or (tag == "script" and a.get("type") == "application/ld+json"):
            self.capture = tag; self.buf = []
        if tag == "p" and a.get("class") == "editorial":
            self.capture = "p"; self.buf = []
    def handle_data(self, data):
        if self.capture: self.buf.append(data)
    def handle_endtag(self, tag):
        if self.capture == tag:
            val = "".join(self.buf)
            if tag == "title": self.titles.append(val)
            elif tag == "script": self.graph.extend(json.loads(val)["@graph"])
            else: self.edit.append(val)
            self.capture = None
def check(live=False):
    def read(path):
        if live:
            with urllib.request.urlopen(urllib.request.Request(BASE+path,headers={"User-Agent":"PostPunkDaily-SEO/1.0","Cache-Control":"no-cache"}),timeout=15) as response:
                assert response.status == 200 and response.url.startswith(BASE), path
                return response.read().decode("utf-8")
        return (Path("public")/(path+"index.html" if not path or path.endswith("/") else path)).read_text(encoding="utf-8")
    ids=json.loads(read("data/artists.json"))
    previews=json.loads(read("data/whatsapp-previews.json"))
    assert ids and len(ids)==len(set(ids)) and all(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*",x) for x in ids)
    all_fr=["artistes/"+x+"/" for x in ids]
    en_ids=[x for x in ids if Page(read("artistes/"+x+"/")).alternates.get("en")==BASE+"en/artistes/"+x+"/"]
    assert en_ids, "English artist pages not linked"
    paths=[""]+all_fr+["en/"]+["en/artistes/"+x+"/" for x in en_ids]+["confidentialite/","sources/"]
    expected={BASE+p for p in paths}
    locs=[x.text for x in ET.fromstring(read("sitemap.xml")).findall("s:url/s:loc",NS)]
    assert len(locs)==len(expected) and set(locs)==expected, "sitemap missing or extra URLs"
    # Crawl access is separate from indexability: allow crawlers to see noindex.
    robots = [l.strip() for l in read("robots.txt").splitlines() if l.strip() and not l.startswith("#")]
    assert robots == ["User-agent: *", "Allow: /", "Sitemap: "+BASE+"sitemap.xml"], "robots.txt crawl and sitemap policy"
    for private in ("analytics/", "projet-admin.html"):
        assert "noindex" in Page(read(private)).meta.get("robots",""), "admin indexing regression "+private
        assert BASE+private not in locs, "admin URL in sitemap "+private
    print("PPD_DETAIL seo robots sitemap discovery and noindex on both administration entry points ok")
    titles=set()
    for path in paths:
        page=Page(read(path)); url=BASE+path
        assert page.canonical==[url], "canonical "+path
        assert len(page.titles)==1 and page.titles[0] and page.titles[0] not in titles, "title "+path
        titles.add(page.titles[0])
        assert page.meta.get("description"), "description "+path
        assert "noindex" not in page.meta.get("robots",""), "public page noindex "+path
        if path=="sources/":
            assert "../" in page.links and "Sources" in page.titles[0], "Sources navigation and page content"
            groups=json.loads(re.search(r"const groups=(\[[\s\S]*?\]);const sourceFavicons=",read(path)).group(1))
            source_urls=[item["url"] for group in groups for item in group["items"]]
            assert source_urls and len(set(source_urls))==len(source_urls), "Source catalogue empty or duplicated"
            assert all(page.links.count(url)==1 for url in source_urls), "Source catalogue not available before JavaScript"
            assert all(urlsplit(url).scheme=="https" for url in source_urls)
            print("PPD_DETAIL seo sources static links",len(source_urls))
            continue
        if path=="confidentialite/": continue
        language="en" if path.startswith("en/") else "fr"
        assert page.lang==language and page.meta.get("og:locale")==("en_GB" if language=="en" else "fr_FR"), "language metadata "+path
        fr_path=path.removeprefix("en/")
        paired=not fr_path or fr_path.rstrip("/").split("/")[-1] in en_ids
        if paired:
            assert page.alternates=={"fr":BASE+fr_path,"en":BASE+"en/"+fr_path,"x-default":BASE+fr_path}, "reciprocal language metadata "+path
        else: assert not page.alternates, "alternate must exist "+path
        assert page.meta.get("og:url")==url and page.meta.get("og:title")==page.titles[0], "Open Graph "+path
        assert page.meta.get("og:description")==page.meta["description"], "OG description "+path
        assert page.meta.get("og:site_name")=="Post-Punk Daily", "OG site name "+path
        assert page.meta.get("og:type")==("website" if path in ("","en/") else "article"), "OG type "+path
        assert page.meta.get("twitter:title")==page.titles[0] and page.meta.get("twitter:description")==page.meta["description"], "Twitter preview text "+path
        assert len(page.base)<=1, "duplicate base "+path
        link_base=urljoin(url,page.base[0]) if page.base else url
        assert link_base==BASE, "relative link base "+path
        internal={urljoin(link_base,href) for href in page.links if href}
        assert BASE+"sources/" in internal, "resolved Sources navigation "+path
        if path not in ("","en/"):
            assert BASE+("en/" if language=="en" else "") in internal, "resolved link to journal "+path
        image=page.meta.get("og:image")
        if image:
            assert urlsplit(image).scheme=="https" and page.meta.get("twitter:image")==image, "inconsistent preview "+path
            candidates = list(previews.values()) if path in ("","en/") else [previews[path.rstrip("/").split("/")[-1]]]
            assert any(p["url"]==image and p["type"]==page.meta.get("og:image:type") and str(p["width"])==page.meta.get("og:image:width") and str(p["height"])==page.meta.get("og:image:height") for p in candidates), "preview manifest mismatch "+path
            assert page.meta.get("og:image:secure_url")==image, "secure preview image "+path
            assert page.meta.get("og:image:alt","").strip() and page.meta.get("twitter:image:alt")==page.meta["og:image:alt"], "preview image accessibility "+path
        else:
            assert path in ("","en/"), "artist preview image absent "+path
            print("::warning::SEO: image preview absent",path or "home")
        assert page.meta.get("twitter:card")==("summary_large_image" if image else "summary"), "preview card type "+path
        if path in ("","en/"):
            desc="Independent music journal: discover a post-punk, punk, new wave, cold wave or garage band from around the world every day. Listen and share." if language=="en" else "Journal musical indépendant : découvrez chaque jour un groupe post-punk, punk, new wave, cold wave ou garage du monde entier. Écoutez et partagez."
            assert page.meta["description"] == desc, "public discovery-only homepage description"
            assert set(page.articles)==set(ids) and len(page.articles)==len(ids), "static homepage cards"
            assert {BASE+("en/" if language=="en" and x in en_ids else "")+"artistes/"+x+"/" for x in ids} <= set(page.links), "crawlable localized artist links"
            assert any(n["@type"]=="CollectionPage" for n in page.graph)
            assert "sources/" in page.links, "Sources menu link missing"
        else:
            assert page.articles==[path.rstrip("/").split("/")[-1]] and len(page.edit)==1 and page.edit[0].strip(), "static editorial "+path
            assert {"MusicGroup","BlogPosting","WebPage"} <= {n["@type"] for n in page.graph}, "structured data "+path
            article=next(n for n in page.graph if n["@type"]=="BlogPosting")
            assert article["inLanguage"]==language and article["mainEntityOfPage"]==url, "localized structured data "+path
            if language=="en":
                original=Page(read(fr_path))
                assert page.edit[0]!=original.edit[0] and page.meta["description"]!=original.meta["description"], "English translation missing "+path
    print("PPD_DETAIL seo sitemap ok",len(locs),"URLs,",len(ids),"artist pages, metadata and static links validated")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"],"a") as out:out.write(f"\n## SEO\n{len(locs)} URLs, {len(ids)} fiches, métadonnées et contenu statique validés.\n")
if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--live",action="store_true");args=parser.parse_args()
    for attempt in range(3 if args.live else 1):
        try:check(args.live);break
        except Exception as e:
            if not args.live or attempt==2:
                print("PPD_DETAIL seo sitemap fail",str(e));raise
            time.sleep(20)

