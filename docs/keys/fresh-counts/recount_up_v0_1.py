#!/usr/bin/env python3
"""Up run: reads Medicare's raw nursing home files row by row and builds the counts. Shares no code with the down run.
Usage: recount_up_v0_1.py <folder of November 2026 csv files> <folder of nursing-homes_annual_YYYY.zip> <out folder>"""
import csv, io, sys, re, json, glob, zipfile, calendar, collections
from multiprocessing import Pool
NOW, ARC, OUT = sys.argv[1:4]
csv.field_size_limit(10**9)
iso = lambda s: s[:10]
def plus15(s):
    y, m, d = map(int, s.split('-')); m += 15; y += (m - 1) // 12; m = (m - 1) % 12 + 1
    return f'{y:04d}-{m:02d}-{min(d, calendar.monthrange(y, m)[1]):02d}'
def table(text):
    r = csv.reader(io.StringIO(text)); head = [h.strip().lower() for h in next(r)]
    return head, [x for x in r if len(x) >= len(head)]
def col(head, *names):
    for n in names:
        if n in head: return head.index(n)
CCN = ('provnum', 'federal provider number', 'cms certification number (ccn)')
def raw(b):
    try: return b.decode('utf-8-sig')
    except UnicodeDecodeError: return b.decode('cp1252', 'replace')
def year_zip(path):
    "one annual file: last listing of each inspection, all standard dates, last listing of each penalty date"
    insp, std, pen, names, size = {}, set(), {}, {}, {}
    Z = zipfile.ZipFile(path)
    for n in sorted(x for x in Z.namelist() if x.endswith('.zip')):
        snap = re.search(r'\d{4}-\d\d-\d\d', n).group(); z = zipfile.ZipFile(io.BytesIO(Z.read(n)))
        for f in z.namelist():
            b = f.split('/')[-1].lower()
            if not b.endswith('.csv'): continue
            if 'healthcit' in b or 'healthdef' in b:
                h, R = table(raw(z.read(f))); c = col(h, *CCN); d = col(h, 'survey_date_output', 'survey date'); t = col(h, 'tag', 'deficiency tag number')
                s = col(h, 'scope', 'scope severity code'); k = col(h, 'standard', 'standard deficiency'); st = col(h, 'state', 'provider state'); nm = col(h, 'provname', 'provider name')
                here = collections.defaultdict(list)
                for x in R:
                    here[x[c], iso(x[d]), x[k][:1]].append((x[t].lstrip('0'), x[s])); names[x[c]] = (x[st], x[nm])
                for key, v in here.items(): insp[key] = (snap, sorted(set(v)))
                size[snap] = len(R)
            elif 'surveysummary' in b:
                h, R = table(raw(z.read(f))); c = col(h, *CCN); d = col(h, 'h_survey_date', 'health survey date'); st = col(h, 'state', 'provider state'); nm = col(h, 'provname', 'provider name')
                for x in R:
                    if x[d]: std.add((x[c], iso(x[d])))
                    names.setdefault(x[c], (x[st], x[nm]))
            elif 'penalties' in b:
                h, R = table(raw(z.read(f))); c = col(h, *CCN); d = col(h, 'pnlty_date', 'penalty date'); t = col(h, 'pnlty_type', 'penalty type'); a = col(h, 'fine_amt', 'fine amount')
                here = collections.defaultdict(list)
                for x in R:
                    if x[t] == 'Fine': here[x[c], iso(x[d])].append(float(x[a] or 0))
                for key, v in here.items(): pen[key] = (snap, v)
    return insp, std, pen, names, size
