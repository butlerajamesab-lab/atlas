#!/usr/bin/env python3
"""Places the 53 sealed state pharmacy bundles and the roll-up in the project's export folder, then reads every placed file back.

For each bundle it writes <bundles_dir>/<name>/ with:
  bundle/                      the sealed bundle, file for file (no zip)
  *.pdf                        the readable view and the companion volumes of the inspectors' words
  grade-result-*.json          the grade against the key
  end-check-result.json        the shared end checks (check 9 is the exports thread's private list)
  render-result-*.json         page counts and sha256 of every PDF
  README.md                    what it is, its seal, key, grade, end checks, files and how to check
A folder that already exists is never written over: placement stops.
Read-back: every placed file is read again and its sha256 compared with the source; the seal is recomputed from the
placed SHA256SUMS and every file it lists is rehashed. A second full read-back runs after the first (the folder is a
network mount). The record is written to <record_json>.

Usage: python3 -I place_pharmacy_bundles.py <builds dir> <grades dir> <end checks dir> <pdf dir> <rollup dir> <bundles_dir> <record_json> [spine]
  builds dir: <st>/ bundle folders; grades dir: <st>.json; end checks dir: <st>.json; pdf dir: <st>/ with PDFs and render-result-*.json;
  rollup dir: b1/ (bundle), grade.json, end-check.json, pdf/ (PDF and render-result.json)
  spine (2026-12-22): places the versions that add the prescriber spine (WA v4, every other state v2, roll-up v2; state key v0.5,
  roll-up key v0.7). Each bundle's own manifest must name the folder it is placed under. Without the word, the first edition's names.
"""
import datetime as _dt
import hashlib, json, os, shutil, sys, time

BLD, GRD, CHK, PDF, ROLL, DEST, RECORD = sys.argv[1:8]
SPINE = len(sys.argv) > 8 and sys.argv[8] == 'spine'
STATES = ['AK', 'AL', 'AR', 'AZ', 'CA', 'CO', 'CT', 'DC', 'DE', 'FL', 'GA', 'GU', 'HI', 'IA', 'ID', 'IL', 'IN', 'KS', 'KY', 'LA', 'MA', 'MD', 'ME', 'MI',
          'MN', 'MO', 'MS', 'MT', 'NC', 'ND', 'NE', 'NH', 'NJ', 'NM', 'NV', 'NY', 'OH', 'OK', 'OR', 'PA', 'PR', 'RI', 'SC', 'SD', 'TN', 'TX', 'UT', 'VA',
          'VT', 'WA', 'WI', 'WV', 'WY']
STATE_NAMES = {'AK': 'Alaska', 'AL': 'Alabama', 'AR': 'Arkansas', 'AZ': 'Arizona', 'CA': 'California', 'CO': 'Colorado', 'CT': 'Connecticut',
               'DC': 'District of Columbia', 'DE': 'Delaware', 'FL': 'Florida', 'GA': 'Georgia', 'GU': 'Guam', 'HI': 'Hawaii', 'IA': 'Iowa',
               'ID': 'Idaho', 'IL': 'Illinois', 'IN': 'Indiana', 'KS': 'Kansas', 'KY': 'Kentucky', 'LA': 'Louisiana', 'MA': 'Massachusetts',
               'MD': 'Maryland', 'ME': 'Maine', 'MI': 'Michigan', 'MN': 'Minnesota', 'MO': 'Missouri', 'MS': 'Mississippi', 'MT': 'Montana',
               'NC': 'North Carolina', 'ND': 'North Dakota', 'NE': 'Nebraska', 'NH': 'New Hampshire', 'NJ': 'New Jersey', 'NM': 'New Mexico',
               'NV': 'Nevada', 'NY': 'New York', 'OH': 'Ohio', 'OK': 'Oklahoma', 'OR': 'Oregon', 'PA': 'Pennsylvania', 'PR': 'Puerto Rico',
               'RI': 'Rhode Island', 'SC': 'South Carolina', 'SD': 'South Dakota', 'TN': 'Tennessee', 'TX': 'Texas', 'UT': 'Utah', 'VA': 'Virginia',
               'VT': 'Vermont', 'WA': 'Washington', 'WI': 'Wisconsin', 'WV': 'West Virginia', 'WY': 'Wyoming'}


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as fh:
        for x in iter(lambda: fh.read(1 << 22), b''):
            h.update(x)
    return h.hexdigest()


