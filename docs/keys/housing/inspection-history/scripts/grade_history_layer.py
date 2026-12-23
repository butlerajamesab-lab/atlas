#!/usr/bin/env python3
"""Grade the inspection history layer of one bundle against US_HOUSING_INSPECTION_HISTORY_KEY_v0.2. Written apart from the builder: it imports nothing from it, and counts again from the sealed records.

Usage: python3 -I grade_history_layer.py <bundle> <reference.json from make_reference.py> <inputs folder> [--replay <bundle>] [--public <html>] [--admin <html>] [--json <out>]
Everything outside the layer is held by split_history_layer.py."""
import argparse, collections, glob, hashlib, html, json, os, re, subprocess, sys
A = argparse.ArgumentParser(); [A.add_argument(x) for x in ('bundle', 'ref', 'inputs', '--replay', '--public', '--admin', '--json')]; a = A.parse_args()
HERE = os.path.dirname(os.path.abspath(__file__)); B = a.bundle
J = lambda *p: json.load(open(os.path.join(*p), encoding='utf-8')); sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
KEY = J(HERE, '..', 'US_HOUSING_INSPECTION_HISTORY_KEY_v0.2.json'); REF = J(a.ref)
D = {n: J(B, 'data', n + '.json') for n in ('records', 'findings', 'documents', 'quotes', 'law', 'gaps', 'cross_vector', 'slim_index', 'entities')}; M = J(B, 'manifest.json'); ST = M['scope']['state']; K = KEY['by_state'][ST]
P = 'export.housing.'; TWO, LOW, LTH = (P + x for x in ('two_successive_scores_under_60', 'latest_december_score_30_or_less', 'life_threatening_letter_on_two_or_more_inspections'))
OUT = []
def item(i, what, bad, n=None):
    bad = [x for x in bad if x]; OUT.append({'item': i, 'what': what, 'result': 'FAIL' if bad else 'PASS', 'tested': n, 'found': len(bad), 'first': [str(x)[:300] for x in bad[:4]]})
H = [r for r in D['records'] if r['stream'] == 'hud_mf_inspection_history']; byid = {r['record_id']: r for r in D['records']}; dn = {x['doc_id']: os.path.basename(x['file_name']) for x in D['documents']}
L = M.get('inspection_history_layer', {})
item('H01', 'the manifest names the key and the module by its fingerprint, and the three files are the ones the key pins', [
    L.get('answer_key') != f"{KEY['key_id']} v{KEY['key_version']}", L.get('module', {}).get('sha256') != sha(os.path.join(HERE, '../../../../../export-format/tools/housing_inspection_history.py')),
    *(s not in dn for s in (KEY['sources']['excel']['sha256'], KEY['sources']['pdf']['sha256'], '07dcf8610cf54f3fc595a0b4d1ba18ea95ebadb7cbc8afbcad53cdd337603875'))])
by = collections.defaultdict(list)
for r in H: by[r['fields']['property_id']].append(r)
X, F = REF['excel'], REF['pdf']
ids = {p for p in X if REF['excel_state'][p] == ST} | {p for p in F if p not in X and REF['pdf_state'][p] == ST}
item('H02', 'the properties carried are exactly the ones either edition lists for this state', [('missing', sorted(ids - set(by))[:4]) if ids - set(by) else 0, ('extra', sorted(set(by) - ids)[:4]) if set(by) - ids else 0], len(ids))
rows = lambda r: [(x['RELEASE_DATE'], x['HUD_PUBLISHED_POINTS']) for x in r['fields']['inspections']]
whole = lambda r: [list(x) for x in rows(r) if x[0] and x[1]]
bad = []; differ = []
for p in sorted(ids & set(by)):
    x, f = X.get(p), F.get(p); x, f = ([list(t) for t in v] if v is not None else None for v in (x, f))
    got = {r['fields']['listed_in']: r for r in by[p]}
    if x is not None and f is not None and x != f:
        differ.append(p); e = next((r for k, r in got.items() if k.startswith('Excel edition (')), None); q = next((r for k, r in got.items() if k.startswith('PDF edition (')), None)
        bad.append(not (e and q and len(got) == 2 and whole(e) == x and whole(q) == f) and (p, 'the two editions are not both shown as printed'))
    else:
        w = 'Excel and PDF editions' if x is not None and f is not None else 'Excel edition only' if x is not None else 'PDF edition only'
        bad.append(not (len(by[p]) == 1 and w in got and whole(got[w]) == (x if x is not None else f)) and (p, w, [whole(r) for r in by[p]], x, f))
        blank = REF['without_score_or_date'].get(p, [])
        n = [t for t in rows(by[p][0]) if not (t[0] and t[1])]
        bad.append(sorted(t[0] for t in n) != sorted(blank) and (p, 'inspections without a score', n, blank))
