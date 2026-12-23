#!/usr/bin/env python3
"""Independent daily public report check. No private records or AI."""
import datetime as dt
import json
import sys
import urllib.request
URL = 'https://raw.githubusercontent.com/hugdeg/post-punk-daily/ppd-rss-report/discovery-report.json'
UTC = dt.timezone.utc

def check(report, now):
    if not isinstance(report, dict):
        return False, 'invalid report'
    try:
        stamp = dt.datetime.fromisoformat(report['generated_at'].replace('Z','+00:00')).astimezone(UTC)
        earliest = now.replace(hour=4,minute=15,second=0,microsecond=0)
        if now < earliest: earliest -= dt.timedelta(days=1)
        if stamp < earliest: return False, 'daily report stale'
        if stamp > now + dt.timedelta(minutes=5): return False, 'future timestamp'
        if not any(s.get('status')=='ok' for s in report['sources']): return False, 'no successful RSS source'
        if not isinstance(report['watch'],list) or not isinstance(report['watch_sources'],list): return False, 'watch report absent'
        if not any(s.get('status')=='ok' for s in report['watch_sources']): return False, 'no successful agenda source'
        return True, 'daily report current'
    except (ValueError,TypeError,KeyError,AttributeError): return False, 'invalid report'

def main():
    try:
        req=urllib.request.Request(URL,headers={'User-Agent':'Post-Punk-Daily/1.0 watchdog'})
        with urllib.request.urlopen(req,timeout=20) as res:
            if res.geturl()!=URL: raise ValueError('unexpected redirect')
            body=res.read(400001)
            if len(body)>400000: raise ValueError('oversized report')
        ok,msg=check(json.loads(body),dt.datetime.now(UTC))
    except Exception as e:
        ok,msg=False,'report unavailable: '+type(e).__name__
    print(msg)
    return 0 if ok else 1

if __name__=='__main__': sys.exit(main())
