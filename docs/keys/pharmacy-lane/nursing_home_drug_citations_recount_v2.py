#!/usr/bin/env python3
"""Independent recount for PHARMACY_LANE_KEY_v0.2 (pharmacy lane, nursing-home side v2, WA).

Written before the v2 builder, as step 6 of the lane plan Alexander gave the go on (card, 2026-12-18 19:49 UTC):
read the 82 citations v1 held because their tag sits on scanned pages, and add the other pharmacy tags F755
(pharmacy services), F759 (medication error rate of 5% or more), F760 (significant medication errors) and F761
(drug labeling and storage). Counts come from CMS's own files, read by column name; tag meanings are each tag's
Deficiency Description in the CMS citations file.
Usage: python3 -I nursing_home_drug_citations_recount_v2.py <NH_HealthCitations_Nov2026.csv> <NH_ProviderInfo_Nov2026.csv>
           <wa-2567-coverage-all-1710.csv> <v1 wa-f605-f756-f757-f758-citations-verbatim.jsonl> <out.json>
"""
import collections, csv, hashlib, json, sys

CIT, PROV, COV, V1, OUT = sys.argv[1:6]
V1_TAGS = ('0605', '0756', '0757', '0758')
NEW_TAGS = ('0755', '0759', '0760', '0761')
TAGS = V1_TAGS + NEW_TAGS
CCN = 'CMS Certification Number (CCN)'

with open(PROV, encoding='utf-8-sig', newline='') as fh:
    wa_homes = {r[CCN] for r in csv.DictReader(fh) if r['State'] == 'WA'}
with open(CIT, encoding='utf-8-sig', newline='') as fh:
    cit = [r for r in csv.DictReader(fh) if r['Deficiency Tag Number'] in TAGS]


def summary(rows):
    by = collections.defaultdict(list)
    for r in rows:
        by[r['Deficiency Tag Number']].append(r[CCN])
    return {'citations': len(rows), 'homes': len({r[CCN] for r in rows}),
            'by_tag': {t: [len(v), len(set(v))] for t, v in sorted(by.items())},
            'by_tag_year': dict(sorted(collections.Counter(f"{r['Deficiency Tag Number']}:{r['Survey Date'][:4]}" for r in rows).items())),
            'harm_or_worse_G_to_L': sum(1 for r in rows if r['Scope Severity Code'] in tuple('GHIJKL'))}


wa = [r for r in cit if r['State'] == 'WA']
new_wa = [r for r in wa if r['Deficiency Tag Number'] in NEW_TAGS]
descr = {t: sorted({r['Deficiency Description'] for r in cit if r['Deficiency Tag Number'] == t}) for t in TAGS}

with open(COV, encoding='utf-8', newline='') as fh:
    cov = {(r['ccn'], r['survey_date']): r for r in csv.DictReader(fh)}
events = sorted({(r[CCN], r['Survey Date']) for r in new_wa})
ev_cov = collections.Counter(('in coverage file, copy held' if cov[e]['covered_any'] == 'yes' else 'in coverage file, no copy held') if e in cov else 'not in coverage file' for e in events)


def copy_kind(r):
    # the lane reads the DSHS locator copies (the coverage file's files column), as v1 did
    c = cov.get((r[CCN], r['Survey Date']))
    if c is None:
        return 'not in coverage file'
    if c['files'].strip():
        return 'DSHS copy held'
    return 'only a medicare.gov browser copy held' if c['covered_any'] == 'yes' else 'no copy held'


cit_by_copy = {g: dict(sorted(collections.Counter(copy_kind(r) for r in wa if r['Deficiency Tag Number'] in tags).items()))
               for g, tags in (('v1_tags', V1_TAGS), ('new_tags', NEW_TAGS))}

v1 = [json.loads(l) for l in open(V1, encoding='utf-8')]
v1_status = collections.Counter(r['status'] for r in v1)
held82 = [r for r in v1 if r['status'].startswith('held: tag block not found')]
carry = [l for l in open(V1, encoding='utf-8').read().splitlines() if not json.loads(l)['status'].startswith('held: tag block not found')]

out = {
    'P01_wa_homes': len(wa_homes),
    'P02_wa_all_eight_tags': summary(wa),
    'P03_national_all_eight_tags': summary(cit),
    'P05_wa_v1_tags_unchanged': summary([r for r in wa if r['Deficiency Tag Number'] in V1_TAGS]),
    'P06_wa_new_tags': summary(new_wa),
    'P07_wa_new_tag_survey_events_by_copy': [len(events), dict(sorted(ev_cov.items()))],
    'P08_cms_tag_descriptions': descr,
    'P10_wa_citations_by_copy': cit_by_copy,
    'P09_wa_citations_not_in_provider_file': sorted({r[CCN] for r in wa} - wa_homes),
    'R01_v1_rows_by_status': dict(sorted(v1_status.items())),
    'R02_v1_held_82': {'rows': len(held82), 'copies': len({p for r in held82 for p in r.get('pdf_paths', [])}),
                       'keys': sorted(f"{r['ccn']}|{r['survey_date']}|{r['tag']}" for r in held82)},
    'R03_v1_rows_carried_byte_identical': {'rows': len(carry), 'sha256_of_lines': hashlib.sha256('\n'.join(carry).encode('utf-8')).hexdigest()},
}
out['input_sha256'] = {n: hashlib.sha256(open(p, 'rb').read()).hexdigest() for n, p in (('citations', CIT), ('provider', PROV), ('coverage', COV), ('v1_verbatim', V1))}
json.dump(out, open(OUT, 'w'), indent=1, sort_keys=True)
print(json.dumps({k: (v if k not in ('P03_national_all_eight_tags', 'R02_v1_held_82') else '...') for k, v in out.items()}, indent=1, sort_keys=True))
