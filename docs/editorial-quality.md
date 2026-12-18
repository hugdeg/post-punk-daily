# Qualité éditoriale — Post-Punk Daily

Avant publication, vérifier l'identité, l'origine, le statut d'activité, les dates et les liens auprès de sources primaires (artiste, label, Bandcamp officiel, organisateur ou salle). Recouper avec une source indépendante quand disponible. Ne jamais inventer une ville, une date ou une source : laisser l'information explicitement non confirmée ou ne pas publier l'annonce. Distinguer dates numériques et physiques, sortie annoncée et sortie passée, annulation et confirmation. Distinguer appréciation musicale et fait vérifiable. Employer des dates absolues pour les archives, varier les textes et préserver la cohérence du message WhatsApp et de la fiche. Priorité à une diversité internationale réelle, sans quota artificiel. Ne publier une découverte qu'après validation de Hugues. Ne pas modifier les images ni le registre de droits dans ce processus.

## Registre obligatoire

Pour chaque artiste, ajouter ou mettre à jour son entrée par identifiant dans `docs/editorial-review.json` (version 1). Renseigner `checkedOn` (AAAA-MM-JJ), `reviewed` (copie exacte des champs name, date, city, country, genres, desc, whatsappMessage, source, bandcamp, youtubeId, albumUrl, infoUrl ; null en cas d'absence), `sources` (liste d'objets type primary/secondary, url, supports décrivant précisément les faits confirmés), et `note` (limites, nuances, points non confirmés). Documenter le lien d'écoute direct réellement utilisé dans WhatsApp et la source affichée. La date de la fiche est la date de validation et non la date de sortie.

Pour les albums et concerts, chaque entrée dans `data/albums.json` ou `data/concerts.json` porte une propriété `verification` de même structure. Le snapshot `reviewed` contient artist, title, date, city, venue, url, source, description, status (null en cas d'absence). Ne pas publier de date non confirmée comme certaine.

Conserver les preuves existantes. Vérifier les sources avant toute modification des champs contrôlés, puis actualiser le snapshot. Publier données et preuves dans le même commit. Contrôler les doublons, les liens d'écoute directs et les formulations temporelles avant publication.

## Contrôle automatisé

`node scripts/check_editorial.mjs` bloque la publication si une preuve est absente, si les contenus diffèrent du snapshot, si un lien direct est absent ou si un doublon est détecté. Les avertissements (source primaire seule, variété, formulations relatives) servent à la revue éditoriale, sans blocage. Le rapport est archivé dans GitHub Actions et les tests négatifs vérifient le blocage des modifications non revues. Le contrôle structurel ne prouve pas automatiquement la véracité des sources : leur contenu doit être lu et rapproché de l'affirmation. La disponibilité des liens peut évoluer. Les droits photographiques restent traités séparément.
