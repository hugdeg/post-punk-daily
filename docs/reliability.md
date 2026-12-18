# Surveillance technique — Post-Punk Daily

- Chaque heure à :17 UTC : contrôle en lecture seule du site public, catalogue, dernière fiche, confidentialité, administration, API et script communautaires.
- Tous les jours à 05:45 UTC (06:45 en hiver, 07:45 en été à Paris) : Chromium vérifie les fiches rendues, images et mentions de crédit, consentement et chargement des lecteurs; sondes des liens externes et des annonces.
- Les sondes horaires mesurent la durée de réponse HTTP et signalent une lenteur répétée au-delà de 4 secondes. Ce n'est pas une mesure de Core Web Vitals ni une garantie de disponibilité continue.
- Une réponse HTTP valide d'un lecteur ne prouve pas qu'un morceau est effectivement audible. Les tests ne déclenchent pas de lecture. Les blocages antibot, authentifications, limitations de débit et erreurs réseau externes non concluantes sont distingués des liens confirmés cassés.
- Seules des données techniques publiques sont consignées. Pas de votes, statistiques visiteurs, secrets ni données de modération. Les rapports JSON sont conservés quatorze jours dans les artefacts GitHub Actions. Aucun changement de contenu ni correction automatique de lien ou de photo.
- Les contrôles sont indépendants du déploiement. Le workflow peut être lancé manuellement et ses résultats consultés dans Actions > Monitor Post-Punk Daily. Les horaires GitHub peuvent être retardés, et les déclencheurs programmés désactivés après une longue période d'inactivité du dépôt public.
- Le suivi ChatGPT horaire et le bilan hebdomadaire existants ont vocation à consolider les anomalies, sans répéter les incidents inchangés ni traiter les blocages externes comme des pannes avérées.

Procédure : consulter le détail de l'exécution, vérifier la ressource et corriger seulement après confirmation (notamment droits photographiques et liens officiels). Relancer le workflow après correction.
