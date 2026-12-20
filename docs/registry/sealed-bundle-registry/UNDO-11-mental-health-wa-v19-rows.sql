begin;
delete from atlas.sealed_bundle_registry where bundle_name in ('wa-mental-health-facilities-cms-2026q3-v19');
update atlas.sealed_bundle_registry set status='current' where bundle_name in ('wa-mental-health-facilities-cms-2026q3-v18') and status='superseded';
commit;
