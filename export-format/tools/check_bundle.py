#!/usr/bin/env python3
"""Shared end-condition checker for sealed export bundles (format spec v0.1 DRAFT, section 7).

Usage: python3 -I check_bundle.py <bundle_dir> --docs <dir> [--docs <dir> ...]
                                  [--blocked <names_file>] [--json]

Reads the bundle only; writes nothing. One checker for Lighthouse and Prism bundles.
Exit 0 = complete (all 12 checks pass), 1 = incomplete.
2026-12-22: address_only is an allowed admin reason (a link made by address text alone; explorer link visibility key, item V09).
The copy before this change is check_bundle_b0470695.py.
"""
import argparse, collections, hashlib, json, os, re, sys

ap = argparse.ArgumentParser()
ap.add_argument('bundle'); ap.add_argument('--docs', action='append', default=[])
ap.add_argument('--blocked'); ap.add_argument('--json', action='store_true')
# Alexander's names rule: only people the system harms are protected; system-side people named in official files are printed.
# --system-name-streams lets check 9 set aside a name only where it is an official system-side name field or that person's full name.
# Forms: <stream> (CMS owner name fields), <stream>:<field> (one field holding a full name), <stream>:<first_field>+<last_field>.
ap.add_argument('--system-name-streams', default='')
a = ap.parse_args()
B = a.bundle
sha_b = lambda b: hashlib.sha256(b).hexdigest()
DATA = ['documents', 'quotes', 'entities', 'law', 'records', 'findings', 'gaps', 'contradictions', 'routing']
OPTIONAL = ['cross_vector', 'slim_index', 'spine', 'records_spine']   # derived views (cross_vector 2026-12-17; explorer pieces from slice_parts.py 2026-12-19): checked when present
REPORTS = ['01-record.md', '02-findings.md', '03-gaps-and-conflicts.md', '04-findings-packet.md']
# plain-language synopsis at the front of a bundle (Alexander, 2026-12-20 07:36 UTC: every vertical lane's bundle opens with one); optional,
# and when present it is listed in SHA256SUMS and every fact line in it is checked by 7 like every other report
OPTIONAL_REPORTS = ['00-synopsis.md']
results = {}

def put(n, ok, detail=''):
    results[n] = {'pass': bool(ok), 'detail': detail}

layout_problems = []
d = {}
for k in DATA:
    p = os.path.join(B, 'data', k + '.json')
    if not os.path.exists(p): layout_problems.append('missing data/' + k + '.json'); d[k] = []; continue
    try:
        d[k] = json.load(open(p, encoding='utf-8'))
    except ValueError as e:
        layout_problems.append(f'data/{k}.json does not parse ({e.msg})'); d[k] = []
for k in OPTIONAL:
    p = os.path.join(B, 'data', k + '.json')
    if os.path.exists(p):
        try: d[k] = json.load(open(p, encoding='utf-8'))
        except ValueError as e: layout_problems.append(f'data/{k}.json does not parse ({e.msg})'); d[k] = []
rep = {}
for r in REPORTS:
    p = os.path.join(B, 'report', r)
    if not os.path.exists(p): layout_problems.append('missing report/' + r); rep[r] = ''; continue
    rep[r] = open(p, encoding='utf-8').read()
for r in OPTIONAL_REPORTS:
    p = os.path.join(B, 'report', r)
    if os.path.exists(p): rep[r] = open(p, encoding='utf-8').read()
manifest = json.load(open(os.path.join(B, 'manifest.json'), encoding='utf-8'))
docs = {x['doc_id']: x for x in d['documents']}

# 1. documents present and doc_id = bytes
miss, bad, checked = [], [], 0
for x in d['documents']:
    # Two sources may share a file name (e.g. manifest-inputs.json); the doc_id decides which file is meant.
    cands = [os.path.join(dd, x['file_name']) for dd in a.docs if os.path.exists(os.path.join(dd, x['file_name']))]
    if not cands: miss.append(x['file_name']); continue
    checked += 1
    if not any(sha_b(open(c, 'rb').read()) == x['doc_id'] for c in cands): bad.append(x['file_name'])
put(1, d['documents'] and not miss and not bad and not layout_problems,
    f'{checked} of {len(d["documents"])} documents checked against their bytes; missing {miss}; mismatched {bad}; layout {layout_problems}')

# 2. quote doc_ids exist; quote_id recomputes
orph = [q['quote_id'] for q in d['quotes'] if q['doc_id'] not in docs]
reid = [q['quote_id'] for q in d['quotes']
        if sha_b((q['doc_id'] + '|' + q['location'] + '|' + q['quote_text']).encode()) != q['quote_id']]
put(2, not orph and not reid, f'{len(d["quotes"])} quotes; orphan {len(orph)}; id does not recompute {len(reid)}')

