#!/usr/bin/env python3
"""Registry file <NN> (housing): the people the records name, every state, with participant ID 0 corrected. Inserts 54 rows: wa-housing-2026-12-v7, the 51 fourth-version
slices and us-housing-federal-2026-12-v5, each current, and wa-housing-2026-12-v6, which was placed and read back but never registered, as superseded (v7
replaces it). Each names the edition it supersedes by name and seal. The 53 editions current before this file are marked superseded.
No row is deleted, and the undo file deletes none either (it marks the new rows withdrawn and the earlier ones current again).

The live file is guarded, so it raises (and rolls back) unless: the housing rows before it are the rows read just before it was written (count and
fingerprint given on the command line); the rows it does not name are unchanged by it; the rows it names read exactly as intended; other lanes'
rows are untouched; and, once the dry run has given it, the fingerprint of all housing rows afterward equals the dry run's.

Usage: python3 -I make_registry_sql_housing_names.py <NN> <out_dir> <read_back_at ISO> <read_back_note> <rows before> <current before> <fingerprint before>
                                                     <atlas commit of the keys> [<fingerprint from the dry run>] [--only states|washington]
--only states writes the 51 slices alone; --only washington writes Washington v7, v6 and the roll-up alone. The two together are the 54 rows. They were
split on 2026-12-22 because Washington and the roll-up (it pins Washington's seal) waited on a name question that did not touch the slices."""
import collections, hashlib, json, sys
ONLY = None
if '--only' in sys.argv:
    i = sys.argv.index('--only'); ONLY = sys.argv[i + 1]; del sys.argv[i:i + 2]
    assert ONLY in ('states', 'washington')
NN, OUT, AT, NOTE = sys.argv[1:5]
BEFORE = {'rows': int(sys.argv[5]), 'current': int(sys.argv[6]), 'fingerprint': sys.argv[7]}   # read from the table just before this file was written
COMMIT = sys.argv[8]
FP_AFTER = sys.argv[9] if len(sys.argv) > 9 else None
TAG = f"{NN}-housing-names-{ONLY or 'every-state'}"
N = '/home/user/atlas/docs/keys/housing'
K = json.load(open(f'{N}/national/US_HOUSING_FEDERAL_SLICE_KEY_v0.9.json'))
PJ = K['per_jurisdiction']
agg = collections.OrderedDict()
for recp in ('/tmp/kcb/place6/placement-record.json', '/tmp/kcb/place7/placement-record.json', '/tmp/hnat/place4/placement-record.json'):
    for f in json.load(open(recp))['files']:
        p = f['path'].split('/')
        if p[0] == 'export-format':
            a = agg.setdefault(p[2], [0, 0]); a[0] += 1; a[1] += f['bytes']
seal = lambda d: json.load(open(d + '/export_meta.json'))['seal']
wm = json.load(open('/tmp/kcb/v7/final/out/bundle/manifest.json')); rm = json.load(open('/tmp/hnat/ru6/out/bundle/manifest.json'))
members = [('wa', K['scope']['washington']['folder'], wm, seal('/tmp/kcb/v7/final/out/bundle'), 'v7'),
           ('w6', 'wa-housing-2026-12-v6', json.load(open('/tmp/kcb/v6/final/out/bundle/manifest.json')), seal('/tmp/kcb/v6/final/out/bundle'), 'v6')]
for st in sorted(PJ):
    d = f'/tmp/hnat/b6/{st.lower()}/bundle'
    members.append(('sl', PJ[st]['folder'], json.load(open(d + '/manifest.json')), seal(d), 'v4'))
members.append(('ru', K['rollup']['folder'], rm, seal('/tmp/hnat/ru6/out/bundle'), 'v5'))
rows = []
for kind, folder, man, s, ver in members:
    sup, sups = man['supersedes'].split(' (seal ')
    rows.append(dict(st='superseded' if kind == 'w6' else 'current', name=folder, kind=kind, ver=ver, seal=s, sup=sup, sups=sups.rstrip(')'), files=agg[folder][0], bytes=agg[folder][1]))
