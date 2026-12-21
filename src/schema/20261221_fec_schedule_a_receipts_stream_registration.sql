-- FEC Schedule A receipts by ownership-stack organization name as their
-- own Atlas stream. The adapter (ingestFecOrgReceipts) posts with
-- source_id 'fec_schedule_a_receipts', which resolves to this stream by
-- stream_id. Same profile as the older fec_campaign_finance stream, which
-- keeps its stored rows. Undo: rollback/20261221_fec_schedule_a_receipts_stream_registration_rollback.sql
begin;

insert into public.streams (
  stream_id, source_id, jurisdiction_id, module_hint,
  throughput_profile, safety_profile, governance_contract_id, status
) values (
  'fec_schedule_a_receipts',
  'fec',
  'us_federal',
  'campaign_finance',
  'high',
  'restricted',
  'atlas-fec-schedule-a-receipts-v1',
  'active'
)
on conflict (stream_id) do nothing;

commit;