# 3. findings bound to evidence + definition
rec_ids = {r['record_id'] for r in d['records']}; q_ids = {q['quote_id'] for q in d['quotes']}
p3 = []
for f in d['findings']:
    if not (f.get('law_quote_ids') or f.get('record_ids')): p3.append(f['finding_id'][:12] + ' no evidence')
    if not f.get('definition_id') or not f.get('definition_version'): p3.append(f['finding_id'][:12] + ' no definition')
    if any(r not in rec_ids for r in f.get('record_ids', [])): p3.append(f['finding_id'][:12] + ' unknown record')
    if any(q not in q_ids for q in f.get('law_quote_ids', [])): p3.append(f['finding_id'][:12] + ' unknown quote')
f_ids = {f['finding_id'] for f in d['findings']}
for x in d.get('cross_vector', []):
    for cl in x.get('cells', []):
        if any(r not in rec_ids for r in cl['record_ids']): p3.append(x['view_id'][:12] + ' cell cites unknown record')
        if not cl['record_ids'] and not cl.get('blank_reason'): p3.append(x['view_id'][:12] + ' blank cell without reason')
    if any(f not in f_ids for f in x.get('finding_ids', []) + ([x['finding_id']] if x.get('finding_id') else [])): p3.append(x['view_id'][:12] + ' unknown finding')
_rid = {r['record_id']: r for r in d['records']}
_rs = {r['record_id']: r for r in d.get('records_spine', [])}
for x in d.get('spine', []):
    r = _rid.get(x['record_id'])
    if not r or r['doc_id'] != x['doc_id'] or x['record_id'] not in _rs or _rs[x['record_id']]['fields'] != r['fields']: p3.append('spine row points to no record or a changed copy: ' + x['record_id'][:12])
    if x.get('label') == 'shared_detail_not_identity' and x.get('visibility') != 'admin': p3.append('name-only spine row not admin: ' + x['record_id'][:12])
for r in d.get('records_spine', []):
    o = _rid.get(r['record_id'])
    if not o or any(r.get(k) != o.get(k) for k in ('doc_id', 'entity_id', 'stream', 'fields')): p3.append('records_spine row differs from records.json: ' + r['record_id'][:12])
    if o and 'release' in r and r['release'] != o.get('release'): p3.append('records_spine release differs from the record: ' + r['record_id'][:12])
for x in d.get('spine', []) + d.get('records_spine', []) + d['findings'] + d['quotes']:
    if x.get('visibility') == 'admin' and x.get('visibility_reason') not in ('single_record', 'name_only', 'address_only', 'ocr_only'): p3.append('admin row without a reason')
if 'slim_index' in d and 'spine' in d:
    # each spine's row count in the slim index equals its rows in spine.json (rows without spine_id are ownership, as in v0.1 files)
    _cs = collections.Counter(x.get('spine_id', 'ownership') for x in d['spine'])
    _sx = d['slim_index'].get('spines', {})
    if any(_sx.get(k, {}).get('rows') != n for k, n in _cs.items()) or any(k not in _cs and v.get('rows') for k, v in _sx.items()) \
       or d['slim_index'].get('records_spine', {}).get('rows') != len(d.get('records_spine', [])): p3.append('slim index counts differ from spine files')
    for k, v in _sx.items():
        if 'population_ids' in v and v.get('population_total') != len(v['population_ids']): p3.append('spine population total differs from its ids: ' + k)
if 'slim_index' in d and [f['finding_id'] for f in d['slim_index'].get('findings', [])] != sorted(f['finding_id'] for f in d['findings']): p3.append('slim index findings differ from findings.json')
put(3, not p3, '; '.join(p3[:10]) or f'{len(d["findings"])} findings bound' + (f'; {len(d["cross_vector"])} cross-vector rows bound' if 'cross_vector' in d else ''))

# 4. labels
KINDS = {'documented_contradiction', 'accountability_gap', 'legislative_gap', 'documented_anomaly'}
p4 = [f['finding_id'][:12] for f in d['findings']
      if f.get('status') not in ('found', 'candidate') or not f.get('kinds') or not set(f['kinds']) <= KINDS
      or not f.get('domains') or not f.get('count_unit') or not f.get('not_shown')]
put(4, not p4, f'incomplete labels: {p4}' if p4 else 'status, kind, domain, count_unit, not_shown on every finding')

# 5. contradictions span two documents
qdoc = {q['quote_id']: q['doc_id'] for q in d['quotes']}
p5 = [c['contradiction_id'][:12] for c in d['contradictions'] if len({qdoc.get(q) for q in c.get('quote_ids', [])} - {None}) < 2]
put(5, not p5, f'{len(d["contradictions"])} contradictions; single-document {p5}')

