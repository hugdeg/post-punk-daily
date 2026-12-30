# Mémoire éditoriale partagée — Post-Punk Daily

Le registre privé `public.ppd_registry_events` se trouve dans le projet Supabase existant. Ce dépôt public contient uniquement la migration, les règles et les tests fictifs ; aucune préférence personnelle, historique de refus ou identifiant de visiteur ne doit être publié. Les rôles PUBLIC, anon, authenticated et service_role n'ont aucun droit sur cette table ; RLS activée sans politique permissive. Les automatisations autorisées utilisent uniquement le connecteur SQL du projet. Aucune nouvelle API ou clé.

## Contrat
Un événement par artiste/champ ou source/statut, avec identifiant stable normalisé, nom, date effective, origine, URL HTTPS optionnelle, note non sensible et date d'enregistrement. Les décisions de découverte, album et concert sont indépendantes. Absence de champ = indéterminé, jamais un refus implicite. Ne pas supprimer ni modifier rétroactivement les événements ; insertion idempotente via ON CONFLICT DO NOTHING. Les valeurs explicites utilisateur l'emportent sur les inférences de publication/configuration et ne peuvent être modifiées que par une nouvelle décision explicite datée. Les propositions ne sont pas des décisions : ne pas reproposer spontanément une proposition récente en attente, sans l'assimiler à un refus. Si deux décisions explicites contradictoires ont la même date, ne retenir l'ordre que s'il est démontré ; sinon signaler le conflit. Les statuts source verified/inactive nécessitent vérification ; les sources configured sont en file de vérification, pas des preuves.

Lecture de synthèse :
```sql
SELECT DISTINCT ON(entity_kind,entity_id,field)
 entity_kind,entity_id,name,field,value,effective_on,origin,reference_url,note
FROM public.ppd_registry_events
ORDER BY entity_kind,entity_id,field,
 CASE WHEN entity_kind='artist' THEN
  CASE origin WHEN 'explicit' THEN 0 WHEN 'published' THEN 1 WHEN 'configured' THEN 2 ELSE 3 END
 ELSE CASE origin WHEN 'verified' THEN 0 ELSE 1 END END,
 effective_on DESC,recorded_at DESC,value;
```
Contrôler séparément les conflits de même date (plusieurs valeurs explicites). Vérifier l'identité des homonymes via sources/discographie, ne pas inventer d'URL. Ne jamais ajouter automatiquement de source à un suivi d'artiste sans décision explicite. Pour les deux alertes, conserver un suivi configuré préexistant sauf refus explicite ; ne traiter aucun « non » comme une acceptation.

## Exploitation et reprise
La veille quotidienne enrichit les propositions et sources ; les tâches albums et concerts consultent le registre et enregistrent les décisions explicites accessibles. Le bilan hebdomadaire contrôle les conflits, nouvelles sources, cohérence avec les fiches publiées et indisponibilités. Les décisions explicites nouvelles se consignent dès leur réception, puis se relisent. Les données ne sont jamais exportées sur GitHub ; le format de sauvegarde privé v3 contient les six tables autorisées et le script de restauration prend aussi en charge v2. Les données initiales ont été reprises des décisions existantes et sources configurées, sans prétendre avoir vérifié récemment toutes les sources. Aucune dépense supplémentaire.

## Enrichissement continu des sources (21/12/2026)
Pour chaque artiste étudié, y compris si la proposition n'est pas validée, identifier les labels de ses sorties à partir des crédits et catalogues officiels. Ajouter sans validation supplémentaire tout nouveau label pertinent au registre (statut verified si identité, URL et activité sont corroborées ; sinon configured et contrôle différé). Dédupliquer par identifiant stable et URL normalisée, documenter pays, type, spécialités et preuve. Un ajout de source ne vaut jamais décision de découverte ni suivi de l'artiste. Consulter systématiquement les sources vérifiées avant les recherches suivantes, et enrichir régulièrement les médias indépendants irlandais, anglais et australiens, sans restreindre le périmètre international. Après confirmation d'une insertion, synchroniser les sources vérifiées avec le catalogue public `sources/index.html` (nom, lien officiel et courtes descriptions FR/EN uniquement, jamais de notes privées), sans doublon ni suppression arbitraire. Conserver les catégories, le rendu des icônes et le total calculé. Contrôler le commit et la mise en ligne ; en cas d'échec, signaler la désynchronisation et reprendre lors d'une exécution suivante. Les sources configurées dont le lien officiel reste non vérifié demeurent dans le registre privé en attente de contrôle.

## Publication sans navigateur (27/12/2026)

Le circuit de publication principal pour les agents disposant du connecteur GitHub en écriture et du connecteur SQL privé ne requiert ni session navigateur, ni `workflow_dispatch`, ni token supplémentaire, ni planification. Le flux PPD Admin / publication mobile, avec contrôle du propriétaire, reste inchangé pour une action manuelle.

