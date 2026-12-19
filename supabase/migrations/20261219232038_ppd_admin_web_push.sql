-- Private push configuration. Re-enrol device after disaster recovery; never export the signing key or endpoint.
CREATE TABLE public.ppd_admin_push (
 id smallint PRIMARY KEY CHECK (id=1),
 private_jwk jsonb NOT NULL,
 public_key text NOT NULL CHECK (char_length(public_key)=87),
 endpoint text CHECK (endpoint IS NULL OR char_length(endpoint)<=2048),
 vapid_token text,
 token_origin text,
 token_expires timestamptz,
 last_attempt_at timestamptz,
 last_result text CHECK (last_result IS NULL OR last_result IN ('accepted','not_registered','expired','failed'))
);
ALTER TABLE public.ppd_admin_push ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.ppd_admin_push FROM PUBLIC,anon,authenticated,service_role;
GRANT SELECT,INSERT,UPDATE ON public.ppd_admin_push TO service_role;
CREATE FUNCTION public.ppd_submit_suggestion_v3(p_name text,p_url text,p_nickname text,p_network text,p_burst text)
RETURNS text LANGUAGE plpgsql SECURITY INVOKER SET search_path=''
AS $$
BEGIN
 IF p_nickname IS NULL OR char_length(p_nickname) NOT BETWEEN 2 AND 32 OR p_nickname !~ '^[[:alnum:]][[:alnum:] _-]*$' OR p_nickname !~ '[[:alpha:]]' OR p_name IS NULL OR char_length(p_name) NOT BETWEEN 1 AND 120 OR p_name ~ '[[:cntrl:]<>]'
    OR (p_url IS NOT NULL AND (char_length(p_url)>512 OR p_url !~ '^https://' OR p_url ~ '[[:space:]<>]'))
    OR p_network IS NULL OR p_network !~ '^suggest:n:[a-f0-9]{64}$'
    OR p_burst IS NULL OR p_burst !~ '^suggest:m:[a-f0-9]{64}$'
 THEN RETURN 'invalid'; END IF;
 IF NOT public.ppd_take_quota_multi(ARRAY['suggest:all',p_network,p_burst],ARRAY[40,4,2]) THEN RETURN 'limited'; END IF;
 -- Serialize only this low-volume intake, ensuring a hard backlog cap even under concurrent calls.
 PERFORM pg_advisory_xact_lock(631473,20261219);
 IF EXISTS(SELECT 1 FROM public.ppd_suggestions s WHERE s.normalized_name=lower(trim(p_name)) AND s.normalized_url=coalesce(p_url,'')) THEN RETURN 'accepted'; END IF;
 IF (SELECT count(*) FROM public.ppd_suggestions)>=2000 OR (SELECT count(*) FROM public.ppd_suggestions WHERE state NOT IN ('accepted','refused','duplicate'))>=150 THEN RETURN 'limited'; END IF;
 INSERT INTO public.ppd_suggestions(artist_name,artist_url,nickname) VALUES(trim(p_name),p_url,trim(p_nickname)) ON CONFLICT(normalized_name,normalized_url) DO NOTHING;
 IF FOUND THEN RETURN 'created'; END IF;
 RETURN 'accepted';
END;$$;
REVOKE ALL ON FUNCTION public.ppd_submit_suggestion_v3(text,text,text,text,text) FROM PUBLIC,anon,authenticated,service_role;
