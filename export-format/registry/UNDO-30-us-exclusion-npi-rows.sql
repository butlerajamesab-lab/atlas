begin;
update atlas.sealed_bundle_registry set status='withdrawn', notes=coalesce(notes,'')||' | withdrawn by UNDO-30' where bundle_name = 'us-exclusion-npi-2026-12-v1' and status='current';
select bundle_name, status from atlas.sealed_bundle_registry where bundle_name = 'us-exclusion-npi-2026-12-v1';
commit;