item('H03', 'each record prints the inspections as its edition does, letters included, newest first, and an inspection without a score stays blank', bad, len(ids))
order = [r['fields']['property_id'] for r in H if len(rows(r)) > 1 and [t[0] for t in rows(r)] != sorted((t[0] for t in rows(r)), reverse=True)]
item('H04', "inspections stand in order of HUD's date", order, len(H))
FIELDS = {'property_id', 'PROPERTY_NAME', 'CITY', 'listed_in', 'has_active_financing_ind', 'has_active_assistance_ind', 'inspections'}
item('H05', 'records carry only the allowed fields, under the HUD property ID', [set(r['fields']) - FIELDS or r['entity_id'] != 'hud_property:' + r['fields']['property_id'] or {k for x in r['fields']['inspections'] for k in x} - {'INSPECTION_ID', 'HUD_PUBLISHED_POINTS', 'RELEASE_DATE'} for r in H], len(H))
# totals: the key, and again from the sealed records
T = {t['id']: t for t in M['totals']}; val = lambda s: int(re.match(r'\d+', s)[0]); z = lambda v: v or 0
S8 = {r['fields']['property_id'] for r in D['records'] if r['stream'] == 'hud_mf_property'}
one = {p: whole(v[0]) for p, v in by.items() if p not in differ}
def succ(p):
    s = one[p]
    if len(s) < 2 or val(s[0][1]) >= 60 or val(s[1][1]) >= 60: return None
    return not any(not (t[0] and t[1]) and (not t[0] or s[1][0] <= t[0] <= s[0][0]) for t in rows(by[p][0]))
num = lambda ps: sorted(ps, key=int); two = num(p for p in one if succ(p)); opn = num(p for p in one if succ(p) is False)
low = num(p for p in one if one[p] and val(one[p][0][1]) <= 30); let = lambda s: bool(re.search('[abc]', s))
c2 = num(p for p in one if sum('c' in t[1] for t in one[p]) > 1)
def split(t, k): return T.get(t, {}).get('split', {}).get(k, 'absent')
k1, k3, k4, k5, k6 = (K[f'T10{i}'] for i in (1, 3, 4, 5, 6)); cmp = []
def eq(what, got, *want):
    for w in want: cmp.append(got != w and (what, 'printed', got, 'expected', w))
