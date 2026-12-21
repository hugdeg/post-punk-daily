"""Expose only the build-time lock in the authenticated admin shell.
No secret/auth state is read from GitHub and no capability is activated.
"""
from pathlib import Path
import re
def readiness(workflow):
    return "locked" if re.search(r"(?m)^    if: >-\s*\n      false &&\s*$",workflow) else "unknown"
def inject(html, state):
    original='data-dispatch-lock="unknown"'
    if html.count(original)!=1:
        raise ValueError("Missing or repeated admin status placeholder")
    return html.replace(original,'data-dispatch-lock="'+state+'"')
if __name__=="__main__":
    assert readiness("    if: >-\n      false &&\n      something")=="locked"
    assert readiness("    if: live == true")=="unknown"
    path=Path("public/analytics/index.html")
    workflow=Path(".github/workflows/social-publications.yml").read_text(encoding="utf-8")
    state=readiness(workflow)
    path.write_text(inject(path.read_text(encoding="utf-8"),state),encoding="utf-8")
    print("Admin build-time publication lock:",state)
