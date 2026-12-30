# Sauvegarde et restauration Post-Punk Daily

## Périmètre et confidentialité

Le projet Supabase est sur l'offre gratuite, sans sauvegarde quotidienne native. La sauvegarde logique applicative indépendante est déposée en fichiers privés ChatGPT Library, jamais dans le dépôt GitHub public. Elle contient les tables ppd_artists, ppd_votes, ppd_events, ppd_retention_aggregates (depuis le 18 décembre) et ppd_audience_counts (format v2 à compter du 19 décembre), donc les avis, commentaires, états de modération, événements historiques et compteurs d’audience anonymes. Les fichiers contiennent des identifiants pseudonymisés et potentiellement des commentaires personnels : ne jamais les partager. Ils ne sont pas chiffrés avec une clé détenue par le propriétaire ; leur confidentialité repose sur les accès au compte ChatGPT et au stockage privé du service.

Une copie quotidienne est demandée via la tâche « Alertes albums post-punk » à 06:30 Europe/Paris (aucun créneau supplémentaire). Si la sauvegarde échoue, l'automatisation doit alerter même sans nouveauté musicale. Les copies actives sont conservées 30 jours, puis mises à la corbeille du service seulement après confirmation d'une nouvelle sauvegarde complète. La suppression physique dépend du service ; ne jamais supprimer la dernière copie. Si la réponse SQL devient trop grande, ne jamais accepter une sauvegarde tronquée : prévoir alors un pg_dump depuis un runner privé avec un compte dédié et une destination chiffrée.

Le fichier possède un horodatage UTC, le projet source, les compteurs par table, la version de migration et le SHA-256 canonique des tableaux. Les cinq tables sont lues dans une seule instruction pour assurer un snapshot cohérent. Le code et les migrations sont versionnés dans ce dépôt. Les mots de passe, comptes Auth, facteurs MFA, secrets, allowlist administrateur et compteurs anti-abus sont volontairement exclus. Ce n'est pas une sauvegarde complète de la plateforme.

## Validation et restauration

1. Télécharger le fichier depuis le compte ChatGPT propriétaire (ne jamais le déposer dans le dépôt public).
2. Vérifier la concordance des compteurs et du SHA-256 : Python `hashlib.sha256(json.dumps(backup["tables"], sort_keys=True, ensure_ascii=False, separators=(",",":")).encode()).hexdigest()`.
3. Préparer un environnement PostgreSQL/Supabase de récupération **distinct** de la production. Appliquer les migrations jusqu'à la version indiquée, sans exposer de secrets. Les migrations peuvent préremplir ppd_artists : les dates doivent être reprises depuis la copie.
4. Dans une transaction, importer les ensembles dans l'ordre artistes, votes, événements, agrégats de rétention, compteurs d’audience (si présents dans la version de sauvegarde) en utilisant des paramètres JSON et `jsonb_populate_recordset(NULL::public.ppd_artists, ...)` (analogues pour les autres tables). Pour les artistes déjà préremplis, utiliser ON CONFLICT (id) DO UPDATE SET created_at=EXCLUDED.created_at ; ne pas écraser des votes ou événements existants sans plan de récupération et autorisation. Vérifier les comptes, clés, contraintes et références. Annuler la transaction au moindre écart.
5. Reconfigurer le compte administrateur autorisé, MFA, interdiction des inscriptions, fonctions Edge, URL et clés publiables du nouveau projet. Redéployer le code maintenu sur GitHub puis effectuer les tests d'accès publics/privés. Ne réorienter le site vers le projet restauré qu'après validation.

Le 18 décembre 2026, une première copie a été sauvegardée et testée via insertion dans trois tables temporaires PostgreSQL avec les contraintes et index de production : 10 artistes, 1 vote et 15 événements, sans écriture sur les tables réelles. Le 19 décembre, le test SQL en lecture seule de l’export v2 et de la désérialisation des cinq tableaux a réussi : 11 artistes, 1 vote, 29 événements historiques, 0 agrégat de rétention, 18 lignes de compteurs représentant 261 événements. Aucun résultat individuel n’a été affiché. Ce test ne constitue pas un dépôt de sauvegarde dans Library. Un exercice de restauration intégrale (nouvelle instance + authentification + redéploiement) reste à réaliser.

## Sécurité du site GitHub Pages

Le générateur calcule, à chaque publication, les hachages SHA-256 du JavaScript inline et insère une CSP dans le HTML du journal et des fiches. Aucun JavaScript inline arbitraire n'est autorisé. Les iframes autorisées sont Bandcamp et YouTube, les connexions réseau du site sont limitées à l'origine et Supabase. Les images HTTPS et styles inline restent autorisés pour la présentation et les photos du journal. Un test Chromium pré-publication rend les cartes, contrôles d'avis et lecteurs avec réseaux externes simulés et vérifie le blocage d'un script imprévu. Le site d'administration dispose de sa propre CSP.

