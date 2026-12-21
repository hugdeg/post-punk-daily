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
