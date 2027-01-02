import re
"""WCAG A/AA automated and keyboard regression checks on local deployment.
All third-party HTTP requests are intercepted; no actual logins, votes or analytics.
"""
import base64, json, os, sys
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from threading import Thread
from functools import partial
from playwright.sync_api import sync_playwright, expect
AXE = Path(sys.argv[1]).read_text()
root=Path("public").resolve()
ids=json.loads((root/"data/artists.json").read_text())
server=ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=str(root)))
Thread(target=server.serve_forever,daemon=True).start()
base=f"http://127.0.0.1:{server.server_port}/"
png=base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/r9sAAAAASUVORK5CYII=")
fixture_id="00000000-0000-4000-8000-000000000001"
results=[]
def mock(route):
    req=route.request
    if "supabase.co" in req.url:
        headers={"Access-Control-Allow-Origin":"*","Access-Control-Allow-Headers":"*","Access-Control-Allow-Methods":"GET,POST,OPTIONS"}
        data={}
        if req.method=="OPTIONS": return route.fulfill(status=204,headers=headers)
        try: body=req.post_data_json or {}
        except: body={}
        if "/ppd-community" in req.url:
            data={"results":[{"artist_id":ids[0],"likes":1,"mixed":0,"dislikes":0}],"comments":[],"votes":[]}
        elif "/auth/v1/token" in req.url:
            if "grant_type=refresh_token" in req.url:
                assert body["refresh_token"]=="synthetic-refresh"
                data={"access_token":"synthetic-mfa-fixture","refresh_token":"synthetic-refresh","expires_in":3600}
            else: data={"access_token":"synthetic-fixture-not-a-real-token"}
        elif "/challenge" in req.url:
            data={"id":fixture_id}
        elif "/verify" in req.url:
            data={"access_token":"synthetic-mfa-fixture","refresh_token":"synthetic-refresh","expires_in":3600}
        elif "/ppd-analytics-admin" in req.url:
            action=body.get("action")
            if action=="auth-status":
                data={"aal2":req.headers.get("authorization")=="Bearer synthetic-mfa-fixture","factors":[{"id":fixture_id,"factor_type":"totp","friendly_name":"Fixture"}]}
            elif action=="report":
                data={"totals":{"sessions":1,"pages":1,"views":1,"votes":1,"likes":1,"pending":0},"daily":[],"artists":[{"id":ids[0],"views":1,"votes":1,"likes":1}],"sources":[{"label":"direct","value":1}],"devices":[],"platforms":[],"shares":[],"navigation":[],"filters":[]}
            elif action=="photo-rights":
                assert req.method=="POST" and req.headers.get("authorization")=="Bearer synthetic-mfa-fixture"
                data={"revision":"a"*40,"photos":[{"artist_id":"synthetic-artist","name":"Photo fictive","role":"primary","state":"unconfirmed","url":"https://example.invalid/photo.jpg","source":"https://example.invalid/source","credit":"Crédit fictif","facebook":False}]}
            elif action=="vivier":
                assert req.method=="POST" and req.headers.get("authorization")=="Bearer synthetic-mfa-fixture"
                data={"summary":{"ready":1,"active":1,"heritage":0,"target":{"active":12,"heritage":2},"alert":True,"total":3,"raw_ok":1,"quarantined":1,"published":0},"candidates":[{"artist_key":"synthetic-vivier","artist_name":"Artiste vivier fictif","activity_status":"active","activity_kind":"new-release","activity_date":"2026-12-19","activity_evidence":"https://example.invalid/proof","genres":["post-punk"],"source":"Label fictif","url":"https://example.invalid/release"}],"other_leads":[{"category":"pending","reason":"unqualified","title":"Piste brute fictive","source":"Label fictif","url":"https://example.invalid/raw"},{"category":"quarantine","reason":"access_challenge","title":"Piste en quarantaine fictive","url":"https://example.invalid/quarantine"}]}
            elif action=="vivier-qualification-batch":
                assert req.headers.get("authorization")=="Bearer synthetic-mfa-fixture"
                data={"date":"2026-12-29","excluded":[],"leads":[{"url":"https://example.invalid/raw","title":"Piste brute fictive","activity_checked_at":None}]}
            elif action=="vivier-next":
                assert req.headers.get("authorization")=="Bearer synthetic-mfa-fixture"
                data={"source":"community","date":"2030-01-01","suggestion":{"artist_name":"Proposition prioritaire fictive","artist_url":"https://example.invalid/artist"}}
            elif action=="vivier-qualification-import":
                assert req.headers.get("authorization")=="Bearer synthetic-mfa-fixture" and body["confirm"] is True
                data={"saved":1,"outcomes":[{"url":"https://example.invalid/raw","decision":"defer","saved":True,"reason":"Preuves insuffisantes"}]}
            elif action=="vivier-run-status":
                assert req.method=="POST" and req.headers.get("authorization")=="Bearer synthetic-mfa-fixture"
                data={"active":False,"run":None}
            elif action=="vivier-run-start":
                assert req.method=="POST" and req.headers.get("authorization")=="Bearer synthetic-mfa-fixture"
                data={"accepted":True,"previous_id":None}
            elif action=="comments": data={"comments":[]}
            elif action=="publications": data={"publications":[{"artist_id":"synthetic-artist","artist_name":"Publication fictive","discovery_date":"2026-12-19","network":"whatsapp","message":"Message de test","state":"manual","attempts":0,"updated_at":"2026-12-19T10:00:00Z"}],"more":False}
            elif action=="suggestions": data={"suggestions":[{"id":"first","artist_name":"Premier validé","nickname":"PunkFan1","state":"accepted","created_at":"2026-12-19T10:00:00Z","decision_at":"2026-12-19T11:00:00Z"},{"id":"second","artist_name":"Second validé","nickname":"PunkFan2","state":"accepted","created_at":"2026-12-18T10:00:00Z","decision_at":"2026-12-19T12:00:00Z"},{"id":fixture_id,"artist_name":"Fixture group","nickname":"PunkFan","state":"awaiting_validation","checked_at":"2026-12-19T10:00:00Z","review":{"artist":"Fixture group","origin":"Rennes","style":"Post-punk","description":"Fiche de test","listen_url":"https://example.invalid/listen","sources":["https://example.invalid/source"]}}]}
            else: raise AssertionError("Unexpected synthetic admin operation")
        elif "/rest/v1/ppd_project_tasks" in req.url:
            assert req.method=="GET" and req.headers.get("authorization")=="Bearer synthetic-mfa-fixture"
            data=[
                {"id":1,"task_code":"PI-001","chantier":"Pilotage","title":"Action fictive\nHistorique long fictif","action_summary":"Valider le test","action_owner":"human","status":"a_faire","priority":"P1","due_date":None,"evidence_url":"https://example.invalid/proof"},
                {"id":2,"task_code":"V2-001","chantier":"V2","title":"Idée fictive","status":"plus_tard","priority":"V2","due_date":None,"evidence_url":None},
                {"id":3,"task_code":"PI-002","chantier":"Pilotage","title":"Action obsolète fictive","action_owner":"system","status":"obsolete","priority":"P0","due_date":None,"evidence_url":None},
                {"id":4,"task_code":"VM-001","chantier":"Veille musicale","title":"Action système fictive","action_summary":"Qualifier les pistes","action_owner":"system","status":"en_cours","priority":"P0","due_date":None,"evidence_url":None},
                {"id":5,"task_code":"PL-001","chantier":"Playlists","title":"Action planifiée fictive","action_summary":"Connecter le compte","action_owner":"human","status":"a_faire","priority":"P1","due_date":"2099-12-30","evidence_url":None},
                {"id":6,"task_code":"PI-003","chantier":"Pilotage","title":"Action non attribuée fictive","status":"a_faire","priority":"P2","due_date":None,"evidence_url":None},
                {"id":7,"task_code":"MR-001","chantier":"Multiréseaux","title":"Facebook — suivre la page officielle de Groupe fictif depuis Post-Punk Daily [FB-FOLLOW:groupe-fictif]","status":"a_faire","priority":"P2","due_date":None,"evidence_url":None}
            ]
        elif "/rest/v1/ppd_project_task_history" in req.url:
            assert req.method=="GET" and req.headers.get("authorization")=="Bearer synthetic-mfa-fixture"
            data=[]
        return route.fulfill(status=200,headers=headers,content_type="application/json",body=json.dumps(data))
    if req.resource_type=="document":
        return route.fulfill(status=200,content_type="text/html",body='<!doctype html><html lang="fr"><head><title>Lecteur simulé</title></head><body><main>Lecteur simulé</main></body></html>')
    return route.fulfill(status=200,content_type="image/png",body=png)
