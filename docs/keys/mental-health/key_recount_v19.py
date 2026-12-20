"""Recount for WA mental health key v0.19 (NPPES organization provider numbers), straight from the raw files.

Reads the December 2026 V2 NPPES dissemination zip (sha256 91968ae6...), CMS's hospital enrollment file of
2026-11-12, NUCC's code set 26.1 and the WA v16 sealed roster. Independent of the builder.
Usage: python3 -I key_recount_v19.py <nppes.zip> <hospital_enrollments.csv> <nucc_taxonomy_261.csv> <wa v16 bundle dir> <out.json>
"""
import csv, collections, io, json, re, subprocess, sys, zipfile
ZIP, ENR, NUCC, B16, OUT = sys.argv[1:6]
IN = ['261QM0801X', '261QM0850X', '261QM0855X', '273R00000X', '283Q00000X', '320800000X', '322D00000X', '323P00000X']
LEFT_OUT = ['320600000X', '320700000X', '320900000X', '324500000X', '3245S0500X']
nucc = {r['Code']: r for r in csv.DictReader(open(NUCC, encoding='utf-8-sig'))}
z = zipfile.ZipFile(ZIP)
main = [n for n in z.namelist() if re.fullmatch(r'npidata_pfile_\d+-\d+\.csv', n)][0]
header = next(csv.reader(io.TextIOWrapper(z.open(main.replace('.csv', '_fileheader.csv')), encoding='utf-8')))
ix = {k: i for i, k in enumerate(header)}
pat = '|'.join(c[:7] for c in IN + LEFT_OUT)
p = subprocess.Popen(f"unzip -p '{ZIP}' '{main}' | grep -E '{pat}'", shell=True, stdout=subprocess.PIPE)
ymd = lambda s: (s[6:10] + s[0:2] + s[3:5]) if s and len(s) == 10 else ''
# the NPPES columns a v17 record keeps, as published (no street lines, mailing address, phone, authorized official or license slots)
KEEP = (['NPI', 'Entity Type Code', 'Provider Organization Name (Legal Business Name)', 'Provider Other Organization Name',
         'Provider Other Organization Name Type Code', 'Provider Business Practice Location Address City Name',
         'Provider Business Practice Location Address State Name', 'Provider Business Practice Location Address Postal Code',
         'Provider Enumeration Date', 'Last Update Date', 'NPI Deactivation Date', 'NPI Reactivation Date']
        + [f'Healthcare Provider Taxonomy Code_{i}' for i in range(1, 16)] + [f'Healthcare Provider Primary Taxonomy Switch_{i}' for i in range(1, 16)]
        + ['Is Organization Subpart', 'Parent Organization LBN', 'Certification Date'])
ENR_KEEP = ['ENROLLMENT ID', 'ENROLLMENT STATE', 'PROVIDER TYPE TEXT', 'NPI', 'CCN', 'ASSOCIATE ID', 'ORGANIZATION NAME', 'DOING BUSINESS AS NAME',
            'INCORPORATION DATE', 'INCORPORATION STATE', 'ORGANIZATION TYPE STRUCTURE', 'PROPRIETARY NONPROFIT', 'CITY', 'STATE', 'ZIP CODE', 'SUBGROUP - PSYCHIATRIC']
rows = []
for row in csv.reader(io.TextIOWrapper(p.stdout, encoding='utf-8', errors='replace')):
    if len(row) != len(header) or row[ix['Entity Type Code']] != '2':
        continue
    tx = [(row[ix[f'Healthcare Provider Taxonomy Code_{i}']], row[ix[f'Healthcare Provider Primary Taxonomy Switch_{i}']]) for i in range(1, 16)]
    tx = [t for t in tx if t[0]]
    d, a = ymd(row[ix['NPI Deactivation Date']]), ymd(row[ix['NPI Reactivation Date']])
    rows.append({'npi': row[ix['NPI']], 'st': row[ix['Provider Business Practice Location Address State Name']],
                 'codes': tx, 'active': (not d) or (bool(a) and a >= d), 'fields': {k: row[ix[k]] for k in KEEP}})
p.wait()
roster = sorted(json.load(open(B16 + '/data/slim_index.json'))['facility_entity_ids'])
enr = collections.defaultdict(set)
enr_rows = collections.defaultdict(list)
for r in csv.DictReader(open(ENR, encoding='utf-8-sig')):
    if r['NPI'] and r['CCN']:
        enr[r['NPI']].add(r['CCN'])
        enr_rows[(r['NPI'], r['CCN'])].append({k: r[k] for k in ENR_KEEP})
