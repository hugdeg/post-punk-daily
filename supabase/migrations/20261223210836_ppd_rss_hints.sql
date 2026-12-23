create function ppd_discovery_internal.rss_hints(p_titles jsonb) returns jsonb
language plpgsql security definer set search_path='' as $$
declare uid uuid := auth.uid();
begin
 if uid is null or (auth.jwt()->>'aal') is distinct from 'aal2' or (auth.jwt()->>'role') is distinct from 'authenticated'
 or not exists(select 1 from auth.users u join public.ppd_admins a on lower(a.email)=lower(u.email)
 where u.id=uid and u.email_confirmed_at is not null and not coalesce(u.is_anonymous,false))
 or not exists(select 1 from auth.sessions s where s.user_id=uid and s.id::text=auth.jwt()->>'session_id') then
 raise exception 'admin MFA required' using errcode='42501';
 end if;
 if jsonb_typeof(p_titles) is distinct from 'array' or length(p_titles::text)>20000 then raise exception 'invalid titles'; end if;
 if jsonb_array_length(p_titles)>30 or exists(select 1 from jsonb_array_elements(p_titles) x where jsonb_typeof(x)<>'string' or length(x#>>'{}')>240) then raise exception 'invalid titles'; end if;
 return coalesce((
 select jsonb_agg(exists (
 select 1 from public.ppd_registry_events e
 cross join lateral (select trim(regexp_replace(lower(e.name),'[^[:alnum:]]+',' ','g')) as name_norm) n
 where e.entity_kind='artist' and e.field='discovery' and e.value in ('accepted','known','refused','passed')
 and e.origin='explicit' and length(n.name_norm)>=4
 and strpos(' '||trim(regexp_replace(lower(t.title),'[^[:alnum:]]+',' ','g'))||' ',' '||n.name_norm||' ')>0
 ) order by t.ord)
 from jsonb_array_elements_text(p_titles) with ordinality t(title,ord)
 ),'[]'::jsonb);
end $$;
revoke all on function ppd_discovery_internal.rss_hints(jsonb) from public,anon,authenticated,service_role;
grant execute on function ppd_discovery_internal.rss_hints(jsonb) to authenticated;
create function public.ppd_rss_hints(p_titles jsonb) returns jsonb language sql security invoker set search_path='' as $$
 select ppd_discovery_internal.rss_hints(p_titles)
$$;
revoke all on function public.ppd_rss_hints(jsonb) from public,anon,authenticated,service_role;
grant execute on function public.ppd_rss_hints(jsonb) to authenticated;
notify pgrst,'reload schema';
