"""GitHub-hosted PPD collector. No permanent Supabase credential or public private-data artifact."""
import argparse, base64, gzip, json, os, sqlite3, sys, tempfile, time
from pathlib import Path
from urllib import request, parse
import vivier as v

WORKER="https://gyyhspebogiqwberxnid.supabase.co/functions/v1/ppd-vivier-worker"
AUD="ppd-vivier-worker:gyyhspebogiqwberxnid"
class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None
def http(url,headers,body=None):
    try:
        with request.build_opener(NoRedirect()).open(request.Request(url,headers=headers,data=body),timeout=45) as r:
            return json.loads(r.read(6_000_000))
    except Exception as e:
        raise RuntimeError("Requête sécurisée indisponible ("+type(e).__name__+(f" HTTP {e.code}" if hasattr(e,"code") else "")+")") from None
class GitHubClient(v.Client):
    def __init__(self):
        self._token=""; self._until=0
    def token(self):
        if time.monotonic()<self._until:return self._token
        url=os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"]
        p=parse.urlsplit(url)
        if p.scheme!="https" or not p.hostname or p.username or p.password: raise RuntimeError("Endpoint OIDC invalide")
        url+=("&" if p.query else "?")+parse.urlencode({"audience":AUD})
        r=http(url,{"Authorization":"Bearer "+os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"],"Accept":"application/json"})
        if not isinstance(r.get("value"),str):raise RuntimeError("Jeton OIDC absent")
        self._token=r["value"];self._until=time.monotonic()+180
        return self._token
    def operation(self,b):
        return http(WORKER,{"Authorization":"Bearer "+self.token(),"Content-Type":"application/json"},json.dumps(b,separators=(",",":")).encode())
    def call(self,path,method="GET",body=None,query=None,prefer=None):
        return self.operation({"path":path,"method":method,"body":body,"query":query or {},"prefer":prefer})["data"]

def restore(client,path):
    payload=client.operation({"action":"checkpoint-get"}).get("payload","")
    if not payload:return
    if len(payload)>4_000_000:raise RuntimeError("Checkpoint trop volumineux")
    import io
    with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(payload,validate=True))) as f:
        data=f.read(80_000_001)
    if len(data)>80_000_000 or not data.startswith(b"SQLite format 3\0"): raise RuntimeError("Checkpoint invalide")
    path.write_bytes(data)
    with sqlite3.connect(path) as check:
        if check.execute("PRAGMA quick_check").fetchone()[0]!="ok":raise RuntimeError("Checkpoint SQLite invalide")

def checkpoint(client,conn,path):
    snap=path.with_suffix(".snapshot")
    with sqlite3.connect(snap) as target:conn.backup(target)
    raw=snap.read_bytes(); snap.unlink()
    payload=base64.b64encode(gzip.compress(raw,compresslevel=6)).decode()
    if len(payload)>4_000_000:raise RuntimeError("Checkpoint trop volumineux, collecte à vérifier")
    if client.operation({"action":"checkpoint-save","payload":payload}).get("ok") is not True:raise RuntimeError("Checkpoint non confirmé")
def main():
    parser=argparse.ArgumentParser();parser.add_argument("--mode",choices=("check","collect"),default="collect");args=parser.parse_args()
    try:
        client=GitHubClient()
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"vivier.sqlite3"
            restore(client,path)
            if args.mode=="check":
                count=len(v.source_rows(client))
                print(f"Accès OIDC et Supabase vérifiés : {count} sources. Aucune collecte ni écriture.")
                return 0
            conn=v.db(path)
            try:
                maintenance=v.maintain_sources(client)
                result=v.collect(conn,None,client)
                stats=maintenance.get("qualification",{})
                probes=maintenance.get("rss_probe",{})
                print(f"Qualification : {stats.get('tested',0)} testée(s), {stats.get('approved',0)} approuvée(s). RSS : {probes.get('tested',0)} test(s).")
                print(f"Collecte : {result['collected']} observation(s), {result['synced']} synchronisée(s), {result['pending']} en attente, {len(result['errors'])} erreur(s) de source.")
                # Source errors are expected (e.g. robots refusals); surface a clear failure
                # only if observations remain unsynced or no source was processed successfully.
                if result["pending"] or not any("collected" in row for row in result["sources"]):
                    return 1
                return 0
            finally:
                try:checkpoint(client,conn,path)
                finally:conn.close()
    except Exception as e:
        # Never print token, private URLs, raw dataset or response body in public logs.
        print("Échec du collecteur sécurisé : "+type(e).__name__,file=sys.stderr)
        if isinstance(e,RuntimeError) and str(e).startswith(("Requête sécurisée indisponible","Checkpoint")):print(str(e),file=sys.stderr)
        return 1
if __name__=="__main__":sys.exit(main())
