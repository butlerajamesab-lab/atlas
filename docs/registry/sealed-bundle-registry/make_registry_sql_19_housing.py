#!/usr/bin/env python3
"""Registry file 19 (housing): the exclusions-and-courts set. Inserts 53 rows (wa-housing-2026-12-v4, the 51 <st>-housing-federal-2026-12-v3,
us-housing-federal-2026-12-v3), each current and naming the edition it supersedes by name and seal, and marks those 53 earlier editions
superseded. No row is deleted, and the undo file deletes none either (it marks the new rows withdrawn). The live file is guarded: it raises (and so rolls back) unless the housing rows afterward match the
intended fingerprint. Usage: python3 -I make_registry_sql_19_housing.py <out_dir> <read_back_at ISO> <read_back_note>"""
import collections, hashlib, json, sys
OUT, AT, NOTE = sys.argv[1:4]
H = '/tmp/hnat'
K = json.load(open('/home/user/atlas/docs/keys/housing/national/US_HOUSING_FEDERAL_SLICE_KEY_v0.6.json'))
rec = json.load(open(f'{H}/place3/placement-record.json'))
agg = collections.OrderedDict()
for f in rec['files']:
    d = f['path'].split('/')[0]; a = agg.setdefault(d, [0, 0]); a[0] += 1; a[1] += f['bytes']
res = {r['jurisdiction']: r for r in json.load(open(f'{H}/proof/national-v3-results.json'))['slices']}
rows = []
for st, J in sorted(K['per_jurisdiction'].items()):
    r = res[st]; sup, sups = r['supersedes'].split(' (seal ')
    rows.append(dict(name=J['folder'], kind='sl', ver='v3', seal=r['seal'], sup=sup, sups=sups.rstrip(')')))
w = K['scope']['washington']; ws, wss = w['supersedes'].split(' (seal ')
rows.append(dict(name=w['folder'], kind='wa', ver='v4', seal=w['seal'], sup=ws, sups=wss.rstrip(')')))
rm = json.load(open(f'{H}/ru3/out/bundle/manifest.json')); rs, rss = rm['supersedes'].split(' (seal ')
rows.append(dict(name=K['rollup']['folder'], kind='ru', ver='v3', seal=json.load(open(f'{H}/ru3/out/bundle/export_meta.json'))['seal'], sup=rs, sups=rss.rstrip(')')))
rows.sort(key=lambda r: r['name'])
assert len(rows) == 53 and set(agg) == {r['name'] for r in rows}, (len(rows), set(agg) ^ {r['name'] for r in rows})
for r in rows:
    r['files'], r['bytes'] = agg[r['name']]
KD = {
 'sl': dict(ak="export.key.us-housing-federal-slices-2026-12 v0.6 (atlas 19dc933), written before any v3 slice",
            b="export.bundle_builder.housing 0.6.0 969e038e (no state profile: national files only; state and city pieces are gaps)",
            notes="Adds HUD exclusions (SAM.gov public extract; firms named, people counted only) and nature-of-suit 443 federal court records (FJC IDB; court names admin only). Compact folder: bundle.zip holds every sealed file byte for byte."),
 'wa': dict(ak="export.key.wa-housing-2026-12 v0.5 (atlas 0ef54a0), written before this build; grades 129/129",
            b="export.bundle_builder.housing 0.6.0 969e038e (state profile housing_state_wa.py)",
            notes="Washington proof set with the exclusions and federal court layer; every v3 item carried forward unchanged. The US roll-up v3 pins this seal."),
 'ru': dict(ak="export.key.us-housing-federal-slices-2026-12 v0.6 (atlas 19dc933), rollup block; grades 57/57",
            b="export.bundle_builder.housing_federal_rollup 0.3.0 5d98d0a6",
            notes="Pins 52 member seals (the 51 v3 slices and wa-housing-2026-12-v4); stops if any member sum, exclusions and court records included, differs from the national file."),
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
upd = (f"update atlas.sealed_bundle_registry o set status='superseded'\n  from (values {old}) as x(n,s)\n"
       f" where o.bundle_name=x.n and o.seal_sha256=x.s and o.status='current' and o.lane='housing';\n")
ins = f"insert into atlas.sealed_bundle_registry ({cols})\nwith {vcte},\n{kcte}\n{sel};\n"
fpq = ("select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||coalesce(supersedes_seal,'')||'|'||coalesce(file_count,0)||'|'||coalesce(total_bytes,0)||'|'||status, ',' order by bundle_name)) "
       "from atlas.sealed_bundle_registry where lane='housing'")
OLD = json.load(open(OUT + '/housing-rows-before-19.json'))   # read from the table just before, with the same fingerprint query
after = {o['bundle_name']: dict(o) for o in OLD}
for r in rows:
    after[r['sup']]['status'] = 'superseded'
    after[r['name']] = dict(bundle_name=r['name'], seal_sha256=r['seal'], supersedes_seal=r['sups'], file_count=r['files'], total_bytes=r['bytes'], status='current')
fp_src = ','.join(f"{n}|{a['seal_sha256']}|{a['supersedes_seal'] or ''}|{a['file_count'] or 0}|{a['total_bytes'] or 0}|{a['status']}" for n, a in sorted(after.items()))
fp = hashlib.md5(fp_src.encode()).hexdigest()
nh, nc = len(after), sum(a['status'] == 'current' for a in after.values())
check = (f"do $$ begin\n  if (select count(*) from atlas.sealed_bundle_registry where lane='housing') <> {nh}\n"
         f"     or (select count(*) from atlas.sealed_bundle_registry where lane='housing' and status='current') <> {nc}\n"
         f"     or ({fpq}) <> '{fp}'\n  then raise exception 'housing registry rows do not match the intended rows'; end if;\nend $$;")
open(f'{OUT}/19-housing-exclusions-courts-rows.sql', 'w').write("begin;\n" + upd + ins + check + "\ncommit;\n")
open(f'{OUT}/dryrun-19-housing-exclusions-courts.sql', 'w').write("begin;\n" + upd + ins + check + f"\nselect count(*) n, ({fpq}) fp from atlas.sealed_bundle_registry where lane='housing';\nrollback;\n")
names = ','.join(q(r['name']) for r in rows)
open(f'{OUT}/UNDO-19-housing-exclusions-courts-rows.sql', 'w').write(
    f"begin;\nupdate atlas.sealed_bundle_registry set status='withdrawn' where lane='housing' and bundle_name in ({names});\n"
    f"update atlas.sealed_bundle_registry o set status='current' from (values {old}) as x(n,s) where o.bundle_name=x.n and o.seal_sha256=x.s and o.status='superseded';\n"
    "commit;\n")
json.dump(dict(fingerprint_after=fp, housing_rows_after=nh, current_after=nc, new_rows=len(rows), files=sum(r['files'] for r in rows), bytes=sum(r['bytes'] for r in rows),
               rows=rows), open(f'{OUT}/intended-rows-19-housing.json', 'w'), indent=1)
print(fp, nh, nc, len(rows), sum(r['files'] for r in rows), sum(r['bytes'] for r in rows))
