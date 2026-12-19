CREATE TABLE public.ppd_audience_counts (
 day date NOT NULL DEFAULT ((now() AT TIME ZONE 'UTC')::date),
 kind text NOT NULL CHECK(kind IN ('page','artist_view','platform','share','nav','filter')),
 artist_id text NOT NULL CHECK(char_length(artist_id)<=100),
 target text NOT NULL CHECK(char_length(target)<=24),
 source text NOT NULL CHECK(source IN ('direct','external','whatsapp','facebook','x','partage','copie','')),
 device text NOT NULL CHECK(device IN ('mobile','tablet','desktop','')),
 n bigint NOT NULL DEFAULT 1 CHECK(n>0),
 PRIMARY KEY(day,kind,artist_id,target,source,device)
);
ALTER TABLE public.ppd_audience_counts ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.ppd_audience_counts FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE ON public.ppd_audience_counts TO service_role;
CREATE FUNCTION public.ppd_count_audience(p_kind text,p_artist text,p_target text,p_source text,p_device text) RETURNS void
 LANGUAGE sql SET search_path='' AS $$
 INSERT INTO public.ppd_audience_counts(kind,artist_id,target,source,device)
 VALUES (p_kind,p_artist,p_target,CASE WHEN p_kind='page' THEN p_source ELSE '' END,CASE WHEN p_kind='page' THEN p_device ELSE '' END)
 ON CONFLICT(day,kind,artist_id,target,source,device) DO UPDATE SET n=ppd_audience_counts.n+1;
 $$;
REVOKE ALL ON FUNCTION public.ppd_count_audience(text,text,text,text,text) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.ppd_count_audience(text,text,text,text,text) TO service_role;
CREATE VIEW public.ppd_audience_combined WITH (security_invoker=true) AS
 SELECT day,session_hash,artist_id,kind,target,source,device,1::bigint n FROM public.ppd_events
 UNION ALL SELECT day,NULL::text,artist_id,kind,target,source,device,n FROM public.ppd_audience_counts;
REVOKE ALL ON public.ppd_audience_combined FROM PUBLIC,anon,authenticated;
GRANT SELECT ON public.ppd_audience_combined TO service_role;
CREATE OR REPLACE VIEW public.ppd_admin_daily WITH (security_invoker=true) AS
 SELECT day,count(DISTINCT session_hash) sessions,coalesce(sum(n) FILTER (WHERE kind='page'),0)::bigint pages,coalesce(sum(n) FILTER (WHERE kind='artist_view'),0)::bigint artist_views,coalesce(sum(n) FILTER (WHERE kind='platform'),0)::bigint platform_clicks,coalesce(sum(n) FILTER (WHERE kind='share'),0)::bigint share_clicks FROM public.ppd_audience_combined GROUP BY day;
CREATE OR REPLACE VIEW public.ppd_admin_artists WITH (security_invoker=true) AS
 SELECT a.id,coalesce(sum(e.n) FILTER(WHERE e.kind='artist_view'),0)::bigint views,coalesce(sum(e.n) FILTER(WHERE e.kind='platform'),0)::bigint platform_clicks,coalesce(sum(e.n) FILTER(WHERE e.kind='share'),0)::bigint share_clicks FROM public.ppd_artists a LEFT JOIN public.ppd_audience_combined e ON e.artist_id=a.id GROUP BY a.id;
REVOKE ALL ON public.ppd_admin_daily,public.ppd_admin_artists FROM PUBLIC,anon,authenticated;
GRANT SELECT ON public.ppd_admin_daily,public.ppd_admin_artists TO service_role;
CREATE OR REPLACE FUNCTION public.ppd_admin_report(p_from date, p_to date, p_artists text[] DEFAULT NULL::text[])
 RETURNS jsonb
 LANGUAGE sql
 STABLE
 SET search_path TO ''
