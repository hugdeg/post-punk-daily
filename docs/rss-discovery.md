# Collecte RSS sans IA

Douze médias du catalogue Sources : Louder Than War, The Quietus,
Backseat Mafia, So Young, Music Feeds, The Big Takeover, UnderTheRadar, Aural
Aggravation, DIY, IMRO, KEXP et The Goo. Post-Punk.com est exclu des futures collectes et recherches éditoriales sur décision de l’éditeur (24/12/2026). Flux déclarés par les éditeurs uniquement ;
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

## Veille albums/EP et concerts (23/12/2026)

Le même job quotidien collecte aussi les articles récents signalant albums/EP
sans condition de genre, annonces de concerts évoquant la Bretagne, et les
liens publics de six programmations officielles (Antipode, Live Club et Ubu
à Rennes, Bonjour Minuit à Saint-Brieuc, La Carène à Brest, Hydrophone à Lorient).
La collecte des agendas est bornée, même hôte uniquement ; elle ne prétend pas
extraire les dates ni confirmer que chaque lien est un concert à venir.
Aucun texte intégral ni décision privée en dépôt ou artefact. Un rapport public
contient au plus 600 signaux et 30 découvertes. Les limites et les sources
indisponibles sont affichées.

PPD Admin calcule le rapprochement à l'ouverture ou au bouton Actualiser la
veille, après MFA, par ppd_watch_hints : décisions explicites en priorité,
dernière décision applicable, oui uniquement ; correspondance du nom entier
dans le titre (au moins quatre caractères). Les homonymes, dates, annulations
et sorties effectives sont à vérifier. Les signaux non rapprochés ne sont pas
affichés ; absence de signal ne signifie pas absence de nouveauté.
Aucune notification n'est envoyée automatiquement et aucune entrée publique
n'est créée. Le rapprochement est effectué à l'ouverture, pas en tâche de
fond ; la collecte publique est déjà planifiée indépendamment.

## Renforcement sans IA (23/12/2026)

Le collecteur interroge aussi MusicBrainz (API publique release-group) pour les
artistes du catalogue **public**, au plus 25 par jour en rotation, à 1,1 s minimum
entre requêtes, fenêtre de -14 à +90 jours. Les crédits exacts, dates complètes
et types album/EP sont filtrés. Pas de transmission du registre privé ni des
décisions de suivi. Un nom identique peut être un homonyme : une date remontée
n'est pas une confirmation de sortie, vérifier l'identité et la source officielle.
Le rapport affiche la couverture ; les indisponibilités sont signalées.

Le workflow Monitor contrôle indépendamment le rapport de collecte à 05:45 UTC
(06:45 hiver / 07:45 été à Paris). Si le rapport courant est absent/périmé ou
qu'aucune source RSS/agenda n'est accessible, il déclenche au plus une récupération
si aucune collecte n'est déjà active, puis vérifie pendant quatre minutes.
Les exécutions manuelles et sur modification sont en mode diagnostic uniquement.
Aucune relance de publication, aucun appel IA. La première exécution programmée
reste à observer ; GitHub peut retarder le cron.
