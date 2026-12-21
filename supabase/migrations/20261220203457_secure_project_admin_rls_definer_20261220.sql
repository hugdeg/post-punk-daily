create or replace function public.ppd_is_project_admin()
returns boolean language sql stable security definer
set search_path = ''
as $$
 select (select auth.uid()) is not null
 and (select auth.jwt()->>'aal') = 'aal2'
 and exists (
  select 1 from public.ppd_admins a
  where lower(a.email) = lower((select auth.jwt()->>'email'))
 )
$$;
revoke all on function public.ppd_is_project_admin() from public, anon;
grant execute on function public.ppd_is_project_admin() to authenticated;
drop policy if exists owner_select on public.ppd_project_tasks;
drop policy if exists owner_insert on public.ppd_project_tasks;
drop policy if exists owner_update on public.ppd_project_tasks;
drop policy if exists owner_delete on public.ppd_project_tasks;
create policy owner_select on public.ppd_project_tasks for select to authenticated using (owner_uid = (select auth.uid()) and (select public.ppd_is_project_admin()));
create policy owner_insert on public.ppd_project_tasks for insert to authenticated with check (owner_uid = (select auth.uid()) and (select public.ppd_is_project_admin()));
create policy owner_update on public.ppd_project_tasks for update to authenticated using (owner_uid = (select auth.uid()) and (select public.ppd_is_project_admin())) with check (owner_uid = (select auth.uid()) and (select public.ppd_is_project_admin()));
create policy owner_delete on public.ppd_project_tasks for delete to authenticated using (owner_uid = (select auth.uid()) and (select public.ppd_is_project_admin()));
