# Post-Punk Daily — Plan projet et suivi d'avancement

> Référentiel initial au **20 décembre 2026**. Ce document est une photographie consolidée des décisions et des tickets connus, **pas** un audit exhaustif de production. Une fonctionnalité présente dans le code n'est pas nécessairement vérifiée en production.
>
> **Source opérationnelle :** [GitHub Issues](https://github.com/hugdeg/post-punk-daily/issues). Les tickets et leurs preuves priment sur les statuts synthétiques ci-dessous.

## Conventions de statut

- **✅ Réalisé** : preuve de réalisation connue (sans prétendre à un audit complet).
- **🟡 En cours** : travail commencé, non achevé ou non déployé.
- **⬜ À faire** : travail restant.
- **🔎 À vérifier** : existence ou fonctionnement à contrôler avant clôture.
- **⏸️ Plus tard** : idée V2, hors périmètre immédiat.

**Règle de gestion :** toute tâche non achevée, bloquée, reportée ou non vérifiée reste ouverte dans GitHub Issues, avec priorité, responsable, dépendances, critères d'acceptation et lien vers la preuve (PR, test, capture ou rapport). Ne jamais assimiler « code écrit » à « déployé et testé ».

## Priorités transverses

| Ordre | Chantier | Objectif / dépendance |
|---|---|---|
| P0 | Fiabilité, sécurité et sauvegardes | Précondition à toute mise en service automatisée |
| P0 | Noël 2026 | Édition et visuel spécial Noël à préparer |
| P1 | Publication multiréseaux | Tests, autorisations, déploiement, validation explicite |
| P1 | SEO technique | Indexation, sitemap, métadonnées et mesure |
| P1 | Refonte visuelle et UX | Maquettes validées avant diffusion amplifiée |
| P1 | Veille et qualité des fiches | Sources, doublons, médias et lecteurs |
| P2 | Statistiques et croissance | Tableau de bord, analyse, horaires |
| P2 | Participation, playlists, bilingue | Après fiabilisation du socle |
| V2 | Radio et personnalisation | Pas de développement immédiat |

## 01 — Socle web, hébergement et exploitation
- ✅ Domaine post-punk-daily.deghorain.com, GitHub Pages et HTTPS opérationnels lors des échanges précédents.
- ✅ Site public et pages de découverte existants.
- 🔎 Vérifier la configuration DNS/HTTPS, la disponibilité et les déploiements récents.
- 🔎 Tester responsive, navigation mobile et grand écran.
- 🟡 Finaliser favicon, déclinaisons du logo et cohérence des assets.
- 🔎 Contrôler sauvegardes et **test réel de restauration**.
- ⬜ Supervision, alertes d'échec, journal des déploiements et procédure de reprise.

## 02 — Refonte visuelle et expérience utilisateur
- 🟡 Identité noir/blanc/rouge et premières améliorations de mise en page engagées.
- ⬜ Audit visuel de l'accueil, découvertes, fiches, administration, statistiques, confidentialité et mobile.
- ⬜ Maquettes mobile + desktop et validation éditoriale.
- ⬜ Harmoniser typographie, couleurs, espacements, boutons, cartes, photos, crédits et pictogrammes.
- ⬜ Mettre en avant la découverte du jour et le journal.
- 🔎 Vérifier les zones « Écoutez », « Plus d'infos », « Partager », les réseaux et services musicaux.
- 🔎 Vérifier lecture au premier clic, lecteurs visibles par défaut et arrêt inter-services.
- ⬜ Tests accessibilité clavier/contrastes/lecteurs d'écran, performance et non-régression SEO.
- ⬜ Déploiement progressif après validation des maquettes.

## 03 — Veille, sélection et suivi musical
- ✅ Automatisation de découverte quotidienne à 6 h 30 identifiée comme active.
- ✅ Processus éditorial accepté/refusé/connu et suivis séparés défini.
- 🟡 Enrichissement des sources : Discogs, MusicBrainz, Bandcamp, labels indépendants et festivals.
- 🔎 Vérifier dédoublonnage, exclusion des artistes déjà présentés et règles actif/inactif (1 inactif par semaine).
- 🔎 Vérifier diversité des sous-genres et équilibre moins orienté dark.
- 🔎 Contrôler suivi albums/EP, sorties du vendredi, concerts Bretagne (Rennes prioritaire) et festivals.
- 🔎 Vérifier l'ajout automatique de nouveaux labels.
- ⬜ Journal de provenance, qualité des sources et alertes de veille défaillante.
- ⬜ Édition spéciale Noël : artiste, texte, visuel et publication validés.

## 04 — Fiches artistes, photos et lecteurs
- ✅ Pages et journal des découvertes présents.
- 🟡 Fiches : origine, drapeau, sous-genre, formation, meilleur/dernier album, liens et vidéo.
- 🔎 Contrôler photos authentiques, crédits et autorisations.
- 🔎 Contrôler Bandcamp par défaut, YouTube en repli, chargement et arrêt des lecteurs concurrents.
- 🔎 Contrôler liens Discogs, réseaux officiels, Deezer/Spotify/Qobuz/Apple Music et partage.
- 🔎 Vérifier les aperçus WhatsApp, image OG et affichage mobile.
- ⬜ Tests automatiques de liens, médias, accessibilité et erreurs de chargement.

## 05 — Publication multiréseaux
- ✅ Étude et préparation technique ; tests unitaires/CI annoncés réussis.
- 🟡 **Non activé en production** : aucun envoi social réel confirmé.
- ⬜ Vérifier comptes et autorisations Meta (Facebook Page, Instagram professionnel).
- ⬜ Migration Supabase contrôlée, fonctions, registre des publications, interface privée.
- ⬜ Sauvegarde/restauration du registre sans doublons.
- ⬜ Secrets Actions, appels non publiants, fusion de la PR brouillon #6, contrôle du déploiement.
- ⬜ Date de démarrage et validation explicite ; ne pas republier l'historique.
- ⬜ Premier test réel Facebook/Instagram autorisé ; WhatsApp avec validation et partage compatible.
- ⬜ Supervision, idempotence, relances et erreurs.
- ⬜ Étude Threads, Bluesky, Mastodon, Telegram, X selon API et coûts.
- 🔗 [Issue #7 — activation multiréseaux](https://github.com/hugdeg/post-punk-daily/issues/7).

## 06 — Reels et formats sociaux
- ✅ Direction artistique verticale 9:16 et voix masculine française décidées.
- ✅ Maquette graphique PLUM générée (pas la vidéo finale).
- 🟡 Prototype vidéo identifié dans l'outil de création ; statut éditorial final à confirmer.
- ⬜ Texte factuel sourcé et validation éditoriale PLUM.
- ⬜ Véritables photos de presse avec droits/crédits ; logo **officiel** et URL du site.
- ⬜ Voix off, sous-titres, montage, contrôle musique/droits, export MP4.
- ⬜ Validation du Reel complet avant publication.
- ⬜ Gabarit réutilisable, contrôle qualité et automatisation future.
- ⬜ Visuel spécial Noël distinct de la production du Reel.

## 07 — SEO et visibilité
- ⬜ Audit d'indexabilité, architecture et performances.
- 🔎 Google Search Console et Bing Webmaster Tools.
- 🔎 sitemap.xml, robots.txt, HTTPS, codes HTTP et canoniques.
- 🟡 Titres uniques, meta descriptions, liens internes, slugs et contenus éditoriaux.
- ⬜ Schema.org adapté (MusicGroup, Article/BlogPosting selon le contenu).
- 🔎 Open Graph / Twitter Cards et aperçus sociaux.
- 🟡 Alt text, poids des images et Core Web Vitals sur mobile.
- ⬜ Stratégie mots-clés FR/EN, hreflang après internationalisation.
- ⬜ Mesure des impressions, clics, CTR, positions et erreurs d'indexation.

## 08 — Statistiques, audience et optimisation
- ✅ Principes de mesure et de conservation des données définis.
- 🟡 Tableau de bord et bilan hebdomadaire automatisé identifiés.
- 🔎 Exclure les propres visites et contrôler le consentement/confidentialité.
- 🔎 Qualité des données, trafic anormal, provenance et bots.
- ⬜ Entonnoir découverte → écoute → partage → engagement.
- ⬜ Comparaison des horaires de publication par réseau et tests mesurés.
- ⬜ Rapport éditorial régulier avec décisions d'optimisation.

## 09 — Administration, réactions et propositions visiteurs
- 🟡 Administration privée, avis et modération : vérifier le niveau réel de livraison.
- 🔎 Contrôler qu'un seul compte autorisé accède aux fonctions sensibles.
- ⬜ Formulaire « Proposer un artiste » : nom obligatoire, lien facultatif.
- ⬜ API sécurisée, validation, anti-abus, dédoublonnage, file privée Supabase.
- ⬜ Notification bornée à la boîte dédiée, validation de la redirection, traitement sourcé sans publication automatique.
- ⬜ Tests injection, limites de débit, RLS, confidentialité, rétention, restauration.
- 🔗 [Issue #4 — propositions visiteurs](https://github.com/hugdeg/post-punk-daily/issues/4).

## 10 — Playlists et plateformes musicales
- ✅ Principe des playlists mult plateformes et usage Soundiiz défini.
- 🟡 Vérifier intégration effective et autorisations Deezer/Soundiiz.
- 🔎 Contrôler titres ajoutés, doublons, correspondances et indisponibilités.
- ⬜ Automatiser les ajouts après validation explicite.
- ⬜ Exposer liens fiables vers playlists et autres plateformes, surveiller les échecs.

## 11 — Internationalisation
- ✅ Besoin FR/EN formalisé.
- ⬜ Détection de langue navigateur et sélecteur accessible FR/EN.
- ⬜ Préférence mémorisée, retour en mode automatique et maintien du contexte.
- ⬜ Traduction interface, fiches, confidentialité, statistiques et tutoriel.
- ⬜ URL indexables, lang/hreflang, sitemap, canoniques et aperçus.
- ⬜ Publication bilingue automatisée avec contrôle éditorial et tests.
- 🔗 [Issue #3 — français/anglais](https://github.com/hugdeg/post-punk-daily/issues/3).

## 12 — Sécurité, RGPD, conformité et qualité
- ✅ Politique de conservation définie : stats détaillées 13 mois, avis 24 mois après modification, sauvegardes 30 jours.
- 🟡 Gestion des crédits et droits photo, transparence sur les lecteurs externes.
- 🔎 Contrôler consentement, confidentialité et retrait des préférences.
- 🔎 Auditer GitHub, Supabase, rôles, RLS, secrets et permissions.
- 🔎 Investiguer trafic anormal sur données agrégées sans collecte individuelle supplémentaire.
- 🔎 Vérifier tests de restauration, journal d'audit, disponibilité, sécurité des API.
- 🔎 Surveiller liens cassés ; une issue automatique antérieure a été clôturée, ce qui ne remplace pas un contrôle permanent.
- ⬜ Revue de sécurité avant toute automatisation de publication.

## 13 — Gouvernance et documentation du projet
- 🟡 Étude du nom « Post-Punk Daily » à finaliser et décision documentée.
- 🟡 Centralisation des tickets GitHub et application de la règle « tout inachevé reste ouvert ».
- ⬜ Créer une issue par action restante ou sous-tâche vérifiable, sans doublons.
- ⬜ Ajouter priorité, statut, propriétaire, échéance, dépendances, critères d'acceptation et preuves.
- ⬜ Créer une page publique « Projet / Avancement » sur GitHub Pages, dérivée d'une source de vérité maintenable.
- ⬜ Distinguer **information publique** (roadmap, réalisations) et informations privées (secrets, incidents, données d'utilisateurs).
- ⬜ Automatiser la synthèse depuis Issues et vérifier les liens.
- ⬜ Revue hebdomadaire et archivage des décisions.

## 14 — V2 : idées, non engagées
- ⏸️ Radio musicale **en flux continu** avec découvertes et classiques.
- ⏸️ Émissions éditoriales et focus thématiques ; voix naturelle personnalisée.
- ⏸️ Recommandations musicales personnalisées et enrichissements communautaires.
- ⏸️ Automatisation avancée des vidéos après validation de la V1.

## Jalons proposés (non contractualisés)
- **24/12/2026** : édition spéciale Noël prête.
- **Fin décembre 2026** : Reel PLUM validé et audit des blocages prioritaires.
- **Janvier 2027** : SEO technique, refonte prioritaire et activation multiréseaux **uniquement après tests et autorisation**.
- **Février 2027** : statistiques, audience, playlists, participation, bilingue.
- **Mars 2027** : chaîne éditoriale V1 largement automatisée.
- **Après V1** : idées V2.

## Mode opératoire de mise à jour
1. Ouvrir ou mettre à jour l'issue de la tâche avant de commencer.
2. Ajouter la preuve de développement (commit/PR) et les tests.
3. Distinguer déploiement, recette et vérification de production.
4. Clôturer seulement quand les critères d'acceptation sont vérifiés.
5. Mettre à jour cette synthèse à chaque jalon, idéalement via automatisation GitHub Actions.
6. Ne publier sur GitHub Pages aucune donnée personnelle, clé API, détail d'incident exploitable ou information d'administration sensible.

**Dernière consolidation : 20/12/2026.**
