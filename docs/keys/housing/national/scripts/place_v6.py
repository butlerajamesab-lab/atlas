#!/usr/bin/env python3
"""Place the six slices that gained a city (Ohio and Pennsylvania v6, Michigan, Indiana, Kentucky and Missouri v5, compact) and roll-up v7 (whole) in project files, reading every
file back twice. The five other city slices (v5), the 40 v4 slices and Washington v7 stay as they are.
Refuses a slice that misses any check, grade or altered copy, that differs from v4 outside the city layer, whose replay differs, or whose seal differs between folder, zip and results.
Usage: python3 -I place_v6.py <dest_bundles_dir>"""
import hashlib, json, os, shutil, sys, time, zipfile
DEST = sys.argv[1]; H = '/tmp/hnat'; P = f'{H}/place8'; N = '/home/user/atlas/docs/keys/housing/national'; os.makedirs(P, exist_ok=True)
J = lambda p: json.load(open(p, encoding='utf-8'))
K = J(f'{N}/US_HOUSING_FEDERAL_SLICE_KEY_v0.11.json'); PJ = K['per_jurisdiction']
ARCHIVE = 'Earlier versions are kept in the archive bucket luminari-project-archive; project files keep only the current one (Alexander, 2026-12-21).'
placed = []
def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for x in iter(lambda: f.read(1 << 20), b''): h.update(x)
    return h.hexdigest()
def put(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True); want = sha(src); shutil.copyfile(src, dst)
    if sha(dst) != want: raise SystemExit(f'READ-BACK FAILED: {dst}')
    placed.append((dst, want, os.path.getsize(src)))
def seal_of(b, zp):
    seal = J(f'{b}/export_meta.json')['seal']
    with zipfile.ZipFile(zp) as z:
        sums = z.read('SHA256SUMS')
        for l in sums.decode().splitlines():
            h, name = l.split('  ', 1)
            if hashlib.sha256(z.read(name)).hexdigest() != h: raise SystemExit(f'{zp}: {name} does not match')
    if hashlib.sha256(sums).hexdigest() != seal or sha(f'{b}/SHA256SUMS') != seal: raise SystemExit(f'{b}: seals differ')
    return seal
LIMITS = {'Cleveland': 'Most of Cleveland\'s notices here are about elevators (935 of 1,011 at HUD-assisted properties). The total does not describe apartments.', 'Columbus': 'Columbus lists cases, not violations. Its file does not say which case found one.',
          'Detroit': 'Detroit tickets that were dismissed or found not responsible are never counted as violations.', 'Indianapolis': 'Every Indianapolis match rests on the address alone, so all of them are in the admin edition only.',
          'Louisville': 'Louisville\'s file holds only site visits of its last 30 days.', 'St. Louis': 'St. Louis\'s file holds only inspections of the past 90 days.', 'Pittsburgh': 'Pittsburgh\'s file starts in June 2020.'}
