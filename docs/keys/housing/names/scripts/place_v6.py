#!/usr/bin/env python3
"""Place Washington housing v6 (whole) and its input list and rule document in project files, reading every file back.
Refuses to place a bundle that does not pass every shared check and every item of the frozen key v0.8, whose second build differs,
whose altered-copy runs missed a test, whose proofs do not all hold, or whose seal differs between folder, zip and export_meta.
Stops at the first file whose copy does not read back identical. Writes the README from the results it checked.

Usage: python3 -I place_v6.py <project_files_root>      (the bundle goes under export-format/bundles, the inputs under housing-lane)
"""
import hashlib, json, os, shutil, sys, time, zipfile

ROOT = sys.argv[1].rstrip('/')
DEST = f'{ROOT}/export-format/bundles'; LANE = f'{ROOT}/housing-lane'
A = '/home/user/atlas/docs/keys/housing'; P = '/tmp/kcb/place6'
FOLDER = 'wa-housing-2026-12-v6'
WK = json.load(open(f'{A}/WA_HOUSING_BUNDLE_KEY_v0.8.json', encoding='utf-8'))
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


pages = lambda p: os.popen(f'pdfinfo "{p}"').read().split('Pages:')[1].split()[0]
ARCHIVE = 'Earlier versions are kept in the archive bucket luminari-project-archive; project files keep only the current one (Alexander, 2026-12-21).'

