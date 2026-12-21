#!/usr/bin/env python3
"""Place the housing exclusions-and-courts set in project files, reading every file back: Washington v4 (whole), the 51 v3 slices
(compact: bundle.zip holds every sealed file byte for byte) and roll-up v3 (whole). Stops at the first file whose copy does not read
back identical, and refuses any member that does not pass every check and every key item, whose replay differs, or whose seal differs
between folder and zip. Writes each README from the results it checked. Usage: python3 -I place_v3.py <dest_bundles_dir>
"""
import hashlib, json, os, shutil, sys, time, zipfile

DEST = sys.argv[1]
H = '/tmp/hnat'; P = f'{H}/place3'
K = json.load(open('/home/user/atlas/docs/keys/housing/national/US_HOUSING_FEDERAL_SLICE_KEY_v0.6.json', encoding='utf-8'))
PJ = K['per_jurisdiction']
RES = {r['jurisdiction']: r for r in json.load(open(f'{H}/proof/national-v3-results.json'))['slices']}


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


def seal_from_zip(zp):
    with zipfile.ZipFile(zp) as z:
        sums = z.read('SHA256SUMS')
        for line in sums.decode().splitlines():
            h, name = line.split('  ', 1)
            if hashlib.sha256(z.read(name)).hexdigest() != h:
                raise SystemExit(f'zip member does not match SHA256SUMS: {zp} {name}')
    return hashlib.sha256(sums).hexdigest()


def same_seal(b, zp):
    seal = json.load(open(f'{b}/export_meta.json'))['seal']
    if seal_from_zip(zp) != seal or hashlib.sha256(open(f'{b}/SHA256SUMS', 'rb').read()).hexdigest() != seal:
        raise SystemExit(f'{b}: seal differs between folder, zip and export_meta')
    return seal


def whole(src_bundle, d):
    for root, _, fs in os.walk(src_bundle):
        for f in sorted(fs):
            p = os.path.join(root, f)
            put(p, os.path.join(d, 'bundle', os.path.relpath(p, src_bundle)))


DECIDED = [
    '- Excluded individuals are counted, never named, and their SAM Numbers, UEIs and addresses are not carried: HUD\'s rules make the people its programs serve, '
    'subsidized tenants among them, persons it can exclude (2 CFR 2424.995(h), 2424.1017). Firms are named as SAM lists them.',
    '- Court party names are kept only where the organization rule accepts them, and only in the admin edition. A docket number is carried only where the first '
    'plaintiff is an organization or the United States is the plaintiff.',
    '- The court file\'s amount demanded and amount received are never read: the FJC codebook advises against using the amount received.',
    '- A HUD owner or agent name equal to a court defendant or an excluded firm is a shared name only (shared_detail_not_identity), admin edition only, never '
    'counted as the same organization.']

# ---- Washington v4
W = '/tmp/hb4/out'; wd = os.path.join(DEST, K['scope']['washington']['folder'])
wseal = same_seal(f'{W}/bundle', f'{W}/bundle.zip')
assert wseal == K['scope']['washington']['seal']
wg = json.load(open('/tmp/hb4/final.grade.json')); wc = json.load(open('/tmp/hb4/final.check.json')); wt = json.load(open('/tmp/hb4/tamper-v4-final-results.json'))
assert not wg['failed'] and not wc['unmet'] and wc['status'] == 'complete' and all(t.get('caught') for t in wt['tests'])
cf = json.load(open(f'{H}/proof/wa-v3-to-v4-carry-forward.json'))
assert all(not v.get('v3_changed_in_v4') for v in cf.values()) and all(not v.get('v3_missing_in_v4') for k, v in cf.items() if k != 'documents')
wpages = {e: os.popen(f'pdfinfo {W}/WA-housing-readable-DRAFT-v4-{e}.pdf').read().split('Pages:')[1].split()[0] for e in ('public', 'admin')}
open(f'{P}/README-wa.md', 'w').write('\n'.join([
    '# Washington housing, fourth version (wa-housing-2026-12-v4)', '',
    f'**Seal:** `{wseal}` (sha256 of `bundle/SHA256SUMS`)', '**Status:** DRAFT. Not a notice. Nothing has been sent anywhere.',
    f"**Supersedes:** {K['scope']['washington'].get('supersedes') or 'wa-housing-2026-12-v3'}. Earlier versions are kept in the archive bucket luminari-project-archive; project files keep only the current one (Alexander, 2026-12-21).", '',
    '## What changed from v3, and why', '',
    'Alexander, 2026-12-20 23:33 UTC, answering the five additions proposed for the housing lane ("Let\'s fucking move"): the first two are in. HUD\'s exclusions on '
    'SAM.gov\'s current exclusion list, checked against every HUD owner, agent and federal award recipient in the state; and the federal courts\' own case database '
    '(the Federal Judicial Center\'s civil file, nature of suit 443, civil rights accommodations), with each case\'s outcome in the codebook\'s words.', '',
    'Every v3 record, finding, gap, quote, law row, entity and total is in v4 unchanged (proof/carry-forward.json); the one v3 document not in v4 is the old input '
    'list, which now names eight more inputs. New: six totals (T25 to T30), the findings the key defines for exclusions and courts, five gaps, and the law they rest on.', '',
    '## Decided for this layer (disclosed in the key, reversible)', ''] + DECIDED + ['',
    '## What is here', '',
    '- `bundle/`: the sealed bundle. `bundle.zip` holds the same sealed files.',
    f"- `WA-housing-readable-DRAFT-v4-public.pdf` ({wpages['public']} pages) and `-admin.pdf` ({wpages['admin']} pages).",
    f"- `end-check-result.json`: the shared 12 checks, {sum(v['pass'] for v in wc['checks'].values())} of {len(wc['checks'])} pass.",
    f"- `grade-result-key-v0.5.json`: {wg['passed']} of {wg['of']} items pass against export.key.wa-housing-2026-12 v0.5 (atlas docs/keys/housing), written before this build.",
    f"- `proof/tamper-results.json`: {wt['caught']}.",
    '- `proof/carry-forward.json`: every v3 item compared with v4.', '',
    'Builder build_housing_bundle.py 0.6.0 (sha256 in the manifest), state profile housing_state_wa.py. A second build from copied inputs in another folder gave the same seal. '
    'The US roll-up v3 pins this seal.', '']))
