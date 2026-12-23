begin;
do $$ begin
  if (select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||coalesce(supersedes_seal,'')||'|'||coalesce(file_count,0)||'|'||coalesce(total_bytes,0)||'|'||status, ',' order by bundle_name)) from atlas.sealed_bundle_registry where lane='housing') <> 'e32311013aa1bbae79ac1991dade3ce3' or (select count(*) from atlas.sealed_bundle_registry where lane='housing') <> 224
  then raise exception 'the housing rows are not the rows read before this file was written'; end if;
end $$;
create temp table _rest on commit drop as select (select md5(string_agg(t::text, ',' order by lane, bundle_name)) from atlas.sealed_bundle_registry t where lane='housing' is not true or bundle_name !~ '^((oh|pa)-housing-federal-2026-12-v[56]|(mi|in|ky|mo)-housing-federal-2026-12-v[45]|us-housing-federal-2026-12-v[67])$') as h;
create temp table _new on commit drop as
select v.st||'-housing-federal-2026-12-v'||v.n n, upper(v.st) j, 'v'||v.n ver, v.seal, o.bundle_name sup, o.seal_sha256 sups, 'export.key.us-housing-federal-slices-2026-12 v0.11 with export.key.us-housing-city-code-2026-12 v0.8 (atlas 6f713c8), committed before this build'||'; grades '||v.g||'/'||v.g||' outside the city layer, 23/23 on it' ak, 'export.bundle_builder.housing 0.11.0 (city module housing_city_code.py)' b, 10 fc, v.tb::bigint tb, 'Holds '||v.c||' city code records at HUD addresses. A tie needs the same address and map points within 250 metres and is labeled address and map location match, not an official ID (public); address-only matches are admin only. An address without a record is not shown to be free of violations. Everything outside the city layer equals v4. Tenants, complainants and inspectors'' words are not carried.' notes
from (values
('in',5,'6f68d22643af15c16794c9ac4d76927f23f2f80d816e533bc6c671b935109f8d',4611448,'434',147),
('ky',5,'64249275d9050106f27dc4c6b3a00699f81f086d3cea676dad2e130eb6cd328a',3761153,'66',147),
('mi',5,'d0c5090a22a25b9217cfa5db570ab71a35ea823faa05eca8d1d44bf680cb268d',7169807,'1,424',147),
('mo',5,'2a8e72537092d932de52d8351d5da1dfc5271983a46a8a8072ad92114e56073e',5048794,'65',147),
('oh',6,'ab29fbcc67069d3608b867f57560101340f666c7caffb94194efd9d5d73d2b94',11485152,'5,680',147),
('pa',6,'6eb8c3c826deb4f5151c0268aab2b9260e79420cbb2240e7f59a74e1c1928ae5',11725797,'8,120',147)) v(st,n,seal,tb,c,g) join atlas.sealed_bundle_registry o on o.bundle_name=v.st||'-housing-federal-2026-12-v'||(v.n-1)
union all select 'us-housing-federal-2026-12-v7','US','v7','70f633e3bd057393a4d13e866c5c4de3fdac7e14bb1a5e6147096d90b7f13b41',o.bundle_name,o.seal_sha256,'export.key.us-housing-federal-slices-2026-12 v0.11 with export.key.us-housing-city-code-2026-12 v0.8 (atlas 6f713c8), committed before this build, rollup block; grades 91/91','export.bundle_builder.housing_federal_rollup 0.7.0',24,361626,'Pins 52 member seals: eleven slices with city code records (two v6, nine v5), 40 v4 slices and wa-housing-2026-12-v7. Counts only. City numbers stand by city and are never added up or compared.' from atlas.sealed_bundle_registry o where o.bundle_name='us-housing-federal-2026-12-v6';
update atlas.sealed_bundle_registry o set status='superseded' from _new v where o.bundle_name=v.sup and o.seal_sha256=v.sups and o.status='current' and o.lane='housing';
insert into atlas.sealed_bundle_registry (bundle_name,lane,jurisdiction,version_label,seal_sha256,supersedes_bundle,supersedes_seal,status,answer_key,builder,storage_project,storage_bucket,storage_prefix,file_count,total_bytes,read_back_at,read_back_note,notes)
select n,'housing',j,ver,seal,sup,sups,'current',ak,b,'wepxlinwbjrkqdzkqpar','luminari-project-archive','files/export-format/bundles/'||n||'/',fc,tb,'2026-12-23T06:30:02Z'::timestamptz,'Archive thread stored and downloaded again every file; all sha256 equal and seals recomputed. Housing lane rechecked names and sizes in the bucket listing.',notes from _new;
do $$ begin
  if (select md5(string_agg(concat_ws('|',bundle_name,jurisdiction,version_label,seal_sha256,supersedes_bundle,supersedes_seal,answer_key,builder,file_count,total_bytes,read_back_note,notes), E'\n' order by bundle_name)) from atlas.sealed_bundle_registry where bundle_name in (select n from _new) and status='current') is distinct from 'edfcfbdd1aeb908e542ce8cb136af536'
     or (select count(*) from atlas.sealed_bundle_registry o join _new v on o.bundle_name=v.sup and o.seal_sha256=v.sups and o.status='superseded') <> 7
     or (select h from _rest) is distinct from (select md5(string_agg(t::text, ',' order by lane, bundle_name)) from atlas.sealed_bundle_registry t where lane='housing' is not true or bundle_name !~ '^((oh|pa)-housing-federal-2026-12-v[56]|(mi|in|ky|mo)-housing-federal-2026-12-v[45]|us-housing-federal-2026-12-v[67])$')
     or (select count(*) from atlas.sealed_bundle_registry where lane='housing') <> 231 or (select count(*) from atlas.sealed_bundle_registry where lane='housing' and status='current') <> 53
  then raise exception 'housing registry rows do not match the intended rows'; end if;
end $$;
select count(*) n, count(*) filter (where status='current') cur, md5(string_agg(bundle_name||'|'||seal_sha256||'|'||coalesce(supersedes_seal,'')||'|'||coalesce(file_count,0)||'|'||coalesce(total_bytes,0)||'|'||status, ',' order by bundle_name)) fp from atlas.sealed_bundle_registry where lane='housing';
rollback;
