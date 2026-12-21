#!/usr/bin/env python3
"""Stage one jurisdiction's pinned inputs for build_housing_bundle.py 0.6.0 (national files only), v3: the v2 inputs plus the eight
exclusions and federal-court inputs Washington's fourth version holds (same files, same manifest text, shas checked against it).

Usage: python3 -I stage_state.py <ST> <out_inputs_dir> <key.json>
Links the national HUD files and law documents, writes usa_<st>_contract_awards.jsonl from the national program pull
(one row per Award ID whose prefix is a contract at a <ST> property, the same row the recount used: the last one read),
links the award-history files for every contract of each <ST> property on the Section 8 file scored 30 or less, the CFPB
and HMDA files, and writes manifest-inputs.json with source, what, retrieved, bytes and sha256 for each.
"""
import hashlib, json, os, sys
from python_calamine import CalamineWorkbook

ST, OUT, KEY = sys.argv[1].upper(), sys.argv[2], sys.argv[3]
st = ST.lower()
WA_IN = '/tmp/housing/inputs'
WA_MAN = json.load(open('/mnt/project-files/housing-lane/wa-2026-12-v1/manifest-inputs.json', encoding='utf-8'))['files']
RAW = '/tmp/hnat/raw'
USA = os.path.join(RAW, 'usa_fy25_pbra_programs.jsonl')
USA_META = json.load(open(USA + '.meta.json', encoding='utf-8'))
# A pull is staged only when every program's rows read equal the count USAspending gave at the start (code review on atlas PR 162:
# pull_usa_programs.py stops quietly on an empty page, so a partial pull would otherwise pass to the slices and the recounts alike).
_short = {p: v for p, v in USA_META['programs'].items() if v['rows_read'] != v['count_at_start']}
if _short:
    raise SystemExit(f'incomplete USAspending pull, not staged: {_short}')
K = json.load(open(KEY, encoding='utf-8'))['per_jurisdiction'][ST]
os.makedirs(os.path.join(OUT, 'law'), exist_ok=True)


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for blk in iter(lambda: f.read(1 << 20), b''):
            h.update(blk)
    return h.hexdigest()


files = {}


def link(src, name, source, what, retrieved='2026-12-20'):
    dst = os.path.join(OUT, name)
    if not os.path.exists(dst):
        os.symlink(src, dst)
    files[name] = {'bytes': os.path.getsize(src), 'retrieved': retrieved, 'sha256': sha(src), 'source': source, 'what': what}


NAT = ['DataDictionary-Multifamily-Assisted-Property-Physical-2026.doc', 'DataDictionary-Pub-Hsg-Property-2026.doc', 'LIHTC Data Dictionary 2024.pdf',
       'LIHTCPUB.xlsx', 'MF-Assistance-Sec8-Contracts1.xlsx', 'MF-Properties-with-Assistance-Sec8-Contracts1.xlsx', 'lihtcpub.zip', 'mfassistsec8cont1.zip',
       'multifamily_physical_inspection_scores_04082026.xlsx', 'public_housing_physical_inspection_scores_04082026.xlsx',
       'law/ecfr_24cfr5.711_2026-12-01.xml', 'law/hudoig_2026-oe-0802.pdf']
for n in NAT:
    m = WA_MAN[n]
    link(os.path.join(WA_IN, n), n, m['source'], m['what'], m['retrieved'])
    assert files[n]['sha256'] == m['sha256'], n

# contracts at this jurisdiction's properties (by the property's state_code, never by the contract prefix)
def sheet(p):
    rows = CalamineWorkbook.from_path(p).get_sheet_by_index(0).to_python()
    h = [str(x).strip() for x in rows[0]]
    return [dict(zip(h, r)) for r in rows[1:]]
ident = lambda v: str(int(v)) if isinstance(v, float) and v.is_integer() else ('' if v is None else str(v).strip())
props = {ident(p['property_id']) for p in sheet(os.path.join(WA_IN, 'MF-Properties-with-Assistance-Sec8-Contracts1.xlsx')) if str(p.get('state_code') or '').strip() == ST}
cons = {str(c['contract_number']).strip() for c in sheet(os.path.join(WA_IN, 'MF-Assistance-Sec8-Contracts1.xlsx')) if ident(c['property_id']) in props}
rows = {}
for line in open(USA, encoding='utf-8'):
    a = json.loads(line)
    aid = (a.get('Award ID') or '').strip()
    if '-' in aid and aid.split('-', 1)[0] in cons:
        rows[aid] = {'contract': aid.split('-', 1)[0], **{k: v for k, v in a.items() if k != 'program'}}
