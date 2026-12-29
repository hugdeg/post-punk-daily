-- The vivier catalogue is provisioned separately; historical synthetic restore fixtures may omit it.
-- Production already has this table, so this is equivalent to the applied migration there.
alter table if exists public.ppd_vivier_leads add column if not exists qualification_review jsonb;
