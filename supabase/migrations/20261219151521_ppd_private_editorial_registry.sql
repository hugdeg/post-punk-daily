CREATE TABLE public.ppd_registry_events (
 entity_kind text NOT NULL CHECK (entity_kind IN ('artist','source')),
 entity_id text NOT NULL CHECK (entity_id ~ '^[a-z0-9]+(-[a-z0-9]+)*$' AND length(entity_id)<=120),
 name text NOT NULL CHECK (length(trim(name)) BETWEEN 1 AND 160),
 field text NOT NULL,
 value text NOT NULL,
 effective_on date NOT NULL,
 origin text NOT NULL CHECK (origin IN ('explicit','published','configured','verified','proposal')),
 reference_url text CHECK (reference_url IS NULL OR (reference_url ~ '^https://' AND length(reference_url)<=1000)),
 note text CHECK (note IS NULL OR length(note)<=1000),
 recorded_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(entity_kind,entity_id,field,effective_on,value,origin),
 CHECK (
 (entity_kind='artist' AND ((field='discovery' AND value IN ('accepted','known','refused','passed','proposed')) OR (field IN ('follow_albums','follow_concerts') AND value IN ('yes','no'))))
 OR (entity_kind='source' AND field='status' AND value IN ('configured','verified','inactive'))
 ),
 CHECK (origin<>'verified' OR reference_url IS NOT NULL),
 CHECK (field NOT IN ('follow_albums','follow_concerts') OR origin IN ('explicit','configured')),
 CHECK (entity_kind<>'artist' OR field<>'discovery' OR (origin='explicit' OR (origin='published' AND value='accepted') OR (origin='proposal' AND value='proposed') OR (origin='configured' AND value='known')))
);
ALTER TABLE public.ppd_registry_events ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.ppd_registry_events FROM PUBLIC, anon, authenticated, service_role;
CREATE INDEX ppd_registry_events_latest_idx ON public.ppd_registry_events(entity_kind,entity_id,field,effective_on DESC,recorded_at DESC);
COMMENT ON TABLE public.ppd_registry_events IS 'Private editorial memory; direct authorized SQL only; append-only decisions and source status history. No client roles have privileges.';