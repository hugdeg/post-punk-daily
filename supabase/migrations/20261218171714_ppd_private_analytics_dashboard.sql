create table public.ppd_admins (
 email text primary key check (email=lower(email))
);
alter table public.ppd_admins enable row level security;
revoke all on public.ppd_admins from public,anon,authenticated;
grant select on public.ppd_admins to service_role;
-- Admin allowlist is configured privately in the deployed database, never in the public repository.
alter table public.ppd_votes add column moderation_id uuid not null default gen_random_uuid();
create unique index ppd_votes_moderation_id on public.ppd_votes(moderation_id);
create index ppd_events_day_kind_idx on public.ppd_events(day,kind);
create function public.ppd_admin_report(p_from date,p_to date,p_artists text[] default null) returns jsonb
language sql stable security invoker set search_path = '' as $$
with e as (
 select * from public.ppd_events where day between p_from and p_to and (p_artists is null or artist_id=any(p_artists))
), v as (
 select * from public.ppd_votes where (p_artists is null or artist_id=any(p_artists))
), vp as (
 select * from v where (updated_at at time zone 'UTC')::date between p_from and p_to
), by_day as (
 select day,count(distinct session_hash) sessions,count(*) filter(where kind='page') pages,count(*) filter(where kind='artist_view') views,
 count(*) filter(where kind='platform') platform_clicks,count(*) filter(where kind='share') shares from e group by day
), by_source as (select source label,count(distinct session_hash) value from e group by source),
by_device as (select device label,count(distinct session_hash) value from e group by device),
by_platform as (select target label,count(*) value from e where kind='platform' group by target),
by_share as (select target label,count(*) value from e where kind='share' group by target),
by_nav as (select target label,count(*) value from e where kind='nav' group by target),
by_filter as (select target label,count(*) value from e where kind='filter' group by target),
artist_events as (select artist_id,count(*) filter(where kind='artist_view') views,count(*) filter(where kind='platform') platform_clicks,count(*) filter(where kind='share') shares from e where artist_id<>'' group by artist_id),
artist_votes as (select artist_id,count(*) total,count(*) filter(where rating='like') likes,count(*) filter(where rating='mixed') mixed,count(*) filter(where rating='dislike') dislikes,count(*) filter(where already_known) known from vp group by artist_id),
artists as (select a.id,coalesce(ae.views,0) views,coalesce(ae.platform_clicks,0) platform_clicks,coalesce(ae.shares,0) shares,coalesce(av.total,0) votes,coalesce(av.likes,0) likes,coalesce(av.mixed,0) mixed,coalesce(av.dislikes,0) dislikes,coalesce(av.known,0) known from public.ppd_artists a left join artist_events ae on ae.artist_id=a.id left join artist_votes av on av.artist_id=a.id where p_artists is null or a.id=any(p_artists))
select jsonb_build_object(
 'totals',jsonb_build_object('sessions',(select count(distinct session_hash) from e),'pages',(select count(*) from e where kind='page'),'views',(select count(*) from e where kind='artist_view'),'platform_clicks',(select count(*) from e where kind='platform'),'shares',(select count(*) from e where kind='share'),'votes',(select count(*) from vp),'likes',(select count(*) from vp where rating='like'),'mixed',(select count(*) from vp where rating='mixed'),'dislikes',(select count(*) from vp where rating='dislike'),'known',(select count(*) from vp where already_known),'all_votes',(select count(*) from v),'pending',(select count(*) from v where comment is not null and moderation='pending')),
 'daily',coalesce((select jsonb_agg(to_jsonb(d) order by d.day) from by_day d),'[]'::jsonb),
 'sources',coalesce((select jsonb_agg(to_jsonb(d) order by d.value desc) from by_source d),'[]'::jsonb),
 'devices',coalesce((select jsonb_agg(to_jsonb(d) order by d.value desc) from by_device d),'[]'::jsonb),
 'platforms',coalesce((select jsonb_agg(to_jsonb(d) order by d.value desc) from by_platform d),'[]'::jsonb),
 'shares',coalesce((select jsonb_agg(to_jsonb(d) order by d.value desc) from by_share d),'[]'::jsonb),
 'navigation',coalesce((select jsonb_agg(to_jsonb(d) order by d.value desc) from by_nav d),'[]'::jsonb),
 'filters',coalesce((select jsonb_agg(to_jsonb(d) order by d.value desc) from by_filter d),'[]'::jsonb),
 'artists',coalesce((select jsonb_agg(to_jsonb(d) order by d.views desc,d.votes desc,d.id) from artists d),'[]'::jsonb)
);
$$;
revoke all on function public.ppd_admin_report(date,date,text[]) from public,anon,authenticated;
grant execute on function public.ppd_admin_report(date,date,text[]) to service_role;
