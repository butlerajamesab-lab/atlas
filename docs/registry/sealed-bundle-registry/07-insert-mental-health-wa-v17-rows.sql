begin;
update atlas.sealed_bundle_registry set status='superseded' where bundle_name in ('wa-mental-health-facilities-cms-2026q3-v16') and status='current';
insert into atlas.sealed_bundle_registry (bundle_name,lane,jurisdiction,version_label,seal_sha256,supersedes_bundle,supersedes_seal,status,answer_key,builder,storage_project,storage_bucket,storage_prefix,file_count,total_bytes,read_back_at,read_back_note)
with v(name,seal,sup,sup_seal,files,bytes) as (values
('wa-mental-health-facilities-cms-2026q3-v17','4cf59a5cbda1fccd3c87c511798ea5820620c9ff33060c62bae51d524f722f28','wa-mental-health-facilities-cms-2026q3-v16','3a91b6748337ef00516d9fdc0c9076644a6894b9336fe8dca99a333706d5ab67',46,60252787))
select v.name,'mental_health',upper(left(v.name,2)),'v17',v.seal,v.sup,v.sup_seal,'current','WA_MENTAL_HEALTH_BUNDLE_KEY v0.22 (atlas 51937d3; v0.19 to v0.21 before it; NPPES organization provider numbers as their own population)','export.bundle_builder.mental_health 0.17.0 58dae7af','wepxlinwbjrkqdzkqpar','luminari-project-archive','files/export-format/bundles/'||v.name||'/',v.files,v.bytes,'2026-12-20T12:10:35Z'::timestamptz,'Backup thread read-back: wa-mental-health-facilities-cms-2026q3-v17 in bucket luminari-project-archive, 46 files, every file matching on size and checksum; stored SHA256SUMS hashes to the seal.'
from v join atlas.sealed_bundle_registry p on p.bundle_name=v.sup and p.seal_sha256=v.sup_seal;
do $$ begin
  if (select count(*) from atlas.sealed_bundle_registry where bundle_name in ('wa-mental-health-facilities-cms-2026q3-v17')) <> 1
     or (select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||supersedes_seal||'|'||file_count||'|'||total_bytes, ',' order by bundle_name)) from atlas.sealed_bundle_registry where bundle_name in ('wa-mental-health-facilities-cms-2026q3-v17')) <> '2364555b3c195a093213d3c44e0216b7'
     or (select count(*) from atlas.sealed_bundle_registry where bundle_name in ('wa-mental-health-facilities-cms-2026q3-v16') and status='superseded') <> 1
  then raise exception 'registry rows do not match the dry run'; end if;
end $$;
commit;
