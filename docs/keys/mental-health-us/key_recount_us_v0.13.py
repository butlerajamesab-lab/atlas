#!/usr/bin/env python3
"""Independent recount for US_MENTAL_HEALTH_FEDERAL_SLICE_KEY v0.13: the name fields the HHS OIG exclusion list (LEIE) prints for
each exclusion record the sealed v9 slices carry. Written before builder 0.10.0 and before anything is built under v0.13.

Why: Alexander's names rule (restated 2026-12-20 and 2026-12-21): a system actor that a government source names is named. Each v9
slice carries its LEIE records (stream oig_leie_exclusion_prescriber) with 9 fields: NPI, GENERAL, SPECIALTY, EXCLTYPE, EXCLDATE,
REINDATE, WAIVERDATE, WVRSTATE, STATE. The OIG file also prints LASTNAME, FIRSTNAME, MIDNAME and BUSNAME on every row, and v9
leaves them out. The Prism lane's check on 2026-12-21 found it.

This reads the raw OIG file itself (not the builder's records). For every LEIE record of every sealed v9 slice it finds the OIG
rows whose 9 carried fields are equal to the record's, requires exactly one, and takes that row's four name fields as printed.
It also confirms what stays out (UPIN, DOB, ADDRESS, CITY, ZIP are OIG columns no v9 record carries) and that the v9 roll-up
carries no LEIE record.

Usage: python3 -I key_recount_us_v0.13.py <LEIE UPDATED.csv> <key v0.12 json> <parent folder of the sealed v9 slices and roll-up> <out.json>
"""
import csv, hashlib, json, os, sys

LEIE, KEY, V9, OUT = sys.argv[1:5]
K = json.load(open(KEY, encoding='utf-8'))
assert K['version'] == '0.12'
JUR = sorted(K['per_jurisdiction'])
assert len(JUR) == 52
STREAM = 'oig_leie_exclusion_prescriber'
KEPT_V9 = ['NPI', 'GENERAL', 'SPECIALTY', 'EXCLTYPE', 'EXCLDATE', 'REINDATE', 'WAIVERDATE', 'WVRSTATE', 'STATE']
NAMES = ['LASTNAME', 'FIRSTNAME', 'MIDNAME', 'BUSNAME']
OIG_COLUMNS = ['LASTNAME', 'FIRSTNAME', 'MIDNAME', 'BUSNAME', 'GENERAL', 'SPECIALTY', 'UPIN', 'NPI', 'DOB', 'ADDRESS', 'CITY', 'STATE', 'ZIP',
               'EXCLTYPE', 'EXCLDATE', 'REINDATE', 'WAIVERDATE', 'WVRSTATE']
fsha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()

by_npi = {}
with open(LEIE, newline='', encoding='utf-8') as f:
    rd = csv.DictReader(f)
    assert rd.fieldnames == OIG_COLUMNS, rd.fieldnames
    n_rows = 0
    for r in rd:
        n_rows += 1
        if r['NPI'] and r['NPI'] != '0000000000':
            by_npi.setdefault(r['NPI'], []).append(r)

out = {'key_from': 'v0.12', 'from_version': 'v9', 'leie_file': os.path.basename(LEIE), 'leie_sha256': fsha(LEIE), 'leie_rows': n_rows,
       'oig_columns': OIG_COLUMNS, 'carried_in_v9': KEPT_V9, 'name_fields': NAMES,
       'still_left_out': [c for c in OIG_COLUMNS if c not in KEPT_V9 and c not in NAMES],
       'rule': ('for each LEIE record of a sealed v9 slice: the OIG rows with the same NPI whose 9 carried fields equal the record\'s; exactly '
                'one such row; its LASTNAME, FIRSTNAME, MIDNAME and BUSNAME as printed'),
       'per_jurisdiction': {}}
tot = with_last = with_bus = with_mid = no_name = 0
for st in JUR:
    name = K['per_jurisdiction'][st]['bundle_name']
    assert name.endswith('-v9'), name
    b = os.path.join(V9, name, 'bundle')
    recs = json.load(open(os.path.join(b, 'data', 'records.json'), encoding='utf-8'))
    lx = sorted((r for r in recs if r['stream'] == STREAM), key=lambda r: (r['fields']['NPI'], r['fields']['EXCLDATE'], r['fields']['EXCLTYPE']))
    rows = []
    for r in lx:
        f = r['fields']
        assert sorted(f) == sorted(KEPT_V9), (st, sorted(f))
        assert r['entity_id'] == f['NPI']
        m = [o for o in by_npi.get(f['NPI'], []) if all(o[k] == f[k] for k in KEPT_V9)]
        assert len(m) == 1, (st, f['NPI'], len(m))
        o = m[0]
        rows.append({'v9_record_id': r['record_id'], 'NPI': f['NPI'], 'EXCLDATE': f['EXCLDATE'], 'EXCLTYPE': f['EXCLTYPE'],
                     **{k: o[k] for k in NAMES}})
        tot += 1
        with_last += bool(o['LASTNAME']); with_bus += bool(o['BUSNAME']); with_mid += bool(o['MIDNAME'])
        no_name += not (o['LASTNAME'] or o['BUSNAME'])
    assert len({(x['NPI'], x['EXCLDATE'], x['EXCLTYPE']) for x in rows}) == len(rows)
    assert len(rows) == K['per_jurisdiction'][st]['N18_leie_rows'], (st, len(rows))
    out['per_jurisdiction'][st] = {'bundle_v9': name, 'leie_records': len(rows), 'rows': rows}
rname = K['rollup']['bundle_name']
rrecs = json.load(open(os.path.join(V9, rname, 'bundle', 'data', 'records.json'), encoding='utf-8'))
out['rollup'] = {'bundle_v9': rname, 'leie_records': sum(1 for r in rrecs if r['stream'] == STREAM)}
out['leie_records_in_the_52_slices'] = tot
out['with_LASTNAME'] = with_last
out['with_MIDNAME'] = with_mid
out['with_BUSNAME'] = with_bus
out['with_neither_LASTNAME_nor_BUSNAME'] = no_name
out['jurisdictions_with_records'] = sum(1 for v in out['per_jurisdiction'].values() if v['leie_records'])
json.dump(out, open(OUT, 'w'), indent=1, ensure_ascii=False)
print('records', tot, 'LASTNAME', with_last, 'MIDNAME', with_mid, 'BUSNAME', with_bus, 'no name', no_name,
      'jurisdictions with records', out['jurisdictions_with_records'], 'roll-up', out['rollup']['leie_records'], 'left out', out['still_left_out'])
