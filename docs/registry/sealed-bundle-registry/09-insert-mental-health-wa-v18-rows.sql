begin;
update atlas.sealed_bundle_registry set status='superseded' where bundle_name in ('wa-mental-health-facilities-cms-2026q3-v17') and status='current';
insert into atlas.sealed_bundle_registry (bundle_name,lane,jurisdiction,version_label,seal_sha256,supersedes_bundle,supersedes_seal,status,answer_key,builder,storage_project,storage_bucket,storage_prefix,file_count,total_bytes,read_back_at,read_back_note)
with v(name,seal,sup,sup_seal,files,bytes) as (values
('wa-mental-health-facilities-cms-2026q3-v18','5c176382e1b382f8387c3ecd9b4e257d5427d92055e2c17b5174e7fe5a9f5370','wa-mental-health-facilities-cms-2026q3-v17','4cf59a5cbda1fccd3c87c511798ea5820620c9ff33060c62bae51d524f722f28',47,65975245))
select v.name,'mental_health',upper(left(v.name,2)),'v18',v.seal,v.sup,v.sup_seal,'current','WA_MENTAL_HEALTH_BUNDLE_KEY v0.23 (atlas 106f9ec; DSHS residential settings with behavior support contracts as their own population)','export.bundle_builder.mental_health 0.18.0 d90123fb','wepxlinwbjrkqdzkqpar','luminari-project-archive','files/export-format/bundles/'||v.name||'/',v.files,v.bytes,'2026-12-20T15:33:53Z'::timestamptz,'Backup thread read-back: wa-mental-health-facilities-cms-2026q3-v18 in bucket luminari-project-archive, 47 files, 65,975,245 bytes, every file matching on size and checksum; bundle/ unchanged from the first read-back at 15:00 UTC, whose stored SHA256SUMS hashed to the seal.'
from v join atlas.sealed_bundle_registry p on p.bundle_name=v.sup and p.seal_sha256=v.sup_seal;
do $$ begin
  if (select count(*) from atlas.sealed_bundle_registry where bundle_name in ('wa-mental-health-facilities-cms-2026q3-v18')) <> 1
     or (select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||supersedes_seal||'|'||file_count||'|'||total_bytes, ',' order by bundle_name)) from atlas.sealed_bundle_registry where bundle_name in ('wa-mental-health-facilities-cms-2026q3-v18')) <> 'b1442dc277cafcfc7ebe717dd4846855'
     or (select count(*) from atlas.sealed_bundle_registry where bundle_name in ('wa-mental-health-facilities-cms-2026q3-v17') and status='superseded') <> 1
  then raise exception 'registry rows do not match the dry run'; end if;
end $$;
commit;
