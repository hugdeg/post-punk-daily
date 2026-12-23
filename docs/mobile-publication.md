# Publication mobile sans IA — phase 1

Le dépôt est public. Un import utilise **exclusivement des données destinées à être publiées** :
ne jamais copier de clé API, d'identifiant privé, de notes de modération, de refus ou de choix de suivi.
L'administration existante possède déjà un manifeste PWA. Sur iPhone, ouvrir
https://post-punk-daily.deghorain.com/analytics/ dans Safari puis Partager → Sur l'écran d'accueil.

Le workflow « Publication mobile sans IA » est déclenché manuellement, sans aucun appel IA.
Le mode **test** (par défaut) exécute des tests synthétiques en fichiers temporaires ; avec un
JSON fourni il vérifie aussi la fiche, sans commit ni déploiement.
Le mode **publish** est réservé au propriétaire sur main et exige la case **registered** :
la découverte doit déjà avoir été approuvée et enregistrée dans le registre éditorial privé
et dans ppd_artists. L'importeur ne possède pas de clé Supabase et ne contrôle pas ces
enregistrements lui-même. Ne cocher cette case qu'après leur contrôle effectif.
Le JSON n'est PAS une preuve de validation humaine.

Une seule charge utile publique par découverte, au format strict :
- version : 1
- artist : objet du catalogue (exemple : dernier objet de `const bands=` dans index.html).
  Fournir textes FR/EN, messages FR/EN avec nom en gras et lien d'écoute officiel final,
  identité, genres, couleur hexadécimale, source publique, au moins une écoute Bandcamp
  directe ou un identifiant YouTube, photo HTTPS distante avec crédit FR/EN et source.
  Facultatifs : albumUrl, embed Bandcamp, infoUrl, socials, suggestedBy public.
- review : checkedOn (AAAA-MM-JJ), sources [{type: primary ou secondary, url, supports}],
  note (limites factuelles). Le snapshot reviewed est calculé automatiquement.
- photoRights : status, reviewed_on, permission_evidence, note. L'autorisation de copie locale
  n'est pas prise en charge : le lien externe reste distant. Le cas pending_editor_approved
  exige la mention exacte « Décision explicite de l’éditeur du 21/12/2026 », null pour
  permission_evidence et une date admissible. Ne pas inventer une licence.

Le programme ajoute les trois éléments atomiquement au niveau du commit Git ; les
contrôles existants qualité, i18n et droits photo doivent réussir avant le push.
Un identifiant identique réessayé avec les mêmes données est sans effet ; une collision
avec des données différentes bloque. Aucun contenu historique n'est supprimé.

Le workflow déclenche explicitement pages.yml, attend le résultat puis vérifie la
réponse et l'identité de la page publique. En cas d'échec après commit, relancer avec
le **même JSON** et la même confirmation : pas de deuxième artiste. Si main a changé
concurremment, le push échoue et doit être repris après vérification. Pas de relance en boucle.
Le bouton WhatsApp de la fiche existante calcule le texte et le lien direct avec UTM.

Limites : pas d'envoi WhatsApp automatique, pas de synchronisation Soundiiz ni de
modification du registre privé par ce workflow. L'inscription Supabase, la sélection,
la vérification factuelle et la traduction restent une phase éditoriale distincte.
Le mode test ne prouve pas un déploiement réel. Le premier lancement réel doit se
faire sur une découverte validée, jamais sur une fiche fictive.

Phase suivante : supprimer également la saisie manuelle via une file privée Supabase
et un déclencheur sécurisé ; importer dans cette file depuis l'administration PWA.
Stocker un jeton GitHub à portée minimale côté serveur uniquement si nécessaire, après
vérification des permissions et des quotas. Garder les tâches ChatGPT planifiées en pause.