def new_page(browser,width,shared=False):
    options={"viewport":{"width":width,"height":900},"locale":"fr-FR","timezone_id":"Europe/Paris","reduced_motion":"reduce"}
    p=browser.new_context(**options).new_page() if shared else browser.new_page(**options)
    p.route("https://**/*",mock)
    return p
def axe(page,name):
    if not page.evaluate("typeof axe !== 'undefined'"):
        page.evaluate(AXE)
    value=page.evaluate("""async()=>await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']},resultTypes:['violations','incomplete','passes']})""")
    violations=[{"id":x["id"],"impact":x.get("impact"),"nodes":[{"target":n["target"],"summary":n.get("failureSummary","")} for n in x["nodes"]]} for x in value["violations"]]
    results.append({"view":name,"passes":len(value["passes"]),"violations":violations,"manual_review":[x["id"] for x in value["incomplete"]]})
    print("PPD_A11Y",name,"passes",len(value["passes"]),"violations",len(violations),"manual",len(value["incomplete"]),flush=True)
    for x in violations:
        print("PPD_A11Y_VIOLATION",name,x["id"],x["impact"],json.dumps(x["nodes"][:3],ensure_ascii=False),flush=True)
def reflow(p,name):
    sizes=p.evaluate("()=>({scroll:document.documentElement.scrollWidth,width:document.documentElement.clientWidth})")
    assert sizes["scroll"]<=sizes["width"]+1, f"Horizontal overflow {name}: {sizes}"
