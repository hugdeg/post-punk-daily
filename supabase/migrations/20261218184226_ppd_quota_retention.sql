-- PPD: keep seven UTC calendar days of technical quota counters.
-- No votes, comments, audience events, or user accounts are modified.
create extension if not exists pg_cron;
select cron.schedule(
  'ppd-quota-retention',
  '15 3 * * *',
  $job$delete from public.ppd_daily_quota
        where day < (now() at time zone 'UTC')::date - 6;
        delete from cron.job_run_details
        where jobid in (select jobid from cron.job where jobname = 'ppd-quota-retention')
          and end_time < now() - interval '30 days';$job$
);
