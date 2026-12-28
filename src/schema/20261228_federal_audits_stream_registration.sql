-- Federal single audits (Federal Audit Clearinghouse) as their own Atlas
-- stream. The adapter (ingestFederalAudits) posts with source_id
-- 'federal_audits', which resolves to this stream by stream_id.
-- Undo: rollback/20261228_federal_audits_stream_registration_rollback.sql
begin;

insert into public.streams (
  stream_id, source_id, jurisdiction_id, module_hint,
  throughput_profile, safety_profile, governance_contract_id, status
) values (
  'federal_audits', 'federal_audits', 'us_federal', 'public_money',
  'medium', 'default', 'atlas-federal-audits-v1', 'active'
)
on conflict (stream_id) do nothing;

commit;
