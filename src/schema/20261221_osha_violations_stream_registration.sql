-- OSHA citations (DOL OSHA_violation) as their own Atlas stream.
-- The inspection stream carries no penalty; citations and penalties live
-- in OSHA_violation, keyed by activity_nr + citation_id. The adapter
-- (ingestOshaCitationHistory) posts with source_id 'osha_violations',
-- which resolves to this stream by stream_id. Same profile as the
-- inspection stream. Undo: rollback/20261221_osha_violations_stream_registration_rollback.sql
begin;

insert into public.streams (
  stream_id, source_id, jurisdiction_id, module_hint,
  throughput_profile, safety_profile, governance_contract_id, status
) values (
  'osha_violations',
  'osha',
  'us_federal',
  'workplace_safety',
  'high',
  'restricted',
  'atlas-osha-violations-v1',
  'active'
)
on conflict (stream_id) do nothing;

commit;
