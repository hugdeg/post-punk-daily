create or replace function ppd_backup_internal.capture() returns jsonb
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
 select jsonb_build_object('format','ppd-internal-checkpoint-v2','tables',jsonb_build_object(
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
 'ppd_discovery_jobs',(select coalesce(jsonb_agg(to_jsonb(x) order by to_jsonb(x)::text),'[]'::jsonb) from public.ppd_discovery_jobs x),
 'ppd_publication_queue',(select coalesce(jsonb_agg(to_jsonb(x) order by to_jsonb(x)::text),'[]'::jsonb) from public.ppd_publication_queue x),
 'ppd_playlist_status',(select coalesce(jsonb_agg(to_jsonb(x) order by to_jsonb(x)::text),'[]'::jsonb) from public.ppd_playlist_status x)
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
 return jsonb_build_object('status','captured','day',d,'bytes',n,'tables',14);
end $$;
revoke all on function ppd_backup_internal.capture() from public,anon,authenticated,service_role;
