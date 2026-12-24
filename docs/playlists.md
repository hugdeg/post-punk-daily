# Playlists PPD sans IA

Après chaque déploiement Pages réussi, un workflow indépendant contrôle le catalogue
publié. L'échec d'une playlist n'annule jamais la publication du site. Il produit
un rapport et un CSV de métadonnées Soundiiz dans les artefacts GitHub Actions ; la
dernière découverte non confirmée déclenche un échec visible et une alerte.
Les titres historiques sont contrôlés, pas ajoutés rétroactivement automatiquement.
Aucune piste audio n'est téléchargée ni diffusée.

- Deezer maître : https://www.deezer.com/playlist/16120901463. Lecture via API officielle ;
  ajout si correspondance unique artiste/titre explicite, autorisation disponible,
  contrôle avant ajout puis relecture. Ne pas utiliser de cookie ni API non officielle.
  Secret GitHub facultatif PPD_DEEZER_ACCESS_TOKEN (jeton OAuth autorisé manage_library
  pour cette playlist ; ne jamais publier ni remettre dans le chat). Sans jeton valide,
  le rapport signale le blocage ; l'ouverture de nouvelles applications Deezer est
  actuellement incertaine ; ne pas créer d'intégration officieuse.
- Soundiiz : connecter Deezer et YouTube, utiliser l'unique synchronisation gratuite
  Deezer vers la playlist YouTube PPD en mode quotidien. Vérifier la configuration et
  la dernière exécution dans Soundiiz. L'API Soundiiz nécessite Creator (payant) :
  aucune souscription. Le CSV est un export de métadonnées pour import manuel si
  nécessaire, pas un remplacement de la playlist maître.
- YouTube : pour contrôle et ajout direct indépendant, facultativement configurer
  variable GitHub PPD_YOUTUBE_PLAYLIST_ID et secrets PPD_YOUTUBE_CLIENT_ID,
  PPD_YOUTUBE_CLIENT_SECRET, PPD_YOUTUBE_REFRESH_TOKEN (OAuth autorisé par le
  propriétaire, scope youtube.force-ssl). Utiliser un projet Google Cloud gratuit ;
  aucune facturation. Si Soundiiz est activé, privilégier la synchronisation native
  pour éviter des processus concurrents ; ne pas configurer l'ajout direct en parallèle.
  Seul l'identifiant vidéo publié est utilisable, jamais un résultat approximatif.
  Sans ID vidéo, laisser en attente. L'identifiant de la playlist YouTube reste à
  confirmer. Le rapport ne prétend jamais confirmer une exécution Soundiiz.

Les lecteurs existants, les textes et les choix de suivi ne sont pas modifiés.
Le workflow peut être lancé manuellement depuis Actions ; ne pas lancer sur une branche
tierce. Les secrets ne sont ni stockés dans le dépôt ni écrits dans le rapport.