# 6. gaps name what they block
p6 = [g['gap_id'][:12] for g in d['gaps'] if not g.get('blocks')]
put(6, not p6, f'{len(d["gaps"])} gaps; without blocks {p6}')

# 7. every fact line in the reports carries a citation that resolves
TOK = re.compile(r'\[(Q|R|L|F|D|G|C):([^\]]+)\]|\[user-entered\]')
pref = {'Q': [q['quote_id'] for q in d['quotes']], 'R': list(rec_ids), 'F': [f['finding_id'] for f in d['findings']],
        'D': list(docs), 'G': [g['gap_id'] for g in d['gaps']], 'C': [c['contradiction_id'] for c in d['contradictions']]}
starts = {k: {} for k in pref}
for k, ids in pref.items():
    for i in ids:
        starts[k].setdefault(i[:12], []).append(i)
law_cites = {x['cite'] for x in d['law']}
uncited, unresolved, lines = [], [], 0
for r, txt in rep.items():
    for n, line in enumerate(txt.splitlines(), 1):
        s = line.strip()
        if not s or s.startswith('#') or re.fullmatch(r'\|[\s\-|]+\|', s) or s.startswith('| CCN |') \
           or (s.startswith('_') and s.endswith('_')):
            continue
        lines += 1
        toks = list(TOK.finditer(s))
        if not toks: uncited.append(f'{r}:{n}'); continue
        for m in toks:
            if m.group(0) == '[user-entered]': continue
            k, v = m.group(1), m.group(2)
            if k == 'L':
                if v not in law_cites: unresolved.append(f'{r}:{n} {m.group(0)}')
            elif len(starts[k].get(v[:12], [])) != 1 or not starts[k][v[:12]][0].startswith(v):
                unresolved.append(f'{r}:{n} {m.group(0)}')
put(7, not uncited and not unresolved,
    f'{lines} fact lines; uncited {uncited[:10]}{"..." if len(uncited) > 10 else ""}; unresolved {unresolved[:10]}')

# 8. no score-like field names (bundle-authored keys; published source columns are listed in the manifest)
BAN = re.compile(r'score|confidence|grade|rank|risk|likelihood|probability|strength|weight', re.I)
bad8 = set()
def walk(o, path):
    if isinstance(o, dict):
        for k, v in o.items():
            if BAN.search(k): bad8.add(path + '.' + k)
            walk(v, path + '.' + k)
    elif isinstance(o, list):
        for v in o: walk(v, path + '[]')
for k in DATA + [k for k in OPTIONAL if k in d]: walk(d[k], k)
walk(manifest, 'manifest')
put(8, not bad8, f'score-like field names: {sorted(bad8)}' if bad8 else 'none found, including inside published record fields')

# 9. blocked names
if a.blocked:
    names = [n.strip() for n in open(a.blocked, encoding='utf-8') if n.strip() and not n.startswith('#')]
    import gzip as _gzip   # .gz members are read decompressed, so nothing hides inside them
    blob = '\n'.join((_gzip.open(os.path.join(root, f), 'rt', encoding='utf-8', errors='replace') if f.endswith('.gz') else open(os.path.join(root, f), encoding='utf-8', errors='replace')).read()
                     for root, _, fs in os.walk(B) for f in fs).lower()
    sysst = [x for x in a.system_name_streams.split(',') if x]
    if sysst:
        import re as _re
        FN, MN, LN = 'FIRST NAME - OWNER', 'MIDDLE NAME - OWNER', 'LAST NAME - OWNER'
        full, pairs = set(), set()
        for st_f in (x for x in sysst if ':' in x):   # stream:field = one field holding a system-side person's full name (e.g. a prescriber)
            st_, f_ = st_f.split(':', 1)
            if '+' in f_:   # stream:first_field+last_field = a system-side person's first and last name in two fields (e.g. CMS Part D)
                ff, lf = f_.split('+', 1)   # each name is set aside only inside its own field or that person's full name, never bare
                for r in d['records']:
                    if r.get('stream') != st_: continue
                    fi, la = (str(r['fields'].get(k) or '').strip().lower() for k in (ff, lf))
                    if fi: pairs.add((ff.lower(), fi))
                    if la: pairs.add((lf.lower(), la))
                    if fi and la: full |= {f'{fi} {la}', f'{la}, {fi}', f'{la} {fi}'}
                continue
            for r in d['records']:
                if r.get('stream') != st_: continue
                v_ = r['fields']
                for part_ in f_.split('.'):   # 2026-12-21: stream:outer.inner reaches a name held one level down (e.g. atlas_ownership_stack:attributes.owner_name)
                    v_ = v_.get(part_) if isinstance(v_, dict) else None
                v = str(v_ or '').strip().lower()
                if v: full.add(v); pairs.add((f_.split('.')[-1].lower(), v))
        for r in d['records']:
            if r.get('stream') not in sysst: continue
            f = r['fields']; fi, mi, la = (str(f.get(k) or '').strip().lower() for k in (FN, MN, LN))
            for k, v in ((FN, fi), (MN, mi), (LN, la)):
                if v: pairs.add((k.lower(), v))
            if fi and la:
                full |= {f'{fi} {la}', f'{la}, {fi}', f'{la} {fi}'} | ({f'{fi} {mi} {la}', f'{la}, {fi} {mi}'} if mi else set())
        allowed = full | {json.dumps(k) + sep + json.dumps(v) for k, v in pairs for sep in (': ', ':')}
        allowed_ws = {' '.join(x.split()) for x in full} - allowed   # full names only, never the quoted field form
    def _set_aside(n, i):
        # an occurrence is set aside only if it sits inside an official system-side name field or that person's full name
        for al in (x for x in allowed if n in x) if sysst else ():
            off = al.find(n)
            while off >= 0:
                if blob.startswith(al, i - off): return True
                off = al.find(n, off + 1)
        # 2026-12-22: the same name with its runs of spaces folded to one (a field as filed can hold a run of spaces that a report prints as one).
        # Only this comparison folds spaces; the search for a blocked name in _found is unchanged.
        for al in (x for x in allowed_ws if n in x) if sysst else ():
            off = al.find(n)
            while off >= 0:
                if blob.startswith(al, i - off): return True
                off = al.find(n, off + 1)
        return False
    def _found(n):
        n = n.lower(); i = blob.find(n)
        while i >= 0:
            if not _set_aside(n, i): return True
            i = blob.find(n, i + 1)
        return False
    hits = sorted({n for n in names if _found(n)})
    put(9, not hits, f'{len(names)} names checked; {len(hits)} found' + (' (names not printed)' if hits else '') + (f'; official system-side name fields and full names of {",".join(sysst)} set aside' if sysst else ''))
