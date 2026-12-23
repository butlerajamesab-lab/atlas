#!/usr/bin/env python3
"""Registry file 40: the seven housing slices with city code records (fifth version) and the sixth housing roll-up.
Writes intended rows, dry run, live file and undo. The SQL raises (and rolls back) unless the housing rows before it are the rows read just before,
the eight new and eight superseded rows equal the intended ones, and every other row of the table is unchanged. The live file also pins the dry run's fingerprint.
Usage: python3 -I make_registry_sql_40_housing_city_code.py <placement-record.json> <slices-v5-results.json> <rollup seal> <read_back_at> <git commit> <out_dir> [<fingerprint from the dry run>]"""
import collections, json, os, sys
PR, SR, RSEAL, AT, COMMIT, OUT = sys.argv[1:7]; FP = sys.argv[7] if len(sys.argv) > 7 else None
BEFORE = {'rows': 216, 'current': 53, 'fingerprint': '9b0df5f8a2331121f44df6864977422b'}
files = collections.defaultdict(lambda: [0, 0])
for f in json.load(open(PR))['files']:
    d = f['path'].split('export-format/bundles/')[1].split('/')[0]; files[d][0] += 1; files[d][1] += f['bytes']
S = json.load(open(SR))['slices']; assert len(S) == 7 and len(files) == 8, (len(S), sorted(files))
q = lambda s: "'" + str(s).replace("'", "''") + "'"
KEY = f'export.key.us-housing-federal-slices-2026-12 v0.10 with export.key.us-housing-city-code-2026-12 v0.7 (atlas {COMMIT}), committed before this build'
NOTE = 'Archive thread stored and downloaded again every file; all sha256 equal and seals recomputed. Housing lane rechecked names and sizes in the bucket listing.'
rows = []
for s in S:
    n = s['folder']
    rows.append({'name': n, 'jurisdiction': s['jurisdiction'], 'version': 'v5', 'seal': s['seal'], 'supersedes': n[:-1] + '4', 'supersedes_seal': s['supersedes'].split('seal ')[1].rstrip(')'),
        'answer_key': f"{KEY}; grades {s['national'][0]}/{s['national'][1]} outside the city layer, {s['city'][0]}/{s['city'][1]} on it", 'builder': 'export.bundle_builder.housing 0.10.0 (city module housing_city_code.py)',
        'files': files[n][0], 'bytes': files[n][1],
        'notes': f"Adds {s['city_records']:,} city code records at HUD addresses. A tie needs the same address and map points within 250 metres and is labeled address and map location match, not an official ID (public); address-only matches are admin only. "
                 "An address without a record is not shown to be free of violations. Everything outside the city layer equals v4. Tenants, complainants and inspectors' words are not carried."})
n = 'us-housing-federal-2026-12-v6'
rows.append({'name': n, 'jurisdiction': 'US', 'version': 'v6', 'seal': RSEAL, 'supersedes': 'us-housing-federal-2026-12-v5', 'supersedes_seal': '7225a1d7570f0b859862661622bfe4ee28ed31e4e26570a45facbad144821d5d',
    'answer_key': f'{KEY}, rollup block; grades 88/88', 'builder': 'export.bundle_builder.housing_federal_rollup 0.6.0', 'files': files[n][0], 'bytes': files[n][1],
    'notes': 'Pins 52 member seals: seven v5 slices with city code records, 44 v4 slices and wa-housing-2026-12-v7. Counts only. City numbers stand by city and are never added up or compared.'})
T, H = 'atlas.sealed_bundle_registry', "lane='housing'"
fpx = "md5(string_agg(bundle_name||'|'||seal_sha256||'|'||coalesce(supersedes_seal,'')||'|'||coalesce(file_count,0)||'|'||coalesce(total_bytes,0)||'|'||status, ',' order by bundle_name))"
names = ','.join(q(x) for r in rows for x in (r['name'], r['supersedes'])); new, old = ','.join(q(r['name']) for r in rows), ','.join(q(r['supersedes']) for r in rows)
rest = f"(select md5(string_agg(t::text, ',' order by lane, bundle_name)) from {T} t where bundle_name not in ({names}))"
guard = f"""do $$ begin
  if (select {fpx} from {T} where {H}) <> '%s' or (select count(*) from {T} where {H}) <> %d
  then raise exception 'the housing rows are not the rows read before this file was written'; end if;
end $$;
"""
vals = ',\n'.join('(' + ','.join([q(r['name']), q(r['jurisdiction']), q(r['version']), q(r['seal']), q(r['supersedes']), q(r['supersedes_seal']), q(r['answer_key']), q(r['builder']), f"{r['files']}::int", f"{r['bytes']}::bigint", q(r['notes'])]) + ')' for r in rows)
def sql(fp):
    return f"""begin;
{guard % (BEFORE['fingerprint'], BEFORE['rows'])}create temp table _rest on commit drop as select {rest} as h;
create temp table _new on commit drop as select * from (values
{vals}) v(n,j,ver,seal,sup,sups,ak,b,fc,tb,notes);
update {T} o set status='superseded' from _new v where o.bundle_name=v.sup and o.seal_sha256=v.sups and o.status='current' and o.{H};
insert into {T} (bundle_name,lane,jurisdiction,version_label,seal_sha256,supersedes_bundle,supersedes_seal,status,answer_key,builder,storage_project,storage_bucket,storage_prefix,file_count,total_bytes,read_back_at,read_back_note,notes)
select n,'housing',j,ver,seal,sup,sups,'current',ak,b,'wepxlinwbjrkqdzkqpar','luminari-project-archive','files/export-format/bundles/'||n||'/',fc,tb,{q(AT)}::timestamptz,{q(NOTE)},notes from _new;
do $$ begin
  if (select count(*) from {T} o join _new v on o.bundle_name=v.n and o.seal_sha256=v.seal and o.supersedes_seal=v.sups and o.file_count=v.fc and o.total_bytes=v.tb and o.status='current') <> 8
     or (select count(*) from {T} o join _new v on o.bundle_name=v.sup and o.seal_sha256=v.sups and o.status='superseded') <> 8
     or (select h from _rest) is distinct from {rest}
     or (select count(*) from {T} where {H}) <> 224 or (select count(*) from {T} where {H} and status='current') <> 53
""" + (f"     or (select {fpx} from {T} where {H}) <> '{fp}'\n" if fp else '') + "  then raise exception 'housing registry rows do not match the intended rows'; end if;\nend $$;\n" \
        + ('commit;\n' if fp else f"select count(*) n, count(*) filter (where status='current') cur, {fpx} fp from {T} where {H};\nrollback;\n")
w = lambda f, s: open(os.path.join(OUT, f), 'w', encoding='utf-8').write(s)
w('intended-rows-40-housing-city-code.json', json.dumps({'before': BEFORE, 'rows': rows, 'after': {'rows': 224, 'current': 53, 'fingerprint': FP}}, indent=1))
w('dryrun-40-housing-city-code.sql', sql(None))
if FP:
    w('40-housing-city-code-rows.sql', sql(FP))
    w('UNDO-40-housing-city-code-rows.sql', f"""begin;
{guard % (FP, 224)}delete from {T} where bundle_name in ({new}) and {H};
update {T} set status='current' where bundle_name in ({old}) and {H} and status='superseded';
{guard % (BEFORE['fingerprint'], BEFORE['rows'])}commit;
""")
for r in rows: print(r['name'], r['files'], r['bytes'], r['seal'][:12])
