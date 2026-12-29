#!/usr/bin/env python3
"""PPD: collecte RSS, file SQLite durable, synchronisation Supabase, réserve éditoriale."""
import argparse
import configparser
import stat
import socket
import ipaddress
import datetime as dt
import json
from html.parser import HTMLParser
import os
import re
import sqlite3
import secrets
import sys
import urllib.parse as u
import urllib.request as req
import xml.etree.ElementTree as ET
from pathlib import Path
from zoneinfo import ZoneInfo
import webcollector

DEFAULT_CONFIG = "~/.config/ppd/vivier.ini"
DEFAULT_URL = "https://gyyhspebogiqwberxnid.supabase.co"
DEFAULT_DB = "~/.local/share/ppd/vivier.sqlite3"

def load_config(explicit_path=None):
    """Load a private INI; existing environment-only invocations remain supported."""
    requested = explicit_path or os.getenv("PPD_VIVIER_CONFIG")
    path = Path(requested or DEFAULT_CONFIG).expanduser()
    config = configparser.ConfigParser(interpolation=None)
    try:
        # Inspect the open descriptor, avoiding a check/read race.
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    except FileNotFoundError:
        if requested:
            raise RuntimeError("Fichier de configuration introuvable") from None
        return {}
    except OSError:
        raise RuntimeError("Impossible d'ouvrir le fichier de configuration privé") from None
    with os.fdopen(fd, "r", encoding="utf-8") as file:
        info = os.fstat(file.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise RuntimeError("Configuration non privée : fichier ordinaire appartenant à votre utilisateur, chmod 600 requis")
        try:
            config.read_file(file)
        except (configparser.Error, UnicodeError, OSError):
            raise RuntimeError("Fichier INI invalide : vérifier les sections [supabase] et [sqlite]") from None
    return {
        "url": config.get("supabase", "url", fallback="").strip(),
        "secret_key": config.get("supabase", "secret_key", fallback="").strip(),
        "db": config.get("sqlite", "path", fallback="").strip(),
    }

def resolve_db(cli_path, config):
    return cli_path or os.getenv("PPD_VIVIER_DB") or config.get("db") or DEFAULT_DB

PARIS = ZoneInfo("Europe/Paris")
GENRES = {"post-punk": r"post[ -]?punk", "art-punk": r"art[ -]?punk",
          "dance-punk": r"dance[ -]?punk", "garage": r"garage[ -]?(rock|punk)",
          "noise": r"noise[ -]?(rock|punk)", "coldwave": r"cold[ -]?wave",
          "darkwave": r"dark[ -]?wave", "no-wave": r"no[ -]?wave",
          "shoegaze": r"shoegaz", "new-wave": r"new[ -]?wave",
          "spoken-word": r"spoken[ -]?word", "goth": r"goth(ic)?[ -]?(rock|punk)"}
BANNED = {"post-punk.com"}
EXCLUDED = {"idles","chest","gurriers","fontaines-dc","yard-act","tramhaus","public-house",
            "heavy-lungs","diiv","ashrr","bureau-de-change","glittering-insects","necklace",
            "bart-the-brats","turquoise","zipper","position-nuit","schonwald","plum",
            "the-sick-man-of-europe","agatha-is-dead","dvtr","betume","the-diagram-brothers",
            "lacross-club","the-city-gates","margin-walkers","static-caravan","peer-pleasure",
            "the-rats"}

def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()

def today():
    return dt.datetime.now(PARIS).date()

def canonical(url):
    p = u.urlsplit(url.strip())
    host = (p.hostname or "").lower()
    if p.scheme != "https" or not host or p.username or p.password or any(host == b or host.endswith("." + b) for b in BANNED):
        raise ValueError("URL HTTPS autorisée requise")
    query = [(k,v) for k,v in u.parse_qsl(p.query, keep_blank_values=True)
             if not k.lower().startswith("utm_") and k.lower() not in {"fbclid","gclid"}]
    return u.urlunsplit(("https",p.netloc.lower(),p.path or "/",u.urlencode(query),""))

def genres(text):
    return [name for name, pattern in GENRES.items() if re.search(pattern,text,re.I)]

def db(path):
    path = Path(path).expanduser()
    path.parent.mkdir(parents=True,exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("CREATE TABLE IF NOT EXISTS ppd_outbox_v3 (url TEXT PRIMARY KEY, payload TEXT NOT NULL, revision INTEGER NOT NULL)")
    return conn

def enqueue(conn, lead):
    with conn:
        conn.execute("BEGIN IMMEDIATE")
        old = conn.execute("SELECT payload FROM ppd_outbox_v3 WHERE url=?", (lead["url"],)).fetchone()
        if old:
            prev = json.loads(old[0])
            lead = {**prev, "last_seen":max(prev["last_seen"],lead["last_seen"]),
                    "first_seen":min(prev["first_seen"],lead["first_seen"]),
                    "genres":sorted(set(prev["genres"]+lead["genres"])),
                    "sources":sorted(set(prev["sources"]+lead["sources"]))}
        conn.execute("INSERT INTO ppd_outbox_v3 VALUES (?,?,?) ON CONFLICT(url) DO UPDATE SET payload=excluded.payload,revision=excluded.revision",
                     (lead["url"],json.dumps(lead,ensure_ascii=False),secrets.randbits(63)))

class Client:
    def __init__(self, config=None):
        config = config or {}
        self.base = (os.getenv("SUPABASE_URL") or config.get("url") or DEFAULT_URL).rstrip("/")
        self.key = os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY") or config.get("secret_key")
        if not self.key or self.key == "A_REMPLACER":
            raise RuntimeError("Renseigner [supabase] secret_key dans la configuration privée, ou SUPABASE_SECRET_KEY")
        if self.key.startswith("sb_publishable_"):
            raise RuntimeError("Une clé secrète serveur est requise, pas une clé publique")
        if any(ch.isspace() for ch in self.key):
            raise RuntimeError("Clé Supabase invalide : espace ou retour à la ligne")
        if not re.fullmatch(r"https://[a-z0-9-]+\.supabase\.co",self.base):
            raise ValueError("SUPABASE_URL doit être une URL de projet HTTPS Supabase")
    def call(self,path,method="GET",body=None,query=None,prefer=None):
        url = self.base + "/rest/v1/" + path
        if query: url += "?" + u.urlencode(query)
        headers = {"apikey":self.key,"Accept":"application/json","Content-Type":"application/json"}
        if not self.key.startswith("sb_secret_"): headers["Authorization"]="Bearer "+self.key
        if prefer: headers["Prefer"]=prefer
        request=req.Request(url,data=None if body is None else json.dumps(body).encode(),headers=headers,method=method)
        try:
            # Do not forward credentials through redirects.
            class NoRedirect(req.HTTPRedirectHandler):
                def redirect_request(self,*args,**kwargs): return None
            with req.build_opener(NoRedirect()).open(request,timeout=25) as response:
                raw=response.read()
                return json.loads(raw) if raw else None
        except Exception as e:
            raise RuntimeError("Supabase: "+ type(e).__name__ + (f" HTTP {e.code}" if hasattr(e,"code") else "")) from None
    def rows(self,table,query):
        result=[]; offset=0
        while True:
            page=self.call(table,query={**query,"limit":100,"offset":offset})
            result.extend(page)
            if len(page)<100: return result
            offset+=100

def sync(conn, client):
    sent=0
    while True:
        batch=conn.execute("SELECT url,payload,revision FROM ppd_outbox_v3 ORDER BY url LIMIT 100").fetchall()
        if not batch: return sent
        acknowledged=client.call("rpc/ppd_vivier_ingest","POST",{"p_leads":[json.loads(r[1]) for r in batch]})
        if acknowledged!=len(batch): raise RuntimeError("Accusé de réception incomplet; lot conservé")
        with conn:
            conn.executemany("DELETE FROM ppd_outbox_v3 WHERE url=? AND revision=?",[(r[0],r[2]) for r in batch])
        sent+=len(batch)

def tag(node,name):
    return next((x for x in node if x.tag.rsplit("}",1)[-1]==name),None)
def val(node,name):
    x=tag(node,name)
    return "".join(x.itertext()).strip() if x is not None else ""
def parse_feed(raw, source):
    root=ET.fromstring(raw); stamp=now()
    for item in root.iter():
        if item.tag.rsplit("}",1)[-1] not in {"item","entry"}: continue
        title=val(item,"title"); link=val(item,"link")
        if not link:
            for child in item:
                if child.tag.rsplit("}",1)[-1]=="link" and child.get("rel","alternate")=="alternate":
                    link=child.get("href",""); break
        try: url=canonical(link)
        except ValueError: continue
        text=" ".join([title,val(item,"description"),val(item,"summary"),val(item,"content")]+["".join(x.itertext())+x.get("term","") for x in item if x.tag.rsplit("}",1)[-1]=="category"])
        g=genres(text)
        if not title or not g or re.search(r"\bhardcore\b",title,re.I): continue
        yield {"url":url,"title":title,"source":source,"published":val(item,"pubDate") or val(item,"published") or None,
               "genres":g,"first_seen":stamp,"last_seen":stamp,"sources":[source]}

class RSSLinks(HTMLParser):
    def __init__(self):
        super().__init__(); self.links=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="link" and "alternate" in a.get("rel","").lower().split() and a.get("type","").lower() in {"application/rss+xml","application/atom+xml"} and a.get("href"):
            self.links.append(a["href"])

def public_url(url):
    clean=canonical(url); parsed=u.urlsplit(clean)
    if parsed.port not in (None,443) or not parsed.hostname or "." not in parsed.hostname:
        raise ValueError("Hôte HTTPS public requis")
    if parsed.hostname.endswith((".local",".internal",".localhost",".test",".invalid")):
        raise ValueError("Hôte non public interdit")
    try:
        addresses=socket.getaddrinfo(parsed.hostname,443,type=socket.SOCK_STREAM)
    except OSError:
        raise RuntimeError("DNS inaccessible") from None
    if not addresses or any(not ipaddress.ip_address(a[4][0].split("%")[0]).is_global for a in addresses):
        raise ValueError("Adresse réseau non publique interdite")
    return clean

class PublicRedirect(req.HTTPRedirectHandler):
    def redirect_request(self,request,fp,code,msg,headers,newurl):
        return super().redirect_request(request,fp,code,msg,headers,public_url(newurl))

def fetch(url):
    url=public_url(url)
    if webcollector.BLOCKED_EXT.search(u.urlsplit(url).path): raise ValueError("Ressource non RSS ignorée")
    opener=req.build_opener(PublicRedirect())
    with opener.open(req.Request(url,headers={"User-Agent":"Post-Punk-Daily-RSS/3.2","Accept":"application/rss+xml, application/atom+xml, text/html, */*;q=0.8"}),timeout=20) as response:
        final=canonical(response.geturl())
        content_type=response.headers.get_content_type()
        if content_type.startswith(("audio/","video/","image/")) or webcollector.BLOCKED_EXT.search(u.urlsplit(final).path):
            raise ValueError("Ressource non RSS ignorée")
        raw=response.read(5_000_001)
    if len(raw)>5_000_000: raise ValueError("Flux trop volumineux")
    return final,raw

def fetch_feed(url):
    final,raw=fetch(url)
    try:
        root=ET.fromstring(raw)
        if root.tag.rsplit("}",1)[-1].lower() in {"rss","feed","rdf"}: return final,raw
    except ET.ParseError: pass
    parser=RSSLinks(); parser.feed(raw.decode("utf-8",errors="replace"))
    for link in parser.links:
        try:
            target=canonical(u.urljoin(final,link))
            f,data=fetch(target)
            root=ET.fromstring(data)
            if root.tag.rsplit("}",1)[-1].lower() in {"rss","feed","rdf"}: return f,data
        except (ValueError,ET.ParseError,OSError): continue
    raise ValueError("Aucun flux RSS/Atom annoncé")

SOURCE_TABLE="ppd_vivier_sources"
LINK_TABLE="ppd_vivier_source_links"

def source_rows(client):
    return client.rows(SOURCE_TABLE,{"select":"*","order":"url.asc"})

def quality_status(client):
    rows=client.rows("ppd_vivier_leads",{"select":"url,technical_state,technical_reason,editorial_status,genres,published","order":"url.asc"})
    ok=[r for r in rows if r["technical_state"]=="ok"]
    quarantine=[r for r in rows if r["technical_state"]=="quarantined"]
    return {"total":len(rows),"technical_ok":len(ok),"quarantined":len(quarantine),
            "quarantine_reasons":{k:sum((r["technical_reason"] or "unknown")==k for r in quarantine) for k in sorted({r["technical_reason"] or "unknown" for r in quarantine})},
            "genre_signal":sum(bool(r["genres"]) for r in ok),"dated":sum(bool(r["published"]) for r in ok),"ready":sum(r["editorial_status"]=="ready" for r in ok)}

def source_status(client):
    rows=source_rows(client)
    links=client.rows(LINK_TABLE,{"select":"source_url,entity_type,entity_key,relation","order":"source_url.asc,entity_type.asc,entity_key.asc,relation.asc"})
    return {"total":len(rows),"by_kind":{k:sum(r["kind"]==k for r in rows) for k in sorted({r["kind"] for r in rows})},
            "approved":sum(r["state"]=="approved" for r in rows),"candidates":sum(r["state"]=="candidate" for r in rows),
            "excluded":sum(r["state"]=="excluded" for r in rows),
            "poll_enabled":sum(r["state"]=="approved" and r["poll_enabled"] for r in rows),
            "working_feeds":sum(r["feed_state"]=="working" for r in rows),
            "feed_errors":sum(r["feed_state"]=="error" for r in rows),
            "web_enabled":sum(r["state"]=="approved" and r.get("web_enabled",False) for r in rows),
            "labels_web_enabled":sum(r["kind"]=="label" and r["state"]=="approved" and r.get("web_enabled",False) for r in rows),
            "working_web":sum(r.get("web_state")=="working" for r in rows),
            "web_blocked":sum(r.get("web_state")=="blocked" for r in rows),"links":len(links)}

def insert_ignore(client,table,row):
    client.call(table,"POST",row,prefer="resolution=ignore-duplicates,return=minimal")

def source_link(client,source_url,entity_type,entity_key,relation,evidence_url):
    insert_ignore(client,LINK_TABLE,{"source_url":canonical(source_url),"entity_type":entity_type,"entity_key":entity_key,
                  "relation":relation,"evidence_url":canonical(evidence_url)})

def register_source(client,url,name,kind,origin,lead_url=None,artist_key=None,evidence=None,relation="cited"):
    url=canonical(url); name=" ".join(name.split())[:200]
    if not name: raise ValueError("Nom de source requis")
    evidence=canonical(evidence or lead_url or url)
    if lead_url:
        lead_url=canonical(lead_url)
        if not client.call("ppd_vivier_leads",query={"select":"url","url":"eq."+lead_url,"limit":1}):
            raise ValueError("Piste inconnue dans Supabase")
    if artist_key and not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*",artist_key):
        raise ValueError("Identifiant artiste PPD invalide")
    insert_ignore(client,SOURCE_TABLE,{"url":url,"name":name,"kind":kind,"origin":origin,"state":"candidate","poll_enabled":False})
    if lead_url: source_link(client,url,"lead",lead_url,relation,evidence)
    if artist_key: source_link(client,url,"artist",artist_key,relation,evidence)
    return url

def source_review(client,url,state):
    body={"state":state}
    if state=="excluded": body.update(poll_enabled=False,web_enabled=False)
    result=client.call(SOURCE_TABLE,"PATCH",body,{"url":"eq."+canonical(url)},prefer="return=representation")
    if len(result)!=1: raise ValueError("Source inconnue")
    if state=="approved" and result[0]["kind"] in {"label","media","festival"}:
        result=client.call(SOURCE_TABLE,"PATCH",{"web_enabled":True},{"url":"eq."+canonical(url),"state":"eq.approved"},prefer="return=representation")
        if len(result)!=1: raise RuntimeError("État modifié simultanément")
    return result[0]

def problem(error):
    # No response body or credentials in logs.
    if hasattr(error,"code"): return "HTTP "+str(error.code)
    if isinstance(error,(ValueError,RuntimeError)):
        return str(error)[:200] if not isinstance(error,ET.ParseError) else "XML invalide"
    return type(error).__name__

def feed_result(client,row,feed_url=None,error=None):
    if not row: return
    body={"last_checked_at":now()}
    if error is None:
        body.update(feed_url=feed_url,feed_state="working",last_success_at=now(),last_error=None,failures=0,poll_enabled=True)
    else:
        body.update(feed_state="error",last_error=problem(error),failures=int(row.get("failures") or 0)+1)
    # Do not change an editorially excluded source if its state changed during network I/O.
    client.call(SOURCE_TABLE,"PATCH",body,{"url":"eq."+row["url"],"state":"eq.approved"})

def probe_sources(client,limit,kind=None,fresh_only=False):
    rows=[r for r in source_rows(client) if r["state"]=="approved" and r["kind"] in {"media","label","festival"} and r["feed_state"]!="working" and (not kind or r["kind"]==kind) and (not fresh_only or (r["feed_state"]=="unknown" and not r.get("poll_enabled") and r.get("web_enabled")))]
    rows.sort(key=lambda r:(r.get("origin") not in {"user","manual","community"},r.get("last_checked_at") or "",r["url"]))
    results=[]
    for row in rows[:limit]:
        try:
            feed_url,_=fetch_feed(row.get("feed_url") or row.get("web_url") or row["url"])
            feed_result(client,row,feed_url)
            results.append({"name":row["name"],"feed":feed_url})
        except Exception as e:
            feed_result(client,row,error=e)
            results.append({"name":row["name"],"error":problem(e)})
    return {"tested":len(results),"results":results}


# Qualification conservatrice, sans modèle payant ni décision sur les artistes.
STRONG_GENRES={"post-punk","art-punk","dance-punk","coldwave","darkwave","no-wave"}
QUALIFICATION_MARKER="\n[Qualification automatique PPD] "

def relevant_source_item(info):
    g=set(info.get("genres") or [])
    return bool(g & STRONG_GENRES) and not re.search(r"\bhardcore\b",info.get("title",""),re.I)

def qualify_sources(client,limit=10,kind=None,html_fetch=None,force=False):
    rows=[r for r in source_rows(client) if r["state"]=="candidate" and r["kind"] in {"media","label","festival"} and (not kind or kind==r["kind"])]
    rows.sort(key=lambda r:(r.get("last_checked_at") or "",r["url"]))
    fetch_html=html_fetch or webcollector.HTMLFetcher(public_url)
    results=[]
    for row in rows:
        if len(results)>=limit: break
        if not force and row.get("last_checked_at"):
            try:
                if (dt.datetime.now(dt.timezone.utc)-dt.datetime.fromisoformat(row["last_checked_at"])).days<7: continue
            except ValueError: pass
        stamp=now(); body={"last_checked_at":stamp,"web_last_checked_at":stamp}
        evidence={}; feed_url=None; web_usable=False
        report={"name":row["name"],"url":row["url"]}
        try:
            feed_url,raw=fetch_feed(row.get("feed_url") or row.get("web_url") or row["url"])
            body.update(feed_url=feed_url,feed_state="working",last_success_at=stamp,last_error=None,failures=0)
            for info in parse_feed(raw,feed_url):
                if relevant_source_item(info): evidence[info["url"]]=info["genres"]
        except (OSError,ValueError,RuntimeError,ET.ParseError) as e:
            feed_url=None
            body.update(feed_state="error",last_error=problem(e),failures=int(row.get("failures") or 0)+1)
        try:
            page=webcollector.collect_catalog(row,fetch_html,canonical,genres,lambda _:False,per_source=6)
            web_usable=bool(page["links_found"]) and not (page["attempted"] and len(page["item_errors"])==page["attempted"])
            if web_usable:
                body.update(web_state="working",web_last_success_at=stamp,web_last_error=None)
            elif page["item_errors"]:
                body.update(web_state="blocked" if all(x.get("blocked") for x in page["item_errors"]) else "error",web_last_error=page["item_errors"][0]["error"])
            else:
                body.update(web_state="no_items",web_last_error=None)
            for url,info in page["leads"]:
                if relevant_source_item(info): evidence[url]=info["genres"]
        except (OSError,ValueError,RuntimeError) as e:
            body.update(web_state="blocked" if isinstance(e,webcollector.Blocked) else "error",web_last_error=problem(e))
        # Deux observations distinctes avec un genre fort : une occurrence isolée,
        # une description utilisateur ou un nom ne suffisent jamais.
        approved=len(evidence)>=2
        reason=("Deux pistes distinctes ou plus avec genre post-punk apparenté" if approved else "Preuves éditoriales insuffisantes ; revue humaine ou nouveau test")
        previous=(row.get("description") or "").split(QUALIFICATION_MARKER,1)[0].rstrip()
        proof=" ; ".join(list(evidence)[:3])
        body.update(state="approved" if approved else "candidate",
                    poll_enabled=bool(approved and feed_url),
                    web_enabled=bool(approved and web_usable),
                    description=previous+QUALIFICATION_MARKER+stamp+" — "+reason+((" ; preuves : "+proof) if proof else ""))
        try:
            changed=client.call(SOURCE_TABLE,"PATCH",body,{"url":"eq."+row["url"],"state":"eq.candidate"},prefer="return=representation")
            if not changed:
                report.update(status="concurrent-change")
            else:
                report.update(status=body["state"],reason=reason,evidence=list(evidence)[:3],rss=body["feed_state"],html=body["web_state"])
        except RuntimeError as e:
            report.update(status="error",error=problem(e))
        results.append(report)
    return {"tested":len(results),"approved":sum(r["status"]=="approved" for r in results),"review":sum(r["status"]=="candidate" for r in results),"results":results}

def maintain_sources(client,kind=None):
    """Bounded, independent maintenance; collect remains available on failure."""
    report={}
    for name,run in (
        ("qualification",lambda:qualify_sources(client,limit=10,kind=kind)),
        ("rss_probe",lambda:probe_sources(client,limit=10,kind=kind,fresh_only=True)),
    ):
        try: report[name]=run()
        except (OSError,ValueError,RuntimeError) as e: report[name]={"error":problem(e)}
    return report


def web_result(client,row,result=None,error=None):
    body={"web_last_checked_at":now()}
    if error is not None:
        body.update(web_state="blocked" if isinstance(error,webcollector.Blocked) else "error",web_last_error=problem(error))
    else:
        state="working" if result["links_found"] else "no_items"
        if result["attempted"] and len(result["item_errors"])==result["attempted"]:
            state="blocked" if all(x.get("blocked") for x in result["item_errors"]) else "error"
        body.update(web_state=state,web_last_error=result["item_errors"][0]["error"] if result["item_errors"] else None)
        if state=="working": body["web_last_success_at"]=now()
    client.call(SOURCE_TABLE,"PATCH",body,{"url":"eq."+row["url"],"state":"eq.approved"})

def collect_web_sources(conn,client,rows,per_source,fetch=None):
    fetch=fetch or webcollector.HTMLFetcher(public_url)
    with conn:
        conn.execute("CREATE TABLE IF NOT EXISTS ppd_web_observations (source TEXT NOT NULL, url TEXT NOT NULL, outcome TEXT NOT NULL, checked TEXT NOT NULL, PRIMARY KEY(source,url))")
    seen=sent=0; failures=[]; reports=[]
    for row in rows:
        # A proven access block is not an invitation to retry continuously.
        if row.get("web_state")=="blocked" and row.get("web_last_checked_at"):
            try:
                if (dt.datetime.now(dt.timezone.utc)-dt.datetime.fromisoformat(row["web_last_checked_at"])).days<7:
                    reports.append({"name":row["name"],"method":"html","skipped":"Blocage récent (7 jours)"}); continue
            except ValueError: pass
        try:
            def already_seen(url):
                item=conn.execute("SELECT outcome,checked FROM ppd_web_observations WHERE source=? AND url=?",(row["url"],url)).fetchone()
                if not item: return False
                # Known results are revisited after 30 days; new URLs get priority.
                return (dt.datetime.now(dt.timezone.utc)-dt.datetime.fromisoformat(item[1])).days<30
            result=webcollector.collect_catalog(row,fetch,canonical,genres,already_seen,per_source)
            stamp=now(); leads=[]
            for url,info in result["leads"]:
                lead={"url":url,"source":row["url"],"sources":[row["url"]],"first_seen":stamp,"last_seen":stamp,**info}
                enqueue(conn,lead); leads.append(lead); seen+=1
            with conn:
                conn.executemany("INSERT INTO ppd_web_observations VALUES (?,?,?,?) ON CONFLICT(source,url) DO UPDATE SET outcome=excluded.outcome,checked=excluded.checked",
                                 [(row["url"],url,outcome,stamp) for url,outcome in result["observations"]])
            synced_ok=True
            try: sent+=sync(conn,client)
            except RuntimeError as e: failures.append(str(e)); synced_ok=False
            try:
                web_result(client,row,result)
                if synced_ok:
                    for lead in leads: source_link(client,row["url"],"lead",lead["url"],"discovery",result["page"])
            except RuntimeError as e: failures.append(str(e))
            reports.append({"name":row["name"],"method":"html","collected":len(leads),"links_found":result["links_found"],"attempted":result["attempted"],"item_errors":result["item_errors"]})
        except (OSError,ValueError,RuntimeError) as e:
            failures.append(row["name"]+": "+problem(e))
            reports.append({"name":row["name"],"method":"html","error":problem(e)})
            try: web_result(client,row,error=e)
            except RuntimeError as e2: failures.append(str(e2))
    return {"collected":seen,"synced":sent,"errors":failures,"sources":reports}

def collect(conn, config, client, kind=None, web_only=False, per_source=6):
    seen=sent=0; failures=[]; reports=[]
    # When Supabase is available it is authoritative. Legacy local input is optional,
    # including as an explicit offline fallback.
    catalog=[]
    with conn:
        conn.execute("CREATE TABLE IF NOT EXISTS ppd_catalogue_cache (id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL)")
    try:
        catalog=source_rows(client)
        with conn:
            conn.execute("INSERT INTO ppd_catalogue_cache VALUES (1,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload",(json.dumps(catalog),))
    except RuntimeError as e:
        failures.append(str(e))
        cached=conn.execute("SELECT payload FROM ppd_catalogue_cache WHERE id=1").fetchone()
        if cached: catalog=json.loads(cached[0])
        if not config and not cached: return {"collected":0,"synced":0,"pending":conn.execute("SELECT count(*) FROM ppd_outbox_v3").fetchone()[0],"errors":failures,"sources":[]}
    by_url={r["url"]:r for r in catalog}
    for r in catalog:
        if r.get("feed_url"): by_url.setdefault(r["feed_url"],r)
    if config:
        data=json.loads(Path(config).read_text())
        if not isinstance(data,list) or not data: raise ValueError("Configuration RSS vide ou invalide")
        feeds=[(f,by_url.get(canonical(f["url"]))) for f in data]
    else:
        feeds=[(r,r) for r in catalog if r["state"]=="approved" and r["poll_enabled"] and (not kind or r["kind"]==kind)]
    feeds.sort(key=lambda pair: ((pair[1] or {}).get("kind")!="label",pair[0].get("name","")))
    if web_only: feeds=[]
    try: sent+=sync(conn,client)
    except RuntimeError as e: failures.append(str(e))
    def merge_web(rows):
        nonlocal seen,sent
        if not rows: return
        output=collect_web_sources(conn,client,rows,per_source)
        seen+=output["collected"]; sent+=output["synced"]
        failures.extend(output["errors"]); reports.extend(output["sources"])
    web_rows=[r for r in catalog if r["state"]=="approved" and r.get("web_enabled",False) and (not kind or r["kind"]==kind) and r["kind"] in {"label","media","festival"}] if not config else []
    merge_web([r for r in web_rows if r["kind"]=="label"])
    successful=set()
    for f,row in feeds:
        if row and row["state"]!="approved": continue
        name=f.get("name","RSS")
        try:
            feed_url,raw=fetch_feed((row or {}).get("feed_url") or f["url"])
            leads=list(parse_feed(raw,feed_url))
            for lead in leads: enqueue(conn,lead); seen+=1
        except Exception as e:
            failures.append(f"{name}: {problem(e)}")
            reports.append({"name":name,"error":problem(e)})
            try: feed_result(client,row,error=e)
            except RuntimeError as e2: failures.append(str(e2))
            continue
        synced_ok=True
        try: sent+=sync(conn,client)
        except RuntimeError as e: failures.append(str(e)); synced_ok=False
        try:
            feed_result(client,row,feed_url)
            if row and synced_ok:
                # The lead may be pending locally during a network failure. The separate
                # enrichment pass reconstructs missing provenance from remote leads.
                for lead in leads:
                    source_link(client,row["url"],"lead",lead["url"],"discovery",lead["url"])
        except RuntimeError as e: failures.append(str(e))
        reports.append({"name":name,"method":"rss","feed":feed_url,"collected":len(leads)})
        if row: successful.add(row["url"])
    merge_web([r for r in web_rows if r["kind"]!="label" and (web_only or r["url"] not in successful)])
    pending=conn.execute("SELECT count(*) FROM ppd_outbox_v3").fetchone()[0]
    return {"collected":seen,"synced":sent,"pending":pending,"errors":failures,"sources":reports}

SOURCE_HINTS={
    "label":r"\b(records?|recordings?|record label|label|disques?)\b",
    "festival":r"\bfestival\b",
    "media":r"\b(magazine|webzine|fanzine|radio|music blog|zine)\b"
}
SOCIAL={"facebook.com","instagram.com","youtube.com","youtu.be","spotify.com","apple.com","tiktok.com","soundcloud.com","twitter.com","x.com","bsky.app","linktr.ee","deezer.com"}

def host_key(url):
    host=(u.urlsplit(url).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host

class ArticleLinks(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True); self.scope=0; self.current=None; self.links=[]
    def handle_starttag(self,tag,attrs):
        if tag in {"article","main"}: self.scope+=1
        if tag=="a" and self.scope:
            a=dict(attrs)
            if a.get("href"): self.current=[a["href"],[]]
    def handle_data(self,data):
        if self.current: self.current[1].append(data)
    def handle_endtag(self,tag):
        if tag=="a" and self.current:
            self.links.append((self.current[0]," ".join(" ".join(self.current[1]).split())))
            self.current=None
        if tag in {"article","main"} and self.scope: self.scope-=1

def source_candidates(raw,article_url,catalog):
    parser=ArticleLinks(); parser.feed(raw.decode("utf-8",errors="replace"))
    known={}; excluded=set()
    for row in catalog:
        if row["state"]!="excluded": known.setdefault(host_key(row["url"]),[]).append(row)
        else: excluded.add(host_key(row["url"]))
    result={}
    for href,name in parser.links:
        try: url=canonical(u.urljoin(article_url,href))
        except (ValueError,TypeError): continue
        host=host_key(url)
        if host==host_key(article_url) or (host in excluded and host not in known) or any(host==x or host.endswith("."+x) for x in SOCIAL): continue
        if host in known:
            matches=known[host]
            exact=[r for r in matches if r["url"]==url]
            match=exact[0] if exact else matches[0] if len(matches)==1 else None
            if match:
                result[match["url"]]=(match["name"],match["kind"],True)
            continue
        if not name or len(name)>160: continue
        kind=next((k for k,pattern in SOURCE_HINTS.items() if re.search(pattern,name,re.I)),None)
        if not kind: continue
        # A labelled citation is evidence of a candidate, not approval. Preserve exact
        # link for review; do not reduce unrelated deep links to a shared hosting domain.
        result.setdefault(url,(name,kind,False))
        if len(result)>=25: break
    return result

def enrich_sources(client,limit):
    catalog=source_rows(client)
    # Visits only existing lead articles from approved source feeds; newly found sites
    # are not fetched. Nothing here changes the discovery's editorial status.
    by_feed={key:r for r in catalog if r["state"]=="approved" for key in (r["url"],r.get("feed_url"),r.get("web_url")) if key}
    rows=client.rows("ppd_vivier_leads",{"select":"url,source,sources,artist_key,sources_enriched_at,sources_enrichment_error","technical_state":"eq.ok","order":"sources_enriched_at.asc.nullsfirst,url.asc"})
    todo=[]; candidates=0; errors=[]; linked=0
    for lead in rows:
        feeds=set([lead["source"]]+(lead.get("sources") or []))
        found=[by_feed[x] for x in feeds if x in by_feed]
        # Backfill even previously enriched leads; newly assigned artist IDs get links.
        for r in found:
            source_link(client,r["url"],"lead",lead["url"],"discovery",lead["url"])
            if lead.get("artist_key"): source_link(client,r["url"],"artist",lead["artist_key"],"discovery",lead["url"])
        if lead.get("artist_key"):
            existing=client.rows(LINK_TABLE,{"select":"source_url,relation,evidence_url","entity_type":"eq.lead","entity_key":"eq."+lead["url"],"order":"source_url.asc,relation.asc"})
            for link in existing:
                source_link(client,link["source_url"],"artist",lead["artist_key"],link["relation"],link["evidence_url"])
        if not lead.get("sources_enriched_at") or lead.get("sources_enrichment_error"): todo.append((lead,found))
    processed=0
    for lead,found in todo[:limit]:
        if not found or host_key(lead["url"]) not in {host_key(url) for r in found for url in (r["url"],r.get("web_url") or r["url"],r.get("feed_url") or r["url"])}:
            errors.append({"url":lead["url"],"error":"Source d’article non reconnue; pas de visite automatique"})
            continue
        err=None
        try:
            final,raw=fetch(lead["url"])
            if host_key(final)!=host_key(lead["url"]): raise ValueError("Article redirigé vers un autre site")
            for url,(name,kind,known) in source_candidates(raw,final,catalog).items():
                if not known:
                    register_source(client,url,name,kind,"article-citation",lead["url"],lead.get("artist_key"),lead["url"],"label" if kind=="label" else "cited")
                    candidates+=1
                    catalog.append({"url":url,"name":name,"kind":kind,"state":"candidate"})
                else:
                    source_link(client,url,"lead",lead["url"],"cited",lead["url"])
                    if lead.get("artist_key"): source_link(client,url,"artist",lead["artist_key"],"cited",lead["url"])
                linked+=1
        except Exception as e:
            err=problem(e); errors.append({"url":lead["url"],"error":err})
        client.call("ppd_vivier_leads","PATCH",{"sources_enriched_at":now(),"sources_enrichment_error":err},{"url":"eq."+lead["url"]})
        processed+=1
    return {"processed":processed,"candidate_citations":candidates,"linked_citations":linked,"errors":errors}


def eligible(row, date):
    if row.get("technical_state","ok")!="ok" or row["editorial_status"]!="ready" or not row.get("artist_key") or not row.get("artist_name"): return False
    if not row.get("activity_evidence") or not row.get("activity_checked_at"): return False
    try: canonical(row["activity_evidence"])
    except ValueError: return False
    if row["activity_status"]=="inactive":
        return row.get("activity_kind") in {"disbanded","official-history"}
    if row["activity_status"]!="active" or row.get("activity_kind") not in {"new-release","concert","official-announcement"}: return False
    try:
        evidence=dt.date.fromisoformat(row["activity_date"])
        age=(date-evidence).days
        return -180<=age<=365 if row["activity_kind"]=="concert" else 0<=age<=365
    except (ValueError,TypeError): return False

def inventory(client,date):
    rows=client.rows("ppd_vivier_leads",{"select":"*","editorial_status":"eq.ready","technical_state":"eq.ok","order":"first_seen.asc,url.asc"})
    published={r["id"] for r in client.rows("ppd_artists",{"select":"id","order":"id.asc"})}
    all_excluded=published | EXCLUDED
    groups={"active":{},"inactive":{}}
    def excluded(k): return any(k==x or k.startswith(x+"-") for x in all_excluded)
    for row in rows:
        k=row.get("artist_key") or ""
        if eligible(row,date) and not excluded(k):
            groups[row["activity_status"]].setdefault(k,row)
    # Contradictory status must be resolved rather than counted in both reserves.
    for k in groups["active"].keys() & groups["inactive"].keys():
        del groups["active"][k]; del groups["inactive"][k]
    return groups

def status(groups):
    a,p=len(groups["active"]),len(groups["inactive"])
    return {"ready":a+p,"active":a,"heritage":p,"target":{"active":12,"heritage":2},
            "missing":{"active":max(0,12-a),"heritage":max(0,2-p)},
            "alert":a<=6 or p<=1}

def next_candidate(client,date):
    # A validated community suggestion takes precedence. Do not claim or publish it.
    suggestions=client.call("ppd_suggestions",query={"select":"id,artist_name","state":"eq.accepted","published_at":"is.null","order":"created_at.asc,id.asc","limit":1})
    if suggestions:
        return {"source":"community","suggestion":suggestions[0]}
    groups=inventory(client,date)
    kind="inactive" if date.weekday()==6 else "active"
    candidates=list(groups[kind].values())
    if not candidates: return {"source":"none","required_activity":kind}
    return {"source":"vivier","required_activity":kind,"candidate":candidates[0]}

def qualify(client, args):
    key=args.artist_key
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*",key): raise ValueError("artist_key doit être un identifiant PPD canonique")
    if any(key==x or key.startswith(x+"-") for x in EXCLUDED): raise ValueError("Artiste exclu")
    if client.call("ppd_artists",query={"select":"id","id":"eq."+key}): raise ValueError("Artiste déjà publié")
    row={"artist_key":key,"artist_name":args.artist_name,"editorial_status":"ready","activity_status":args.activity_status,
         "activity_date":args.activity_date,"activity_kind":args.activity_kind,"activity_evidence":canonical(args.evidence),"activity_checked_at":now()}
    if not eligible(row,today()): raise ValueError("Preuve d’activité/inactivité absente, périmée ou incohérente")
    result=client.call("ppd_vivier_leads","PATCH",row,{"url":"eq."+canonical(args.url),"editorial_status":"in.(raw,qualified,ready)","technical_state":"eq.ok"},prefer="return=representation")
    if len(result)!=1: raise RuntimeError("Piste absente, exclue, en quarantaine technique ou déjà publiée")
    return result[0]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config",help="Fichier INI privé (défaut : " + DEFAULT_CONFIG + ")")
    parser.add_argument("--db",help="Chemin SQLite (prioritaire sur le fichier INI)")
    sub=parser.add_subparsers(dest="command",required=True)
    c=sub.add_parser("collect"); c.add_argument("--feeds",help="Liste locale RSS optionnelle; défaut: catalogue Supabase")
    c.add_argument("--kind",choices=["label","media","festival"],help="Limiter temporairement à une catégorie")
    c.add_argument("--web-only",action="store_true",help="Ne collecter que les pages HTML/catalogues")
    c.add_argument("--per-source",type=int,default=6,help="Nombre de nouvelles pages détaillées HTML par source (défaut 6)")
    c.add_argument("--no-source-maintenance",action="store_true",help="Collecter sans qualifier ni tester les nouvelles sources")
    sub.add_parser("sync"); sub.add_parser("status"); sub.add_parser("next")
    sub.add_parser("quality-status"); sub.add_parser("sources-status")
    sub.add_parser("sources-list")
    probe=sub.add_parser("sources-probe"); probe.add_argument("--limit",type=int,default=15)
    auto=sub.add_parser("sources-qualify"); auto.add_argument("--limit",type=int,default=10); auto.add_argument("--force",action="store_true")
    enrich=sub.add_parser("sources-enrich"); enrich.add_argument("--limit",type=int,default=20)
    add=sub.add_parser("sources-add"); add.add_argument("--url",required=True); add.add_argument("--name",required=True)
    add.add_argument("--kind",choices=["label","media","festival","venue","platform","agenda","other"],required=True)
    add.add_argument("--origin",choices=["research","community","manual"],default="manual")
    add.add_argument("--lead-url"); add.add_argument("--artist-key"); add.add_argument("--evidence")
    add.add_argument("--relation",choices=["cited","label","primary","community"],default="cited")
    review=sub.add_parser("sources-review"); review.add_argument("--url",required=True); review.add_argument("--state",choices=["approved","excluded"],required=True)

    q=sub.add_parser("qualify"); q.add_argument("--url",required=True); q.add_argument("--artist-key",required=True)
    q.add_argument("--artist-name",required=True); q.add_argument("--activity-status",choices=["active","inactive"],required=True)
    q.add_argument("--activity-date"); q.add_argument("--activity-kind",required=True); q.add_argument("--evidence",required=True)
    args=parser.parse_args()
    try:
        config=load_config(args.config)
        client=Client(config)
        if args.command=="quality-status":
            print(json.dumps(quality_status(client),ensure_ascii=False)); return 0
        if args.command.startswith("sources-"):
            cmd=args.command
            if cmd=="sources-status": result=source_status(client)
            elif cmd=="sources-list": result=source_rows(client)
            elif cmd=="sources-probe": result=probe_sources(client,max(1,min(100,args.limit)))
            elif cmd=="sources-qualify": result=qualify_sources(client,max(1,min(100,args.limit)),force=args.force)
            elif cmd=="sources-enrich": result=enrich_sources(client,max(1,min(100,args.limit)))
            elif cmd=="sources-add": result={"url":register_source(client,args.url,args.name,args.kind,args.origin,args.lead_url,args.artist_key,args.evidence,args.relation)}
            else: result=source_review(client,args.url,args.state)
            print(json.dumps(result,ensure_ascii=False)); return 1 if result and isinstance(result,dict) and result.get("errors") else 0
        conn=db(resolve_db(args.db,config))
        if args.command=="collect":
            if args.feeds and (args.web_only or args.kind): raise ValueError("--feeds désigne une liste RSS; utiliser --kind ou --web-only sans --feeds")
            maintenance={} if args.feeds or args.web_only or args.no_source_maintenance else maintain_sources(client,args.kind)
            result=collect(conn,args.feeds,client,args.kind,args.web_only,max(1,min(30,args.per_source)))
            if maintenance: result["source_maintenance"]=maintenance
            print(json.dumps(result,ensure_ascii=False)); return 1 if result["errors"] or result["pending"] else 0
        if args.command=="sync": result={"synced":sync(conn,client)}
        elif args.command=="status": result=status(inventory(client,today()))
        elif args.command=="next": result=next_candidate(client,today())
        else: result=qualify(client,args)
        print(json.dumps(result,ensure_ascii=False)); return 0
    except Exception as e:
        print(str(e),file=sys.stderr); return 1

if __name__=="__main__": sys.exit(main())
