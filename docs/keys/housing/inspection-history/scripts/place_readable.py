#!/usr/bin/env python3
"""Replace the two readable PDFs, the README and the layer's grade file of the 52 placed packets with the pages that print the three inspections in the property-by-property table, add the page check,
and write the new placement record. Sealed files are not written: every other placed file must still equal the earlier record.
Usage: python3 -I place_readable.py <pages_dir> <earlier placement-record.json> <new placement-record.json> <project files root>"""
import concurrent.futures, glob, hashlib, json, os, shutil, sys, time
PG, OLD, NEW, ROOT = sys.argv[1:5]
def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for x in iter(lambda: f.read(1 << 20), b''): h.update(x)
    return h.hexdigest()
rec = {f['path']: f for f in json.load(open(OLD))['files']}; changed = []
LINE = '- readable-check.json: every line of the inspection column in both readable editions equals the sealed records, and nothing else on the pages changed but one note.'
def one(st):
    d = f'{PG}/{st}'; c = json.load(open(f'{d}/readable-check.json')); g = json.load(open(f'{d}/grade-history.json')); gi = g.get('results') or g['items']
    if c['result'] != 'PASS' or c['bundle'] != st or len(gi) != 16 or any(i['result'] != 'PASS' for i in gi): raise SystemExit(f'{st}: a check does not pass; not placed')
    pdfs = sorted(glob.glob(f'{d}/*.pdf')); folder = next(os.path.dirname(p) for p in rec if p.endswith('/' + os.path.basename(pdfs[0]))); out = []
    r = open(f'{ROOT}/{folder}/README.md', encoding='utf-8').read(); a = '- split-result.json:'; assert r.count(a) == 1
    if LINE not in r: r = r.replace(a, LINE + '\n' + a)
    open(f'{d}/README.md', 'w', encoding='utf-8').write(r); assert len(pdfs) == 2
    for s, n in [(p, os.path.basename(p)) for p in pdfs] + [(f'{d}/README.md', 'README.md'), (f'{d}/readable-check.json', 'readable-check.json'), (f'{d}/grade-history.json', 'grade-result-inspection-history.json')]:
        t = f'{ROOT}/{folder}/{n}'; shutil.copyfile(s, t); out.append({'path': f'{folder}/{n}', 'sha256': sha(s), 'bytes': os.path.getsize(s)})
    return out
with concurrent.futures.ThreadPoolExecutor(4) as ex:
    for o in ex.map(one, sorted(x for x in os.listdir(PG) if len(x) == 2)): changed += o
diff = [f for f in changed if rec.get(f['path'], {}).get('sha256') != f['sha256']]
for f in changed: rec[f['path']] = f
files = [rec[k] for k in sorted(rec)]; time.sleep(10)
with concurrent.futures.ThreadPoolExecutor(8) as ex: ok = list(ex.map(lambda f: os.path.getsize(f"{ROOT}/{f['path']}") == f['bytes'] and sha(f"{ROOT}/{f['path']}") == f['sha256'], files))
fails = [f['path'] for f, k in zip(files, ok) if not k]
json.dump({'placed': len(files), 'bytes': sum(f['bytes'] for f in files), 'second_read_back_failures': fails, 'changed_or_new': [f['path'] for f in diff], 'files': files}, open(NEW, 'w'), indent=1)
print(len(files), 'files', sum(f['bytes'] for f in files), 'bytes;', len(diff), 'changed or new; read-back failures', len(fails))
