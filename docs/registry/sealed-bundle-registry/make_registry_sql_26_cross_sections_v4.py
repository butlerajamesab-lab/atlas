"""Registry file 26: the twelve version 4 cross-section editions (cut from the slices the Explorer reads) (lane 'other', jurisdiction US, status current),
each naming the v3 edition it supersedes,
and the twelve v3 rows marked superseded (rows are never deleted).
Writes 26-cross-section-editions-v4-rows.sql, dryrun-26-cross-section-editions-v4.sql (same statements, rolled back),
UNDO-26-cross-section-editions-v4-rows.sql (v4 rows withdrawn, v3 rows current again) and intended-rows-26-cross-sections-v4.json.
Usage: python3 -I make_registry_sql_26_cross_sections_v4.py '<read-back time, UTC, e.g. 2026-12-21 06:10:00+00>' '<read-back note>' [<fingerprint the dry run returned>]"""
import hashlib, json, os, sys
R = '/mnt/project-files/export-format/registry'; B = '/mnt/project-files/export-format/bundles'
key = json.load(open('/mnt/project-files/cross-sections/US_CROSS_SECTION_EDITIONS_KEY_v0.5.json'))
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
 if (select count(*) from atlas.sealed_bundle_registry where bundle_name in ({names})) <> 0 then raise exception 'registry 26: v4 rows already present, nothing written'; end if;
 if (select count(*) from atlas.sealed_bundle_registry where bundle_name in ({old_names}) and status='current' and seal_sha256 in ({','.join(q(s) for _, s in OLD)})) <> {len(OLD)} then raise exception 'registry 26: the twelve v3 rows are not all current with their seals'; end if;
end $g$;
insert into atlas.sealed_bundle_registry (bundle_name,lane,jurisdiction,version_label,seal_sha256,supersedes_bundle,supersedes_seal,status,answer_key,builder,storage_project,storage_bucket,storage_prefix,file_count,total_bytes,read_back_at,read_back_note,notes)
with v(name,seal,files,bytes,bsha,sup,sup_seal) as (values
{vals})
select v.name,'other','US','v4',v.seal,v.sup,v.sup_seal,'current',
 'US_CROSS_SECTION_EDITIONS_KEY v0.5 (atlas 1060383, written and committed before the builder changed; builder commit ccfb1a5); every item passes (469 of 469 checks)',
 'cross-sections/tools/build_cross_section_edition.py 0.4.0 '||v.bsha,'wepxlinwbjrkqdzkqpar','luminari-project-archive','files/export-format/bundles/'||v.name||'/',v.files,v.bytes,
 {q(at)}::timestamptz,{q(note)},
 'Cross-section (spine) edition, version 4: cut from the slices the Explorer reads (prism main 98552aa: elder care roll-up v7 with WA v28, mental health v10 with WA v20) and housing v3 with WA v5 (slice list cross-sections/slices-2026-12-21-v4.json, 158 slices). Against version 3: 992 ownership rows and 344 exclusion rows re-issued by their slices with a name filled in, 56 admin shared-address rows new, every other row identical; no row dropped, no row''s visibility changed (bundle/data/carry_forward.json). Spine rules owned by the Prism lane.'
from v;
update atlas.sealed_bundle_registry r set status='superseded', notes=coalesce(r.notes,'')||' | superseded by '||n.bundle_name||' (registry file 26)'
 from atlas.sealed_bundle_registry n where n.supersedes_bundle=r.bundle_name and n.supersedes_seal=r.seal_sha256 and n.bundle_name like 'us-cross-section-%-2026-12-v4' and r.bundle_name like 'us-cross-section-%-2026-12-v3' and r.status='current';
"""
after = f"select count(*) filter (where status='current') cur, count(*) filter (where status='superseded') sup, count(*) n, sum(file_count) filter (where status='current') files, sum(total_bytes) filter (where status='current') bytes, {fp_expr} fp from atlas.sealed_bundle_registry where bundle_name like 'us-cross-section-%-2026-12-v_';"
# the SQL tool returns only the last statement's result, so the dry run reports through an exception, which also rolls everything back
dry = "begin;\n" + stmts + "do $g$ declare r record; begin\n " + after.rstrip(';').replace(' fp from ', ' fp into r from ') + ";\n raise exception 'DRY RUN 26 (rolled back): current=% superseded=% rows=% files=% bytes=% fp=%', r.cur, r.sup, r.n, r.files, r.bytes, r.fp;\nend $g$;\nrollback;\n"
undo = f"""begin;
update atlas.sealed_bundle_registry set status='withdrawn', notes=coalesce(notes,'')||' | withdrawn by UNDO-26' where bundle_name in ({names}) and status='current';
update atlas.sealed_bundle_registry set status='current', notes=coalesce(notes,'')||' | current again by UNDO-26' where bundle_name in ({old_names}) and status='superseded';
select bundle_name, status from atlas.sealed_bundle_registry where bundle_name in ({allnames}) order by 1;
commit;
"""
json.dump({'v4_rows': [dict(zip(('bundle_name', 'seal', 'file_count', 'total_bytes', 'builder8', 'supersedes_bundle', 'supersedes_seal'), x)) for x in V],
           'v3_rows_marked_superseded': [n for n, _ in OLD], 'read_back_at': at, 'read_back_note': note,
           'v4_files': sum(x[2] for x in V), 'v4_bytes': sum(x[3] for x in V)}, open(f'{R}/intended-rows-26-cross-sections-v4.json', 'w'), indent=1)
open(f'{R}/dryrun-26-cross-section-editions-v4.sql', 'w').write(dry)
open(f'{R}/UNDO-26-cross-section-editions-v4-rows.sql', 'w').write(undo)
open(f'{R}/26-cross-section-editions-v4-rows.sql', 'w').write("begin;\n" + stmts + "do $g$ declare f text; begin select " + fp_expr + f" into f from atlas.sealed_bundle_registry where bundle_name like 'us-cross-section-%-2026-12-v_'; if f <> '" + FP + "' then raise exception 'registry 26: rows do not match the dry run (%)', f; end if; end $g$;\n" + after + "\ncommit;\n")
print('v4 files', sum(x[2] for x in V), 'bytes', sum(x[3] for x in V), 'rows', len(V), 'v3 to supersede', len(OLD))
