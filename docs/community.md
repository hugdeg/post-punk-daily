# Post-Punk Daily — communauté et audience

Projet Supabase Post-Punk Daily, Paris (eu-west-3). API publique : ppd-community. Aucun secret serveur dans GitHub.
- Avis : jeton aléatoire de 256 bits côté navigateur, stocké localement à la première action ; seul son hash est conservé dans la base. Un vote modifiable par artiste et jeton. Un effacement du navigateur crée une nouvelle identité.
- Commentaires : texte facultatif max. 800 caractères, statut pending/approved/rejected, approbation manuelle dans ppd_votes via le dashboard Supabase. Modification du commentaire remet en attente. Seuls les commentaires approuvés sont renvoyés dans l'API publique.
- Audience : opt-in explicite seulement ; identifiant de session distinct du jeton de vote, pas d'IP, pas de recherche brute, pas de fingerprint dans les tables. Les clics ne prouvent ni écoute réelle ni partage réussi. Les outils hébergeurs peuvent conserver leurs propres logs techniques. Les visites enregistrées sont des sessions consentantes, pas des visiteurs uniques réels.
- Administration : https://supabase.com/dashboard/project/gyyhspebogiqwberxnid/editor — tables ppd_votes, ppd_events, agrégats ppd_admin_daily et ppd_admin_artists. Les données brutes ne sont accessibles qu'à l'administration Supabase ; API serveur expose uniquement agrégats et avis du jeton correspondant.
- API : validation des entrées, quotas de mutations par jour et par jeton ; pas de CAPTCHA à ce stade. Le CORS n'est pas une authentification ; le jeton aléatoire protège les avis. Les protections ne garantissent pas une personne unique.
- Le manifeste data/artists.json est généré automatiquement à chaque publication. L'API peut ajouter un artiste absent à partir de ce manifeste officiel.
- Les migrations et la fonction sont conservées dans le dépôt pour maintenance ; GitHub Pages ne publie que index.html et data/ ; le déploiement de la fonction Supabase n'est pas couplé à GitHub Actions. Le workflow vérifie l'API publique sans écrire de vote.
