"""Altered copies for the version 4 checker test. Each copy is re-sealed (SHA256SUMS rewritten) where the bundle is touched,
so only the check that reads the content can catch it. Usage: python3 -I tamper_v4.py <good editions dir> <out dir>"""
import gzip, hashlib, io, json, os, shutil, sys, csv, subprocess
G, O = sys.argv[1], sys.argv[2]
sha = lambda b: hashlib.sha256(b).hexdigest()
def gz(b):
    bio = io.BytesIO()
    with gzip.GzipFile(filename='', mode='wb', fileobj=bio, mtime=0, compresslevel=9) as g: g.write(b)
    return bio.getvalue()
def copy(sp, n):
    e = f'us-cross-section-{sp}-2026-12-v4'; d = f'{O}/t{n}/{e}'
    if os.path.exists(f'{O}/t{n}'): shutil.rmtree(f'{O}/t{n}')
    shutil.copytree(f'{G}/{e}', d); return d
def idx(d): return [json.loads(l) for l in gzip.open(f'{d}/bundle/data/name_index.jsonl.gz', 'rt', encoding='utf-8')]
def put(d, lines):
    open(f'{d}/bundle/data/name_index.jsonl.gz', 'wb').write(gz(''.join(json.dumps(x, sort_keys=True, ensure_ascii=False) + '\n' for x in lines).encode()))
    reseal(d)
def reseal(d):
    b = f'{d}/bundle'; names = [l.split('  ', 1)[1] for l in open(f'{b}/SHA256SUMS').read().splitlines()]
    open(f'{b}/SHA256SUMS', 'w').write(''.join(f"{sha(open(f'{b}/{n}', 'rb').read())}  {n}\n" for n in names))
# 1 an index line dropped
d = copy('prescriber', 1); L = idx(d); put(d, L[:100] + L[101:]); print('t1 prescriber: one index line dropped')
# 2 a role word changed
d = copy('exclusions', 2); L = idx(d)
i = next(i for i, x in enumerate(L) if any(dd[1] == 'EXCLTYPE' for dd in x['details']))
for dd in L[i]['details']:
    if dd[1] == 'EXCLTYPE': dd[3] = '1128b4' if dd[3] != '1128b4' else '1128a1'
put(d, L); print('t2 exclusions: one exclusion type changed')
# 3 an admin row put into the index
d = copy('real-estate', 3); L = idx(d)
adm = next(json.loads(l) for l in gzip.open(f'{d}/bundle/data/rows.jsonl.gz', 'rt', encoding='utf-8') if json.loads(l)['row']['visibility'] == 'admin')
r = adm['row']; b0 = next(x for x in L if x['section'] == 'B')
L.append({**b0, 'key_system': r['key_system'], 'key_value': r['key_value'], 'name_as_listed': r['name_as_listed'], 'folder': adm['folder'], 'lane': adm['lane'], 'jurisdiction': adm['jurisdiction'], 'entity_id': r['entity_id'], 'spine_row_id': r['spine_row_id'], 'section': 'A'})
put(d, L); print('t3 real estate: one admin row put into the index')
# 4 two entries out of order
d = copy('management-agent', 4); L = idx(d)
k = lambda x: (x['key_system'], x['key_value']); a = k(L[0]); j = next(i for i, x in enumerate(L) if k(x) != a); b = k(L[j]); m = next(i for i, x in enumerate(L) if i > j and k(x) != b)
put(d, L[j:m] + L[:j] + L[m:]); print('t4 management agent: first two entries swapped')
# 5 a PDF that leaves one entry out (bundle untouched)
d = copy('provider-number', 5); L = idx(d); keep = open(f'{d}/bundle/data/name_index.jsonl.gz', 'rb').read()
kk = k(L[300]); open(f'{d}/bundle/data/name_index.jsonl.gz', 'wb').write(gz(''.join(json.dumps(x, sort_keys=True, ensure_ascii=False) + '\n' for x in L if k(x) != kk).encode()))
subprocess.run(['python3', '-I', '/mnt/project-files/cross-sections/tools/render_cross_section_edition.py', d], check=True, capture_output=True)
open(f'{d}/bundle/data/name_index.jsonl.gz', 'wb').write(keep)
# the spreadsheets written by that render also lack the entry: put the good ones back so only the PDF check can catch it
for kind in ('public', 'admin'): shutil.copy(f"{G}/{os.path.basename(d)}/{os.path.basename(d)}-names-{kind}.csv", d)
print('t5 provider number: PDFs printed without one entry', kk)
# 6 an admin row in the public spreadsheet
d = copy('money-influence', 6); e = os.path.basename(d)
pub = open(f'{d}/{e}-names-public.csv', 'rb').read().decode('utf-8-sig'); adm_ = list(csv.reader(io.StringIO(open(f'{d}/{e}-names-admin.csv', 'rb').read().decode('utf-8-sig'), newline='')))
row = next(r for r in adm_[1:] if r[adm_[0].index('visibility')] == 'admin'); row[adm_[0].index('visibility')] = 'public'; row[0] = 'A'
bio = io.StringIO(newline=''); csv.writer(bio, lineterminator='\r\n').writerow(row)
open(f'{d}/{e}-names-public.csv', 'wb').write(('\ufeff' + pub + bio.getvalue()).encode()); print('t6 money and influence: one admin row added to the public spreadsheet')
# 7 a role cell changed in the public spreadsheet
d = copy('prescriber', 7); e = os.path.basename(d)
rows = list(csv.reader(io.StringIO(open(f'{d}/{e}-names-public.csv', 'rb').read().decode('utf-8-sig'), newline=''))); c = rows[0].index('prescriber type'); rows[5][c] = 'Psychiatry' if rows[5][c] != 'Psychiatry' else 'Dentist'
bio = io.StringIO(newline=''); csv.writer(bio, lineterminator='\r\n').writerows(rows)
open(f'{d}/{e}-names-public.csv', 'wb').write(('\ufeff' + bio.getvalue()).encode()); print('t7 prescriber: one prescriber type changed in the public spreadsheet')
# 8 Section B lines grouped by name (two lines given one key)
d = copy('real-estate', 8); L = idx(d); Bi = [i for i, x in enumerate(L) if x['section'] == 'B']
L[Bi[1]]['spine_row_id'] = L[Bi[0]]['spine_row_id']; L[Bi[1]]['folder'] = L[Bi[0]]['folder']
put(d, L); print('t8 real estate: two Section B lines folded into one entry')
# 9 a PDF that leaves out one value of one entry, where the next entry prints the same value (bundle untouched; review of PR 187)
d = copy('prescriber', 9); L = idx(d); keep = open(f'{d}/bundle/data/name_index.jsonl.gz', 'rb').read()
ent = []
for i, x in enumerate(L):
    if ent and k(L[ent[-1][0]]) == k(x): ent[-1].append(i)
    else: ent.append([i])
