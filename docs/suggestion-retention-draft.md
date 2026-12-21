# Propositions visiteurs — préparation de rétention (NON ACTIVÉE)

Projet de décision à soumettre au responsable du traitement. Aucune durée ci-dessous n'est une durée légalement imposée ; adapter aux finalités, puis valider avant migration ou modification de la notice publique. Référence : https://www.cnil.fr/fr/cnil-direct/question/dois-je-fixer-une-duree-de-conservation-des-donnees-dans-mon-fichier.

| État | Proposition | Traitement envisagé |
|---|---|---|
| En cours, y compris accepted non publié | Relance de modération au-delà de 180 jours | Ne jamais retirer automatiquement de la file FIFO ni prendre de décision éditoriale ; revue de l'administrateur |
| Refusé, doublon, échec terminal | 90 jours après décision documentée | Retirer les données de contribution privées non nécessaires |
| Accepté et effectivement publié | 180 jours après publication confirmée | Retirer les données de contribution privées non nécessaires ; conserver la fiche éditoriale et son attribution publique justifiée tant que publiée, sous réserve d'une demande de retrait |

Distinguer historique minimal anti-doublon (identité artistique confirmée, sans pseudonyme ni URL arbitraire) de la soumission et de son éventuel crédit public. Les URLs saisies peuvent contenir des informations personnelles, y compris des paramètres ; ne pas conserver un hash non salé d'une URL arbitraire comme prétendue anonymisation. Avant suppression/anonymisation effective, créer et tester le dédoublonnage sur une identité éditoriale minimisée ; vérifier la contrainte UNIQUE actuelle et la RPC d'intake afin de préserver les refus et les attributions existantes. Conserver les sauvegardes pendant leur rotation déjà validée (30 jours) ; prévoir un traitement des retraits après restauration et traiter séparément les exemplaires déjà partagés sur des réseaux. Les délais de publication sont indépendants des durées de conservation.

## Prévisualisation uniquement

Le fichier `scripts/retention_suggestions_preview.sql` ne crée aucune fonction, ne modifie aucune table et ne retourne que des comptages. Exécuter dans le connecteur SQL privé, jamais en API publique. L'horloge de référence est UTC et les dates manquantes/cas incohérents sont classés `review_required`, sans effacement. Aucun mécanisme destructif n'est implémenté ou activé. Après validation, construire une migration séparée, une simulation en PGlite, une procédure de retrait de crédit/fiche et une restauration testée. Actualiser la notice publique seulement lorsque les durées sont réellement approuvées et appliquées.