W = '/tmp/kcb/v6/final/out'; wd = f'{DEST}/{FOLDER}'
seal = same_seal(f'{W}/bundle', f'{W}/bundle.zip')
assert sha('/tmp/kcb/v6/final/rp/bundle/SHA256SUMS') == seal, 'the second build differs'
g = json.load(open(f'{W}/grade-result-key-v0.8.json')); c = json.load(open(f'{W}/end-check-result.json'))
assert g['passed'] == g['of'] and not g['failed'] and not g['not_graded'] and not c['unmet'] and c['status'] == 'complete'
assert sha(f'{A}/WA_HOUSING_BUNDLE_KEY_v0.8.json') == 'dccf64ea73a0acc66ed82e083df99d8c4f024ea01551d3f9cb5add357d3b24d4', 'the key is not the frozen key'
PR = f'{A}/names/proof'
ta = json.load(open(f'{PR}/tamper-wa-v6-all-result.json')); t1 = json.load(open(f'{PR}/tamper-wa-v6-names-first-run.json'))
assert all(t.get('caught') for t in ta['tests']) and ta['unaltered'] == 'all graded items pass' and ta['set'] == 'all', 'the altered-copy run missed a test'
cf = json.load(open(f'{PR}/wa-v5-to-v6-carry-result.json')); bp = json.load(open(f'{PR}/builder-081-no-names-rule-result.json'))
assert cf['result'] == bp['result'] == 'every statement holds'
man = json.load(open(f'{W}/bundle/manifest.json')); T = {t['id']: t for t in man['totals']}
assert man['builder']['builder_version'] == '0.8.1' and bp['builder_0_8_1_sha256'] == man['builder']['builder_sha256'] and man['names_layer']['rule_document'] == WK['rule_document_v0_7']['file']
s43, s47, s48, s49, s50 = (T[i]['split'] for i in ('T43', 'T47', 'T48', 'T49', 'T50'))
ds = s43['named_sellers_on_distress_marked_sales']
sv = WK['screen_v0_8']; A8, C8 = sv['attorney_general_tenant_category'], sv['federal_court_refused_first_listed_names']
kind = WK['kind_v0_8']['kind']; sh = s43['shapes_of_' + kind]
wp = {e: pages(f'{W}/WA-housing-readable-DRAFT-v6-{e}.pdf') for e in ('public', 'admin')}
readme = [f'# Washington housing, sixth version ({FOLDER}): the people the records name', '',
          f'**Seal:** `{seal}` (sha256 of `bundle/SHA256SUMS`)', '**Status:** DRAFT. Not a notice. Nothing has been sent anywhere.',
          f"**Supersedes:** {man['supersedes']}. {ARCHIVE}", '',
          '## What changed from v5, and why', '',
          'Alexander, 2026-12-21 09:13 UTC: "in order to be able to correctly connect the integration of across the vectors, we have to have all the involved people, i.e. the '
          'owners, the board members... We\'re not hiding the people\'s names who are already called out in the government documentation." The fifth version hid such names by '
          'choices of the lane. This version carries them, each as its own government record writes it. The answer key (v0.8) was frozen and merged before this build '
          '(atlas main 95a4ba2). The decision, in his words, is a sealed document of the bundle (`rules/housing-names-rule-2026-12-21.md`).', '',
          f"Every v5 record ({cf['records']['v5']:,}), quote, law row, entity and total is in v6 unchanged, apart from {cf['records']['complex_records_replaced']['v5_records_gone']:,} "
          f"records of complexes under 5 units, each replaced by one record for the same parcel that now carries the complex name the county publishes "
          f"(`proof/carry-forward.json`). {cf['records']['new_in_v6']:,} records are new.", '',
          '## Who is named', '',
          f"- **Deed parties** (King County sale records of apartment complexes and mobile home parks): {T['T43']['value']:,} buyer and seller entries the organization rule does not read "
          f"as an organization, {s43['distinct_names']:,} distinct names. Kinds: {s43['by_kind'][kind]:,} `{kind}`, {s43['by_kind']['trust']:,} trust, {s43['by_kind']['estate']:,} estate.",
          f"- **Attention lines** on the county tax accounts: {T['T44']['value']:,} rows on {T['T44']['split']['parcels']:,} parcels. The line is never called the owner or the taxpayer.",
          f"- **Seattle registered property contacts**: {T['T45']['value']:,} of {T['T45']['split']['registrations']:,} rental registrations ({T['T45']['split']['blank']:,} are blank).",
          f"- **Individuals HUD lists** as or beside an owner or a management agent of a Section 8 property: {T['T46']['value'][0]} on the owner side, {T['T46']['value'][1]} on the agent side.",
          f"- **Individuals HUD excluded**, with a Washington address, as SAM.gov lists them: {T['T47']['value']}. A row whose own text marks a tenant or assistance recipient is "
          f"held back and counted: {s47['held_back_by_the_marker_screen']} rows today. No street address, ZIP or ID number of a person is carried.",
          f"- **First-listed court defendants** in Fair Housing Act cases the United States brought: {T['T48']['value']}, in the admin edition only.",
          f"- Admin edition only, name text alone, labeled `shared_detail_not_identity`: {T['T49']['value']:,} names that are the latest recorded buyer of two or more parcels, and "
          f"{T['T50']['value']:,} contact names on two or more Seattle registrations. The same name on two records is not shown to be one person.", '',
          '**Where the names are.** The names live in the sealed records (`bundle/data/records.json`). The readable editions print the tables of HUD individuals and excluded '
          'individuals in full, the court defendants and the two name-group tables in the admin edition, and counts for the three big sets (deed parties, attention lines, '
          'Seattle contacts), which are too long to print. Nothing is held back by that: every name is in the records.', '',
          '## Who is never named', '',
          'Tenants, residents, complainants, applicants and reporters stay counts. No record of the Attorney General file\'s tenant category is carried, and no name is taken from it. '
          'First-listed defendants in private court cases stay counted, because such a defendant can be a tenant.', '',
          '## A wording fault found and fixed before the key was frozen', '',
          f'The organization rule reads only the words of a name. A name it does not read is not thereby a person: a public agency or a nonprofit written with none of the rule\'s '
          f'words is refused too. So the kind is `{kind}`, and the synopsis and both editions say "No party is called a person on the rule alone". Of the {s43["by_kind"][kind]:,} '
          f"such entries, {sh['one_word']:,} are one word, {sh['with_a_digit']:,} hold a digit and {sh['with_an_ampersand']:,} hold an ampersand.", '',
          '## A second wording fault, found after the first build and before anything was placed', '',
          'The first build of this version (builder 0.8.0, seal `ed4c443e667d7af98747198a94fad16fee287eaf0fc71cbe3b90c70887cc98f3`, never placed) passed all 205 key items. '
          'Reading it again showed the same kind of fault in another place: two not-shown lines of the court findings said "an individual is named" of a first-listed court '
          'defendant, and the reader headed the admin court table "Individuals the United States sued" and used the word in three notes. The court organization rule reads '
          'a name\'s words only, so a defendant it does not read as an organization is not shown to be a person (trap X56). The check had read only the names sections and '
          'missed it. Fixed before placing: builder 0.8.1 restates the two lines, the reader says "first-listed defendants not read as organizations", and the check now reads '
          'every report line, finding, gap and edition; the first build fails it. This build differs from the first only in those two lines of two findings and the files that '
          'carry them. Every count is the same. The stream keeps its ID `fjc_443_individual_defendant_named`, which the frozen key names; an ID is not a statement about a party.', '',
          '## Choices of this layer made by the lane (in the key, Alexander\'s to reverse)', '',
          f"- {s43['counted_not_named']:,} deed entries dated before the complex existed are counted, not named: the sale may be of an earlier house on the land.",
          f"- {s48['counted']} first-listed defendants in private or other court cases are counted, not named.",
          f"- {A8['inside_a_name'] + C8['inside_a_name']} protected name strings ({A8['inside_a_name']} from the tenant category, {C8['inside_a_name']} private-case court names, "
          f"{C8['inside_a_name_by_side']['plaintiff']} of them a plaintiff) are also text inside a name a county or city file publishes about rental housing. Each is carried only as "
          'that source writes it, in that source\'s record, never taken from the complaint or the court file and never tied to a complaint or a case.',
          f"- {ds['value']} named sellers on {ds['sales']} sales the county marks as distress sales stay named: a seller on a deed is the party the record names.",
          '- The public edition leaves out the three admin-only counts (T48 to T50). Mailing addresses, phone, fax and email are not carried.', '',
          '## Known limits', '',
          '- Board members, officers and housing authority directors are in no file this lane holds yet. The bundle names that as a gap.',
          '- No person is matched across files. Two records with the same name are not shown to be the same person.',
          '- Names are carried for King County only; the other 38 counties remain a gap. Every other state gets the same layer next (federal sources first).',
          '- The US roll-up v4 pins the fifth version\'s seal. The next roll-up, written against its own key first, pins this one.',
          '- King County\'s download terms cite RCW 42.56.070: no use of lists of individuals for commercial purposes. This use is not commercial; the terms page is a sealed document.', '',
          '## What is here', '',
          '- `bundle/`: the sealed bundle. `bundle.zip` holds the same sealed files.',
          f"- `WA-housing-readable-DRAFT-v6-public.pdf` ({wp['public']} pages) and `-admin.pdf` ({wp['admin']} pages).",
          f"- `end-check-result.json`: the shared 12 checks, {sum(v['pass'] for v in c['checks'].values())} of {len(c['checks'])} pass.",
          f"- `grade-result-key-v0.8.json`: {g['passed']} of {g['of']} items pass against export.key.wa-housing-2026-12 v0.8, frozen before this build.",
          f"- `proof/tamper-results.json`: {ta['caught']} altered copies caught, each by the check it was aimed at: the earlier versions' tests and "
          f"{sum(1 for t in ta['tests'] if t['expected_item'].startswith(('NM_', 'SCREEN', 'BLOCKED')) or t['expected_item'] in ('X46', 'X47', 'X48', 'X49', 'X50', 'X51', 'X52', 'X53', 'X54', 'X55', 'X56', 'T45'))} "
          'aimed at the names layer. Three earlier tests are not run because the names decision reverses what they tested (an excluded individual named, a small complex '
          'named, a refused deed party printed); the file lists them.',
          f"- `proof/tamper-results-names-first-run.json`: the first run of the names tests, on the first build, {t1['caught']}. The one counted as missed was caught by another check than the one "
          'it was aimed at (the total\'s own item); the test was re-aimed and one was added, before the full run above.',
          '- `proof/carry-forward.json`: every v5 item compared with v6.',
          f"- `proof/builder-switch.json`: without the rule document among its inputs, builder 0.8.1 writes the fifth version and all {bp['jurisdictions_without_a_profile']['rebuilt']} slices byte for byte as "
          'sealed, apart from its own fingerprints. So no slice was rebuilt for this version.', '',
          f"Builder build_housing_bundle.py {man['builder']['builder_version']} (sha256 in the manifest), state profile housing_state_wa.py, county module housing_county_wa_king.py, "
          'names module housing_names.py. A second build from copied inputs in another folder, with the inputs list renamed, gave the same seal.', '']
