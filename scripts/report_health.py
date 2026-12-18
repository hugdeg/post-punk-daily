"""Publish one deduplicated incident, without exposing credentials to probe requests."""
import json, os, subprocess
from pathlib import Path
TITLE="Post-Punk Daily — surveillance automatique"
def gh(*args):
    return subprocess.check_output(["gh",*args],text=True).strip()
def main():
    report=json.loads(Path("monitoring/health.json").read_text())
    bad=[x for x in report["checks"] if x["status"] in ("broken","repairable")]
    opened=json.loads(gh("issue","list","--state","open","--search",TITLE+" in:title","--limit","30","--json","number,title,body"))
    existing=next((x for x in opened if x["title"]==TITLE),None)
    if bad:
        body="## Anomalies à vérifier\n\n"
        for x in bad:
            # URLs are public editorial destinations, not credentials.
            body+=f"- **{x['key']}** — {x['detail']} ({x['status']}) : {x['url']}\n"
        body+="\nUne erreur HTTP ne prouve pas à elle seule une suppression. Les réponses incertaines, limitations et blocages externes figurent dans le rapport GitHub Actions. Aucun lien éditorial ni visuel n’est remplacé automatiquement. Les ID Bandcamp vérifiés sont régénérés par le déploiement.\n"
        if existing:
            if existing["body"].strip()!=body.strip():gh("issue","edit",str(existing["number"]),"--body",body)
            print("PPD_HEALTH_INCIDENT",existing["number"])
        else:print("PPD_HEALTH_INCIDENT",gh("issue","create","--title",TITLE,"--body",body))
    elif existing:
        if report["summary"]["unknown"]:
            # Do not silently pronounce recovery when remote platforms could not be verified.
            historical={r.split("**")[1] for r in existing["body"].splitlines() if r.startswith("- **") and len(r.split("**"))>=3}
            unresolved=historical & {x["key"] for x in report["checks"] if x["status"]=="unknown"}
            if unresolved:
                print("PPD_HEALTH_INCIDENT_INCONCLUSIVE",existing["number"]);return
        gh("issue","close",str(existing["number"]),"--comment","Les anomalies signalées ne sont plus reproduites lors du dernier contrôle.")
        print("PPD_HEALTH_RECOVERED",existing["number"])
    if report["repair_artists"] and os.environ.get("ALLOW_REPAIR")=="true":
        for state in ("queued","in_progress"):
            runs=json.loads(gh("run","list","--workflow","pages.yml","--status",state,"--json","databaseId","--limit","1"))
            if runs:
                print("PPD_HEALTH_REPAIR_SKIPPED publication already scheduled");return
        gh("workflow","run","pages.yml","--ref","main")
        print("PPD_HEALTH_REPAIR_DISPATCHED",",".join(report["repair_artists"]))
if __name__=="__main__":main()
