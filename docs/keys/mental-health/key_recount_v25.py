#!/usr/bin/env python3
"""Independent recount for WA_MENTAL_HEALTH_BUNDLE_KEY v0.25 (bundle v20: the names the OIG exclusion list prints).

Alexander's names rule: a system actor that a government file names is named; only people harmed by the system are
protected. Bundle v19 carries 9 records of the HHS OIG exclusion list (LEIE) without the name fields the OIG file prints
(LASTNAME, FIRSTNAME, MIDNAME, BUSNAME). This recount reads the raw OIG file and the 9 records sealed in v19. For each
record it finds the OIG rows whose 9 carried fields equal the record's fields and takes the four name fields from that
row. It does not import or call the bundle builder.

It also reads the CMS POS hospital file for the second thing v20 takes: a bed count the POS record leaves empty must
never be printed as 0 (the national slices' key v0.12). It counts the WA psychiatric hospital rows (every status) and
the active WA general hospitals with psychiatric unit beds whose bed field is empty.

Usage: python3 -I key_recount_v25.py <leie_UPDATED.csv> <v19 bundle dir> <pos_qies_hospital_and_other_Q3_2026.csv> <out.json>
"""
import csv, hashlib, json, os, sys

LEIE, B19, POS, OUT = sys.argv[1:5]
csv.field_size_limit(10 ** 9)
SEAL19 = 'f88d86484dc35f0bb827e50220af8c3215f8df680b6f93a68f13903949b8ef88'
seal = hashlib.sha256(open(os.path.join(B19, 'SHA256SUMS'), 'rb').read()).hexdigest()
assert seal == SEAL19, seal
STREAM = 'oig_leie_exclusion_prescriber'
NAMES = ['LASTNAME', 'FIRSTNAME', 'MIDNAME', 'BUSNAME']
KEPT = ['NPI', 'GENERAL', 'SPECIALTY', 'EXCLTYPE', 'EXCLDATE', 'REINDATE', 'WAIVERDATE', 'WVRSTATE', 'STATE']
LEFT_OUT = ['UPIN', 'DOB', 'ADDRESS', 'CITY', 'ZIP']

leie_sha = hashlib.sha256(open(LEIE, 'rb').read()).hexdigest()
docs = json.load(open(os.path.join(B19, 'data', 'documents.json'), encoding='utf-8'))
recs = [r for r in json.load(open(os.path.join(B19, 'data', 'records.json'), encoding='utf-8')) if r['stream'] == STREAM]
assert len(recs) == 9 and all(sorted(r['fields']) == sorted(KEPT) for r in recs)
assert {r['doc_id'] for r in recs} == {leie_sha}, 'the OIG file read here is not the document the v19 records cite'
with open(LEIE, encoding='utf-8', newline='') as fh:
    rd = csv.DictReader(fh)
    header = rd.fieldnames
    assert header == NAMES + ['GENERAL', 'SPECIALTY', 'UPIN', 'NPI', 'DOB', 'ADDRESS', 'CITY', 'STATE', 'ZIP', 'EXCLTYPE', 'EXCLDATE', 'REINDATE', 'WAIVERDATE', 'WVRSTATE'], header
    by_npi = {}
    n_rows = 0
    for row in rd:
        n_rows += 1
        by_npi.setdefault(row['NPI'], []).append(row)
rows = []
for r in sorted(recs, key=lambda r: (r['fields']['NPI'], r['fields']['EXCLTYPE'], r['fields']['EXCLDATE'])):
    f = r['fields']
    hit = [o for o in by_npi.get(f['NPI'], []) if all(o[k] == f[k] for k in KEPT)]
    assert len(hit) == 1, (f['NPI'], len(hit))
    o = hit[0]
    rows.append({'NPI': f['NPI'], 'EXCLTYPE': f['EXCLTYPE'], 'EXCLDATE': f['EXCLDATE'], **{k: o[k] for k in NAMES}, 'v19_record_id': r['record_id'],
                 'oig_rows_with_this_npi': len(by_npi[f['NPI']])})

# bed counts the POS record leaves empty (the file is not UTF-8; read as the builder's own documents list says, latin-1)
PSY = ('04', '24', '25')
psych_all, psych_blank, unit_active, unit_blank = [], [], [], []
with open(POS, encoding='latin-1', newline='') as fh:
    for r in csv.DictReader(fh):
        if r['STATE_CD'] != 'WA' or r['PRVDR_CTGRY_CD'] != '01':
            continue
        if r['PRVDR_CTGRY_SBTYP_CD'] in PSY:
            psych_all.append(r['PRVDR_NUM'])
            if not (r['BED_CNT'] or '').strip().isdigit():
                psych_blank.append(r['PRVDR_NUM'])
        elif r['PGM_TRMNTN_CD'] == '00':
            v = (r['PSYCH_UNIT_BED_CNT'] or '').strip()
            if v.isdigit() and int(v) > 0:
                unit_active.append(r['PRVDR_NUM'])
            elif v and not v.isdigit():
                unit_blank.append(r['PRVDR_NUM'])

out = {
    'recount': 'key_recount_v25.py', 'from_seal': SEAL19,
    'leie_file_sha256': leie_sha, 'leie_file_rows': n_rows, 'leie_header': header,
    'name_fields': NAMES, 'carried_in_v19': KEPT, 'still_left_out': LEFT_OUT,
    'match_rule': 'the OIG rows whose NPI, GENERAL, SPECIALTY, EXCLTYPE, EXCLDATE, REINDATE, WAIVERDATE, WVRSTATE and STATE equal the record\'s fields; exactly one row for every record',
    'records': len(rows),
    'with_LASTNAME': sum(1 for x in rows if x['LASTNAME'].strip()), 'with_FIRSTNAME': sum(1 for x in rows if x['FIRSTNAME'].strip()),
    'with_MIDNAME': sum(1 for x in rows if x['MIDNAME'].strip()), 'with_BUSNAME': sum(1 for x in rows if x['BUSNAME'].strip()),
    'with_no_name': sum(1 for x in rows if not (x['LASTNAME'].strip() or x['BUSNAME'].strip())),
    'rows': rows,
    'pos_file_sha256': hashlib.sha256(open(POS, 'rb').read()).hexdigest(),
    'wa_psych_hospital_rows_every_status': len(psych_all),
    'wa_psych_hospital_rows_with_empty_bed_count': sorted(psych_blank),
    'wa_active_unit_hospitals': len(unit_active),
    'wa_active_general_hospital_rows_with_a_non_number_in_the_unit_bed_field': sorted(unit_blank),
}
json.dump(out, open(OUT, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print('records', out['records'], 'LASTNAME', out['with_LASTNAME'], 'MIDNAME', out['with_MIDNAME'], 'BUSNAME', out['with_BUSNAME'], 'no name', out['with_no_name'],
      '| WA psychiatric hospital rows', len(psych_all), 'empty bed count', psych_blank, '| unit hospitals', len(unit_active), unit_blank)
