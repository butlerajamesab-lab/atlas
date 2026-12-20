"""Grade the national elder-care slices against ELDER_CARE_NATIONAL_KEY (written before any build).

usage: grade_national.py KEY RESULTS_TXT BUILDS_DIR WA_BASE WA_NEW READABLE_DIR
  RESULTS_TXT: one line per state from run_state.sh ("ST seal double_build_identical=yes checks_failed=...")
  BUILDS_DIR/<ST>/A: the sealed bundle; BUILDS_DIR/<ST>/chk.json: its end checks
  WA_BASE / WA_NEW: WA built by the builder before / after the national change
  READABLE_DIR/<st>-{public,admin}.html: the readable views
Prints one line per item and a summary. Shares no code with the builder.
"""
import hashlib, html, json, os, re, sys
KEY, RES, BD, WAB, WAN, RD = sys.argv[1:7]
k = json.load(open(KEY)); exp = k['expected_core_totals_by_state']
res = {}
for ln in open(RES):
    p = ln.split()
    if len(p) >= 4 and p[2].startswith('double_build_identical='):
        res[p[0]] = {'seal': p[1], 'same': p[2].split('=')[1], 'failed': p[3].split('=')[1]}
out = []
def item(i, ok, detail): out.append((i, ok, detail)); print(f"{'PASS' if ok else 'FAIL'} {i}: {detail}")
J = lambda *a: json.load(open(os.path.join(*a), encoding='utf-8'))
states = sorted(exp)
# N01
bad = []
for st in states:
    d = os.path.join(BD, st, 'A', 'data')
    if not os.path.isdir(d): bad.append(f'{st}: not built'); continue
    t = {x['id']: x['value'] for x in J(d, 'slim_index.json')['totals']}
    for tid, v in exp[st].items():
        if t.get(tid) != v: bad.append(f'{st} {tid} {t.get(tid)} != {v}')
item('N01', not bad, f'{len(states)} states, {sum(len(v) for v in exp.values())} totals' + ('' if not bad else '; ' + '; '.join(bad[:10])))
# N02 (check 9 reported separately: the protected-names list is Washington's, applied per Alexander's call)
bad, nine = [], []
for st in states:
    r = res.get(st)
    if not r: bad.append(f'{st}: no result'); continue
    if r['same'] != 'yes': bad.append(f'{st}: double build differs')
    f = [x for x in r['failed'].split(',') if x not in ('none', '')]
    if '9' in f: nine.append(st)
    f = [x for x in f if x != '9']
    if f: bad.append(f'{st}: checks failed {f}')
item('N02', not bad, f'{len(res)} states built twice and checked' + ('' if not bad else '; ' + '; '.join(bad[:10])) + f'; check 9 (WA protected-names list) trips in {len(nine)} states: {" ".join(nine)}')
# N03
def walk(r):
    o = {}
    for d, _, fs in os.walk(r):
        for f in fs:
            p = os.path.join(d, f); o[os.path.relpath(p, r)] = hashlib.sha256(open(p, 'rb').read()).hexdigest()
    return o
a, b = walk(WAB), walk(WAN); bad = []
if set(a) != set(b): bad.append(f'file sets differ {sorted(set(a) ^ set(b))}')
for f in sorted(set(a) & set(b)):
    if a[f] == b[f] or f in ('SHA256SUMS', 'export_meta.json'): continue
    x, y = J(WAB, f), J(WAN, f)
    if f == 'data/slim_index.json':
        extra = set(y) - set(x)
        if extra - {'domain', 'jurisdiction'} or any(x[q] != y[q] for q in x): bad.append('slim_index differs beyond domain/jurisdiction')
    elif f == 'manifest.json':
        def flat(d, p=''):
            if isinstance(d, dict): return {kk: vv for k2, v2 in d.items() for kk, vv in flat(v2, p + '/' + k2).items()}
            if isinstance(d, list): return {kk: vv for i, v2 in enumerate(d) for kk, vv in flat(v2, p + f'[{i}]').items()}
            return {p: d}
        fx, fy = flat(x), flat(y); dk = [q for q in set(fx) | set(fy) if fx.get(q) != fy.get(q)]
        if any(not q.endswith('builder_sha256') for q in dk): bad.append(f'manifest differs: {dk}')
    else: bad.append(f'{f} differs')
for ed in ('public', 'admin'):
    po, pn = os.path.join(RD, f'wa-{ed}.old.html'), os.path.join(RD, f'wa-{ed}.html')
    if os.path.exists(po) and open(po, 'rb').read() != open(pn, 'rb').read(): bad.append(f'WA {ed} readable differs')
