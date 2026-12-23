# Collecte RSS sans IA

Treize médias du catalogue Sources : Post-Punk.com, Louder Than War, The Quietus,
Backseat Mafia, So Young, Music Feeds, The Big Takeover, UnderTheRadar, Aural
Aggravation, DIY, IMRO, KEXP et The Goo. Flux déclarés par les éditeurs uniquement ;
absence ou blocage signalés sans contournement. HTTPS, même hôte, requêtes bornées,
quatre workers maximum.

Le workflow est manuel, quotidien à 04:15 UTC (05:15 hiver / 06:15 été à Paris)
et déclenché sur modification du code. GitHub peut retarder ou désactiver le cron
après une longue inactivité. Aucun cron ChatGPT ni nouvel appel IA.
Fenêtre de 14 jours, mots de genre, déduplication des liens, diversité des sources.
Le dernier rapport réussi est enregistré dans la branche dédiée ppd-rss-report
et reste accessible depuis PPD Admin > Découverte. L'historique Git public conserve
les rapports publics (titres, dates, liens et signaux uniquement) ; l'artefact de
chaque exécution expire après 7 jours. Aucun corps d'article, secret ou registre
privé n'est envoyé à GitHub. Si tous les flux échouent, le rapport précédent reste
disponible et son âge est affiché.

Après MFA, PPD Admin récupère le rapport public sans identifiants GitHub et appelle
ppd_rss_hints en lecture seule. La fonction renvoie uniquement des booléens par titre
(rapprochement de noms déjà acceptés, connus, passés ou refusés). Les correspondances
ne prouvent pas l'identité ; elles sont signalées, pas supprimées du rapport.
Le bouton copie jusqu'à huit pistes non signalées vers l'IA de ton choix.
Un flux indisponible ne prouve pas l'absence de nouveautés.
Identité, activité, morceau, photo, droits, vérifications primaires, équilibre des
genres et dimanche patrimonial nécessitent encore une phase éditoriale.
Aucun artiste n'est publié ou ajouté à Supabase par cette collecte.
