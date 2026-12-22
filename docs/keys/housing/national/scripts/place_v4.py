#!/usr/bin/env python3
"""Place the every-state names set in project files, reading every file back: the 51 v4 slices (compact: bundle.zip holds every sealed
file byte for byte) and roll-up v5 (whole). Washington's seventh version is placed by names/scripts/place_v7.py and must be there first.
Stops at the first file whose copy does not read back identical, and refuses any member that does not pass every check and every key
item, whose replay differs, or whose seal differs between folder and zip. Writes each README from the results it checked.
Usage: python3 -I place_v4.py <dest_bundles_dir>
"""
import hashlib, json, os, shutil, sys, time, zipfile

DEST = sys.argv[1]
H = '/tmp/hnat'; P = f'{H}/place4'; N = '/home/user/atlas/docs/keys/housing/national'
os.makedirs(P, exist_ok=True)
K = json.load(open(f'{N}/US_HOUSING_FEDERAL_SLICE_KEY_v0.9.json', encoding='utf-8'))
PJ = K['per_jurisdiction']
RESF = json.load(open(f'{N}/proof/national-v4-results.json'))
RES = {r['jurisdiction']: r for r in RESF['slices']}
ARCHIVE = 'Earlier versions are kept in the archive bucket luminari-project-archive; project files keep only the current one (Alexander, 2026-12-21).'


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for blk in iter(lambda: f.read(1 << 20), b''):
            h.update(blk)
    return h.hexdigest()


assert RESF['key_sha256'] == sha(f'{N}/US_HOUSING_FEDERAL_SLICE_KEY_v0.9.json') and not RESF['not_passing'] and sorted(RES) == sorted(PJ), 'the compiled results are not for this key, or a slice does not pass'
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


# Washington's seventh version must be in place, with the seal the key pins
WAF = K['scope']['washington']['folder']
assert sha(os.path.join(DEST, WAF, 'bundle', 'SHA256SUMS')) == K['scope']['washington']['seal'], "Washington's seventh version is not placed with the seal the key pins"
st_t = json.load(open(f'{N}/proof/slice-v4-tamper-results.json'))
CH = json.load(open(f'{N}/../names/proof/none-listed-changes-v0.9.json'))['slices']
tn = json.load(open(f'{N}/proof/none-listed-tamper-result.json'))
assert tn['as_expected'] == tn['of'] and all(CH[s]['holds'] for s in PJ), 'an ID 0 test missed, or something else changed'
assert all(t['caught_by_the_aimed_item'] for t in st_t['tests']) and st_t['unaltered'].split(';')[0].split('/')[0] == st_t['unaltered'].split(';')[0].split('/')[1], 'the slice altered-copy run missed a test'

WHO = ['- Named, as each government record writes them: the individual HUD lists as or beside an owner or a management agent (by participant ID); individuals HUD '
       'excluded (by SAM Number); and, in the admin edition only, the first-listed defendant in a Fair Housing Act case the United States brought.',
       '- Never named: tenants, residents, complainants, applicants and reporters. A row of the exclusion list whose own text marks a tenant or an assistance recipient '
       'is held back and counted. First-listed defendants in private court cases stay counted, because such a defendant can be a tenant.',
       '- No party is called a person on the rule alone: the rules that sort names read a name\'s words only. The same name on two records is shared text, never a shown person.',
       '- Not carried: an individual\'s street address, ZIP, phone, fax, email, and an excluded individual\'s ID numbers other than the SAM Number.',
       '- Not held for this state: names on deeds, tax accounts and rental registrations (county and city records), and board members and officers. Both are named gaps.']

