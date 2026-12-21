"""Registry file 16: the ten cross-section editions (lane 'other', jurisdiction US, status current, no supersedes).
Writes 16-insert-cross-section-editions-v1-rows.sql, dryrun-16-cross-section-editions-v1.sql, UNDO-16-cross-section-editions-v1-rows.sql.
Undo marks the ten rows withdrawn (registry rows are never deleted). Usage: python3 -I make_registry_sql_16_cross_sections.py"""
import hashlib, json, os
R = '/mnt/project-files/export-format/registry'; B = '/mnt/project-files/export-format/bundles'
key = json.load(open('/mnt/project-files/cross-sections/US_CROSS_SECTION_EDITIONS_KEY_v0.2.json'))
V = []
for sp, name in sorted(key['editions'].items()):
    d = f'{B}/{name}'; seal = hashlib.sha256(open(f'{d}/bundle/SHA256SUMS', 'rb').read()).hexdigest()
    files = [os.path.join(r, f) for r, _, fs in os.walk(d) for f in fs]
    man = json.load(open(f'{d}/bundle/manifest.json'))
    V.append((name, seal, len(files), sum(os.path.getsize(f) for f in files), man['builder']['sha256'][:8]))
q = lambda s: "'" + s.replace("'", "''") + "'"
vals = ',\n'.join(f"({q(n)},{q(s)},{c},{b},{q(h)})" for n, s, c, b, h in V)
names = ','.join(q(n) for n, *_ in V)
fp_expr = "md5(string_agg(bundle_name||'|'||seal_sha256||'|'||file_count||'|'||total_bytes||'|'||status, ',' order by bundle_name))"
fp = hashlib.md5(','.join(f'{n}|{s}|{c}|{b}|current' for n, s, c, b, h in sorted(V)).encode()).hexdigest()
note = ("Bucket read-back by the backup thread at 01:59 UTC Dec 21: 10 folders, 140 files, 80,482,834 bytes, each file HEAD size + "
        "multipart-MD5 ETag against the project files copy, 0 mismatches; each bundle/SHA256SUMS hashes to its seal. "
        "Ledger: archive-readback/cross-sections-v1-readback-2026-12-21.tsv")
insert = f"""begin;
do $g$ begin if (select count(*) from atlas.sealed_bundle_registry where bundle_name in ({names})) <> 0 then raise exception 'registry 16: rows already present, nothing written'; end if; end $g$;
insert into atlas.sealed_bundle_registry (bundle_name,lane,jurisdiction,version_label,seal_sha256,supersedes_bundle,supersedes_seal,status,answer_key,builder,storage_project,storage_bucket,storage_prefix,file_count,total_bytes,read_back_at,read_back_note,notes)
with v(name,seal,files,bytes,bsha) as (values
{vals})
select v.name,'other','US','v1',v.seal,null,null,'current',
 'US_CROSS_SECTION_EDITIONS_KEY v0.2 (atlas 9a9e0bb; v0.1 c9fff09 written before the builder; v0.2 restates the -04 wording openly, no number changed); every item passes',
 'cross-sections/tools/build_cross_section_edition.py 0.1.0 '||v.bsha,'wepxlinwbjrkqdzkqpar','luminari-project-archive','files/export-format/bundles/'||v.name||'/',v.files,v.bytes,
 '2026-12-21 01:59:00+00'::timestamptz,{q(note)},
 'Cross-section (spine) edition: spine rows carried exactly as the 158 current slices sealed them (slice list cross-sections/slices-2026-12-21-v1.json); spine rules owned by the Prism lane.'
from v;
do $g$ begin if (select {fp_expr} from atlas.sealed_bundle_registry where bundle_name in ({names})) <> '{fp}' then raise exception 'registry rows do not match the dry run'; end if; end $g$;
select count(*) filter (where status='current') cur from atlas.sealed_bundle_registry where lane='other';
commit;
"""
dry = f"""select count(*) present from atlas.sealed_bundle_registry where bundle_name in ({names});
select count(*) seal_taken from atlas.sealed_bundle_registry where seal_sha256 in ({','.join(q(s) for _, s, *_ in V)});
select lane, status, count(*) from atlas.sealed_bundle_registry group by 1,2 order by 1,2;
"""
undo = f"""begin;
update atlas.sealed_bundle_registry set status='withdrawn', notes=coalesce(notes,'')||' | withdrawn by UNDO-16' where bundle_name in ({names}) and status='current';
select bundle_name, status from atlas.sealed_bundle_registry where bundle_name in ({names}) order by 1;
commit;
"""
open(f'{R}/16-insert-cross-section-editions-v1-rows.sql', 'w').write(insert)
open(f'{R}/dryrun-16-cross-section-editions-v1.sql', 'w').write(dry)
open(f'{R}/UNDO-16-cross-section-editions-v1-rows.sql', 'w').write(undo)
json.dump([dict(zip(('bundle_name', 'seal', 'file_count', 'total_bytes', 'builder8'), x)) for x in V], open(f'{R}/intended-rows-16-cross-sections.json', 'w'), indent=1)
print('fingerprint', fp, sum(x[3] for x in V), sum(x[2] for x in V))
