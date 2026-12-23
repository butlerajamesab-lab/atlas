#!/usr/bin/env python3
"""Hold everything outside the inspection history layer to the edition before it, which was graded in full.

Usage: python3 -I split_history_layer.py <new bundle> <bundle before> <key US_HOUSING_FEDERAL_SLICE v0.12 or WA v0.10> <out differences.json> [--copy <folder>]
Data: the layer is named here and nowhere else (one record stream, three findings, totals T101 to T106, one grid cell, three documents, the 77 FR 47708 quotes and law row, its gaps, the manifest
block). It is taken out of the new bundle, and what is left must equal the bundle before, value for value, apart from ALLOWED.
Reports: every line of the bundle before must still be there, apart from the lines named in RESTATED; every new line must belong to the layer. --copy writes the bundle without the layer
(with the new reports) so that the graders of the earlier keys can be run on it."""
import collections, difflib, gzip, hashlib, json, os, re, shutil, sys
NEW, OLD, KEY, REP = sys.argv[1:5]
COPY = sys.argv[sys.argv.index('--copy') + 1] if '--copy' in sys.argv else None
STREAM = 'hud_mf_inspection_history'
DEFS = {'export.housing.' + x for x in ('two_successive_scores_under_60', 'latest_december_score_30_or_less', 'life_threatening_letter_on_two_or_more_inspections')}
CELL = "HUD's published scores for up to three inspections, newest first, each with HUD's Release Date (HUD file dated December 1, 2026)"
FILES = {'MF-Inspection-Report.xls', 'MF-Inspection-Report.pdf', 'FR-2012-08-09_77FR47708.pdf'}
HELD = "HUD's multifamily inspection file dated December 1, 2026, Excel and PDF editions: up to three inspections per property, with HUD's published score and its letters as printed"
OLDGAP = "Two successive scores under 60 can't be tested: the published file holds one inspection per property"
J = lambda b, *p: json.load(open(os.path.join(b, *p), encoding='utf-8'))
data = lambda b: {f[:-5]: J(b, 'data', f) for f in os.listdir(os.path.join(b, 'data')) if f.endswith('.json')}
D, O, M, MO = data(NEW), data(OLD), J(NEW, 'manifest.json'), J(OLD, 'manifest.json')
base = lambda x: os.path.basename(x['file_name'])
recs = {r['record_id'] for r in D['records'] if r['stream'] == STREAM}
fids = {f['finding_id'] for f in D['findings'] if f['definition_id'] in DEFS}
docs = {x['doc_id'] for x in D['documents'] if base(x) in FILES}
# Texas only: the first city step wrote "ties a Austin code record"; the present one writes "an Austin". The gap's ID is made from its words, so it changes too. Read as one gap here.
AN = []
for g in O['gaps']:
    t = g['required_item'].replace('No official ID ties a Austin code record', 'No official ID ties an Austin code record')
    if t != g['required_item']:
        x = next((x for x in D['gaps'] if x['required_item'] == t), None)
        if x: AN += [(g['required_item'], t), (g['gap_id'][:12], x['gap_id'][:12])]; g.update(required_item=t, gap_id=x['gap_id'])
oldgaps, oldents = {g['gap_id'] for g in O['gaps']}, {e['entity_id'] for e in O['entities']}
frq = {q['quote_id'] for q in D['quotes'] if q['doc_id'] in docs}
newents = {e['entity_id'] for e in D['entities']} - oldents
bad, taken = [], collections.Counter()
if len(docs) != 3: bad.append(['documents', 'the three files of the layer', sorted(docs), ''])
hist_ents = {r['entity_id'] for r in D['records'] if r['stream'] == STREAM}
if newents - hist_ents: bad.append(['entities', 'new entities that no history record names', sorted(newents - hist_ents)[:5], ''])
newgaps = [g for g in D['gaps'] if g['gap_id'] not in oldgaps]
gone = [g for g in O['gaps'] if g['gap_id'] not in {x['gap_id'] for x in D['gaps']}]
if [g['required_item'] for g in gone] != [OLDGAP]: bad.append(['gaps', 'gaps no longer listed', [g['required_item'] for g in gone], OLDGAP])
for g in newgaps:
    if 'December 1, 2026' not in g['required_item']: bad.append(['gaps', 'a new gap outside the layer', g['required_item'], ''])
