#!/usr/bin/env python3
"""Place the editions with HUD's inspection file of December 1, 2026: 51 slices (compact), Washington v8 and roll-up v8 (whole), reading every file back twice.
Refuses a packet that misses a shared check or an item of the layer's grade, that differs from the edition before outside the layer, whose replay differs, or whose seal differs between folder, zip and results.
Usage: python3 -I place_history.py <dest_bundles_dir>      (graded folders under /tmp/h3/final, roll-up under /tmp/h3/ru)"""
import concurrent.futures, hashlib, json, os, shutil, sys, time, zipfile
DEST = sys.argv[1]; F, R, P = '/tmp/h3/final', '/tmp/h3/ru', '/tmp/h3/place'; H = os.path.dirname(os.path.abspath(__file__)); N = os.path.join(H, '../../national'); os.makedirs(P, exist_ok=True)
J = lambda p: json.load(open(p, encoding='utf-8'))
K = J(f'{N}/US_HOUSING_FEDERAL_SLICE_KEY_v0.13.json'); PJ = K['per_jurisdiction']; WK = J(f'{H}/../../WA_HOUSING_BUNDLE_KEY_v0.10.json')['edition_v0_10']
ARCHIVE = 'Earlier versions are kept in the archive bucket luminari-project-archive; project files keep only the current one (Alexander, 2026-12-21).'
CITY = set(K['city_code_v0_10']['states']); placed = []
def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for x in iter(lambda: f.read(1 << 20), b''): h.update(x)
    return h.hexdigest()
def put(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True); want = sha(src); shutil.copyfile(src, dst)
    if sha(dst) != want: raise SystemExit(f'READ-BACK FAILED: {dst}')
    placed.append((dst, want, os.path.getsize(src)))
def seal_of(b):
    seal = J(f'{b}/export_meta.json')['seal']
    with zipfile.ZipFile(b + '.zip') as z:
        sums = z.read('SHA256SUMS')
        for l in sums.decode().splitlines():
            h, name = l.split('  ', 1)
            if hashlib.sha256(z.read(name)).hexdigest() != h: raise SystemExit(f'{b}.zip: {name} does not match')
    if hashlib.sha256(sums).hexdigest() != seal or sha(f'{b}/SHA256SUMS') != seal: raise SystemExit(f'{b}: seals differ')
    return seal
