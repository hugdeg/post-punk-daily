alter table public.ppd_project_tasks
  add column if not exists action_owner text
    constraint ppd_project_tasks_action_owner_check check (action_owner in ('human','system','unclassified')),
  add column if not exists action_summary text
    constraint ppd_project_tasks_action_summary_check check (action_summary is null or (char_length(btrim(action_summary)) between 1 and 120));
comment on column public.ppd_project_tasks.action_owner is 'Responsible party for next action: human, system (including agent-assisted), unclassified; null means legacy/unassigned.';
comment on column public.ppd_project_tasks.action_summary is 'Short actionable label; full title retains private observations and history.';
