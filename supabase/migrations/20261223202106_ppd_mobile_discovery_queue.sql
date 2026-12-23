create schema if not exists ppd_discovery_internal;
revoke all on schema ppd_discovery_internal from public, anon, authenticated, service_role;
grant usage on schema ppd_discovery_internal to authenticated;
create table public.ppd_discovery_jobs (
 artist_id text primary key check (artist_id ~ '^[a-z0-9]+(-[a-z0-9]+)*$' and length(artist_id)<=100),
 artist_name text not null,
 owner_uid uuid not null,
 payload jsonb not null,
 state text not null check (state in ('dispatching','dispatched','failed','uncertain','published')),
 claim uuid not null default gen_random_uuid(),
 run_id bigint check (run_id>0),
 message text,
 created_at timestamptz not null default now(),
 updated_at timestamptz not null default now()
);
alter table public.ppd_discovery_jobs enable row level security;
revoke all on public.ppd_discovery_jobs from public, anon, authenticated, service_role;
grant select,update on public.ppd_discovery_jobs to service_role;
create function ppd_discovery_internal.claim(p_payload jsonb) returns jsonb
language plpgsql security definer set search_path='' as $$
declare
 uid uuid := auth.uid();
 artist jsonb := p_payload->'artist';
 aid text := artist->>'id';
 aname text := artist->>'name';
 aday date;
 today date := (now() at time zone 'Europe/Paris')::date;
 current_job public.ppd_discovery_jobs%rowtype;
 previous_count integer;
begin
 if uid is null or (auth.jwt()->>'aal') is distinct from 'aal2' or (auth.jwt()->>'role') is distinct from 'authenticated'
 or not exists(select 1 from auth.users u join public.ppd_admins a on lower(a.email)=lower(u.email)
 where u.id=uid and u.email_confirmed_at is not null and not coalesce(u.is_anonymous,false))
 or not exists(select 1 from auth.sessions s where s.user_id=uid and s.id::text=auth.jwt()->>'session_id') then
   raise exception 'admin MFA required' using errcode='42501';
 end if;
 if jsonb_typeof(p_payload) is distinct from 'object' or length(p_payload::text)>60000 or p_payload->>'version' is distinct from '1'
 or aid is null or aid !~ '^[a-z0-9]+(-[a-z0-9]+)*$' or length(aid)>100
 or aname is null or length(trim(aname)) not between 1 and 160
 or artist->>'date' is null or artist->>'date' !~ '^\d{4}-\d{2}-\d{2}$' then raise exception 'invalid payload'; end if;
 aday := (artist->>'date')::date;
 perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(aid,0));
 select * into current_job from public.ppd_discovery_jobs where artist_id=aid for update;
 if found then
   if current_job.owner_uid<>uid or current_job.payload<>p_payload then raise exception 'different existing payload'; end if;
   if current_job.state<>'failed' then
      return jsonb_build_object('claimed',false,'state',current_job.state,'run_id',current_job.run_id);
   end if;
   update public.ppd_discovery_jobs set state='dispatching',claim=gen_random_uuid(),run_id=null,message=null,updated_at=now() where artist_id=aid returning * into current_job;
   return jsonb_build_object('claimed',true,'claim',current_job.claim);
 end if;
 -- New approval is explicit and dated today; a prior accepted record can be imported with its original date.
 select count(*) into previous_count from public.ppd_registry_events e
 where e.entity_kind='artist' and e.entity_id=aid and e.field='discovery' and e.origin='explicit';
 if previous_count>0 then
    if not exists(select 1 from public.ppd_registry_events e where e.entity_kind='artist' and e.entity_id=aid and e.field='discovery' and e.origin='explicit' and e.value='accepted' and e.effective_on=aday)
    or exists(select 1 from public.ppd_registry_events e where e.entity_kind='artist' and e.entity_id=aid and e.field='discovery' and e.origin='explicit' and e.value<>'accepted' and e.effective_on>=aday) then raise exception 'previous decision conflicts'; end if;
 elsif aday<>today then raise exception 'approval date must be today';
 end if;
 insert into public.ppd_registry_events(entity_kind,entity_id,name,field,value,effective_on,origin,note)
 values('artist',aid,aname,'discovery','accepted',aday,'explicit','Validation explicite depuis administration mobile MFA') on conflict do nothing;
 insert into public.ppd_artists(id) values(aid) on conflict do nothing;
 insert into public.ppd_discovery_jobs(artist_id,artist_name,owner_uid,payload,state)
 values(aid,aname,uid,p_payload,'dispatching') returning * into current_job;
 return jsonb_build_object('claimed',true,'claim',current_job.claim);
end $$;
revoke all on function ppd_discovery_internal.claim(jsonb) from public,anon,authenticated,service_role;
grant execute on function ppd_discovery_internal.claim(jsonb) to authenticated;
create function public.ppd_claim_discovery(p_payload jsonb) returns jsonb language sql security invoker set search_path='' as $$
 select ppd_discovery_internal.claim(p_payload)
$$;
revoke all on function public.ppd_claim_discovery(jsonb) from public,anon,authenticated,service_role;
grant execute on function public.ppd_claim_discovery(jsonb) to authenticated;
notify pgrst,'reload schema';
