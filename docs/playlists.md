# Playlists PPD sans IA

Dès qu'une nouvelle découverte approuvée est réellement publiée sur le site, le workflow
Pages vérifie son permalien et son titre public. Le job indépendant `playlists_after_site`
déclenche ensuite `PPD - Playlists sans IA` (mode apply) pour cet ID, sans attendre
le partage ni la confirmation WhatsApp, ni Facebook. Le workflow de playlists vérifie
à nouveau le permalien et réconcilie uniquement cet artiste via `--artist`.
Une relance ne doit pas dupliquer les pistes. Les builds programmés et modifications
techniques sans nouvelle découverte ne déclenchent pas cette opération.
La publication mobile transmet l'ID approuvé via son entrée Pages existante.
L'ancien fichier `ops/playlist-request.json` n'est plus un déclencheur et ne doit plus
être écrit après « Partagé ». L'échec d'une playlist n'annule ni ne bloque jamais
la publication du site. Rapport et CSV de métadonnées Soundiiz dans les artefacts.
Aucune piste audio n'est téléchargée ni diffusée.

- Deezer maître : https://www.deezer.com/playlist/16120901463. Lecture via API officielle ;
  ajout si correspondance unique artiste/titre explicite, autorisation disponible,
  contrôle avant ajout puis relecture. Ne pas utiliser de cookie ni API non officielle.
  Secret GitHub facultatif PPD_DEEZER_ACCESS_TOKEN (jeton OAuth autorisé manage_library
  pour cette playlist ; ne jamais publier ni remettre dans le chat). Sans jeton valide,
  le rapport signale le blocage ; l'ouverture de nouvelles applications Deezer est
  actuellement incertaine ; ne pas créer d'intégration officieuse.
- Soundiiz : connecter Deezer et YouTube, utiliser l'unique synchronisation gratuite
  Deezer vers la playlist YouTube PPD en mode quotidien. Après le changement de compte, vérifier la destination PLZNxJOLMOIko et la dernière exécution ; ne pas supposer que l'ancienne connexion autorise la nouvelle playlist. Vérifier la configuration et
  la dernière exécution dans Soundiiz. L'API Soundiiz nécessite Creator (payant) :
  aucune souscription. Le CSV est un export de métadonnées pour import manuel si
  nécessaire, pas un remplacement de la playlist maître.
- YouTube : pour contrôle et ajout direct indépendant, facultativement configurer
  les secrets GitHub PPD_YOUTUBE_CLIENT_ID,
  PPD_YOUTUBE_CLIENT_SECRET, PPD_YOUTUBE_REFRESH_TOKEN (OAuth autorisé par le
  propriétaire, scope youtube.force-ssl). Utiliser un projet Google Cloud gratuit ;
  aucune facturation. Si Soundiiz est activé, privilégier la synchronisation native
  pour éviter des processus concurrents ; ne pas configurer l'ajout direct en parallèle.
  Seul l'identifiant vidéo publié est utilisable, jamais un résultat approximatif.
  Sans ID vidéo, laisser en attente. La destination YouTube officielle est https://www.youtube.com/playlist?list=PLZNxJOLMOIko (compte Post-Punk Daily, lien fourni le 30 décembre 2026). Le script utilise cet identifiant fixe ; une ancienne variable GitHub ne peut plus rediriger le workflow. L'autorisation OAuth doit appartenir au compte habilité à modifier cette playlist. Le rapport ne prétend jamais confirmer une exécution Soundiiz.

Les lecteurs existants, les textes et les choix de suivi ne sont pas modifiés.
Le workflow peut être relancé manuellement depuis Actions pour un artiste déjà publié sur le site,
avec son identifiant ; mode check en lecture seule, mode apply pour réconcilier. Ne pas lancer sur une branche tierce. Les secrets ne sont ni stockés dans le dépôt ni écrits dans le rapport.

## Vérification du 24 décembre 2026

Soundiiz : synchronisation gratuite existante et activée, ID 2838167, quotidienne
vers 22 h 02 ; mode Replace déjà configuré ; pas de modification de ces réglages.
Dernière exécution observée : 23 décembre, 13/14. Relance immédiate Premium, non utilisée.
Le titre studio Static Caravan – British Rail Class 170 Turbostar a été ajouté via
l'interface Soundiiz aux deux playlists et vérifié après rechargement :
Deezer 15 titres (track 2124514547), YouTube 14 (vidéo uZOQCi-Oduc).
Ancienne playlist YouTube (historique, remplacée le 30 décembre 2026).

## Alternative locale sans API ni abonnement (Mac)

Le programme facultatif utilise exclusivement l'interface web Soundiiz, dans un profil
Chromium local séparé et privé. Une connexion initiale doit être effectuée par le
propriétaire ; aucun cookie n'est exporté ou envoyé à GitHub. Le programme contrôle
le catalogue publié, les titres présents, les correspondances exactes ; il n'ouvre
jamais les lecteurs. Les cas ambigus restent à vérifier. Les vérifications locales sont faites sur les sept derniers jours, dès qu’un ID ou le titre éditorial change, et au maximum trois tentatives par destination non confirmée et par jour. Le worker recharge les choix de titres publiés avant toute opération. La playlist native Soundiiz reste également synchronisée
le soir. Attention : les changements d'interface ou une session expirée peuvent
interrompre le programme. Il n'a pas été exécuté sur le Mac du propriétaire.

Depuis le Terminal du Mac avec Python 3 et git :
```bash
git clone https://github.com/hugdeg/post-punk-daily.git ~/post-punk-daily
cd ~/post-punk-daily
bash scripts/install_playlists_mac.sh
```
Si le dépôt est déjà cloné, faire `git pull --ff-only` à la place du clone.
Le Mac doit rester éveillé et la session ouverte ; un iPhone seul n'offre pas cette
exécution locale permanente. Ne pas configurer l'ajout API en parallèle de ce worker.




