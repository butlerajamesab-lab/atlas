"""Registry file 18: the twelve version 2 cross-section editions (lane 'other', jurisdiction US, status current),
each naming the v1 edition it supersedes (ten of them; regulator deadlines and money and influence are first editions),
and the ten v1 rows marked superseded (rows are never deleted).
Writes 18-cross-section-editions-v2-rows.sql, dryrun-18-cross-section-editions-v2.sql (same statements, rolled back),
UNDO-18-cross-section-editions-v2-rows.sql (v2 rows withdrawn, v1 rows current again) and intended-rows-18-cross-sections-v2.json.
Usage: python3 -I make_registry_sql_18_cross_sections_v2.py '<read-back time, UTC, e.g. 2026-12-21 06:10:00+00>' '<read-back note>' [<fingerprint the dry run returned>]"""
import hashlib, json, os, sys
R = '/mnt/project-files/export-format/registry'; B = '/mnt/project-files/export-format/bundles'
key = json.load(open('/mnt/project-files/cross-sections/US_CROSS_SECTION_EDITIONS_KEY_v0.3.1.json'))
at, note = sys.argv[1], sys.argv[2]
FP = sys.argv[3] if len(sys.argv) > 3 else '__FP__'  # the dry run's fingerprint, once known
V = []
for sp, name in sorted(key['editions'].items()):
    d = f'{B}/{name}'; seal = hashlib.sha256(open(f'{d}/bundle/SHA256SUMS', 'rb').read()).hexdigest()
    files = [os.path.join(r, f) for r, _, fs in os.walk(d) for f in fs]
    man = json.load(open(f'{d}/bundle/manifest.json')); sup = key['supersedes_editions'].get(sp)
    assert man['supersedes'] == sup
    V.append((name, seal, len(files), sum(os.path.getsize(f) for f in files), man['builder']['sha256'][:8], sup['edition'] if sup else None, sup['seal'] if sup else None))
