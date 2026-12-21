#!/usr/bin/env python3
"""Place Washington housing v5 (whole), the US roll-up v4 (whole) and the King County pinned inputs in project files, reading every
file back. Refuses to place a bundle that does not pass every shared check and every key item, whose second build differs, whose
altered-copy run missed a test, or whose seal differs between folder, zip and export_meta. Stops at the first file whose copy does not
read back identical. Writes each README from the results it checked.

Usage: python3 -I place_v5.py <project_files_root>      (bundles go under export-format/bundles, inputs under housing-lane)
"""
import hashlib, json, os, re, shutil, sys, time, zipfile

ROOT = sys.argv[1].rstrip('/')
DEST = f'{ROOT}/export-format/bundles'; LANE = f'{ROOT}/housing-lane'
A = '/home/user/atlas/docs/keys/housing'; P = '/tmp/kcb/place5'
K = json.load(open(f'{A}/national/US_HOUSING_FEDERAL_SLICE_KEY_v0.7.json', encoding='utf-8'))
WK = json.load(open(f'{A}/WA_HOUSING_BUNDLE_KEY_v0.6.json', encoding='utf-8'))
os.makedirs(P, exist_ok=True)


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for blk in iter(lambda: f.read(1 << 20), b''):
            h.update(blk)
    return h.hexdigest()


placed = []


