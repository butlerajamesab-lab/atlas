with v(name,seal,sup,sup_seal,files,bytes) as (values
('wa-mental-health-facilities-cms-2026q3-v17','4cf59a5cbda1fccd3c87c511798ea5820620c9ff33060c62bae51d524f722f28','wa-mental-health-facilities-cms-2026q3-v16','3a91b6748337ef00516d9fdc0c9076644a6894b9336fe8dca99a333706d5ab67',46,60252787))
select count(*) n, count(p.bundle_name) matched_prev, count(*) filter (where p.status='current') prev_current,
 (select count(*) from atlas.sealed_bundle_registry r where r.bundle_name in (select name from v)) already_there,
 md5(string_agg(v.name||'|'||v.seal||'|'||v.sup_seal||'|'||v.files||'|'||v.bytes, ',' order by v.name)) fp
from v left join atlas.sealed_bundle_registry p on p.bundle_name=v.sup and p.seal_sha256=v.sup_seal;