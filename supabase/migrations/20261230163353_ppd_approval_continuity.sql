-- Private pre-approval checkpoint, already included in the existing backup.
alter table public.ppd_publication_queue drop constraint ppd_publication_queue_state_check;
alter table public.ppd_publication_queue add constraint ppd_publication_queue_state_check
 check (state in ('awaiting_approval','dismissed','prepared','committed','verified','blocked'));
create or replace function ppd_publication_internal.validate_enqueue() returns trigger
 language plpgsql set search_path='' as $$
 begin
  if new.state not in ('awaiting_approval','prepared') or new.attempts<>0 or new.lease is not null then raise exception 'invalid initial state'; end if;
  if new.payload::text ~* '(github_pat_|ghp_[A-Za-z0-9]|sb_secret_|GEMINI_API_KEY|PPD_GITHUB_TOKEN|service_role|-----BEGIN PRIVATE KEY-----)' then raise exception 'possible credential'; end if;
  if new.state='awaiting_approval' then
   if new.suggestion_id is not null or not exists(
    select 1 from public.ppd_registry_events e where e.entity_kind='artist' and e.entity_id=new.artist_id
     and e.field='discovery' and e.value='proposed' and e.origin='proposal'
     and e.name=new.payload->'artist'->>'name'
     and e.effective_on::text=new.payload->'artist'->>'date'
     and e.effective_on=(now() at time zone 'Europe/Paris')::date
   ) or exists(select 1 from public.ppd_registry_events e where e.entity_kind='artist' and e.entity_id=new.artist_id and e.field='discovery' and e.origin='explicit') then raise exception 'current unapproved proposal required'; end if;
  else
   if not ppd_publication_internal.approved(new.artist_id) then raise exception 'explicit accepted decision required'; end if;
   if new.suggestion_id is not null and not exists(select 1 from public.ppd_suggestions s
    where s.id=new.suggestion_id and s.state='accepted' and s.decision_at is not null and s.published_at is null
    and lower(trim(s.artist_name))=lower(trim(new.payload->'artist'->>'name'))) then raise exception 'invalid accepted suggestion'; end if;
  end if;
  return new;
 end $$;
-- Registry is writable only by the privileged SQL connector. No new grants.
create function ppd_publication_internal.on_editorial_decision() returns trigger
 language plpgsql security invoker set search_path='' as $$
 begin
  if new.entity_kind<>'artist' or new.field<>'discovery' or new.origin<>'explicit' then return new; end if;
  if new.value='accepted' and ppd_publication_internal.approved(new.entity_id) then
   update public.ppd_publication_queue q set state='prepared',next_attempt_at=now(),updated_at=now(),code='approval_recorded'
    where q.artist_id=new.entity_id and q.state='awaiting_approval' and q.payload->'artist'->>'name'=new.name
     and q.payload->'artist'->>'date'=new.effective_on::text
     and new.effective_on=(now() at time zone 'Europe/Paris')::date
     and not exists(select 1 from public.ppd_suggestions s where s.state='accepted' and s.decision_at is not null and s.published_at is null);
  elsif new.value in ('known','refused','passed') then
   update public.ppd_publication_queue q set state='dismissed',updated_at=now(),code='decision_not_accepted'
    where q.artist_id=new.entity_id and q.state='awaiting_approval';
  end if;
  return new;
 end $$;
revoke all on function ppd_publication_internal.on_editorial_decision() from public,anon,authenticated,service_role;
create trigger publication_editorial_decision after insert on public.ppd_registry_events for each row execute function ppd_publication_internal.on_editorial_decision();
create or replace function ppd_publication_internal.claim() returns jsonb
 language plpgsql security definer set search_path='' as $$
 declare q public.ppd_publication_queue%rowtype; fifo uuid;
 begin
  perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended('ppd_publication_queue',0));
  -- Unapproved/dismissed drafts are NEVER leased and don't obstruct an approved job.
  select id into fifo from public.ppd_suggestions where state='accepted' and decision_at is not null and published_at is null order by decision_at,id limit 1;
  select * into q from public.ppd_publication_queue
   where state in ('prepared','committed','blocked')
    and (fifo is null or state='committed' or suggestion_id=fifo)
   order by (state='committed') desc,created_at,artist_id limit 1 for update;
  if not found then return jsonb_build_object('state',case when fifo is null then 'empty' else 'waiting' end); end if;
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
-- Separate the timestamp of actual proof from the latest attempt, which may fail.
alter table public.ppd_playlist_status add column deezer_last_present_at timestamptz;
alter table public.ppd_playlist_status add column youtube_last_present_at timestamptz;
update public.ppd_playlist_status set
 deezer_last_present_at=case when deezer in ('present_verifie','ajoute_verifie') then checked_at end,
 youtube_last_present_at=case when youtube in ('present_verifie','ajoute_verifie') then checked_at end;
create function ppd_publication_internal.playlist_proof() returns trigger
 language plpgsql security invoker set search_path='' as $$
 begin
  if tg_op='UPDATE' and new.track is not distinct from old.track then
   new.deezer_last_present_at=old.deezer_last_present_at;
   new.youtube_last_present_at=old.youtube_last_present_at;
  else
   new.deezer_last_present_at=null;
   new.youtube_last_present_at=null;
  end if;
  if new.deezer in ('present_verifie','ajoute_verifie') then new.deezer_last_present_at=new.checked_at; end if;
  if new.youtube in ('present_verifie','ajoute_verifie') then new.youtube_last_present_at=new.checked_at; end if;
  return new;
 end $$;
revoke all on function ppd_publication_internal.playlist_proof() from public,anon,authenticated,service_role;
create trigger playlist_proof_history before insert or update on public.ppd_playlist_status for each row execute function ppd_publication_internal.playlist_proof();
notify pgrst,'reload schema';
