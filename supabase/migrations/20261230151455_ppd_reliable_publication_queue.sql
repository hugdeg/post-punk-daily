-- Only the privileged editorial connector can enqueue. GitHub gets a short lease via
-- the protected worker; it cannot insert approvals or read the editorial registry.
create schema if not exists ppd_publication_internal;
revoke all on schema ppd_publication_internal from public, anon, authenticated, service_role;
grant usage on schema ppd_publication_internal to service_role;
create table public.ppd_publication_queue (
 artist_id text primary key check (artist_id ~ '^[a-z0-9]+(-[a-z0-9]+)*$' and length(artist_id)<=100),
 payload jsonb not null check (jsonb_typeof(payload)='object' and length(payload::text)<=60000 and (payload->>'version' is not distinct from '1') and (payload->'artist'->>'id' is not distinct from artist_id)),
 suggestion_id uuid references public.ppd_suggestions(id) on delete set null,
 state text not null default 'prepared' check (state in ('prepared','committed','verified','blocked')),
 attempts integer not null default 0 check (attempts between 0 and 5),
 next_attempt_at timestamptz not null default now(),
 lease uuid,
 lease_until timestamptz,
 commit_sha text check (commit_sha is null or commit_sha ~ '^[a-f0-9]{40}$'),
 code text check (code is null or code ~ '^[a-z_]{1,60}$'),
 created_at timestamptz not null default now(),
 updated_at timestamptz not null default now(),
 verified_at timestamptz,
 check ((lease is null)=(lease_until is null))
);
alter table public.ppd_publication_queue enable row level security;
revoke all on public.ppd_publication_queue from public, anon, authenticated, service_role;
-- Only status columns, not payload, approvals, suggestion IDs or lease credentials.
grant select (artist_id,state,attempts,next_attempt_at,commit_sha,code,created_at,updated_at,verified_at)
 on public.ppd_publication_queue to authenticated;
create policy publication_status_admin on public.ppd_publication_queue for select to authenticated
 using ((select public.ppd_is_project_admin()));
create table public.ppd_playlist_status (
 artist_id text primary key check (artist_id ~ '^[a-z0-9]+(-[a-z0-9]+)*$' and length(artist_id)<=100),
 discovery_date date not null,
 track text check (track is null or length(track)<=300),
 deezer text not null check (deezer ~ '^[a-z_]{1,60}$'),
 youtube text not null check (youtube ~ '^[a-z_]{1,60}$'),
 soundiiz text not null check (soundiiz ~ '^[a-z_]{1,60}$'),
 checked_at timestamptz not null default now()
);
alter table public.ppd_playlist_status enable row level security;
revoke all on public.ppd_playlist_status from public,anon,authenticated,service_role;
grant select on public.ppd_playlist_status to authenticated;
grant select,insert,update on public.ppd_playlist_status to service_role;
create policy playlist_status_admin on public.ppd_playlist_status for select to authenticated using ((select public.ppd_is_project_admin()));

create function ppd_publication_internal.approved(aid text) returns boolean
 language sql stable set search_path='' as $$
 select coalesce((select bool_and(value='accepted') from public.ppd_registry_events
 where entity_kind='artist' and entity_id=aid and field='discovery' and origin='explicit'
 and effective_on=(select max(effective_on) from public.ppd_registry_events where entity_kind='artist'
 and entity_id=aid and field='discovery' and origin='explicit')),false)
$$;
revoke all on function ppd_publication_internal.approved(text) from public,anon,authenticated,service_role;
create function ppd_publication_internal.validate_enqueue() returns trigger
 language plpgsql set search_path='' as $$
 begin
  if not ppd_publication_internal.approved(new.artist_id) then raise exception 'explicit accepted decision required'; end if;
  if new.suggestion_id is not null and not exists(select 1 from public.ppd_suggestions s
   where s.id=new.suggestion_id and s.state='accepted' and s.decision_at is not null and s.published_at is null
   and lower(trim(s.artist_name))=lower(trim(new.payload->'artist'->>'name'))) then raise exception 'invalid accepted suggestion'; end if;
  if new.state<>'prepared' or new.attempts<>0 or new.lease is not null then raise exception 'invalid initial state'; end if;
  if new.payload::text ~* '(github_pat_|ghp_[A-Za-z0-9]|sb_secret_|GEMINI_API_KEY|PPD_GITHUB_TOKEN|service_role|-----BEGIN PRIVATE KEY-----)' then raise exception 'possible credential'; end if;
  return new;
 end $$;
