begin;
do $$ begin
  if (select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||coalesce(supersedes_seal,'')||'|'||coalesce(file_count,0)||'|'||coalesce(total_bytes,0)||'|'||status, ',' order by bundle_name)) from atlas.sealed_bundle_registry where lane='housing') <> '9fbbbfda0bfff5e9e167eb9e332ee71c' or (select count(*) from atlas.sealed_bundle_registry where lane='housing') <> 213
  then raise exception 'the housing rows are not the rows read before this file was written'; end if;
end $$;
create temp table _housing_untouched on commit drop as select (select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||coalesce(supersedes_seal,'')||'|'||coalesce(file_count,0)||'|'||coalesce(total_bytes,0)||'|'||status, ',' order by bundle_name)) from atlas.sealed_bundle_registry where lane='housing' and bundle_name not in ('wa-housing-2026-12-v7','wa-housing-2026-12-v6','wa-housing-2026-12-v6','wa-housing-2026-12-v5','us-housing-federal-2026-12-v5','us-housing-federal-2026-12-v4')) fp, (select count(*) from atlas.sealed_bundle_registry where lane='housing' and bundle_name not in ('wa-housing-2026-12-v7','wa-housing-2026-12-v6','wa-housing-2026-12-v6','wa-housing-2026-12-v5','us-housing-federal-2026-12-v5','us-housing-federal-2026-12-v4')) n,
  (select count(*) from atlas.sealed_bundle_registry where lane<>'housing') other_n,
  (select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||status, ',' order by lane, bundle_name)) from atlas.sealed_bundle_registry where lane<>'housing') other_fp;
update atlas.sealed_bundle_registry o set status='superseded'
  from (values ('wa-housing-2026-12-v5','547bc3f23415733fd81af7de901c1d1654bb038e0cf054f3b00e442c8e6ba8d0'),('us-housing-federal-2026-12-v4','162c7bfb62ce627c7ce55a0f5ed4e216fa3125835d4dc6d9070eef6d06b45c05')) as x(n,s)
 where o.bundle_name=x.n and o.seal_sha256=x.s and o.status='current' and o.lane='housing';
