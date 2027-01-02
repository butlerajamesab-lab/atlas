#!/usr/bin/env python3
"""Adds address and the agency's own words to the first 12 questions and the yearly rows, read back from the source row itself.
Usage: add_source_text_v0_1.py <down folder> <nov csv folder> <parquet folder with text_*.pkl>"""
import csv, sys, glob, pickle, duckdb
DN, N, PQ = sys.argv[1:4]; I = 'CMS Certification Number (CCN)'; COL = 'measure year state number_type number name address city zip event reason source_text source_file source_row'.split()
home = {x[I]: x for x in csv.DictReader(open(f'{N}/NH_ProviderInfo_Nov2026.csv', encoding='utf-8-sig'))}
SHOW = {'NH_HealthCitations_Nov2026.csv': ['Deficiency Description', 'Scope Severity Code', 'Deficiency Corrected'], 'NH_FireSafetyCitations_Nov2026.csv': ['Deficiency Description', 'Scope Severity Code', 'Deficiency Corrected'], 'NH_Penalties_Nov2026.csv': ['Penalty Type', 'Penalty Date', 'Fine Amount'], 'NH_SurveyDates_Nov2026.csv': ['Type of Survey', 'Survey Date'], 'NH_ProviderInfo_Nov2026.csv': ['Special Focus Status', 'Chain Name', 'Chain ID']}
raw = {f: [None, None] + list(csv.DictReader(open(f'{N}/{f}', encoding='utf-8-sig'))) for f in SHOW}; bad = 0
with open(f'{DN}/items_newest_files.csv') as f, open(f'{DN}/now_full.csv', 'w', newline='') as g:
    w = csv.DictWriter(g, COL); w.writeheader()
    for x in csv.DictReader(f):
        s = raw[x['source_file']][int(x['source_row'])]; bad += s[I] != x['number']; h = home[x['number']]
        x.update(address=h['Provider Address'], zip=h['ZIP Code'], source_text=' | '.join(f'{k}: {s[k] or "(blank)"}' for k in SHOW[x['source_file']])); w.writerow(x)
print('newest files: rows whose source row names another home:', bad)
A, D = {}, {}
for p in sorted(glob.glob(f'{PQ}/text_*.pkl')):
    d, a = pickle.load(open(p, 'rb')); D.update(d); A.update(a)
q = duckdb.connect(); src = {}
items = list(csv.DictReader(open(f'{DN}/items_by_year.csv'))); q.sql(f"create table k as select distinct source_file f, source_row::int r from read_csv('{DN}/items_by_year.csv', all_varchar=true, header=true)")
for t, c in (('cit', "prefix, tag, sev, status, cat"), ('pen', "type, date, amt, '' , ''"), ('sum', "date, '', '', '', ''")):
    for x in q.sql(f"select snap||'/'||file, row, ccn, {c} from read_parquet('{PQ}/{t}_*.parquet') p join k on k.f=p.snap||'/'||p.file and k.r=p.row").fetchall(): src[x[0], x[1]] = (t, *x[2:])
bad = miss = 0
with open(f'{DN}/year_full.csv', 'w', newline='') as g:
    w = csv.DictWriter(g, COL); w.writeheader()
    for x in items:
        t, c, *v = src[x['source_file'], int(x['source_row'])]; bad += c != x['number']; a = A.get(x['number'], ('', '', '')); miss += not a[0]
        if t == 'cit': txt = f"{D.get((x['source_file'].split('/')[1], v[0], v[1]), v[4])} | tag {v[0]}{v[1]} | level {v[2]} | {v[3]}"
        elif t == 'pen': txt = f'{v[0]} | {v[1]} | {v[2]}'
        else: txt = f'Health survey date: {v[0]}'
        x.update(address=a[0], city=a[1], zip=a[2], source_text=txt); w.writerow(x)
print('past copies: rows whose source row names another home:', bad, '| rows with no address printed:', miss, 'of', len(items))