1. Lire le registre privé par l'accès SQL déjà autorisé : confirmer la dernière décision explicite `accepted` pour l'identité exacte (ou la suggestion FIFO déjà validée). En cas d'absence, contradiction ou erreur d'accès, ne rien publier. Ne jamais copier le registre, des décisions privées ou des identifiants dans GitHub.
2. Préparer le JSON **public** v1 conformément à `scripts/import_discovery.mjs`, uniquement pour l'artiste approuvé. Vérifier les liens primaires, le texte FR/EN et la photographie ; afficher les photos non autorisées uniquement via URL distante et crédit, sans fichier local.
3. Lire la référence Git `main` et son arbre ; récupérer **à ce SHA** les trois fichiers d'entrée et les scripts `scripts/import_discovery.mjs`, `scripts/check_editorial.mjs`, `scripts/check_i18n.mjs`, `scripts/check_photo_rights.mjs`, ainsi que `data/albums.json` et `data/concerts.json`. Dans un répertoire temporaire, exécuter `node scripts/import_discovery.mjs approved.json`. Cette commande restaure les originaux si un contrôle échoue. Ne jamais réécrire les trois fichiers par trois commits.
4. Si l'import annonce `Already prepared`, aucune nouvelle écriture ; contrôler la fiche live et le rapport de déploiement. Sinon créer **un seul** arbre Git sur l'arbre de base avec les trois fichiers générés, créer un commit parenté au SHA lu, puis déplacer `main` sans force, avec contrôle du SHA attendu. Le connecteur GitHub sait créer l'arbre, le commit et mettre à jour la référence. Si le SHA a changé, ne pas forcer : relire, réimporter et retester.
5. Le push normal sur `main` lance le workflow existant `Publish Post-Punk Daily`. `scripts/verify_connector_publication.mjs` reconstitue exactement l'import à partir du commit précédent, exige un seul nouvel artiste et les trois fichiers strictement conformes ; il refuse un import partiel, une suppression/modification de l'historique accompagnant une découverte, ou une incohérence de droits. Il ne consulte pas de données privées : la validation SQL préalable reste obligatoire pour l'agent. Le contrôle propriétaire de la publication mobile n'est pas supprimé ; aucun accès supplémentaire n'est accordé. Le build, les contrôles atomiques, éditoriaux/FR-EN/droits, la génération et le contrôle HTTP sont bloquants pour leur propre étape ; la preuve d’aperçu WhatsApp reste indépendante. Pour un ajout vérifié limité exactement aux trois fichiers éditoriaux, les tests de régression de l'administration, suggestions, accessibilité et navigateurs sont exclus du chemin critique. Tout autre changement conserve les contrôles complets.
6. Récupérer le workflow par SHA du commit et vérifier son résultat final. La fiche doit être effectivement publiée et les métadonnées WhatsApp vérifiées (le journal `PASS WhatsApp <id>` donne l'URL de partage avec le paramètre de révision d'image). En cas d'échec, ne pas annoncer un succès ; consulter les seuls logs utiles, corriger ou reprendre sans doublon.
7. Vérifier séparément le job Facebook et son état réel; le résultat du site et de Facebook sont distincts. Fournir WhatsApp dès le site vérifié et l'état Facebook connu. Dès la vérification effective du site, le job Pages déclenche `PPD - Playlists sans IA` selon docs/playlists.md ; jamais d’attente du partage WhatsApp. Lire le rapport et ne déclarer les ajouts que s'ils sont vérifiés. Si une autorisation API manque ou une correspondance est ambiguë, l'intégration Soundiiz déjà autorisée est un appoint ponctuel ; sinon signaler la plateforme et le morceau restant (pas d'abonnement, pas de nouveau secret sans accord). Fournir le texte WhatsApp identique à la fiche, le lien vérifié, et le lien distinct de la chaîne. Aucun envoi automatique de WhatsApp, aucune réactivation des planifications.

Tests : `node --test tests/import_discovery.test.mjs tests/connector_publication.test.mjs`. En CI, le garde de push n'utilise que les données publiques et la référence avant/après ; les publications du flux mobile sont contrôlées par l'importateur lui-même.

## Diffusions indépendantes (27/12/2026)

Le message WhatsApp prêt à publier est remis sans attendre Facebook. Si le permalien est vérifié, l'utiliser même si son aperçu image n'est pas confirmé ; sinon fournir provisoirement le lien d'écoute officiel, puis remettre le permalien dès récupération. Aucun envoi automatique WhatsApp. Le site vérifie le permalien séparément de l'aperçu ; un défaut d'image d'aperçu ne remet pas en cause une page réellement déployée. Le visuel éditorial reste intact.

Facebook utilise uniquement la vraie photo créditée et vérifiée de la fiche ; le statut des accords est suivi séparément, selon la consigne du 30/12. Pas de visuel de remplacement ni de publication texte/lien seule. Une photo indisponible laisse Facebook en attente, sans bloquer site, WhatsApp ou playlists. Une réponse incertaine après POST n'est JAMAIS suivie d'un second POST ; contrôle du fil et registre existants. La validation du manifeste live par le worker fédéré reste une barrière d'autorisation : si le site est réellement indisponible, Facebook attend sa récupération. Une relance automatique ciblée des seuls jobs en échec est prévue une fois pour un commit éditorial strict et toujours courant, sans doublon ni reprise historique. Les services externes restent susceptibles d'être indisponibles.



