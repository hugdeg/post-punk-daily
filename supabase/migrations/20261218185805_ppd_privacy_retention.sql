-- PPD user-approved retention. No identifiers or comments in long-term aggregates.
create table public.ppd_retention_aggregates (
 category text not null check (category in ('audience','votes')),
 period date not null,
 sessions bigint not null default 0, pages bigint not null default 0,
 views bigint not null default 0, platform_clicks bigint not null default 0,
 shares bigint not null default 0, votes bigint not null default 0,
 likes bigint not null default 0, mixed bigint not null default 0,
 dislikes bigint not null default 0, known bigint not null default 0,
 primary key(category,period)
);
alter table public.ppd_retention_aggregates enable row level security;
revoke all on public.ppd_retention_aggregates from public,anon,authenticated;
grant select on public.ppd_retention_aggregates to service_role;
select cron.schedule('ppd-personal-data-retention','25 3 * * *',$job$
with expired as (
 delete from public.ppd_events where day < ((now() at time zone 'UTC')::date - interval '13 months')::date
 returning day,session_hash,kind
)
insert into public.ppd_retention_aggregates as a(category,period,sessions,pages,views,platform_clicks,shares)
select 'audience', day, count(distinct session_hash),count(*) filter(where kind='page'),count(*) filter(where kind='artist_view'),count(*) filter(where kind='platform'),count(*) filter(where kind='share')
from expired group by day
on conflict(category,period) do update set sessions=a.sessions+excluded.sessions,pages=a.pages+excluded.pages,views=a.views+excluded.views,platform_clicks=a.platform_clicks+excluded.platform_clicks,shares=a.shares+excluded.shares;
with expired as (
 delete from public.ppd_votes where updated_at < now() - interval '24 months'
 returning updated_at,rating,already_known
)
insert into public.ppd_retention_aggregates as a(category,period,votes,likes,mixed,dislikes,known)
select 'votes',date_trunc('month',updated_at at time zone 'UTC')::date,count(*),count(*) filter(where rating='like'),count(*) filter(where rating='mixed'),count(*) filter(where rating='dislike'),count(*) filter(where already_known)
from expired group by 2
on conflict(category,period) do update set votes=a.votes+excluded.votes,likes=a.likes+excluded.likes,mixed=a.mixed+excluded.mixed,dislikes=a.dislikes+excluded.dislikes,known=a.known+excluded.known;
delete from cron.job_run_details where jobid in(select jobid from cron.job where jobname='ppd-personal-data-retention') and end_time < now()-interval '30 days';
$job$);