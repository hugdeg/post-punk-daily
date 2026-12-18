# Sauvegarde et restauration Post-Punk Daily

## Périmètre et confidentialité

Le projet Supabase est sur l'offre gratuite, sans sauvegarde quotidienne native. La sauvegarde logique applicative indépendante est déposée en fichiers privés ChatGPT Library, jamais dans le dépôt GitHub public. Elle contient les tables ppd_artists, ppd_votes, ppd_events et ppd_retention_aggregates (à partir du 18 décembre), donc les avis, commentaires, états de modération et événements historiques. Les fichiers contiennent des identifiants pseudonymisés et potentiellement des commentaires personnels : ne jamais les partager. Ils ne sont pas chiffrés avec une clé détenue par le propriétaire ; leur confidentialité repose sur les accès au compte ChatGPT et au stockage privé du service.

Une copie quotidienne est demandée via la tâche « Alertes albums post-punk » à 06:30 Europe/Paris (aucun créneau supplémentaire). Si la sauvegarde échoue, l'automatisation doit alerter même sans nouveauté musicale. Les copies actives sont conservées 30 jours, puis mises à la corbeille du service seulement après confirmation d'une nouvelle sauvegarde complète. La suppression physique dépend du service ; ne jamais supprimer la dernière copie. Si la réponse SQL devient trop grande, ne jamais accepter une sauvegarde tronquée : prévoir alors un pg_dump depuis un runner privé avec un compte dédié et une destination chiffrée.

Le fichier possède un horodatage UTC, le projet source, les compteurs par table, la version de migration et le SHA-256 canonique des tableaux. Les quatre tables sont lues dans une seule instruction pour assurer un snapshot cohérent. Le code et les migrations sont versionnés dans ce dépôt. Les mots de passe, comptes Auth, facteurs MFA, secrets, allowlist administrateur et compteurs anti-abus sont volontairement exclus. Ce n'est pas une sauvegarde complète de la plateforme.

## Validation et restauration

1. Télécharger le fichier depuis le compte ChatGPT propriétaire (ne jamais le déposer dans le dépôt public).
2. Vérifier la concordance des compteurs et du SHA-256 : Python `hashlib.sha256(json.dumps(backup["tables"], sort_keys=True, ensure_ascii=False, separators=(",",":")).encode()).hexdigest()`.
3. Préparer un environnement PostgreSQL/Supabase de récupération **distinct** de la production. Appliquer les migrations jusqu'à la version indiquée, sans exposer de secrets. Les migrations peuvent préremplir ppd_artists : les dates doivent être reprises depuis la copie.
4. Dans une transaction, importer les ensembles dans l'ordre artistes, votes, événements, agrégats (si présents dans la version de sauvegarde) en utilisant des paramètres JSON et `jsonb_populate_recordset(NULL::public.ppd_artists, ...)` (analogues pour les deux autres tables). Pour les artistes déjà préremplis, utiliser ON CONFLICT (id) DO UPDATE SET created_at=EXCLUDED.created_at ; ne pas écraser des votes ou événements existants sans plan de récupération et autorisation. Vérifier les comptes, clés, contraintes et références. Annuler la transaction au moindre écart.
5. Reconfigurer le compte administrateur autorisé, MFA, interdiction des inscriptions, fonctions Edge, URL et clés publiables du nouveau projet. Redéployer le code maintenu sur GitHub puis effectuer les tests d'accès publics/privés. Ne réorienter le site vers le projet restauré qu'après validation.

Le 18 décembre 2026, une première copie a été sauvegardée et testée via insertion dans trois tables temporaires PostgreSQL avec les contraintes et index de production : 10 artistes, 1 vote et 15 événements, sans écriture sur les tables réelles. Un exercice de restauration intégrale (nouvelle instance + authentification + redéploiement) reste à réaliser.

## Sécurité du site GitHub Pages

Le générateur calcule, à chaque publication, les hachages SHA-256 du JavaScript inline et insère une CSP dans le HTML du journal et des fiches. Aucun JavaScript inline arbitraire n'est autorisé. Les iframes autorisées sont Bandcamp et YouTube, les connexions réseau du site sont limitées à l'origine et Supabase. Les images HTTPS et styles inline restent autorisés pour la présentation et les photos du journal. Un test Chromium pré-publication rend les cartes, contrôles d'avis et lecteurs avec réseaux externes simulés et vérifie le blocage d'un script imprévu. Le site d'administration dispose de sa propre CSP.

GitHub Pages gère HTTPS/HSTS mais ne permet pas de définir des en-têtes HTTP personnalisés dans le dépôt. La CSP meta ne remplace pas un en-tête frame-ancestors ni ne fournit les protections HTTP X-Frame-Options ou Permissions-Policy. Ne pas prétendre avoir activé ces protections. Pour aller plus loin, envisager un hébergeur/proxy maîtrisant les en-têtes de réponse. Le site reste accessible publiquement ; la confidentialité du tableau de bord est assurée par l'API et MFA, non par la dissimulation du chemin.

Les restaurations doivent réappliquer les durées de conservation et demandes d'effacement traitées avant mise en production. Les statistiques agrégées sans identifiants sont conservées séparément des événements détaillés. Ne pas réimporter simultanément des événements expirés et leurs agrégats préexistants, afin d'éviter le double comptage.