rows = []
for ST in K['city_code_v0_10']['members_built_on_v0_11']:
    s, j = ST.lower(), PJ[ST]; V = 'v' + j['folder'].rsplit('-v', 1)[1]; ORD = {'v5': 'fifth', 'v6': 'sixth'}[V]; src = f'{H}/f8/{s}'; seal = seal_of(f'{src}/bundle', f'{src}/bundle.zip')
    g, c, x, sp, tm, m = J(f'{src}/grade-result.json'), J(f'{src}/grade-city.json'), J(f'{src}/check-result.json'), J(f'{src}/split-result.json'), J(f'{H}/tam8-{s}.json'), J(f'{src}/bundle/manifest.json')
    if sp['other_differences'] or g['failed'] or g['not_graded'] != ['S03'] or c['passed'] != c['items'] or c['bundle_seal'] != seal or x['unmet'] or x['status'] != 'complete' or tm['caught'] != tm['of'] or tm['untouched_copy_fails'] \
            or sha(f'{H}/rp8/{s}/bundle/SHA256SUMS') != seal or m['supersedes'] != j['supersedes']:
        raise SystemExit(f'{ST}: a check, grade, altered copy or replay does not pass; not placed')
    L = m['city_code_layer']; names = ' and '.join(L['cities'])
    lines = [f"- {t['what']}: {' / '.join(f'{v:,}' if isinstance(v, int) else v for v in t['value'])}." for t in m['totals'] if int(t['id'][1:]) >= 60 and t.get('visibility') != 'admin']
    n_rec = json.load(open(f'{src}/bundle/data/records.json', encoding='utf-8')); n_city = sum(r['stream'] == 'city_code_record' for r in n_rec)
    readme = '\n'.join([f"# {j['name']} housing, {ORD} version ({j['folder']}): city code records", '', f'**Seal:** `{seal}` (sha256 of SHA256SUMS inside bundle.zip; recompute it from the zip).',
        '**Status:** DRAFT. Not a notice. Nothing has been sent anywhere.', f"**Supersedes:** {j['supersedes']}. {ARCHIVE}", '', '## What is new', '',
        f"Code records of {names}, set beside HUD's property and public housing addresses. {n_city:,} city records are carried. Everything else equals the fourth version, line for line.", '', *lines, '', '## How to read it', '',
        '- No city file prints a HUD property number. A tie needs the same street address and two map points within 250 metres, and is labeled "address and map location match, not an official ID" '
        '(Alexander, 2026-12-22: "Public, with a label"). A match on the address alone is in the admin edition only.',
        "- An address with no city record is not shown to be free of violations: HUD gives one address for a property that can have many buildings.",
        '- "not known" means the city\'s file does not say which records are violations or, for Indianapolis, prints no map point to check a match with.",
        *[f'- {x}' for c, x in LIMITS.items() if c in L['cities']],
        "',
        "- One city's numbers can't be set against another's. Nothing here says who was responsible for a record.",
        '- Left out on purpose: apartments, inspectors\' and complainants\' words, contact addresses, and the present parcel owner. Tenants and people who complained are never named.', '', '## What is here', '',
        '- bundle.zip: every sealed file, byte for byte. export_meta.json holds the seal.', f'- {ST}-housing-readable-DRAFT-{V}-public.pdf and -admin.pdf.',
        f"- end-check-result.json: the shared 12 checks, {sum(v['pass'] for v in x['checks'].values())} of {len(x['checks'])} pass.",
        f"- grade-result-key-v0.11.json: {g['passed']} of {g['of']} items of the national key pass on everything outside the city layer (split-result.json shows it equals the fourth version).",
        f"- grade-result-city-code.json: {c['passed']} of {c['items']} items pass on the city layer against export.key.us-housing-city-code-2026-12 v0.8.",
        f"- altered-copies-city-code.json: {tm['caught']} of {tm['of']} altered copies caught.", '',
        'A second build from copied inputs in another folder gave the same seal.', ''])
    open(f'{P}/README-{s}.md', 'w', encoding='utf-8').write(readme); d = os.path.join(DEST, j['folder'])
    for a, b in [('bundle.zip',) * 2, ('bundle/export_meta.json', 'export_meta.json'), (f'{ST}-housing-readable-DRAFT-{V}-public.pdf',) * 2, (f'{ST}-housing-readable-DRAFT-{V}-admin.pdf',) * 2,
                 ('check-result.json', 'end-check-result.json'), ('grade-result.json', 'grade-result-key-v0.11.json'), ('grade-city.json', 'grade-result-city-code.json'), ('split-result.json',) * 2]:
        put(f'{src}/{a}', f'{d}/{b}')
    put(f'{H}/tam8-{s}.json', f'{d}/altered-copies-city-code.json'); put(f'{P}/README-{s}.md', f'{d}/README.md')
    rows.append({'jurisdiction': ST, 'folder': j['folder'], 'seal': seal, 'supersedes': j['supersedes'], 'city_records': n_city, 'records': len(n_rec), 'national': [g['passed'], g['of']], 'city': [c['passed'], c['items']],
                 'altered_copies': [tm['caught'], tm['of']], 'explorer_index_gz_bytes': os.path.getsize(f'{src}/bundle/data/explorer_index.json.gz'), 'records_spine_gz_bytes': os.path.getsize(f'{src}/bundle/data/records_spine.json.gz')})
    print(ST, seal[:12], n_city, flush=True)
