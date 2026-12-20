#!/usr/bin/env python3
"""Independent recount for WA_PMP_DISPENSING_KEY_v0.1 (pharmacy lane: WA Prescription Monitoring Program dispensing
totals from DOH's public use data).

Written before the PMP builder, on Alexander's card "Add it, held as state totals" (2026-12-20 03:16 UTC), which
answered "Add WA's public PMP dispensing data to the pharmacy lane as a new step?". The source is WA DOH's
"Prescription Monitoring Program (PMP) Public Use Data", data.wa.gov dataset 8y5c-ekcc: de-identified Schedule II-V
dispensing records with no patient, prescriber, dispenser or place (RCW 70.225.040(5)(a), WAC 246-470-080).

The record-level file is about 150 million rows, too large to hold, so the lane holds DOH's server-side sums and
the receipts of the queries that produced them. This recount asks the server for totals by quarter, by quarter and
DOH drug class and schedule, and by quarter and the human/animal flags. The builder asks different questions
(NDC by quarter, year by year) and must add up to these totals exactly.

Usage: python3 -I wa_pmp_recount_v1.py <raw_out_dir> <out.json>
Credentials come from the environment (SOCRATA_KEY_ID, SOCRATA_KEY_SECRET) and are never written; the site also
answers without them.
"""
import base64, datetime, hashlib, json, os, sys, urllib.parse, urllib.request
from decimal import Decimal

RAW, OUT = sys.argv[1:3]
DOMAIN, DS = 'https://data.wa.gov', '8y5c-ekcc'
os.makedirs(RAW, exist_ok=True)
receipts = []


