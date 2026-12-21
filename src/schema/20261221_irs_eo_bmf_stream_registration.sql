-- IRS exempt-organization master-file listings (one row per EIN), as their
-- own Atlas stream. The adapter (ingestIrsEoBmf) posts with
-- source_id 'irs_eo_bmf', which resolves to this stream by
-- stream_id. The older irs_exempt_orgs stream (ProPublica sample) keeps
-- its stored rows. Undo: rollback/20261221_irs_eo_bmf_stream_registration_rollback.sql
begin;

insert into public.streams (
  stream_id, source_id, jurisdiction_id, module_hint,
  throughput_profile, safety_profile, governance_contract_id, status
) values (
  'irs_eo_bmf',
  'irs',
  'us_federal',
  'nonprofit_registry',
  'medium',
  'default',
  'atlas-irs-eo-bmf-v1',
  'active'
)
on conflict (stream_id) do nothing;

commit;
