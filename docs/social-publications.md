# Publications multiréseaux — préparation V1

## État et sécurité
Préparation déployée : le registre privé et les fonctions sont installés ; aucun compte externe n'est connecté et aucune publication externe n'est exécutée. Le registre est initialement vide. La fusion de préparation est autorisée après recette synthétique, sans serveur ni compte connecté. Le job de publication a un verrou explicite `false &&` en plus des autres gates : il est impossible à lancer depuis Actions même si une variable a été activée par erreur. Retirer ce verrou dans un changement revu seulement après installation, tests non publiants, sauvegarde du registre et validation de la date, puis vérifier `PPD_SOCIAL_LIVE=true`. Les workflows de branche/PR simulent sans appels réseau sociaux. Arrêt d'urgence : passer cette variable à `false` et, si nécessaire, annuler la tâche en cours (un envoi déjà accepté ne peut pas être annulé par cette mesure).

## Circuit
1. Le processus éditorial existant valide et publie une découverte dans `index.html`. Albums, concerts, refus et registre privé restent hors du circuit.
2. Le build Pages applique ses vérifications existantes. Il génère aussi un manifest éditorial public et des cartes JPEG originales 1080 × 1080, sans téléchargement ni duplication d'images de tiers. Les cartes sociales sont distinctes des couvertures/photos éditoriales et n'en changent pas les crédits.
3. Après un déploiement Pages réussi (ou via le rattrapage horaire), l'orchestrateur charge le manifest réellement servi sur le domaine officiel. Il exige l'égalité de la fiche avec le catalogue du main de confiance, une date non future et la date de démarrage explicite. Aucun historique avant cette date ; ne pas reculer la date par inadvertance. Le déclenchement GitHub peut être retardé ; aucun SLA de minute exacte.
4. Supabase enregistre chaque couple (identifiant artiste, réseau) avant tout envoi. Un claim atomique conditionnel garantit qu'un seul worker possède une tentative. L'ID distant et l'horodatage sont enregistrés après réponse positive. La chaîne WhatsApp est une tâche manuelle : aucun appel Cloud API / automatisme d'interface.
5. La confirmation explicite du partage réel WhatsApp est l'unique déclencheur éditorial des autres réseaux. Le worker exige une ligne WhatsApp publiée du même artiste et de la même date avant claim. Une modification du texte ou de la date déjà préparée bloque le cycle au lieu de changer silencieusement le contenu. Aucun compte externe ne doit être activé avant installation et recette.
6. Le dashboard existant (/analytics/) affiche l'historique privé (300 dernières lignes), exclusivement après authentification administrateur AAL2. Le texte WhatsApp est copiable ; le bouton de confirmation n'est utilisé qu'après partage réel sur la chaîne.
7. Échecs préparatoires temporaires et réponse HTTP 429 explicite : reprise au prochain cycle éligible, attente croissante, cinq tentatives maximum. Après un timeout ou une réponse ambiguë sur une opération de publication, état incertain : aucune relance automatique. Une tentative interrompue en état sending reste bloquée ; après une heure, l'administrateur doit vérifier le réseau avant résolution. Le registre ne garantit pas la disponibilité du fournisseur ni un « exactly once » absolu en cas de réponse perdue.
8. Si la connexion ou les droits sont invalides, corriger la configuration et utiliser la relance de l'admin. Les boutons ne publient pas immédiatement ; le worker traitera le prochain cycle. Un identifiant de publication est affiché après confirmation ; les permaliens spécifiques restent une amélioration ultérieure.

## Réseaux V1
- Facebook : publication photo de la Page avec légende et lien de la fiche via Graph API /{page-id}/photos ; carte éditoriale originale.
- Instagram : compte professionnel lié à une Page, chemin Graph API avec Facebook Login ; /{ig-id}/media (image_url JPEG publique + caption), interrogation de status_code, puis /{ig-id}/media_publish. L'URL dans la légende Instagram n'est généralement pas cliquable : définir le lien officiel dans la bio du profil.
- WhatsApp chaîne : copie du message, ouverture manuelle de la chaîne, vérification de l'aperçu et confirmation. Pas d'envoi automatique vers des numéros ou des groupes. La plateforme Business Messaging documentée concerne les messages à des destinataires, pas la publication dans le fil d'une chaîne.
- Threads, Bluesky, Mastodon, Telegram, X : hors V1. Ajouter des adaptateurs séparés après vérification des conditions et de la gratuité ; ne pas contourner les API officielles. Aucun abonnement introduit.