else:
    put(9, False, 'no blocked-name list given')

# 10. law rows state source and read_on
p10 = [x['cite'] for x in d['law'] if x.get('source') not in ('rosetta', 'verified_by_hand') or not x.get('read_on')]
put(10, not p10, f'{len(d["law"])} law rows; incomplete {p10}')

# 11. SHA256SUMS + seal
sums_p = os.path.join(B, 'SHA256SUMS'); sums = open(sums_p, 'rb').read()
p11 = []
listed = {}
for line in sums.decode().splitlines():
    h, p = line.split('  ', 1); listed[p] = h
    fp = os.path.join(B, p)
    if not os.path.exists(fp) or sha_b(open(fp, 'rb').read()) != h: p11.append('mismatch ' + p)
expect = {'manifest.json'} | {f'data/{k}.json' for k in DATA + [k for k in OPTIONAL if k in d]} | {f'report/{r}' for r in REPORTS} | {f'report/{r}' for r in OPTIONAL_REPORTS if r in rep}
# optional compressed explorer copies (format 0.1 addition): allowed only when their source file is listed, and each must decompress to valid JSON
for gz, base in (('data/explorer_index.json.gz', 'data/slim_index.json'), ('data/records_spine.json.gz', 'data/records_spine.json')):
    if gz in listed and base in listed:
        expect = expect | {gz}
        try:
            import gzip as _gz2; json.loads(_gz2.open(os.path.join(B, gz), 'rt', encoding='utf-8').read())
        except Exception: p11.append('unreadable ' + gz)
if set(listed) != expect: p11.append('listed files differ from layout')
meta = json.load(open(os.path.join(B, 'export_meta.json')))
if meta.get('seal') != sha_b(sums): p11.append('seal does not equal sha256(SHA256SUMS)')
put(11, not p11, '; '.join(p11) or f'{len(listed)} files match; seal {sha_b(sums)}')

# 12. every failure flag raised is in gaps and in report 03
raised = manifest.get('flags_raised', [])
gflags = {g.get('failure_flag') for g in d['gaps']}
p12 = [fl for fl in raised if fl not in gflags or fl not in rep['03-gaps-and-conflicts.md']]
put(12, not p12, f'{len(raised)} flags raised; not shown {p12}')

unmet = [n for n in sorted(results) if not results[n]['pass']]
out = {'bundle': manifest.get('bundle'), 'status': 'complete' if not unmet else 'incomplete', 'unmet': unmet,
       'checks': results, 'flags_raised': raised}
if a.json:
    print(json.dumps(out, indent=1))
else:
    print(f"{out['status'].upper()}  unmet={unmet}")
    for n in sorted(results):
        print(f"  {n:>2} {'PASS' if results[n]['pass'] else 'FAIL'}  {results[n]['detail']}")
sys.exit(0 if not unmet else 1)
