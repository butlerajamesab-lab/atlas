#!/usr/bin/env python3
"""Registry file 21 (housing): King County land and owners. Inserts 2 rows (wa-housing-2026-12-v5 and us-housing-federal-2026-12-v4), each current and
naming the edition it supersedes by name and seal, and marks those 2 earlier editions superseded. The 51 state slices are unchanged (still v3) and get
no row. No row is deleted, and the undo file deletes none either (it marks the new rows withdrawn and the earlier ones current again).

The live file is guarded, so it raises (and rolls back) unless: the housing rows before it are the 160 read at 10:3x UTC (fingerprint below); the 158
rows it does not name are unchanged by it; the 4 rows it names read exactly as intended; and, once the dry run has given it, the fingerprint of all
housing rows afterward equals the dry run's.

Usage: python3 -I make_registry_sql_21_housing_king_county.py <out_dir> <read_back_at ISO> <read_back_note> [<fingerprint from the dry run>]"""
import collections, hashlib, json, sys
OUT, AT, NOTE = sys.argv[1:4]
FP_AFTER = sys.argv[4] if len(sys.argv) > 4 else None
BEFORE = {'rows': 160, 'current': 53, 'fingerprint': '8675d1a412a8a38088c056b54b7ad22f'}   # read from the table 2026-12-21, before this file was written
K = json.load(open('/home/user/atlas/docs/keys/housing/national/US_HOUSING_FEDERAL_SLICE_KEY_v0.7.json'))
rec = json.load(open('/tmp/kcb/place5/placement-record.json'))
agg = collections.OrderedDict()
for f in rec['files']:
    p = f['path'].split('/')
    if p[0] == 'export-format':
        a = agg.setdefault(p[2], [0, 0]); a[0] += 1; a[1] += f['bytes']
wm = json.load(open('/tmp/kcb/v5/out/bundle/manifest.json')); rm = json.load(open('/tmp/hnat/ru4/out/bundle/manifest.json'))
seal = lambda d: json.load(open(d + '/export_meta.json'))['seal']
rows = []
for kind, folder, man, s, ver in (('wa', K['scope']['washington']['folder'], wm, seal('/tmp/kcb/v5/out/bundle'), 'v5'),
                                  ('ru', K['rollup']['folder'], rm, seal('/tmp/hnat/ru4/out/bundle'), 'v4')):
    sup, sups = man['supersedes'].split(' (seal ')
    rows.append(dict(name=folder, kind=kind, ver=ver, seal=s, sup=sup, sups=sups.rstrip(')'), files=agg[folder][0], bytes=agg[folder][1]))
assert rows[0]['seal'] == K['scope']['washington']['seal'] == rec['washington']['seal'] and rows[1]['seal'] == rec['rollup']['seal']
assert set(agg) == {r['name'] for r in rows}
wb, rb = wm['builder'], rm['builder']
KD = {
 'wa': dict(ak="export.key.wa-housing-2026-12 v0.6 (atlas e7eba5c), written before this build; grades 174/174",
            b=f"export.bundle_builder.housing {wb['builder_version']} {wb['builder_sha256'][:8]} (state profile housing_state_wa.py {wm['state_profile']['sha256'][:8]}, "
              f"county module housing_county_wa_king.py {wm['county_layer']['module']['sha256'][:8]})",
            notes="Washington proof set with King County land and owners: the assessor's apartment complexes, mobile home park parcels, tax accounts and sale records, by "
                  "county + parcel number. Organizations among buyers and sellers are named; people are counted in this version (the names version follows, key v0.7). "
                  "Every v4 item carried forward unchanged. The US roll-up v4 pins this seal."),
 'ru': dict(ak="export.key.us-housing-federal-slices-2026-12 v0.7 (atlas cbf8f6b), rollup block; grades 64/64",
            b=f"export.bundle_builder.housing_federal_rollup {rb['builder_version']} {rb['builder_sha256'][:8]}",
            notes="Pins 52 member seals (the 51 v3 slices, unchanged, and wa-housing-2026-12-v5). Every number is the third roll-up's; one gap is restated to say what is "
                  "held for Washington only, for one county only and for no state."),
}
q = lambda s: "'" + s.replace("'", "''") + "'"
cols = ("bundle_name,lane,jurisdiction,version_label,seal_sha256,supersedes_bundle,supersedes_seal,status,answer_key,builder,storage_project,storage_bucket,"
        "storage_prefix,file_count,total_bytes,read_back_at,read_back_note,notes")
vcte = "v(name,kind,ver,seal,sup,sup_seal,files,bytes) as (values\n" + ",\n".join(
    f"({q(r['name'])},{q(r['kind'])},{q(r['ver'])},{q(r['seal'])},{q(r['sup'])},{q(r['sups'])},{r['files']},{r['bytes']})" for r in rows) + ")"
kcte = "k(kind,ak,b,notes) as (values\n" + ",\n".join(f"({q(k)},{q(v['ak'])},{q(v['b'])},{q(v['notes'])})" for k, v in KD.items()) + ")"
sel = ("select v.name,'housing',upper(left(v.name,2)),v.ver,v.seal,v.sup,v.sup_seal,'current',k.ak,k.b,'wepxlinwbjrkqdzkqpar','luminari-project-archive',"
       f"'files/export-format/bundles/'||v.name||'/',v.files,v.bytes,{q(AT)}::timestamptz,{q(NOTE)},k.notes from v join k on k.kind=v.kind")
