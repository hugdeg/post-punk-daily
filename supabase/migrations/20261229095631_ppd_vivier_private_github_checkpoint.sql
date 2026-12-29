create table public.ppd_vivier_runner_state (
 id integer primary key check (id=1),
 payload text not null default '' check (length(payload)<=4000000),
 run_id text,
 run_attempt text,
 updated_at timestamptz not null default now()
);
alter table public.ppd_vivier_runner_state enable row level security;
revoke all on public.ppd_vivier_runner_state from public, anon, authenticated;
grant select, update on public.ppd_vivier_runner_state to service_role;
insert into public.ppd_vivier_runner_state(id) values(1);
