do $$
declare d date:=(now() at time zone 'Europe/Paris')::date; j jsonb; blocked boolean:=false; proof timestamptz;
begin
 insert into public.ppd_registry_events(entity_kind,entity_id,name,field,value,effective_on,origin) values
 ('artist','ppd-rollback-approval-fixture','Fixture A','discovery','proposed',d,'proposal'),
 ('artist','ppd-rollback-refusal-fixture','Fixture B','discovery','proposed',d,'proposal');
 insert into public.ppd_publication_queue(artist_id,payload,state) values
 ('ppd-rollback-approval-fixture',jsonb_build_object('version',1,'artist',jsonb_build_object('id','ppd-rollback-approval-fixture','name','Fixture A','date',d)),'awaiting_approval'),
 ('ppd-rollback-refusal-fixture',jsonb_build_object('version',1,'artist',jsonb_build_object('id','ppd-rollback-refusal-fixture','name','Fixture B','date',d)),'awaiting_approval');
 j:=public.ppd_claim_publication();
 if j->>'state'<>'empty' then raise exception 'unapproved draft was leased or unrelated live queue present'; end if;
 begin
  insert into public.ppd_publication_queue(artist_id,payload) values ('ppd-rollback-unapproved-fixture','{"version":1,"artist":{"id":"ppd-rollback-unapproved-fixture"}}');
 exception when others then blocked:=true;
 end;
 if not blocked then raise exception 'approval guard failed'; end if;
 insert into public.ppd_registry_events(entity_kind,entity_id,name,field,value,effective_on,origin) values
 ('artist','ppd-rollback-refusal-fixture','Fixture B','discovery','refused',d,'explicit'),
 ('artist','ppd-rollback-approval-fixture','Fixture A','discovery','accepted',d,'explicit');
 if (select state from public.ppd_publication_queue where artist_id='ppd-rollback-refusal-fixture')<>'dismissed' then raise exception 'refusal not dismissed'; end if;
 if (select state from public.ppd_publication_queue where artist_id='ppd-rollback-approval-fixture')<>'prepared' then raise exception 'approval not promoted atomically'; end if;
 j:=public.ppd_claim_publication();
 if j->>'artist_id'<>'ppd-rollback-approval-fixture' or j->>'state'<>'prepared' then raise exception 'approved draft not leased'; end if;
 if (public.ppd_claim_publication()->>'state')<>'waiting' then raise exception 'duplicate lease'; end if;
 perform public.ppd_finish_publication('ppd-rollback-approval-fixture',(j->>'lease')::uuid,'verified',repeat('a',40),'canonical_page_verified');
 if (select state from public.ppd_publication_queue where artist_id='ppd-rollback-approval-fixture')<>'verified' then raise exception 'finish failed'; end if;
 insert into public.ppd_playlist_status(artist_id,discovery_date,track,deezer,youtube,soundiiz) values ('ppd-rollback-approval-fixture',d,'Fixture track','present_verifie','present_verifie','destination_presente_mecanisme_non_verifie');
 select youtube_last_present_at into proof from public.ppd_playlist_status where artist_id='ppd-rollback-approval-fixture';
 if proof is null then raise exception 'initial proof missing'; end if;
 update public.ppd_playlist_status set youtube='configuration_requise',checked_at=clock_timestamp() where artist_id='ppd-rollback-approval-fixture';
 if (select youtube_last_present_at from public.ppd_playlist_status where artist_id='ppd-rollback-approval-fixture') is distinct from proof then raise exception 'proof lost on failed check'; end if;
 update public.ppd_playlist_status set track='Different fixture track' where artist_id='ppd-rollback-approval-fixture';
 if (select youtube_last_present_at from public.ppd_playlist_status where artist_id='ppd-rollback-approval-fixture') is not null then raise exception 'stale proof attached to a changed track'; end if;
end $$;
