CREATE OR REPLACE FUNCTION ppd_task_internal.facebook_follow_fallback()
RETURNS trigger
LANGUAGE plpgsql SECURITY INVOKER
SET search_path = pg_catalog, public
SET lock_timeout = '750ms'
AS $fn$
DECLARE
  v_marker text;
  v_owner uuid;
  v_url text;
BEGIN
  IF NEW.network <> 'facebook' OR NEW.state <> 'published' OR NEW.remote_id IS NULL OR NEW.published_at IS NULL THEN
    RETURN NEW;
  END IF;
  IF TG_OP = 'UPDATE' THEN
    IF OLD.state = 'published' AND OLD.remote_id IS NOT DISTINCT FROM NEW.remote_id THEN RETURN NEW; END IF;
  END IF;
  -- Net new ledger confirmation only. Existing historical rows are never scanned.
  v_marker := '[FB-FOLLOW:' || NEW.artist_id || ']';
  v_url := 'https://post-punk-daily.deghorain.com/artistes/' || NEW.artist_id || '/';
  BEGIN
    SELECT owner_uid INTO STRICT v_owner FROM public.ppd_project_tasks WHERE task_code = 'MR-041';
    INSERT INTO public.ppd_project_tasks (chantier,title,status,priority,owner_uid,evidence_url)
    SELECT 'Multiréseaux',
      'Facebook — suivre la page officielle de ' || NEW.artist_name ||
      ' depuis Post-Punk Daily (publication confirmée ; suivi automatique indisponible via API Meta). Vérifier que la page correspond à la fiche, puis suivre si nécessaire et marquer cette tâche réalisée. ' || v_marker,
      'a_faire','P2',v_owner,v_url
    WHERE NOT EXISTS (
      SELECT 1 FROM public.ppd_project_tasks
      WHERE owner_uid = v_owner AND right(title,length(v_marker)) = v_marker
    );
  EXCEPTION WHEN OTHERS THEN
    -- Do not roll back a confirmed Facebook publication because of an optional task.
    RAISE WARNING 'PPD Facebook follow fallback failed for % (SQLSTATE %)', NEW.artist_id, SQLSTATE;
  END;
  RETURN NEW;
END;
$fn$;
REVOKE ALL ON FUNCTION ppd_task_internal.facebook_follow_fallback() FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION ppd_task_internal.facebook_follow_fallback() TO service_role;
CREATE TRIGGER ppd_facebook_follow_fallback
AFTER INSERT OR UPDATE OF state,remote_id ON public.ppd_social_publications
FOR EACH ROW EXECUTE FUNCTION ppd_task_internal.facebook_follow_fallback();