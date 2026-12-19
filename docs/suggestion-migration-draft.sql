-- Draft; apply only after email routing and release readiness verification.
CREATE TABLE public.ppd_suggestions (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 artist_name text NOT NULL CHECK (char_length(artist_name) BETWEEN 1 AND 120 AND artist_name !~ '[[:cntrl:]<>]'),
 artist_url text CHECK (artist_url IS NULL OR (char_length(artist_url)<=512 AND artist_url ~ '^https://' AND artist_url !~ '[[:space:]<>]')),
 normalized_name text GENERATED ALWAYS AS (lower(trim(artist_name))) STORED,
 normalized_url text GENERATED ALWAYS AS (coalesce(artist_url,'')) STORED,
 created_at timestamptz NOT NULL DEFAULT now(),
 state text NOT NULL DEFAULT 'pending' CHECK (state IN ('pending','reserved','sent','received','researching','awaiting_validation','accepted','refused','duplicate','failed','uncertain')),
 batch_id uuid,
 notified_at timestamptz,
 received_at timestamptz,
 checked_at timestamptz,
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