AS $function$
with e as (
 select * from public.ppd_audience_combined where day between p_from and p_to and (p_artists is null or artist_id=any(p_artists))
), v as (
 select * from public.ppd_votes where (p_artists is null or artist_id=any(p_artists))
), vp as (
 select * from v where (updated_at at time zone 'UTC')::date between p_from and p_to
), by_day as (
 select day,count(distinct session_hash) sessions,coalesce(sum(n) filter(where kind='page'),0) pages,coalesce(sum(n) filter(where kind='artist_view'),0) views,
 coalesce(sum(n) filter(where kind='platform'),0) platform_clicks,coalesce(sum(n) filter(where kind='share'),0) shares from e group by day
), by_source as (select source label,sum(n) value from e where kind='page' group by source),
by_device as (select device label,sum(n) value from e where kind='page' group by device),
by_platform as (select target label,sum(n) value from e where kind='platform' group by target),
by_share as (select target label,sum(n) value from e where kind='share' group by target),
by_nav as (select target label,sum(n) value from e where kind='nav' group by target),
by_filter as (select target label,sum(n) value from e where kind='filter' group by target),
artist_events as (select artist_id,coalesce(sum(n) filter(where kind='artist_view'),0) views,coalesce(sum(n) filter(where kind='platform'),0) platform_clicks,coalesce(sum(n) filter(where kind='share'),0) shares from e where artist_id<>'' group by artist_id),
artist_votes as (select artist_id,count(*) total,count(*) filter(where rating='like') likes,count(*) filter(where rating='mixed') mixed,count(*) filter(where rating='dislike') dislikes,count(*) filter(where already_known) known from vp group by artist_id),
artists as (select a.id,coalesce(ae.views,0) views,coalesce(ae.platform_clicks,0) platform_clicks,coalesce(ae.shares,0) shares,coalesce(av.total,0) votes,coalesce(av.likes,0) likes,coalesce(av.mixed,0) mixed,coalesce(av.dislikes,0) dislikes,coalesce(av.known,0) known from public.ppd_artists a left join artist_events ae on ae.artist_id=a.id left join artist_votes av on av.artist_id=a.id where p_artists is null or a.id=any(p_artists))
select jsonb_build_object(
 'totals',jsonb_build_object('sessions',(select count(distinct session_hash) from e),'pages',(select coalesce(sum(n),0) from e where kind='page'),'views',(select coalesce(sum(n),0) from e where kind='artist_view'),'platform_clicks',(select coalesce(sum(n),0) from e where kind='platform'),'shares',(select coalesce(sum(n),0) from e where kind='share'),'votes',(select count(*) from vp),'likes',(select count(*) from vp where rating='like'),'mixed',(select count(*) from vp where rating='mixed'),'dislikes',(select count(*) from vp where rating='dislike'),'known',(select count(*) from vp where already_known),'all_votes',(select count(*) from v),'pending',(select count(*) from v where comment is not null and moderation='pending')),
 'daily',coalesce((select jsonb_agg(to_jsonb(d) order by d.day) from by_day d),'[]'::jsonb),
 'sources',coalesce((select jsonb_agg(to_jsonb(d) order by d.value desc) from by_source d),'[]'::jsonb),
 'devices',coalesce((select jsonb_agg(to_jsonb(d) order by d.value desc) from by_device d),'[]'::jsonb),
 'platforms',coalesce((select jsonb_agg(to_jsonb(d) order by d.value desc) from by_platform d),'[]'::jsonb),
 'shares',coalesce((select jsonb_agg(to_jsonb(d) order by d.value desc) from by_share d),'[]'::jsonb),
 'navigation',coalesce((select jsonb_agg(to_jsonb(d) order by d.value desc) from by_nav d),'[]'::jsonb),
 'filters',coalesce((select jsonb_agg(to_jsonb(d) order by d.value desc) from by_filter d),'[]'::jsonb),
 'artists',coalesce((select jsonb_agg(to_jsonb(d) order by d.views desc,d.votes desc,d.id) from artists d),'[]'::jsonb)
);
$function$
;
REVOKE ALL ON FUNCTION public.ppd_admin_report(date,date,text[]) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.ppd_admin_report(date,date,text[]) TO service_role;
