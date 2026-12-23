create function ppd_discovery_internal.watch_hints(p_rows jsonb) returns jsonb
language plpgsql security definer set search_path='' as $$
declare uid uuid := auth.uid();
begin
 if uid is null or (auth.jwt()->>'aal') is distinct from 'aal2' or (auth.jwt()->>'role') is distinct from 'authenticated'
 or not exists(select 1 from auth.users u join public.ppd_admins a on lower(a.email)=lower(u.email)
 where u.id=uid and u.email_confirmed_at is not null and not coalesce(u.is_anonymous,false))
 or not exists(select 1 from auth.sessions s where s.user_id=uid and s.id::text=auth.jwt()->>'session_id') then
 raise exception 'admin MFA required' using errcode='42501';
 end if;
 if jsonb_typeof(p_rows) is distinct from 'array' or length(p_rows::text)>220000 then raise exception 'invalid signals'; end if;
 if jsonb_array_length(p_rows)>600 or exists(select 1 from jsonb_array_elements(p_rows) x
 where jsonb_typeof(x) is distinct from 'object' or jsonb_typeof(x->'title') is distinct from 'string' or length(x->>'title') not between 1 and 240 or coalesce(x->>'kind','') not in ('album','concert')) then raise exception 'invalid signals'; end if;
 return coalesce((
 with latest as (
 select distinct on (entity_id,field) entity_id,name,field,value
 from public.ppd_registry_events
 where entity_kind='artist' and field in ('follow_albums','follow_concerts') and origin in ('explicit','configured')
 and effective_on<=(now() at time zone 'Europe/Paris')::date
 order by entity_id,field,(origin='explicit') desc,effective_on desc,recorded_at desc,(value='no') desc
 ), followed as (
 select name,field,trim(regexp_replace(lower(name),'[^[:alnum:]]+',' ','g')) as name_norm from latest where value='yes'
 )
 select jsonb_agg(coalesce((
 select jsonb_agg(distinct f.name order by f.name) from followed f
 where f.field=case when t.row->>'kind'='album' then 'follow_albums' else 'follow_concerts' end
 and length(f.name_norm)>=4
 and strpos(' '||trim(regexp_replace(lower(t.row->>'title'),'[^[:alnum:]]+',' ','g'))||' ',' '||f.name_norm||' ')>0
 ),'[]'::jsonb) order by t.ord)
 from jsonb_array_elements(p_rows) with ordinality t(row,ord)
 ),'[]'::jsonb);
end $$;
revoke all on function ppd_discovery_internal.watch_hints(jsonb) from public,anon,authenticated,service_role;
grant execute on function ppd_discovery_internal.watch_hints(jsonb) to authenticated;
create function public.ppd_watch_hints(p_rows jsonb) returns jsonb language sql security invoker set search_path='' as $$
 select ppd_discovery_internal.watch_hints(p_rows)
$$;
revoke all on function public.ppd_watch_hints(jsonb) from public,anon,authenticated,service_role;
grant execute on function public.ppd_watch_hints(jsonb) to authenticated;
notify pgrst,'reload schema';
