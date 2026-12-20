#!/usr/bin/env python3
"""Place the compact set of the housing federal slices and the roll-up in project files, reading every file back.

Each slice folder gets its sealed bundle.zip (every sealed file, byte for byte), export_meta.json (holds the seal; outside the
seal), both readable PDFs, the shared-check result, the grade results against key v0.2 and v0.1, and a README. The unzipped
bundle folders stay out of project files for now because the store is near its limit (48.9 of 50 GB measured 2026-12-20).
The roll-up folder is small, so it is placed whole. Stops at the first file whose copy does not read back identical.
Usage: python3 -I place_national.py <dest_bundles_dir>
"""
import hashlib, json, os, shutil, sys, time, zipfile

DEST = sys.argv[1]
H = '/tmp/hnat'
K = json.load(open(f'{H}/key/US_HOUSING_FEDERAL_SLICE_KEY_v0.2.json', encoding='utf-8'))
PJ = K['per_jurisdiction']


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


for st in sorted(PJ):
    s = st.lower(); folder = PJ[st]['folder']; src = f'{H}/b2/{s}'; d = os.path.join(DEST, folder)
    seal = json.load(open(f'{src}/bundle/export_meta.json'))['seal']
    if seal_from_zip(f'{src}/bundle.zip') != seal or hashlib.sha256(open(f'{src}/bundle/SHA256SUMS', 'rb').read()).hexdigest() != seal:
        raise SystemExit(f'{st}: seal differs between folder, zip and export_meta')
    g2 = json.load(open(f'{src}/grade-result.json'))
    if g2['failed'] or json.load(open(f'{H}/logs/{s}.check.json'))['unmet']:
        raise SystemExit(f'{st}: not every check or graded item passes; not placed')
    g1 = json.load(open(f'{src}/grade-result-key-v0.1.json'))
    ck = json.load(open(f'{H}/logs/{s}.check.json'))
    readme = '\n'.join([
        f"# {PJ[st]['name']} housing, federal slice v1 ({folder})", '',
        f"Seal {seal} (sha256 of SHA256SUMS inside bundle.zip; recompute it from the zip).", '',
        'One of the 51 US housing federal slices (national files only: HUD Section 8 properties, contracts and published inspection scores, HUD tax-credit projects, '
        'USAspending award records joined by HUD contract number, CFPB mortgage complaints, HMDA lender lists and action counts). State and city records are listed '
        'as gaps, never as zero. Washington is not in this set: it has its own deeper bundle, wa-housing-2026-12-v2.', '',
        '## What is here', '',
        '- bundle.zip: every sealed file of the bundle (manifest.json, data/*, report/*, SHA256SUMS), byte for byte. The unzipped folder is not kept in project '
        'files because the store is near its limit; unzip it to check it.',
        '- export_meta.json: holds the seal; outside the seal.',
        f"- {st}-housing-readable-DRAFT-v1-public.pdf and -admin.pdf: the readable editions (cover, plain-language synopsis, the four reports).",
        f"- end-check-result.json: the shared 12 checks ({sum(v['pass'] for v in ck['checks'].values())} of {len(ck['checks'])} pass; status {ck['status']}).",
        f"- grade-result-key-v0.2.json: {g2['passed']} of {g2['of']} graded items pass against export.key.us-housing-federal-slices-2026-12 v0.2, the key this slice names.",
        f"- grade-result-key-v0.1.json: {g1['passed']} of {g1['of']} against v0.1; fails only {', '.join(g1['failed'])} "
        '(NX12: the manifest names v0.2; T13 where present: v0.1 typed 9 inspection IDs with ".0", restated in v0.2).', '',
        'Builder build_housing_bundle.py 0.4.1 (sha256 in the manifest). A second build from another folder gave the same SHA256SUMS. Draft. Not a notice. Nothing has been sent.', ''])
    open(f'{H}/place/README-{s}.md', 'w', encoding='utf-8').write(readme)
    for a, b in [(f'{src}/bundle.zip', 'bundle.zip'), (f'{src}/bundle/export_meta.json', 'export_meta.json'),
                 (f'{src}/{st}-housing-readable-DRAFT-v1-public.pdf', f'{st}-housing-readable-DRAFT-v1-public.pdf'),
                 (f'{src}/{st}-housing-readable-DRAFT-v1-admin.pdf', f'{st}-housing-readable-DRAFT-v1-admin.pdf'),
                 (f'{H}/logs/{s}.check.json', 'end-check-result.json'), (f'{src}/grade-result.json', 'grade-result-key-v0.2.json'),
                 (f'{src}/grade-result-key-v0.1.json', 'grade-result-key-v0.1.json'), (f'{H}/place/README-{s}.md', 'README.md')]:
        put(a, os.path.join(d, b))
    print(st, folder, seal[:12], flush=True)

# roll-up: whole folder
ru = f'{H}/ru'; d = os.path.join(DEST, K['rollup']['folder'])
for root, _, fs in os.walk(f'{ru}/out/bundle'):
    for f in fs:
        p = os.path.join(root, f)
        put(p, os.path.join(d, 'bundle', os.path.relpath(p, f'{ru}/out/bundle')))
for a, b in [(f'{ru}/out/bundle.zip', 'bundle.zip'), (f'{ru}/out/US-housing-rollup-readable-DRAFT-v1.pdf', 'US-housing-rollup-readable-DRAFT-v1.pdf'),
             (f'{ru}/end-check-result.json', 'end-check-result.json'), (f'{ru}/grade-rollup-v0.2.json', 'grade-result-key-v0.2.json'),
             (f'{ru}/grade-rollup-v0.1.json', 'grade-result-key-v0.1.json'), (f'{ru}/README.md', 'README.md')]:
    put(a, os.path.join(d, b))
print('rollup', K['rollup']['folder'])
time.sleep(10)
bad = [p for p, h, n in placed if not os.path.exists(p) or os.path.getsize(p) != n or sha(p) != h]
json.dump({'placed': len(placed), 'bytes': sum(n for _, _, n in placed), 'second_read_back_failures': bad,
           'files': [{'path': os.path.relpath(p, DEST), 'sha256': h, 'bytes': n} for p, h, n in placed]},
          open(f'{H}/place/placement-record.json', 'w'), indent=1)
print(json.dumps({'placed': len(placed), 'bytes': sum(n for _, _, n in placed), 'second_read_back_failures': len(bad)}))
