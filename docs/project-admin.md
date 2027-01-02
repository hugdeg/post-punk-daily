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
