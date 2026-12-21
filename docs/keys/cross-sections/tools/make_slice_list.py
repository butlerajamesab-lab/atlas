"""Slice list for the cross-section editions: newest sealed slice per lane per jurisdiction.
MH + housing: the folders atlas.sealed_bundle_registry marks current (checked by SQL after).
Elder care (no registry rows yet): the 52 state slices the national roll-up v3 pins (SLICES.json),
and WA = the newest WA deep slice (v25, which supersedes the v24 the roll-up pins).
Roll-ups carry no spine rows and are listed apart. Usage: python3 -I make_slice_list.py <out.json>"""
import hashlib, json, os, sys, zipfile
B = '/mnt/project-files/export-format/bundles'
def seal(f):
    p = f'{B}/{f}/bundle/SHA256SUMS'
    b = open(p, 'rb').read() if os.path.exists(p) else zipfile.ZipFile(f'{B}/{f}/bundle.zip').read('SHA256SUMS')
    return hashlib.sha256(b).hexdigest()
S = []
ec = json.load(open(f'{B}/us-elder-care-federal-cms-2026-11-v3/SLICES.json'))
for s in ec['slices']:
    if s['jurisdiction'] == 'WA': continue
    S.append({'folder': s['folder'], 'lane': 'ec', 'jurisdiction': s['jurisdiction'], 'role': 'national', 'seal': s['seal']})
WA = [('wa-elder-care-cms-2026-11-v25', 'ec', 'wa_proof'), ('wa-mental-health-facilities-cms-2026q3-v19', 'mh', 'wa_proof'),
      ('wa-housing-2026-12-v3', 'ho', 'wa_proof')]
for f in sorted(os.listdir(B)):
    if f.startswith('us-'): continue
    if f.endswith('-mental-health-federal-cms-2026q3-v9'): S.append({'folder': f, 'lane': 'mh', 'jurisdiction': f[:2].upper(), 'role': 'national', 'seal': None})
    if f.endswith('-housing-federal-2026-12-v2'): S.append({'folder': f, 'lane': 'ho', 'jurisdiction': f[:2].upper(), 'role': 'national', 'seal': None})
for f, l, r in WA: S.append({'folder': f, 'lane': l, 'jurisdiction': 'WA', 'role': r, 'seal': None})
for s in S:
    got = seal(s['folder'])
    if s['seal'] and s['seal'] != got: raise SystemExit(f"{s['folder']}: roll-up pin {s['seal']} != {got}")
    s['seal'] = got
rollups = [{'folder': f, 'seal': seal(f)} for f in ('us-elder-care-federal-cms-2026-11-v3', 'us-mental-health-federal-cms-2026q3-v9', 'us-housing-federal-2026-12-v2')]
S.sort(key=lambda s: (s['lane'], s['jurisdiction'], s['role'], s['folder']))
json.dump({'rule': __doc__.strip(), 'slices': S, 'rollups_not_read_for_rows': rollups}, open(sys.argv[1], 'w'), indent=1)
print(len(S), {l: sum(1 for s in S if s['lane'] == l) for l in ('ec', 'mh', 'ho')})
