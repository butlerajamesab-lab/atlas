begin;
update atlas.sealed_bundle_registry set status='withdrawn', notes=coalesce(notes,'')||' | withdrawn by UNDO-29' where bundle_name = 'us-owner-join-2026-12-v1' and status='current';
select bundle_name, status from atlas.sealed_bundle_registry where bundle_name = 'us-owner-join-2026-12-v1';
commit;
