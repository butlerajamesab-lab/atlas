#!/usr/bin/env python3
"""Stage the pinned inputs of the US housing roll-up (build_housing_rollup.py).

Usage: python3 -I stage_rollup.py <out_inputs_dir>
Links the national HUD files (the same bytes every slice pinned, checked against the Washington input list), the national
FY2025 USAspending program pull and its script, and the CFPB national mortgage aggregation and its script, and writes
manifest-inputs.json with source, what, retrieved, bytes and sha256 for each.
"""
import hashlib, json, os, sys

OUT = sys.argv[1]
WA_IN = '/tmp/housing/inputs'
WA_MAN = json.load(open('/mnt/project-files/housing-lane/wa-2026-12-v1/manifest-inputs.json', encoding='utf-8'))['files']
RAW = '/tmp/hnat/raw'
os.makedirs(OUT, exist_ok=True)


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


for n in ['MF-Properties-with-Assistance-Sec8-Contracts1.xlsx', 'MF-Assistance-Sec8-Contracts1.xlsx', 'multifamily_physical_inspection_scores_04082026.xlsx',
          'public_housing_physical_inspection_scores_04082026.xlsx', 'LIHTCPUB.xlsx']:
    m = WA_MAN[n]
    link(os.path.join(WA_IN, n), n, m['source'], m['what'], m['retrieved'])
    assert files[n]['sha256'] == m['sha256'], n
USA = os.path.join(RAW, 'usa_fy25_pbra_programs.jsonl')
meta = json.load(open(USA + '.meta.json', encoding='utf-8'))
_short = {p: v for p, v in meta['programs'].items() if v['rows_read'] != v['count_at_start']}
if _short:   # pull_usa_programs.py stops quietly on an empty page (code review on atlas PR 162)
    raise SystemExit(f'incomplete USAspending pull, not staged: {_short}')
link(USA, 'usa_fy25_pbra_programs.jsonl', 'https://api.usaspending.gov/api/v2/search/spending_by_award/',
     'USAspending direct-payment award records (award types 06 and 10) for HUD programs 14.195, 14.157, 14.181 and 14.856, action dates 2024-10-01 to 2025-09-30, '
     'every page of each program (rows read equal the count USAspending reported at the start); made by pull_usa_programs.py', meta.get('retrieved', '2026-12-20')[:10])
link('/tmp/hnat/scripts/pull_usa_programs.py', 'pull_usa_programs.py', '(this lane)', 'The script that made the national FY2025 program pull')
link(os.path.join(RAW, 'cfpb_mortgage_aggs.json'), 'cfpb_mortgage_aggs.json',
     'https://www.consumerfinance.gov/data-research/consumer-complaints/search/api/v1/ (product=Mortgage, no rows returned, aggregations only; one direct request at 2026-12-20 08:30 UTC)',
     'CFPB Consumer Complaint Database, product=Mortgage, every state and none: total count (hits.total) and the count by state code (aggregations.state); '
     'no complaint rows; the index _meta.last_updated is 2026-12-19T12:00:00-05:00')
# v3 (2026-12-21, key v0.6): the SAM.gov extract and the 443 court cut with its codebook and cut script, the same bytes every v3 slice pinned
M4 = json.load(open('/tmp/housing/m4/manifest-inputs.json', encoding='utf-8'))['files']
for n in ['SAM_Exclusions_Public_Extract_V2_26354.ZIP', 'fjc_idb_civil_nos443.tsv', 'filter_idb_nos_v2.py', 'civil_codebook_1988_forward_10252023.pdf']:
    m = M4[n]
    link(os.path.join('/tmp/housing/inputs4', n), n, m['source'], m['what'], m['retrieved'])
    assert files[n]['sha256'] == m['sha256'], n
man = {'folder': 'housing-lane/national-2026-12-v3/rollup', 'note': 'Pinned inputs for the US housing roll-up v3 (national files only; built 2026-12-21)',
       'files': dict(sorted(files.items()))}
open(os.path.join(OUT, 'manifest-inputs.json'), 'w', encoding='utf-8').write(json.dumps(man, indent=1, ensure_ascii=False) + '\n')
print(json.dumps({'files': len(files)}))