pick = None
for a, b in zip(ent, ent[1:]):
    if len(a) == 1 and len(b) == 1 and L[a[0]]['section'] == L[b[0]]['section'] == 'A':
        va = {(dd[1], dd[3]) for dd in L[a[0]]['details'] if dd[2] == 'pdf' and dd[0] != 'CMS flag' and len(dd[3]) > 6}; vb = {(dd[1], dd[3]) for dd in L[b[0]]['details'] if dd[2] == 'pdf'}
        other = ' '.join(str(dd[3]) for dd in L[a[0]]['details']) + (L[a[0]]['entity_name_as_listed'] or '')
        both = [t for t in va & vb if other.count(t[1]) == 1]
        if both: pick = (a[0], sorted(both)[0]); break
i, (fld, val) = pick
L2 = [dict(x) for x in L]; L2[i] = {**L[i], 'details': [dd for dd in L[i]['details'] if dd[1] != fld]}
open(f'{d}/bundle/data/name_index.jsonl.gz', 'wb').write(gz(''.join(json.dumps(x, sort_keys=True, ensure_ascii=False) + '\n' for x in L2).encode()))
subprocess.run(['python3', '-I', '/mnt/project-files/cross-sections/tools/render_cross_section_edition.py', d], check=True, capture_output=True)
open(f'{d}/bundle/data/name_index.jsonl.gz', 'wb').write(keep)
for kind in ('public', 'admin'): shutil.copy(f"{G}/{os.path.basename(d)}/{os.path.basename(d)}-names-{kind}.csv", d)
print('t9 prescriber: PDFs printed without one value of one entry; the next entry prints the same value', k(L[i]), fld, val)
# 10 the admin spreadsheet repeats one public row and leaves another out (review of PR 187)
d = copy('exclusions', 10); e = os.path.basename(d)
rows = list(csv.reader(io.StringIO(open(f'{d}/{e}-names-admin.csv', 'rb').read().decode('utf-8-sig'), newline=''))); v_ = rows[0].index('visibility')
pubi = [n for n, r in enumerate(rows) if n and r[v_] == 'public']; rows[pubi[1]] = list(rows[pubi[0]])
bio = io.StringIO(newline=''); csv.writer(bio, lineterminator='\r\n').writerows(rows)
open(f'{d}/{e}-names-admin.csv', 'wb').write(('\ufeff' + bio.getvalue()).encode()); print('t10 exclusions: the admin spreadsheet repeats one public row and leaves another out')
# 11 a row its slice re-issued is carried with its visibility changed (re-sealed): the earlier row then has no equal row here
d = copy('exclusions', 11)
cfw = json.load(open(f'{d}/bundle/data/carry_forward.json')); target = next(x['reissued_as'] for x in cfw['gone_rows'] if x['reissued_as'])
R_ = [json.loads(l) for l in gzip.open(f'{d}/bundle/data/rows.jsonl.gz', 'rt', encoding='utf-8')]
for x in R_:
    if x['row']['spine_row_id'] == target: x['row']['visibility'] = 'admin'; x['row']['visibility_reason'] = 'altered copy'
open(f'{d}/bundle/data/rows.jsonl.gz', 'wb').write(gz(''.join(json.dumps(x, sort_keys=True, ensure_ascii=False) + '\n' for x in R_).encode()))
reseal(d); print('t11 exclusions: one re-issued row carried with its visibility changed to admin (re-sealed)')
