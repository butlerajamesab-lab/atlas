with v(name,seal,sup,sup_seal,files,bytes) as (values
('wa-mental-health-facilities-cms-2026q3-v19','f88d86484dc35f0bb827e50220af8c3215f8df680b6f93a68f13903949b8ef88','wa-mental-health-facilities-cms-2026q3-v18','5c176382e1b382f8387c3ecd9b4e257d5427d92055e2c17b5174e7fe5a9f5370',49,66131833))
select count(*) n, count(p.bundle_name) matched_prev, count(*) filter (where p.status='current') prev_current,
 (select count(*) from atlas.sealed_bundle_registry r where r.bundle_name in (select name from v)) already_there,
 md5(string_agg(v.name||'|'||v.seal||'|'||v.sup_seal||'|'||v.files||'|'||v.bytes, ',' order by v.name)) fp
from v left join atlas.sealed_bundle_registry p on p.bundle_name=v.sup and p.seal_sha256=v.sup_seal;