def n(v): return f'{v:,}'
def packet(ST):
    s = ST.lower(); src = f'{F}/{s}'; seal = seal_of(f'{src}/bundle'); folder, sup = ('wa-housing-2026-12-v8', WK['supersedes']) if ST == 'WA' else (PJ[ST]['folder'], PJ[ST]['supersedes'])
    V = 'v' + folder.rsplit('-v', 1)[1]; x, sp, g, m = J(f'{src}/check-result.json'), J(f'{src}/split-result.json'), J(f'{src}/grade-history.json'), J(f'{src}/bundle/manifest.json')
    gi = g.get('results') or g.get('items'); c = J(f'{F}/city-{s}.json') if ST in CITY else None
    if x['unmet'] or x['status'] != 'complete' or sp['other_differences'] or len(gi) != 16 or any(i['result'] != 'PASS' for i in gi) or m['supersedes'] != sup or sha(f'{src}/rp/bundle/SHA256SUMS') != seal \
            or (c and (c['passed'] != c['items'] or c['bundle_seal'] != seal)):
        raise SystemExit(f'{ST}: a check, the grade, the comparison or the replay does not pass; not placed')
    T = {t['id']: t for t in m['totals']}; name = m['state_profile']['name'] if 'name' in m.get('state_profile', {}) else PJ.get(ST, {}).get('name', 'Washington'); v = lambda i: T[i]['value']
    readme = '\n'.join([f'# {name} housing ({folder}): the last three HUD inspections of each property', '', f'**Seal:** `{seal}` (sha256 of SHA256SUMS inside bundle.zip; recompute it from the zip).',
        '**Status:** DRAFT. Not a notice. Nothing has been sent anywhere.', f'**Supersedes:** {sup}. {ARCHIVE}', '', '## What is new', '',
        f"HUD's multifamily inspection file dated December 1, 2026, in its Excel and PDF editions: up to three inspections for each of {n(v('T101'))} properties. Everything else equals the version before (split-result.json)" + (', but for one corrected word in a gap' if sp.get('one_word_corrected') else '') + '.', '',
        f"- Two latest scores both under 60: {n(v('T103'))}. HUD's rule (24 CFR 5.711(i)) says such a property may be referred for enforcement.",
        f"- Latest score 30 or less: {n(v('T104')[1])}. The rule says such a property shall be referred. Latest score under 60: {n(v('T104')[0])}.",
        f"- HUD's letter c, at least one life-threatening deficiency, on one or more listed scores: {n(v('T105')[0])}; on two or more: {n(v('T105')[1])}.", '', '## How to read it', '',
        "- The score is HUD's published score. It is never used here to order, rank or color properties.", '- The file does not say whether HUD referred any property. Some latest scores are many years old; each one carries its date.',
        '- A score with no letter does not say whether hazards were found. A listed inspection without a score is blank, never 0.', "- Where HUD's two editions print different inspections for a property, both are shown and it is left out of the counts.",
        '- Public housing is not in this file.', '', '## What is here', '', ('- bundle/ and bundle.zip: every sealed file.' if ST == 'WA' else '- bundle.zip: every sealed file, byte for byte. export_meta.json holds the seal.'), f'- {ST}-housing-readable-DRAFT-{V}-public.pdf and -admin.pdf.',
        '- end-check-result.json: the shared 12 checks, 12 of 12 pass.', '- grade-result-inspection-history.json: 16 of 16 items pass against export.key.us-housing-inspection-history-2026-12 v0.2, committed before this build.',
        *([f"- grade-result-city-code.json: {c['passed']} of {c['items']} items pass on the city layer."] if c else []), '- split-result.json: what differs from the version before, and that nothing outside the new layer does.', '',
        'A second build from copied inputs in another folder gave the same seal.', ''])
    open(f'{P}/README-{s}.md', 'w', encoding='utf-8').write(readme); d = os.path.join(DEST, folder); files = [('bundle.zip',) * 2, (f'{ST}-housing-readable-DRAFT-{V}-public.pdf',) * 2, (f'{ST}-housing-readable-DRAFT-{V}-admin.pdf',) * 2,
        ('check-result.json', 'end-check-result.json'), ('grade-history.json', 'grade-result-inspection-history.json'), ('split-result.json',) * 2]
    if ST == 'WA': files += [(os.path.relpath(os.path.join(r, f), src),) * 2 for r, _, fs in os.walk(f'{src}/bundle') for f in sorted(fs)]
    else: files.append(('bundle/export_meta.json', 'export_meta.json'))
    for a, b in files: put(f'{src}/{a}', f'{d}/{b}')
    if c: put(f'{F}/city-{s}.json', f'{d}/grade-result-city-code.json')
    tm = f'/tmp/h3/tamper-{s}-all.json'
    if os.path.exists(tm): put(tm, f'{d}/altered-copies-inspection-history.json')
    put(f'{P}/README-{s}.md', f'{d}/README.md')
    z = lambda f: os.path.getsize(f'{src}/bundle/data/{f}')
    return {'jurisdiction': ST, 'folder': folder, 'seal': seal, 'supersedes': sup, 'properties': v('T101'), 'two_in_a_row_under_60': v('T103'), 'latest_30_or_less': v('T104')[1], 'explorer_index_gz_bytes': z('explorer_index.json.gz'), 'records_spine_gz_bytes': z('records_spine.json.gz')}
