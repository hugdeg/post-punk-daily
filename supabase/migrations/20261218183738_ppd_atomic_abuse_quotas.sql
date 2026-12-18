-- Atomic rate limits: rejected attempts do not consume other buckets.
create or replace function public.ppd_take_quota_multi(p_buckets text[], p_limits integer[])
returns boolean
language plpgsql
security invoker
set search_path = ''
as $$
declare item record; n integer;
begin
  if coalesce(cardinality(p_buckets),0) not between 1 and 8
     or cardinality(p_buckets) is distinct from cardinality(p_limits)
     or exists (select 1 from unnest(p_buckets,p_limits) as u(bucket,lim)
                where bucket is null or length(bucket) not between 1 and 80 or lim is null or lim not between 1 and 50000)
     or (select count(distinct b) from unnest(p_buckets) as b) <> cardinality(p_buckets)
  then return false; end if;
  begin
    for item in select bucket,lim from unnest(p_buckets,p_limits) as u(bucket,lim) order by bucket
    loop
      insert into public.ppd_daily_quota as q (bucket,hits) values (item.bucket,1)
      on conflict (day,bucket) do update set hits=q.hits+1 where q.hits<item.lim
      returning hits into n;
      if not found then raise sqlstate 'PZ001'; end if;
    end loop;
  exception when sqlstate 'PZ001' then
    return false;
  end;
  return true;
end;
$$;
revoke all on function public.ppd_take_quota_multi(text[],integer[]) from public, anon, authenticated;
grant execute on function public.ppd_take_quota_multi(text[],integer[]) to service_role;
