"""Recount for national mental health key v0.7 (NPPES organization provider numbers in every slice), from the raw files.

Reads the December 2026 V2 NPPES dissemination zip (sha256 91968ae6...), CMS's hospital enrollment file of 2026-11-12,
NUCC's code set 26.1, and the sealed national v5 slices (their CCN roster and enrollment records). Independent of the
builder. Same rule as WA key v0.19 (WA bundle v17), applied to every jurisdiction:
- an organization provider number (Entity Type Code 2) that is active (no deactivation date, or a reactivation on or
  after it) and holds one of the eight NUCC mental health codes in any taxonomy slot;
- placed in a jurisdiction only when its Provider Business Practice Location Address State Name is exactly that
  jurisdiction's two-letter code; any other value (a territory outside the 52, a spelled-out name, a foreign region) is
  placed in no slice and counted in the roll-up by the value as written;
- linked to a roster hospital only through an enrollment row that carries both the NPI and a roster CCN.
Usage: python3 -I key_recount_us_v0.7.py <nppes.zip> <hospital_enrollments.csv> <nucc_taxonomy_261.csv> <v5 slices parent>
       <WA recount v19 output.json> <out.json>
"""
import collections, csv, hashlib, io, json, os, re, subprocess, sys, zipfile
ZIP, ENR, NUCC, V5, W19, OUT = sys.argv[1:7]
JUR = ['AK', 'AL', 'AR', 'AZ', 'CA', 'CO', 'CT', 'DC', 'DE', 'FL', 'GA', 'HI', 'IA', 'ID', 'IL', 'IN', 'KS', 'KY', 'LA', 'MA', 'MD', 'ME', 'MI',
       'MN', 'MO', 'MS', 'MT', 'NC', 'ND', 'NE', 'NH', 'NJ', 'NM', 'NV', 'NY', 'OH', 'OK', 'OR', 'PA', 'PR', 'RI', 'SC', 'SD', 'TN', 'TX', 'UT',
       'VA', 'VT', 'WA', 'WI', 'WV', 'WY']
IN = ['261QM0801X', '261QM0850X', '261QM0855X', '273R00000X', '283Q00000X', '320800000X', '322D00000X', '323P00000X']
LEFT_OUT = ['320600000X', '320700000X', '320900000X', '324500000X', '3245S0500X']
H = lambda lines: hashlib.sha256('\n'.join(lines).encode()).hexdigest()
nucc = {r['Code']: r for r in csv.DictReader(open(NUCC, encoding='utf-8-sig'))}
z = zipfile.ZipFile(ZIP)
main = [n for n in z.namelist() if re.fullmatch(r'npidata_pfile_\d+-\d+\.csv', n)][0]
header = next(csv.reader(io.TextIOWrapper(z.open(main.replace('.csv', '_fileheader.csv')), encoding='utf-8')))
ix = {k: i for i, k in enumerate(header)}
pat = '|'.join(c[:7] for c in IN + LEFT_OUT)
p = subprocess.Popen(f"unzip -p '{ZIP}' '{main}' | grep -E '{pat}'", shell=True, stdout=subprocess.PIPE)
ymd = lambda s: (s[6:10] + s[0:2] + s[3:5]) if s and len(s) == 10 else ''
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
assert p.wait() == 0
enr = collections.defaultdict(set)
enr_rows = collections.defaultdict(list)
for r in csv.DictReader(open(ENR, encoding='utf-8-sig')):
    if r['NPI'] and r['CCN']:
        enr[r['NPI']].add(r['CCN'])
        enr_rows[(r['NPI'], r['CCN'])].append({k: r[k] for k in ENR_KEEP})
insc = [r for r in rows if r['active'] and any(c in IN for c, _ in r['codes'])]
assert len({r['npi'] for r in insc}) == len(insc)
by_st = collections.Counter(r['st'] for r in insc)
out = {'source_zip_member': main, 'national_active_in_scope_npis': len(insc), 'state_field_values': len(by_st),
       'in_scope_codes': {c: [nucc[c]['Classification'], nucc[c]['Specialization']] for c in IN},
       'left_out_codes': {c: [nucc[c]['Classification'], nucc[c]['Specialization']] for c in LEFT_OUT},
       'fields_kept': KEEP, 'per_jurisdiction': {}}
