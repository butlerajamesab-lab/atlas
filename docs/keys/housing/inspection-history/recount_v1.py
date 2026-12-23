"""Independent recount of HUD's December 1, 2026 multifamily inspection file, read from both editions HUD published.
usage: python3 -I recount_v1.py MF-Inspection-Report.xls MF-Inspection-Report.txt(pdftotext -layout) april.xlsx sec8_properties.xlsx out.json"""
import sys, re, json, collections, datetime, xlrd, openpyxl
C = collections.Counter
num = lambda s: int(re.match(r'\d+', s)[0])
def cell(v): return str(int(v)) if isinstance(v, float) else str(v).strip()
def excel():
    b = xlrd.open_workbook(sys.argv[1]).sheets()[0]; P = {}; out = C()
    for r in range(1, b.nrows):
        v = b.row_values(r); ins = []
        for k in (3, 6, 9):
            if not cell(v[k]): continue
            out['inspection_slots'] += 1
            s = cell(v[k + 1])
            if not re.match(r'\d+[abc]?\*?$', s) or not isinstance(v[k + 2], float): out['slots_without_score_or_date'] += 1; continue
            ins.append(((datetime.date(1899, 12, 30) + datetime.timedelta(int(v[k + 2]))).isoformat(), s))
        P[cell(v[0])] = (cell(v[15]), sorted(ins, reverse=True))
    return P, out
def pdf():
    P = {}; rx = re.compile(r'\b(80\d{7})\b(.*)$'); pr = re.compile(r'(?<![\d/])(\d{1,3}[abc]?\*?)\s+(\d{1,2}/\d{1,2}/\d{4})')
    for l in open(sys.argv[2], errors='replace'):
        m = rx.search(l)
        if m: P[m[1]] = sorted(((datetime.datetime.strptime(d, '%m/%d/%Y').date().isoformat(), s) for s, d in pr.findall(m[2])), reverse=True)
    return P
def flags(s):
    return {'two_or_more': len(s) > 1, 'three': len(s) == 3, 'latest_under_60': bool(s) and num(s[0][1]) < 60, 'latest_30_or_less': bool(s) and num(s[0][1]) <= 30,
            'latest_two_under_60': len(s) > 1 and num(s[0][1]) < 60 and num(s[1][1]) < 60, 'any_letter_c': any('c' in x[1] for x in s), 'any_asterisk': any('*' in x[1] for x in s)}
def sheet(path, cols):
    w = openpyxl.load_workbook(path, read_only=True).worksheets[0]; it = w.iter_rows(values_only=True); h = [str(c).lower() for c in next(it)]; ix = [h.index(c) for c in cols]
    return [[r[i] for i in ix] for r in it if r[ix[0]] is not None and str(r[ix[0]]).strip()]
X, xc = excel(); F = pdf()
A = {str(int(p)): (int(s), d.date().isoformat(), st) for p, s, d, st in sheet(sys.argv[3], ['property_id', 'inspection_score', 'inspection_date', 'state_name'])}
S8 = {str(int(r[0])): r[1] for r in sheet(sys.argv[4], ['property_id', 'state_code'])}
both = set(X) & set(F); same = {p for p in both if X[p][1] == F[p]}
state = lambda p: X[p][0] if p in X else (A[p][2] if p in A else S8.get(p, 'not known'))
def tally(ids, src):
    t = C(properties=len(ids))
    for p in ids:
        for k, v in flags(src(p)).items(): t[k] += v
    return dict(t)
R = {'excel': {'properties': len(X), **xc, **{k: v for k, v in tally(X, lambda p: X[p][1]).items() if k != 'properties'}}, 'pdf': tally(F, lambda p: F[p]),
     'editions': {'in_both': len(both), 'in_both_and_equal': len(same), 'in_both_and_different': len(both - same), 'excel_only': len(set(X) - set(F)), 'pdf_only': len(set(F) - set(X)), 'union': len(set(X) | set(F))},
     'different': {p: {'excel': X[p][1], 'pdf': F[p]} for p in sorted(both - same)}}
E = {p: (X[p][1] if p in X else F[p]) for p in (set(X) | set(F)) - (both - same)}
R['settled'] = tally(E, lambda p: E[p]); R['settled_on_section8'] = tally([p for p in E if p in S8], lambda p: E[p])
R['section8_properties'] = len(S8); R['section8_in_neither_edition'] = len(set(S8) - set(X) - set(F))
R['settled_by_state'] = {st: tally([p for p in E if state(p) == st], lambda p: E[p]) for st in sorted({state(p) for p in E})}
two = [p for p in E if flags(E[p])['latest_two_under_60']]
R['latest_two_by_scheme'] = dict(C('both NSPIRE-style (no letter)' if not re.search('[abc]', E[p][0][1] + E[p][1][1]) else 'both UPCS (letters)' if all(re.search('[abc]', x[1]) for x in E[p][:2]) else 'one of each' for p in two))
R['latest_two_by_year_of_latest'] = dict(sorted(C(E[p][0][0][:4] for p in two).items()))
c = C()
for p, (s, d, st) in A.items():
    if p not in E: c['april property not settled or not listed'] += 1; continue
    m = [x for x in E[p] if x[0] == d]
    c['same date, same score' if m and num(m[0][1]) == s else 'same date, other score' if m else 'april date not listed'] += 1
    if E[p] and E[p][0][0] > d: c['newer inspection than april file'] += 1; c['was 60 or more, now under 60'] += s >= 60 and num(E[p][0][1]) < 60; c['was under 60, now 60 or more'] += s < 60 and num(E[p][0][1]) >= 60
R['against_april_file'] = {'april_properties': len(A), **c}
json.dump(R, open(sys.argv[5], 'w'), indent=1); print(json.dumps({k: v for k, v in R.items() if k not in ('settled_by_state', 'different')}, indent=0)); print('WA', R['settled_by_state']['WA'], len(R['settled_by_state']), [k for k in R['settled_by_state'] if len(k) != 2])
