# Thèmes saisonniers et festivals

- La page publique et les permaliens artistes appliquent automatiquement le thème dans l’en-tête, selon le calendrier Europe/Paris. Pas de modification des fiches, lecteurs, votes, statistiques ou aperçus WhatsApp.
- Configuration : `data/theme-calendar.json`. Les thèmes annuels sont récurrents (y compris les plages franchissant le 31 décembre). Le thème normal revient hors période.
- Les festivals ont priorité sur les thèmes annuels, de sept jours avant leur ouverture jusqu’à leur dernier jour inclus. En cas de chevauchement, une manifestation déjà commencée prime ; toutes les manifestations concernées sont liées dans l’en-tête. Les couleurs et illustrations originales résident dans `data/themes.css`.
- Seules les dates confirmées par un organisateur ou un agenda institutionnel sont renseignées. Les dates inconnues restent `null` et ne déclenchent rien. Ne jamais reconduire automatiquement les dates d’une édition passée. Vérifier les sites officiels et actualiser les dates et sources du JSON pour chaque nouvelle édition.
- La liste de veille comprend Route du Rock (hiver et été), Binic Folks Blues, Pies Pala Pop, Very Rock Trip, God Save The Kouign, Trans Musicales et Bars en Trans. Ajouter les festivals rock/post-punk bretons pertinents avec une source officielle et une palette CSS adaptée.
- Les thèmes ne font appel à aucun service tiers, aucune donnée personnelle et aucune animation. Le site conserve son thème normal si le calendrier n'est pas disponible.

- Identité du journal : le logo P. existant est affiché dans l’en-tête public, à côté du nom blanc et du point rouge, également sur les permaliens. Le sapin de Noël est une illustration originale (gravure de sapin vert, étoile rouge, neige blanche, mini-vinyles, guitare électrique et guirlande en forme d’onde sonore), optimisée en WebP (`data/christmas-tree.webp`), servie localement et séparée du titre pour éviter les superpositions. Les autres illustrations saisonnières restent inchangées.

- Dans l’en-tête, le fond noir du logo se fond dans l’anthracite `#141414` de la page, sans modifier le favicon original ni le point rouge.

- Variante retenue pour Noël : adaptation du visuel de référence transmis par Hugues, dans un style sérigraphie/fanzine punk, avec étoile et éclairs rouges, guitare électrique, cadeaux, guirlande et touches vert sapin. L’illustration est isolée sur fond transparent (`data/christmas-fanzine.webp`) afin de conserver le vrai logo et le titre HTML accessibles, sans doublon. L’illustration précédente est conservée dans le dépôt.
