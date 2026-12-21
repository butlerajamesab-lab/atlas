begin;
do $$ begin
  if (select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||coalesce(supersedes_seal,'')||'|'||coalesce(file_count,0)||'|'||coalesce(total_bytes,0)||'|'||status, ',' order by bundle_name)) from atlas.sealed_bundle_registry where lane='housing') <> '8675d1a412a8a38088c056b54b7ad22f' or (select count(*) from atlas.sealed_bundle_registry where lane='housing') <> 160
  then raise exception 'the housing rows are not the rows read before this file was written'; end if;
end $$;
create temp table _housing_untouched on commit drop as select (select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||coalesce(supersedes_seal,'')||'|'||coalesce(file_count,0)||'|'||coalesce(total_bytes,0)||'|'||status, ',' order by bundle_name)) from atlas.sealed_bundle_registry where lane='housing' and bundle_name not in ('wa-housing-2026-12-v5','wa-housing-2026-12-v4','us-housing-federal-2026-12-v4','us-housing-federal-2026-12-v3')) fp, (select count(*) from atlas.sealed_bundle_registry where lane='housing' and bundle_name not in ('wa-housing-2026-12-v5','wa-housing-2026-12-v4','us-housing-federal-2026-12-v4','us-housing-federal-2026-12-v3')) n,
  (select count(*) from atlas.sealed_bundle_registry where lane<>'housing') other_n,
  (select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||status, ',' order by lane, bundle_name)) from atlas.sealed_bundle_registry where lane<>'housing') other_fp;
update atlas.sealed_bundle_registry o set status='superseded'
  from (values ('wa-housing-2026-12-v4','298293e379823001baea1b848149652580e0b3be044fd8f6f73139bc29273387'),('us-housing-federal-2026-12-v3','936cbe43f7b4eb3f5854b87b07e94ae720c275558e942f69853fc140d6033a22')) as x(n,s)
 where o.bundle_name=x.n and o.seal_sha256=x.s and o.status='current' and o.lane='housing';
