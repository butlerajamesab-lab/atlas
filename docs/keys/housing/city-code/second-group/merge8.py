"""Join the second group's row-level recount to the first round's, unchanged. Usage: merge8.py <first round pull folder> <second group pull folder> <out folder with part_*.json and raw/rows_*.csv>
Writes <out>/city_ties.json and <out>/city_code_rows_recount.json for all 15 cities, and the raw files the builds read. The first eight cities' ties, counts and files stay the same bytes."""
import collections, csv, glob, hashlib, json, os, shutil, sys
A, B, OUT = sys.argv[1:4]; J = lambda p: json.load(open(p, encoding='utf-8')); sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
D = lambda o: json.dumps(o, indent=1, sort_keys=True, ensure_ascii=False) + '\n'; NEW = ('cle', 'col', 'det', 'ind', 'lou', 'pit', 'stl')
def put(p, s): open(p, 'w', encoding='utf-8').write(s)
R, T = J(A + '/city_code_rows_recount.json'), J(A + '/city_ties.json')
assert sha(A + '/city_ties.json') == R['ties_sha256'] and not set(NEW) & set(T)
for f, h in R['inputs'].items():
    assert sha(f'{A}/raw/{f}') == h, f
    if f != 'hud_geo.json': shutil.copyfile(f'{A}/raw/{f}', f'{OUT}/raw/{f}')
for c in NEW:
    P = J(f'{OUT}/part_{c}.json'); T[c] = P['ties']; R['inputs'][f'rows_{c}.csv'] = sha(f'{OUT}/raw/rows_{c}.csv')
    for l, x in P['counts'].items(): R['counts'][f'{c}|{l}'] = x
    R.setdefault('whole_files', {})[c] = {'file': f'{c}.csv', 'sha256': sha(f'{B}/raw/{c}.csv'), 'rows': P['rows_in_file'], 'places': P['places_in_file']}
G = J(A + '/raw/hud_geo.json'); g8 = J(B + '/raw/hud_geo.json'); new = {k: v for k, v in g8.items() if k.split('|')[0] in NEW}; assert not set(G) & set(new)
put(OUT + '/raw/hud_geo.json', json.dumps({**G, **new}, sort_keys=True, ensure_ascii=False) + '\n')
W = J(A + '/raw/city_file_descriptions.json'); w8 = J(B + '/raw/city_file_descriptions8.json'); assert not set(W) & set(w8)
put(OUT + '/raw/city_file_descriptions.json', D({**W, **w8}))
for f in ('hud_geo.json', 'city_file_descriptions.json'): R['inputs'][f] = sha(f'{OUT}/raw/{f}')
put(OUT + '/city_ties.json', D(T)); R['ties_sha256'] = sha(OUT + '/city_ties.json'); put(OUT + '/city_code_rows_recount.json', D(R))
print({c: [sum(bool(e['two_detail']) for e in x['ties']) for x in t.values()] for c, t in T.items()})
