"""Second recount, written apart from recount_v1.py: python-calamine for the Excel edition, pdftotext -raw read as a stream of words for the PDF edition, the PDF's own state heading for
properties only it lists. Gives every state's totals T101 to T106 for the key.
usage: python3 -I recount_v2.py <MF-Inspection-Report.xls> <raw text of the PDF> <april file> <section 8 property file> <out.json>"""
import collections, datetime, json, re, sys
from python_calamine import CalamineWorkbook
NAMES = dict(x.split(':') for x in ('ALABAMA:AL|ALASKA:AK|ARIZONA:AZ|ARKANSAS:AR|CALIFORNIA:CA|COLORADO:CO|CONNECTICUT:CT|DELAWARE:DE|DISTRICT OF COLUMBIA:DC|FLORIDA:FL|GEORGIA:GA|GUAM:GU|HAWAII:HI|IDAHO:ID|'
 'ILLINOIS:IL|INDIANA:IN|IOWA:IA|KANSAS:KS|KENTUCKY:KY|LOUISIANA:LA|MAINE:ME|MARYLAND:MD|MASSACHUSETTS:MA|MICHIGAN:MI|MINNESOTA:MN|MISSISSIPPI:MS|MISSOURI:MO|MONTANA:MT|NEBRASKA:NE|NEVADA:NV|'
 'NEW HAMPSHIRE:NH|NEW JERSEY:NJ|NEW MEXICO:NM|NEW YORK:NY|NORTH CAROLINA:NC|NORTH DAKOTA:ND|OHIO:OH|OKLAHOMA:OK|OREGON:OR|PENNSYLVANIA:PA|RHODE ISLAND:RI|SOUTH CAROLINA:SC|'
 'SOUTH DAKOTA:SD|TENNESSEE:TN|TEXAS:TX|UTAH:UT|VERMONT:VT|VIRGIN ISLANDS:VI|VIRGINIA:VA|WASHINGTON:WA|WEST VIRGINIA:WV|WISCONSIN:WI|WYOMING:WY|NORTHERN MARIANAS ISLANDS:MP|MARIANAS ISLANDS:MP|N MARIANAS:MP|PUERTO RICO:PR').split('|'))
SCORE, DATE = re.compile(r'^\d{1,3}[abc]?\*?$'), re.compile(r'^\d{1,2}/\d{1,2}/\d{4}$')
def text(v):
    if isinstance(v, float) and v.is_integer(): return str(int(v))
    return '' if v is None else str(v).strip()
def as_date(v):
    if isinstance(v, datetime.datetime): return v.date().isoformat()
    if isinstance(v, datetime.date): return v.isoformat()
    if isinstance(v, float) and v > 0: return (datetime.date(1899, 12, 30) + datetime.timedelta(days=int(v))).isoformat()
    return None
grid = CalamineWorkbook.from_path(sys.argv[1]).get_sheet_by_index(0).to_python(); H = [text(x) for x in grid[0]]
X, blanks, XST = {}, collections.defaultdict(list), {}   # blanks: the date of each listed inspection with no score ('' where no date is printed either)
for row in grid[1:]:
    d = dict(zip(H, row)); p = text(d['REMS Property Id']); L = []
    for n in '123':
        i, s, w = text(d['Inspection Id ' + n]), text(d['Inspection Score' + n]), as_date(d['Release Date ' + n])
        if i and SCORE.match(s) and w: L.append((w, s))
        elif i: blanks[p].append(w or '')
    assert p not in X; X[p], XST[p] = sorted(L, key=lambda t: t[0], reverse=True), text(d['state_code'])
lines = [l.strip() if l.strip() not in ('Puerto', 'Rico') else l.strip().upper() for l in open(sys.argv[2], encoding='utf-8', errors='replace')]
F, FST, st, i, odd = {}, {}, None, 0, collections.Counter()
while i < len(lines):
    one, two = lines[i], (lines[i] + ' ' + lines[i + 1]) if i + 1 < len(lines) else ''
    three = two + ' ' + lines[i + 2] if i + 2 < len(lines) else ''
    if three in NAMES: st = NAMES[three]; i += 3; continue
    if two in NAMES: st = NAMES[two]; i += 2; continue
    if one in NAMES: st = NAMES[one]; i += 1; continue
    m = re.match(r'^(80\d{7})\b(.*)$', one)
    if not m: i += 1; continue
    words, j = m[2].split(), i + 1
    while j < len(lines) and not re.match(r'^80\d{7}\b', lines[j]) and 'REMS Prop Inspection' not in lines[j] and not lines[j].startswith(('state_name_text', 'Inspection Scores Release')) : words += lines[j].split(); j += 1
    L = [(datetime.datetime.strptime(words[k + 1], '%m/%d/%Y').date().isoformat(), words[k]) for k in range(len(words) - 1) if SCORE.match(words[k]) and DATE.match(words[k + 1])]
    if m[1] not in X: blanks[m[1]] += [datetime.datetime.strptime(words[k], '%m/%d/%Y').date().isoformat() for k in range(len(words)) if DATE.match(words[k]) and not (k and SCORE.match(words[k - 1]))]
    assert m[1] not in F; F[m[1]], FST[m[1]] = sorted(L, key=lambda t: t[0], reverse=True), st
    i = j
odd['pdf heading differs from excel state'] = sum(FST[p] != XST[p] for p in set(F) & set(X))
wb = lambda f: CalamineWorkbook.from_path(f).get_sheet_by_index(0).to_python()
g = wb(sys.argv[3]); h = [text(x) for x in g[0]]; A = {}
for r in g[1:]:
    d = dict(zip(h, r)); A[text(d['PROPERTY_ID'])] = (d['STATE_NAME'].strip(), int(float(d['INSPECTION_SCORE'])), as_date(d['INSPECTION_DATE']))