def readme(st, name, man, seal, grade, endc, renders, pdfs):
    adj = STATE_NAMES[st] if st != 'US' else 'United States'
    b = man['builder']
    lines = [f'# {adj} pharmacy lane: sealed bundle {name}', '',
             'Draft. Not a notice. Nothing has been sent.', '',
             f'- Seal: `{seal}` (sha256 of bundle/SHA256SUMS)',
             f"- Key: {man['key']} (atlas docs/keys/pharmacy-lane/), committed before the builder; grade {grade['passed']} of {grade['of']} ({os.path.basename(grade['_file'])})",
             f"- Builder: {b['builder_id']} {b['builder_version']}, sha256 {b['builder_sha256']} (atlas scripts/lanes/pharmacy-national-2026-12/); two builds byte-identical",
             f"- End checks: {sum(v['pass'] for v in endc['checks'].values())} of 12 (end-check-result.json); check 9 is the exports thread's private names list, run by that thread",
             f"- Supersedes: {man.get('supersedes') or 'nothing (first edition)'}" + (f" ({prev_name(st)})" if SPINE else ''),
             f"- Built from: the national release {man['national_release']['folder']} (SHA256SUMS {man['national_release']['SHA256SUMS_sha256']}) and the DEA ARCOS release "
             f"{man['dea_arcos_release']['folder']} (SHA256SUMS {man['dea_arcos_release']['SHA256SUMS_sha256']})"
             + (f"; and the prescriber spine release {man['prescriber_spine_release']['folder']} (SHA256SUMS {man['prescriber_spine_release']['SHA256SUMS_sha256']})" if SPINE else ''), '']
    if SPINE:
        lines += spine_lines(st, man, grade)
    lines += ['## Files', '', '- `bundle/`: the sealed bundle (manifest, data, reports; the synopsis is report/00-synopsis.md)']
    for r in renders:
        for p in r['pdfs']:
            lines.append(f"- `{p['file']}`: {p['pages']:,} pages, sha256 {p['sha256']}")
    lines += [f"- `{x}`" for x in sorted(pdfs['json'])]
    lines += ['', '## How to check', '',
              '- From inside `bundle/`: `sha256sum -c SHA256SUMS`; then the sha256 of `SHA256SUMS` is the seal above.',
              '- Rebuild with the builder named above from the pinned releases; the seal comes out the same.',
              '- Every fact line in the reports ends with the code of the document, record, finding or gap it rests on.', '']
    if SPINE and st == 'HI':
        lines += ['## Editions', '', 'Public and admin. One finding (drug citations graded actual harm or worse: 1 citation at 1 home) rests on a single record. Under the '
                  "single-evidence rule that makes it an admin item, so this version's explorer index marks it admin (reason single_record) and the public PDF leaves its lines out and "
                  "says so; the admin PDF prints them. The record itself is CMS's own and prints in both. The sealed findings file and reports carry the finding exactly as the first "
                  'edition sealed it (the key says every earlier item is carried unchanged). The first edition printed it in its one public PDF and its README said no item rests on '
                  'a single piece of evidence; that was wrong for this finding, and a dated note sits beside that folder. A Hawaii version with the finding itself marked admin is '
                  "Alexander's call.", '']
    elif st == 'US':
        lines += ['## What it is', '', 'The roll-up pins all 53 state bundles by seal (listed in its manifest and report 01), checks their totals against the national release files, '
                  'and carries what no bundle holds. It carries no prescriber, citation or owner-role row and runs no finding. One edition.', '']
    elif st == 'WA':
        lines += ['## Editions', '', 'Public and admin. The admin edition also prints the 486 passages from the DSHS copies the lane read wholly or partly by OCR; '
                  "CMS's own statement text for every citation prints in both. Everything else is the same in both editions.", '']
    else:
        lines += ['## Edition', '', "One edition: CMS publishes the statement text itself and no item rests on a single piece of evidence. Statements held by the lane's name screen print in no edition.", '']
    return '\n'.join(lines)