v = lambda t: T.get(t, {}).get('value', 'absent')
eq('T101', v('T101'), k1['properties'], len(by))
for k in ('in_both_and_equal', 'excel_only', 'pdf_only', 'on_section_8_file', 'inspections_counted'): eq('T101 ' + k, split('T101', k), k1[k])
eq('T101 blanks', split('T101', 'entries_without_points_or_date'), k1['entries_without_score_or_date']); eq('T101 differ', split('T101', 'editions_differ'), z(k1['editions_differ']), z(num(differ))); eq('T101 inspections', split('T101', 'inspections_counted'), sum(map(len, one.values())))
eq('T102', v('T102'), K['T102'], [len(one), sum(len(s) > 1 for s in one.values()), sum(len(s) > 2 for s in one.values())])
eq('T103', v('T103'), k3['value'], len(two)); eq('T103 ids', T.get('T103', {}).get('property_ids'), k3['property_ids'], two); eq('T103 s8', split('T103', 'on_section_8_file'), k3['on_section_8_file'])
eq('T103 not known', split('T103', 'not_known_inspection_without_points_between'), z(k3['not_known_unscored_inspection_between']), z(opn)); eq('T103 letters', split('T103', 'letters'), z(k3['letters']))
eq('T103 years', split('T103', 'year_of_latest'), z('; '.join(f'{y}: {c}' for y, c in sorted(k3['year_of_latest'].items()))))
eq('T104', v('T104'), [k4['under_60'], k4['at_or_below_30']], [sum(bool(s) and val(s[0][1]) < 60 for s in one.values()), len(low)]); eq('T104 ids', T.get('T104', {}).get('property_ids'), k4['property_ids_at_or_below_30'], low)
for k, w in (('at_or_below_30_on_section_8_file',) * 2, ('newest_listed_inspection_has_no_points', 'newest_listed_inspection_has_no_score')): eq('T104 ' + k, split('T104', k), k4[w])
eq('T105', v('T105'), [k5['letter_c_at_least_once'], k5['letter_c_twice_or_more']], [sum(any('c' in t[1] for t in s) for s in one.values()), len(c2)])
eq('T105 asterisk', split('T105', 'smoke_detector_mark_at_least_once'), k5['asterisk_at_least_once'], sum(any('*' in t[1] for t in s) for s in one.values()))
eq('T105 none', split('T105', 'no_letter_on_any_inspection'), k5['no_letter_on_any'], sum(bool(s) and not any(let(t[1]) for t in s) for s in one.values()))
eq('T106', v('T106'), [k6['april_properties'], k6['not_listed_in_december'], k6['newer_inspection']]); eq('T106 same date', split('T106', 'same_date_other_points'), z(k6['same_date_other_score']))
for k in ('was_60_or_more_now_under_60', 'was_under_60_now_60_or_more'): eq('T106 ' + k, split('T106', k), k6[k])
eq('T106 april low', split('T106', 'at_30_or_less_in_april_and_latest_in_december'), z({p: f'{x[0]} on {x[1]}' if x else 'editions differ' if p in differ else 'not listed in December' for p, x in k6['april_30_or_less'].items()}))
item('H06', "totals T101 to T106 equal the key's, and those that can be are counted again from the sealed records", cmp, len(cmp))
fd = {f['definition_id']: f for f in D['findings']}; con = collections.defaultdict(set); bad = []
for r in D['records']:
    if r['stream'] == 'hud_mf_contract': con[r['fields']['property_id']].add(r['record_id'])
sx = {f['finding_id']: f for f in D['slim_index']['findings']}; single = set()
for d, ps, c in ((TWO, two, 1), (LOW, low, 1), (LTH, c2, 0)):
    f = fd.get(d)
    if not ps or not f: bad.append(bool(ps) != bool(f) and (d, 'present', bool(f), 'count', len(ps))); continue
    want = {r['record_id'] for p in ps for r in by[p]} | (set().union(*(con[p] for p in ps)) if c else set())
    bad += [f['count'] != len(ps) and (d, f['count'], len(ps)), set(f['record_ids']) != want and (d, 'records differ'), not re.match(rf'{len(ps)} ', f['statement']) and (d, 'statement does not open with its count'),
            (f['visibility'] == 'admin') != (len(want) == 1) and (d, 'visibility', f['visibility'], len(want)), sx[f['finding_id']]['visibility'] != f['visibility'] and (d, 'index visibility'), f['kinds'] != ['documented_anomaly'] and (d, f['kinds'])]
    if d != LTH: bad += [p not in f['statement'] and (d, p, 'not named') for p in ps] + [(one[p][0][1] + ' on ' + one[p][0][0]) not in f['statement'] and (d, p, 'its score and date are not printed') for p in ps]
    if len(want) == 1: single.add(d)
