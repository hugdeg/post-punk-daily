-- Staged migration source; apply through the managed Supabase migration flow only after review.
begin;
create table public.ppd_social_publications (
  artist_id text not null check (length(artist_id)<=100 and artist_id ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
  artist_name text not null check(length(artist_name) between 1 and 140),
  discovery_date date not null,
  network text not null check(network in ('facebook','instagram','whatsapp')),
  message text not null check(length(message) between 1 and 2400),
  state text not null check(state in ('pending','manual','sending','published','retry','blocked','uncertain')),
  attempts integer not null default 0 check(attempts between 0 and 5),
  claim uuid,
  code text,
  remote_id text check(remote_id is null or remote_id ~ '^[0-9_]{1,100}$'),
  next_attempt_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  published_at timestamptz,
  primary key(artist_id,network),
  check ((state='sending')=(claim is not null)),
  check ((state='published')=(published_at is not null))
);
alter table public.ppd_social_publications enable row level security;
revoke all on public.ppd_social_publications from public, anon, authenticated, service_role;
grant select,insert,update on public.ppd_social_publications to service_role;
create index ppd_social_updates_idx on public.ppd_social_publications(updated_at desc);
commit;
