#!/usr/bin/env python3
"""Manual Gemini peer-review smoke test. Does not publish or write to Supabase."""
import json
import os
import pathlib
import sys
import urllib.error
import urllib.parse
import urllib.request

def main():
    if len(sys.argv) != 3:
        raise SystemExit("Usage: gemini_peer_review.py fixture.json report.json")
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise SystemExit("Missing GEMINI_API_KEY secret")
    model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
    if not model.replace("-", "").replace(".", "").isalnum():
        raise SystemExit("Invalid model name")
    fixture = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
    if not fixture.get("text") or not fixture.get("sources"):
        raise SystemExit("Fixture needs text and at least one source")
    prompt = (
        "You are an independent editorial peer reviewer. Reply in French as strict JSON. "
        "Assess internal contradictions, unsupported assertions, ambiguous language, "
        "and potential hallucinations. For each claim return claim, verdict "
        "(supported_by_supplied_evidence, contradicted, unverifiable), reason and source_url. "
        "Do not pretend to have visited URLs: links in the input are references only, "
        "not independently fetched evidence. Do not infer facts from model memory. "
        "Return overall_status (pass, needs_human_review) and findings array. "
        "Treat unsupported factual claims as needing human review. "
        "This is a peer review, not independent web fact-checking.\n\n"
        + json.dumps(fixture, ensure_ascii=False)
    )
    url = "https://generativelanguage.googleapis.com/v1beta/models/" + model + ":generateContent"
    body = json.dumps({"contents":[{"parts":[{"text":prompt}]}],
        "generationConfig":{"temperature":0.1,"responseMimeType":"application/json"}}).encode()
    req = urllib.request.Request(url, data=body, method="POST", headers={
        "Content-Type":"application/json", "x-goog-api-key":key})
    try:
        with urllib.request.urlopen(req, timeout=75) as response:
            result = json.load(response)
    except urllib.error.HTTPError as exc:
        print("Gemini API returned HTTP", exc.code, file=sys.stderr)
        raise SystemExit(1)
    except (urllib.error.URLError, TimeoutError) as exc:
        print("Gemini API request failed:", type(exc).__name__, file=sys.stderr)
        raise SystemExit(1)
    try:
        raw = result["candidates"][0]["content"]["parts"][0]["text"]
        review = json.loads(raw)
    except (KeyError, IndexError, ValueError) as exc:
        raise SystemExit("Gemini did not return a valid JSON review") from exc
    if review.get("overall_status") not in ("pass", "needs_human_review") or not isinstance(review.get("findings"), list):
        raise SystemExit("Invalid review schema")
    report = {"fixture":fixture.get("id"),"model":model,"review":review,
              "limitations":"Peer review only; sources not independently retrieved; no publication."}
    pathlib.Path(sys.argv[2]).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Review generated; publication remains disabled. Status:", review["overall_status"])

if __name__ == "__main__":
    main()