GitHub Pages gère HTTPS/HSTS mais ne permet pas de définir des en-têtes HTTP personnalisés dans le dépôt. La CSP meta ne remplace pas un en-tête frame-ancestors ni ne fournit les protections HTTP X-Frame-Options ou Permissions-Policy. Ne pas prétendre avoir activé ces protections. Pour aller plus loin, envisager un hébergeur/proxy maîtrisant les en-têtes de réponse. Le site reste accessible publiquement ; la confidentialité du tableau de bord est assurée par l'API et MFA, non par la dissimulation du chemin.

Les restaurations doivent réappliquer les durées de conservation et demandes d'effacement traitées avant mise en production. Les statistiques agrégées sans identifiants sont conservées séparément des événements détaillés. Ne pas réimporter simultanément des événements expirés et leurs agrégats préexistants, afin d'éviter le double comptage.

## Format v2 et contrôles automatiques

- La sauvegarde v2 contient les cinq tables autorisées, leurs compteurs, le total `audience_events` (somme de `ppd_audience_counts.n`), la version de migration et le SHA-256 canonique. Les v1 restent récupérables mais sans les nouveaux compteurs.
- Contrôler unicité de la clé `(day,kind,artist_id,target,source,device)` et `n>0`. Restaurer ces compteurs dans une instance vide, sans addition automatique à des compteurs déjà importés. Vérifier les totaux et éviter les doubles comptages.
- Vérifier quotidiennement les métadonnées du schéma et la copie privée ; toute nouvelle table non classifiée ou dérive inexpliquée impose une alerte et suspend la purge. Ne jamais exporter automatiquement une table inconnue. Vérifier la désérialisation et les compteurs au moins chaque semaine. La rétention existante de 30 jours reste inchangée.
- Le bilan hebdomadaire signale les sauvegardes non confirmées, l’ancienneté, les échecs et les limites de restauration. Aucune donnée individuelle dans les rapports.

## Exercice de restauration local — 19/12/2026

La sauvegarde privée v2 du 19 décembre a été restaurée **hors production**, dans un PostgreSQL embarqué PGlite 0.6.3 en mémoire. Les six migrations du dépôt ont été appliquées à la version indiquée dans la copie. Le test vérifie l’intégrité SHA-256, la correspondance exacte des champs, la réimportation des cinq tables sous leurs contraintes PostgreSQL, l’égalité de tous les enregistrements (en mémoire uniquement), les compteurs d'audience, les vues et le rapport d’administration, le RLS et le refus des droits de lecture aux rôles publics. Tests réussi : 11 artistes, 1 vote, 29 événements historiques, 0 agrégat de rétention, 18 compteurs représentant 261 événements d’audience. Un fichier dont le SHA-256 a été volontairement altéré a été refusé avant création de la base.

Le laboratoire ne crée aucun projet Supabase et ne contacte pas la production. Il simule uniquement l’enregistrement des deux tâches pg_cron, sans exécuter leurs commandes ; l’authentification Supabase Auth/MFA, Edge Functions, les secrets, la configuration des tâches de rétention et le redéploiement réel restent hors périmètre. Ce test n’est pas une restauration intégrale de l’infrastructure. Aucune sauvegarde privée dans le dépôt, les logs ou les artefacts GitHub.

### Rejouer le test

Dans un clone local de ce dépôt, installer la dépendance figée avec `npm ci --prefix scripts/restore-lab --ignore-scripts --no-audit --no-fund`. Exécuter `node scripts/restore-lab/check_restore.mjs --migrations supabase/migrations --fixture` pour une simulation entièrement synthétique, ou `node scripts/restore-lab/check_restore.mjs --migrations supabase/migrations --backup /chemin/prive/copie.json` pour une copie v2 privée localement disponible. Le script ne produit que les compteurs agrégés et le statut, et échoue au moindre écart. Ne jamais transmettre de copie privée au CI. Effacer les copies temporaires après les tests selon le périmètre autorisé ; conserver l’original privé. Le workflow `restore-check.yml` rejoue uniquement des données fictives chaque dimanche et lors d'une modification du code ou des migrations ; runner standard du dépôt public, sans artefact, aucune exécution si le dépôt devient privé. Le bilan hebdomadaire contrôle le résultat et organise séparément la vérification d'une vraie sauvegarde dans un environnement privé.

## Extension v3 — registre éditorial privé (19/12/2026)

