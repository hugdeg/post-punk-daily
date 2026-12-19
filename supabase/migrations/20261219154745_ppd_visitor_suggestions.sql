-- Private visitor submissions; no anonymous SELECT or administrative access.
CREATE TABLE public.ppd_suggestions (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 artist_name text NOT NULL CHECK (char_length(artist_name) BETWEEN 1 AND 120 AND artist_name !~ '[[:cntrl:]<>]'),
 artist_url text CHECK (artist_url IS NULL OR (char_length(artist_url)<=512 AND artist_url ~ '^https://' AND artist_url !~ '[[:space:]<>]')),
 normalized_name text GENERATED ALWAYS AS (lower(trim(artist_name))) STORED,
 normalized_url text GENERATED ALWAYS AS (coalesce(artist_url,'')) STORED,
 created_at timestamptz NOT NULL DEFAULT now(),
 state text NOT NULL DEFAULT 'pending' CHECK (state IN ('pending','reserved','sent','received','researching','awaiting_validation','accepted','refused','duplicate','failed','uncertain')),
 batch_id uuid,
 reserved_at timestamptz,
 notified_at timestamptz,
 received_at timestamptz,
 checked_at timestamptz,
 review jsonb CHECK (review IS NULL OR (jsonb_typeof(review)='object' AND octet_length(review::text)<=20000)),
 gmail_message_id text CHECK (gmail_message_id IS NULL OR length(gmail_message_id)<=128),
 UNIQUE(normalized_name,normalized_url)
);
ALTER TABLE public.ppd_suggestions ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.ppd_suggestions FROM PUBLIC,anon,authenticated,service_role;
GRANT SELECT, INSERT ON public.ppd_suggestions TO service_role;
CREATE INDEX ppd_suggestions_state_idx ON public.ppd_suggestions(state,created_at);

CREATE FUNCTION public.ppd_submit_suggestion(p_name text,p_url text,p_network text,p_burst text)
RETURNS text LANGUAGE plpgsql SECURITY INVOKER SET search_path=''
AS $$
BEGIN
 IF p_name IS NULL OR char_length(p_name) NOT BETWEEN 1 AND 120 OR p_name ~ '[[:cntrl:]<>]'
    OR (p_url IS NOT NULL AND (char_length(p_url)>512 OR p_url !~ '^https://' OR p_url ~ '[[:space:]<>]'))
    OR p_network IS NULL OR p_network !~ '^suggest:n:[a-f0-9]{64}$'
    OR p_burst IS NULL OR p_burst !~ '^suggest:m:[a-f0-9]{64}$'
 THEN RETURN 'invalid'; END IF;
 IF NOT public.ppd_take_quota_multi(ARRAY['suggest:all',p_network,p_burst],ARRAY[40,4,2]) THEN RETURN 'limited'; END IF;
 -- Serialize only this low-volume intake, ensuring a hard backlog cap even under concurrent calls.
 PERFORM pg_advisory_xact_lock(631473,20261219);
 IF EXISTS(SELECT 1 FROM public.ppd_suggestions s WHERE s.normalized_name=lower(trim(p_name)) AND s.normalized_url=coalesce(p_url,'')) THEN RETURN 'accepted'; END IF;
 IF (SELECT count(*) FROM public.ppd_suggestions)>=2000 OR (SELECT count(*) FROM public.ppd_suggestions WHERE state NOT IN ('accepted','refused','duplicate'))>=150 THEN RETURN 'limited'; END IF;
 INSERT INTO public.ppd_suggestions(artist_name,artist_url) VALUES(trim(p_name),p_url) ON CONFLICT(normalized_name,normalized_url) DO NOTHING;
 RETURN 'accepted';
END;$$;
REVOKE ALL ON FUNCTION public.ppd_submit_suggestion(text,text,text,text) FROM PUBLIC,anon,authenticated,service_role;
GRANT EXECUTE ON FUNCTION public.ppd_submit_suggestion(text,text,text,text) TO service_role;

-- Owner-only claim, at most one digest per hour; retries require explicit reconciliation.
CREATE FUNCTION public.ppd_claim_suggestions()
RETURNS TABLE(id uuid,artist_name text,artist_url text,batch_id uuid)
LANGUAGE plpgsql SECURITY INVOKER SET search_path=''
AS $$
DECLARE v_batch uuid:=gen_random_uuid();
BEGIN
 PERFORM pg_advisory_xact_lock(631473,20261220);
 IF EXISTS(SELECT 1 FROM public.ppd_suggestions s WHERE s.reserved_at>now()-interval '1 hour') THEN RETURN; END IF;
 RETURN QUERY WITH picked AS (
 SELECT s.id FROM public.ppd_suggestions s WHERE s.state='pending' ORDER BY s.created_at,s.id LIMIT 10 FOR UPDATE SKIP LOCKED
 ), updated AS (
 UPDATE public.ppd_suggestions s SET state='reserved',batch_id=v_batch,reserved_at=now() FROM picked p WHERE s.id=p.id
 RETURNING s.id,s.artist_name,s.artist_url,s.batch_id
 ) SELECT u.id,u.artist_name,u.artist_url,u.batch_id FROM updated u;
END;$$;
REVOKE ALL ON FUNCTION public.ppd_claim_suggestions() FROM PUBLIC,anon,authenticated,service_role;