def put(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    want = sha(src)
    shutil.copyfile(src, dst)
    if sha(dst) != want or os.path.getsize(dst) != os.path.getsize(src):
        raise SystemExit(f'READ-BACK FAILED: {dst}')
    placed.append((dst, want, os.path.getsize(src)))


def same_seal(b, zp):
    seal = json.load(open(f'{b}/export_meta.json'))['seal']
    with zipfile.ZipFile(zp) as z:
        sums = z.read('SHA256SUMS')
        for line in sums.decode().splitlines():
            h, name = line.split('  ', 1)
            if hashlib.sha256(z.read(name)).hexdigest() != h:
                raise SystemExit(f'zip member does not match SHA256SUMS: {zp} {name}')
    if hashlib.sha256(sums).hexdigest() != seal or sha(f'{b}/SHA256SUMS') != seal:
        raise SystemExit(f'{b}: seal differs between folder, zip and export_meta')
    return seal


def whole(src_bundle, d):
    for root, _, fs in os.walk(src_bundle):
        for f in sorted(fs):
            p = os.path.join(root, f)
            put(p, os.path.join(d, 'bundle', os.path.relpath(p, src_bundle)))


pages = lambda p: os.popen(f'pdfinfo "{p}"').read().split('Pages:')[1].split()[0]
ARCHIVE = 'Earlier versions are kept in the archive bucket luminari-project-archive; project files keep only the current one (Alexander, 2026-12-21).'

# ---- Washington v5
W = '/tmp/kcb/v5/out'; wfolder = K['scope']['washington']['folder']; wd = f'{DEST}/{wfolder}'
wseal = same_seal(f'{W}/bundle', f'{W}/bundle.zip')
assert wseal == K['scope']['washington']['seal'] and sha('/tmp/kcb/v5/rp/bundle/SHA256SUMS') == wseal, 'seal or second build differs'
wg = json.load(open(f'{W}/grade-result-key-v0.6.json')); wc = json.load(open(f'{W}/end-check-result.json')); wt = json.load(open('/tmp/kcb/tamper5/wa-v5-tamper-results.json'))
assert wg['passed'] == wg['of'] and not wg['failed'] and not wg['not_graded'] and not wc['unmet'] and wc['status'] == 'complete'
assert all(t.get('caught') for t in wt['tests']) and wt['unaltered'] == 'all graded items pass', 'the altered-copy run missed a test'
PR = f'{A}/king-county/proof'
cf = json.load(open(f'{PR}/wa-v4-to-v5-carry-result.json')); bp = json.load(open(f'{PR}/builder-070-no-county-result.json')); vs = json.load(open(f'{PR}/wa-v4-reads-the-same-result.json'))
assert cf['result'] == bp['result'] == vs['result'] == 'every statement holds'
man = json.load(open(f'{W}/bundle/manifest.json')); T = {t['id']: t for t in man['totals']}
F = json.load(open(f'{W}/bundle/data/findings.json'))
kcf = [f for f in F if '.king_county_' in f['definition_id']]
t36 = T['T36']['detail']; t37 = T['T37']['split']
not_kept = t36['buyer']['parties_not_kept'] + t36['seller']['parties_not_kept']
wp = {e: pages(f'{W}/WA-housing-readable-DRAFT-v5-{e}.pdf') for e in ('public', 'admin')}
fline = lambda f: (f"- {f['count']:,} {f['count_unit']}: {f['definition_id'].split('.king_county_')[1].replace('_', ' ')}"
                   + ('' if f['visibility'] == 'public' else ' (admin edition only: it rests on address or name text alone)'))
readme = ['# Washington housing, fifth version (wa-housing-2026-12-v5)', '',
          f'**Seal:** `{wseal}` (sha256 of `bundle/SHA256SUMS`)', '**Status:** DRAFT. Not a notice. Nothing has been sent anywhere.',
          f"**Supersedes:** {man['supersedes']}. {ARCHIVE}", '',
          '## What changed from v4, and why', '',
          "Alexander, 2026-12-20 00:15 UTC: the spine of the housing lane is land and owners (county + parcel number + address), with HUD as an overlay, King County "
          "first. The county's sites were allowed on 2026-12-21 at 05:36 UTC. This version adds King County's own assessor files for rental housing: "
          f"{T['T31']['value'][0] if isinstance(T['T31']['value'], list) else T['T31']['value']:,} apartment complexes, the parcels whose present use is Mobile Home Park, their tax accounts, every sale record on those "
          f"parcels since 1960 and the latest deed record per parcel ({T['T37']['value']:,} parcels). A parcel is `county_parcel:53033:<10 digits>`; a parcel number is unique "
          'only inside its county.', '',
          f"Every v4 record ({cf['records']['v4']:,}), quote, law row, entity and total is in v5 unchanged (`proof/carry-forward.json`); {cf['records']['v5'] - cf['records']['v4']:,} records are new. "
          'Two gaps and one not-shown line in each of two findings are restated, as key v0.6 says: county land records are now held for one county, not for none.', '',
          '## The county findings', ''] + [fline(f) for f in sorted(kcf, key=lambda f: (f['visibility'] != 'public', f['definition_id']))] + ['',
          "No official ID ties a county parcel to a HUD property, a tax-credit project, a Seattle record or an Attorney General complaint, so those ties are address or "
          'name text, labeled `shared_detail_not_identity`, in the admin edition only.', '',
          '## Names: this version follows key v0.6, and the next version reverses it', '',
          'Key v0.6 kept buyer and seller names only for parties its organization rule accepts, never read the tax account attention line, and left out the Seattle '
          'registry\'s property contact. Alexander, 2026-12-21 09:13 UTC: to connect the vectors the bundles need all the involved people, the owners and the board members, '
          'and the names government documents already call out are not hidden. So this version is the last to leave these out:', '',
          f"- {not_kept:,} deed party entries that are people, trusts or estates (counted in T36, carried nowhere). On {t37['buyer_no_party_kept']:,} of the {T['T37']['value']:,} latest deed records no buyer is shown.",
          '- The property contact on Seattle rental registrations, the name on the county tax account attention line, and the person HUD lists beside an owner or agent organization (kept as a field, not printed).',
          '- Individuals HUD has excluded and individual court parties (counted). The caution behind that rested on the wording of 2 CFR 2424.995(h) and 2424.1017 alone; a check on '
          '2026-12-21 found no tenant on the list.', '',
          'The next Washington key restates these choices before any build. Tenants, residents, complainants and applicants stay counts.', '',
          '## Other choices of this layer (in the key, reversible)', '',
          '- A complex\'s name is carried only for 5 or more units. The tax account mailing address is read only to group parcels and is never kept.',
          '- The latest deed record\'s buyer is called the latest recorded buyer, never the owner: the county\'s bulk account file carries no taxpayer name.',
          '- The assessor\'s quality, condition and view fields are not carried. Distress sales are shown as the county marks them, with no judgment added.', '',
          '## Known limits', '',
          '- Parcels, tax accounts and sales of the other 38 Washington counties are not held; the bundle names that as a gap.',
          '- County shared-detail records that touch no HUD property have no spine row yet.',
          '- The court layer\'s organization rule refuses city names that the county rule keeps.',
          '- King County\'s download terms cite RCW 42.56.070: no use of lists of individuals for commercial purposes. The terms page is a document in the bundle.', '',
          '## What is here', '',
          '- `bundle/`: the sealed bundle. `bundle.zip` holds the same sealed files.',
          f"- `WA-housing-readable-DRAFT-v5-public.pdf` ({wp['public']} pages) and `-admin.pdf` ({wp['admin']} pages).",
          f"- `end-check-result.json`: the shared 12 checks, {sum(v['pass'] for v in wc['checks'].values())} of {len(wc['checks'])} pass.",
          f"- `grade-result-key-v0.6.json`: {wg['passed']} of {wg['of']} items pass against export.key.wa-housing-2026-12 v0.6 (atlas docs/keys/housing), written before this build.",
          f"- `proof/tamper-results.json`: {wt['caught']} altered copies caught.",
          '- `proof/carry-forward.json`: every v4 item compared with v5.',
          '- `proof/builder-switch.json`: builder 0.7.0 writes the fourth version and all 51 slices byte for byte as sealed, apart from its own fingerprint.',
          '- `proof/v4-reads-the-same.json`: the fourth version renders and grades the same under this version\'s renderer and grader.', '',
          f"Builder build_housing_bundle.py {man['builder']['builder_version']} (sha256 in the manifest), state profile housing_state_wa.py, county module housing_county_wa_king.py. "
          f"A second build from copied inputs in another folder gave the same seal. The US roll-up v4 pins this seal.", '']
open(f'{P}/README-wa.md', 'w', encoding='utf-8').write('\n'.join(readme))
whole(f'{W}/bundle', wd)
for a, b in [(f'{W}/bundle.zip', 'bundle.zip'), (f'{W}/WA-housing-readable-DRAFT-v5-public.pdf', 'WA-housing-readable-DRAFT-v5-public.pdf'),
             (f'{W}/WA-housing-readable-DRAFT-v5-admin.pdf', 'WA-housing-readable-DRAFT-v5-admin.pdf'), (f'{W}/end-check-result.json', 'end-check-result.json'),
             (f'{W}/grade-result-key-v0.6.json', 'grade-result-key-v0.6.json'), ('/tmp/kcb/tamper5/wa-v5-tamper-results.json', 'proof/tamper-results.json'),
             (f'{PR}/wa-v4-to-v5-carry-result.json', 'proof/carry-forward.json'), (f'{PR}/builder-070-no-county-result.json', 'proof/builder-switch.json'),
             (f'{PR}/wa-v4-reads-the-same-result.json', 'proof/v4-reads-the-same.json'), (f'{P}/README-wa.md', 'README.md')]:
    put(a, f'{wd}/{b}')
print('WA', wfolder, wseal[:12], flush=True)

# ---- roll-up v4, whole
R = '/tmp/hnat/ru4'; rfolder = K['rollup']['folder']; d = f'{DEST}/{rfolder}'
rseal = same_seal(f'{R}/out/bundle', f'{R}/out/bundle.zip')
assert sha(f'{R}/rp/out/bundle/SHA256SUMS') == rseal, 'the second roll-up build differs'
rg = json.load(open(f'{R}/grade-rollup-v0.7.json')); rc = json.load(open(f'{R}/check-result.json')); rt = json.load(open(f'{R}/tamper-results.json'))
assert rg['passed'] == len(rg['items']) and not rc['unmet'] and rc['status'] == 'complete' and all(t['caught'] for t in rt['tests']) and rt['rollup_seal'] == rseal
rm = json.load(open(f'{R}/out/bundle/manifest.json'))
assert next(x for x in rm['pins'] if x['jurisdiction'] == 'WA')['seal'] == wseal
open(f'{P}/README-us.md', 'w', encoding='utf-8').write('\n'.join([
    f'# United States housing roll-up of the federal slices, fourth version ({rfolder})', '',
    f'**Seal:** `{rseal}` (sha256 of `bundle/SHA256SUMS`)', '**Status:** DRAFT. Not a notice. Nothing has been sent anywhere.',
    f"**Supersedes:** {rm['supersedes']}. {ARCHIVE}", '',
    f"It pins 52 sealed bundles by seal, listed under `pins` in `bundle/manifest.json`: the 51 v3 slices (`<st>-housing-federal-2026-12-v3`), unchanged, and Washington's own "
    f"bundle, now {wfolder}. It holds no property, owner, complaint, exclusion or court rows of its own, and no names. Every number is the third roll-up's: no slice changed, "
    "and Washington's earlier totals are unchanged.", '',
    '## What changed from v3, and why', '',
    "The first three roll-ups said state and city records \"are sourced only for Washington so far\" and listed county parcels and sales, business registries, "
    "manufactured-home community registries and eviction filings among them. Washington's own bundle lists the last three as gaps, and held no county parcels before its "
    'fifth version. The gap now says no more than the bundles hold: what is held for Washington only (attorney general complaints, state housing law, Seattle\'s rental '
    f"registrations and code records), what is held for one county only ({rm and K['rollup']['county_land_records_held_v0_7'][0]['county']}: county parcels, tax accounts and sales), and what is held for no state "
    '(a business registry, a manufactured-home community registry, eviction filings). The county is read from Washington\'s own manifest, never typed into the roll-up.', '',
    '## What is here', '',
    '- `bundle/`: the sealed roll-up. `bundle.zip` holds the same sealed files.',
    '- `US-housing-rollup-readable-DRAFT-v4.pdf`: the readable view, one edition (the roll-up carries no admin items).',
    f"- `end-check-result.json`: the shared 12 checks, {sum(v['pass'] for v in rc['checks'].values())} of {len(rc['checks'])} pass.",
    f"- `grade-result-key-v0.7.json`: {rg['passed']} of {len(rg['items'])} items pass against the rollup block of export.key.us-housing-federal-slices-2026-12 v0.7, committed before this build.",
    f"- `tamper-results.json`: {rt['caught']}. The first run missed one altered copy (a sentence added to a gap text); the grader now reads sentence by sentence, and all are caught.",
    '- `proof/builder-040.json`: roll-up builder 0.4.0 rebuilds the third roll-up byte for byte under key v0.6, apart from its own fingerprint.', '',
    f"Builder `build_housing_rollup.py` {rm['builder']['builder_version']} (sha256 in the manifest). A second build from copied inputs in another folder gave the same seal.", '']))
whole(f'{R}/out/bundle', d)
for a, b in [(f'{R}/out/bundle.zip', 'bundle.zip'), (f'{R}/out/US-housing-rollup-readable-DRAFT-v4.pdf', 'US-housing-rollup-readable-DRAFT-v4.pdf'),
             (f'{R}/check-result.json', 'end-check-result.json'), (f'{R}/grade-rollup-v0.7.json', 'grade-result-key-v0.7.json'),
             (f'{R}/tamper-results.json', 'tamper-results.json'), (f'{R}/rollup-builder-040-result.json', 'proof/builder-040.json'), (f'{P}/README-us.md', 'README.md')]:
    put(a, f'{d}/{b}')
print('rollup', rfolder, rseal[:12], flush=True)

# ---- the lane's pinned inputs: the fifth version's input list, and King County's raw files exactly as pulled (the county replaces them on its own schedule)
MI = json.load(open('/tmp/housing/m5/manifest-inputs.json', encoding='utf-8'))
put('/tmp/housing/m5/manifest-inputs.json', f'{LANE}/wa-2026-12-v5/manifest-inputs.json')
I5 = '/tmp/housing/inputs5'; files = MI['files'] if 'files' in MI else MI
n_in = 0
for name, meta in sorted(files.items()):
    if name.startswith('county/') or (name.startswith('law/') and os.path.exists(f'{I5}/{name}') and not os.path.islink(f'{I5}/{name}')):
        src = f'{I5}/{name}'
        if sha(src) != meta['sha256']:
            raise SystemExit(f'input does not match the input list: {name}')
        put(src, f'{LANE}/king-county-2026-12/inputs/{name}'); n_in += 1
print('inputs placed', n_in, flush=True)
time.sleep(10)
bad = [p for p, h, n in placed if not os.path.exists(p) or os.path.getsize(p) != n or sha(p) != h]
rec = {'placed': len(placed), 'bytes': sum(n for _, _, n in placed), 'second_read_back_failures': bad,
       'washington': {'folder': wfolder, 'seal': wseal}, 'rollup': {'folder': rfolder, 'seal': rseal},
       'files': [{'path': os.path.relpath(p, ROOT), 'sha256': h, 'bytes': n} for p, h, n in placed]}
json.dump(rec, open(f'{P}/placement-record.json', 'w'), indent=1)
if not bad:
    shutil.copyfile(f'{P}/placement-record.json', f'{LANE}/king-county-2026-12/placement-record.json')
print(json.dumps({'placed': len(placed), 'bytes': rec['bytes'], 'second_read_back_failures': len(bad)}))
sys.exit(1 if bad else 0)