def press(p,locator,key="Enter"):
    locator.focus();p.keyboard.press(key)
def focused(p,selector):
    assert p.evaluate("(sel)=>document.activeElement.matches(sel)",selector), "Focus missing: "+selector
try:
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        for width in (320,390,1280):
            p=new_page(browser,width)
            p.goto(base,wait_until="networkidle")
            expect(p.locator("#ppd-facebook-page")).to_be_visible()
            expect(p.locator("#ppd-facebook-page")).to_have_attribute("href","https://www.facebook.com/1480505201818687")
            expect(p.locator("#ppd-facebook-page")).to_have_attribute("rel","noopener noreferrer")
            expect(p.locator("#ppd-deezer-playlist")).to_be_visible()
            expect(p.locator("#ppd-deezer-playlist")).to_have_attribute("href","https://www.deezer.com/playlist/16120901463")
            expect(p.locator("#ppd-whatsapp-channel")).to_be_visible()
            expect(p.locator("#ppd-whatsapp-channel")).to_have_attribute("href","https://whatsapp.com/channel/0029Vb9dXuVFCCoLiP47dX1d")
            expect(p.locator("#ppd-whatsapp-channel")).to_have_attribute("rel","noopener noreferrer")
            expect(p.locator(".ppd-reaction").first).to_be_visible()
            reflow(p,f"journal {width}")
            p.keyboard.press("Tab");focused(p,".skip-link")
            p.keyboard.press("Enter");focused(p,"#heading")
            if width<=760:
                menu=p.locator("#menu-toggle");press(p,menu)
                expect(menu).to_have_attribute("aria-expanded","true")
                reflow(p,f"menu {width}")
                axe(p,f"journal menu {width}")
                p.keyboard.press("Escape");focused(p,"#menu-toggle")
                expect(menu).to_have_attribute("aria-expanded","false")
            else: axe(p,"journal desktop")
            panel=p.locator("#ppd-suggestion-panel")
            expect(panel).to_be_visible()
            press(p,panel.locator("summary"))
            expect(p.locator("#ppd-suggestion-name")).to_be_visible()
            reflow(p,f"proposition ouverte {width}");axe(p,f"proposition ouverte {width}")
            press(p,panel.locator("summary"))
            expect(p.locator("#ppd-suggestion-name")).to_be_hidden()
            settings=p.locator("#ppd-audience-settings");press(p,settings);focused(p,"#ppd-audience-panel")
            press(p,p.locator("#ppd-audience-no"));focused(p,"#ppd-audience-settings")
            card=p.locator("#"+ids[0])
            vote=card.locator(".ppd-reaction").first;press(p,vote)
            expect(vote).to_have_attribute("aria-pressed","true");focused(p,"#"+ids[0]+" .ppd-reaction")
            expect(card.locator(".ppd-status")).to_contain_text("Réaction enregistrée")
            details=card.locator(".ppd-details-toggle");press(p,details)
            expect(details).to_have_attribute("aria-expanded","true")
            p.keyboard.press("Tab");focused(p,"#"+ids[0]+" .ppd-known input")
            p.keyboard.press("Space")
            p.keyboard.press("Tab");focused(p,"#"+ids[0]+" textarea")
            p.keyboard.type("Commentaire fictif")
            axe(p,f"avis ouvert {width}")
            p.keyboard.press("Tab");focused(p,"#"+ids[0]+" .ppd-detail-save")
            p.keyboard.press("Enter");expect(details).to_have_attribute("aria-expanded","false");focused(p,"#"+ids[0]+" .ppd-details-toggle")
            expect(card.locator("iframe")).to_have_attribute("title",__import__("re").compile(".+"))
            expect(p.locator("#cards iframe[inert],.ppd-player-select")).to_have_count(0)
            axe(p,f"lecteurs affichés {width}")
            reflow(p,f"lecteurs affichés {width}")
            if width<=760: press(p,p.locator("#menu-toggle"))
            p.locator("#q").fill("ppd-fixture-no-result")
            expect(p.locator("#count")).to_contain_text("0")
            p.locator("#q").fill("")
            expect(p.locator("#cards article")).to_have_count(len(ids))
            # The walkthrough covers the actual discovery UI, without changing filters or votes.
            p.locator("#ppd-tour-open").click()
            expect(p.locator("#ppd-tour-title")).to_have_text("Faites connaissance avec le groupe")
            focused(p,"#ppd-tour-title")
            expect(p.locator(".ppd-discovery-summary.ppd-tour-highlight")).to_have_count(1)
            reflow(p,f"guide {width}");axe(p,f"guide {width}")
            for step in range(2,7):
                p.locator("#ppd-tour-next").click()
                expect(p.locator("#ppd-tour-progress")).to_have_text(f"Étape {step} sur 6")
                expect(p.locator(".ppd-tour-highlight")).to_have_count(1)
            expect(p.locator("#ppd-tour-title")).to_have_text("Partagez une découverte")
            expect(p.locator("#ppd-tour-next")).to_have_text("Terminer")
            p.locator("#ppd-tour-back").click()
            expect(p.locator("#ppd-tour-title")).to_have_text("Donnez votre avis")
            p.locator("#ppd-tour-next").click()
            p.locator("#ppd-tour-next").click()
            expect(p.locator("#ppd-tour")).to_be_hidden()
            expect(p.locator(".ppd-tour-highlight")).to_have_count(0)
            focused(p,"#ppd-tour-open")
            p.locator("#ppd-tour-open").click()
            p.keyboard.press("Escape")
            expect(p.locator("#ppd-tour")).to_be_hidden()
            # Current public navigation intentionally exposes discoveries only.
            if width<=760 and p.locator("#menu-toggle").get_attribute("aria-expanded")=="false": p.locator("#menu-toggle").click()
            expect(p.locator('#nav [data-page="albums"]')).to_have_count(0)
            expect(p.locator('#nav [data-page="concerts"]')).to_have_count(0)
            p.locator('#nav [data-page="all"]').click()
            expect(p.locator("#ppd-tour-open")).to_be_visible()
            p.locator(".ppd-home-link").click()
            expect(p.locator('#nav [data-page="all"]')).to_have_attribute("aria-pressed","true")
            expect(p.locator("#cards article")).to_have_count(len(ids))
            expect(p.locator("#ppd-tour-open")).to_be_visible()
            p.close()
        for path,name in [("artistes/"+ids[0]+"/","fiche artiste"),("sources/","sources"),("confidentialite/","confidentialité"),("analytics/","administration connexion")]:
            p=new_page(browser,390,shared=path=="analytics/");p.goto(base+path,wait_until="networkidle")
            reflow(p,name);axe(p,name)
            if path!="analytics/":
                expect(p.locator("#ppd-facebook-page")).to_be_visible()
                expect(p.locator("#ppd-facebook-page")).to_have_attribute("href","https://www.facebook.com/1480505201818687")
            if path.startswith("artistes/"):
                expect(p.locator("#ppd-whatsapp-channel")).to_be_visible()
                expect(p.locator("#ppd-whatsapp-channel")).to_have_attribute("href","https://whatsapp.com/channel/0029Vb9dXuVFCCoLiP47dX1d")
                expect(p.locator("#ppd-tour-open")).to_be_hidden()
                p.locator(".ppd-home-link").click()
                expect(p.locator("#cards article")).to_have_count(len(ids))
                expect(p.locator("#ppd-tour-open")).to_be_visible()
            if path=="analytics/":
                p.locator("#email").fill("fixture@example.invalid");p.locator("#password").fill("synthetic-not-a-password")
                p.locator("#loginForm button").click();expect(p.locator("#mfaCode")).to_be_visible()
                focused(p,"#mfaCode");axe(p,"administration MFA simulée")
                assert p.evaluate("localStorage.getItem('ppd-admin-session-v1')") is None
                p.locator("#mfaCode").fill("123456");p.locator("#mfaForm button").click()
                expect(p.locator("#dash")).to_be_visible();focused(p,"#dash h1")
                expect(p.locator(".admin-rubric[open]")).to_have_count(1)
                expect(p.locator("#myActionList")).to_contain_text("Valider le test")
                expect(p.locator("#vivierList")).to_be_hidden()
                reflow(p,"administration rubriques repliées");axe(p,"administration rubriques repliées")
                p.locator("#rubric-vivier").focus();p.keyboard.press("Enter")
                expect(p.locator("#vivierList")).to_be_visible()
                p.keyboard.press("Space");expect(p.locator("#vivierList")).to_be_hidden()
                p.locator('nav a[href="#vivier"]').click()
                expect(p.locator("#vivierList")).to_be_visible()
                p.locator("#rubricCloseAll").click()
                expect(p.locator(".admin-rubric[open]")).to_have_count(0)
                p.locator("#rubricOpenAll").click()
                expect(p.locator(".admin-rubric[open]")).to_have_count(12)
                expect(p.locator("#suggestionList")).to_contain_text("PunkFan")
                expect(p.get_by_role("button",name="Valider et ajouter en fin de file")).to_be_enabled()
                expect(p.locator("#suggestionList article").nth(0)).to_contain_text("Premier validé")
                expect(p.locator("#suggestionList article").nth(0)).to_contain_text("Position 1")
                expect(p.locator("#suggestionList article").nth(1)).to_contain_text("Second validé")
                expect(p.locator("#suggestionList article").nth(1)).to_contain_text("Position 2")
                expect(p.locator("#photoRightsList")).to_contain_text("Photo fictive")
                expect(p.locator("#vivierList")).to_contain_text("Artiste vivier fictif")
                p.locator("#vivierQualify").click()
                expect(p.locator("#vivierBatchPrompt")).to_have_value(re.compile(".*Piste brute fictive", re.S))
                p.locator("#vivierBatchResult").fill('[{"url":"https://example.invalid/raw","decision":"defer","reason":"Preuves insuffisantes"}]')
                p.locator("#vivierBatchPreview").click()
                expect(p.locator("#vivierBatchReview")).to_contain_text("Preuves insuffisantes")
                p.locator("#vivierBatchConfirm").check()
                p.locator("#vivierBatchSave").click()
                expect(p.locator("#vivierEditorialStatus")).to_contain_text("1 / 1")
                p.locator("#vivierNext").click()
                expect(p.locator("#vivierProposalResult")).to_contain_text("Proposition prioritaire fictive")
                expect(p.locator("#vivierLaunch")).to_be_enabled()
                p.locator("#vivierLaunch").click()
                expect(p.locator("#vivierRunStatus")).to_contain_text("Lancement accepté")
                expect(p.locator("#vivierLaunch")).to_be_disabled()
                expect(p.locator("#vivierList").get_by_role("link",name="Preuve d’activité")).to_have_attribute("href","https://example.invalid/proof")
                p.locator("#vivierFilter").select_option("inactive")
                expect(p.locator("#vivierList")).not_to_contain_text("Artiste vivier fictif")
                expect(p.locator("#vivierList")).to_contain_text("Aucun artiste qualifié")
                p.locator("#vivierFilter").select_option("pending")
                expect(p.locator("#vivierList")).to_contain_text("Piste brute fictive")
                expect(p.locator("#vivierList")).not_to_contain_text("Artiste vivier fictif")
                p.locator("#vivierFilter").select_option("quarantine")
                expect(p.locator("#vivierList")).to_contain_text("Piste en quarantaine fictive")
                expect(p.locator("#vivierList")).to_contain_text("Accès bloqué ou challenge")
                p.locator("#vivierFilter").select_option("all")
                expect(p.locator("#publicationList")).to_contain_text("Publication fictive")
                expect(p.get_by_role("button",name="Marquer partagé")).to_be_enabled()
                expect(p.locator("#projectTasks")).to_contain_text("Action fictive")
                expect(p.locator("#projectTasks")).to_contain_text("Idée fictive")
                expect(p.locator("#projectTasks .project-evidence")).to_have_attribute("href","https://example.invalid/proof")
                # Human interventions appear first, with concise text and no technical history.
                expect(p.locator("#myActionStatus")).to_contain_text("2 interventions")
                expect(p.locator("#myActionList")).to_contain_text("Valider le test")
                expect(p.locator("#myActionList")).to_contain_text("Suivre Groupe fictif")
                expect(p.locator("#myActionList")).not_to_contain_text("Historique long fictif")
                expect(p.locator("#myActionList")).not_to_contain_text("Qualifier les pistes")
                expect(p.locator("#myActionList")).not_to_contain_text("Connecter le compte")
                expect(p.locator("#myPlannedActions")).to_contain_text("Connecter le compte")
                expect(p.locator("#myActionCounts .action-count-system strong")).to_have_text("1")
                expect(p.locator("#myActionCounts .action-count-unknown strong")).to_have_text("1")
                expect(p.locator("#projectStatusFilter")).to_have_value("active")
                expect(p.locator("#project-group-human")).to_be_visible()
                expect(p.locator("#project-group-system")).to_be_visible()
                expect(p.locator("#project-group-unclassified")).to_be_visible()
                expect(p.locator("#project-task-2")).to_be_hidden()
                expect(p.locator("#project-task-3")).to_be_hidden()
                p.locator("#projectOwnerFilter").select_option("system")
                expect(p.locator("#project-group-human")).to_be_hidden()
                expect(p.locator("#project-task-4")).to_be_visible()
                p.locator("#projectOwnerFilter").select_option("")
                p.locator("#projectStatusFilter").select_option("plus_tard")
                expect(p.locator("#project-task-1")).to_be_hidden()
                expect(p.locator("#project-task-2")).to_be_visible()
                p.locator("#projectStatusFilter").select_option("obsolete")
                expect(p.locator("#project-task-2")).to_be_hidden()
                expect(p.locator("#project-task-3")).to_be_visible()
                p.locator("#projectStatusFilter").select_option("")
                p.locator("#projectPriorityFilter").select_option("P1")
                expect(p.locator("#project-task-1")).to_be_visible()
                expect(p.locator("#project-task-3")).to_be_hidden()
                p.locator("#projectPriorityFilter").select_option("")
                p.locator("#projectAreaFilter").select_option("Pilotage")
                expect(p.locator("#project-task-2")).to_be_hidden()
                p.locator("#projectAreaFilter").select_option("")
                p.locator("#projectSearch").fill("PI-001")
                expect(p.locator("#project-task-1")).to_be_visible()
                expect(p.locator("#project-task-3")).to_be_hidden()
                # Top action opens its actual detailed card and resets filters.
                p.locator("#rubric-project").click()
                expect(p.locator("#projectTasks")).to_be_hidden()
                p.get_by_role("button",name="Détails : Valider le test").click()
                expect(p.locator("#projectTasks")).to_be_visible()
                task=p.locator("#project-task-1")
                expect(task).to_have_attribute("open","")
                focused(p,"#project-task-1 summary")
                status=task.get_by_label("Statut PI-001",exact=True)
                save=task.get_by_role("button",name="Enregistrer",exact=True)
                expect(save).to_be_disabled()
                status.select_option("obsolete")
                expect(save).to_be_enabled()
                expect(task.locator(".project-review")).to_contain_text("Obsolète")
                task.get_by_role("button",name="Annuler").click()
                expect(status).to_have_value("a_faire")
                expect(save).to_be_disabled()
                owner=task.get_by_label("Responsable PI-001",exact=True)
                owner.select_option("system")
                expect(save).to_be_enabled()
                task.get_by_role("button",name="Annuler").click()
                expect(owner).to_have_value("human")
                short=task.get_by_label("Intitulé court PI-001",exact=True)
                short.fill("Autre intitulé")
                expect(save).to_be_enabled()
                task.get_by_role("button",name="Annuler").click()
                expect(short).to_have_value("Valider le test")
                expect(save).to_be_disabled()
                reflow(p,"administration tableau de bord");axe(p,"administration tableau de bord simulé")
                stored=p.evaluate("JSON.parse(localStorage.getItem('ppd-admin-session-v1'))")
                assert stored["refresh_token"]=="synthetic-refresh" and "password" not in stored and "code" not in stored
                p.locator("#rubric-vivier").click()
                expect(p.locator("#vivierList")).to_be_hidden()
                p.wait_for_function("JSON.parse(localStorage.getItem('ppd-admin-rubrics-v1')).vivier === false")
                # Remove the current anchor before testing the remembered state.
                p.evaluate("history.replaceState(null,'',location.pathname)")
                p.reload(wait_until="networkidle")
                expect(p.locator("#dash")).to_be_visible()
                expect(p.locator("#myActionList")).to_contain_text("Valider le test")
                expect(p.locator("#vivierList")).to_be_hidden()
                expect(p.locator("#projectTasks")).to_be_visible()
                p.goto(base+"analytics/#vivier",wait_until="networkidle")
                expect(p.locator("#vivierList")).to_be_visible()
                print("PASS independent rubrics, keyboard disclosure, expand/collapse all, deep links, action shortcuts and persisted layout",flush=True)
                tab=p.context.new_page();tab.route("https://**/*",mock);tab.goto(base+"analytics/",wait_until="networkidle")
                expect(tab.locator("#dash")).to_be_visible()
                expect(tab.locator("#login")).to_be_hidden()
                tab.evaluate("()=>{const s=JSON.parse(localStorage.getItem('ppd-admin-session-v1'));s.expiresAt=Date.now()-1;localStorage.setItem('ppd-admin-session-v1',JSON.stringify(s))}")
                tab.reload(wait_until="networkidle");expect(tab.locator("#dash")).to_be_visible()
                assert tab.evaluate("JSON.parse(localStorage.getItem('ppd-admin-session-v1')).expiresAt > Date.now()+60000")
                tab.locator("#logout").click();expect(tab.locator("#login")).to_be_visible()
                expect(p.locator("#login")).to_be_visible();expect(p.locator("#dash")).to_be_hidden()
                assert p.evaluate("localStorage.getItem('ppd-admin-session-v1')") is None
                tab.close()
                p.reload(wait_until="networkidle");expect(p.locator("#login")).to_be_visible()
                p.locator("#rememberSession").uncheck()
                p.locator("#email").fill("fixture@example.invalid");p.locator("#password").fill("synthetic-not-a-password")
                p.locator("#loginForm button").click();expect(p.locator("#mfaCode")).to_be_visible()
                p.locator("#mfaCode").fill("123456");p.locator("#mfaForm button").click();expect(p.locator("#dash")).to_be_visible()
                assert p.evaluate("localStorage.getItem('ppd-admin-session-v1')") is None
                p.reload(wait_until="networkidle");expect(p.locator("#dash")).to_be_hidden();expect(p.locator("#login")).to_be_visible()
                print("PASS remembered MFA session, reload, second tab, sign-out propagation and opt-out",flush=True)
            if path=="analytics/": p.context.close()
            else: p.close()
        # Cover the menu breakpoint, tablet, laptop and wide desktop in BOTH languages.
        # All writes and external network traffic remain mocked by new_page.
        for width in (320,360,375,380,381,760,761,768,1024,1920):
            p=new_page(browser,width)
            for lang in ("fr","en"):
                p.goto(base,wait_until="domcontentloaded")
                expect(p.locator("#cards article")).to_have_count(len(ids))
                p.locator("[data-language='"+lang+"']").click()
                # Language selection may replace the document and its static cards.
                # Wait for the final rendered journal, not a transient layout during navigation.
                expect(p.locator("html")).to_have_attribute("lang",lang)
                p.wait_for_load_state("networkidle")
                expect(p.locator("#cards article")).to_have_count(len(ids))
                expect(p.locator("#cards article .ppd-discovery-summary")).to_have_count(len(ids))
                p.evaluate("async()=>{await document.fonts.ready}")
                expect(p.locator("#ppd-facebook-page")).to_be_visible()
                expect(p.locator("#ppd-facebook-page")).to_have_attribute("aria-label","Follow on Facebook (new tab)" if lang=="en" else "Suivre sur Facebook (nouvel onglet)")
                reflow(p,f"responsive journal {width} {lang}")
                bounds=p.locator("#cards article").evaluate_all("(cards)=>cards.map(c=>{const r=c.getBoundingClientRect();return {id:c.id,left:r.left,right:r.right,width:r.width,viewport:document.documentElement.clientWidth}})")
                assert len(bounds)==len(ids) and all(c["left"]>=-1 and c["right"]<=c["viewport"]+1 and c["width"]>0 for c in bounds), f"Clipped artist card {width} {lang}: {bounds}"
                menu=p.locator("#menu-toggle")
                if width<=760:
                    expect(menu).to_be_visible()
                    if menu.get_attribute("aria-expanded")!="true":menu.click()
                    expect(menu).to_have_attribute("aria-expanded","true")
                    reflow(p,f"responsive menu {width} {lang}")
                    p.keyboard.press("Escape")
                    expect(menu).to_have_attribute("aria-expanded","false")
                else:
                    expect(menu).to_be_hidden()
                p.goto(base+"sources/",wait_until="domcontentloaded")
                expect(p.locator("html")).to_have_attribute("lang",lang)
                assert p.locator("#catalog li").count()>0, "Empty source catalogue"
                expect(p.locator("#ppd-facebook-page")).to_be_visible()
                reflow(p,f"responsive sources {width} {lang}")
                assert p.locator("#catalog .source-name").evaluate_all("(links)=>links.every(a=>{const r=a.getBoundingClientRect();return r.left>=-1&&r.right<=document.documentElement.clientWidth+1&&r.width>0})"), f"Clipped source link {width} {lang}"
                print("PPD_RESPONSIVE",width,lang,"journal/menu/sources OK",flush=True)
            p.close()
        # Validate all seasonal palettes, not just the current Christmas theme.
        p=new_page(browser,390);p.goto(base,wait_until="networkidle")
        palettes=["default","christmas","new-year","halloween","music-day","summer","route-hiver","route-ete","binic","kouign","pies","very-rock-trip","trans"]
        def lum(rgb):
            vals=[int(x)/255 for x in __import__("re").findall(r"\d+",rgb)[:3]]
            return sum(c*w for c,w in zip([v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in vals],[.2126,.7152,.0722]))
        for palette in palettes:
            colors=p.evaluate("(theme)=>{document.documentElement.dataset.ppdTheme=theme;return [getComputedStyle(document.querySelector('#count')).color,getComputedStyle(document.body).backgroundColor]}",palette)
            a,b=sorted(map(lum,colors));assert (b+.05)/(a+.05)>=4.5, "Palette contrast "+palette
        print("PPD_A11Y palettes",len(palettes),"count contrast checks passed")
        # Preview the scheduled 2027 masthead without changing system time.
        for width in [320,390,768,1280]:
            p.set_viewport_size({"width":width,"height":900})
            p.evaluate("()=>{document.documentElement.dataset.ppdTheme='new-year';document.documentElement.dataset.ppdNewYear='2027'}")
            expect(p.locator(".ppd-season-art")).to_have_css("background-image",__import__("re").compile(r"new-year-2027\.webp"))
            reflow(p,"Nouvel An 2027 "+str(width))
            p.evaluate("()=>{document.documentElement.dataset.ppdTheme='christmas';delete document.documentElement.dataset.ppdNewYear}")
            expect(p.locator(".ppd-season-art")).to_have_css("background-image",__import__("re").compile(r"christmas-fanzine\.webp"))
            alignment=p.evaluate("""()=>{const brand=document.querySelector('.ppd-brand-block').getBoundingClientRect(), title=document.querySelector('.ppd-brand-name').getBoundingClientRect(), art=document.querySelector('.ppd-season').getBoundingClientRect(), wa=document.querySelector('#ppd-whatsapp-channel').getBoundingClientRect(), dz=document.querySelector('#ppd-deezer-playlist').getBoundingClientRect(),fb=document.querySelector('#ppd-facebook-page').getBoundingClientRect();return {ok:title.right<=brand.right+1 && brand.right<=art.left+1 && Math.abs(wa.top-dz.top)<2 && Math.abs(wa.top-fb.top)<2 && wa.height>=44 && dz.height>=44 && fb.height>=44,fb:fb.toJSON(),brand:brand.toJSON(),title:title.toJSON(),art:art.toJSON(),wa:wa.toJSON(),dz:dz.toJSON()}}""")
            assert alignment["ok"], "Compact masthead alignment at "+str(width)+": "+str(alignment)
            if width<=390: assert p.locator("main>header").bounding_box()["height"]<=310, "Masthead too tall"
            reflow(p,"Noël compact "+str(width))
            p.evaluate("()=>{document.documentElement.dataset.ppdTheme='new-year';document.documentElement.dataset.ppdNewYear='2027'}")
        assert p.evaluate("async()=>{const r=await fetch('data/new-year-2027.webp');return r.ok && r.headers.get('content-type').includes('image/webp')}")
        p.evaluate("()=>document.documentElement.dataset.ppdNewYear='2028'")
        expect(p.locator(".ppd-season-art")).not_to_have_css("background-image",__import__("re").compile(r"new-year-2027\.webp"))
        p.close();browser.close()
finally:
    server.shutdown()
    Path("monitoring").mkdir(exist_ok=True)
    Path("monitoring/accessibility.json").write_text(json.dumps(results,ensure_ascii=False,indent=2))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"],"a") as out:
            out.write("\n## Contrôles d'accessibilité automatisés\n| Vue | Règles réussies | Violations | À vérifier manuellement |\n|---|---:|---:|---:|\n")
            for r in results: out.write(f"| {r['view']} | {r['passes']} | {len(r['violations'])} | {len(r['manual_review'])} |\n")
if any(r["violations"] for r in results):sys.exit(1)