whole(f'{W}/bundle', wd)
for a, b in [(f'{W}/bundle.zip', 'bundle.zip'), (f'{W}/WA-housing-readable-DRAFT-v4-public.pdf', 'WA-housing-readable-DRAFT-v4-public.pdf'),
             (f'{W}/WA-housing-readable-DRAFT-v4-admin.pdf', 'WA-housing-readable-DRAFT-v4-admin.pdf'), ('/tmp/hb4/final.check.json', 'end-check-result.json'),
             ('/tmp/hb4/final.grade.json', 'grade-result-key-v0.5.json'), ('/tmp/hb4/tamper-v4-final-results.json', 'proof/tamper-results.json'),
             (f'{H}/proof/wa-v3-to-v4-carry-forward.json', 'proof/carry-forward.json'), (f'{P}/README-wa.md', 'README.md')]:
    put(a, os.path.join(wd, b))
print('WA', K['scope']['washington']['folder'], wseal[:12], flush=True)

# ---- the 51 slices, compact
for st in sorted(PJ):
    s = st.lower(); folder = PJ[st]['folder']; src = f'{H}/b4/{s}'; d = os.path.join(DEST, folder)
    seal = same_seal(f'{src}/bundle', f'{src}/bundle.zip')
    r = RES[st]
    g = json.load(open(f'{src}/grade-result.json')); ck = json.load(open(f'{src}/check-result.json'))
    if g['failed'] or ck['unmet'] or ck['status'] != 'complete' or r['seal'] != seal or not r['replay_seal_equal']:
        raise SystemExit(f'{st}: not every check or graded item passes, or the replay differs; not placed')
    readme = '\n'.join([
        f"# {PJ[st]['name']} housing, federal slice, third version ({folder})", '',
        f"**Seal:** `{seal}` (sha256 of SHA256SUMS inside bundle.zip; recompute it from the zip).",
        '**Status:** DRAFT. Not a notice. Nothing has been sent anywhere.',
        f"**Supersedes:** {r['supersedes']}. Earlier versions are kept in the archive bucket luminari-project-archive; project files keep only the current one (Alexander, 2026-12-21).", '',
        '## What changed from v2, and why', '',
        'Washington is the proof set, and whatever Washington gets every state gets (Alexander, 2026-12-20 03:23 UTC). Washington v4 added HUD\'s exclusions on '
        'SAM.gov and the federal courts\' civil rights accommodation cases; this slice adds the same, from the same national files.', '',
        f"- HUD exclusions whose record gives {st} as its state: {r['T25_hud_exclusions']} ({r['T25_firms']} firms named as SAM lists them; {r['T25_individuals']} people, counted only).",
        f"- Federal award recipient UEIs on this slice's own award records checked against the list: {r['T26_of']}; on the list: {r['T26_ueis_on_list']}.",
        f"- Nature-of-suit 443 case records in {st}'s federal districts: {r['T27_443_records']}. A case filed is an allegation until its outcome says otherwise.", '',
        '## Decided for this layer (disclosed in the key, reversible)', ''] + DECIDED + ['',
        '## What is here', '',
        '- bundle.zip: every sealed file (manifest.json, data/*, report/*, SHA256SUMS), byte for byte. Unzip it to check it.',
        '- export_meta.json: holds the seal; outside the seal.',
        f"- {st}-housing-readable-DRAFT-v3-public.pdf ({r['pdf_pages']['public']} pages) and -admin.pdf ({r['pdf_pages']['admin']} pages).",
        f"- end-check-result.json: the shared 12 checks ({r['checks_passed']} of {r['checks_of']} pass; status {r['check_status']}).",
        f"- grade-result-key-v0.6.json: {g['passed']} of {g['of']} graded items pass against export.key.us-housing-federal-slices-2026-12 v0.6, the key this slice names "
        '(atlas docs/keys/housing/national), written before any v3 slice.', '',
        'Builder build_housing_bundle.py 0.6.0 (sha256 in the manifest). A second build from copied inputs in another folder gave the same seal. '
        'Washington is not in this set: it has its own deeper bundle, wa-housing-2026-12-v4.', ''])
    open(f'{P}/README-{s}.md', 'w', encoding='utf-8').write(readme)
    for a, b in [(f'{src}/bundle.zip', 'bundle.zip'), (f'{src}/bundle/export_meta.json', 'export_meta.json'),
                 (f'{src}/{st}-housing-readable-DRAFT-v3-public.pdf', f'{st}-housing-readable-DRAFT-v3-public.pdf'),
                 (f'{src}/{st}-housing-readable-DRAFT-v3-admin.pdf', f'{st}-housing-readable-DRAFT-v3-admin.pdf'),
                 (f'{src}/check-result.json', 'end-check-result.json'), (f'{src}/grade-result.json', 'grade-result-key-v0.6.json'),
                 (f'{P}/README-{s}.md', 'README.md')]:
        put(a, os.path.join(d, b))
    print(st, folder, seal[:12], flush=True)

