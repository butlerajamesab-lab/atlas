-- Organizations registered to receive federal money (SAM.gov) as their own Atlas
-- stream. The adapter (ingestSamEntities) posts with source_id
-- 'sam_entities', which resolves to this stream by stream_id.
-- Undo: rollback/20261228_sam_entities_stream_registration_rollback.sql
begin;

insert into public.streams (
  stream_id, source_id, jurisdiction_id, module_hint,
  throughput_profile, safety_profile, governance_contract_id, status
) values (
  'sam_entities', 'sam_entities', 'us_federal', 'public_money',
  'medium', 'default', 'atlas-sam-entities-v1', 'active'
)
on conflict (stream_id) do nothing;

commit;