item('H07', 'each finding is there exactly when its count is above 0, holds the right properties and records, and is admin only when it rests on one record', bad, 3)
CELL = "HUD's published scores for up to three inspections, newest first, each with HUD's Release Date (HUD file dated December 1, 2026)"; bad = []; n = 0
for r in D['cross_vector']:
    if r.get('view') != 'property': continue
    n += 1; p = r['property_id']; c = [x for x in r['cells'] if x['field'] == CELL]; hs = by.get(p, [])
    if len(c) != 1: bad.append((p, len(c), 'cells')); continue
    c = c[0]; bad += [set(c['record_ids']) != {h['record_id'] for h in hs} and (p, 'records'), c['visibility'] != 'public' and (p, 'visibility'), bool(c['value']) != bool(hs) and (p, 'value'), not hs and 'not listed' not in c['blank_reason'] and (p, c['blank_reason'])]
    bad += [f"{s or 'no score printed'} ({d or 'no date printed'})" not in (c['value'] or '') and (p, d, s) for h in hs for d, s in rows(h)]
    bad.append(set(r['in_findings']) & {TWO, LOW, LTH} != {d for d, ps in ((TWO, two), (LOW, low), (LTH, c2)) if p in ps} and (p, 'in_findings'))
item('H08', "the grid shows every property's inspections with their dates, or says it is not listed", bad, n)
nrm = lambda t: re.sub(r'\s+', ' ', t).strip(); fr = nrm(subprocess.run(['pdftotext', os.path.join(a.inputs, 'law/FR-2012-08-09_77FR47708.pdf'), '-'], capture_output=True, check=True).stdout.decode())
q = [x for x in D['quotes'] if dn.get(x['doc_id']) == 'FR-2012-08-09_77FR47708.pdf']; law = [x for x in D['law'] if x['cite'] == '77 FR 47708']
item('H09', "the notice's words on the letters are quoted exactly, and the rule is quoted once as may and once as shall", [len(q) != 2 and len(q), len(law) != 1 and 'law row', *(nrm(x['quote_text']) not in fr and x['quote_text'][:80] for x in q), *(w not in ' '.join(x['quote_text'] for x in D['quotes']) and w for w in ('may be referred to HUD', 'shall be automatically referred', "a letter is added to the project score (a, b, or c)"))], len(q))
gt = [g['required_item'] for g in D['gaps']]
item('H10', 'the gaps say what is not held: public housing and older inspections, whether HUD referred any, and the editions that differ', [not any('public housing' in g and 'older than the last three' in g for g in gt) and 'older', not any(g.startswith('Whether HUD referred any property on its December 1, 2026') for g in gt) and 'referral',
    bool(differ) != any('Excel and PDF editions' in g for g in gt) and 'editions', *(not any('Excel and PDF editions' in g and p in g for g in gt) and p for p in differ), any("can't be tested: the published file holds one inspection" in g for g in gt) and 'the old gap is still there'])
rep = {os.path.basename(f): open(f, encoding='utf-8').read() for f in glob.glob(os.path.join(B, 'report/*.md'))}; allr = '\n'.join(rep.values())
item('H11', "the reports carry the key's words", [w for w in ("HUD's published score", 'December 1, 2026', 'may be referred', 'a score with no letter does not say whether hazards were found', 'which dates are old', 'each score carries the date') if w.lower() not in allr.lower()] + [not re.search(r'whether HUD referred (any of them|it) is not in the file', allr, re.I) and 'referral line'])
pages = {k: html.unescape(re.sub(r'<[^>]+>', ' ', open(f, encoding='utf-8').read())) for k, f in (('public', a.public), ('admin', a.admin)) if f}
mine = [l for l in allr.split('\n') if 'December 1, 2026' in l or re.search(r'T10[1-6]\b', l) or 'letter c' in l]
mine += [f['statement'] for d, f in fd.items() if d in (TWO, LOW, LTH)] + [x for d, f in fd.items() if d in (TWO, LOW, LTH) for x in f['not_shown']]
item('H12', 'no line of the layer claims a change for better or worse, an average, a rank, a penalty, or that no letter means no hazard, and no code is printed as text',
     [(w[0], l[:160]) for l in mine for w in [re.search(r'\b(improv\w+|worsen\w+|declin\w+|trend\w*|averag\w+|worst|best|ranked|penalt\w+|fined|clean|cleared|violat\w+|ruling)\b', l, re.I)] if w] + [('braces', m[0]) for t in [*rep.values(), *pages.values()] for m in [re.search(r"\{'?[a-z_]+'? (if|for)\b.{0,40}", t)] if m], len(mine))