json.dump({'key': 'v0.11', 'slices': rows}, open(f'{P}/slices-v6-results.json', 'w'), indent=1); shutil.copy(f'{P}/slices-v6-results.json', f'{N}/proof/national-v6-city-results.json')
R = f'{H}/ru8'; d = os.path.join(DEST, K['rollup']['folder']); rs = seal_of(f'{R}/out/bundle', f'{R}/out/bundle.zip')
rg, rc, rt, rm = J(f'{R}/grade-rollup-v0.11.json'), J(f'{R}/check-result.json'), J(f'{R}/tamper-results.json'), J(f'{R}/out/bundle/manifest.json')
assert rg['passed'] == len(rg['items']) and not rc['unmet'] and all(t['caught'] for t in rt['tests']) and rt['rollup_seal'] == rs == sha(f'{R}/rp/out/bundle/SHA256SUMS') and rm['supersedes'] == K['rollup']['supersedes']
U = {x['id']: x['value'] for x in rm['totals']}
open(f'{P}/README-us.md', 'w', encoding='utf-8').write('\n'.join([f"# United States housing roll-up, seventh version ({K['rollup']['folder']})", '', f'**Seal:** `{rs}` (sha256 of `bundle/SHA256SUMS`)',
    '**Status:** DRAFT. Not a notice. Nothing has been sent anywhere.', f"**Supersedes:** {rm['supersedes']}. {ARCHIVE}", '', "It pins 52 sealed bundles: eleven slices with city code records (Ohio and Pennsylvania v6, nine v5), 40 v4 slices, and Washington's own v7.", '', '## New in v7', '',
    f"- City code records of fifteen cities, seven of them new: {U['U14'][0]:,} HUD-assisted addresses looked up, {U['U14'][1]:,} with a city record on both address and map location; {U['U15'][0]:,} public housing addresses looked up, {U['U15'][1]:,} with one.",
    '- Each city is on its own line, in alphabetical order, and never added up: each city inspects and publishes in its own way.', '- U01 to U13 and the first eight cities\' lines are the sixth roll-up\'s, unchanged.', '', '## What is here', '',
    f"- `bundle/` and `bundle.zip`; the readable PDF; the shared 12 checks ({sum(v['pass'] for v in rc['checks'].values())} of {len(rc['checks'])}); the grade ({rg['passed']} of {len(rg['items'])}); altered copies ({rt['caught']}); `slices-results.json`.", '']))
for root, _, fs in os.walk(f'{R}/out/bundle'):
    for f in sorted(fs): put(os.path.join(root, f), os.path.join(d, 'bundle', os.path.relpath(os.path.join(root, f), f'{R}/out/bundle')))
for a, b in [(f'{R}/out/bundle.zip', 'bundle.zip'), (f'{R}/out/US-housing-rollup-readable-DRAFT-v7.pdf',) + ('US-housing-rollup-readable-DRAFT-v7.pdf',), (f'{R}/check-result.json', 'end-check-result.json'),
             (f'{R}/grade-rollup-v0.11.json', 'grade-result-key-v0.11.json'), (f'{R}/tamper-results.json', 'tamper-results.json'), (f'{P}/slices-v6-results.json', 'slices-results.json'), (f'{P}/README-us.md', 'README.md')]:
    put(a, f'{d}/{b}')
LANE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(DEST))), 'housing-lane', 'national-2026-12-v6'); put(f'{R}/in/manifest-inputs.json', f'{LANE}/rollup/manifest-inputs.json')
time.sleep(10); bad = [p for p, h, n in placed if not os.path.exists(p) or os.path.getsize(p) != n or sha(p) != h]
rec = {'placed': len(placed), 'bytes': sum(n for *_, n in placed), 'second_read_back_failures': bad, 'files': [{'path': os.path.relpath(p, os.path.dirname(os.path.dirname(os.path.abspath(DEST)))), 'sha256': h, 'bytes': n} for p, h, n in placed]}
json.dump(rec, open(f'{P}/placement-record.json', 'w'), indent=1)
if not bad: shutil.copyfile(f'{P}/placement-record.json', f'{LANE}/placement-record.json')
print('roll-up', rs[:12], {k: rec[k] for k in ('placed', 'bytes')}, 'read-back failures', len(bad)); sys.exit(bool(bad))
