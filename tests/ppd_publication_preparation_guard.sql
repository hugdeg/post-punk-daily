DO $test$
DECLARE r jsonb; sid uuid:=gen_random_uuid(); aid text:='fixture-preparation-'||replace(sid::text,'-',''); nm text:='PPD synthetic guard '||sid::text; d date:=(now() at time zone 'Europe/Paris')::date+1; release_at timestamptz;
BEGIN
 perform pg_advisory_xact_lock(hashtextextended('ppd_publication_queue',0));
 IF EXISTS(select 1 from public.ppd_publication_queue where state in ('prepared','committed','blocked'))
 OR EXISTS(select 1 from public.ppd_suggestions where state='accepted' and published_at is null and decision_at is not null)
 THEN RAISE EXCEPTION 'Nonempty real queue: do not run fixture'; END IF;
 BEGIN
  INSERT INTO public.ppd_registry_events(entity_kind,entity_id,name,field,value,effective_on,origin,reference_url,note)
  VALUES('artist',aid,nm,'discovery','accepted',d,'explicit','https://example.invalid/fixture','Synthetic rollback-only guard test');
  r:=ppd_publication_internal.claim();
  IF r->>'state'<>'preparation_required' OR r->>'code'<>'approval_payload_missing' THEN RAISE EXCEPTION 'Expected missing approved payload, got %',r; END IF;
  INSERT INTO public.ppd_suggestions(id,artist_name,artist_url,state,decision_at)
  VALUES(sid,nm,'https://example.invalid/fixture','accepted',now());
  r:=ppd_publication_internal.claim();
  IF r->>'state'<>'preparation_required' OR r->>'code'<>'fifo_payload_missing' THEN RAISE EXCEPTION 'Expected missing FIFO payload, got %',r; END IF;
  INSERT INTO public.ppd_publication_queue(artist_id,payload,suggestion_id,next_attempt_at)
  VALUES(aid,jsonb_build_object('version',1,'artist',jsonb_build_object('id',aid,'name',nm,'date',d::text)),sid,now()) RETURNING next_attempt_at INTO release_at;
  IF release_at IS DISTINCT FROM ((d+time '06:30') at time zone 'Europe/Paris') THEN RAISE EXCEPTION 'Future date clamp failed'; END IF;
  r:=ppd_publication_internal.claim();
  IF r->>'state'<>'waiting' THEN RAISE EXCEPTION 'Future approval was not held, got %',r; END IF;
  UPDATE public.ppd_publication_queue SET next_attempt_at=now() where artist_id=aid;
  r:=ppd_publication_internal.claim();
  IF r->>'state'<>'waiting' OR EXISTS(select 1 from public.ppd_publication_queue where artist_id=aid and (lease is not null or attempts<>0)) THEN RAISE EXCEPTION 'Future date guard failed'; END IF;
  RAISE EXCEPTION USING ERRCODE='Z0001', MESSAGE='Rollback fixture after all assertions passed';
 EXCEPTION WHEN SQLSTATE 'Z0001' THEN NULL;
 END;
END $test$;
SELECT 'PASS: missing direct approval, missing FIFO, future scheduling, no lease' AS result, not exists(select 1 from public.ppd_publication_queue where artist_id like 'fixture-preparation-%') AS no_fixture_queue;