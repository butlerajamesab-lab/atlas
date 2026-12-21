"""Config for the registry rows of the mental health versions that carry OIG's name fields:
national v10 (supersedes v9) and WA v20 (supersedes v19).
Usage: python3 -I make_cfg_mental_health_names.py <national|wa> <read_back_at ISO> <read_back_note> <out.json>
Each predecessor seal is read from the predecessor folder's bundle/SHA256SUMS and must be named by the new manifest's
supersedes; the generator's dry run then proves the same seals are the registry's current rows.
"""
import json, os, hashlib, sys
B = '/mnt/project-files/export-format/bundles'
which, at, note, out = sys.argv[1:5]
if which == 'national':
    suffix, prev = '-mental-health-federal-cms-2026q3-v10', 'v9'
    cfg = {'version_label': 'v10',
           'answer_key': 'US_MENTAL_HEALTH_FEDERAL_SLICE_KEY v0.13 (atlas f164a0b; the OIG exclusion records carry the four name fields OIG prints, UPIN, birth date and address stay out, the NPI is the only join; everything else pinned to v9; older keys stay frozen)',
           'builder_slice': 'export.bundle_builder.mental_health_federal_slice 0.10.0 b183e432',
           'builder_rollup': 'export.bundle_builder.mental_health_federal_rollup 0.10.0 b183e432'}
else:
    suffix, prev = 'wa-mental-health-facilities-cms-2026q3-v20', 'v19'
    cfg = {'version_label': 'v20',
           'answer_key': 'WA_MENTAL_HEALTH_BUNDLE_KEY v0.25 (atlas 85adef3; the 9 OIG exclusion records carry the four name fields OIG prints, UPIN, birth date and address stay out, the NPI is the only join; an empty bed count prints blank on the record; everything else pinned to v19; older keys stay frozen)',
           'builder_slice': 'export.bundle_builder.mental_health 0.20.0 f7c5ba1d'}
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
rows = []
for d in sorted(os.listdir(B)):
    if not d.endswith(suffix): continue
    p = os.path.join(B, d); seal = sha(os.path.join(p, 'bundle', 'SHA256SUMS'))
    files = 0; size = 0
    for root, _, fs in os.walk(p):
        for f in fs:
            files += 1; size += os.path.getsize(os.path.join(root, f))
    sup = d[:d.rindex('-v')] + '-' + prev
    sup_seal = sha(os.path.join(B, sup, 'bundle', 'SHA256SUMS'))
    m = json.load(open(os.path.join(p, 'bundle', 'manifest.json')))
    assert sup_seal in json.dumps(m.get('supersedes', '')), (d, 'manifest supersedes does not name the predecessor seal')
    rows.append([d, seal, sup, sup_seal, files, size])
cfg.update({'rows': rows, 'read_back_at': at, 'read_back_note': note})
json.dump(cfg, open(out, 'w'), indent=1)
print(len(rows), sum(r[4] for r in rows), sum(r[5] for r in rows),
      hashlib.md5(','.join(r[2] + '|' + r[3] for r in sorted(rows)).encode()).hexdigest())
