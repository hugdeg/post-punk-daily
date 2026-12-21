# Surveillance technique — Post-Punk Daily

- Chaque heure à :17 UTC : contrôle en lecture seule du site public, catalogue, dernière fiche, confidentialité, administration, API et script communautaires.
- Tous les jours à 05:45 UTC (06:45 en hiver, 07:45 en été à Paris) : Chromium vérifie les fiches rendues, images et mentions de crédit, consentement et chargement des lecteurs; sondes des liens externes et des annonces.
- Les sondes horaires mesurent la durée de réponse HTTP et signalent une lenteur répétée au-delà de 4 secondes. Ce n'est pas une mesure de Core Web Vitals ni une garantie de disponibilité continue.
- Une réponse HTTP valide d'un lecteur ne prouve pas qu'un morceau est effectivement audible. Les tests ne déclenchent pas de lecture. Les blocages antibot, authentifications, limitations de débit et erreurs réseau externes non concluantes sont distingués des liens confirmés cassés.
- Seules des données techniques publiques sont consignées. Pas de votes, statistiques visiteurs, secrets ni données de modération. Les rapports JSON sont conservés quatorze jours dans les artefacts GitHub Actions. Aucun changement de contenu ni correction automatique de lien ou de photo.
- Les contrôles sont indépendants du déploiement. Le workflow peut être lancé manuellement et ses résultats consultés dans Actions > Monitor Post-Punk Daily. Les horaires GitHub peuvent être retardés, et les déclencheurs programmés désactivés après une longue période d'inactivité du dépôt public.
- Le suivi ChatGPT horaire et le bilan hebdomadaire existants ont vocation à consolider les anomalies, sans répéter les incidents inchangés ni traiter les blocages externes comme des pannes avérées.

Procédure : consulter le détail de l'exécution, vérifier la ressource et corriger seulement après confirmation (notamment droits photographiques et liens officiels). Relancer le workflow après correction.

## Qualification des contrôles (21 décembre 2026)
Un échec initial de photo déclenche un seul rechargement du journal pour toutes les images concernées. L'échec initial reste visible dans la catégorie photo_retry (indéterminée) ; une photo encore absente après ce rechargement reste une panne média et fait échouer le contrôle complet. Un lien de repli, une image de substitution ou une réponse HTTP seule ne compte pas comme photo affichée. Les tests de reprise sont synthétiques, sans accès réseau. Aucun téléchargement, changement de photo, contournement de TLS ou de restriction fournisseur.
Les deux workflows portent le même nom : distinguer monitor.yml (contrôle disponibilité/médias) de health.yml (diagnostics de liens/lecteurs). Le succès de health.yml, d'un push ou d'une exécution manuelle ne prouve pas la ponctualité des déclenchements schedule de monitor.yml. Le suivi indépendant doit filtrer le champ path des résultats GitHub et signaler un retard de contrôle sans déclarer le site indisponible sur ce seul fait.

## Secours photographique sourcé (21 décembre)
Bureau de Change : photo officielle Alcopop! Records en premier, ancien lien Wall of Sound PR en secours. Les deux candidats sont contrôlés par le registre des droits ; aucun fichier photo n'est hébergé localement faute de licence. Le crédit et le lien de source changent ensemble lorsque la photo de secours est affichée. Une erreur des deux hébergeurs conduit au lien de source, sans boucle de tentatives. Si les deux sondes build échouent, le navigateur peut encore tenter les deux liens : le contrôle réel décide si l'image a été affichée. Tests navigateur synthétiques FR/EN : échec primaire et double échec.
