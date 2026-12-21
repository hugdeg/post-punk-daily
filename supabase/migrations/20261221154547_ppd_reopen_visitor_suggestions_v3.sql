-- Reopen the already reviewed intake v3 only after the owner confirmed actual iPhone notification receipt.
-- No direct execution rights for anon/authenticated; old RPCs remain disabled.
GRANT EXECUTE ON FUNCTION public.ppd_submit_suggestion_v3(text,text,text,text,text) TO service_role;
