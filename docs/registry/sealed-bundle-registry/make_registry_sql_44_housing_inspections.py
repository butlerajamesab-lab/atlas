#!/usr/bin/env python3
"""Registry file 44: the 52 housing packets with HUD's inspection file of December 1, 2026 (Washington v8, 40 slices v5, nine v6, two v7) and the eighth housing roll-up.
Writes intended rows, dry run, live file and undo. The SQL raises (and rolls back) unless the housing rows before it are the rows read just before, each new row's superseded bundle and seal
are the ones current until now, the 53 new rows equal the intended words, and every other row of the table is unchanged. The live file also pins the dry run's fingerprint.
Usage: python3 -I make_registry_sql_44_housing_inspections.py <placement-record.json> <packets-results.json> <roll-up seal> <roll-up grade n/n> <read_back_at> <git commit> <out_dir> [<fingerprint from the dry run>]"""
import collections, hashlib, json, os, sys
PR, SR, RSEAL, RG, AT, COMMIT, OUT = sys.argv[1:8]; FP = sys.argv[8] if len(sys.argv) > 8 else None
BEFORE = {'rows': 231, 'current': 53, 'fingerprint': 'fc4402fd0d4dd8d69d1e42c697f766b1'}; AFTER = 284
files = collections.defaultdict(lambda: [0, 0])
for f in json.load(open(PR))['files']:
    d = f['path'].split('export-format/bundles/')[1].split('/')[0]; files[d][0] += 1; files[d][1] += f['bytes']
S = json.load(open(SR))['packets']; assert len(S) == 52 and len(files) == 53, (len(S), len(files))
q = lambda s: "'" + str(s).replace("'", "''") + "'"
KEY = f'export.key.us-housing-inspection-history-2026-12 v0.2 (atlas {COMMIT}), committed before this build; grades 16/16'
RKEY = f'export.key.us-housing-federal-slices-2026-12 v0.13, rollup block (atlas {COMMIT}); grades {RG}'
B, RB = 'export.bundle_builder.housing 0.12.0 (module housing_inspection_history.py)', 'export.bundle_builder.housing_federal_rollup 0.8.0'
NOTE = 'Archive thread stored and downloaded again every file; all sha256 equal and seals recomputed. Housing lane rechecked names and sizes in the bucket listing.'
TAIL = (" multifamily properties on HUD's file of December 1, 2026, up to three inspections each, HUD's published score with its date and letters. Whether HUD referred any is not in the file. A score with no letter does not say "
        'whether hazards were found. Everything outside this layer equals the version before. Never used to rank.')
RNOTE = "Pins 52 member seals, each with HUD's December 1, 2026 inspection file. Counts only, members in alphabetical order. U01 to U15 equal the seventh roll-up."
rows = [{'name': s['folder'], 'jurisdiction': s['jurisdiction'], 'n': int(s['folder'].rsplit('-v', 1)[1]), 'seal': s['seal'], 'supersedes': s['supersedes'].split(' (')[0], 'supersedes_seal': s['supersedes'].split('seal ')[1].rstrip(')'),
         'answer_key': KEY, 'builder': B, 'p': f"{s['properties']:,}", 'notes': f"Holds {s['properties']:,}" + TAIL} for s in S]
rows.append({'name': 'us-housing-federal-2026-12-v8', 'jurisdiction': 'US', 'n': 8, 'seal': RSEAL, 'supersedes': 'us-housing-federal-2026-12-v7', 'supersedes_seal': '70f633e3bd057393a4d13e866c5c4de3fdac7e14bb1a5e6147096d90b7f13b41',
             'answer_key': RKEY, 'builder': RB, 'p': '', 'notes': RNOTE})
for r in rows:
    r['files'], r['bytes'] = files[r['name']]; assert r['supersedes'] == r['name'].rsplit('-v', 1)[0] + f"-v{r['n'] - 1}"
T, H = 'atlas.sealed_bundle_registry', "lane='housing'"
fpx = "md5(string_agg(bundle_name||'|'||seal_sha256||'|'||coalesce(supersedes_seal,'')||'|'||coalesce(file_count,0)||'|'||coalesce(total_bytes,0)||'|'||status, ',' order by bundle_name))"
WORDS = hashlib.md5('\n'.join('|'.join([r['name'], r['jurisdiction'], f"v{r['n']}", r['seal'], r['supersedes'], r['supersedes_seal'], r['answer_key'], r['builder'], str(r['files']), str(r['bytes']), NOTE, r['notes']])
                              for r in sorted(rows, key=lambda r: r['name'])).encode()).hexdigest()