def get(url, name):
    req = urllib.request.Request(url, headers={'User-Agent': 'public-data-fetch/1.0'})
    if os.environ.get('SOCRATA_KEY_ID'):
        tok = base64.b64encode(f"{os.environ['SOCRATA_KEY_ID']}:{os.environ['SOCRATA_KEY_SECRET']}".encode()).decode()
        req.add_header('Authorization', 'Basic ' + tok)
    with urllib.request.urlopen(req, timeout=900) as r:
        body = r.read(); status = r.status
    open(os.path.join(RAW, name), 'wb').write(body)
    receipts.append({'file': name, 'url': url, 'http_status': status, 'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest(),
                     'read_at': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')})
    return json.loads(body)


def soql(name, **p):
    return get(f'{DOMAIN}/resource/{DS}.json?' + urllib.parse.urlencode({'$' + k: v for k, v in p.items()}), name)


num = lambda x: '' if x in (None, '') else format(Decimal(x).normalize(), 'f')
sha = lambda s: hashlib.sha256(s.encode()).hexdigest()
canon = lambda rows: sha('\n'.join(sorted('\t'.join(r) for r in rows)))
SUMS = 'count(*) as records,sum(quantity) as quantity,sum(dayssupply) as dayssupply,sum(totalmme) as totalmme'

meta = get(f'{DOMAIN}/api/views/{DS}.json', 'recount-dataset-metadata.json')
flags = soql('recount-by-quarter-human-animal.json', select='yearqtr,human,animal,count(*) as records',
             group='yearqtr,human,animal', order='yearqtr,human,animal', limit='50000')
quarters = soql('recount-human-by-quarter.json', select='yearqtr,' + SUMS, where="human='y'", group='yearqtr', order='yearqtr', limit='500')
classes = soql('recount-human-by-quarter-class-schedule.json', select='yearqtr,drugclass,schedule,' + SUMS, where="human='y'",
               group='yearqtr,drugclass,schedule', order='yearqtr,drugclass,schedule', limit='50000')
ndcs = soql('recount-human-distinct-ndc.json', select='ndc,count(*) as records', where="human='y'", group='ndc', order='ndc', limit='100000')
meta_after = get(f'{DOMAIN}/api/views/{DS}.json', 'recount-dataset-metadata-after.json')

row = lambda r, keys: [r.get(k) or '' for k in keys] + [num(r.get(k)) for k in ('records', 'quantity', 'dayssupply', 'totalmme')]
Q = [row(r, ['yearqtr']) for r in quarters]
C = [row(r, ['yearqtr', 'drugclass', 'schedule']) for r in classes]
F = [[r.get('yearqtr') or '', r.get('human') or '', r.get('animal') or '', str(int(r['records']))] for r in flags]

# the two server paths must agree: class rows summed per quarter = quarter rows
agg = {}
for r in classes:
    a = agg.setdefault(r['yearqtr'], [0, Decimal(0), Decimal(0), Decimal(0), set()])
    a[0] += int(r['records'])
    for i, k in enumerate(('quantity', 'dayssupply', 'totalmme'), 1):
        if r.get(k) not in (None, ''):
            a[i] += Decimal(r[k]); a[4].add(k)
paths_agree = all(agg[r['yearqtr']][0] == int(r['records']) and all(
    (num(r.get(k)) == (format(agg[r['yearqtr']][i].normalize(), 'f') if k in agg[r['yearqtr']][4] else ''))
    for i, k in enumerate(('quantity', 'dayssupply', 'totalmme'), 1)) for r in quarters) and len(agg) == len(quarters)

want_q = [f'{y}Q{q}' for y in range(2012, 2027) for q in range(1, 5)]
have_q = [r['yearqtr'] for r in quarters]
last = max(have_q)
res = {
    'M01_dataset': {'id': DS, 'name': meta.get('name'), 'rows_updated_at': meta.get('rowsUpdatedAt'),
                    'rows_updated_at_utc': datetime.datetime.fromtimestamp(meta['rowsUpdatedAt'], datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
                    'unchanged_during_recount': meta.get('rowsUpdatedAt') == meta_after.get('rowsUpdatedAt'),
                    'columns': [c['fieldName'] for c in meta.get('columns', [])]},
    'P01_records_by_flag': {'human_y': sum(int(r[3]) for r in F if r[1] == 'y'), 'animal_y': sum(int(r[3]) for r in F if r[2] == 'y'),
                            'neither': sum(int(r[3]) for r in F if r[1] != 'y' and r[2] != 'y'),
                            'both': sum(int(r[3]) for r in F if r[1] == 'y' and r[2] == 'y'), 'all': sum(int(r[3]) for r in F),
                            'rows': len(F), 'canonical_sha256': canon(F)},
    'P02_quarters': {'present': len(have_q), 'first': min(have_q), 'last': last,
                     'missing_between_first_and_last': [q for q in want_q if min(have_q) <= q <= last and q not in have_q]},
    'P03_human_by_quarter_records_quantity_dayssupply_totalmme': {r[0]: r[1:] for r in Q},
    'P04_human_by_quarter_class_schedule': {'rows': len(C), 'canonical_sha256': canon(C),
                                            'drug_classes': sorted({r[1] for r in C}), 'schedules': sorted({r[2] for r in C})},
    'P05_human_by_year_records': {y: sum(int(r[1]) for r in Q if r[0].startswith(y)) for y in sorted({q[:4] for q in have_q})},
    'P06_human_by_class_records': {c: sum(int(r[3]) for r in C if r[1] == c) for c in sorted({r[1] for r in C})},
    'P07_human_distinct_ndc_values': {'values': len(ndcs), 'blank': sum(1 for r in ndcs if not r.get('ndc')),
                                      'records': sum(int(r['records']) for r in ndcs)},
    'S01_server_paths_agree': paths_agree,
}
json.dump({'receipts': receipts, **res}, open(OUT, 'w'), indent=1, sort_keys=True)
print(json.dumps({k: v for k, v in res.items() if k != 'P03_human_by_quarter_records_quantity_dayssupply_totalmme'}, indent=1, sort_keys=True))
