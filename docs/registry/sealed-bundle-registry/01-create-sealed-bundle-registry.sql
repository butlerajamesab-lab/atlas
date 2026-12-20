begin;
create table atlas.sealed_bundle_registry (
  bundle_name        text primary key check (bundle_name ~ '^[a-z0-9][a-z0-9.-]+$'),
  lane               text not null check (lane in ('elder_care','mental_health','housing','pharmacy','other')),
  jurisdiction       text not null check (jurisdiction ~ '^[A-Z]{2}$'),
  version_label      text not null check (version_label ~ '^v[0-9]+$'),
  seal_sha256        text not null unique check (seal_sha256 ~ '^[0-9a-f]{64}$'),
  supersedes_bundle  text references atlas.sealed_bundle_registry(bundle_name),
  supersedes_seal    text check (supersedes_seal ~ '^[0-9a-f]{64}$'),
  status             text not null check (status in ('current','superseded','withdrawn')),
  answer_key         text,
  builder            text,
  storage_project    text not null,
  storage_bucket     text not null,
  storage_prefix     text not null,
  file_count         integer check (file_count >= 0),
  total_bytes        bigint check (total_bytes >= 0),
  read_back_at       timestamptz,
  read_back_note     text,
  notes              text,
  recorded_at        timestamptz not null default now(),
  check ((supersedes_bundle is null) = (supersedes_seal is null))
);
comment on table atlas.sealed_bundle_registry is 'One row per sealed evidence bundle from every lane (elder care, mental health, housing, pharmacy). The seal is sha256 of the bundle''s SHA256SUMS. The full bundle lives in storage at storage_bucket/storage_prefix; this table records where, what it supersedes, and when it was read back there. Rows are never deleted: a replaced bundle is marked superseded.';
create index sealed_bundle_registry_lane_status on atlas.sealed_bundle_registry (lane, status);
alter table atlas.sealed_bundle_registry enable row level security;
revoke all on atlas.sealed_bundle_registry from anon, authenticated;
commit;
