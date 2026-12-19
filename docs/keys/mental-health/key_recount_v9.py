"""Recount for mental health key v0.9: the facility roster behind facility_total (T29).

Separate code from the builder and from slice_parts.py. Reads the CMS Provider of Services
hospital file (Q3 2026) directly, and checks each CCN against the sealed v7 bundle's entities.
Rule (T29 = T02 beside T28): STATE_CD WA, PRVDR_CTGRY_CD 01, PGM_TRMNTN_CD 00, and either
PRVDR_CTGRY_SBTYP_CD in 04/24/25 (psychiatric hospital) or PSYCH_UNIT_BED_CNT above 0 (unit).
Usage: python3 -I key_recount_v9.py <pos_qies_hospital_and_other_Q3_2026.csv> <v7 bundle dir> <out.json>
"""
import csv, hashlib, json, sys

POS, B, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
psych, unit = set(), set()
with open(POS, encoding='latin-1', newline='') as fh:
    for r in csv.DictReader(fh):
        if r['STATE_CD'] != 'WA' or r['PRVDR_CTGRY_CD'] != '01' or r['PGM_TRMNTN_CD'] != '00':
            continue
        if r['PRVDR_CTGRY_SBTYP_CD'] in ('04', '24', '25'):
            psych.add(r['PRVDR_NUM'])
        else:
            try:
                beds = int(float(r['PSYCH_UNIT_BED_CNT'] or 0))
            except ValueError:
                beds = 0
            if beds > 0:
                unit.add(r['PRVDR_NUM'])
ids = sorted(psych | unit)
ents = {(e['entity_id'], e.get('id_system')) for e in json.load(open(B + '/data/entities.json'))}
idx = json.load(open(B + '/data/slim_index.json'))
ccn_in_index = sorted(e['entity_id'] for e in idx['entities'] if e.get('id_system') == 'cms_ccn')
out = {
    'psych_hospitals': sorted(psych), 'unit_hospitals': sorted(unit),
    'overlap': sorted(psych & unit),
    'facility_entity_ids': ids, 'facility_entity_count': len(ids),
    'facility_entity_ids_sha256': hashlib.sha256('\n'.join(ids).encode()).hexdigest(),
    'all_are_v7_cms_ccn_entities': all((c, 'cms_ccn') in ents for c in ids),
    'v7_facility_total': idx.get('facility_total'),
    'v7_cms_ccn_entities_in_slim_index': len(ccn_in_index),
}
json.dump(out, open(OUT, 'w'), indent=1, sort_keys=True)
print(json.dumps({k: v for k, v in out.items() if k not in ('facility_entity_ids',)}, indent=1, sort_keys=True))