La sauvegarde applicative passe au format `ppd-data-backup-v3` avec une sixième table `ppd_registry_events` (mémoire éditoriale privée, schéma documenté dans editorial-registry.md). Elle contient des décisions personnelles : même confidentialité que les autres données, jamais sur GitHub. Le format v2 reste restaurable à son niveau de migration, sans registre. Les six tableaux sont exportés dans un snapshot unique, compteurs et checksum vérifiés. Le script de restauration sélectionne les tables selon la migration et vérifie aussi l'absence de privilèges service_role sur le registre. Aucun export automatique d'autres tables inconnues ou sensibles. Les règles de conservation déjà approuvées sont inchangées.

## Extension v4 — propositions visiteurs

La septième table privée `ppd_suggestions` est incluse dans le snapshot v4. Tous les contrôles d'intégrité et de confidentialité antérieurs restent applicables. Les colonnes générées sont recalculées lors de l'insertion et comparées à la sauvegarde. La restauration synthétique des sept tables a réussi localement ; les copies v2 et v3 restent prises en charge. La file n'est jamais publiée ni exportée en dehors du stockage privé. Les quotas restent exclus.


### Notifications Web Push (migration 20261219232038)

Le format v4 reste inchangé : sept tables. Ne jamais exporter la table privée `ppd_admin_push`, ni les clés VAPID, jetons ou adresses de livraison dans les sauvegardes, rapports et journaux. Après restauration, la table reste vide et l'administrateur réactive les notifications sur son appareil. Le test de restauration vérifie l'absence de données et de droits publics.


## Extension v5 — plan projet privé et historique (21/12/2026)

Le périmètre de sauvegarde quotidienne est désormais explicitement étendu à neuf tableaux applicatifs : les sept tableaux v4, `ppd_project_tasks` et `ppd_project_task_history`. L'export est une lecture transactionnellement cohérente en une instruction SQL, avec les compteurs correspondants, la version de migration effective et le SHA-256 canonique. Les identifiants de propriétaire et d'auteur du changement restent privés. Vérifier les clés primaires, l'unicité et le format des codes action, la référence historique → tâche et la cohérence du propriétaire. La règle des exclusions reste stricte : aucun compte Auth, mot de passe, facteur MFA, donnée de notification Push, secret, allowlist ou compteur anti-abus.

Un premier rattrapage v5 privé a été créé le 21 décembre 2026. Les cinq migrations du plan projet ont été resynchronisées depuis le schéma effectivement appliqué, sans les données d'initialisation privées. Le laboratoire PGlite 0.6.3 couvre maintenant v2 à v5. La recette synthétique et la vraie copie v5 ont réussi localement : intégrité SHA-256, égalité de tous les enregistrements (après remappage du propriétaire vers un compte fictif), contraintes, références et historique, totaux d'audience, tests RLS authentifié sans MFA, non-propriétaire et propriétaire avec MFA, séquences et prochains codes. Les données privées restent exclusivement locales ; les workflows publics n'utilisent que les fixtures synthétiques.

Les codes action sont immuables. Les sauvegardes v5 suivantes doivent comporter la métadonnée `task_code_counters` (préfixes et compteurs hauts, lus dans le même snapshot et protégés par un SHA-256 canonique séparé `task_code_counters_sha256`). Cela préserve les numéros supprimés en plus des codes existants. Les v5 précédentes restent restaurables ; faute de cette métadonnée, le laboratoire reconstruit les compteurs à partir des codes présents et signale la limite. Le test de restauration n'exécute pas de cron et n'inclut ni authentification Supabase réelle, ni secrets, ni déploiement d'une nouvelle instance, qui doivent être reconfigurés et vérifiés avant une vraie bascule.

Conserver la dernière copie et suspendre toute purge si la copie quotidienne, les compteurs ou la recette de restauration échouent. Ne jamais déposer une copie privée dans GitHub.

## Extension v6 — registre multiréseaux (21/12/2026)
La migration 20261221113104 ajoute `ppd_social_publications`, dixième table autorisée dans les sauvegardes. RLS actif, aucun accès direct anon/authenticated, droits service_role limités à SELECT/INSERT/UPDATE. Les scripts de sauvegarde exportent dix tableaux et la métadonnée des compteurs hauts dans une instruction cohérente ; hachages SHA-256 distincts. La vraie copie v6 et la fixture de restauration ont été validées localement. Le laboratoire préserve chaque état du registre, vérifie l'unicité artiste/réseau et la non-écrasabilité d'une ligne existante ; fixture avec états publié, manuel et incertain. Aucun envoi ni relance dans le laboratoire. Avant une restauration réelle et une éventuelle reprise, garder le job de publication verrouillé, rapprocher les identifiants distants et traiter manuellement les états ambigus ; aucun post ne doit être rejoué suite à restauration. Les comptes, secrets, Auth/MFA et notifications restent exclus.


