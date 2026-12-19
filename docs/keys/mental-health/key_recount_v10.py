#!/usr/bin/env python3
"""Recount for mental health key v0.10 (the exclusions spine), written before any v9 builder change.

Independent of the bundle builder: it reads the raw files, not the builder's code.
  1. HHS OIG LEIE UPDATED.csv (current exclusions), joined to WA Part D prescribers by exact NPI equality only.
  2. The raw CMS Part D Prescribers by Provider file (data year 2024), WA rows (Prscrbr_State_Abrvtn = WA).
  3. The sealed MH v8 bundle: every 10-digit NPI it holds (Prism key method), and its record ids (v8 records = v6 records).

It prints no names. LEIE name, UPIN, birth date and address columns are read only to confirm they are left out.

Usage: python3 -I key_recount_v10.py <LEIE UPDATED.csv> <Part D by provider csv> <MH v8 bundle dir> <out.json>
"""
import collections, csv, hashlib, json, os, re, sys

leie_p, pd_p, v8, out_p = sys.argv[1:5]
sha = lambda s: hashlib.sha256(s.encode('utf-8')).hexdigest()
sha_file = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()

# 1. LEIE
leie = list(csv.DictReader(open(leie_p, encoding='utf-8-sig', newline='')))
cols = list(leie[0].keys())
with_npi = [r for r in leie if re.fullmatch(r'\d{10}', r['NPI'] or '') and r['NPI'] != '0000000000']
leie_npis = {r['NPI'] for r in with_npi}

# 2. Part D, WA
wa_pd = {}
with open(pd_p, encoding='utf-8-sig', newline='') as fh:
    for r in csv.DictReader(fh):
        if r['Prscrbr_State_Abrvtn'] == 'WA':
            if r['Prscrbr_NPI'] in wa_pd:
                raise SystemExit('NPI repeated in WA Part D rows')
            wa_pd[r['Prscrbr_NPI']] = r
hits = sorted(n for n in wa_pd if n in leie_npis)
rows_by_npi = collections.defaultdict(list)
for r in with_npi:
    if r['NPI'] in wa_pd:
        rows_by_npi[r['NPI']].append(r)
KEEP = ['NPI', 'GENERAL', 'SPECIALTY', 'EXCLTYPE', 'EXCLDATE', 'REINDATE', 'WAIVERDATE', 'WVRSTATE', 'STATE']
LEFT_OUT = [c for c in cols if c not in KEEP]
recs = [{k: r[k] for k in KEEP} for n in hits for r in rows_by_npi[n]]
recs.sort(key=lambda f: (f['NPI'], f['EXCLTYPE'], f['EXCLDATE']))
dates = sorted(f['EXCLDATE'] for f in recs)
iso = lambda d: f'{d[0:4]}-{d[4:6]}-{d[6:8]}'
# identity check, count only: the join is the NPI; this asks whether the two official files agree on the surname
last_agree = sum(1 for n in hits for r in rows_by_npi[n]
                 if r['LASTNAME'].strip().upper() == wa_pd[n]['Prscrbr_Last_Org_Name'].strip().upper())

# 3. MH v8 bundle
recs8 = json.load(open(os.path.join(v8, 'data', 'records.json')))
ents8 = json.load(open(os.path.join(v8, 'data', 'entities.json')))
# NPIs held: entities whose id system is npi, and 10-digit values in fields whose name says NPI
# (a bare 10-digit scan would also count CMS PAC IDs, which are 10 digits too)
held = set()
npi_re = re.compile(r'^\d{10}$')
for e in ents8:
    if e.get('id_system') == 'npi' and npi_re.match(str(e['entity_id'])):
        held.add(e['entity_id'])
for r in recs8:
    for k, v in r['fields'].items():
        if 'npi' in k.lower() and isinstance(v, str) and npi_re.match(v):
            held.add(v)
held.discard('0000000000')
on_list_held = sorted(held & leie_npis)
pd_stream = {r['entity_id'] for r in recs8 if r['stream'] == 'partd_prescriber_2024'}
owner_enr_npis = {r['fields'].get(k) for r in recs8 if r['stream'] in ('cms_hospital_enrollment', 'cms_hospital_owner_individual', 'cms_hospital_owner_org')
                  for k in ('NPI',) if r['fields'].get(k)}

out = {
    'leie': {'file_sha256': sha_file(leie_p), 'rows': len(leie), 'rows_with_npi': len(with_npi), 'distinct_npis': len(leie_npis),
             'columns': cols, 'kept_columns': KEEP, 'left_out_columns': LEFT_OUT},
    'partd_raw': {'file_sha256': sha_file(pd_p), 'wa_prescribers': len(wa_pd)},
    'matches': {'npis': hits, 'npi_set_sha256': sha('\n'.join(hits)), 'rows': len(recs),
                'rows_per_npi': sorted(collections.Counter(f['NPI'] for f in recs).values()),
                'records_fields_sha256': sha('\n'.join(json.dumps(f, sort_keys=True) for f in recs)),
                'pairs': [f"{f['NPI']}|{f['EXCLTYPE']}|{f['EXCLDATE']}" for f in recs],
                'pairs_sha256': sha('\n'.join(f"{f['NPI']}|{f['EXCLTYPE']}|{f['EXCLDATE']}" for f in recs)),
                'excldate_first': iso(dates[0]), 'excldate_last': iso(dates[-1]),
                'excltype_counts': dict(sorted(collections.Counter(f['EXCLTYPE'] for f in recs).items(), key=lambda kv: (-kv[1], kv[0]))),
                'leie_state_counts': dict(sorted(collections.Counter(f['STATE'] for f in recs).items(), key=lambda kv: (-kv[1], kv[0]))),
                'leie_state_wa': sum(1 for f in recs if f['STATE'] == 'WA'),
                'reinstated_or_waived': sum(1 for f in recs if f['REINDATE'].strip('0') or f['WAIVERDATE'].strip('0')),
                'partd_entity_code': dict(collections.Counter(wa_pd[n]['Prscrbr_Ent_Cd'] for n in hits)),
                'surname_agrees_count': last_agree},
    'mh_v8': {'records_json_sha256': sha_file(os.path.join(v8, 'data', 'records.json')), 'records': len(recs8),
              'record_ids_sha256': sha('\n'.join(sorted(r['record_id'] for r in recs8))),
              'npis_held': len(held), 'on_list_by_npi': on_list_held, 'on_list_all_partd_prescribers': all(n in pd_stream for n in on_list_held),
              'owner_enrollment_npis': len(owner_enr_npis), 'owner_enrollment_on_list': len(owner_enr_npis & leie_npis),
              'same_as_raw_partd_join': on_list_held == hits, 'partd_stream_prescribers': len(pd_stream)},
}
json.dump(out, open(out_p, 'w'), indent=1)
print(json.dumps({k: (v if k != 'leie' else {kk: vv for kk, vv in v.items() if kk != 'columns'}) for k, v in out.items()}, indent=1))