for st in JUR:
    d = os.path.join(V5, f'{st.lower()}-mental-health-federal-cms-2026q3-v5', 'bundle')
    roster = sorted(json.load(open(os.path.join(d, 'data', 'slim_index.json')))['facility_entity_ids'])
    recs = json.load(open(os.path.join(d, 'data', 'records.json')))
    held = {(x['fields']['NPI'], x['fields']['CCN']): x for x in recs if x['stream'] == 'cms_hospital_enrollment'}
    ent5 = {e['entity_id']: e['id_system'] for e in json.load(open(os.path.join(d, 'data', 'entities.json')))}
    pop = sorted((r for r in insc if r['st'] == st), key=lambda r: r['npi'])
    already = sorted(f"{r['npi']}|{ent5[r['npi']]}" for r in pop if r['npi'] in ent5)
    prim = sum(1 for r in pop if any(c in IN and s == 'Y' for c, s in r['codes']))
    codes = collections.Counter(c for r in pop for c in {c for c, _ in r['codes'] if c in IN})
    left = collections.Counter(c for r in rows if r['active'] and r['st'] == st and not any(c2 in IN for c2, _ in r['codes'])
                               for c in {c for c, _ in r['codes'] if c in LEFT_OUT})
    pairs = sorted((r['npi'], c) for r in pop for c in enr.get(r['npi'], ()) if c in roster)
    new_enr = sorted((f for pr in pairs if pr not in held for f in enr_rows[pr]), key=lambda f: (f['NPI'], f['CCN'], f['ENROLLMENT ID']))
    out['per_jurisdiction'][st] = {
        'roster': len(roster), 'npis': len(pop), 'primary': prim, 'secondary_only': len(pop) - prim,
        'by_code': [codes.get(c, 0) for c in IN], 'left_out_only_by_code': [left.get(c, 0) for c in LEFT_OUT],
        'npis_sha256': H(r['npi'] for r in pop),
        'records_fields_sha256': H(json.dumps(r['fields'], sort_keys=True, ensure_ascii=False) for r in pop),
        'pairs': [f'{n}|{c}' for n, c in pairs], 'pair_npis': len({n for n, _ in pairs}), 'pair_ccns': len({c for _, c in pairs}),
        'enrollment_rows_per_pair': {f'{n}|{c}': len(enr_rows[(n, c)]) for n, c in pairs},
        'pairs_held_in_v5_enrollment_records': sorted(f'{n}|{c}' for n, c in pairs if (n, c) in held),
        'pairs_held_all_rows_equal': all(held[pr]['fields'] == enr_rows[pr][0] and len(enr_rows[pr]) == 1 for pr in pairs if pr in held),
        'new_enrollment_rows': len(new_enr),
        'new_enrollment_rows_fields_sha256': H(json.dumps(f, sort_keys=True, ensure_ascii=False) for f in new_enr),
        'new_enrollment_rows_ids': [f"{f['NPI']}|{f['CCN']}|{f['ENROLLMENT ID']}" for f in new_enr],
        # a population NPI that is already an entity in v5 (for example a Part D prescriber row filed under an organization NPI) adds no entity
        'npis_already_entities_in_v5': already, 'new_npi_entities': len(pop) - len(already),
    }
placed = sum(v['npis'] for v in out['per_jurisdiction'].values())
out['placed_in_a_slice'] = placed
out['not_placed_by_state_field'] = dict(sorted((k, v) for k, v in by_st.items() if k not in JUR))
out['not_placed'] = sum(out['not_placed_by_state_field'].values())
assert placed + out['not_placed'] == len(insc)
out['not_placed_npis_sha256'] = H(sorted(r['npi'] for r in insc if r['st'] not in JUR))
# added for key v0.8 (the roll-up's own pins); every field above is unchanged
_np = sorted((r for r in insc if r['st'] not in JUR), key=lambda r: r['npi'])
_ru5 = {e['entity_id']: e['id_system'] for e in json.load(open(os.path.join(V5, 'us-mental-health-federal-cms-2026q3-v5', 'bundle', 'data', 'entities.json')))}
out['not_placed_npis'] = [r['npi'] for r in _np]
out['not_placed_records_fields_sha256'] = H(json.dumps(r['fields'], sort_keys=True, ensure_ascii=False) for r in _np)
out['not_placed_primary'] = sum(1 for r in _np if any(c in IN and s == 'Y' for c, s in r['codes']))
out['not_placed_already_entities_in_v5_rollup'] = sorted(f"{r['npi']}|{_ru5[r['npi']]}" for r in _np if r['npi'] in _ru5)
# WA proof set: the national WA slice must reproduce WA key v0.19's recount exactly
W = json.load(open(W19)); wa = out['per_jurisdiction']['WA']
pairs_w = sorted(f'{n}|{c}' for n, c in W['wa_roster_pairs'])
proof = {'npis': [W['wa_npis'], wa['npis']], 'primary': [W['wa_in_scope_primary'], wa['primary']],
         'npis_sha256': [W['wa_npis_sha256'], wa['npis_sha256']], 'records_fields_sha256': [W['wa_records_fields_sha256'], wa['records_fields_sha256']],
         'by_code': [[W['wa_by_code'].get(c, 0) for c in IN], wa['by_code']],
         'left_out_only_by_code': [[W['wa_left_out_only_by_code'].get(c, 0) for c in LEFT_OUT], wa['left_out_only_by_code']],
         'pairs': [pairs_w, wa['pairs']], 'new_enrollment_rows': [W['new_enrollment_rows'], wa['new_enrollment_rows']],
         'national_active_in_scope_npis': [W['national_active_in_scope_npis'], len(insc)]}
out['wa_proof_set'] = {k: {'wa_key_v0.19_recount': a, 'this_recount': b, 'equal': a == b} for k, (a, b) in proof.items()}
json.dump(out, open(OUT, 'w'), indent=1)
summary = {st: [v['npis'], v['primary'], v['pair_npis'], v['pair_ccns'], v['roster'], v['new_enrollment_rows'], v['new_npi_entities']] for st, v in out['per_jurisdiction'].items()}
print(json.dumps({'national': len(insc), 'placed': placed, 'not_placed': out['not_placed_by_state_field'],
                  'wa_proof_all_equal': all(v['equal'] for v in out['wa_proof_set'].values()), 'per_jurisdiction [npis, primary, link npis, link ccns, roster, new enrollment rows, new npi entities]': summary}))