insc = [r for r in rows if r['active'] and any(c in IN for c, _ in r['codes'])]
by_st = collections.Counter(r['st'] for r in insc)
wa = sorted((r for r in insc if r['st'] == 'WA'), key=lambda r: r['npi'])
wa_codes = collections.Counter(c for r in wa for c in {c for c, _ in r['codes'] if c in IN})
wa_primary = sum(1 for r in wa if any(c in IN and s == 'Y' for c, s in r['codes']))
wa_left = collections.Counter(c for r in rows if r['active'] and r['st'] == 'WA' and not any(c2 in IN for c2, _ in r['codes'])
                              for c in {c for c, _ in r['codes'] if c in LEFT_OUT})
pairs = sorted((r['npi'], c) for r in wa for c in enr.get(r['npi'], ()) if c in roster)
recs16 = json.load(open(B16 + '/data/records.json'))
held = {(x['fields']['NPI'], x['fields']['CCN']): x for x in recs16 if x['stream'] == 'cms_hospital_enrollment'}
ents16 = {e['entity_id'] for e in json.load(open(B16 + '/data/entities.json'))}
H = lambda lines: __import__('hashlib').sha256('\n'.join(lines).encode()).hexdigest()
pair_rows = {pr: enr_rows[pr] for pr in pairs}
new_enr = sorted((f for pr in pairs if pr not in held for f in pair_rows[pr]), key=lambda f: (f['NPI'], f['CCN']))
out = {
    'source_zip_member': main, 'in_scope_codes': {c: [nucc[c]['Classification'], nucc[c]['Specialization'], nucc[c]['Definition']] for c in IN},
    'left_out_codes': {c: [nucc[c]['Classification'], nucc[c]['Specialization']] for c in LEFT_OUT},
    'national_active_in_scope_npis': len(insc), 'national_jurisdiction_codes': len(by_st), 'by_state': dict(sorted(by_st.items())),
    'wa_npis': len(wa), 'wa_in_scope_primary': wa_primary, 'wa_in_scope_secondary_only': len(wa) - wa_primary,
    'wa_by_code': dict(sorted(wa_codes.items())), 'wa_left_out_only_by_code': dict(sorted(wa_left.items())),
    'wa_npis_sha256': __import__('hashlib').sha256('\n'.join(r['npi'] for r in wa).encode()).hexdigest(),
    'wa_roster_pairs': pairs, 'wa_roster_pair_npis': len({n for n, _ in pairs}), 'wa_roster_pair_ccns': len({c for _, c in pairs}),
    'wa_npis_in_any_enrollment_row': sum(1 for r in wa if enr.get(r['npi'])), 'enrollment_npis_with_ccn': len(enr),
    'deactivated_rows_seen': sum(1 for r in rows if not r['active']),
    'fields_kept': KEEP,
    'wa_records_fields_sha256': H(json.dumps(r['fields'], sort_keys=True, ensure_ascii=False) for r in wa),
    'wa_records_fields_rule': 'sha256 of the kept fields of each WA record, json with sorted keys, one per line, in NPI order',
    'wa_npis_already_entities_in_v16': sorted(r['npi'] for r in wa if r['npi'] in ents16),
    'enrollment_rows_per_pair': {f'{n}|{c}': len(pair_rows[(n, c)]) for n, c in pairs},
    'pairs_held_in_v16_enrollment_records': sorted(f'{n}|{c}' for n, c in pairs if (n, c) in held),
    'pairs_held_in_v16_all_rows_equal': all(held[pr]['fields'] == pair_rows[pr][0] for pr in pairs if pr in held),
    'new_enrollment_rows': len(new_enr),
    'new_enrollment_rows_fields_sha256': H(json.dumps(f, sort_keys=True, ensure_ascii=False) for f in new_enr),
    'new_enrollment_rows_ids': [f"{f['NPI']}|{f['CCN']}|{f['ENROLLMENT ID']}" for f in new_enr],
    'pairs_with_enrollment_ids': sorted(f"{n}|{c}|{pair_rows[(n, c)][0]['ENROLLMENT ID']}" for n, c in pairs),
}
json.dump(out, open(OUT, 'w'), indent=1)
print(json.dumps({k: v for k, v in out.items() if k not in ('in_scope_codes', 'by_state', 'wa_roster_pairs', 'fields_kept')}, indent=1))
