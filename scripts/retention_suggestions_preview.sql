-- PREVIEW ONLY: non-destructive aggregate decision support, not a deletion schedule.
WITH classified AS (
  SELECT CASE
    WHEN state='accepted' AND published_at IS NOT NULL AND decision_at IS NOT NULL
      AND published_at >= decision_at AND published_at <= now()
      THEN CASE WHEN published_at <= now() - interval '180 days' THEN 'candidate_published_180d' ELSE 'published_recent' END
    WHEN state IN ('refused','duplicate','failed') AND decision_at IS NOT NULL AND decision_at <= now()
      THEN CASE WHEN decision_at <= now() - interval '90 days' THEN 'candidate_terminal_90d' ELSE 'terminal_recent' END
    WHEN published_at IS NOT NULL OR state IN ('refused','duplicate','failed') THEN 'review_required'
    WHEN state IN ('pending','reserved','sent','received','researching','awaiting_validation','accepted','uncertain')
      AND created_at <= now() - interval '180 days' THEN 'review_queue_180d'
    ELSE 'queue_recent'
  END AS proposed_action
  FROM public.ppd_suggestions
)
SELECT proposed_action, count(*) AS total FROM classified GROUP BY proposed_action ORDER BY proposed_action;
