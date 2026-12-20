begin;
update atlas.sealed_bundle_registry set status='superseded' where bundle_name in ('wa-mental-health-facilities-cms-2026q3-v18') and status='current';
insert into atlas.sealed_bundle_registry (bundle_name,lane,jurisdiction,version_label,seal_sha256,supersedes_bundle,supersedes_seal,status,answer_key,builder,storage_project,storage_bucket,storage_prefix,file_count,total_bytes,read_back_at,read_back_note)
with v(name,seal,sup,sup_seal,files,bytes) as (values
('wa-mental-health-facilities-cms-2026q3-v19','f88d86484dc35f0bb827e50220af8c3215f8df680b6f93a68f13903949b8ef88','wa-mental-health-facilities-cms-2026q3-v18','5c176382e1b382f8387c3ecd9b4e257d5427d92055e2c17b5174e7fe5a9f5370',49,66131833))
select v.name,'mental_health',upper(left(v.name,2)),'v19',v.seal,v.sup,v.sup_seal,'current','WA_MENTAL_HEALTH_BUNDLE_KEY v0.24 (atlas fc0c3a8; hospital-by-hospital cross-vector view and packet layout)','export.bundle_builder.mental_health 0.19.0 857f5e1c','wepxlinwbjrkqdzkqpar','luminari-project-archive','files/export-format/bundles/'||v.name||'/',v.files,v.bytes,'2026-12-20T20:04:00Z'::timestamptz,'Backup thread read-back: wa-mental-health-facilities-cms-2026q3-v19 in bucket luminari-project-archive, 49 files, 66,131,833 bytes, every file matching on size and checksum; downloaded copy passed sha256sum -c, SHA256SUMS hashed to the seal, and diff -r against the project files copy was identical.'
from v join atlas.sealed_bundle_registry p on p.bundle_name=v.sup and p.seal_sha256=v.sup_seal;
do $$ begin
  if (select count(*) from atlas.sealed_bundle_registry where bundle_name in ('wa-mental-health-facilities-cms-2026q3-v19')) <> 1
     or (select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||supersedes_seal||'|'||file_count||'|'||total_bytes, ',' order by bundle_name)) from atlas.sealed_bundle_registry where bundle_name in ('wa-mental-health-facilities-cms-2026q3-v19')) <> 'b3c7865f625c2e3d58db715307d7f671'
     or (select count(*) from atlas.sealed_bundle_registry where bundle_name in ('wa-mental-health-facilities-cms-2026q3-v18') and status='superseded') <> 1
  then raise exception 'registry rows do not match the dry run'; end if;
end $$;
commit;
