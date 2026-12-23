begin;
do $$ begin
  if (select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||coalesce(supersedes_seal,'')||'|'||coalesce(file_count,0)||'|'||coalesce(total_bytes,0)||'|'||status, ',' order by bundle_name)) from atlas.sealed_bundle_registry where lane='housing') <> '9b0df5f8a2331121f44df6864977422b' or (select count(*) from atlas.sealed_bundle_registry where lane='housing') <> 216
  then raise exception 'the housing rows are not the rows read before this file was written'; end if;
end $$;
create temp table _rest on commit drop as select (select md5(string_agg(t::text, ',' order by lane, bundle_name)) from atlas.sealed_bundle_registry t where lane='housing' is not true or bundle_name !~ '^((ca|il|ma|ny|oh|pa|tx)-housing-federal-2026-12-v[45]|us-housing-federal-2026-12-v[56])$') as h;
create temp table _new on commit drop as
select v.st||'-housing-federal-2026-12-v5' n, upper(v.st) j, 'v5' ver, v.seal, o.bundle_name sup, o.seal_sha256 sups, 'export.key.us-housing-federal-slices-2026-12 v0.10 with export.key.us-housing-city-code-2026-12 v0.7 (atlas 2322e4d), committed before this build'||'; grades '||v.g||'/'||v.g||' outside the city layer, 22/22 on it' ak, 'export.bundle_builder.housing 0.10.0 (city module housing_city_code.py)' b, 10 fc, v.tb::bigint tb, 'Adds '||v.c||' city code records at HUD addresses. A tie needs the same address and map points within 250 metres and is labeled address and map location match, not an official ID (public); address-only matches are admin only. An address without a record is not shown to be free of violations. Everything outside the city layer equals v4. Tenants, complainants and inspectors'' words are not carried.' notes
from (values
('ca','8415d6152b526039bcae136a6c402d46f6a1c21d175ee8e9d411e259e6e63cd8',25566199,'2,250',146),
('il','a1a2eb233d9d5b60cfe6c67994c35ca8c5194a80774aa7346856341b4dd5edb7',12972855,'21,021',146),
('ma','3e27ffbecb9dfc193d3123eed6e0d27f774d5d729171b1432ea9e8c5fea6d300',6655624,'56',145),
('ny','6e4b4b7226957023deabdf3940ea3683298336b8dc9448649c010499a1a7766f',30432407,'114,871',147),
('oh','a3f01b22e0799d7eeacb9cf82bb6ee1fae0d76843afab4872fbd28c71e4d1b8f',10588194,'3,569',147),
('pa','c55f32e6e5831e38d7e9d6064ea50872b0c4335eb9877b7cb0c85ac293bf01f9',11241184,'7,238',147),
('tx','5e09e63cb497722c52e614832cdc3a05daa1b616ccbb8f4263816caccb2b8e6d',12679277,'1,015',147)) v(st,seal,tb,c,g) join atlas.sealed_bundle_registry o on o.bundle_name=v.st||'-housing-federal-2026-12-v4'
union all select 'us-housing-federal-2026-12-v6','US','v6','fee50b815a6e02adc82a338db166f354f2205004c21c7920dce9bc71cdaab4bb',o.bundle_name,o.seal_sha256,'export.key.us-housing-federal-slices-2026-12 v0.10 with export.key.us-housing-city-code-2026-12 v0.7 (atlas 2322e4d), committed before this build, rollup block; grades 88/88','export.bundle_builder.housing_federal_rollup 0.6.0',24,342125,'Pins 52 member seals: seven v5 slices with city code records, 44 v4 slices and wa-housing-2026-12-v7. Counts only. City numbers stand by city and are never added up or compared.' from atlas.sealed_bundle_registry o where o.bundle_name='us-housing-federal-2026-12-v5';
update atlas.sealed_bundle_registry o set status='superseded' from _new v where o.bundle_name=v.sup and o.seal_sha256=v.sups and o.status='current' and o.lane='housing';
insert into atlas.sealed_bundle_registry (bundle_name,lane,jurisdiction,version_label,seal_sha256,supersedes_bundle,supersedes_seal,status,answer_key,builder,storage_project,storage_bucket,storage_prefix,file_count,total_bytes,read_back_at,read_back_note,notes)
select n,'housing',j,ver,seal,sup,sups,'current',ak,b,'wepxlinwbjrkqdzkqpar','luminari-project-archive','files/export-format/bundles/'||n||'/',fc,tb,'2026-12-23T05:23:00Z'::timestamptz,'Archive thread stored and downloaded again every file; all sha256 equal and seals recomputed. Housing lane rechecked names and sizes in the bucket listing.',notes from _new;
do $$ begin
  if (select md5(string_agg(concat_ws('|',bundle_name,jurisdiction,version_label,seal_sha256,supersedes_bundle,supersedes_seal,answer_key,builder,file_count,total_bytes,read_back_note,notes), E'\n' order by bundle_name)) from atlas.sealed_bundle_registry where bundle_name in (select n from _new) and status='current') is distinct from 'b6c03d2aae81afb2f5084194d7d18a7b'
     or (select count(*) from atlas.sealed_bundle_registry o join _new v on o.bundle_name=v.sup and o.seal_sha256=v.sups and o.status='superseded') <> 8
     or (select h from _rest) is distinct from (select md5(string_agg(t::text, ',' order by lane, bundle_name)) from atlas.sealed_bundle_registry t where lane='housing' is not true or bundle_name !~ '^((ca|il|ma|ny|oh|pa|tx)-housing-federal-2026-12-v[45]|us-housing-federal-2026-12-v[56])$')
     or (select count(*) from atlas.sealed_bundle_registry where lane='housing') <> 224 or (select count(*) from atlas.sealed_bundle_registry where lane='housing' and status='current') <> 53
  then raise exception 'housing registry rows do not match the intended rows'; end if;
end $$;
select count(*) n, count(*) filter (where status='current') cur, md5(string_agg(bundle_name||'|'||seal_sha256||'|'||coalesce(supersedes_seal,'')||'|'||coalesce(file_count,0)||'|'||coalesce(total_bytes,0)||'|'||status, ',' order by bundle_name)) fp from atlas.sealed_bundle_registry where lane='housing';
rollback;
