-- Internal logical checkpoints: not an independent disaster-recovery backup.
create schema ppd_backup_internal;
revoke all on schema ppd_backup_internal from public,anon,authenticated,service_role;
grant usage on schema ppd_backup_internal to authenticated;
create table ppd_backup_internal.snapshots (
 day date primary key,
 created_at timestamptz not null default now(),
 payload jsonb not null,
 sha256 text not null check (sha256 ~ '^[0-9a-f]{64}$'),
 bytes integer not null check (bytes>0 and bytes<=4000000)
);
alter table ppd_backup_internal.snapshots enable row level security;
revoke all on table ppd_backup_internal.snapshots from public,anon,authenticated,service_role;
create function ppd_backup_internal.capture() returns jsonb
language plpgsql security invoker set search_path='' as $$
declare d date := (now() at time zone 'UTC')::date;
  snap jsonb; h text; n integer;
begin
 perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended('ppd-backup-v1',0));
 if exists(select 1 from ppd_backup_internal.snapshots where day=d) then
   return jsonb_build_object('status','already_present','day',d);
 end if;
 if pg_catalog.pg_database_size(pg_catalog.current_database())>400000000 then
   raise exception 'checkpoint suspended: database size limit';
 end if;
 -- Every table and high-water counter is read in a single MVCC statement.
 select jsonb_build_object('format','ppd-internal-checkpoint-v1','tables',jsonb_build_object(
 'ppd_artists',(select coalesce(jsonb_agg(to_jsonb(x) order by to_jsonb(x)::text),'[]'::jsonb) from public.ppd_artists x),
 'ppd_votes',(select coalesce(jsonb_agg(to_jsonb(x) order by to_jsonb(x)::text),'[]'::jsonb) from public.ppd_votes x),
 'ppd_events',(select coalesce(jsonb_agg(to_jsonb(x) order by to_jsonb(x)::text),'[]'::jsonb) from public.ppd_events x),
 'ppd_retention_aggregates',(select coalesce(jsonb_agg(to_jsonb(x) order by to_jsonb(x)::text),'[]'::jsonb) from public.ppd_retention_aggregates x),
 'ppd_audience_counts',(select coalesce(jsonb_agg(to_jsonb(x) order by to_jsonb(x)::text),'[]'::jsonb) from public.ppd_audience_counts x),
 'ppd_registry_events',(select coalesce(jsonb_agg(to_jsonb(x) order by to_jsonb(x)::text),'[]'::jsonb) from public.ppd_registry_events x),
 'ppd_suggestions',(select coalesce(jsonb_agg(to_jsonb(x) order by to_jsonb(x)::text),'[]'::jsonb) from public.ppd_suggestions x),
 'ppd_project_tasks',(select coalesce(jsonb_agg(to_jsonb(x) order by to_jsonb(x)::text),'[]'::jsonb) from public.ppd_project_tasks x),
 'ppd_project_task_history',(select coalesce(jsonb_agg(to_jsonb(x) order by to_jsonb(x)::text),'[]'::jsonb) from public.ppd_project_task_history x),
 'ppd_social_publications',(select coalesce(jsonb_agg(to_jsonb(x) order by to_jsonb(x)::text),'[]'::jsonb) from public.ppd_social_publications x),
 'ppd_suggestion_identities',(select coalesce(jsonb_agg(to_jsonb(x) order by to_jsonb(x)::text),'[]'::jsonb) from public.ppd_suggestion_identities x),
 'ppd_discovery_jobs',(select coalesce(jsonb_agg(to_jsonb(x) order by to_jsonb(x)::text),'[]'::jsonb) from public.ppd_discovery_jobs x)
 ),'task_code_counters',(select coalesce(jsonb_agg(to_jsonb(x) order by prefix),'[]'::jsonb) from ppd_task_internal.code_counters x),
 'capture_at',now()) into snap;
 n:=pg_catalog.octet_length(snap::text);
 if n>4000000 then raise exception 'checkpoint suspended: payload size limit'; end if;
 h:=pg_catalog.encode(pg_catalog.sha256(pg_catalog.convert_to(snap::text,'UTF8')),'hex');
 insert into ppd_backup_internal.snapshots(day,payload,sha256,bytes) values(d,snap,h,n);
 if not exists(select 1 from ppd_backup_internal.snapshots where day=d and sha256=pg_catalog.encode(pg_catalog.sha256(pg_catalog.convert_to(payload::text,'UTF8')),'hex')) then
  raise exception 'checkpoint integrity failure';
 end if;
 -- Keep the most recent good checkpoint, purge only after a new successful snapshot.
 delete from ppd_backup_internal.snapshots where day<=d-30;
 return jsonb_build_object('status','captured','day',d,'bytes',n,'tables',12);
end $$;
revoke all on function ppd_backup_internal.capture() from public,anon,authenticated,service_role;
create function ppd_backup_internal.status() returns jsonb
language plpgsql security definer set search_path='' as $$
declare uid uuid := auth.uid();
begin
 if uid is null or (auth.jwt()->>'aal') is distinct from 'aal2' or (auth.jwt()->>'role') is distinct from 'authenticated'
 or not exists(select 1 from auth.users u join public.ppd_admins a on lower(a.email)=lower(u.email)
 where u.id=uid and u.email_confirmed_at is not null and not coalesce(u.is_anonymous,false))
 or not exists(select 1 from auth.sessions s where s.user_id=uid and s.id::text=auth.jwt()->>'session_id') then
 raise exception 'admin MFA required' using errcode='42501';
 end if;
 return jsonb_build_object('count',(select count(*) from ppd_backup_internal.snapshots),
 'latest',(select created_at from ppd_backup_internal.snapshots order by day desc limit 1),
 'bytes',(select bytes from ppd_backup_internal.snapshots order by day desc limit 1),
 'integrity',(select sha256=pg_catalog.encode(pg_catalog.sha256(pg_catalog.convert_to(payload::text,'UTF8')),'hex') from ppd_backup_internal.snapshots order by day desc limit 1));
end $$;
revoke all on function ppd_backup_internal.status() from public,anon,authenticated,service_role;
grant execute on function ppd_backup_internal.status() to authenticated;
create function public.ppd_backup_status() returns jsonb language sql security invoker set search_path='' as $$
 select ppd_backup_internal.status()
$$;
revoke all on function public.ppd_backup_status() from public,anon,authenticated,service_role;
grant execute on function public.ppd_backup_status() to authenticated;
select cron.schedule('ppd-internal-checkpoint','45 3 * * *','select ppd_backup_internal.capture();');
notify pgrst,'reload schema';
