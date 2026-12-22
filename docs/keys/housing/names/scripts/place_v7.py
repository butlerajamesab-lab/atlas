#!/usr/bin/env python3
"""Place Washington housing v7 (whole) and its input list in project files, reading every file back.
Refuses to place a bundle that does not pass every shared check and every item of key v0.9 (committed before the build), whose second build differs,
whose altered-copy runs missed a test, whose proofs do not all hold, or whose seal differs between folder, zip and export_meta.
Stops at the first file whose copy does not read back identical. Writes the README from the results it checked.

Usage: python3 -I place_v7.py <project_files_root>      (the bundle goes under export-format/bundles, the inputs under housing-lane)
"""
import hashlib, json, os, shutil, sys, time, zipfile

ROOT = sys.argv[1].rstrip('/')
DEST = f'{ROOT}/export-format/bundles'; LANE = f'{ROOT}/housing-lane'
A = '/home/user/atlas/docs/keys/housing'; P = '/tmp/kcb/place7'
FOLDER = 'wa-housing-2026-12-v7'
WK = json.load(open(f'{A}/WA_HOUSING_BUNDLE_KEY_v0.9.json', encoding='utf-8'))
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

W = '/tmp/kcb/v7/final/out'; wd = f'{DEST}/{FOLDER}'
seal = same_seal(f'{W}/bundle', f'{W}/bundle.zip')
assert sha('/tmp/kcb/v7/final/rp/bundle/SHA256SUMS') == seal, 'the second build differs'
g = json.load(open(f'{W}/grade-result-key-v0.9.json')); c = json.load(open(f'{W}/end-check-result.json'))
assert g['passed'] == g['of'] and not g['failed'] and not g['not_graded'] and not c['unmet'] and c['status'] == 'complete'
PR = f'{A}/names/proof'
ta = json.load(open(f'{PR}/tamper-wa-v7-all-result.json')); tn = json.load(open(f'{PR}/none-listed-tamper-wa-result.json'))
assert all(t.get('caught') for t in ta['tests']) and ta['unaltered'] == 'all graded items pass' and ta['set'] == 'all', 'the altered-copy run missed a test'
assert tn['as_expected'] == tn['of'], 'the participant ID 0 altered copies missed a test'
cf = json.load(open(f'{PR}/none-listed-changes-v0.9.json'))['washington']
assert cf['holds'] and cf['new_seal'] == seal, 'the proof is not of this build, or something else changed'
man = json.load(open(f'{W}/bundle/manifest.json')); T = {t['id']: t for t in man['totals']}
assert man['builder']['builder_version'] == '0.9.0' and man['names_layer']['rule_document'] == WK['rule_document_v0_7']['file']
s43, s47, s48, s49, s50 = (T[i]['split'] for i in ('T43', 'T47', 'T48', 'T49', 'T50'))
ds = s43['named_sellers_on_distress_marked_sales']
sv = WK['screen_v0_8']; A8, C8 = sv['attorney_general_tenant_category'], sv['federal_court_refused_first_listed_names']
kind = WK['kind_v0_8']['kind']; sh = s43['shapes_of_' + kind]
wp = {e: pages(f'{W}/WA-housing-readable-DRAFT-v7-{e}.pdf') for e in ('public', 'admin')}
readme = [f'# Washington housing, seventh version ({FOLDER}): participant ID 0 corrected', '',
          f'**Seal:** `{seal}` (sha256 of `bundle/SHA256SUMS`)', '**Status:** DRAFT. Not a notice. Nothing has been sent anywhere.',
          f"**Supersedes:** {man['supersedes']}. {ARCHIVE}", '',
          '## What changed from v6, and why', '',
          "HUD's multifamily property file writes participant ID `0`, with no name, type, address or phone, where it lists no owner or no management agent for a property. "
          'Every earlier edition counted that `0` as a real management agent running three Washington properties. There is no such agent. The Prism lane found it.', '',
          f"- Management agents (T05): {T['T05']['value'][0]} IDs, {T['T05']['value'][1]} with two or more properties, {T['T05']['value'][2]} properties under those. The sixth version said 126, 65 and 370.",
          f"- Properties for which HUD lists no management agent: {T['T05']['properties_none_listed']}. The bundle now says so, on the total and on each property. HUD lists an owner for every Washington property.",
          f"- Records: {cf['records']}. The count of properties with a listed agent (T24) goes from 431 to 428, and the agent finding follows. Every other total, finding, quote, law row and gap is the same (`proof/changes-from-v6.json`).",
          '- An address match is now labeled `address_only` (it said `name_only`), still admin-only.',
          '- Two compact files, `data/explorer_index.json.gz` and `data/records_spine.json.gz`, repeat sealed rows so the explorer can load them quickly. They hold nothing new.', '',
          'The names layer, first carried by the sixth version, is unchanged. Alexander, 2026-12-21 09:13 UTC: "We\'re not hiding the people\'s names who are already called out in the '
          'government documentation." His words are a sealed document of the bundle (`rules/housing-names-rule-2026-12-21.md`).', '',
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
          f"A name the organization rule does not read as an organization is not thereby a person. The kind is `{kind}`, and no party is called a person on the rule alone.", '',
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
          '- Names are carried for King County only; the other 38 counties remain a gap. The 51 fourth-version slices carry the federal names for every other state.',
          '- The US roll-up v5 pins this version\'s seal.',
          '- King County\'s download terms cite RCW 42.56.070: no use of lists of individuals for commercial purposes. This use is not commercial; the terms page is a sealed document.', '',
          '## What is here', '',
          '- `bundle/`: the sealed bundle. `bundle.zip` holds the same sealed files.',
          f"- `WA-housing-readable-DRAFT-v7-public.pdf` ({wp['public']} pages) and `-admin.pdf` ({wp['admin']} pages).",
          f"- `end-check-result.json`: the shared 12 checks, {sum(v['pass'] for v in c['checks'].values())} of {len(c['checks'])} pass.",
          f"- `grade-result-key-v0.9.json`: {g['passed']} of {g['of']} items pass against export.key.wa-housing-2026-12 v0.9, committed before this build.",
          f"- `proof/tamper-results.json`: {ta['caught']} altered copies caught, each by the check it was aimed at. `proof/tamper-results-id-0.json`: {tn['of'] - 1} more, aimed at participant ID 0, "
          'the compact files and the address label.',
          '- `proof/changes-from-v6.json`: every item compared with v6.', '',
          f"Builder build_housing_bundle.py {man['builder']['builder_version']} (sha256 in the manifest), state profile housing_state_wa.py, county module housing_county_wa_king.py, "
          'names module housing_names.py. A second build from copied inputs in another folder, with the inputs list renamed, gave the same seal.', '']