# ---- roll-up v3, whole
R = f'{H}/ru3'; d = os.path.join(DEST, K['rollup']['folder'])
rseal = same_seal(f'{R}/out/bundle', f'{R}/out/bundle.zip')
rg = json.load(open(f'{R}/grade-rollup-v0.6.json')); rc = json.load(open(f'{R}/check-result.json')); rt = json.load(open(f'{R}/tamper-results.json'))
assert rg['passed'] == len(rg['items']) and not rc['unmet'] and rc['status'] == 'complete' and all(t['caught'] for t in rt['tests']) and rt['rollup_seal'] == rseal
rm = json.load(open(f'{R}/out/bundle/manifest.json'))
open(f'{P}/README-us.md', 'w').write('\n'.join([
    '# United States housing roll-up of the federal slices, third version (us-housing-federal-2026-12-v3)', '',
    f'**Seal:** `{rseal}` (sha256 of `bundle/SHA256SUMS`)', '**Status:** DRAFT. Not a notice. Nothing has been sent anywhere.',
    f"**Supersedes:** {rm['supersedes']}. Earlier versions are kept in the archive bucket luminari-project-archive; project files keep only the current one (Alexander, 2026-12-21).", '',
    'It pins 52 sealed bundles by seal, listed under `pins` in `bundle/manifest.json`: the 51 v3 slices (`<st>-housing-federal-2026-12-v3`) and Washington\'s own '
    'bundle, wa-housing-2026-12-v4. It holds no property, owner, complaint, exclusion or court rows of its own, and no names. New in v3: HUD\'s exclusions on SAM.gov '
    'and the nature-of-suit 443 court records are counted on the same files every slice pinned, and the builder stops if the sum over the members differs from the '
    'national count less what lies outside them (territories, and exclusions whose record gives no state).', '',
    '## What is here', '',
    '- `bundle/`: the sealed roll-up. `bundle.zip` holds the same sealed files.',
    '- `US-housing-rollup-readable-DRAFT-v3.pdf`: the readable view, one edition (the roll-up carries no admin items).',
    f"- `end-check-result.json`: the shared 12 checks, {sum(v['pass'] for v in rc['checks'].values())} of {len(rc['checks'])} pass.",
    f"- `grade-result-key-v0.6.json`: {rg['passed']} of {len(rg['items'])} items pass against the rollup block of export.key.us-housing-federal-slices-2026-12 v0.6, "
    'including the new sums of HUD exclusions and court records, the two new gaps, and R_NO_PEOPLE (no SAM Number and no excluded person\'s name anywhere in it).',
    f"- `tamper-results.json`: {rt['caught']}.", '',
    'Builder `build_housing_rollup.py` 0.3.0 (sha256 in the manifest). A second build from copied inputs in another folder gave the same seal.', '']))
whole(f'{R}/out/bundle', d)
for a, b in [(f'{R}/out/bundle.zip', 'bundle.zip'), (f'{R}/out/US-housing-rollup-readable-DRAFT-v3.pdf', 'US-housing-rollup-readable-DRAFT-v3.pdf'),
             (f'{R}/check-result.json', 'end-check-result.json'), (f'{R}/grade-rollup-v0.6.json', 'grade-result-key-v0.6.json'),
             (f'{R}/tamper-results.json', 'tamper-results.json'), (f'{P}/README-us.md', 'README.md')]:
    put(a, os.path.join(d, b))
print('rollup', K['rollup']['folder'], rseal[:12])
time.sleep(10)
bad = [p for p, h, n in placed if not os.path.exists(p) or os.path.getsize(p) != n or sha(p) != h]
json.dump({'placed': len(placed), 'bytes': sum(n for _, _, n in placed), 'second_read_back_failures': bad,
           'files': [{'path': os.path.relpath(p, DEST), 'sha256': h, 'bytes': n} for p, h, n in placed]},
          open(f'{P}/placement-record.json', 'w'), indent=1)
print(json.dumps({'placed': len(placed), 'bytes': sum(n for _, _, n in placed), 'second_read_back_failures': len(bad)}))
