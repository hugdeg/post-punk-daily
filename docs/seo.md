# Référencement — Post-Punk Daily

Les pages individuelles, titres, descriptions, URLs canoniques, aperçus Open Graph et Twitter, contenu HTML initial et données Schema.org (WebSite, CollectionPage, BlogPosting, MusicGroup, MusicAlbum, MusicEvent) sont générés depuis les découvertes et annonces existantes. Aucun texte ni donnée musicale inventés. Le rendu interactif reste inchangé; le titre de chaque artiste permet désormais d'ouvrir sa fiche individuelle.

Le sitemap XML est régénéré à chaque publication, sans date de modification artificielle. Il comprend l'accueil, les fiches et la confidentialité. L'administration conserve noindex,nofollow et ses protections d'accès. Le site utilise son domaine personnalisé à la racine. Les URLs canoniques et le sitemap utilisent exclusivement cette adresse HTTPS.

Le script check_seo.py vérifie chaque page avant déploiement, puis sur le site publié : sitemap, canonical, description, titres uniques, métadonnées sociales, liens HTML, contenu statique et structures JSON-LD. Les résultats sont dans le workflow Publish Post-Punk Daily. Les données structurées sont descriptives, pas une promesse de résultat enrichi ou d'indexation. Aucun pixel, cookie ou nouveau service payant.

## Indexation et mesure externe

Ajouter la propriété URL-prefix https://post-punk-daily.deghorain.com/ dans Google Search Console et vérifier sa propriété via la méthode HTML (fichier ou balise fourni par Google). Soumettre https://post-punk-daily.deghorain.com/sitemap.xml puis importer la propriété dans Bing Webmaster Tools ou la vérifier séparément et soumettre le sitemap. Le propriétaire du compte doit autoriser cette étape. Les rapports impressions, clics, CTR, position, indexation et erreurs d'exploration dépendent des données remontées par ces services; ils ne sont pas disponibles tant que la propriété n'est pas vérifiée. Ne pas inventer de trafic ni utiliser de requêtes site: comme mesure exhaustive.


La description promotionnelle de l'accueil est consacrée uniquement aux découvertes musicales (voir `docs/communication.md`). Les annonces d'albums et de concerts conservent leurs données structurées et leurs rubriques ; la veille n'est pas modifiée.