assert rows[0]['seal'] == K['scope']['washington']['seal'] and set(agg) == {r['name'] for r in rows} and len(rows) == 54 and rows[0]['sup'] == rows[1]['name'] and rows[0]['sups'] == rows[1]['seal']
olds = [r for r in rows if r['kind'] != 'wa']   # the editions in the table now; v7 replaces v6, which this file inserts
assert {p['jurisdiction']: p['seal'] for p in rm['pins']} == {**{st: next(r['seal'] for r in rows if r['name'] == PJ[st]['folder']) for st in PJ}, 'WA': rows[0]['seal']}
wb, rb, sb = wm['builder'], rm['builder'], members[2][2]['builder']
wg = json.load(open('/tmp/kcb/v7/final/out/grade-result-key-v0.9.json')); rg = json.load(open('/tmp/hnat/ru6/grade-rollup-v0.9.json'))
KD = {
 'wa': dict(ak=f"export.key.wa-housing-2026-12 v0.9 (atlas {COMMIT}), committed before this build; grades {wg['passed']}/{wg['of']}",
            b=f"export.bundle_builder.housing {wb['builder_version']} {wb['builder_sha256'][:8]} (state profile housing_state_wa.py {wm['state_profile']['sha256'][:8]}, "
              f"county module housing_county_wa_king.py {wm['county_layer']['module']['sha256'][:8]}, names module housing_names.py)",
            notes="Washington proof set, the people the records name (Alexander, 2026-12-21): deed parties, tax account attention lines and Seattle registered contacts for "
                  "King County and Seattle; individuals HUD lists beside an owner or agent; individuals HUD excluded, by SAM Number; first-listed defendants in United States "
                  "Fair Housing Act cases (admin edition). Tenants, residents, complainants, applicants and reporters are never named. No party is called a person on the "
                  "rule alone. Corrects v6: HUD participant ID 0 means HUD lists none, and is no longer counted as a management agent (3 properties). The US roll-up v5 pins this seal."),
 'w6': dict(ak="export.key.wa-housing-2026-12 v0.8, frozen before that build (atlas main 95a4ba2); grades 205/205",
            b="export.bundle_builder.housing 0.8.1",
            notes="First Washington edition with the people the records name. Placed and read back on 2026-12-21, never listed as current. It counts HUD participant ID 0 as a "
                  "management agent of 3 properties; v7 corrects that."),
 'sl': dict(ak=f"export.key.us-housing-federal-slices-2026-12 v0.9 (atlas {COMMIT}), committed before any v4 slice; every graded item passes",
            b=f"export.bundle_builder.housing {sb['builder_version']} {sb['builder_sha256'][:8]} (names module housing_names.py)",
            notes="Federal slice, the people the records name: individuals HUD lists beside an owner or agent, individuals HUD excluded (by SAM Number), and first-listed "
                  "defendants in United States Fair Housing Act cases (admin edition). Tenants, residents, complainants and applicants are never named. Every v3 total "
                  "unchanged, except that HUD participant ID 0 (HUD lists none) is no longer counted as an owner or agent. County and city names records and board members are named gaps."),
 'ru': dict(ak=f"export.key.us-housing-federal-slices-2026-12 v0.9 (atlas {COMMIT}), rollup block; grades {rg['passed']}/{len(rg['items'])}",
            b=f"export.bundle_builder.housing_federal_rollup {rb['builder_version']} {rb['builder_sha256'][:8]}",
            notes="Pins 52 member seals (the 51 v4 slices and wa-housing-2026-12-v7). Carries counts only and names no one: sums of the members' listed individuals and "
                  "excluded individuals, checked against the national file. Every earlier total is the fourth roll-up's."),
}
if ONLY:   # every assertion above has already been made on the whole set
    keep = ('sl',) if ONLY == 'states' else ('wa', 'w6', 'ru')
    rows = [r for r in rows if r['kind'] in keep]; olds = [r for r in olds if r['kind'] in keep]; KD = {k: KD[k] for k in keep}
q = lambda s: "'" + s.replace("'", "''") + "'"
cols = ("bundle_name,lane,jurisdiction,version_label,seal_sha256,supersedes_bundle,supersedes_seal,status,answer_key,builder,storage_project,storage_bucket,"
        "storage_prefix,file_count,total_bytes,read_back_at,read_back_note,notes")
vcte = "v(name,kind,st,ver,seal,sup,sup_seal,files,bytes) as (values\n" + ",\n".join(
    f"({q(r['name'])},{q(r['kind'])},{q(r['st'])},{q(r['ver'])},{q(r['seal'])},{q(r['sup'])},{q(r['sups'])},{r['files']},{r['bytes']})" for r in rows) + ")"
kcte = "k(kind,ak,b,notes) as (values\n" + ",\n".join(f"({q(k)},{q(v['ak'])},{q(v['b'])},{q(v['notes'])})" for k, v in KD.items()) + ")"
sel = ("select v.name,'housing',upper(left(v.name,2)),v.ver,v.seal,v.sup,v.sup_seal,v.st,k.ak,k.b,'wepxlinwbjrkqdzkqpar','luminari-project-archive',"
       f"'files/export-format/bundles/'||v.name||'/',v.files,v.bytes,{q(AT)}::timestamptz,{q(NOTE)},k.notes from v join k on k.kind=v.kind")