open(f'{P}/README-wa.md', 'w', encoding='utf-8').write('\n'.join(readme))
for root, _, fs in os.walk(f'{W}/bundle'):
    for f in sorted(fs):
        p = os.path.join(root, f)
        put(p, os.path.join(wd, 'bundle', os.path.relpath(p, f'{W}/bundle')))
for a, b in [(f'{W}/bundle.zip', 'bundle.zip'), (f'{W}/WA-housing-readable-DRAFT-v6-public.pdf', 'WA-housing-readable-DRAFT-v6-public.pdf'),
             (f'{W}/WA-housing-readable-DRAFT-v6-admin.pdf', 'WA-housing-readable-DRAFT-v6-admin.pdf'), (f'{W}/end-check-result.json', 'end-check-result.json'),
             (f'{W}/grade-result-key-v0.8.json', 'grade-result-key-v0.8.json'), (f'{PR}/tamper-wa-v6-all-result.json', 'proof/tamper-results.json'),
             (f'{PR}/tamper-wa-v6-names-first-run.json', 'proof/tamper-results-names-first-run.json'), (f'{PR}/wa-v5-to-v6-carry-result.json', 'proof/carry-forward.json'),
             (f'{PR}/builder-081-no-names-rule-result.json', 'proof/builder-switch.json'), (f'{P}/README-wa.md', 'README.md')]:
    put(a, f'{wd}/{b}')
