#!/usr/bin/env python3
"""Grade a converted CDA bundle against its key (written before the converter).
Usage: python3 -I grade_cda_key.py <key.json> <bundle_dir> <check_result.json>
Recomputes everything from the bundle's own files."""
import json, os, re, sys, collections
key, B, chk = json.load(open(sys.argv[1])), sys.argv[2], json.load(open(sys.argv[3]))
E = key['expect']; D = lambda k: json.load(open(os.path.join(B, 'data', k + '.json')))
docs, quotes, recs, finds, gaps, contra = D('documents'), D('quotes'), D('records'), D('findings'), D('gaps'), D('contradictions')
man = json.load(open(os.path.join(B, 'manifest.json')))
blob = ''.join(open(os.path.join(r, f), encoding='utf-8').read() for r, _, fs in os.walk(B) for f in fs)
reports = ''.join(open(os.path.join(B, 'report', f), encoding='utf-8').read() for f in sorted(os.listdir(os.path.join(B, 'report'))))
res = []
def item(n, ok, d): res.append((n, bool(ok), d))
name = {d['doc_id']: d['file_name'] for d in docs}
item('D1', len(docs) == E['documents']['total'], f'{len(docs)} documents')
item('D2', sorted(d['file_name'] for d in docs if d['bytes_present']) == sorted(E['documents']['bytes_present']), 'bytes present')
item('D3', sorted(d['file_name'] for d in docs if not d['bytes_present']) == sorted(E['documents']['bytes_absent']), 'bytes absent')
item('Q1', len(quotes) == E['quotes']['total'], f'{len(quotes)} quotes')
import hashlib
item('Q2', all(hashlib.sha256(q['quote_text'].encode()).hexdigest() == q['cda_quote_hash'] for q in quotes), 'CDA quote_hash = sha256(text) on every quote')
byd = collections.Counter(name[q['doc_id']] for q in quotes)
item('Q3', all(byd.get(k, 0) == v for k, v in E['quotes']['by_doc'].items()), dict(byd))
rc = collections.Counter(r['stream'] for r in recs)
item('R1', all(rc.get(k, 0) == v for k, v in E['records'].items() if k != 'total') and len(recs) == E['records']['total'], dict(rc))
st = collections.Counter(f['status'] for f in finds)
item('F1', st.get('found', 0) == E['findings']['found'] and st.get('candidate', 0) == E['findings']['candidate'], dict(st))
qh = {q['quote_id']: q['cda_quote_hash'] for q in quotes}
item('F2', any(qh[q].startswith('51c021f2') for f in finds for q in f.get('evidence_quote_ids', [])), 'the found one rests on quote 51c021f2')
llm = {r['record_id'] for r in recs if r['method'].endswith('llm_assisted')}
item('F3', not any(set(f['record_ids']) & llm for f in finds), f'{len(llm)} llm rows, none in a finding')
gtext = ' '.join(g['required_item'] + ' ' + g['why_required'] for g in gaps).lower()
needles = {'source bytes': 'bytes of policy.txt', 'claim summary quotes': 'claim-summary.txt', 'S3 unflagged': 'left empty and not flagged',
           'CPB': 'cpb-2024-spine-003', 'T7': 't7 transcripts', 'CDA S7 #1': 'coveragetypes', 'CDA S7 #2': 'identifiable policy provision'}
miss = [k for k, v in needles.items() if v not in gtext]
item('G1', not miss and len(gaps) >= len(E['gaps_at_least']) + 1, f'{len(gaps)} gaps; missing {miss}')
item('C1', len(contra) == E['contradictions'], f'{len(contra)} contradictions')
item('FL', sorted(man['flags_raised']) == sorted(E['flags_raised']), f"raised {sorted(man['flags_raised'])}")
item('EC', chk['status'] == E['end_check']['status'] and chk['unmet'] == E['end_check']['unmet'], f"{chk['status']} unmet {chk['unmet']}")
item('X1', not re.search(r'"[^"]*confidence[^"]*"\s*:', blob), 'no key named confidence')
item('X2', not re.search(r'"status"\s*:\s*"complete"', blob) and chk['status'] != 'complete', 'never complete')
item('X3', not any(set(f['record_ids']) & llm for f in finds), 'no llm row as a finding')
item('X4', not re.search(r'"validated"\s*:\s*true', blob), 'no validated:true')
frag = 'You may also contact the Connecticut Insurance'
bad = [l for l in reports.splitlines() if frag in l and 'cda_insurer_name_not_a_name' not in l]
item('X5', not bad, f'{len(bad)} report lines use the fragment as a name outside the flag')
for n, ok, d in res: print(f"{n:3} {'PASS' if ok else 'FAIL'}  {d}")
print(f"{sum(ok for _, ok, _ in res)}/{len(res)}")
