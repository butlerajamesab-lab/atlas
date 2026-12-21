-- Clear the stored "confidence" (and "confidence_basis") keys from
-- signal_events.provenance (Alexander's yes, 2026-12-21, with a dry run and
-- an undo file first). New records stopped carrying the key on 2026-12-19
-- (PR 146). The identity hash column is not touched: identity_hash_v2 already
-- treats a record without the key as {"confidence":1}, so a re-fetched record
-- still meets its stored copy. Every cleared value is kept first in
-- atlas.provenance_confidence_cleared_20261221, one row per record, so the
-- undo file can put each value back exactly.
-- Run: create the table and function once, then call the function per
-- stream and offset range (batches of about 100,000 rows), with
-- VACUUM public.signal_events between large groups of batches.
-- Undo: rollback/20261221_clear_stored_provenance_confidence_rollback.sql
begin;

create table if not exists atlas.provenance_confidence_cleared_20261221 (
  stream_id text not null,
  "offset" bigint not null,
  confidence jsonb,
  confidence_basis jsonb,
  cleared_at timestamptz not null default now(),
  primary key (stream_id, "offset")
);

create or replace function atlas.clear_provenance_confidence_batch_20261221(p_stream text, p_from bigint, p_to bigint)
returns integer
language plpgsql
as $$
declare
  n integer;
begin
  insert into atlas.provenance_confidence_cleared_20261221 (stream_id, "offset", confidence, confidence_basis)
  select stream_id, "offset", provenance->'confidence', provenance->'confidence_basis'
  from public.signal_events
  where stream_id = p_stream and "offset" >= p_from and "offset" < p_to
    and (provenance ? 'confidence' or provenance ? 'confidence_basis')
  on conflict (stream_id, "offset") do nothing;

  update public.signal_events s
  set provenance = s.provenance - 'confidence' - 'confidence_basis'
  from atlas.provenance_confidence_cleared_20261221 b
  where s.stream_id = p_stream and s."offset" >= p_from and s."offset" < p_to
    and b.stream_id = s.stream_id and b."offset" = s."offset"
    and (s.provenance ? 'confidence' or s.provenance ? 'confidence_basis');
  get diagnostics n = row_count;
  return n;
end $$;

commit;
