-- Preserve existing ownership, grants, RLS, lease/backoff and approval checks.
-- No preparation data or contributor identity is exposed by the missing-payload status.
CREATE OR REPLACE FUNCTION ppd_publication_internal.validate_enqueue()
 RETURNS trigger
 LANGUAGE plpgsql
 SET search_path TO ''
AS $function$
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
  -- A future-dated approved discovery must not become eligible before 06:30 Paris.
  if new.state='prepared' and new.payload->'artist'->>'date' > (now() at time zone 'Europe/Paris')::date::text then
   new.next_attempt_at=greatest(new.next_attempt_at, ((new.payload->'artist'->>'date')::date + time '06:30') at time zone 'Europe/Paris');
  end if;
  return new;
 end $function$;

CREATE OR REPLACE FUNCTION ppd_publication_internal.claim()
 RETURNS jsonb
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO ''
AS $function$
 declare q public.ppd_publication_queue%rowtype; fifo uuid;
 begin
  perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended('ppd_publication_queue',0));
  -- Unapproved/dismissed drafts are NEVER leased and don't obstruct an approved job.
  select id into fifo from public.ppd_suggestions where state='accepted' and decision_at is not null and published_at is null order by decision_at,id limit 1;
  select * into q from public.ppd_publication_queue
   where state in ('prepared','committed','blocked')
    and (fifo is null or state='committed' or suggestion_id=fifo)
   order by (state='committed') desc,created_at,artist_id limit 1 for update;
  if not found then
   -- 'waiting' means a real lease/backoff/date, not a missing editorial payload.
   if fifo is not null then
    return jsonb_build_object('state','preparation_required','code','fifo_payload_missing');
   end if;
   if exists (
    select 1 from public.ppd_registry_events e
     where e.entity_kind='artist' and e.field='discovery' and e.origin='explicit' and e.value='accepted'
       and e.effective_on>=date '2026-12-30'
       and ppd_publication_internal.approved(e.entity_id)
       and not exists(select 1 from public.ppd_artists a where a.id=e.entity_id)
       and not exists(select 1 from public.ppd_publication_queue x where x.artist_id=e.entity_id and x.state in ('prepared','committed','verified','blocked'))
   ) then return jsonb_build_object('state','preparation_required','code','approval_payload_missing'); end if;
   return jsonb_build_object('state','empty');
  end if;
  if q.lease_until>now() or q.next_attempt_at>now() then return jsonb_build_object('state','waiting'); end if;
  -- Defence in depth for old or accidentally modified future entries.
  if q.state='prepared' and (
   q.payload->'artist'->>'date' > (now() at time zone 'Europe/Paris')::date::text
   or (q.payload->'artist'->>'date'=(now() at time zone 'Europe/Paris')::date::text
       and (q.created_at at time zone 'Europe/Paris')::date < (now() at time zone 'Europe/Paris')::date
       and (now() at time zone 'Europe/Paris')::time < time '06:30')
  ) then return jsonb_build_object('state','waiting'); end if;
  if q.state='blocked' then return jsonb_build_object('state','blocked','artist_id',q.artist_id,'code',q.code); end if;
  if not ppd_publication_internal.approved(q.artist_id) or q.attempts>=5 then
   update public.ppd_publication_queue set state='blocked',code=case when q.attempts>=5 then 'retry_limit' else 'approval_conflict' end,lease=null,lease_until=null,updated_at=now() where artist_id=q.artist_id;
   return jsonb_build_object('state','blocked','artist_id',q.artist_id);
  end if;
  update public.ppd_publication_queue set lease=gen_random_uuid(),lease_until=now()+interval '20 minutes',
   attempts=attempts+1,updated_at=now() where artist_id=q.artist_id returning * into q;
  return jsonb_build_object('state',q.state,'artist_id',q.artist_id,'payload',q.payload,'lease',q.lease,'commit_sha',q.commit_sha);
 end $function$;