def current():
    def rd(n):
        seen = set()
        for x in csv.DictReader(open(f'{NOW}/{n}_Nov2026.csv', newline='', encoding='utf-8-sig')):
            k = tuple(x.values())
            if k not in seen: seen.add(k); yield x
    I = 'CMS Certification Number (CCN)'; hit = collections.defaultdict(set); num = collections.Counter(); state = {}
    newest = collections.defaultdict(str); std = collections.defaultdict(dict); tags = collections.defaultdict(set); cats = collections.defaultdict(set); harm = collections.defaultdict(list)
    for x in rd('NH_ProviderInfo'):
        c = x[I]; state[c] = x['State']
        if x['Chain ID'].strip(): hit['R017'].add(c)
        if x['Special Focus Status'] == 'SFF': hit['R020a'].add(c)
        if x['Special Focus Status'] == 'SFF Candidate': hit['R020b'].add(c)
    for x in rd('NH_SurveyDates'):
        c = x[I]
        if c in state: newest[state[c]] = max(newest[state[c]], x['Survey Date'])
        if x['Type of Survey'] == 'Health Standard': std[c][x['Survey Cycle']] = x['Survey Date']
    for x in rd('NH_HealthCitations'):
        c, g, d, t = x[I], x['Scope Severity Code'], x['Survey Date'], x['Deficiency Tag Number'].lstrip('0')
        tags[c, d].add(t)
        if t == '600' and g and g in 'ABCDEF': hit['R001'].add(c); num['R001 citations ' + x['State']] += 1
        if g and g in 'GHIJKL': hit['R002'].add(c); harm[c].append(d)
        if g and g in 'JKL': hit['R013'].add(c)
        if x['Deficiency Corrected'] == 'Deficient, Provider has no plan of correction': hit['R003'].add(c)
        if x['Standard Deficiency'] == 'Y': cats[c, d].add(x['Deficiency Category'])
    for (c, d), t in tags.items():
        if {'600', '609'} <= t: hit['R000'].add(c)
    for x in rd('NH_FireSafetyCitations'):
        if x['Scope Severity Code'] and x['Scope Severity Code'] in 'GHIJKL': hit['R011'].add(x[I])
    fined = collections.defaultdict(list); anyp = set()
    for x in rd('NH_Penalties'):
        anyp.add(x[I])
        if x['Penalty Type'] == 'Fine': fined[x[I]].append((x['Penalty Date'], float(x['Fine Amount'] or 0)))
    for c, v in harm.items():
        if c not in anyp and max(v) >= '2023-11-18': hit['R004'].add(c)
    for c, v in std.items():
        a, b = v.get('2'), v.get('1')
        if b and plus15(b) < newest[state.get(c, '')]: hit['R007'].add(c)
        if a and b:
            if a >= '2022-01-01' and b > plus15(a): hit['R006'].add(c)
        v = sorted(set(v.values())) + ['9999-12-31']
        for a, b, z in zip(v, v[1:], v[2:]):
            if not cats[c, a] & cats[c, b]: continue
            f1 = sorted((d, m) for d, m in fined[c] if a <= d < b and m > 0); f2 = sorted((d, m) for d, m in fined[c] if b <= d < z and m > 0)
            if f1 and f2:
                if f2[0][1] < f1[-1][1]: hit['R005'].add(c)
                if sum(m for _, m in f2) < sum(m for _, m in f1): hit['R005t'].add(c)
    return {k: sorted(v) for k, v in hit.items()}, dict(num), state
if __name__ == '__main__':
    with Pool(4) as p:
        cur = p.apply_async(current); parts = p.map(year_zip, sorted(glob.glob(f'{ARC}/nursing-homes_annual_*.zip')), chunksize=1); hit, num, state = cur.get()
    insp, std, pen, names = {}, set(), {}, {}
    for a, b, c, n, _ in parts:      # parts run oldest to newest, so a later listing replaces an earlier one
        insp.update(a); std |= b; pen.update(c); names.update(n)
    Y = collections.defaultdict(lambda: collections.defaultdict(set)); both = collections.defaultdict(set)
    for (c, d, k), (snap, rows) in insp.items():
        y = d[:4]
        for t, g in rows:
            if g and g in 'GHIJKL': Y['Y002'][y].add(c)
            if g and g in 'JKL': Y['Y013'][y].add(c)
            both[c, d].add(t)
    for (c, d), t in both.items():
        if {'600', '609'} <= t: Y['Y000'][d[:4]].add(c)
    per = collections.defaultdict(list)
    for c, d in sorted(std): per[c].append(d)
    for c, v in per.items():
        for a, b in zip(v, v[1:]):
            if b > plus15(a): Y['Y006'][b[:4]].add(f'{c} {a} {b}')
    F = collections.defaultdict(lambda: [0, 0.0, set()])
    for (c, d), (s, v) in pen.items(): f = F[d[:4]]; f[0] += len(v); f[1] += sum(v); f[2].add(c)
    json.dump({'current': hit, 'numbers': num, 'state': state, 'yearly': {m: {y: sorted(v) for y, v in sorted(q.items())} for m, q in Y.items()},
               'fines': {y: [f[0], round(f[1], 2), len(f[2])] for y, f in sorted(F.items())}, 'inspections_by_year': dict(sorted(collections.Counter(d[:4] for c, d in std).items()))}, open(f'{OUT}/up.json', 'w'))
    print('current', {k: len(v) for k, v in sorted(hit.items())})
    for m, q in Y.items(): print(m, {y: len(v) for y, v in sorted(q.items())})
    print('fines', {y: (f[0], round(f[1]), len(f[2])) for y, f in sorted(F.items())}); print('standard inspections', dict(sorted(collections.Counter(d[:4] for c, d in std).items())))
