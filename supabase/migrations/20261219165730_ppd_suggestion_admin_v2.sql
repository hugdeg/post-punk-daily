-- Preserve legacy rows; public intake remains closed until explicit reopening.
ALTER TABLE public.ppd_suggestions ADD COLUMN nickname text CHECK (nickname IS NULL OR (char_length(nickname) BETWEEN 2 AND 32 AND nickname ~ '^[[:alnum:]][[:alnum:] _-]*$' AND nickname ~ '[[:alpha:]]')), ADD COLUMN decision_at timestamptz, ADD COLUMN published_at timestamptz;
REVOKE EXECUTE ON FUNCTION public.ppd_submit_suggestion(text,text,text,text) FROM service_role;
GRANT UPDATE(state,decision_at) ON public.ppd_suggestions TO service_role;
CREATE FUNCTION public.ppd_submit_suggestion_v2(p_name text,p_url text,p_nickname text,p_network text,p_burst text)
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
 RETURN 'accepted';
END;$$;
REVOKE ALL ON FUNCTION public.ppd_submit_suggestion_v2(text,text,text,text,text) FROM PUBLIC,anon,authenticated,service_role;
-- No EXECUTE grant until the public intake is explicitly reopened.

CREATE FUNCTION public.ppd_decide_suggestion(p_id uuid,p_checked_at timestamptz,p_decision text)
RETURNS boolean LANGUAGE plpgsql SECURITY INVOKER SET search_path=''
AS $$
DECLARE affected integer;
BEGIN
 IF p_decision NOT IN ('accepted','refused') OR p_decision IS NULL THEN RETURN false; END IF;
 UPDATE public.ppd_suggestions s SET state=p_decision,decision_at=now()
 WHERE s.id=p_id AND s.state NOT IN ('accepted','refused','duplicate') AND s.checked_at IS NOT DISTINCT FROM p_checked_at
 AND (p_decision='refused' OR (s.state='awaiting_validation' AND s.review IS NOT NULL AND coalesce(s.review->>'artist','')<>'' AND coalesce(s.review->>'listen_url','') ~ '^https://' AND coalesce(s.review->>'needs_identity_review','false')='false' AND s.checked_at IS NOT NULL));
 GET DIAGNOSTICS affected=ROW_COUNT;
 RETURN affected=1;
END;$$;
REVOKE ALL ON FUNCTION public.ppd_decide_suggestion(uuid,timestamptz,text) FROM PUBLIC,anon,authenticated,service_role;
GRANT EXECUTE ON FUNCTION public.ppd_decide_suggestion(uuid,timestamptz,text) TO service_role;
CREATE INDEX ppd_suggestions_schedule_idx ON public.ppd_suggestions(decision_at,id) WHERE state='accepted' AND published_at IS NULL;