open(f'{P}/README-wa.md', 'w', encoding='utf-8').write('\n'.join(readme))
json.dump(cf, open(f'{P}/changes-from-v6.json', 'w'), indent=1)
for root, _, fs in os.walk(f'{W}/bundle'):
    for f in sorted(fs):
        p = os.path.join(root, f)
        put(p, os.path.join(wd, 'bundle', os.path.relpath(p, f'{W}/bundle')))
for a, b in [(f'{W}/bundle.zip', 'bundle.zip'), (f'{W}/WA-housing-readable-DRAFT-v7-public.pdf', 'WA-housing-readable-DRAFT-v7-public.pdf'),
             (f'{W}/WA-housing-readable-DRAFT-v7-admin.pdf', 'WA-housing-readable-DRAFT-v7-admin.pdf'), (f'{W}/end-check-result.json', 'end-check-result.json'),
             (f'{W}/grade-result-key-v0.9.json', 'grade-result-key-v0.9.json'), (f'{PR}/tamper-wa-v7-all-result.json', 'proof/tamper-results.json'),
             (f'{PR}/none-listed-tamper-wa-result.json', 'proof/tamper-results-id-0.json'), (f'{P}/changes-from-v6.json', 'proof/changes-from-v6.json'),
             (f'{P}/README-wa.md', 'README.md')]:
    put(a, f'{wd}/{b}')
print('WA', FOLDER, seal[:12], flush=True)

# ---- the lane's pinned inputs: the sixth version's input list, the same bytes (the rule document is placed with it)
M6 = '/tmp/housing/m6/manifest-inputs.json'; I6 = '/tmp/housing/inputs6'
MI = json.load(open(M6, encoding='utf-8')); files = MI['files'] if 'files' in MI else MI
rd = WK['rule_document_v0_7']['file']
assert sha(f'{I6}/{rd}') == files[rd]['sha256'] == WK['rule_document_v0_7']['sha256'], 'the rule document is not the one the key and the input list pin'
put(M6, f'{LANE}/wa-2026-12-v7/manifest-inputs.json')
put(f'{I6}/{rd}', f'{LANE}/wa-2026-12-v7/inputs/{rd}')
time.sleep(10)
bad = [p for p, h, n in placed if not os.path.exists(p) or os.path.getsize(p) != n or sha(p) != h]
rec = {'placed': len(placed), 'bytes': sum(n for _, _, n in placed), 'second_read_back_failures': bad, 'washington': {'folder': FOLDER, 'seal': seal},
       'files': [{'path': os.path.relpath(p, ROOT), 'sha256': h, 'bytes': n} for p, h, n in placed]}
json.dump(rec, open(f'{P}/placement-record.json', 'w'), indent=1)
if not bad:
    shutil.copyfile(f'{P}/placement-record.json', f'{LANE}/wa-2026-12-v7/placement-record.json')
print(json.dumps({'placed': len(placed), 'bytes': rec['bytes'], 'second_read_back_failures': len(bad)}))
sys.exit(1 if bad else 0)