for st in sorted(PJ):
    s = st.lower(); folder = PJ[st]['folder']; src = f'{H}/b6/{s}'; d = os.path.join(DEST, folder)
    seal = same_seal(f'{src}/bundle', f'{src}/bundle.zip')
    r = RES[st]
    g = json.load(open(f'{src}/grade-result.json')); ck = json.load(open(f'{src}/check-result.json'))
    if g['failed'] or g['not_graded'] or ck['unmet'] or ck['status'] != 'complete' or r['seal'] != seal or not r['replay_seal_equal']:
        raise SystemExit(f'{st}: not every check or graded item passes, or the replay differs; not placed')
    readme = '\n'.join([
        f"# {PJ[st]['name']} housing, federal slice, fourth version ({folder}): the people the records name", '',
        f"**Seal:** `{seal}` (sha256 of SHA256SUMS inside bundle.zip; recompute it from the zip).",
        '**Status:** DRAFT. Not a notice. Nothing has been sent anywhere.',
        f"**Supersedes:** {r['supersedes']}. {ARCHIVE}", '',
        '## What changed from v3, and why', '',
        'Alexander, 2026-12-21 09:13 UTC: "We\'re not hiding the people\'s names who are already called out in the government documentation." And whatever Washington gets, '
        'every state gets (2026-12-20 03:23 UTC). Washington\'s own bundle carries those names; this slice carries the same from the same national files. '
        'His words are a sealed document of the bundle (`rules/housing-names-rule-2026-12-21.md`). ', '',
        "**Participant ID 0 corrected.** HUD's file writes ID `0`, with no name, where it lists no owner or no management agent. Every earlier edition counted it as a real one. "
        + (f"Here HUD lists no owner for {r['T04_properties_none_listed']} properties and no management agent for {r['T05_properties_none_listed']}; the bundle now says so and counts neither."
           if r['T04_properties_none_listed'] or r['T05_properties_none_listed'] else 'HUD lists both for every property here, so no count in this slice was wrong.')
        + ' Every other v3 total and finding count is unchanged.', '',
        f"- Individuals HUD lists as or beside an owner: {r['T46_owner_agent_pairs'][0]} pairings of participant ID and name; as or beside a management agent: {r['T46_owner_agent_pairs'][1]}.",
        f"- Individuals HUD excluded whose record gives {st} as its state, named by SAM Number: {r['T47_named']}; held back by the marker screen: {r['T47_held_back']}.",
        f"- First-listed court defendants named under the court rule are in the admin edition only; their count is in that edition.", '',
        '## Who is named, and who is not', ''] + WHO + ['',
        '## What is here', '',
        '- bundle.zip: every sealed file (manifest.json, data/*, report/*, SHA256SUMS), byte for byte. Unzip it to check it.',
        '- export_meta.json: holds the seal; outside the seal.',
        f"- {st}-housing-readable-DRAFT-v4-public.pdf ({r['pdf_pages']['public']} pages) and -admin.pdf ({r['pdf_pages']['admin']} pages).",
        f"- end-check-result.json: the shared 12 checks ({r['checks_passed']} of {r['checks_of']} pass; status {r['check_status']}).",
        f"- grade-result-key-v0.9.json: {g['passed']} of {g['of']} graded items pass against export.key.us-housing-federal-slices-2026-12 v0.9, the key this slice names "
        '(atlas docs/keys/housing/national), committed before any v4 slice was built.', '',
        f"Builder build_housing_bundle.py {RESF['builder']['builder_version']} (sha256 in the manifest). A second build from copied inputs in another folder gave the same seal. "
        f"Washington is not in this set: it has its own deeper bundle, {WAF}.", ''])
    open(f'{P}/README-{s}.md', 'w', encoding='utf-8').write(readme)
    for a, b in [(f'{src}/bundle.zip', 'bundle.zip'), (f'{src}/bundle/export_meta.json', 'export_meta.json'),
                 (f'{src}/{st}-housing-readable-DRAFT-v4-public.pdf', f'{st}-housing-readable-DRAFT-v4-public.pdf'),
                 (f'{src}/{st}-housing-readable-DRAFT-v4-admin.pdf', f'{st}-housing-readable-DRAFT-v4-admin.pdf'),
                 (f'{src}/check-result.json', 'end-check-result.json'), (f'{src}/grade-result.json', 'grade-result-key-v0.9.json'),
                 (f'{P}/README-{s}.md', 'README.md')]:
        put(a, os.path.join(d, b))
    print(st, folder, seal[:12], flush=True)

