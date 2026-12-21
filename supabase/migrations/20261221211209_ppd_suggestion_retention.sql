-- SR-004: approved visitor contribution retention. No public API or client privileges.
CREATE TABLE public.ppd_suggestion_identities (
  artist_name text NOT NULL CHECK (char_length(artist_name) BETWEEN 1 AND 120 AND artist_name !~ '[[:cntrl:]<>@:/?&]'),
  origin text NOT NULL CHECK (char_length(origin) BETWEEN 1 AND 160 AND origin !~ '[[:cntrl:]<>@:/?&]'),
  country text NOT NULL CHECK (char_length(country) BETWEEN 1 AND 100 AND country !~ '[[:cntrl:]<>@:/?&]'),
  outcome text NOT NULL CHECK (outcome IN ('accepted','refused','duplicate','failed')),
  PRIMARY KEY (artist_name,origin,country,outcome)
);
ALTER TABLE public.ppd_suggestion_identities ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.ppd_suggestion_identities FROM PUBLIC,anon,authenticated,service_role;
COMMENT ON TABLE public.ppd_suggestion_identities IS 'Owner-only editorial anti-duplicate memory: normalized independently reviewed artist, origin, country, outcome; no visitor ID, original URL, nickname, review text or submission dates. Never reject a homonym solely on its name.';
CREATE SCHEMA ppd_retention_internal;
REVOKE ALL ON SCHEMA ppd_retention_internal FROM PUBLIC,anon,authenticated,service_role;

CREATE FUNCTION ppd_retention_internal.classify_suggestion(s public.ppd_suggestions, at_time timestamptz)
RETURNS text LANGUAGE sql STABLE SECURITY INVOKER SET search_path='' SET timezone='UTC'
AS $$
 SELECT CASE
  WHEN s.created_at > at_time THEN 'review_required'
  WHEN s.state='accepted' AND s.published_at IS NOT NULL AND s.decision_at IS NOT NULL
       AND s.created_at <= s.decision_at AND s.decision_at <= s.published_at AND s.published_at <= at_time
    THEN CASE WHEN s.published_at <= at_time - interval '180 days' THEN 'candidate_published_180d' ELSE 'published_recent' END
  WHEN s.state IN ('refused','duplicate','failed') AND s.published_at IS NULL
       AND s.decision_at IS NOT NULL AND s.created_at <= s.decision_at AND s.decision_at <= at_time
    THEN CASE WHEN s.decision_at <= at_time - interval '90 days' THEN 'candidate_terminal_90d' ELSE 'terminal_recent' END
  WHEN s.published_at IS NOT NULL OR s.state IN ('refused','duplicate','failed')
       OR (s.decision_at IS NOT NULL AND (s.decision_at < s.created_at OR s.decision_at > at_time))
    THEN 'review_required'
  WHEN s.created_at <= at_time - interval '180 days' THEN 'review_queue_180d'
  ELSE 'queue_recent' END;
$$;
REVOKE ALL ON FUNCTION ppd_retention_internal.classify_suggestion(public.ppd_suggestions,timestamptz) FROM PUBLIC,anon,authenticated,service_role;

CREATE FUNCTION ppd_retention_internal.suggestions(p_apply boolean DEFAULT false)
RETURNS jsonb LANGUAGE plpgsql SECURITY INVOKER SET search_path='' SET timezone='UTC'
AS $$
DECLARE v_at timestamptz:=now(); v_counts jsonb; v_deleted integer:=0; v_identities integer:=0;
BEGIN
 IF p_apply IS NULL THEN RAISE EXCEPTION 'apply must be explicit'; END IF;
 IF p_apply THEN
   -- The same transaction lock used by intake serializes cleanup and new exact submissions.
   PERFORM pg_advisory_xact_lock(631473,20261219);
 END IF;
 SELECT coalesce(jsonb_object_agg(c.action,c.n),'{}'::jsonb) INTO v_counts FROM
   (SELECT ppd_retention_internal.classify_suggestion(s,v_at) AS action,count(*) AS n
      FROM public.ppd_suggestions s GROUP BY 1) c;
 IF p_apply THEN
   WITH expired AS (
     DELETE FROM public.ppd_suggestions s
     WHERE ppd_retention_internal.classify_suggestion(s,v_at) IN ('candidate_published_180d','candidate_terminal_90d')
     RETURNING s.*
   ), preserved AS (
     INSERT INTO public.ppd_suggestion_identities(artist_name,origin,country,outcome)
     SELECT DISTINCT lower(trim(e.review->>'artist')),lower(trim(e.review->>'origin')),lower(trim(e.review->>'country')),e.state
     FROM expired e
     -- Use only independently enriched, checked editorial identity; never raw submission fields.
     WHERE e.checked_at IS NOT NULL AND e.checked_at BETWEEN e.created_at AND e.decision_at
       AND e.review IS NOT NULL AND coalesce(e.review->>'needs_identity_review','false')='false'
       AND coalesce(e.review->>'official_url','') ~ '^https://[^[:space:]<>]+$'
       AND jsonb_typeof(e.review->'sources')='array'
       AND jsonb_array_length(CASE WHEN jsonb_typeof(e.review->'sources')='array' THEN e.review->'sources' ELSE '[]'::jsonb END)>0
       AND char_length(trim(e.review->>'artist')) BETWEEN 1 AND 120
       AND char_length(trim(e.review->>'origin')) BETWEEN 1 AND 160
       AND char_length(trim(e.review->>'country')) BETWEEN 1 AND 100
       AND (e.review->>'artist') !~ '[[:cntrl:]<>@:/?&]'
       AND (e.review->>'origin') !~ '[[:cntrl:]<>@:/?&]'
       AND (e.review->>'country') !~ '[[:cntrl:]<>@:/?&]'
       AND lower(trim(e.review->>'artist')) IS DISTINCT FROM lower(trim(e.nickname))
     ON CONFLICT DO NOTHING RETURNING 1
   ) SELECT (SELECT count(*) FROM expired),(SELECT count(*) FROM preserved) INTO v_deleted,v_identities;
 END IF;
 RETURN jsonb_build_object('applied',p_apply,'classification',v_counts,'deleted',v_deleted,'new_identities',v_identities);
END;$$;
REVOKE ALL ON FUNCTION ppd_retention_internal.suggestions(boolean) FROM PUBLIC,anon,authenticated,service_role;
COMMENT ON FUNCTION ppd_retention_internal.suggestions(boolean) IS 'Owner-only UTC retention. Preview by default, delete only valid terminal/published dates, atomically preserve verified editorial identity. Queue never altered.';

-- Run daily after the existing privacy and abuse-quota jobs, not on migration.
SELECT cron.schedule('ppd-suggestion-retention','35 3 * * *',$job$
 SELECT ppd_retention_internal.suggestions(true);
 DELETE FROM cron.job_run_details WHERE jobid IN
 (SELECT jobid FROM cron.job WHERE jobname='ppd-suggestion-retention') AND end_time < now()-interval '30 days';
$job$);