syn = rep['00-synopsis.md']; bad = []
for d in (TWO, LOW, LTH):
    f = fd.get(d)
    if f: bad.append((f"[F:{f['finding_id'][:12]}]" in syn) == (d in single) and (d, 'synopsis line', 'single' if d in single else 'missing'))
bad += [f"up to three inspections for each of {len(by):,} " not in syn and 'the count of properties', 'dated April 8, 2026 hold one inspection per property' not in syn and 'the April line', not two and 'no ' not in syn.split('In that file')[1][:20] and 'a counted 0 is not said' if 'In that file' in syn else (not two and 'a counted 0 is not said')]
item('H13', 'the synopsis has the layer in plain words, says a counted 0 where it is one, and leaves out a finding resting on one record', bad)
bad = []; n = 0
for k, f in (('public', a.public), ('admin', a.admin)):
    if not f: continue
    raw = open(f, encoding='utf-8').read(); n += 1
    bad.append(f"up to three inspections for each of {len(by):,} " not in pages[k] and (k, 'cover line'))
    for d, ps in ((TWO, two), (LOW, low), (LTH, c2)):
        m = re.search(rf"<table class='ents' data-finding='{re.escape(d)}' data-rows='(\d+)'>(.*?)</table>", raw, re.S); show = bool(ps) and not (k == 'public' and d in single)
        if not show: bad.append(m and (k, d, 'printed')); continue
        if not m: bad.append((k, d, 'no table')); continue
        got = re.findall(r"<tr><td>(80\d{7})</td>", m[2]); bad += [got != ps and (k, d, 'IDs or their order', got[:3], ps[:3]), int(m[1]) != len(ps) and (k, d, m[1])]
        bad += [f'{s} on {t}' not in m[2] and (k, d, p, s, t) for p in ps for t, s in one[p]]
item('H14', 'both readable editions list each finding by property ID with every score and date, and the public one leaves out a finding resting on one record', bad, n)
u60 = num(p for p in one if one[p] and val(one[p][0][1]) < 60); sec = rep['01-record.md'].split('December 1, 2026 file is under 60, in property ID order')[-1].split('\n## ')[0]
item('H15', 'report 01 lists every property whose latest score is under 60, in ID order', [re.findall(r'^\| (80\d{7}) \|', sec, re.M) != u60 and ('listed', len(re.findall(r'^\| (80\d{7}) \|', sec, re.M)), 'expected', len(u60))], len(u60))
if a.replay: item('H16', 'the same inputs in another folder give the same seal', [open(os.path.join(B, 'SHA256SUMS')).read() != open(os.path.join(a.replay, 'SHA256SUMS')).read() and 'differs'])
fail = [x for x in OUT if x['result'] == 'FAIL']
if a.json: json.dump({'state': ST, 'key': f"{KEY['key_id']} v{KEY['key_version']}", 'seal': sha(os.path.join(B, 'SHA256SUMS')), 'passed': len(OUT) - len(fail), 'of': len(OUT), 'items': OUT}, open(a.json, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print(f'{ST} history layer {len(OUT) - len(fail)}/{len(OUT)}')
for x in fail: print('  FAIL', x['item'], x['what'], x['found'], x['first'])
sys.exit(bool(fail))