g = wb(sys.argv[4]); h = [text(x) for x in g[0]]; S8 = {text(r[h.index('property_id')]) for r in g[1:]}
val = lambda s: int(s.rstrip('abc*').rstrip('abc'))
out = {}
for ST in sorted(set(XST.values()) | {s for s in FST.values() if s}):
    ids = {p for p in X if XST[p] == ST} | {p for p in F if p not in X and FST[p] == ST}
    differ = {p for p in ids if p in X and p in F and X[p] != F[p]}
    S = {p: (X[p] if p in X else F[p]) for p in ids - differ}
    two = sorted((p for p in S if len(S[p]) > 1 and val(S[p][0][1]) < 60 and val(S[p][1][1]) < 60), key=int)
    # an inspection listed without a score between the two (or without a date) leaves open whether they are successive: not known, never counted
    open_ = [p for p in two if any(not d or S[p][1][0] <= d <= S[p][0][0] for d in blanks[p])]; two = [p for p in two if p not in open_]
    newer = [p for p in S if S[p] and any(d and d > S[p][0][0] for d in blanks[p])]
    low = sorted((p for p in S if S[p] and val(S[p][0][1]) <= 30), key=int)
    let = lambda x: any(c in x for c in 'abc')
    ap = {p: a for p, a in A.items() if a[0] == ST}
    nw = {p for p in ap if p in S and S[p] and S[p][0][0] > ap[p][2]}
    out[ST] = {
     'T101': {'properties': len(ids), 'in_both_and_equal': len([p for p in ids if p in X and p in F]) - len(differ), 'excel_only': len([p for p in ids if p not in F]), 'pdf_only': len([p for p in ids if p not in X]),
             'editions_differ': sorted(differ, key=int), 'on_section_8_file': len(ids & S8), 'inspections_counted': sum(map(len, S.values())), 'entries_without_score_or_date': sum(len(blanks[p]) for p in ids)},
     'T102': [len(S), sum(len(v) > 1 for v in S.values()), sum(len(v) > 2 for v in S.values())],
     'T103': {'value': len(two), 'on_section_8_file': len(set(two) & S8), 'property_ids': two, 'not_known_unscored_inspection_between': open_,
             'letters': dict(sorted(collections.Counter('both with letters' if let(S[p][0][1]) and let(S[p][1][1]) else 'neither with letters' if not let(S[p][0][1]) and not let(S[p][1][1]) else 'one of each' for p in two).items())),
             'year_of_latest': dict(sorted(collections.Counter(S[p][0][0][:4] for p in two).items()))},
     'T104': {'under_60': sum(bool(v) and val(v[0][1]) < 60 for v in S.values()), 'at_or_below_30': len(low), 'at_or_below_30_on_section_8_file': len(set(low) & S8), 'property_ids_at_or_below_30': low, 'newest_listed_inspection_has_no_score': len(newer)},
     'T105': {'letter_c_at_least_once': sum(any('c' in x[1] for x in v) for v in S.values()), 'letter_c_twice_or_more': sum(sum('c' in x[1] for x in v) > 1 for v in S.values()),
             'asterisk_at_least_once': sum(any('*' in x[1] for x in v) for v in S.values()), 'no_letter_on_any': sum(bool(v) and not any(let(x[1]) for x in v) for v in S.values())},
     'T106': {'april_properties': len(ap), 'not_listed_in_december': len([p for p in ap if p not in X and p not in F]), 'newer_inspection': len(nw), 'was_60_or_more_now_under_60': sum(ap[p][1] >= 60 and val(S[p][0][1]) < 60 for p in nw),
             'was_under_60_now_60_or_more': sum(ap[p][1] < 60 and val(S[p][0][1]) >= 60 for p in nw),
             'same_date_other_score': sorted((p for p in ap if p in S and any(w == ap[p][2] and val(s) != ap[p][1] for w, s in S[p])), key=int),
             'april_30_or_less': {p: ([S[p][0][1], S[p][0][0]] if p in S and S[p] else None) for p in sorted(ap, key=int) if ap[p][1] <= 30}}}
nat = {'excel_properties': len(X), 'pdf_properties': len(F), 'union': len(set(X) | set(F)), 'pdf_only_without_state': sum(FST[p] is None for p in F), **odd}
json.dump({'national': nat, 'by_state': out}, open(sys.argv[5], 'w'), indent=1)
S_ = lambda f: sum(f(v) for v in out.values())
print(nat, len(out)); print('settled', S_(lambda v: v['T102'][0]), 'two+', S_(lambda v: v['T102'][1]), 'three', S_(lambda v: v['T102'][2]), 'two<60', S_(lambda v: v['T103']['value']), 's8', S_(lambda v: v['T103']['on_section_8_file']), '<60', S_(lambda v: v['T104']['under_60']), '<=30', S_(lambda v: v['T104']['at_or_below_30']),
  'c', S_(lambda v: v['T105']['letter_c_at_least_once']), 'between', [v['T103']['not_known_unscored_inspection_between'] for v in out.values() if v['T103']['not_known_unscored_inspection_between']], 'newer blank', S_(lambda v: v['T104']['newest_listed_inspection_has_no_score']), 'blank slots', S_(lambda v: v['T101']['entries_without_score_or_date']), 'cc', S_(lambda v: v['T105']['letter_c_twice_or_more']), '*', S_(lambda v: v['T105']['asterisk_at_least_once']), 'none', S_(lambda v: v['T105']['no_letter_on_any'])); print('WA', json.dumps(out['WA'])); print({k: v['T101'] for k, v in out.items() if k in ('GU', 'MP', 'PR', 'VI', 'AS')})
