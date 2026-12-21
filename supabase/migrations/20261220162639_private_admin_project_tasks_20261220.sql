create table if not exists public.ppd_project_tasks (
 id bigint generated always as identity primary key,
 chantier text not null,
 title text not null,
 status text not null check (status in ('realise','en_cours','a_faire','a_verifier','plus_tard')),
 priority text not null default 'P2',
 owner_uid uuid not null references auth.users(id),
 evidence_url text,
 updated_at timestamptz not null default now()
);
alter table public.ppd_project_tasks enable row level security;
revoke all on public.ppd_project_tasks from anon, authenticated;
grant select,insert,update,delete on public.ppd_project_tasks to authenticated;
grant usage,select on sequence public.ppd_project_tasks_id_seq to authenticated;
create policy "owner_select" on public.ppd_project_tasks for select to authenticated using (owner_uid = (select auth.uid()));
create policy "owner_insert" on public.ppd_project_tasks for insert to authenticated with check (owner_uid = (select auth.uid()) and exists(select 1 from public.ppd_admins a where lower(a.email) = lower((select auth.jwt()->>'email'))));
create policy "owner_update" on public.ppd_project_tasks for update to authenticated using (owner_uid = (select auth.uid())) with check (owner_uid = (select auth.uid()));
create policy "owner_delete" on public.ppd_project_tasks for delete to authenticated using (owner_uid = (select auth.uid()));
-- Private production seed omitted; application data is restored from a private backup.