def cut(n, keep):
    k = len(D[n]); D[n] = [x for x in D[n] if keep(x)]; taken[n] = k - len(D[n])
isman = lambda x: x['file_name'] == 'manifest-inputs.json'
newman = next(x for x in D['documents'] if isman(x)); oldman = next(x for x in O['documents'] if isman(x))
cut('records', lambda r: r['record_id'] not in recs); cut('findings', lambda f: f['finding_id'] not in fids); cut('documents', lambda x: x['doc_id'] not in docs)
cut('quotes', lambda q: q['quote_id'] not in frq); cut('law', lambda x: x['quote_id'] not in frq); cut('entities', lambda e: e['entity_id'] in oldents)
cut('gaps', lambda g: g['gap_id'] in oldgaps)
for n in ('spine', 'records_spine'):
    if any(x['record_id'] in recs for x in D[n]): bad.append([n, 'a history record is in the explorer rows', '', ''])
order = {g['gap_id']: i for i, g in enumerate(O['gaps'])}
D['gaps'] = sorted(D['gaps'] + gone, key=lambda g: order[g['gap_id']])
D['documents'] = [oldman if isman(x) else x for x in D['documents']]
dorder = {x['doc_id']: i for i, x in enumerate(O['documents'])}
D['documents'].sort(key=lambda x: dorder.get(x['doc_id'], 10 ** 6))
CV = []
for r in D['cross_vector']:
    if r.get('finding_id') in fids or (r.get('view') == 'finding_overlap' and set(r['finding_ids']) & fids):
        taken['cross_vector rows'] += 1; continue
    if 'cells' in r:
        k = len(r['cells']); r['cells'] = [c for c in r['cells'] if c['field'] != CELL]
        if k - len(r['cells']) != 1: bad.append(['cross_vector', 'a property without exactly one history cell', r.get('property_id'), ''])
        taken['cells'] += k - len(r['cells'])
        r['finding_ids'] = [x for x in r['finding_ids'] if x not in fids]; r['in_findings'] = [x for x in r['in_findings'] if x not in DEFS]
    CV.append(r)
D['cross_vector'] = CV
S, SO = D['slim_index'], O['slim_index']
hist_total = lambda t: re.fullmatch(r'T10[1-6]', t['id'])
S['entities'] = [e for e in S['entities'] if e['entity_id'] in oldents]; S['findings'] = [f for f in S['findings'] if f['finding_id'] not in fids]; S['totals'] = [t for t in S['totals'] if not hist_total(t)]
cnt = lambda rows: {v: sum(x['visibility'] == v for x in rows) for v in ('public', 'admin')}
S['visibility'].update({'findings': cnt(D['findings']), 'quotes': cnt(D['quotes'])})
gzj = lambda b, f: json.loads(gzip.open(os.path.join(b, 'data', f), 'rt', encoding='utf-8').read())
xi, xo = gzj(NEW, 'explorer_index.json.gz'), gzj(OLD, 'explorer_index.json.gz')   # the compact cut the explorer reads: only the new properties' names may be added
xi['entities'] = [e for e in xi['entities'] if e[0] in oldents]
if xi != xo: bad.append(['explorer_index.json.gz', 'differs outside the new entities', '', ''])
if gzj(NEW, 'records_spine.json.gz') != gzj(OLD, 'records_spine.json.gz'): bad.append(['records_spine.json.gz', 'differs', '', ''])
blk = M.pop('inspection_history_layer', None)
if not blk: bad.append(['manifest', 'inspection_history_layer', None, 'the layer block'])
M['totals'] = [t for t in M['totals'] if not hist_total(t)]
for k in ('record_columns_kept', 'record_streams'): M[k].pop(STREAM, None)
M['build_engine']['definitions'] = [x for x in M['build_engine']['definitions'] if x.split(' ')[0].split('@')[0] not in DEFS and x not in DEFS]
if M['scope']['held'].count(HELD) != 1: bad.append(['manifest', 'held', M['scope']['held'], HELD])
M['scope']['held'] = [x for x in M['scope']['held'] if x != HELD]
ALLOWED = {('manifest', p) for p in ('/builder/builder_sha256', '/builder/builder_version', '/bundle', '/scope/answer_key', '/supersedes', '/state_profile/sha256')} | {('slim_index', '/bundle')}
diffs = []
def compare(name, a, b, path=''):
    if a == b: return
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k in a and k in b: compare(name, a[k], b[k], f'{path}/{k}')
            else: diffs.append([name, f'{path}/{k}', 'only in new' if k in a else 'only before', json.dumps(a.get(k, b.get(k)), ensure_ascii=False)[:200]])
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)): compare(name, x, y, f'{path}[{i}]')
    else: diffs.append([name, path, json.dumps(a, ensure_ascii=False)[:200], json.dumps(b, ensure_ascii=False)[:200]])
