# Continuer Post-Punk Daily sans ChatGPT

Conserver ce lien ainsi que [PPD Admin](https://post-punk-daily.deghorain.com/analytics/) dans les favoris Safari ou sur l'écran d'accueil de l'iPhone. Le Mac et le Raspberry Pi peuvent rester éteints. Aucun appel IA n'est nécessaire pour la collecte, la validation technique, le déploiement ni le partage manuel WhatsApp.

## Chaque matin (heure de Paris)

1. Dans PPD Admin, après connexion MFA, ouvrir Découverte > Pistes musicales RSS > Charger les pistes. La collecte est prévue à 04:15 UTC (05:15 hiver / 06:15 été), sous réserve de retards GitHub ; le rapport affiche son âge. Un contrôle indépendant est prévu à 05:45 UTC. Post-Punk.com et ses sous-domaines sont exclus de la veille et des sources des nouvelles fiches. Les résultats sont des pistes, pas des faits vérifiés. Vérifier les exclusions et les doublons.
2. Choisir l'une des deux méthodes : **Continuer sans ChatGPT — Copier le prompt complet** vers Gemini, Claude ou une autre IA ; ou **Rédiger une fiche manuellement**. Le formulaire compose le format public JSON localement, avec date de Paris, identifiant, textes FR/EN et messages d'écoute. Il ne valide pas les faits, ne transmet rien et ne stocke pas de brouillon.
3. Vérifier les faits, la photo (vrai groupe en priorité), le crédit et les liens officiels. Le JSON ne doit contenir ni identifiants privés, ni secrets, ni décisions de suivi. Ne pas inventer une autorisation photo. Une pochette doit être indiquée comme telle.
4. Coller/relire le JSON, puis **Approuver et publier** (confirmation explicite). La file Supabase et le workflow GitHub existants prennent le relais. Ne pas fermer le compte ou révoquer le jeton serveur tant que le système fonctionne. Le jeton, s'il expire, doit être renouvelé côté serveur seulement.
5. Attendre l'état publié dans PPD Admin. Utiliser le lien vers la fiche individuelle et son bouton WhatsApp ; envoyer manuellement sur la chaîne. Les playlists Soundiiz ne sont pas garanties automatiquement par ce parcours.
6. Si un résultat est incertain, vérifier l'historique avant toute relance. Ne jamais republier une fiche fictive et ne pas relancer en boucle.

## Liens de secours

- [Site public](https://post-punk-daily.deghorain.com/)
- [PPD Admin](https://post-punk-daily.deghorain.com/analytics/)
- [Collecte RSS](https://github.com/hugdeg/post-punk-daily/actions/workflows/discovery-rss.yml)
- [Publication mobile](https://github.com/hugdeg/post-punk-daily/actions/workflows/publication-mobile.yml)
- [Déploiement](https://github.com/hugdeg/post-punk-daily/actions/workflows/pages.yml)
- [Schéma de publication](mobile-publication.md)
- [Publication en un clic](mobile-publication-v2.md)

Le test de connexion dans PPD Admin lance un workflow sans écriture de fiche. En cas d'indisponibilité de PPD Admin, la procédure GitHub manuelle exige la validation et l'enregistrement privé préalable dans Supabase : ne pas cocher « registered » sans les avoir effectués. Pas de contournement de MFA. La sélection musicale/verification humaine reste nécessaire ; aucune proposition éditoriale quotidienne à 6h30 n'est garantie sans IA. Aucune nouvelle planification ChatGPT ni dépense n'est requise.

## Diffusion Facebook après publication du site

Le workflow Pages déclenche Facebook uniquement après un déploiement réussi et les contrôles du site : nouvel identifiant ajouté sur main ou identifiant explicite de la publication mobile approuvée. Un redéploiement ordinaire, le cron Pages et les anciens artistes ne déclenchent pas d'envoi. Le registre privé verrouille la première tentative de chaque artiste ; aucune relance automatique d'un envoi ambigu. Instagram et le workflow historique multi-réseaux restent verrouillés.

La publication Facebook utilise le texte de la fiche, son lien canonique et la photo réelle du manifeste d'aperçus vérifiée en ligne (jamais la carte générique). Documenter l'autorisation de republication de cette photo dans photoRights.facebook : {"url":"URL exacte de l'image publiée","permission_evidence":"preuve publique vérifiable"}, avec photoRights.status authorized et permission_evidence. Ne jamais inventer la permission ni considérer un crédit comme une autorisation. Le formulaire de préparation locale accepte la preuve Facebook distincte ; une image indisponible, différente de celle autorisée ou sans permission bloque Facebook sans bloquer le site. Vérifier l'état dans Administration > Publications. Les erreurs ou états incertains exigent une revue manuelle, sans republier aveuglément.

## Hébergement éditorial des photographies autorisées

Décision de l’éditeur (26/12/2026) : une photographie avec un accord d’utilisation éditoriale documenté peut être hébergée sur Post-Punk Daily. Au déploiement, télécharger uniquement le fichier exact correspondant à la source, au crédit et au statut authorized du registre photo, sauf local_hosting=false. Conserver les octets originaux sans recadrage, une URL locale versionnée par empreinte, le crédit et le lien source. Si échec, conserver le lien distant et signaler. Le manifeste data/photo-hosting.json décrit seulement les copies réussies. Les photos en attente restent distantes. L’hébergement ne vaut pas accord pour republication Facebook/Instagram ; l’autorisation Facebook explicite doit toujours couvrir l’image originale exacte. La nouvelle rubrique admin « Droits photos » lit le registre à la révision GitHub courante après MFA, sans nouvel abonnement ni planification.