old = ','.join(f"({q(r['sup'])},{q(r['sups'])})" for r in olds)
named = ','.join(q(x) for r in rows for x in (r['name'], r['sup']))
fpx = ("md5(string_agg(bundle_name||'|'||seal_sha256||'|'||coalesce(supersedes_seal,'')||'|'||coalesce(file_count,0)||'|'||coalesce(total_bytes,0)||'|'||status, ',' order by bundle_name))")
fpq = f"select {fpx} from atlas.sealed_bundle_registry where lane='housing'"
fpo = f"select {fpx} from atlas.sealed_bundle_registry where lane='housing' and bundle_name not in ({named})"
pre = (f"do $$ begin\n  if ({fpq}) <> '{BEFORE['fingerprint']}' or (select count(*) from atlas.sealed_bundle_registry where lane='housing') <> {BEFORE['rows']}\n"
       "  then raise exception 'the housing rows are not the rows read before this file was written'; end if;\nend $$;\n"
       f"create temp table _housing_untouched on commit drop as select ({fpo}) fp, (select count(*) from atlas.sealed_bundle_registry where lane='housing' and bundle_name not in ({named})) n,\n"
       "  (select count(*) from atlas.sealed_bundle_registry where lane<>'housing') other_n,\n"
       "  (select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||status, ',' order by lane, bundle_name)) from atlas.sealed_bundle_registry where lane<>'housing') other_fp;\n")
upd = (f"update atlas.sealed_bundle_registry o set status='superseded'\n  from (values {old}) as x(n,s)\n"
       f" where o.bundle_name=x.n and o.seal_sha256=x.s and o.status='current' and o.lane='housing';\n")
ins = f"insert into atlas.sealed_bundle_registry ({cols})\nwith {vcte},\n{kcte}\n{sel};\n"
want = ",\n       ".join([f"({q(r['name'])},{q(r['seal'])},{q(r['sups'])},{r['files']},{r['bytes']},{q(r['st'])})" for r in rows]
                         + [f"({q(r['sup'])},{q(r['sups'])},null,null,null,'superseded')" for r in olds])
nh, nc = BEFORE['rows'] + len(rows), BEFORE['current']
check = lambda fp: (
    f"do $$ begin\n  if (select count(*) from atlas.sealed_bundle_registry where lane='housing') <> {nh}\n"
    f"     or (select count(*) from atlas.sealed_bundle_registry where lane='housing' and status='current') <> {nc}\n"
    f"     or (select fp from _housing_untouched) is distinct from ({fpo})\n"
    f"     or (select n from _housing_untouched) <> {BEFORE['rows'] - len(olds)}\n"
    "     or (select other_n from _housing_untouched) <> (select count(*) from atlas.sealed_bundle_registry where lane<>'housing')\n"
    "     or (select other_fp from _housing_untouched) is distinct from (select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||status, ',' order by lane, bundle_name)) from atlas.sealed_bundle_registry where lane<>'housing')\n"
    "     or (select count(*) from atlas.sealed_bundle_registry o join (values\n       " + want + ") as w(n,s,ss,fc,tb,st)\n"
    "           on o.bundle_name=w.n and o.seal_sha256=w.s and o.status=w.st and o.lane='housing'\n"
    "          and (w.ss is null or (o.supersedes_seal=w.ss and o.file_count=w.fc::int and o.total_bytes=w.tb::bigint))) <> " + str(len(rows) + len(olds)) + "\n"
    + (f"     or ({fpq}) <> '{fp}'\n" if fp else '')
    + "  then raise exception 'housing registry rows do not match the intended rows'; end if;\nend $$;")
if FP_AFTER:
    open(f'{OUT}/{TAG}-rows.sql', 'w').write("begin;\n" + pre + upd + ins + check(FP_AFTER) + "\ncommit;\n")
open(f'{OUT}/dryrun-{TAG}.sql', 'w').write(
    "begin;\n" + pre + upd + ins + check(None) + f"\nselect count(*) n, count(*) filter (where status='current') cur, ({fpq}) fp from atlas.sealed_bundle_registry where lane='housing';\nrollback;\n")
names = ','.join(q(r['name']) for r in rows)
open(f'{OUT}/UNDO-{TAG}-rows.sql', 'w').write(
    f"begin;\nupdate atlas.sealed_bundle_registry set status='withdrawn' where lane='housing' and bundle_name in ({names});\n"
    f"update atlas.sealed_bundle_registry o set status='current' from (values {old}) as x(n,s) where o.bundle_name=x.n and o.seal_sha256=x.s and o.status='superseded' and o.lane='housing';\n"
    "commit;\n")
json.dump(dict(before=BEFORE, fingerprint_after=FP_AFTER, housing_rows_after=nh, current_after=nc, new_rows=len(rows), files=sum(r['files'] for r in rows),
               bytes=sum(r['bytes'] for r in rows), rows=rows, text=KD, read_back_at=AT, read_back_note=NOTE),
          open(f'{OUT}/intended-rows-{TAG}.json', 'w'), indent=1)
print(FP_AFTER, nh, nc, len(rows), sum(r['files'] for r in rows), sum(r['bytes'] for r in rows))