print('WA', FOLDER, seal[:12], flush=True)

# ---- the lane's pinned inputs: the sixth version's input list and the one input the fifth version did not have (the rule document)
M6 = '/tmp/housing/m6/manifest-inputs.json'; I6 = '/tmp/housing/inputs6'
MI = json.load(open(M6, encoding='utf-8')); files = MI['files'] if 'files' in MI else MI
rd = WK['rule_document_v0_7']['file']
assert sha(f'{I6}/{rd}') == files[rd]['sha256'] == WK['rule_document_v0_7']['sha256'], 'the rule document is not the one the key and the input list pin'
put(M6, f'{LANE}/wa-2026-12-v6/manifest-inputs.json')
put(f'{I6}/{rd}', f'{LANE}/wa-2026-12-v6/inputs/{rd}')
time.sleep(10)
bad = [p for p, h, n in placed if not os.path.exists(p) or os.path.getsize(p) != n or sha(p) != h]
rec = {'placed': len(placed), 'bytes': sum(n for _, _, n in placed), 'second_read_back_failures': bad, 'washington': {'folder': FOLDER, 'seal': seal},
       'files': [{'path': os.path.relpath(p, ROOT), 'sha256': h, 'bytes': n} for p, h, n in placed]}
json.dump(rec, open(f'{P}/placement-record.json', 'w'), indent=1)
if not bad:
    shutil.copyfile(f'{P}/placement-record.json', f'{LANE}/wa-2026-12-v6/placement-record.json')
print(json.dumps({'placed': len(placed), 'bytes': rec['bytes'], 'second_read_back_failures': len(bad)}))
sys.exit(1 if bad else 0)