with concurrent.futures.ThreadPoolExecutor(4) as ex: rows = list(ex.map(packet, sorted(PJ) + ['WA']))
assert K['scope']['washington']['seal'] == rows[-1]['seal']
json.dump({'keys': ['inspection history v0.2', 'national v0.12', 'Washington v0.10'], 'packets': rows}, open(f'{P}/packets-results.json', 'w'), indent=1)
d = os.path.join(DEST, K['rollup']['folder']); rs = seal_of(f'{R}/out/bundle')
rg, rc, rt, rm = J(f'{R}/grade-rollup-v0.13.json'), J(f'{R}/check-result.json'), J(f'{R}/tamper-results.json'), J(f'{R}/out/bundle/manifest.json')
assert rg['passed'] == len(rg['items']) and not rc['unmet'] and all(t['caught'] for t in rt['tests']) and rt['rollup_seal'] == rs == sha(f'{R}/rp/out/bundle/SHA256SUMS') and rm['supersedes'] == K['rollup']['supersedes']
assert {p['jurisdiction']: p['seal'] for p in rm['pins']} == {r['jurisdiction']: r['seal'] for r in rows}
U = {x['id']: x['value'] for x in rm['totals']}
open(f'{P}/README-us.md', 'w', encoding='utf-8').write('\n'.join([f"# United States housing roll-up, eighth version ({K['rollup']['folder']})", '', f'**Seal:** `{rs}` (sha256 of `bundle/SHA256SUMS`)',
    '**Status:** DRAFT. Not a notice. Nothing has been sent anywhere.', f"**Supersedes:** {rm['supersedes']}. {ARCHIVE}", '', "It pins 52 sealed bundles, each with HUD's inspection file of December 1, 2026.", '', '## New in v8', '',
    f"- {n(U['U16'][0])} multifamily properties, {n(U['U16'][2])} with two or more scores and {n(U['U16'][3])} with three.", f"- Two latest scores both under 60: {U['U17'][0]}, {U['U17'][1]} of them with a rent assistance contract. HUD's rule says such a property may be referred.",
    f"- Latest score 30 or less: {U['U18'][1]}, {U['U18'][2]} with a rent assistance contract. The rule says such a property shall be referred. The file does not say whether any was.",
    f"- A life-threatening deficiency marked on at least one listed score: {n(U['U19'][0])}. Newer scores carry no mark, so the full number is not known.", '- U01 to U15 are the seventh roll-up\'s, unchanged. Members stand in alphabetical order, never by count.', '', '## What is here', '',
    f"- `bundle/` and `bundle.zip`; the readable PDF; the shared 12 checks; the grade ({rg['passed']} of {len(rg['items'])}); altered copies ({rt['caught']}); `packets-results.json`.", '']))
for root, _, fs in os.walk(f'{R}/out/bundle'):
    for f in sorted(fs): put(os.path.join(root, f), os.path.join(d, 'bundle', os.path.relpath(os.path.join(root, f), f'{R}/out/bundle')))
for a, b in [(f'{R}/out/bundle.zip', 'bundle.zip'), (f'{R}/out/US-housing-rollup-readable-DRAFT-v8.pdf', 'US-housing-rollup-readable-DRAFT-v8.pdf'), (f'{R}/check-result.json', 'end-check-result.json'), (f'{R}/grade-rollup-v0.13.json', 'grade-result-key-v0.13.json'),
             (f'{R}/tamper-results.json', 'tamper-results.json'), (f'{P}/packets-results.json', 'packets-results.json'), (f'{P}/README-us.md', 'README.md')]: put(a, f'{d}/{b}')
time.sleep(10)
with concurrent.futures.ThreadPoolExecutor(8) as ex: ok = list(ex.map(lambda t: os.path.exists(t[0]) and os.path.getsize(t[0]) == t[2] and sha(t[0]) == t[1], placed))
bad = [p[0] for p, o in zip(placed, ok) if not o]; root = os.path.dirname(os.path.dirname(os.path.abspath(DEST)))
rec = {'placed': len(placed), 'bytes': sum(x for *_, x in placed), 'second_read_back_failures': bad, 'files': [{'path': os.path.relpath(p, root), 'sha256': h, 'bytes': x} for p, h, x in sorted(placed)]}
json.dump(rec, open(f'{P}/placement-record.json', 'w'), indent=1)
if not bad: LANE = os.path.join(root, 'housing-lane/national-2026-12-v7'); os.makedirs(LANE, exist_ok=True); shutil.copyfile(f'{P}/placement-record.json', f'{LANE}/placement-record.json'); shutil.copyfile(f'{R}/in/manifest-inputs.json', f'{LANE}/rollup-manifest-inputs.json')
print('roll-up', rs[:12], rec['placed'], 'files', rec['bytes'], 'bytes; read-back failures', len(bad)); sys.exit(bool(bad))