revoke all on function ppd_publication_internal.validate_enqueue() from public,anon,authenticated,service_role;
create trigger publication_enqueue_guard before insert on public.ppd_publication_queue
 for each row execute function ppd_publication_internal.validate_enqueue();

create function ppd_publication_internal.claim() returns jsonb
 language plpgsql security definer set search_path='' as $$
 declare q public.ppd_publication_queue%rowtype;
 begin
  perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended('ppd_publication_queue',0));
  select * into q from public.ppd_publication_queue where state<>'verified' order by created_at,artist_id limit 1 for update;
  if not found then return jsonb_build_object('state','empty'); end if;
  if q.lease_until>now() or q.next_attempt_at>now() then return jsonb_build_object('state','waiting'); end if;
  if q.state='blocked' then return jsonb_build_object('state','blocked','artist_id',q.artist_id,'code',q.code); end if;
  if not ppd_publication_internal.approved(q.artist_id) or q.attempts>=5 then
   update public.ppd_publication_queue set state='blocked',code=case when q.attempts>=5 then 'retry_limit' else 'approval_conflict' end,lease=null,lease_until=null,updated_at=now() where artist_id=q.artist_id;
   return jsonb_build_object('state','blocked','artist_id',q.artist_id);
  end if;
  update public.ppd_publication_queue set lease=gen_random_uuid(),lease_until=now()+interval '20 minutes',
   attempts=attempts+1,updated_at=now() where artist_id=q.artist_id returning * into q;
  return jsonb_build_object('state',q.state,'artist_id',q.artist_id,'payload',q.payload,'lease',q.lease,'commit_sha',q.commit_sha);
 end $$;
revoke all on function ppd_publication_internal.claim() from public,anon,authenticated,service_role;
grant execute on function ppd_publication_internal.claim() to service_role;
create function public.ppd_claim_publication() returns jsonb language sql security invoker set search_path='' as $$
 select ppd_publication_internal.claim()
$$;
revoke all on function public.ppd_claim_publication() from public,anon,authenticated,service_role;
grant execute on function public.ppd_claim_publication() to service_role;

create function ppd_publication_internal.finish(aid text,claim_id uuid,result text,sha text,reason text) returns jsonb
 language plpgsql security definer set search_path='' as $$
 declare q public.ppd_publication_queue%rowtype;
 begin
  if result not in ('prepared','committed','verified','blocked') or reason is null or reason !~ '^[a-z_]{1,60}$'
   or (sha is not null and sha !~ '^[a-f0-9]{40}$') or (result in ('committed','verified') and sha is null)
  then raise exception 'invalid result'; end if;
  select * into q from public.ppd_publication_queue where artist_id=aid and lease=claim_id and lease_until>now() for update;
  if not found then raise exception 'stale lease'; end if;
  if q.state='committed' and result='prepared' then raise exception 'cannot regress committed state'; end if;
  update public.ppd_publication_queue set state=result,commit_sha=coalesce(sha,q.commit_sha),code=reason,
   lease=null,lease_until=null,updated_at=now(),verified_at=case when result='verified' then now() else null end,
   next_attempt_at=now()+make_interval(mins=>case q.attempts when 1 then 5 when 2 then 15 when 3 then 30 else 60 end)
  where artist_id=aid;
  if result='verified' then
   update public.ppd_suggestions set published_at=now() where id=q.suggestion_id and state='accepted' and published_at is null;
   update public.ppd_discovery_jobs set state='published',message='Fiche publique vérifiée par le worker.',updated_at=now()
    where artist_id=aid and state<>'published';
  end if;
  return jsonb_build_object('state',result);
 end $$;
revoke all on function ppd_publication_internal.finish(text,uuid,text,text,text) from public,anon,authenticated,service_role;
grant execute on function ppd_publication_internal.finish(text,uuid,text,text,text) to service_role;
create function public.ppd_finish_publication(aid text,claim_id uuid,result text,sha text,reason text) returns jsonb
 language sql security invoker set search_path='' as $$ select ppd_publication_internal.finish(aid,claim_id,result,sha,reason) $$;
revoke all on function public.ppd_finish_publication(text,uuid,text,text,text) from public,anon,authenticated,service_role;
grant execute on function public.ppd_finish_publication(text,uuid,text,text,text) to service_role;
notify pgrst,'reload schema';