## Sauvegarde v7 — rétention SR-004 (21/12/2026)
La migration 20261221211209 ajoute public.ppd_suggestion_identities (onzième table), mémoire éditoriale minimale sans identifiant de soumission, URL ou pseudonyme. Le snapshot privé v7 contient les dix tables v6 plus celle-ci, en une lecture SQL atomique avec compteurs de codes. Le contrôle de restauration accepte v2–v7 en sélectionnant les migrations exactes, teste l’égalité, les ACL et la prévisualisation rétention. Rotation privée inchangée 30 jours. Avant toute remise en service d’une restauration réelle (jamais automatique), maintenir l’intake hors service, appliquer la migration courante et la rétention aux dates courantes, réconcilier les retraits intervenus depuis la copie, vérifier l’historique public séparément ; réactiver seulement après contrôle de l’administrateur. Une sauvegarde ancienne ne doit pas faire réapparaître les données supprimées. Les copies d’exemplaires publics et de réseaux tiers suivent leurs procédures propres.

## Sauvegarde v8 — publication mobile (23/12/2026)

Le périmètre explicitement autorisé comprend douze tables : les onze de v7 et
`ppd_discovery_jobs`. La copie privée v8 du 23 décembre inclut le registre de
publication mobile, avec l'identifiant propriétaire privé et l'état de chaque
job. Les compteurs, totaux et SHA-256 des tableaux et compteurs hauts sont vérifiés.
Le laboratoire accepte v2–v8, remappe le propriétaire de la file vers un compte
fictif et contrôle l'égalité des lignes et les droits. Le laboratoire ne déclenche
jamais de job. Une restauration réelle doit maintenir la publication verrouillée
et réconcilier chaque état avec GitHub et la page réellement publiée avant toute
relance ; réassigner le propriétaire au compte authentifié de récupération.
Aucun jeton GitHub, secret, compte Auth, MFA ou donnée Push n'est exporté.

La copie privée manuelle est indépendante de Supabase. Les tâches ChatGPT sont
en pause à la demande du propriétaire : l'ancienne planification de sauvegarde
citée ci-dessus n'est donc pas active. Une sauvegarde quotidienne indépendante
sans IA reste à mettre en place sur une destination privée avec des identifiants
à droits minimaux ; jamais sur GitHub public ni dans ses artefacts.

Recette du 23 décembre : fixture synthétique et copie privée v8 restaurées avec
succès dans PostgreSQL embarqué PGlite. Douze tables, hachage canonique,
égalité des enregistrements (propriétaires remappés), compteurs, contraintes,
droits privés et file de publication vérifiés. Aucun appel de publication ni
restauration en production. La nouvelle copie privée contient 1 job de
publication et 15 artistes ; aucun secret ou compte Auth.

## Copie de secours interne quotidienne (23/12/2026)

Le nouveau schéma privé `ppd_backup_internal` conserve un point de récupération
logique par jour UTC (12 tables autorisées v8 et compteurs hauts), via pg_cron
à 03:45 UTC après les traitements de rétention. Capture cohérente en une seule
instruction MVCC, hachage SHA-256 du JSONB, unicité quotidienne, purge à 30 jours
uniquement après un nouveau point vérifié. Arrêt contrôlé si la base dépasse
400 Mo ou le JSON 4 Mo. Le rôle service_role et les clients anon/authenticated
n'ont aucun droit sur les données, seul le statut agrégé est accessible via MFA.
L'interface PPD Admin affiche l'âge, le nombre et l'intégrité de la dernière copie.
Première capture réelle réussie (243828 octets, 12 tables, intégrité vraie),
test de non-duplication, refus d'accès direct et AAL1 réussis.

**Ce point de récupération est dans le même projet Supabase** : il protège
contre une modification accidentelle des tables, mais pas contre la perte ou
suppression du projet. Ce n'est pas une sauvegarde indépendante. La copie
indépendante v8 privée Library reste l'original externe déjà testé ; une
destination externe dédiée et privée, avec droits minimaux, reste à définir.
Ne jamais déposer les données de secours dans le dépôt GitHub public ou ses
artefacts. Le schéma de secours est volontairement exclu des copies externes
pour éviter les sauvegardes récursives. Ne jamais restaurer directement en
production sans réconciliation des effacements, états et jobs.


## Extension du point interne — fiabilité (30/12/2026)

Le checkpoint interne v2 inclut également `ppd_publication_queue` et `ppd_playlist_status` (14 tables). Même cron 03:45 UTC, hachage, limites et rétention ; aucune copie exportée dans GitHub. Le laboratoire restaure les deux nouvelles tables, vérifie les ACL de la file et le bail exclusif. Les anciennes copies v2–v8 restent lisibles ; le laboratoire accepte une future copie indépendante v9 à 14 tables, sans prétendre qu'une telle copie externe a déjà été créée. Lors d'une restauration réelle, garder les workers désactivés et réconcilier la file avec le site et les réseaux avant réactivation.

