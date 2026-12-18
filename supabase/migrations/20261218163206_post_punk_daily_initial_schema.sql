create table public.ppd_artists (
 id text primary key check (id ~ '^[a-z0-9]+(-[a-z0-9]+)*$' and length(id)<=100),
 created_at timestamptz not null default now()
);
create table public.ppd_votes (
 artist_id text not null references public.ppd_artists(id),
 visitor_hash text not null check (visitor_hash ~ '^[0-9a-f]{64}$'),
 rating text not null check (rating in ('like','mixed','dislike')),
 already_known boolean not null default false,
 comment text check (char_length(comment)<=800),
 moderation text not null default 'pending' check (moderation in ('pending','approved','rejected')),
 updated_at timestamptz not null default now(),
 primary key (artist_id,visitor_hash)
);
create index ppd_votes_updated_idx on public.ppd_votes(updated_at);
create table public.ppd_events (
 day date not null default ((now() at time zone 'UTC')::date),
 session_hash text not null check (session_hash ~ '^[0-9a-f]{64}$'),
 artist_id text not null default '' check (length(artist_id)<=100),
 kind text not null check (kind in ('page','artist_view','platform','share','nav','filter')),
 target text not null default '' check (length(target)<=40),
 source text not null check (source in ('whatsapp','facebook','x','partage','copie','direct','external')),
 device text not null check (device in ('mobile','tablet','desktop')),
 primary key(day,session_hash,artist_id,kind,target)
);
create index ppd_events_artist_idx on public.ppd_events(artist_id,day);
create table public.ppd_daily_quota (
 day date not null default ((now() at time zone 'UTC')::date),
 bucket text not null check (length(bucket)<=80),
 hits integer not null check (hits>0),
 primary key(day,bucket)
);
alter table public.ppd_artists enable row level security;
alter table public.ppd_votes enable row level security;
alter table public.ppd_events enable row level security;
alter table public.ppd_daily_quota enable row level security;
revoke all on public.ppd_artists,public.ppd_votes,public.ppd_events,public.ppd_daily_quota from public,anon,authenticated;
grant select,insert,update,delete on public.ppd_artists,public.ppd_votes,public.ppd_events,public.ppd_daily_quota to service_role;
insert into public.ppd_artists(id) values ('schonwald'),('position-nuit'),('zipper-melbourne'),('agatha-is-dead-berlin'),('turquoise-bruxelles'),('bart-and-the-brats'),('necklace-johannesburg'),('glittering-insects'),('bureau-de-change'),('the-sick-man-of-europe');
create function public.ppd_take_quota(p_bucket text,p_limit integer) returns boolean
language plpgsql security invoker set search_path = '' as $$
declare n integer;
begin
 insert into public.ppd_daily_quota as q (bucket,hits) values (p_bucket,1)
 on conflict (day,bucket) do update set hits=q.hits+1 where q.hits<p_limit
 returning hits into n;
 return n is not null;
end;$$;
create function public.ppd_save_vote(p_artist text,p_hash text,p_rating text,p_known boolean,p_comment text) returns void
language sql security invoker set search_path = '' as $$
 insert into public.ppd_votes as v(artist_id,visitor_hash,rating,already_known,comment)
 values(p_artist,p_hash,p_rating,p_known,nullif(trim(p_comment),''))
 on conflict(artist_id,visitor_hash) do update set rating=excluded.rating,already_known=excluded.already_known,
 moderation=case when v.comment is not distinct from excluded.comment then v.moderation else 'pending' end,
 comment=excluded.comment,updated_at=now();
$$;
create function public.ppd_summary() returns table(artist_id text,likes bigint,mixed bigint,dislikes bigint,known bigint,total bigint)
language sql stable security invoker set search_path = '' as $$
 select a.id,count(*) filter(where v.rating='like'),count(*) filter(where v.rating='mixed'),count(*) filter(where v.rating='dislike'),count(*) filter(where v.already_known),count(v.visitor_hash)
 from public.ppd_artists a left join public.ppd_votes v on v.artist_id=a.id group by a.id;
$$;
revoke all on function public.ppd_take_quota(text,integer),public.ppd_save_vote(text,text,text,boolean,text),public.ppd_summary() from public,anon,authenticated;
grant execute on function public.ppd_take_quota(text,integer),public.ppd_save_vote(text,text,text,boolean,text),public.ppd_summary() to service_role;
create view public.ppd_admin_daily with (security_invoker=true) as
 select day,count(distinct session_hash) as sessions,
 count(*) filter(where kind='page') as pages,
 count(*) filter(where kind='artist_view') as artist_views,
 count(*) filter(where kind='platform') as platform_clicks,
 count(*) filter(where kind='share') as share_clicks
 from public.ppd_events group by day;
create view public.ppd_admin_artists with (security_invoker=true) as
 select a.id, count(*) filter(where e.kind='artist_view') as views,
 count(*) filter(where e.kind='platform') as platform_clicks,
 count(*) filter(where e.kind='share') as share_clicks
 from public.ppd_artists a left join public.ppd_events e on e.artist_id=a.id group by a.id;
revoke all on public.ppd_admin_daily,public.ppd_admin_artists from public,anon,authenticated;
grant select on public.ppd_admin_daily,public.ppd_admin_artists to service_role;
