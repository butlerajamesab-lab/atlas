"""(v0.2) Grade the national elder-care slices against ELDER_CARE_NATIONAL_KEY (written before any build).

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
_has_n03 = any(x['id'] == 'N03' for x in k['items'])
a, b = (walk(WAB), walk(WAN)) if _has_n03 else ({}, {}); bad = []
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
_has_n03 and item('N03', not bad, 'WA generalized vs before: data/report byte-identical, manifest only builder_sha256, slim index only domain+jurisdiction' + (', readable identical' if _rd_cmp else ' (readable compared separately)') if not bad else '; '.join(bad))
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

# ---- v0.2 items: money spine, LEIE rows in their own state, explorer cut ----
import csv, gzip
if any(x['id'] == 'N05' for x in k['items']):
    em = k['expected_money_and_leie_by_state']
    ros = {}
    for r in csv.DictReader(open(os.path.join(os.environ.get('CMS_DIR', '/tmp/cmsnov'), 'NH_ProviderInfo_Nov2026.csv'), encoding='utf-8-sig')):
        ros.setdefault(r['State'], set()).add(r['CMS Certification Number (CCN)'])
    b5, b6, b7, t4, t5 = [], [], [], [], []
    seen_leie = {}
    BADK = re.compile(r'amount|sum|total|product|dollar|usd', re.I)
    for st in states:
        d = os.path.join(BD, st, 'A', 'data')
        if not os.path.isdir(d): b5.append(f'{st}: not built'); continue
        sp = J(d, 'spine.json'); rs = {x['record_id']: x for x in J(d, 'records_spine.json')}; ix = J(d, 'slim_index.json')
        mo = [x for x in sp if x['spine_id'] == 'money']
        cnt = lambda s_: [x for x in mo if rs[x['record_id']]['stream'] == s_]
        e = em[st]
        got = [len(cnt('atlas_hcris_report')), len({x['entity_id'] for x in cnt('atlas_hcris_report')}), len(cnt('atlas_hcris_a81_total')), len({x['entity_id'] for x in cnt('atlas_hcris_a81_total')})]
        want = [e['hcris_report_rows'], e['hcris_homes'], e['a81_rows'], e['a81_homes']]
        nrate = len(cnt('dshs_nf_rates'))
        okform = all(x['key_system'] == 'ccn' and x['key_value'] == x['entity_id'] and x['label'] == 'official_id' and x['visibility'] == 'public' for x in mo)
        pop = ix['spines'].get('money', {}).get('population_total')
        if got != want or nrate != (183 if st == 'WA' else 0) or not okform or pop != e['roster']: b5.append(f'{st} got {got}+{nrate} want {want} form {okform} pop {pop}/{e["roster"]}')
        if any(BADK.search(kk) for x in mo for kk in x) or any(BADK.search(kk) for kk in ix['spines'].get('money', {}) if kk != 'population_total'): t4.append(st)
        if any(x['entity_id'] not in ros[st] for x in mo): t5.append(st)
        recs = J(d, 'records.json')
        ln = [r for r in recs if r['stream'] == 'atlas_leie_name_match']
        if len(ln) != e['leie_name_rows'] or any(r['fields'].get('cms_state') != st for r in ln): b6.append(f'{st} {len(ln)} want {e["leie_name_rows"]}')
        for r in ln: seen_leie[r['record_id']] = seen_leie.get(r['record_id'], 0) + 1
        ex = [x for x in sp if x['spine_id'] == 'exclusions' and x['key_system'] == 'business_name']
        if len(ex) != len(ln): b6.append(f'{st} exclusion name rows {len(ex)} vs records {len(ln)}')
        sums = open(os.path.join(BD, st, 'A', 'SHA256SUMS')).read()
        try:
            xi = json.loads(gzip.open(os.path.join(d, 'explorer_index.json.gz'), 'rt', encoding='utf-8').read())
            same_rs = gzip.open(os.path.join(d, 'records_spine.json.gz')).read() == open(os.path.join(d, 'records_spine.json'), 'rb').read()
            okx = (' data/explorer_index.json.gz\n' in sums and ' data/records_spine.json.gz\n' in sums and same_rs and xi['facility_entity_ids'] == sorted(ros[st])
                   and xi['rows'] == [[x['spine_id'], x['key_system'], x['key_value'], x['entity_id'], x['visibility'], x['label'], x['name_as_listed'], x['record_id']] for x in sp]
                   and xi['spines'] == ix['spines'] and xi['jurisdiction'] == st)
        except Exception as ex_:
            okx = False
        if not okx: b7.append(st)
    if sum(seen_leie.values()) != 50 or any(v != 1 for v in seen_leie.values()): b6.append(f'total {sum(seen_leie.values())}, repeated {sum(1 for v in seen_leie.values() if v != 1)}')
    item('N05', not b5, f'money spine in {len(states)} states, counts equal the key' if not b5 else '; '.join(b5[:8]))
    item('N06', not b6, 'LEIE name rows only in their own state (IA 34, TX 8, MN 5, SD 3), 50 in all, none repeated' if not b6 else '; '.join(b6[:8]))
    item('N07', not b7, 'explorer_index.json.gz and records_spine.json.gz in every slice, equal to the sealed explorer files' if not b7 else 'fails: ' + ' '.join(b7))
    wg = [x for x in os.environ.get('WA_GRADES', '').split(':') if x]
    okw = len(wg) == 2 and all(re.search(r'(\d+)/(\d+) key items pass', open(g).read()) and len(set(re.search(r'(\d+)/(\d+) key items pass', open(g).read()).groups())) == 1 for g in wg)
    item('N08', okw, 'WA v23 passes WA key v0.27 in both editions: ' + ', '.join(re.search(r'\d+/\d+ key items pass', open(g).read()).group(0) for g in wg if os.path.exists(g)))
    item('NT04', not t4, 'no amount fields in any money row or money index entry' if not t4 else ' '.join(t4))
    item('NT05', not t5, 'every money row is a roster home of its own state' if not t5 else ' '.join(t5))
n = sum(1 for _, ok, _ in out if ok); print(f'{n} of {len(out)} key items pass')
