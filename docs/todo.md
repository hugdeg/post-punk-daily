# Suivi des tâches — Post-Punk Daily

## À faire — Vérification éditoriale Gemini (20/12/2026)

- [x] Préparer le workflow GitHub Actions manuel `.github/workflows/gemini-peer-review.yml`.
- [x] Préparer le script `scripts/gemini_peer_review.py` et le jeu d'essai PLUM.
- [ ] Créer une clé Gemini API avec quota gratuit éligible et l'enregistrer dans le secret GitHub Actions `GEMINI_API_KEY` (ne jamais la committer).
- [ ] Déclencher manuellement le workflow et examiner le rapport obtenu.
- [ ] Compléter le dossier PLUM avec des preuves vérifiées, et distinguer la revue contradictoire par IA de la vérification factuelle indépendante des URL.
- [ ] Vérifier les limites, conditions de confidentialité et coût réel de l'API avant automatisation.
- [ ] Décider de l'intégration quotidienne seulement après un essai concluant ; conserver la validation humaine et le blocage des anomalies.
- [ ] Mettre à jour la page publique Sources/IA uniquement lorsque le contrôle Gemini est réellement opérationnel.

**État :** intégration technique préparée, aucun test Gemini exécuté faute de secret API configuré.

## En-tête public et Noël (20/12/2026)

- [x] Intégrer le logo P. existant dans l’en-tête public, conserver le nom blanc et le point rouge.
- [x] Remplacer le sapin géométrique par une illustration de sapin réaliste, non photographique, vert, blanc et rouge avec références musicales et post-punk.
- [x] Adapter le visuel de référence en sérigraphie punk : guitare, étoile et éclairs rouges, touches de vert et cadeaux.
- [ ] Confirmer le rendu sur la page déployée, sur mobile et ordinateur.

## Nouvel An — RV-004 (20/12/2026)

- [x] Faire valider la maquette New Year · New Noise.
- [x] Adapter l’illustration 2027 à l’en-tête et conserver le logo officiel.
- [x] Programmer le thème du 26 décembre au 5 janvier, sans millésime obsolète les années suivantes.
- [ ] Confirmer le déploiement et le rendu sur mobile et ordinateur.

## En-tête compact — RV-005 (21/12/2026)

- [x] Faire valider la maquette épurée.
- [x] Adapter l’en-tête public et les permaliens, préserver logo, liens et thèmes saisonniers.
- [ ] Confirmer le rendu réel et les tests de déploiement sur mobile et ordinateur.

## À faire — Identité graphique (20/12/2026)

- [ ] Retrouver ou récupérer le visuel original de marque Post-Punk Daily (fichier source si possible).
- [ ] Remplacer **uniquement le rose par du rouge** dans ce visuel : conserver le fond sombre, le blanc, la composition, la typographie et tous les autres éléments sans refonte ni ajout de signature.
- [ ] Soumettre la version modifiée pour validation avant déclinaison sur les réseaux sociaux ou modification du site.

**État :** en attente du visuel original pour réaliser une modification fidèle.

## À faire — Découverte spéciale Noël (25/12/2026)

- [ ] Rechercher et vérifier une découverte post-punk/punk/new wave/garage liée à Noël, au lendemain de Noël, à l'hiver ou aux fêtes, de préférence par un groupe encore actif.
- [ ] Examiner en priorité la piste **The Rats (Gand) — « Boxing Day »** : vérifier l'identité du groupe, la date de sortie, l'activité récente, les crédits et le lien Bandcamp auprès de sources fiables avant de la retenir.
- [ ] Préparer une fiche courte, un lien d'écoute et un visuel de Noël noir/blanc/rouge cohérent avec la marque.
- [ ] Soumettre la proposition à validation humaine avant toute publication le **vendredi 25 décembre 2026** ; ne pas programmer de publication automatique sans accord.
- [ ] Si aucune découverte solide ne convient, conserver la découverte quotidienne habituelle.

**État :** proposition de Noël à vérifier et à valider ; aucune publication autorisée.

## À faire — Validation unique et diffusion multiréseaux (20/12/2026)

- [ ] Ajouter dans l'administration Post-Punk Daily un bouton **« Approuver la publication »** comme validation éditoriale unique d'une découverte.
- [ ] Après validation, préparer le message WhatsApp pour partage assisté (ne pas supposer que l'envoi sur une chaîne WhatsApp est détectable automatiquement).
- [ ] Déclencher automatiquement la publication sur les réseaux effectivement connectés et autorisés (Facebook, Instagram, Threads, Bluesky en priorité), avec textes et formats adaptés.
- [ ] Mettre en place une orchestration fiable (GitHub Actions ou service adapté), déduplication, reprises sur erreur et suivi des statuts/liens par réseau dans Supabase.
- [ ] Ajouter un mode de test sans publication réelle ; tester les autorisations et les API de chaque réseau avant activation.
- [ ] Bloquer toute diffusion sans approbation explicite et conserver un historique des validations et échecs.

**État :** mécanisme à développer ; aucune publication automatique multiréseaux active.

## Veille quotidienne simplifiée — 27/12/2026

- [x] Conserver la priorité FIFO des suggestions déjà validées et la validation ChatGPT unique pour les découvertes IA.
- [x] Fast path GitHub pour une nouvelle découverte atomique limitée aux trois fichiers publics; contrôles techniques complets sur les autres changements.
- [x] Déclenchement des playlists uniquement après confirmation du partage WhatsApp; contrôle ciblé d'un ID.
- [ ] Confirmer en conditions réelles le prochain artiste accepté : site, Facebook, aperçu WhatsApp, puis playlists après partage.
- [ ] Enrichissement indépendant des sources (normalisation URL, médias/labels, flux RSS vérifiés, synchronisation Sources) : étendre le registre existant sans bloquer la publication.
- [ ] Graphe de connaissances privé : relations vérifiées artiste/source, y compris propositions non publiées; visualisation et filtres PPD Admin; aucune exposition des décisions/pseudonymes privés.

## Séparation des diffusions — 27/12/2026

- [x] Message WhatsApp fourni sans attendre Facebook, permalien vérifié prioritaire, écoute officielle en repli.
- [x] Facebook photo autorisée sinon texte/lien, sans upload non autorisé ni nouvelle mutation si résultat incertain.
- [x] Déploiement distinct de la vérification d'image WhatsApp et reprise bornée sur échec éditorial.
- [ ] Recette réelle des nouveaux replis Facebook et de la reprise lors d'une publication validée ou d'un incident réel ; ne jamais publier de fixture.