def prev_name(st):
    return 'us-pharmacy-lane-2026-12-v1' if st == 'US' else 'wa-pharmacy-lane-2026-12-v3' if st == 'WA' else f'{st.lower()}-pharmacy-lane-2026-12-v1'


def spine_lines(st, man, grade):
    tv = {t['id']: t['value'] for t in man['totals']}
    if st == 'US':
        return ['## What this version adds', '',
                f"- The national counts of the roles filed by the facility's state, each prescriber and each facility counted once: {tv['U20'][1]:,} prescribers, {tv['U20'][0]:,} roles, "
                f"{tv['U20'][2]:,} facilities with a role, of {tv['U20'][3]:,} facilities enrolled in the 53 (U20).",
                f"- {tv['U22'][0]:,} prescribers hold a role at a facility enrolled in a state other than the state of their Part D record; {tv['U22'][1]:,} hold roles in two or more "
                f"facility states; {tv['U22'][2]:,} hold every role outside the state of their Part D record (U22).",
                f"- {tv['U21'][0]:,} roles at facilities enrolled under a state code with no bundle (U21).",
                '- Carried from the first edition: U01 to U13, every record that is not a member pin, and every gap but one. That one said facilities with a role are not counted nationally; '
                'they are counted here, so it is restated for companies and grams only (key v0.7).', '']
    sizes = {f: os.path.getsize(os.path.join(man['_dir'], f)) for f in man['explorer_cut']['files']}
    return ['## What this version adds', '',
            f"- The owner and control roles Part D prescribers hold at facilities enrolled in {st}, whatever the prescriber's Part D state: {tv['T20'][0]:,} roles, {tv['T20'][1]:,} prescribers, "
            f"{tv['T20'][2]:,} facilities with a role, of {tv['T21'][0]:,} facilities enrolled in CMS's six Enrollments files (T20, T21). Each role is matched by official ID, never by name.",
            f"- Of those roles, {tv['T22'][1]:,} are held under another state's Part D file and {tv['T22'][2]:,} under a Part D code with no bundle; {tv['T22'][3]:,} prescribers have a Part D "
            f"state other than {st} (T22). Two states print side by side; neither file says why they differ, and a role is a listed position, not care given there.",
            '- Carried unchanged from the version it supersedes: every document, quote, law row, entity, record, finding, gap, total and report line (the grade checks each).',
            '- Explorer files, all listed in SHA256SUMS: ' + '; '.join(f'`{f}` {b:,} bytes' for f, b in sizes.items()) + '. The compressed record file holds the role records only.', '']


def place(st, name, src_bundle, grade_p, endc_p, pdf_dir_files, render_ps, key_ver):
    out = os.path.join(DEST, name)
    if os.path.exists(out):
        raise SystemExit(f'{out} exists; placement never writes over a folder')
    pairs = []
    for root, _, files in os.walk(src_bundle):
        for f in files:
            sp = os.path.join(root, f)
            pairs.append((sp, os.path.join(out, 'bundle', os.path.relpath(sp, src_bundle))))
    for sp in pdf_dir_files:
        pairs.append((sp, os.path.join(out, os.path.basename(sp))))
    gname = f'grade-result-key-v{key_ver}.json'
    pairs += [(grade_p, os.path.join(out, gname)), (endc_p, os.path.join(out, 'end-check-result.json'))]
    for rp in render_ps:
        pairs.append((rp, os.path.join(out, os.path.basename(rp))))
    man = json.load(open(os.path.join(src_bundle, 'manifest.json')))
    if SPINE and man['bundle'] != name:
        raise SystemExit(f"{st}: the bundle names itself {man['bundle']}, not {name}")
    man['_dir'] = src_bundle
    seal = sha(os.path.join(src_bundle, 'SHA256SUMS'))
    grade = json.load(open(grade_p)); grade['_file'] = gname
    endc = json.load(open(endc_p))
    renders = [json.load(open(r)) for r in render_ps]
    rd = readme(st, name, man, seal, grade, endc, renders, {'json': [gname, 'end-check-result.json'] + [os.path.basename(r) for r in render_ps]})
    for sp, dp in pairs:
        os.makedirs(os.path.dirname(dp), exist_ok=True)
        shutil.copyfile(sp, dp)
    open(os.path.join(out, 'README.md'), 'w', encoding='utf-8').write(rd)
    expect = {dp: sha(sp) for sp, dp in pairs}
    expect[os.path.join(out, 'README.md')] = hashlib.sha256(rd.encode()).hexdigest()
    return {'jurisdiction': st, 'folder': name, 'seal': seal, 'files': len(expect), 'bytes': sum(os.path.getsize(sp) for sp, _ in pairs) + len(rd.encode()),
            '_expect': expect}