insert into atlas.sealed_bundle_registry (bundle_name,lane,jurisdiction,version_label,seal_sha256,supersedes_bundle,supersedes_seal,status,answer_key,builder,storage_project,storage_bucket,storage_prefix,file_count,total_bytes,read_back_at,read_back_note,notes)
with v(name,kind,st,ver,seal,sup,sup_seal,files,bytes) as (values
('wa-housing-2026-12-v7','wa','current','v7','a704789081346b3e9a14275d5c17126a9a38a9c496cc8b0f518efa5b9cd60a9e','wa-housing-2026-12-v6','a79a0cf7e2144237f719d7d766a6d4ad0e54524dabb272fe1d9a1ac3ed9e3693',32,293446205),
('wa-housing-2026-12-v6','w6','superseded','v6','a79a0cf7e2144237f719d7d766a6d4ad0e54524dabb272fe1d9a1ac3ed9e3693','wa-housing-2026-12-v5','547bc3f23415733fd81af7de901c1d1654bb038e0cf054f3b00e442c8e6ba8d0',31,293008049),
('us-housing-federal-2026-12-v5','ru','current','v5','7225a1d7570f0b859862661622bfe4ee28ed31e4e26570a45facbad144821d5d','us-housing-federal-2026-12-v4','162c7bfb62ce627c7ce55a0f5ed4e216fa3125835d4dc6d9070eef6d06b45c05',24,371715)),
k(kind,ak,b,notes) as (values
('wa','export.key.wa-housing-2026-12 v0.9 (atlas 141bf03), committed before this build; grades 208/208','export.bundle_builder.housing 0.9.0 51fdb5cc (state profile housing_state_wa.py 8d6ec0d9, county module housing_county_wa_king.py 5f1ff94e, names module housing_names.py)','Washington proof set, the people the records name (Alexander, 2026-12-21): deed parties, tax account attention lines and Seattle registered contacts for King County and Seattle; individuals HUD lists beside an owner or agent; individuals HUD excluded, by SAM Number; first-listed defendants in United States Fair Housing Act cases (admin edition). Tenants, residents, complainants, applicants and reporters are never named. No party is called a person on the rule alone. Corrects v6: HUD participant ID 0 means HUD lists none, and is no longer counted as a management agent (3 properties). The US roll-up v5 pins this seal.'),
('w6','export.key.wa-housing-2026-12 v0.8, frozen before that build (atlas main 95a4ba2); grades 205/205','export.bundle_builder.housing 0.8.1','First Washington edition with the people the records name. Placed and read back on 2026-12-21, never listed as current. It counts HUD participant ID 0 as a management agent of 3 properties; v7 corrects that.'),
('ru','export.key.us-housing-federal-slices-2026-12 v0.9 (atlas 141bf03), rollup block; grades 80/80','export.bundle_builder.housing_federal_rollup 0.5.0 4ca0dbb3','Pins 52 member seals (the 51 v4 slices and wa-housing-2026-12-v7). Carries counts only and names no one: sums of the members'' listed individuals and excluded individuals, checked against the national file. Every earlier total is the fourth roll-up''s.'))
select v.name,'housing',upper(left(v.name,2)),v.ver,v.seal,v.sup,v.sup_seal,v.st,k.ak,k.b,'wepxlinwbjrkqdzkqpar','luminari-project-archive','files/export-format/bundles/'||v.name||'/',v.files,v.bytes,'2026-12-22T18:12:00Z'::timestamptz,'Archive thread stored and downloaded again every file on 2026-12-22 (Washington v6 on 2026-12-21); all sha256 equal and seals recomputed. Housing lane rechecked names and sizes in storage.objects.',k.notes from v join k on k.kind=v.kind;
do $$ begin
  if (select count(*) from atlas.sealed_bundle_registry where lane='housing') <> 216
     or (select count(*) from atlas.sealed_bundle_registry where lane='housing' and status='current') <> 53
     or (select fp from _housing_untouched) is distinct from (select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||coalesce(supersedes_seal,'')||'|'||coalesce(file_count,0)||'|'||coalesce(total_bytes,0)||'|'||status, ',' order by bundle_name)) from atlas.sealed_bundle_registry where lane='housing' and bundle_name not in ('wa-housing-2026-12-v7','wa-housing-2026-12-v6','wa-housing-2026-12-v6','wa-housing-2026-12-v5','us-housing-federal-2026-12-v5','us-housing-federal-2026-12-v4'))
     or (select n from _housing_untouched) <> 211
     or (select other_n from _housing_untouched) <> (select count(*) from atlas.sealed_bundle_registry where lane<>'housing')
     or (select other_fp from _housing_untouched) is distinct from (select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||status, ',' order by lane, bundle_name)) from atlas.sealed_bundle_registry where lane<>'housing')
     or (select count(*) from atlas.sealed_bundle_registry o join (values
       ('wa-housing-2026-12-v7','a704789081346b3e9a14275d5c17126a9a38a9c496cc8b0f518efa5b9cd60a9e','a79a0cf7e2144237f719d7d766a6d4ad0e54524dabb272fe1d9a1ac3ed9e3693',32,293446205,'current'),
       ('wa-housing-2026-12-v6','a79a0cf7e2144237f719d7d766a6d4ad0e54524dabb272fe1d9a1ac3ed9e3693','547bc3f23415733fd81af7de901c1d1654bb038e0cf054f3b00e442c8e6ba8d0',31,293008049,'superseded'),
       ('us-housing-federal-2026-12-v5','7225a1d7570f0b859862661622bfe4ee28ed31e4e26570a45facbad144821d5d','162c7bfb62ce627c7ce55a0f5ed4e216fa3125835d4dc6d9070eef6d06b45c05',24,371715,'current'),
       ('wa-housing-2026-12-v5','547bc3f23415733fd81af7de901c1d1654bb038e0cf054f3b00e442c8e6ba8d0',null,null,null,'superseded'),
       ('us-housing-federal-2026-12-v4','162c7bfb62ce627c7ce55a0f5ed4e216fa3125835d4dc6d9070eef6d06b45c05',null,null,null,'superseded')) as w(n,s,ss,fc,tb,st)
           on o.bundle_name=w.n and o.seal_sha256=w.s and o.status=w.st and o.lane='housing'
          and (w.ss is null or (o.supersedes_seal=w.ss and o.file_count=w.fc::int and o.total_bytes=w.tb::bigint))) <> 5
  then raise exception 'housing registry rows do not match the intended rows'; end if;
end $$;
select count(*) n, count(*) filter (where status='current') cur, (select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||coalesce(supersedes_seal,'')||'|'||coalesce(file_count,0)||'|'||coalesce(total_bytes,0)||'|'||status, ',' order by bundle_name)) from atlas.sealed_bundle_registry where lane='housing') fp from atlas.sealed_bundle_registry where lane='housing';
rollback;
