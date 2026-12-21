begin;
do $$ begin
  if (select count(*) from atlas.sealed_bundle_registry where bundle_name in ('wa-mental-health-facilities-cms-2026q3-v20')) <> 0
     or (select count(*) from atlas.sealed_bundle_registry where bundle_name in ('wa-mental-health-facilities-cms-2026q3-v19') and status='current') <> 1
  then raise exception 'registry is not in the state the dry run saw (new rows already there, or a predecessor not current); nothing written'; end if;
end $$;
update atlas.sealed_bundle_registry set status='superseded' where bundle_name in ('wa-mental-health-facilities-cms-2026q3-v19') and status='current';
insert into atlas.sealed_bundle_registry (bundle_name,lane,jurisdiction,version_label,seal_sha256,supersedes_bundle,supersedes_seal,status,answer_key,builder,storage_project,storage_bucket,storage_prefix,file_count,total_bytes,read_back_at,read_back_note)
with v(name,seal,sup,sup_seal,files,bytes) as (values
('wa-mental-health-facilities-cms-2026q3-v20','779874160e9bd22978fe07e2ad47355864f2e036c7a9620769d81a98b65b138e','wa-mental-health-facilities-cms-2026q3-v19','f88d86484dc35f0bb827e50220af8c3215f8df680b6f93a68f13903949b8ef88',50,66260505))
select v.name,'mental_health',upper(left(v.name,2)),'v20',v.seal,v.sup,v.sup_seal,'current','WA_MENTAL_HEALTH_BUNDLE_KEY v0.25 (atlas 85adef3; the 9 OIG exclusion records carry the four name fields OIG prints, UPIN, birth date and address stay out, the NPI is the only join; an empty bed count prints blank on the record; everything else pinned to v19; older keys stay frozen)','export.bundle_builder.mental_health 0.20.0 f7c5ba1d','wepxlinwbjrkqdzkqpar','luminari-project-archive','files/export-format/bundles/'||v.name||'/',v.files,v.bytes,'2026-12-21 11:14:00+00'::timestamptz,'Bucket read-back by the backup thread 11:14 UTC Dec 21: 50 files, 66,260,505 bytes, 50 of 50 by size and S3 ETag, all 50 downloaded back and sha256 equal to project files; seal read from the bucket copy 77987416; sha256sum -c inside the downloaded bundle 19 of 19 OK.'
from v join atlas.sealed_bundle_registry p on p.bundle_name=v.sup and p.seal_sha256=v.sup_seal;
do $$ begin
  if (select count(*) from atlas.sealed_bundle_registry where bundle_name in ('wa-mental-health-facilities-cms-2026q3-v20')) <> 1
     or (select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||supersedes_seal||'|'||file_count||'|'||total_bytes, ',' order by bundle_name)) from atlas.sealed_bundle_registry where bundle_name in ('wa-mental-health-facilities-cms-2026q3-v20')) <> '0b363c8a7749ef33c814f6e28e812bd4'
     or (select count(*) from atlas.sealed_bundle_registry where bundle_name in ('wa-mental-health-facilities-cms-2026q3-v19') and status='superseded') <> 1
  then raise exception 'registry rows do not match the dry run'; end if;
end $$;
commit;
