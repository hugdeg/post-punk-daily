"""Small independent, read-only reachability check; no site scripts or audience events."""
import json
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone

BASE = "https://post-punk-daily.deghorain.com/"
LIMIT = 65536
TIMEOUT = 8

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def read(url):
    # No cookies or authentication, no redirects to other hosts.
    opener = urllib.request.build_opener(NoRedirect())
    request = urllib.request.Request(url, headers={
        "User-Agent": "PostPunkDaily-StaticFallback/1.0",
        "Accept-Encoding": "identity", "Cache-Control": "no-cache"})
    with opener.open(request, timeout=TIMEOUT) as response:
        if response.status != 200 or response.url != url:
            raise ValueError("unexpected HTTP response or URL")
        data = response.read(LIMIT + 1)
        if len(data) > LIMIT:
            raise ValueError("response exceeds bound")
        return data

def robots(data):
    lines = {line.strip() for line in data.decode("utf-8").splitlines()}
    return {"User-agent: *", "Sitemap: " + BASE + "sitemap.xml"} <= lines

def catalogue(data):
    ids = json.loads(data)
    return (isinstance(ids, list) and bool(ids)
            and all(isinstance(x, str) and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", x) for x in ids)
            and len(set(ids)) == len(ids))

def check(fetch=read):
    results = {}
    for path, validate in (("robots.txt", robots), ("data/artists.json", catalogue)):
        try:
            results[path] = "ok" if validate(fetch(BASE + path)) else "content_anomaly"
        except urllib.error.HTTPError as error:
            results[path] = "http_" + str(error.code)
        except (UnicodeError, ValueError, TypeError):
            results[path] = "content_anomaly"
        except (OSError, urllib.error.URLError):
            results[path] = "indeterminate"
    state = ("reachable" if all(r == "ok" for r in results.values())
             else "local_anomaly" if any(r not in ("ok", "indeterminate") for r in results.values())
             else "indeterminate")
    return {"utc": datetime.now(timezone.utc).isoformat(),
            "scope": "static resources from this probe only", "state": state, "results": results}

if __name__ == "__main__":
    report = check()
    print(json.dumps(report, ensure_ascii=False))
    raise SystemExit({"reachable": 0, "local_anomaly": 1, "indeterminate": 2}[report["state"]])
