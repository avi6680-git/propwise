CREATE SCHEMA IF NOT EXISTS extensions;
CREATE EXTENSION IF NOT EXISTS postgis WITH SCHEMA extensions;
CREATE EXTENSION IF NOT EXISTS pg_trgm WITH SCHEMA extensions;

CREATE TABLE IF NOT EXISTS addresses (
  id BIGSERIAL PRIMARY KEY,
  normalized_address TEXT NOT NULL,
  street TEXT,
  house_number TEXT,
  city TEXT,
  city_code TEXT,
  geom extensions.geometry(Point,4326),
  created_at timestamptz DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_addresses_geom ON addresses USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_addresses_trgm ON addresses USING GIN (normalized_address gin_trgm_ops);

CREATE TABLE IF NOT EXISTS parcels (
  id BIGSERIAL PRIMARY KEY,
  block_no TEXT,
  parcel_no TEXT,
  area_sqm numeric,
  geom extensions.geometry(MultiPolygon,4326),
  source TEXT,
  source_updated_at timestamptz,
  UNIQUE(block_no, parcel_no)
);
CREATE INDEX IF NOT EXISTS idx_parcels_geom ON parcels USING GIST (geom);

CREATE TABLE IF NOT EXISTS properties (
  id BIGSERIAL PRIMARY KEY,
  address_id BIGINT REFERENCES addresses(id),
  parcel_id BIGINT REFERENCES parcels(id),
  property_type TEXT,
  current_units integer,
  current_built_sqm numeric,
  canonical_status TEXT,
  created_at timestamptz DEFAULT now()
);

CREATE TABLE IF NOT EXISTS planning_plans (
  id BIGSERIAL PRIMARY KEY,
  plan_number TEXT UNIQUE,
  plan_name TEXT,
  status TEXT,
  authority TEXT,
  effective_date date,
  source_url TEXT,
  geom extensions.geometry(MultiPolygon,4326),
  source_updated_at timestamptz
);
CREATE INDEX IF NOT EXISTS idx_plans_geom ON planning_plans USING GIST (geom);

CREATE TABLE IF NOT EXISTS urban_renewal_projects (
  id BIGSERIAL PRIMARY KEY,
  external_id TEXT,
  project_name TEXT,
  city TEXT,
  developer TEXT,
  status TEXT,
  existing_units integer,
  proposed_units integer,
  plan_number TEXT,
  declaration_date date,
  permit_count integer,
  source_url TEXT,
  geom extensions.geometry(MultiPolygon,4326),
  source_updated_at timestamptz
);
CREATE INDEX IF NOT EXISTS idx_renewal_geom ON urban_renewal_projects USING GIST (geom);

CREATE TABLE IF NOT EXISTS evidence (
  id BIGSERIAL PRIMARY KEY,
  source_type TEXT NOT NULL,
  source_name TEXT,
  source_url TEXT,
  source_date date,
  retrieved_at timestamptz DEFAULT now(),
  authority_rank integer CHECK (authority_rank BETWEEN 1 AND 7),
  geographic_match numeric CHECK (geographic_match BETWEEN 0 AND 1),
  exact_entity_match numeric CHECK (exact_entity_match BETWEEN 0 AND 1),
  extraction_method TEXT,
  content_hash TEXT,
  raw_excerpt TEXT,
  metadata jsonb DEFAULT '{}'::jsonb
);

CREATE TABLE IF NOT EXISTS claims (
  id BIGSERIAL PRIMARY KEY,
  property_id BIGINT REFERENCES properties(id),
  parcel_id BIGINT REFERENCES parcels(id),
  renewal_project_id BIGINT REFERENCES urban_renewal_projects(id),
  plan_id BIGINT REFERENCES planning_plans(id),
  claim_type TEXT NOT NULL,
  value_json jsonb NOT NULL,
  units TEXT,
  confidence numeric CHECK (confidence BETWEEN 0 AND 1),
  status TEXT DEFAULT 'candidate',
  valid_from date,
  valid_to date,
  created_at timestamptz DEFAULT now()
);

CREATE TABLE IF NOT EXISTS claim_evidence (
  claim_id BIGINT REFERENCES claims(id) ON DELETE CASCADE,
  evidence_id BIGINT REFERENCES evidence(id) ON DELETE CASCADE,
  relation TEXT DEFAULT 'supports',
  PRIMARY KEY(claim_id,evidence_id)
);

CREATE TABLE IF NOT EXISTS market_observations (
  id BIGSERIAL PRIMARY KEY,
  property_id BIGINT REFERENCES properties(id),
  address_text TEXT,
  observation_type TEXT,
  observed_at date,
  price_ils numeric,
  area_sqm numeric,
  rooms numeric,
  source_name TEXT,
  source_url TEXT,
  evidence_id BIGINT REFERENCES evidence(id)
);

CREATE TABLE IF NOT EXISTS score_snapshots (
  id BIGSERIAL PRIMARY KEY,
  property_id BIGINT REFERENCES properties(id),
  opportunity_score numeric CHECK (opportunity_score BETWEEN 0 AND 100),
  confidence_score numeric CHECK (confidence_score BETWEEN 0 AND 100),
  urban_renewal_score numeric,
  planning_score numeric,
  market_gap_score numeric,
  timing_score numeric,
  liquidity_score numeric,
  risk_score numeric,
  inputs jsonb,
  model_version TEXT NOT NULL,
  calculated_at timestamptz DEFAULT now()
);

CREATE TABLE IF NOT EXISTS watchlists (
  id BIGSERIAL PRIMARY KEY,
  user_ref TEXT NOT NULL,
  property_id BIGINT REFERENCES properties(id),
  created_at timestamptz DEFAULT now(),
  UNIQUE(user_ref, property_id)
);

CREATE TABLE IF NOT EXISTS review_facts (
  fact_id TEXT PRIMARY KEY,
  document_id TEXT NOT NULL,
  field TEXT NOT NULL,
  permit_number TEXT,
  verification_level TEXT NOT NULL CHECK (verification_level IN ('machine_candidate', 'human_verified', 'professional_verified')),
  deleted boolean DEFAULT false,
  payload jsonb NOT NULL,
  created_at timestamptz DEFAULT now(),
  updated_at timestamptz DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_review_facts_document ON review_facts(document_id);
CREATE INDEX IF NOT EXISTS idx_review_facts_permit ON review_facts(permit_number);
CREATE INDEX IF NOT EXISTS idx_review_facts_payload ON review_facts USING GIN (payload);

CREATE TABLE IF NOT EXISTS review_events (
  id BIGSERIAL PRIMARY KEY,
  event_type TEXT NOT NULL,
  document_id TEXT,
  fact_id TEXT,
  reviewer TEXT,
  payload jsonb NOT NULL,
  created_at timestamptz DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_review_events_document ON review_events(document_id);
CREATE INDEX IF NOT EXISTS idx_review_events_fact ON review_events(fact_id);
CREATE INDEX IF NOT EXISTS idx_review_events_payload ON review_events USING GIN (payload);