## Contrat de reprise durable (30/12/2026)

Avant tout import technique d'une découverte approuvée et préparée, écrire son JSON public v1
dans la file privée `ppd_publication_queue` via le connecteur SQL autorisé.
La décision explicite accepted doit déjà exister dans `ppd_registry_events` pour l'identité
exacte (garder date, provenance et absence de contradiction). Si validation FIFO, consigner
la décision explicite provenant de la suggestion acceptée et transmettre son ID privé au SQL,
jamais au catalogue GitHub. Le déclencheur SQL rejette toute fiche sans cette décision et
toute donnée potentiellement secrète. Aucun nouvel artiste non validé n'entre dans l'état prepared ; les brouillons privés awaiting_approval sont traités séparément ci-dessous.

```sql
-- Paramètres liés/échappés correctement par le connecteur SQL, jamais un JSON brut concaténé.
INSERT INTO public.ppd_publication_queue(artist_id,payload,suggestion_id)
VALUES (:artist_id,:verified_public_json::jsonb,:accepted_suggestion_id_or_null)
ON CONFLICT (artist_id) DO NOTHING;
-- Relire l'identifiant, la comparaison payload = JSON préparé et l'état ; collision = blocage.
```

Une fois la ligne confirmée, tenter immédiatement le circuit d'import existant si possible.
L'agent peut s'interrompre sans perdre la charge utile. Le job `publication-queue` du
workflow de surveillance existant (cron horaire à :17 UTC, 05:45 UTC, déclenchement manuel ou push technique authentifié main) prend la première fiche, sous bail SQL expirant, contrôle la décision à nouveau et
rejoue l'import déterministe ou vérifie le commit déjà présent. Un push du GITHUB_TOKEN ne
déclenche pas Pages : le worker attend les déploiements actifs et déclenche explicitement
Pages si nécessaire. Une fois la page canonique et le titre vérifiés, le worker enregistre
verified et, le cas échéant, la suggestion acceptée publiée. Pas de réécriture de l'historique.
Une page déjà présente est vérifiée sans commit ni dispatch. Ne pas modifier artificiellement
l'état d'un bail actif. La file mobile MFA historique reste distincte.

Backoff de 5, 15, 30, 60 minutes au plus tôt, cinq prises maximum ; le cron GitHub
détermine le passage effectif (délai potentiellement supérieur). Une collision, validation
révoquée ou limite d'essais est visible comme blocked, sans publication aveugle.
Le suivi administratif MFA montre uniquement les statuts, jamais le payload ou le bail.
Le worker utilise un OIDC GitHub à audience dédiée avec dépôt/identités immuables,
workflow, branche et événement contrôlés. Aucun nouveau secret. L'ancien registre
Facebook reste indépendant et interdit un second POST en cas d'incertitude.

Pour une fiche déjà publiée dont le payload a été corrigé depuis l'import, ne pas
réécrire le catalogue pour faire correspondre l'ancien payload. Examiner la divergence
et, si vérifiée, réconcilier le statut via le connecteur SQL autorisé avec preuve HTTP.
L'état verified de la file signifie page publique confirmée, pas réussite des réseaux.

## Continuité avant validation (30/12/2026)

Le JSON public intégral est préparé et vérifié **avant la notification**. Une proposition
enregistrée dans le registre (origin proposal, value proposed), du jour Europe/Paris
et de même identité/nom/date, peut avoir une ligne privée dans la file avec
`state='awaiting_approval'`. Ce brouillon est sauvegardé par le checkpoint existant,
mais ne peut jamais être pris par le worker ou envoyé sur GitHub. Relire le contenu
et l'état avant de notifier. Ne pas traiter deux fois une proposition du même jour.

Une insertion explicite accepted pour cette identité, ce nom et ce jour, sans
contradiction ni suggestion contributeur FIFO prioritaire, promeut atomiquement
la ligne à prepared. Refused/known/passed écartent un brouillon. Une validation hors
date, une modification de la fiche ou une FIFO prioritaire nécessitent une
réconciliation éditoriale contrôlée et une date correcte, sans seconde validation
déjà acquise. Le worker contrôle de nouveau l'accord, la priorité de la tête FIFO,
et l'absence d'une autre découverte à la date de publication (sauf réconciliation
de la fiche déjà présente). Une fiche bloquée ne doit pas être forcée.

Le registre et les brouillons restent privés ; accès admin aux seuls statuts.
Une publication doit conserver suggestion_id lorsqu'elle provient d'une suggestion.
Une suggestion déjà publiée peut être réconciliée avec sa fiche et sa preuve
canonique, identité et crédit exacts, sans aucun nouveau POST/commit.
