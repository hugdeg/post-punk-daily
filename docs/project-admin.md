# Administration — actions et responsabilités

La page privée /analytics/ (MFA inchangée) présente d'abord les interventions
du propriétaire, triées par priorité et échéance. Une action humaine dont
l'échéance est future figure dans « Planifiées ». Le plan complet est groupé
par responsabilité, avec domaine, priorité, statut, recherche et détails.

Pour créer ou maintenir une tâche privée dans ppd_project_tasks :
- action_owner = human uniquement lorsqu'une autorisation, reconnexion,
  validation éditoriale ou opération réellement réservée au propriétaire
  est nécessaire ; system pour le système ou l'assistant ; unclassified
  si le responsable n'est pas établi.
- action_summary = intitulé actionnable, un verbe et un objet précis,
  au maximum 120 caractères. Le champ title garde la description, les
  preuves et l'historique détaillé ; ne pas recopier ces notes dans le résumé.
- priority et due_date sont indépendantes du responsable. Une intervention
  reportée à une date convenue doit porter cette échéance.
- Ne pas déclarer une tâche réalisée sans preuve. Ne pas créer de doublon
  pour un même échec. Les anciens enregistrements sans attribution restent
  à préciser, sauf marqueurs explicites d'une intervention humaine.
- Ne jamais stocker de jetons, mots de passe ou autres secrets dans les tâches.
  Les données privées restent dans Supabase et ne sont pas incluses dans
  les fichiers statiques publics. Les politiques MFA/RLS existantes demeurent.

L'administration permet de modifier le responsable, le résumé, le statut,
la priorité et l'échéance avec validation explicite et contrôle de concurrence.
Le statut, la priorité et l'échéance conservent leur historique existant.

## Connexion sur un appareil personnel

- Option « Rester connecté » proposée par défaut : la session Supabase confirmée MFA est conservée dans le stockage local du navigateur pour 7 jours maximum côté interface (ou moins si Supabase la révoque). Aucun mot de passe, code TOTP ou secret d’enrôlement n’est conservé.
- Les onglets de même origine et même profil partagent la session, avec rotation sous Web Locks. La session et le niveau MFA sont vérifiés par le serveur avant l’ouverture et à chaque nouveau jeton. L’accès privé et les politiques MFA/RLS restent inchangés.
- Déconnexion : suppression de la session locale, notification aux autres onglets et révocation Supabase de la session courante. Sur un appareil partagé, décocher l’option. Un navigateur séparé, une application web installée isolée ou la suppression des données du site peuvent nécessiter une nouvelle authentification.
- En cas d’indisponibilité réseau temporaire, la session mémorisée est conservée et peut être revérifiée. Si stockage local ou Web Locks indisponibles, seule la page ouverte conserve la connexion.

## Rubriques repliables

Les 12 rubriques du tableau de bord se déplient et se replient indépendamment (souris, tactile, Entrée/Espace). « Mes actions » est ouverte à chaque chargement ; l’état des autres rubriques est mémorisé par navigateur, sans données privées. Les boutons « Tout ouvrir » et « Tout replier » modifient l’ensemble. Les liens internes ouvrent la rubrique cible, y compris les raccourcis vers une action du plan projet.
