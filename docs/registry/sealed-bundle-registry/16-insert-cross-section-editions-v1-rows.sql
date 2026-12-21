begin;
do $g$ begin if (select count(*) from atlas.sealed_bundle_registry where bundle_name in ('us-cross-section-directory-2026-12-v1','us-cross-section-exclusions-2026-12-v1','us-cross-section-management-agent-2026-12-v1','us-cross-section-money-2026-12-v1','us-cross-section-ownership-2026-12-v1','us-cross-section-prescriber-2026-12-v1','us-cross-section-provider-number-2026-12-v1','us-cross-section-real-estate-2026-12-v1','us-cross-section-residential-support-2026-12-v1','us-cross-section-shared-address-2026-12-v1')) <> 0 then raise exception 'registry 16: rows already present, nothing written'; end if; end $g$;
insert into atlas.sealed_bundle_registry (bundle_name,lane,jurisdiction,version_label,seal_sha256,supersedes_bundle,supersedes_seal,status,answer_key,builder,storage_project,storage_bucket,storage_prefix,file_count,total_bytes,read_back_at,read_back_note,notes)
with v(name,seal,files,bytes,bsha) as (values
('us-cross-section-directory-2026-12-v1','39c5f5ab388140f9c4b5fa44c9ea6da1527f1c013852c5078d9341e59f2a855e',14,1776042,'4ee93ee5'),
('us-cross-section-exclusions-2026-12-v1','e7d76a941b139a51ca16402f8e83a8961cb8ae582fb0d3bed4a0f2b62e191439',14,745221,'4ee93ee5'),
('us-cross-section-management-agent-2026-12-v1','0471ca8a40407dc14d7a930afc23e6c1ec918907818dc0426888ca327174fec7',14,5468803,'4ee93ee5'),
('us-cross-section-money-2026-12-v1','e308a9b35ea93e5a4256507069039dadae640bf73cc105f57b7fc5220dec75e4',14,3397040,'4ee93ee5'),
('us-cross-section-ownership-2026-12-v1','c5ed8ad7d4299469026bc57596a3b4d6a21de6440a166b586b52ea339f472832',14,64351209,'4ee93ee5'),
('us-cross-section-prescriber-2026-12-v1','9408a7cd6d7ad3cb8080ef6b59b81f9237f4fedd9af4d8316530146db92a12ef',14,449590,'4ee93ee5'),
('us-cross-section-provider-number-2026-12-v1','e7df042f4c99bff34ef40c0f9fe1198d72d5d943b37c4e7dc18a6276fc31bc0a',14,2166832,'4ee93ee5'),
('us-cross-section-real-estate-2026-12-v1','576b3291ed771eaf218bc3fa2849c525f05ddcde38f0d46f06cced880a3e87c6',14,362343,'4ee93ee5'),
('us-cross-section-residential-support-2026-12-v1','b3c0ccc8b359846399384a1d50d7028c11008186a1f060e18ee4af487c3fcadf',14,365715,'4ee93ee5'),
('us-cross-section-shared-address-2026-12-v1','0830a70cdd87b59a1d322febe63d9b1b63f882a468019e36f6b8c7be8cf51fdf',14,1400039,'4ee93ee5'))
select v.name,'other','US','v1',v.seal,null,null,'current',
 'US_CROSS_SECTION_EDITIONS_KEY v0.2 (atlas 9a9e0bb; v0.1 c9fff09 written before the builder; v0.2 restates the -04 wording openly, no number changed); every item passes',
 'cross-sections/tools/build_cross_section_edition.py 0.1.0 '||v.bsha,'wepxlinwbjrkqdzkqpar','luminari-project-archive','files/export-format/bundles/'||v.name||'/',v.files,v.bytes,
 '2026-12-21 01:59:00+00'::timestamptz,'Bucket read-back by the backup thread at 01:59 UTC Dec 21: 10 folders, 140 files, 80,482,834 bytes, each file HEAD size + multipart-MD5 ETag against the project files copy, 0 mismatches; each bundle/SHA256SUMS hashes to its seal. Ledger: archive-readback/cross-sections-v1-readback-2026-12-21.tsv',
 'Cross-section (spine) edition: spine rows carried exactly as the 158 current slices sealed them (slice list cross-sections/slices-2026-12-21-v1.json); spine rules owned by the Prism lane.'
from v;
do $g$ begin if (select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||file_count||'|'||total_bytes||'|'||status, ',' order by bundle_name)) from atlas.sealed_bundle_registry where bundle_name in ('us-cross-section-directory-2026-12-v1','us-cross-section-exclusions-2026-12-v1','us-cross-section-management-agent-2026-12-v1','us-cross-section-money-2026-12-v1','us-cross-section-ownership-2026-12-v1','us-cross-section-prescriber-2026-12-v1','us-cross-section-provider-number-2026-12-v1','us-cross-section-real-estate-2026-12-v1','us-cross-section-residential-support-2026-12-v1','us-cross-section-shared-address-2026-12-v1')) <> 'a04c580ee0ac2ca98ca0ce73137221f1' then raise exception 'registry rows do not match the dry run'; end if; end $g$;
select count(*) filter (where status='current') cur from atlas.sealed_bundle_registry where lane='other';
commit;