old = ','.join(f"({q(r['sup'])},{q(r['sups'])})" for r in rows)
four = ','.join(q(x) for r in rows for x in (r['name'], r['sup']))
fpx = ("md5(string_agg(bundle_name||'|'||seal_sha256||'|'||coalesce(supersedes_seal,'')||'|'||coalesce(file_count,0)||'|'||coalesce(total_bytes,0)||'|'||status, ',' order by bundle_name))")
fpq = f"select {fpx} from atlas.sealed_bundle_registry where lane='housing'"
fpo = f"select {fpx} from atlas.sealed_bundle_registry where lane='housing' and bundle_name not in ({four})"
pre = (f"do $$ begin\n  if ({fpq}) <> '{BEFORE['fingerprint']}' or (select count(*) from atlas.sealed_bundle_registry where lane='housing') <> {BEFORE['rows']}\n"
       "  then raise exception 'the housing rows are not the rows read before this file was written'; end if;\nend $$;\n"
       f"create temp table _housing_untouched on commit drop as select ({fpo}) fp, (select count(*) from atlas.sealed_bundle_registry where lane='housing' and bundle_name not in ({four})) n,\n"
       "  (select count(*) from atlas.sealed_bundle_registry where lane<>'housing') other_n,\n"
       "  (select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||status, ',' order by lane, bundle_name)) from atlas.sealed_bundle_registry where lane<>'housing') other_fp;\n")
upd = (f"update atlas.sealed_bundle_registry o set status='superseded'\n  from (values {old}) as x(n,s)\n"
       f" where o.bundle_name=x.n and o.seal_sha256=x.s and o.status='current' and o.lane='housing';\n")
ins = f"insert into atlas.sealed_bundle_registry ({cols})\nwith {vcte},\n{kcte}\n{sel};\n"
want = ",\n       ".join([f"({q(r['name'])},{q(r['seal'])},{q(r['sups'])},{r['files']},{r['bytes']},'current')" for r in rows]
                         + [f"({q(r['sup'])},{q(r['sups'])},null,null,null,'superseded')" for r in rows])
nh, nc = BEFORE['rows'] + len(rows), BEFORE['current']
check = lambda fp: (
    f"do $$ begin\n  if (select count(*) from atlas.sealed_bundle_registry where lane='housing') <> {nh}\n"
    f"     or (select count(*) from atlas.sealed_bundle_registry where lane='housing' and status='current') <> {nc}\n"
    f"     or (select fp from _housing_untouched) is distinct from ({fpo})\n"
    f"     or (select n from _housing_untouched) <> {BEFORE['rows'] - len(rows)}\n"
    "     or (select other_n from _housing_untouched) <> (select count(*) from atlas.sealed_bundle_registry where lane<>'housing')\n"
    "     or (select other_fp from _housing_untouched) is distinct from (select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||status, ',' order by lane, bundle_name)) from atlas.sealed_bundle_registry where lane<>'housing')\n"
    "     or (select count(*) from atlas.sealed_bundle_registry o join (values\n       " + want + ") as w(n,s,ss,fc,tb,st)\n"
    "           on o.bundle_name=w.n and o.seal_sha256=w.s and o.status=w.st and o.lane='housing'\n"
    "          and (w.st='superseded' or (o.supersedes_seal=w.ss and o.file_count=w.fc::int and o.total_bytes=w.tb::bigint))) <> 4\n"
    + (f"     or ({fpq}) <> '{fp}'\n" if fp else '')
    + "  then raise exception 'housing registry rows do not match the intended rows'; end if;\nend $$;")
if FP_AFTER:
    open(f'{OUT}/21-housing-king-county-rows.sql', 'w').write("begin;\n" + pre + upd + ins + check(FP_AFTER) + "\ncommit;\n")
open(f'{OUT}/dryrun-21-housing-king-county.sql', 'w').write(
    "begin;\n" + pre + upd + ins + check(None) + f"\nselect count(*) n, count(*) filter (where status='current') cur, ({fpq}) fp from atlas.sealed_bundle_registry where lane='housing';\nrollback;\n")
names = ','.join(q(r['name']) for r in rows)
open(f'{OUT}/UNDO-21-housing-king-county-rows.sql', 'w').write(
    f"begin;\nupdate atlas.sealed_bundle_registry set status='withdrawn' where lane='housing' and bundle_name in ({names});\n"
    f"update atlas.sealed_bundle_registry o set status='current' from (values {old}) as x(n,s) where o.bundle_name=x.n and o.seal_sha256=x.s and o.status='superseded' and o.lane='housing';\n"
    "commit;\n")
json.dump(dict(before=BEFORE, fingerprint_after=FP_AFTER, housing_rows_after=nh, current_after=nc, new_rows=len(rows), files=sum(r['files'] for r in rows),
               bytes=sum(r['bytes'] for r in rows), rows=rows, text=KD, read_back_at=AT, read_back_note=NOTE),
          open(f'{OUT}/intended-rows-21-housing-king-county.json', 'w'), indent=1)
print(FP_AFTER, nh, nc, len(rows), sum(r['files'] for r in rows), sum(r['bytes'] for r in rows))
