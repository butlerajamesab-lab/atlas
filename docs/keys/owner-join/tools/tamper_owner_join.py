"""Altered-copy tests: each makes a copy of a graded edition, changes one thing the key forbids, and the grader must fail it.
Usage: python3 -I tamper_owner_join.py <edition_dir> <work_dir> <out.json> <grade args after the edition: key fields law_quotes law_dir>"""
import gzip, hashlib, json, os, shutil, subprocess, sys
ED, WORK, OUT, KEY, FIELDS, LQ, LD = sys.argv[1:8]; only = sys.argv[8].split(',') if len(sys.argv) > 8 else None
HERE = os.path.dirname(os.path.abspath(__file__)); name = os.path.basename(ED.rstrip('/'))
def rj(p): return json.load(open(p))
def wj(p, d): open(p, 'w').write(json.dumps(d, sort_keys=True, indent=1, ensure_ascii=False) + '\n')
def rl(p): return [json.loads(l) for l in gzip.open(p, 'rt', encoding='utf-8')]
def wl(p, items):
    with gzip.GzipFile(p, 'wb', mtime=0) as g:
        for x in items: g.write((json.dumps(x, sort_keys=True, ensure_ascii=False) + '\n').encode())
def reseal(c):
    B = f'{c}/bundle'; names = sorted(['manifest.json'] + ['data/' + f for f in os.listdir(B + '/data')])
    open(B + '/SHA256SUMS', 'w').write(''.join(f"{hashlib.sha256(open(f'{B}/{p}', 'rb').read()).hexdigest()}  {p}\n" for p in names))
def pdf(c, kind):
    subprocess.run(['node', f'{HERE}/pdf_owner_join.js', c + '/bundle', f'{c}/render/{kind}.html', f'{c}/{name}-{kind}.pdf', f'{kind} edition'], check=True,
                   env=dict(os.environ, NODE_PATH=subprocess.run(['npm', 'root', '-g'], capture_output=True, text=True).stdout.strip()))
def sub_html(c, kind, a, b):
    p = f'{c}/render/{kind}.html'; s = open(p, encoding='utf-8').read(); assert a in s; open(p, 'w', encoding='utf-8').write(s.replace(a, b, 1)); pdf(c, kind)
T = {}
def t(f): T[f.__name__] = f; return f
@t
def drop_a_party_row(c):
    p = f'{c}/bundle/data/parties.jsonl.gz'; x = rl(p); del x[5]; wl(p, x); reseal(c)
@t
def id_value_zero(c):
    p = f'{c}/bundle/data/links.jsonl.gz'; x = rl(p); x[0]['id_value'] = '0'; wl(p, x); reseal(c)
@t
def name_link_labeled_official(c):
    p = f'{c}/bundle/data/links.jsonl.gz'; x = rl(p); l = next(l for l in x if l['level'] == 'name_only'); l['label'] = 'official_id'; wl(p, x); reseal(c)
@t
def name_link_made_public(c):
    p = f'{c}/bundle/data/links.jsonl.gz'; x = rl(p); l = next(l for l in x if l['level'] == 'name_only'); l['visibility'] = 'public'; wl(p, x); reseal(c)
@t
def party_name_changed(c):
    p = f'{c}/bundle/data/parties.jsonl.gz'; x = rl(p); x[7]['name_as_listed'] = 'A NAME THE RECORD DOES NOT HOLD'; wl(p, x); reseal(c)
@t
def totals_count_changed(c):
    p = f'{c}/bundle/data/totals.json'; d = rj(p); d['rows'] += 1; wj(p, d); reseal(c)
@t
def gap_removed(c):
    p = f'{c}/bundle/data/gaps.json'; d = rj(p); del d[3]; wj(p, d); reseal(c)
@t
def law_quote_changed(c):
    p = f'{c}/bundle/data/law.json'; d = rj(p); d[0]['quote'] += ' and more'; wj(p, d); reseal(c)
@t
def input_seal_changed(c):
    p = f'{c}/bundle/data/slices.json'; d = rj(p); d[0]['seal'] = '0' * 64; wj(p, d); reseal(c)
@t
def file_changed_without_reseal(c):
    p = f'{c}/bundle/data/gaps.json'; open(p, 'a').write(' ')
@t
def admin_line_in_public_csv(c):
    p = f'{c}/{name}-admin.csv'; rows = open(p, encoding='utf-8').read().splitlines(); line = next(r for r in rows if ',admin,' in r)
    open(f'{c}/{name}-public.csv', 'a', encoding='utf-8').write(line + '\n')
