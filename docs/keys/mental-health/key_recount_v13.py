#!/usr/bin/env python3
"""Recount for WA mental health bundle key v0.13 (bundle v12: who runs the state psychiatric hospitals, from law).

Usage: python3 -I key_recount_v13.py <rcw_72.01.050.html> <rcw_72.23.020.html> <pos_hospital_csv> <v11_bundle_dir> <out.json>

Reads the two RCW pages as served by app.leg.wa.gov, the CMS Provider of Services hospital file and the sealed v11
bundle. Writes nothing but <out.json>. Its own HTML reader (tags out, entities decoded, white space joined) is
independent of the builder's reader, so a quote that passes here is in the page text, not only in the builder's view.
"""
import csv, hashlib, html, json, os, re, sys

rcw50, rcw20, pos_csv, v11, out = sys.argv[1:6]


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def page_text(p):
    t = open(p, encoding='utf-8', errors='replace').read()
    t = re.sub(r'<script.*?</script>|<style.*?</style>', ' ', t, flags=re.S | re.I)
    t = html.unescape(re.sub(r'<[^>]+>', ' ', t))
    return re.sub(r'\s+', ' ', t)


Q50 = ('(1) The secretary of social and health services shall have full power to manage and govern the following public '
       'institutions: The western state hospital, the eastern state hospital, the northern state hospital, Lakeland Village, '
       'the Rainier school, and such other institutions as authorized by law, subject only to the limitations contained in '
       'laws relating to the management of such institutions.')
Q20 = ('There are hereby permanently located and established the following state hospitals: Western state hospital at Fort '
       'Steilacoom, Pierce county; eastern state hospital at Medical Lake, Spokane county; and the child study and treatment '
       'center at Fort Steilacoom, Pierce county.')
T50, T20 = page_text(rcw50), page_text(rcw20)
law = {
    'RCW 72.01.050(1)': {'file': os.path.basename(rcw50), 'sha256': sha(rcw50), 'quote': Q50, 'in_page_text': Q50 in T50,
                         'heading_in_page': 'RCW 72.01.050 Secretary\'s powers and duties' in T50},
    'RCW 72.23.020': {'file': os.path.basename(rcw20), 'sha256': sha(rcw20), 'quote': Q20, 'in_page_text': Q20 in T20,
                      'heading_in_page': 'RCW 72.23.020 State hospitals designated.' in T20},
}

pos = {}
with open(pos_csv, encoding='latin-1', newline='') as f:
    for r in csv.DictReader(f):
        if r.get('PRVDR_NUM') in ('504003', '504004'):
            pos[r['PRVDR_NUM']] = {k: r.get(k) for k in ('PRVDR_NUM', 'FAC_NAME', 'CITY_NAME', 'STATE_CD', 'FIPS_CNTY_CD',
                                                          'SSA_CNTY_CD', 'GNRL_CNTL_TYPE_CD', 'PGM_TRMNTN_CD',
                                                          'TRMNTN_EXPRTN_DT', 'PRVDR_CTGRY_SBTYP_CD')}

D = lambda n: json.load(open(os.path.join(v11, 'data', n + '.json')))
gaps = D('gaps')
op = [g['gap_id'] for g in gaps if 'which agency operates' in (g['required_item'] + ' ' + g['why_required'])]
mha = [g['gap_id'] for g in gaps if 'mental health authority' in (g['required_item'] + ' ' + g['why_required']).lower()]
unchanged = ['records', 'entities', 'findings', 'contradictions', 'routing', 'spine', 'records_spine']
res = {
    'recount': 'key_recount_v13.py', 'law': law, 'pos_rows': pos,
    'v11': {
        'seal': json.load(open(os.path.join(v11, 'export_meta.json')))['seal'],
        'gaps': len(gaps), 'operator_gap_ids': op, 'gap_ids_naming_mental_health_authority': mha,
        'gap_ids_kept': sorted(g['gap_id'] for g in gaps if g['gap_id'] not in op),
        'law_rows': len(D('law')), 'law_cites': sorted(x['cite'] for x in D('law')),
        'documents': len(D('documents')), 'quotes': len(D('quotes')),
        'unchanged_file_sha256': {n: sha(os.path.join(v11, 'data', n + '.json')) for n in unchanged},
        'totals_sha256': hashlib.sha256(json.dumps(json.load(open(os.path.join(v11, 'manifest.json')))['totals'],
                                                   sort_keys=True).encode()).hexdigest(),
    },
}
res['expected_v12'] = {'gaps': len(gaps) - len(op), 'law_rows': len(D('law')) + 2, 'documents': len(D('documents')) + 2,
                       'quotes': len(D('quotes')) + 2}
json.dump(res, open(out, 'w'), indent=1, sort_keys=True)
print(json.dumps({k: res[k] for k in ('pos_rows', 'expected_v12')}, indent=1))
print({c: (v['in_page_text'], v['heading_in_page'], v['sha256'][:12]) for c, v in law.items()})
print('v11 gaps', len(gaps), 'operator', op, 'naming MHA', mha)