## Reprise et traçabilité (30/12/2026)

- Le titre de playlist est indépendant de l'écoute de la fiche. `data/playlist-selections.json`
  permet d'enregistrer un choix éditorial explicite et les identifiants fournisseur vérifiés.
  Barrio Dinamita : **Una Cruz con su sangre**, Deezer 4404329581 (registre PL-001) ;
  aucune vidéo YouTube exacte confirmée : ne jamais substituer le lecteur de la fiche.
  The Rats : Boxing Day (pas « boxing day 4 ») ; Eddy Current Suppression Ring :
  Which Way To Go. Ne pas inventer d'identifiant.
- Le job immédiat après Pages et le rattrapage du workflow Monitor vérifient les permaliens (les pushes sur les sélections ou les scripts déclenchent eux aussi la réconciliation bornée après preuve live)
  et la présence réelle avant tout ajout. Le rattrapage est borné aux sept derniers jours,
  jamais de reprise historique illimitée. Les deux utilisent la même concurrence logique
  pour ne pas muter simultanément. Un morceau absent/ambigu/autorisation manquante reste
  visible, sans ajout approximatif. Une piste déjà présente n'est pas ajoutée deux fois.
- Les rapports sont persistés par OIDC dans `ppd_playlist_status`, visibles dans
  l'administration MFA : dates, titre, statuts indépendants Deezer/YouTube/Soundiiz.
  Les résultats ne prouvent pas le mécanisme de transfert Soundiiz.
- Sans OAuth autorisé, la réconciliation indique l'autorisation manquante et ne contourne
  pas les limitations. Soundiiz gratuit reste quotidien, pas une API instantanée.

## Maintien des preuves et rattrapage des anciennes anomalies

Le workflow Monitor consulte maintenant son registre privé des statuts non confirmés
et reprend au plus dix titres plus anciens, en plus de la fenêtre récente de sept
jours. Ils sont traités par ancienneté du dernier contrôle (rotation), avec vérification
du permalien et correspondance exacte ; maximum vingt résultats. Aucune réconciliation
automatique avant le 24/12/2026. Si le registre est momentanément inaccessible, le
contrôle récent reste indépendant. La lecture du registre utilise uniquement OIDC et
renvoie les identifiants nécessaires, jamais le contenu des suggestions ni les secrets.

Le tableau de contrôle distingue « dernier contrôle » de « dernière présence confirmée »
par plateforme. Une perte d'autorisation ne fait donc plus disparaître la preuve
précédente ; inversement celle-ci ne prouve pas une présence actuelle. Un changement
du titre supprime les anciennes preuves rattachées à ce titre.

Soundiiz (vérification réelle le 30/12) : synchronisation 2844378,
Deezer 16120901463 vers YouTube PLZNxJOLMOIko, active, fréquence affichée Each Week,
mode Replace, dernière exécution 18/20. La playlist YouTube contrôlée ensuite
contenait 19 titres (dont Eddy Current), Barrio Dinamita absent. Le libellé de
fréquence est celui observé dans l'interface, pas une promesse de mise à jour quotidienne.
Aucun abonnement ajouté. Ne pas déclencher de remplacement automatique du contenu
en parallèle de la réconciliation directe. La vidéo exacte « Una Cruz con su sangre »
est à identifier ; le titre Bandcamp Flexidiscos et Deezer sont confirmés.

### Autorisation directe YouTube (à faire une fois par le propriétaire)

La lecture/écriture automatique GitHub nécessite les trois secrets déjà prévus.
Dans Google Cloud, créer ou sélectionner un projet gratuit, activer YouTube Data API v3,
configurer l'écran de consentement et un client OAuth (type Application de bureau).
Le propriétaire doit autoriser l'accès avec le compte qui contrôle PLZNxJOLMOIko.
Un refresh token d'une application externe en mode Testing peut expirer rapidement :
utiliser une configuration OAuth pérenne conforme à la documentation Google.
Ne jamais envoyer les secrets dans ChatGPT, ni les copier dans les fichiers du dépôt.
Les enregistrer uniquement dans les secrets Actions du dépôt, puis lancer un contrôle
en lecture seule du workflow playlist avant toute écriture. Si le compte n'a pas
accès à la playlist, arrêter et corriger l'identité, ne pas utiliser une autre playlist.


## Correction autonome et intervention humaine (02/01/2027)

Une recommandation éditoriale explicite peut identifier le morceau même si le lecteur
pointe vers l’album. Un choix dans playlist-selections.json reste prioritaire.
Les lectures API et le renouvellement OAuth sont retentés jusqu’à trois fois pour
les erreurs transitoires. Une mutation dont la réponse est perdue est suivie d’une
lecture de confirmation, jamais d'un deuxième POST aveugle ; sinon le rattrapage
existant reprendra au prochain passage. Les corrections de sélection déclenchent
le rattrapage Monitor dès le push, sans nouvelle planification.

Le rapport inclut next_actions : autorisation manquante ou refusée par plateforme
(regroupée par compte), recherche de métadonnées exacte par artiste et contrôle
Soundiiz. Une absence d’identifiant vidéo n’autorise pas un remplacement par un autre
morceau. L’agent de surveillance doit rechercher les preuves publiques, corriger la
sélection existante, puis contrôler le résultat ; demander une intervention humaine
uniquement si une autorisation, une reconnexion ou une décision éditoriale est requise.
Une autorisation ne doit jamais être transmise dans ChatGPT. Le suivi humain reste
dans l’administration. La voie d’écriture directe et le worker Mac ne doivent pas
muter simultanément ; aucune souscription Soundiiz n’est autorisée.