@t
def name_link_name_in_public_pdf(c):
    L = rl(f'{c}/bundle/data/links.jsonl.gz'); P = {p['party_id']: p for p in rl(f'{c}/bundle/data/parties.jsonl.gz')}
    oidn = {P[m]['name_as_listed'] for l in L if l['level'] == 'official_id' for m in l['members']}
    n = next(P[m]['name_as_listed'] for l in L if l['level'] == 'name_only' for m in l['members'] if P[m]['name_as_listed'] not in oidn)
    sub_html(c, 'public', '<p class=\'note\'>The names themselves are in the admin edition.</p>', f"<table><tr><td>{n}</td><td>Elder care</td></tr></table>")
@t
def banned_word_in_public_pdf(c):
    sub_html(c, 'public', 'Draft, not a notice.', 'Draft, not a notice. This is a fraud scheme.')
@t
def readme_seal_changed(c):
    p = f'{c}/README.md'; s = open(p, encoding='utf-8').read(); i = s.index('`') ; open(p, 'w', encoding='utf-8').write(s.replace(hashlib.sha256(open(f'{c}/bundle/SHA256SUMS', 'rb').read()).hexdigest(), '0' * 64))
@t
def public_csv_row_swapped_to_admin_name(c):
    import csv
    L = rl(f'{c}/bundle/data/links.jsonl.gz'); P = {p['party_id']: p for p in rl(f'{c}/bundle/data/parties.jsonl.gz')}
    oidn = {P[m]['name_as_listed'] for l in L if l['level'] == 'official_id' for m in l['members']}
    n = next(P[m]['name_as_listed'] for l in L if l['level'] == 'name_only' for m in l['members'] if P[m]['name_as_listed'] not in oidn)
    p = f'{c}/{name}-public.csv'; rows = list(csv.reader(open(p, newline='', encoding='utf-8'))); rows[3][7] = n
    csv.writer(open(p, 'w', newline='', encoding='utf-8')).writerows(rows)
@t
def party_role_changed(c):
    p = f'{c}/bundle/data/parties.jsonl.gz'; x = rl(p); x[11]['role_as_listed'] = 'a role the record does not hold'; wl(p, x); reseal(c)
@t
def party_facility_changed(c):
    p = f'{c}/bundle/data/parties.jsonl.gz'; x = rl(p); i = next(i for i, r in enumerate(x) if r['facilities']); x[i]['facilities'] = ['ccn:000000']; wl(p, x); reseal(c)
@t
def pdf_altered_html_clean(c):
    L = rl(f'{c}/bundle/data/links.jsonl.gz'); P = {p['party_id']: p for p in rl(f'{c}/bundle/data/parties.jsonl.gz')}
    oidn = {P[m]['name_as_listed'] for l in L if l['level'] == 'official_id' for m in l['members']}
    n = next(P[m]['name_as_listed'] for l in L if l['level'] == 'name_only' for m in l['members'] if len(P[m]['name_as_listed']) >= 14 and P[m]['name_as_listed'] not in oidn)
    h = f'{c}/render/public.html'; orig = open(h, encoding='utf-8').read()
    sub_html(c, 'public', "<p class='note'>The names themselves are in the admin edition.</p>", f"<p>{n}</p>")
    open(h, 'w', encoding='utf-8').write(orig)       # the html stays clean; only the delivered PDF carries the name
res = {}
for k, f in T.items():
    if only and k not in only: continue
    shutil.rmtree(f'{WORK}/{k}', ignore_errors=True); os.makedirs(f'{WORK}/{k}'); c = f'{WORK}/{k}/{name}'; shutil.copytree(ED, c)
    f(c)
    r = subprocess.run(['python3', '-I', f'{HERE}/grade_owner_join.py', KEY, FIELDS, c, LQ, LD, f'{c}/g.json'], capture_output=True, text=True)
    failed = [l.split()[1] for l in r.stdout.splitlines() if l.startswith('FAIL')]
    res[k] = {'caught': r.returncode != 0 and bool(failed) and 'Traceback' not in r.stderr, 'failed_items': failed}; print(k, res[k], flush=True)
    shutil.rmtree(f'{WORK}/{k}', ignore_errors=True)
json.dump(res, open(OUT, 'w'), indent=1, sort_keys=True)
print(f"{sum(v['caught'] for v in res.values())}/{len(res)} altered copies caught")