rest = f"(select md5(string_agg(t::text, ',' order by lane, bundle_name)) from {T} t where ({H}) is not true or bundle_name not in (select n from _new union select sup from _new))"
guard = lambda fp, k: f"""do $$ begin
  if (select {fpx} from {T} where {H}) <> '{fp}' or (select count(*) from {T} where {H}) <> {k}
  then raise exception 'the housing rows are not the rows read before this file was written'; end if;
end $$;
"""
vals = ',\n'.join(f"({q(r['jurisdiction'])},{r['n']},{q(r['seal'])},{r['files']},{r['bytes']},{q(r['p'])})" for r in rows)
name = "case v.j when 'WA' then 'wa-housing-2026-12-v' else lower(v.j)||'-housing-federal-2026-12-v' end"
def sql(fp):
    return f"""begin;
{guard(BEFORE['fingerprint'], BEFORE['rows'])}create temp table _new on commit drop as
select {name}||v.n n, v.j, 'v'||v.n ver, v.seal, o.bundle_name sup, o.seal_sha256 sups, case v.j when 'US' then {q(RKEY)} else {q(KEY)} end ak, case v.j when 'US' then {q(RB)} else {q(B)} end b, v.fc, v.tb::bigint tb,
 case v.j when 'US' then {q(RNOTE)} else 'Holds '||v.p||{q(TAIL)} end notes
from (values
{vals}) v(j,n,seal,fc,tb,p) join {T} o on o.bundle_name={name}||(v.n-1) and o.status='current' and o.{H};
create temp table _rest on commit drop as select {rest} as h;
update {T} o set status='superseded' from _new v where o.bundle_name=v.sup and o.seal_sha256=v.sups and o.status='current' and o.{H};
insert into {T} (bundle_name,lane,jurisdiction,version_label,seal_sha256,supersedes_bundle,supersedes_seal,status,answer_key,builder,storage_project,storage_bucket,storage_prefix,file_count,total_bytes,read_back_at,read_back_note,notes)
select n,'housing',j,ver,seal,sup,sups,'current',ak,b,'wepxlinwbjrkqdzkqpar','luminari-project-archive','files/export-format/bundles/'||n||'/',fc,tb,{q(AT)}::timestamptz,{q(NOTE)},notes from _new;
do $$ begin
  if (select md5(string_agg(concat_ws('|',bundle_name,jurisdiction,version_label,seal_sha256,supersedes_bundle,supersedes_seal,answer_key,builder,file_count,total_bytes,read_back_note,notes), E'\\n' order by bundle_name collate "C")) from {T} where bundle_name in (select n from _new) and status='current') is distinct from '{WORDS}'
     or (select count(*) from {T} o join _new v on o.bundle_name=v.sup and o.seal_sha256=v.sups and o.status='superseded') <> 53
     or (select h from _rest) is distinct from {rest}
     or (select count(*) from {T} where {H}) <> {AFTER} or (select count(*) from {T} where {H} and status='current') <> 53
""" + (f"     or (select {fpx} from {T} where {H}) <> '{fp}'\n" if fp else '') + "  then raise exception 'housing registry rows do not match the intended rows'; end if;\nend $$;\n" \
        + ('commit;\n' if fp else f"select count(*) n, count(*) filter (where status='current') cur, {fpx} fp from {T} where {H};\nrollback;\n")
w = lambda f, s: open(os.path.join(OUT, f), 'w', encoding='utf-8').write(s)
w('intended-rows-44-housing-inspections.json', json.dumps({'before': BEFORE, 'rows': rows, 'after': {'rows': AFTER, 'current': 53, 'fingerprint': FP}}, indent=1))
w('dryrun-44-housing-inspections.sql', sql(None))
if FP:
    new, old = (','.join(q(r[k]) for r in rows) for k in ('name', 'supersedes'))
    w('44-housing-inspections-rows.sql', sql(FP))
    w('UNDO-44-housing-inspections-rows.sql', f"begin;\n{guard(FP, AFTER)}delete from {T} where bundle_name in ({new}) and {H};\nupdate {T} set status='current' where bundle_name in ({old}) and {H} and status='superseded';\n{guard(BEFORE['fingerprint'], BEFORE['rows'])}commit;\n")
print(len(rows), 'rows', sum(r['files'] for r in rows), 'files', sum(r['bytes'] for r in rows), 'bytes')
