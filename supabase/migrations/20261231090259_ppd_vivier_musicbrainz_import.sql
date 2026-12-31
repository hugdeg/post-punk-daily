-- Existing private vivier; synthetic historical restore fixtures may omit it.
do $$
begin
  if to_regclass('public.ppd_vivier_leads') is not null then
    alter table public.ppd_vivier_leads add column if not exists musicbrainz_import jsonb;
    comment on column public.ppd_vivier_leads.musicbrainz_import is 'Original MusicBrainz CSV record and unverified activity hint. Never editorial validation, never activity evidence. Private vivier only.';
  end if;
end $$;