for k in sorted(set(D) | set(O)): compare(k, D.get(k), O.get(k))
compare('manifest', M, MO)
CN, CO_ = M.get('city_code_layer') or {}, MO.get('city_code_layer') or {}
if CO_.get('answer_key', '').endswith(' v0.7'):   # the five packets last built with the first city key: that step's own name, fingerprint, word list and decision line are the second key's now, its data the same
    CITYSHA = hashlib.sha256(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../../../export-format/tools/housing_city_code.py'), 'rb').read()).hexdigest()
    if CN['answer_key'] == CO_['answer_key'].replace(' v0.7', ' v0.8') and CN['module']['sha256'] == CITYSHA and CN['counted_as_violations'][:len(CO_['counted_as_violations'])] == CO_['counted_as_violations'] \
            and CN['decided'].startswith(CO_['decided'].split(' to the build')[0]):
        ALLOWED |= {('manifest', '/city_code_layer/' + x) for x in ('answer_key', 'counted_as_violations', 'decided', 'module/sha256')}
bad += [x for x in diffs if (x[0], x[1]) not in ALLOWED]
K = json.load(open(KEY, encoding='utf-8')); st = J(NEW, 'data', 'slim_index.json')['jurisdiction']
ST = st if len(st) == 2 else MO['scope']['state']
want = K['edition_v0_10'] if 'edition_v0_10' in K else K['per_jurisdiction'][ST]
if want['supersedes'] != M.get('supersedes'): bad.append(['manifest', '/supersedes', M.get('supersedes'), want['supersedes']])
seal = hashlib.sha256(open(os.path.join(OLD, 'SHA256SUMS'), 'rb').read()).hexdigest()
if seal not in M.get('supersedes', ''): bad.append(['manifest', 'the bundle before is not the one superseded', seal, M.get('supersedes')])
# ── reports ──────────────────────────────────────────────────────────────
short = lambda xs: {x[:12] for x in xs}
IDS = short(recs) | short(fids) | short(docs) | short(frq) | short(g['gap_id'] for g in newgaps) | {newman['doc_id'][:12]}
PUB = r"public data files? from federal agencies"
RESTATED = [('00-synopsis', PUB, PUB), ('00-synopsis', r"^- HUD's published files hold one inspection per property, the latest: ", r"^- HUD's published files dated April 8, 2026 hold one inspection per property, the latest: "),
            ('00-synopsis', r'^- All \d+ gaps are listed in report 03', r'^- All \d+ gaps are listed in report 03'),
            ('01-record', r'^_Housing in ', r'^_Housing in '), ('01-record', r"^- The published file holds one inspection per property, so two", r"^- The file dated 04/08/2026 holds one inspection per property\. "),
            ('03-gaps-and-conflicts', r"^- Two successive scores under 60 can't be tested: ", r"^- Two successive scores under 60 can't be tested for public housing, or "),
            ('04-findings-packet', r'^- \d+ gaps and \d+ contradictions are listed in report 03', r'^- \d+ gaps and \d+ contradictions are listed in report 03'),
            ('04-findings-packet', r'^- manifest-inputs\.json \(', r'^- manifest-inputs\.json \(')]
HEAD = re.compile(r"^(## export\.housing\.(two_successive_scores_under_60|latest_december_score_30_or_less|life_threatening_letter_on_two_or_more_inspections) \(v1\)|## HUD's file dated December 1, 2026: up to three "
                  r"inspections per property|## .*(December 1, 2026).*|\|(---\|)+|)$")
# a law or rule line inside one of the three findings carries only the quote's own code, so it is read by the block it stands in
moved = []
for r in sorted(os.listdir(os.path.join(NEW, 'report'))):
    a, b = ([l.rstrip('\n') for l in open(os.path.join(x, 'report', r), encoding='utf-8')] for x in (OLD, NEW))
    for w0, w1 in AN: a = [l.replace(w0, w1) for l in a]
    ops = difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
    lost = [l for t, i, j, _, _ in ops if t in ('replace', 'delete') for l in a[i:j]]
    add = [(k, b[k]) for t, _, _, i, j in ops if t in ('replace', 'insert') for k in range(i, j)]
    cl, ca = collections.Counter(lost), collections.Counter(l for _, l in add)   # a line the diff only moved is on both sides
    lost = list((cl - ca).elements()); extra = ca - cl
    n = r[:-3]
    for l in lost:
        if l and not any(s == n and re.search(o, l) for s, o, _ in RESTATED): bad.append(['report ' + n, 'a line of the edition before is gone', l[:200], ''])
    block, own = None, {}
    for k, l in enumerate(b):
        if l.startswith('## '): block = l
        own[k] = block
    for k, l in add:
        if not extra[l] : continue
        extra[l] -= 1
        ok = HEAD.match(l) or set(re.findall(r'\[[A-Z]:([0-9a-f]{12})\]', l)) & IDS or any(s == n and re.search(w, l) for s, _, w in RESTATED) or (own[k] and HEAD.match(own[k])) \
            or l.startswith(('- T101. ', '- T102. ', '- T103. ', '- T104. ', '- T105. ', '- T106. '))
        if not ok: bad.append(['report ' + n, 'a new line outside the layer', l[:200], ''])
    for s, o, w in RESTATED:
        if s == n and (sum(bool(re.search(o, l)) for l in a), sum(bool(re.search(w, l)) for l in b)) != (1, 1): bad.append(['report ' + n, 'a restated line is not there once in each', o, ''])
    moved.append([n, len(lost), len(add)])
res = {'result': 'FAIL' if bad else 'PASS', 'state': ST, 'before_seal': seal, 'new_seal': hashlib.sha256(open(os.path.join(NEW, 'SHA256SUMS'), 'rb').read()).hexdigest(), 'taken_out': dict(taken),
       'new_entities': len(newents), 'new_gaps': [g['required_item'] for g in newgaps], 'allowed_differences': [x for x in diffs if (x[0], x[1]) in ALLOWED], 'report_lines': moved, 'one_word_corrected': [w for w in AN[:1]], 'other_differences': bad}
json.dump(res, open(REP, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
if COPY:
    if os.path.exists(COPY): shutil.rmtree(COPY)
    shutil.copytree(NEW, COPY)
    for k, v in {**D, 'manifest': M}.items():
        p = os.path.join(COPY, *(['manifest.json'] if k == 'manifest' else ['data', k + '.json']))
        ind = '\n ' in open(p, encoding='utf-8').read(400)
        open(p, 'w', encoding='utf-8').write(json.dumps(v, ensure_ascii=False, sort_keys=True, **({'indent': 1} if ind else {'separators': (',', ':')})) + '\n')
    for g in ('explorer_index.json.gz', 'records_spine.json.gz'): shutil.copyfile(os.path.join(OLD, 'data', g), os.path.join(COPY, 'data', g))
    out = []
    for rt, _, fs in sorted(os.walk(COPY)):
        for f in sorted(fs):
            rel = os.path.relpath(os.path.join(rt, f), COPY)
            if rel not in ('SHA256SUMS', 'export_meta.json'): out.append(hashlib.sha256(open(os.path.join(rt, f), 'rb').read()).hexdigest() + '  ' + rel)
    open(os.path.join(COPY, 'SHA256SUMS'), 'w').write('\n'.join(out) + '\n')
print(res['result'], ST, 'everything outside the inspection history layer equals the edition before;', len(res['allowed_differences']), 'allowed differences,', len(bad), 'others', dict(taken))
for x in bad[:12]: print('  ', x)
sys.exit(bool(bad))
