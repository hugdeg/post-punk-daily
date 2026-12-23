# Publication en un clic depuis l'administration PPD

Le secret serveur `PPD_GITHUB_TOKEN` est un jeton GitHub fine-grained limité au dépôt public
hugdeg/post-punk-daily, Actions read/write ; aucun accès Contents nécessaire. Ne jamais le
transmettre à un navigateur ni un modèle d'IA, ni l'inscrire au dépôt. Renouvellement à
expiration, révocation immédiate en cas de fuite.

Le panneau « Publication d'une découverte » accepte exclusivement le JSON public de la
phase 1. Le bouton Tester la connexion lance uniquement le workflow test, sans données.
Le bouton Approuver et publier demande confirmation explicite ; l'Edge Function vérifie
la session, propriétaire autorisé et MFA ; la transaction inscrit l'approbation et le
catalogue de métriques, puis réserve un job durable avant l'appel GitHub. Les décisions
albums/concerts restent indépendantes. Le registre privé n'est pas transmis. La
publication est confirmée uniquement après le succès GitHub (déploiement et page
individuelle vérifiés par le workflow). Actualiser pour consulter la progression.
Le permalien permet le partage WhatsApp depuis la fiche, sans IA et sans envoi automatique.

Un même ID/JSON n'est déclenché qu'une fois sauf échec confirmé ; le même JSON peut être
soumis après échec confirmé, le workflow est idempotent. En cas d'incertitude réseau ou
d'absence d'identifiant du run, ne pas relancer : vérifier l'historique GitHub d'abord.
Le registre stocke les décisions et la file privée les charges utiles éditoriales et
statuts, avec accès REST réservé au service serveur. Le RPC auth est limité au propriétaire
MFA et session valide ; ne pas élargir les autorisations du registre éditorial.
Le nouveau tableau de jobs doit être inclus dans la prochaine évolution de la sauvegarde
privée ; aucun export public de la file. Aucune planification IA n'est réactivée.