q = lambda s: 'null' if s is None else "'" + s.replace("'", "''") + "'"
vals = ',\n'.join(f"({q(n)},{q(s)},{c},{b},{q(h)},{q(pe)},{q(ps)})" for n, s, c, b, h, pe, ps in V)
names = ','.join(q(n) for n, *_ in V)
OLD = sorted((pe, ps) for *_, pe, ps in V if pe)
old_names = ','.join(q(n) for n, _ in OLD)
allnames = names + ',' + old_names
fp_expr = "md5(string_agg(bundle_name||'|'||seal_sha256||'|'||file_count||'|'||total_bytes||'|'||status||'|'||coalesce(supersedes_seal,'-'), ',' order by bundle_name))"
new_fp_rows = [f'{n}|{s}|{c}|{b}|current|{ps or "-"}' for n, s, c, b, h, pe, ps in V]
stmts = f"""do $g$ begin
 if (select count(*) from atlas.sealed_bundle_registry where bundle_name in ({names})) <> 0 then raise exception 'registry 18: v2 rows already present, nothing written'; end if;
 if (select count(*) from atlas.sealed_bundle_registry where bundle_name in ({old_names}) and status='current' and seal_sha256 in ({','.join(q(s) for _, s in OLD)})) <> {len(OLD)} then raise exception 'registry 18: the ten v1 rows are not all current with their seals'; end if;
end $g$;
insert into atlas.sealed_bundle_registry (bundle_name,lane,jurisdiction,version_label,seal_sha256,supersedes_bundle,supersedes_seal,status,answer_key,builder,storage_project,storage_bucket,storage_prefix,file_count,total_bytes,read_back_at,read_back_note,notes)
with v(name,seal,files,bytes,bsha,sup,sup_seal) as (values
{vals})
select v.name,'other','US','v2',v.seal,v.sup,v.sup_seal,'current',
 'US_CROSS_SECTION_EDITIONS_KEY v0.3.1 (atlas 3be4e5d; v0.3 323b427 written before the builder changed; v0.3.1 restates trap T04 openly after the first grading, no number changed); every item passes (301 of 301 checks)',
 'cross-sections/tools/build_cross_section_edition.py 0.2.0 '||v.bsha,'wepxlinwbjrkqdzkqpar','luminari-project-archive','files/export-format/bundles/'||v.name||'/',v.files,v.bytes,
 {q(at)}::timestamptz,{q(note)},
 'Cross-section (spine) edition, version 2: spine rows carried exactly as the 158 current slices sealed them (slice list cross-sections/slices-2026-12-21-v2.json; elder care from the 53 slices roll-up v5 pins); carry-forward against v1 in bundle/data/carry_forward.json; spine rules owned by the Prism lane.'
from v;
update atlas.sealed_bundle_registry r set status='superseded', notes=coalesce(r.notes,'')||' | superseded by '||n.bundle_name||' (registry file 18)'
 from atlas.sealed_bundle_registry n where n.supersedes_bundle=r.bundle_name and n.supersedes_seal=r.seal_sha256 and n.bundle_name like 'us-cross-section-%-2026-12-v2' and r.bundle_name like 'us-cross-section-%-2026-12-v1' and r.status='current';
"""
after = f"select count(*) filter (where status='current') cur, count(*) filter (where status='superseded') sup, count(*) n, sum(file_count) filter (where status='current') files, sum(total_bytes) filter (where status='current') bytes, {fp_expr} fp from atlas.sealed_bundle_registry where bundle_name like 'us-cross-section-%-2026-12-v_';"
# the SQL tool returns only the last statement's result, so the dry run reports through an exception, which also rolls everything back
dry = "begin;\n" + stmts + "do $g$ declare r record; begin\n " + after.rstrip(';').replace(' fp from ', ' fp into r from ') + ";\n raise exception 'DRY RUN 18 (rolled back): current=% superseded=% rows=% files=% bytes=% fp=%', r.cur, r.sup, r.n, r.files, r.bytes, r.fp;\nend $g$;\nrollback;\n"
undo = f"""begin;
update atlas.sealed_bundle_registry set status='withdrawn', notes=coalesce(notes,'')||' | withdrawn by UNDO-18' where bundle_name in ({names}) and status='current';
update atlas.sealed_bundle_registry set status='current', notes=coalesce(notes,'')||' | current again by UNDO-18' where bundle_name in ({old_names}) and status='superseded';
select bundle_name, status from atlas.sealed_bundle_registry where bundle_name in ({allnames}) order by 1;
commit;
"""
json.dump({'v2_rows': [dict(zip(('bundle_name', 'seal', 'file_count', 'total_bytes', 'builder8', 'supersedes_bundle', 'supersedes_seal'), x)) for x in V],
           'v1_rows_marked_superseded': [n for n, _ in OLD], 'read_back_at': at, 'read_back_note': note,
           'v2_files': sum(x[2] for x in V), 'v2_bytes': sum(x[3] for x in V)}, open(f'{R}/intended-rows-18-cross-sections-v2.json', 'w'), indent=1)
open(f'{R}/dryrun-18-cross-section-editions-v2.sql', 'w').write(dry)
open(f'{R}/UNDO-18-cross-section-editions-v2-rows.sql', 'w').write(undo)
open(f'{R}/18-cross-section-editions-v2-rows.sql', 'w').write("begin;\n" + stmts + "do $g$ declare f text; begin select " + fp_expr + f" into f from atlas.sealed_bundle_registry where bundle_name like 'us-cross-section-%-2026-12-v_'; if f <> '" + FP + "' then raise exception 'registry 18: rows do not match the dry run (%)', f; end if; end $g$;\n" + after + "\ncommit;\n")
print('v2 files', sum(x[2] for x in V), 'bytes', sum(x[3] for x in V), 'rows', len(V), 'v1 to supersede', len(OLD))