# ---- roll-up v5, whole
R = f'{H}/ru6'; d = os.path.join(DEST, K['rollup']['folder'])
rseal = same_seal(f'{R}/out/bundle', f'{R}/out/bundle.zip')
assert sha(f'{R}/rp/out/bundle/SHA256SUMS') == rseal, 'the second roll-up build differs'
rg = json.load(open(f'{R}/grade-rollup-v0.9.json')); rc = json.load(open(f'{R}/check-result.json')); rt = json.load(open(f'{R}/tamper-results.json'))
assert rg['passed'] == len(rg['items']) and not rc['unmet'] and rc['status'] == 'complete' and all(t['caught'] for t in rt['tests']) and rt['rollup_seal'] == rseal
rm = json.load(open(f'{R}/out/bundle/manifest.json')); U = {x['id']: x for x in rm['totals']}
assert rm['supersedes'] == K['rollup']['supersedes']
open(f'{P}/README-us.md', 'w').write('\n'.join([
    f"# United States housing roll-up of the federal slices, fifth version ({K['rollup']['folder']})", '',
    f'**Seal:** `{rseal}` (sha256 of `bundle/SHA256SUMS`)', '**Status:** DRAFT. Not a notice. Nothing has been sent anywhere.',
    f"**Supersedes:** {rm['supersedes']}. {ARCHIVE}", '',
    f"It pins 52 sealed bundles by seal, listed under `pins` in `bundle/manifest.json`: the 51 v4 slices (`<st>-housing-federal-2026-12-v4`) and Washington's own bundle, {WAF}. "
    'It holds no property, owner, complaint, exclusion or court rows of its own, and it names no one: the names are in the 52 bundles, and this roll-up carries the counts.', '',
    '## New in v5', '',
    f"- Individuals HUD lists as or beside an owner or a management agent of a Section 8 property: {U['U12']['value'][0]} owner-side and {U['U12']['value'][1]} agent-side pairings "
    'of participant ID and name across the 52 bundles (a participant listed in two jurisdictions is counted in each).',
    f"- Individuals HUD excluded: {U['U13']['value'][0]:,} on SAM.gov's list; {U['U13']['value'][1]:,} named in the bundles by SAM Number; {U['U13']['value'][2]} held back by the marker "
    f"screen; {U['U13']['value'][3]} give a territory and {U['U13']['value'][4]} give no state. The builder stops unless these add up to the national file.",
    '- First-listed court defendants named in the admin editions are an admin-only count in every bundle. The roll-up has one edition, so it gives no such number.',
    '- Three gaps: names on deeds, tax accounts and rental registrations are held for one county and one city only (King County and Seattle, Washington); board members and '
    'officers are held for no state; no person is matched across files.',
    '- Every earlier total (U01 to U11) is the fourth roll-up\'s, unchanged.', '',
    '## What is here', '',
    '- `bundle/`: the sealed roll-up. `bundle.zip` holds the same sealed files.',
    '- `US-housing-rollup-readable-DRAFT-v5.pdf`: the readable view, one edition.',
    f"- `end-check-result.json`: the shared 12 checks, {sum(v['pass'] for v in rc['checks'].values())} of {len(rc['checks'])} pass.",
    f"- `grade-result-key-v0.9.json`: {rg['passed']} of {len(rg['items'])} items pass against the rollup block of export.key.us-housing-federal-slices-2026-12 v0.9.",
    f"- `tamper-results.json`: {rt['caught']}.",
    '- `slices-results.json`: seal, checks, grade and names counts of each of the 51 slices.', '',
    f"Builder `build_housing_rollup.py` {rm['builder']['builder_version']} (sha256 in the manifest). A second build from copied inputs in another folder gave the same seal.", '']))
for root, _, fs in os.walk(f'{R}/out/bundle'):
    for f in sorted(fs):
        p = os.path.join(root, f)
        put(p, os.path.join(d, 'bundle', os.path.relpath(p, f'{R}/out/bundle')))
for a, b in [(f'{R}/out/bundle.zip', 'bundle.zip'), (f'{R}/out/US-housing-rollup-readable-DRAFT-v5.pdf', 'US-housing-rollup-readable-DRAFT-v5.pdf'),
             (f'{R}/check-result.json', 'end-check-result.json'), (f'{R}/grade-rollup-v0.9.json', 'grade-result-key-v0.9.json'),
             (f'{R}/tamper-results.json', 'tamper-results.json'), (f'{N}/proof/national-v4-results.json', 'slices-results.json'), (f'{P}/README-us.md', 'README.md')]:
    put(a, os.path.join(d, b))
print('rollup', K['rollup']['folder'], rseal[:12])
# the roll-up's pinned input list and the one input the fourth roll-up did not have (the rule document is already placed with Washington's seventh version)
LANE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(DEST))), 'housing-lane', 'national-2026-12-v4')
put(f'{R}/in/manifest-inputs.json', f'{LANE}/rollup/manifest-inputs.json')
time.sleep(10)
bad = [p for p, h, n in placed if not os.path.exists(p) or os.path.getsize(p) != n or sha(p) != h]
rec = {'placed': len(placed), 'bytes': sum(n for _, _, n in placed), 'second_read_back_failures': bad,
       'files': [{'path': os.path.relpath(p, os.path.dirname(os.path.dirname(os.path.abspath(DEST)))), 'sha256': h, 'bytes': n} for p, h, n in placed]}
json.dump(rec, open(f'{P}/placement-record.json', 'w'), indent=1)
if not bad:
    shutil.copyfile(f'{P}/placement-record.json', f'{LANE}/placement-record.json')
print(json.dumps({'placed': len(placed), 'bytes': rec['bytes'], 'second_read_back_failures': len(bad)}))
sys.exit(1 if bad else 0)