insert into atlas.sealed_bundle_registry (bundle_name,lane,jurisdiction,version_label,seal_sha256,supersedes_bundle,supersedes_seal,status,answer_key,builder,storage_project,storage_bucket,storage_prefix,file_count,total_bytes,read_back_at,read_back_note,notes)
with v(name,kind,ver,seal,sup,sup_seal,files,bytes) as (values
('wa-housing-2026-12-v5','wa','v5','547bc3f23415733fd81af7de901c1d1654bb038e0cf054f3b00e442c8e6ba8d0','wa-housing-2026-12-v4','298293e379823001baea1b848149652580e0b3be044fd8f6f73139bc29273387',31,215621205),
('us-housing-federal-2026-12-v4','ru','v4','162c7bfb62ce627c7ce55a0f5ed4e216fa3125835d4dc6d9070eef6d06b45c05','us-housing-federal-2026-12-v3','936cbe43f7b4eb3f5854b87b07e94ae720c275558e942f69853fc140d6033a22',24,265316)),
k(kind,ak,b,notes) as (values
('wa','export.key.wa-housing-2026-12 v0.6 (atlas e7eba5c), written before this build; grades 174/174','export.bundle_builder.housing 0.7.0 46f8f9dd (state profile housing_state_wa.py 8179694a, county module housing_county_wa_king.py 5a25def2)','Washington proof set with King County land and owners: the assessor''s apartment complexes, mobile home park parcels, tax accounts and sale records, by county + parcel number. Organizations among buyers and sellers are named; people are counted in this version (the names version follows, key v0.7). Every v4 item carried forward unchanged. The US roll-up v4 pins this seal.'),
('ru','export.key.us-housing-federal-slices-2026-12 v0.7 (atlas cbf8f6b), rollup block; grades 64/64','export.bundle_builder.housing_federal_rollup 0.4.0 934be350','Pins 52 member seals (the 51 v3 slices, unchanged, and wa-housing-2026-12-v5). Every number is the third roll-up''s; one gap is restated to say what is held for Washington only, for one county only and for no state.'))
select v.name,'housing',upper(left(v.name,2)),v.ver,v.seal,v.sup,v.sup_seal,'current',k.ak,k.b,'wepxlinwbjrkqdzkqpar','luminari-project-archive','files/export-format/bundles/'||v.name||'/',v.files,v.bytes,'2026-12-21T10:29:00Z'::timestamptz,'Archive thread note 2026-12-21 10:29 UTC: swept to luminari-project-archive 10:27 to 10:28 UTC; wa-housing-2026-12-v5 31 of 31 files (215,621,205 bytes) and us-housing-federal-2026-12-v4 24 of 24 files (265,316 bytes) downloaded back, sha256 equal to project files, sha256sum -c on each bucket copy''s SHA256SUMS all OK, seal read from the bucket copy equal; placement record 75 of 75 entries match (housing-lane/king-county-2026-12/placement-record.json). Housing lane recheck the same morning: storage.objects holds 31 and 24 objects with the same total bytes.',k.notes from v join k on k.kind=v.kind;
do $$ begin
  if (select count(*) from atlas.sealed_bundle_registry where lane='housing') <> 162
     or (select count(*) from atlas.sealed_bundle_registry where lane='housing' and status='current') <> 53
     or (select fp from _housing_untouched) is distinct from (select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||coalesce(supersedes_seal,'')||'|'||coalesce(file_count,0)||'|'||coalesce(total_bytes,0)||'|'||status, ',' order by bundle_name)) from atlas.sealed_bundle_registry where lane='housing' and bundle_name not in ('wa-housing-2026-12-v5','wa-housing-2026-12-v4','us-housing-federal-2026-12-v4','us-housing-federal-2026-12-v3'))
     or (select n from _housing_untouched) <> 158
     or (select other_n from _housing_untouched) <> (select count(*) from atlas.sealed_bundle_registry where lane<>'housing')
     or (select other_fp from _housing_untouched) is distinct from (select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||status, ',' order by lane, bundle_name)) from atlas.sealed_bundle_registry where lane<>'housing')
     or (select count(*) from atlas.sealed_bundle_registry o join (values
       ('wa-housing-2026-12-v5','547bc3f23415733fd81af7de901c1d1654bb038e0cf054f3b00e442c8e6ba8d0','298293e379823001baea1b848149652580e0b3be044fd8f6f73139bc29273387',31,215621205,'current'),
       ('us-housing-federal-2026-12-v4','162c7bfb62ce627c7ce55a0f5ed4e216fa3125835d4dc6d9070eef6d06b45c05','936cbe43f7b4eb3f5854b87b07e94ae720c275558e942f69853fc140d6033a22',24,265316,'current'),
       ('wa-housing-2026-12-v4','298293e379823001baea1b848149652580e0b3be044fd8f6f73139bc29273387',null,null,null,'superseded'),
       ('us-housing-federal-2026-12-v3','936cbe43f7b4eb3f5854b87b07e94ae720c275558e942f69853fc140d6033a22',null,null,null,'superseded')) as w(n,s,ss,fc,tb,st)
           on o.bundle_name=w.n and o.seal_sha256=w.s and o.status=w.st and o.lane='housing'
          and (w.st='superseded' or (o.supersedes_seal=w.ss and o.file_count=w.fc::int and o.total_bytes=w.tb::bigint))) <> 4
  then raise exception 'housing registry rows do not match the intended rows'; end if;
end $$;
select count(*) n, count(*) filter (where status='current') cur, (select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||coalesce(supersedes_seal,'')||'|'||coalesce(file_count,0)||'|'||coalesce(total_bytes,0)||'|'||status, ',' order by bundle_name)) from atlas.sealed_bundle_registry where lane='housing') fp from atlas.sealed_bundle_registry where lane='housing';
rollback;
