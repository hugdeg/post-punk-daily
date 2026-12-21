alter table public.ppd_project_tasks add column if not exists due_date date;
create table if not exists public.ppd_project_task_history (
 id bigint generated always as identity primary key,
 task_id bigint not null references public.ppd_project_tasks(id) on delete cascade,
 owner_uid uuid not null,
 changed_at timestamptz not null default now(),
 changed_by uuid,
 old_status text,
 new_status text,
 old_priority text,
 new_priority text,
 old_due_date date,
 new_due_date date
);
alter table public.ppd_project_task_history enable row level security;
revoke all on public.ppd_project_task_history from anon, authenticated;
grant select on public.ppd_project_task_history to authenticated;
drop policy if exists admin_read_history on public.ppd_project_task_history;
create policy admin_read_history on public.ppd_project_task_history for select to authenticated using (owner_uid = (select auth.uid()) and (select public.ppd_is_project_admin()));
create or replace function public.ppd_record_project_task_change() returns trigger language plpgsql security definer set search_path = '' as $$
begin
 if (old.status,old.priority,old.due_date) is distinct from (new.status,new.priority,new.due_date) then
  insert into public.ppd_project_task_history(task_id,owner_uid,changed_by,old_status,new_status,old_priority,new_priority,old_due_date,new_due_date)
  values(new.id,new.owner_uid,(select auth.uid()),old.status,new.status,old.priority,new.priority,old.due_date,new.due_date);
 end if;
 new.updated_at = now();
 return new;
end $$;
drop trigger if exists ppd_project_task_audit on public.ppd_project_tasks;
create trigger ppd_project_task_audit before update on public.ppd_project_tasks for each row execute function public.ppd_record_project_task_change();
revoke all on function public.ppd_record_project_task_change() from public, anon, authenticated;