_rd_cmp = any(os.path.exists(os.path.join(RD, f'wa-{ed}.old.html')) for ed in ('public', 'admin'))
item('N03', not bad, 'WA generalized vs before: data/report byte-identical, manifest only builder_sha256, slim index only domain+jurisdiction' + (', readable identical' if _rd_cmp else ' (readable compared separately)') if not bad else '; '.join(bad))
# N04 + NT02
need = {'Medicaid daily rates per home', 'CMS-2567 inspection report copies', 'State campaign-finance and lobbying records', 'FEC, Regulations.gov and IRS Form 990 name searches', 'Statewide ombudsman (NORS) figures'}
bad, bad2 = [], []
for st in states:
    if st == 'WA' or not os.path.isdir(os.path.join(BD, st, 'A')): continue
    g = J(BD, st, 'A', 'data', 'gaps.json')
    have = {n for n in need if any(x['gap_type'] == 'not_pulled_for_this_state' and x['required_item'].startswith(n) and x.get('blocks') for x in g)}
    if have != need: bad.append(f'{st}: missing {sorted(need - have)}')
    for h in J(BD, st, 'A', 'data', 'cross_vector.json'):
        if h.get('view') != 'home': continue
        for c in h['cells']:
            unheld = c['vector'] in ('documents', 'ombudsman') or c['vector'].startswith('influence') or c['field'].startswith('state Medicaid daily rate')
            if unheld and (c['value'] is not None or not c.get('blank_reason')): bad2.append(f"{st} {h.get('entity_id')} {c['field'][:30]}={c['value']}")
item('N04', not bad, '52 non-WA states each name the 5 state-only sources as gaps with a reason' if not bad else '; '.join(bad[:10]))
item('NT02', not bad2, 'unheld sources are blank with a reason in every home row, never 0' if not bad2 else '; '.join(bad2[:10]))
# NT01 + NT03 on sealed report text and readable views
allow = re.compile(r'run for WA[^.;)]*|the WA set; run for WA it gives the [\d,]+ WA links|Atlas SFF lane v1 README \(source, Washington rows, limits\)|beside the nation')
bad, bad3 = [], []
score = re.compile(r'\b(\d(\.\d)?[- ]stars?|star rating of|ranked|ranking of|composite score|overall rating|score of)\b', re.I)
for st in states:
    texts = []
    rep = os.path.join(BD, st, 'A', 'report')
    if os.path.isdir(rep): texts += [(f, open(os.path.join(rep, f), encoding='utf-8').read()) for f in os.listdir(rep)]
    for ed in ('public', 'admin'):
        p = os.path.join(RD, f'{st.lower()}-{ed}.html')
        if os.path.exists(p): texts.append((os.path.basename(p), html.unescape(re.sub(r'<[^>]+>', ' ', open(p, encoding='utf-8').read()))))
        elif st != 'WA': bad.append(f'{st} {ed} readable missing')
    for name, t in texts:
        if st != 'WA':
            t2 = allow.sub(' ', t)
            # the national-beside table header names the state itself, never WA; file names stay
            # a home or owner whose own name contains the word (e.g. 'Booker T. Washington ...', 'FT Washington ...') is not Washington text
            _names = sorted({x['name_as_listed'] for x in J(BD, st, 'A', 'data', 'entities.json') if re.search(r'\bWashington\b|\bWA\b', x.get('name_as_listed') or '')}, key=len, reverse=True)
            for _n in _names: t2 = t2.replace(_n, ' ')
            for m in re.finditer(r'\bWashington\b|\bWA\b|\bDSHS\b|\bRCW\b', t2):
                ctx = t2[max(0, m.start() - 40): m.end() + 40]
                if re.search(r'[\w-]+\.(csv|json|jsonl|pdf|zip|md|xlsx|mjs|py)', ctx): continue
                bad.append(f'{st} {name}: ...{ctx.strip()}...'); break
        # Alexander's rule (2026-12-18): an agency's rating may appear only as the claim tested against the record; the
        # inversion finding 'five-star overall rating while carrying an immediate-jeopardy citation' is that claim, so its
        # own sentence is allowed; any other rating, rank or score is not
        t = re.sub(r'[^.\n]*five-star overall rating while carrying an immediate-jeopardy citation[^.\n]*', ' ', t)
        t = re.sub(r'score of \d+ out of \d+', ' ', t)   # a resident's clinical test result quoted in the inspectors' own words (e.g. the BIMS), not a rating of a home
        for m in score.finditer(t):
            bad3.append(f"{st} {name}: {t[max(0, m.start() - 40): m.end() + 30].strip()}"); break
item('NT01', not bad, 'no Washington wording in any non-WA report or readable view (provenance and file names allowed)' if not bad else '; '.join(bad[:8]))
item('NT03', not bad3, 'no star ratings, ranks or composite scores in any state' if not bad3 else '; '.join(bad3[:8]))
n = sum(1 for _, ok, _ in out if ok); print(f'{n} of {len(out)} key items pass')
