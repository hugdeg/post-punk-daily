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
