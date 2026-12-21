import json, os, hashlib, sys
B = '/mnt/project-files/export-format/bundles'
v8 = {r[0]: r[1] for r in json.load(open('/mnt/project-files/atlas-mental-health/handover-2026-12-21/registry/cfg_v8.json'))['rows']}
rows = []
for d in sorted(os.listdir(B)):
    if not d.endswith('-mental-health-federal-cms-2026q3-v9'): continue
    p = os.path.join(B, d)
    seal = hashlib.sha256(open(os.path.join(p, 'bundle', 'SHA256SUMS'), 'rb').read()).hexdigest()
    files = 0; size = 0
    for root, _, fs in os.walk(p):
        for f in fs:
            files += 1; size += os.path.getsize(os.path.join(root, f))
    sup = d[:-2] + 'v8'
    m = json.load(open(os.path.join(p, 'bundle', 'manifest.json')))
    assert v8[sup] in json.dumps(m.get('supersedes', '')), (d, 'manifest supersedes does not name the registry v8 seal')
    rows.append([d, seal, sup, v8[sup], files, size])
print(len(rows), sum(r[4] for r in rows), sum(r[5] for r in rows))
cfg = {'rows': rows, 'version_label': 'v9',
       'answer_key': 'US_MENTAL_HEALTH_FEDERAL_SLICE_KEY v0.12 (atlas e279b87; a bed count the CMS POS record leaves empty reads blank on the record in report 01, never 0, with one cited note line; everything else pinned to v8; older keys stay frozen)',
       'builder_slice': 'export.bundle_builder.mental_health_federal_slice 0.9.0 00437d92',
       'builder_rollup': 'export.bundle_builder.mental_health_federal_rollup 0.9.0 00437d92',
       'read_back_at': sys.argv[1], 'read_back_note': sys.argv[2]}
json.dump(cfg, open('/tmp/mh/registry/cfg_v9.json', 'w'), indent=1)
