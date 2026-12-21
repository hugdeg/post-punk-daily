create schema ppd_task_internal;
revoke all on schema ppd_task_internal from public, anon, authenticated;
create table ppd_task_internal.code_counters(prefix text primary key, last_number bigint not null check(last_number>=0));
alter table ppd_task_internal.code_counters enable row level security;
revoke all on ppd_task_internal.code_counters from public, anon, authenticated;
create function ppd_task_internal.task_prefix(ch text) returns text language sql immutable set search_path='' as $$ select case ch when 'Multiréseaux' then 'MR'
when 'Bilingue' then 'BI'
when 'Communication' then 'CO'
when 'Fiches artistes' then 'FA'
when 'Identité et nom' then 'ID'
when 'Participation' then 'PA'
when 'Pilotage' then 'PI'
when 'Playlists' then 'PL'
when 'Reels' then 'RE'
when 'Refonte visuelle' then 'RV'
when 'Sécurité RGPD' then 'SR'
when 'SEO' then 'SEO'
when 'Socle web' then 'SW'
when 'Statistiques' then 'ST'
when 'V2' then 'V2'
when 'V2 — Communauté' then 'V2C'
when 'V2 — Personnalisation' then 'V2P'
when 'V2 — Radio' then 'V2R'
when 'V2 — Vidéos' then 'V2V'
when 'Veille musicale' then 'VM' else 'AUT' end $$;
revoke all on function ppd_task_internal.task_prefix(text) from public, anon, authenticated;
alter table public.ppd_project_tasks add column task_code text;
with numbered as (
 select id,ppd_task_internal.task_prefix(chantier) as prefix,
 row_number() over(partition by ppd_task_internal.task_prefix(chantier) order by case status when 'a_faire' then 0 when 'en_cours' then 1 when 'a_verifier' then 2 when 'realise' then 3 else 4 end,id) as num
 from public.ppd_project_tasks
)
update public.ppd_project_tasks t set task_code=n.prefix||'-'||lpad(n.num::text,greatest(3,length(n.num::text)),'0') from numbered n where t.id=n.id;
insert into ppd_task_internal.code_counters select split_part(task_code,'-',1),max(split_part(task_code,'-',2)::bigint) from public.ppd_project_tasks group by 1;
alter table public.ppd_project_tasks alter column task_code set not null, add constraint ppd_project_tasks_code_unique unique(task_code), add constraint ppd_project_tasks_code_format check(task_code ~ '^[A-Z0-9]+-[0-9]{3,}$');
create function ppd_task_internal.assign_task_code() returns trigger language plpgsql security definer set search_path='' as $$
declare p text; n bigint;
begin
 if tg_op='UPDATE' then
  if new.task_code is distinct from old.task_code then raise exception 'Le code action est immuable'; end if;
  return new;
 end if;
 p:=ppd_task_internal.task_prefix(new.chantier);
 insert into ppd_task_internal.code_counters as c(prefix,last_number) values(p,1)
 on conflict(prefix) do update set last_number=c.last_number+1 returning last_number into n;
 new.task_code:=p||'-'||lpad(n::text,greatest(3,length(n::text)),'0');
 return new;
end $$;
revoke all on function ppd_task_internal.assign_task_code() from public, anon, authenticated;
create trigger ppd_project_task_code before insert or update of task_code on public.ppd_project_tasks for each row execute function ppd_task_internal.assign_task_code();
notify pgrst,'reload schema';