def read_back(entry):
    bad = [p for p, h in entry['_expect'].items() if sha(p) != h]
    bdir = os.path.join(DEST, entry['folder'], 'bundle')
    sums = open(os.path.join(bdir, 'SHA256SUMS'), 'rb').read()
    if hashlib.sha256(sums).hexdigest() != entry['seal']:
        bad.append('seal')
    for line in sums.decode().splitlines():
        h, f = line.split('  ', 1)
        if sha(os.path.join(bdir, f)) != h:
            bad.append('bundle/' + f)
    return bad


entries = []
for st in STATES:
    s = st.lower()
    name = ('wa-pharmacy-lane-2026-12-v4' if st == 'WA' else f'{s}-pharmacy-lane-2026-12-v2') if SPINE else 'wa-pharmacy-lane-2026-12-v3' if st == 'WA' else f'{s}-pharmacy-lane-2026-12-v1'
    pdir = os.path.join(PDF, s)
    pdfs = sorted(os.path.join(pdir, f) for f in os.listdir(pdir) if f.endswith('.pdf'))
    rps = sorted(os.path.join(pdir, f) for f in os.listdir(pdir) if f.startswith('render-result-'))
    if not pdfs or not rps or any(f.endswith('.html') for f in os.listdir(pdir)):
        raise SystemExit(f'{st}: PDFs missing or a render did not finish')
    entries.append(place(st, name, os.path.join(BLD, s), os.path.join(GRD, f'{s}.json'), os.path.join(CHK, f'{s}.json'), pdfs, rps, '0.5' if SPINE else '0.2'))
    print(st, 'placed', entries[-1]['files'], 'files', flush=True)
rp = os.path.join(ROLL, 'pdf')
entries.append(place('US', 'us-pharmacy-lane-2026-12-v2' if SPINE else 'us-pharmacy-lane-2026-12-v1', os.path.join(ROLL, 'b1'), os.path.join(ROLL, 'grade.json'), os.path.join(ROLL, 'end-check.json'),
                     sorted(os.path.join(rp, f) for f in os.listdir(rp) if f.endswith('.pdf')), [os.path.join(rp, 'render-result.json')], '0.7' if SPINE else '0.3'))
first = {e['folder']: read_back(e) for e in entries}
time.sleep(15)
second = {e['folder']: read_back(e) for e in entries}
rec = {'placed_utc': _dt.datetime.now(_dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'destination': DEST,
       'bundles': [{k: v for k, v in e.items() if k != '_expect'} | {'read_back_first': first[e['folder']] or 'all equal', 'read_back_second': second[e['folder']] or 'all equal'}
                   for e in entries],
       'totals': {'bundles': len(entries), 'files': sum(e['files'] for e in entries), 'bytes': sum(e['bytes'] for e in entries),
                  'read_back_failures': sum(len(v) for v in first.values()) + sum(len(v) for v in second.values())}}
os.makedirs(os.path.dirname(RECORD), exist_ok=True)
json.dump(rec, open(RECORD, 'w'), indent=1)
print(json.dumps(rec['totals']))