## Installation contrôlée
1. Relire/appliquer `supabase/publications-setup.sql` comme migration versionnée via la procédure Supabase du projet, **pas** en copiant une clé dans le dépôt. Valider RLS + absence d'accès anon/authenticated + accès service_role, tests d'insertion et concurrence dans un environnement de test. La migration versionnée du 21/12/2026 est déjà appliquée en production ; ne pas la réappliquer.
2. Créer une valeur aléatoire dédiée (32 octets minimum, par exemple `openssl rand -hex 32`) nommée PPD_SOCIAL_WORKER_TOKEN. Installer dans les secrets de la fonction Supabase et les secrets Actions du dépôt, jamais dans le code ou la conversation. La fonction worker vérifie ce secret à chaque appel et conserve la clé de service Supabase exclusivement côté serveur. Déployer ppd-social-worker avec vérification JWT de passerelle désactivée **uniquement pour cette fonction** (authentification dédiée obligatoire) ; redéployer ppd-analytics-admin avec sa configuration Auth existante inchangée. Aucun nouveau privilège administrateur du site.
3. Dans Meta for Developers, choisir une application, une Page Facebook dédiée, un compte Instagram professionnel lié et les identifiants. Autoriser les tâches de publication de la Page. Pour Facebook : jeton de Page et permissions nécessaires, dont pages_manage_posts ; pages_read_engagement/pages_show_list selon flux. Pour Instagram (Facebook Login) : jeton et permissions instagram_basic, instagram_content_publish, pages_read_engagement, éventuellement pages_show_list pour la découverte des comptes. Confirmer l'accès Standard/Advanced et l'exigence App Review/PPA selon la configuration. Les jetons doivent être contrôlés et renouvelés selon leur durée/conditions effectives. Ne jamais communiquer les jetons ici.
4. Dans GitHub, Settings > Secrets and variables > Actions, renseigner :
   - Secrets : PPD_SOCIAL_WORKER_TOKEN, PPD_FB_TOKEN, PPD_IG_TOKEN (seulement les réseaux utilisés).
   - Variables : PPD_FB_PAGE_ID, PPD_IG_USER_ID, PPD_META_VERSION (version Graph API supportée par l'application, à confirmer au moment de la connexion), PPD_SOCIAL_NETWORKS (ex. facebook,instagram,whatsapp sans espaces), PPD_SOCIAL_START_DATE (date ISO de la première découverte à publier ; choisir la prochaine découverte pour éviter tout rattrapage), PPD_SOCIAL_LIVE=false.
5. Fusionner uniquement la préparation avec le verrou de publication maintenu à false ; laisser Pages déployer et vérifier les cartes via le manifeste. Le module admin peut signaler non installé jusqu'au déploiement serveur. Après installation, contrôler l'administration. Tester les credentials par des requêtes GET non publiantes sur les comptes et confirmer les droits. Ne jamais créer de publication publique de test sans accord.
6. Retirer le verrou de lancement `false &&` uniquement après vérification complète et choix de date validé ; activer PPD_SOCIAL_LIVE=true seulement ensuite. Lancer manuellement Social publications si besoin ; en routine le succès Pages et le cron suffisent. Pour désactiver un canal, le retirer de PPD_SOCIAL_NETWORKS ; ne pas effacer l'historique.
7. Avant activation, ajouter le nouveau registre à la sauvegarde privée Supabase et valider sa restauration sans réémettre les publications. En cas de perte/restauration du registre, couper PPD_SOCIAL_LIVE, réconcilier l'historique distant et ne le réactiver qu'après vérification. Pas de purge automatique de ce registre, nécessaire contre les doublons.

## Tests locaux
```sh
python -m unittest discover -s tests -p test_social.py -v
python scripts/social/publish.py
mkdir -p public/data; cp index.html public/
python scripts/social/catalog.py  # Pillow + polices DejaVu Sans
node --check analytics/analytics.js
```
Tests de simulation : déduplication, incertitude/arrêt, reprise, activation explicite, limites de dates, concordance de la version servie, adaptateurs simulés et partage manuel. La CI utilise aussi une base PostgreSQL/WASM locale pour vérifier le SQL, les droits, la réservation conditionnelle et la finalisation sans toucher à la production. Les appels réels non authentifiés aux fonctions déployées sont testés en CI ; la connexion Meta et la recette authentifiée réelle restent à valider avant activation. Aucune charge de test publique.

## Références (consultées pour la préparation)
- Meta Graph Page feed : https://developers.facebook.com/docs/graph-api/reference/page/feed/
- Meta Page photos : https://developers.facebook.com/docs/graph-api/reference/page/photos/
- Meta Instagram publishing : https://developers.facebook.com/docs/instagram-platform/content-publishing/
- WhatsApp : https://developers.facebook.com/documentation/business-messaging/whatsapp/overview/
- GitHub Actions : https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows
- Supabase Edge auth : https://supabase.com/docs/guides/functions/auth


## Avancement du 21/12/2026
La PR de préparation est fusionnée, job d'émission hard-disabled. Migration 20261221113104 appliquée et droits vérifiés. Sauvegarde privée v6 et exercices isolés v6 validés ; registre initialement vide. Fonctions en production : ppd-analytics-admin v7 (MFA existant inchangé) et ppd-social-worker v1 (authentification dédiée, refuse sans secret). Aucun compte Meta connecté, aucun jeton de publication configuré ni émission réelle ; job publish verrouillé et sauté par CI. La date de démarrage et le périmètre des réseaux ne sont pas activés.

Le panneau État des réseaux distingue le verrou explicite détecté au build, les autorisations inconnues et les états du registre (300 dernières lignes au maximum, sans métriques sociales externes). Les liens vers la chaîne WhatsApp et les cartes sont disponibles sans jeton. L’état réel des autorisations, les permaliens distants et l’activation depuis le tableau de bord nécessiteront une recette avec les comptes connectés.

## Préflight de connexion sans publication (21/12/2026)
`scripts/social/preflight.py` vérifie localement la forme de toute configuration Meta avant un éventuel appel. Par défaut : aucun réseau, aucun registre et aucune publication. Une fois les comptes et jetons autorisés installés, l'option explicite `--probe` effectue seulement GET sur les identifiants Meta numériques configurés avec fields=id ; les jetons restent dans les en-têtes et les comptes, identifiants et jetons ne sont pas imprimés. Une identité concordante ne prouve pas l'autorisation de publier : celle-ci reste à examiner selon les rôles, permissions et la configuration Meta. Les tests simulent les succès, erreurs, mauvais identifiants et l'absence de requêtes par défaut. Ne pas exécuter `--probe` tant que les comptes ne sont pas connectés ; ne jamais déverrouiller le job publish dans le cadre de ce test.