up = os.path.join(OUT, f'usa_{st}_contract_awards.jsonl')
with open(up, 'w', encoding='utf-8') as fh:
    for aid in sorted(rows):
        fh.write(json.dumps(rows[aid], sort_keys=True) + '\n')
files[os.path.basename(up)] = {'bytes': os.path.getsize(up), 'retrieved': '2026-12-20', 'sha256': sha(up),
                               'source': f"https://api.usaspending.gov/api/v2/search/spending_by_award/ (national FY2025 direct-payment pull, usa_fy25_pbra_programs.jsonl, sha256 {sha(USA)}, retrieved {USA_META.get('retrieved', '2026-12-20')[:10]}, made by pull_usa_programs.py)",
                               'what': f'USAspending FY2025 direct-payment award records for HUD programs 14.195, 14.157, 14.181, 14.856 whose Award ID begins with a contract number at a {ST} property followed by "-": {len(rows)} award records, one row per Award ID, contract number added'}
link('/tmp/hnat/scripts/pull_usa_programs.py', 'pull_usa_programs.py', '(this lane)', 'The script that made the national FY2025 program pull these award records were selected from')

# award histories: every contract of each property scored 30 or less on the Section 8 file
t13 = next(t for t in K['expected_totals'] if t['id'] == 'T13')
det = [t13['detail']] if 'detail' in t13 else t13.get('details', [])
hc = sorted({d['contract_number'] for d in det} | {c['contract_number'] for d in det for c in d.get('other_contracts', [])})
for c in hc:
    n = f'usa_{c}_all_years.json'
    link(os.path.join(RAW, 'hist', n), n, 'https://api.usaspending.gov/api/v2/search/spending_by_award/ + /api/v2/transactions/',
         f'USAspending awards for contract {c}, all years (2007-10-01 to 2026-12-20, award types 06 and 10), and each award\'s transactions (made by pull_hist.py)')

link(os.path.join(RAW, f'cfpb_{st}_mortgage.csv'), f'cfpb_{st}_mortgage.csv',
     f'https://www.consumerfinance.gov/data-research/consumer-complaints/search/api/v1/?state={ST}&product=Mortgage&format=csv&no_aggs=true&size=20000',
     f'CFPB Consumer Complaint Database, state={ST}, product=Mortgage, CSV (no narratives); row count equals CFPB\'s own count for {ST} (made by pull_cfpb_hmda.py; '
     'states over 20,000 were read one year at a time and joined by Complaint ID)')
for y in ('2024', '2025'):
    link(os.path.join(RAW, f'hmda_filers_{st}_{y}.json'), f'hmda_filers_{st}_{y}.json', f'https://ffiec.cfpb.gov/v2/data-browser-api/view/filers?states={ST}&years={y}',
         f'HMDA Data Browser filers, states={ST}, years={y}')
    link(os.path.join(RAW, f'hmda_agg_{st}_{y}.json'), f'hmda_agg_{st}_{y}.json',
         f'https://ffiec.cfpb.gov/v2/data-browser-api/view/aggregations?states={ST}&years={y}&actions_taken=1,2,3,4,5,6,7,8',
         f'HMDA Data Browser aggregations by action taken, {ST} {y}')

# v3: the exclusions and federal court inputs, the same files Washington's fourth version holds (manifest text and sha256 from its manifest)
WA4_IN = '/tmp/housing/inputs4'
WA4_MAN = json.load(open('/tmp/housing/m4/manifest-inputs.json', encoding='utf-8'))['files']
for n in ['SAM_Exclusions_Public_Extract_V2_26354.ZIP', 'civil_codebook_1988_forward_10252023.pdf', 'filter_idb_nos_v2.py', 'fjc_idb_civil_nos443.tsv',
          'law/ecfr_2cfr180_2026-12-01.xml', 'law/ecfr_2cfr2424_2026-12-01.xml', 'law/govinfo_usc42_3613.htm', 'law/govinfo_usc42_3614.htm']:
    m = WA4_MAN[n]
    link(os.path.realpath(os.path.join(WA4_IN, n)), n, m['source'], m['what'], m['retrieved'])
    assert files[n]['sha256'] == m['sha256'], n

man = {'folder': f'housing-lane/national-2026-12-v3/{st}', 'note': f'Pinned inputs for the {ST} national housing slice v3 (national files only; built 2026-12-21)',
       'files': dict(sorted(files.items()))}
open(os.path.join(OUT, 'manifest-inputs.json'), 'w', encoding='utf-8').write(json.dumps(man, indent=1, ensure_ascii=False) + '\n')
print(json.dumps({'state': ST, 'files': len(files), 'awards': len(rows), 'hist': len(hc)}))
