"""Slice list for the cross-section editions: newest sealed slice per lane per jurisdiction.
Elder care: every slice the named national roll-up pins in its SLICES.json (the WA deep slice it pins is WA's proof set).
Mental health and housing: the federal slices with the named folder suffix, plus the named WA deep slice
(checked after against atlas.sealed_bundle_registry: every seal must be a current row).
Roll-ups carry no spine rows and are listed apart.
(v1 was cut from elder care roll-up v3 with WA v25 swapped in by hand; v2 from roll-up v5, MH v9 + WA v19, housing v2 + WA v3.)
Usage: python3 -I make_slice_list.py <out.json> <elder-care roll-up folder> <mh federal suffix> <mh WA deep folder> <mh roll-up> <housing federal suffix> <housing WA deep folder> <housing roll-up>"""
import hashlib, json, os, sys, zipfile
B = '/mnt/project-files/export-format/bundles'
def seal(f):
    p = f'{B}/{f}/bundle/SHA256SUMS'
    b = open(p, 'rb').read() if os.path.exists(p) else zipfile.ZipFile(f'{B}/{f}/bundle.zip').read('SHA256SUMS')
    return hashlib.sha256(b).hexdigest()
out, EC_ROLLUP, MH_SUF, MH_WA, MH_RU, HO_SUF, HO_WA, HO_RU = sys.argv[1:9]
S = []
ec = json.load(open(f'{B}/{EC_ROLLUP}/SLICES.json'))
for s in ec['slices']:
    deep = s['folder'].startswith('wa-elder-care-cms-')
    if s['jurisdiction'] == 'WA' and not deep: raise SystemExit('roll-up pins no WA deep slice: name the WA proof slice by hand')
    S.append({'folder': s['folder'], 'lane': 'ec', 'jurisdiction': s['jurisdiction'], 'role': 'wa_proof' if deep else 'national', 'seal': s['seal']})
for f in sorted(os.listdir(B)):
    if f.startswith('us-'): continue
    if f.endswith(MH_SUF): S.append({'folder': f, 'lane': 'mh', 'jurisdiction': f[:2].upper(), 'role': 'national', 'seal': None})
    if f.endswith(HO_SUF): S.append({'folder': f, 'lane': 'ho', 'jurisdiction': f[:2].upper(), 'role': 'national', 'seal': None})
for f, l in ((MH_WA, 'mh'), (HO_WA, 'ho')): S.append({'folder': f, 'lane': l, 'jurisdiction': 'WA', 'role': 'wa_proof', 'seal': None})
for s in S:
    got = seal(s['folder'])
    if s['seal'] and s['seal'] != got: raise SystemExit(f"{s['folder']}: roll-up pin {s['seal']} != {got}")
    s['seal'] = got
rollups = [{'folder': f, 'seal': seal(f)} for f in (EC_ROLLUP, MH_RU, HO_RU)]
S.sort(key=lambda s: (s['lane'], s['jurisdiction'], s['role'], s['folder']))
json.dump({'rule': __doc__.strip(), 'slices': S, 'rollups_not_read_for_rows': rollups}, open(out, 'w'), indent=1)
print(len(S), {l: sum(1 for s in S if s['lane'] == l) for l in ('ec', 'mh', 'ho')})
