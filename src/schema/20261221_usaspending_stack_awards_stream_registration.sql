-- Federal awards to recipients whose name matched an ownership-stack
-- organization name (USAspending), as their own Atlas stream. The adapter
-- (ingestUsaSpendingStackAwards) posts with source_id
-- 'usaspending_stack_awards', which resolves to this stream by stream_id.
-- The older usa_spending stream (50 historical rows) keeps its stored rows.
-- Undo: rollback/20261221_usaspending_stack_awards_stream_registration_rollback.sql
begin;

insert into public.streams (
  stream_id, source_id, jurisdiction_id, module_hint,
  throughput_profile, safety_profile, governance_contract_id, status
) values (
  'usaspending_stack_awards',
  'usaspending',
  'us_federal',
  'federal_contracts',
  'medium',
  'default',
  'atlas-usaspending-stack-awards-v1',
  'active'
)
on conflict (stream_id) do nothing;

commit;
