#!/usr/bin/env python3
"""Proof for housing builder 0.8.1: a build whose inputs hold no names rule document is what the sealed editions are.

Builder 0.8.1 gains the names layer (people a government record names on the system side), switched on only when the
inputs manifest holds rules/housing-names-rule-2026-12-21.md. Every sealed housing bundle was built before that. This
script shows, on the real pinned inputs, that nothing sealed is lost:

  Washington, the fifth version's inputs (county files, no rule document)
      builder 0.7.0 + the fifth version's profile and county module (the kept copies)  -> a
      builder 0.8.1 + the new profile and county module                                -> b
      a and b and the sealed fifth version hold every data file and report byte for byte the same. Only SHA256SUMS,
      export_meta.json and manifest.json differ, and manifest.json only in the builder's version and fingerprint and
      the profile's and county module's fingerprints. b carries no names_layer and no total after T42.

  Every jurisdiction without a profile (the sealed third-version slices, built by 0.6.0)
      builder 0.8.1 from the slice's staged inputs, with the answer key and the superseded edition the slice was sealed
      with -> every data file and report byte for byte as sealed; manifest.json differs only in the builder's version
      and fingerprint.

Nothing is placed, sealed for use or registered by this script; its builds are test builds in the work folder.

Usage: python3 -I prove_builder_081.py <tools_dir> <wa_v5_inputs_dir> <wa_v5_manifest_inputs.json> <sealed_wa_v5_bundle>
                                       <slices_inputs_root> <slices_sealed_root> <national_key.json> <work_dir> <out.json>
                                       [--jobs N] [--states ST,ST,...]
<tools_dir> holds build_housing_bundle.py (0.8.1), housing_state_wa.py, housing_county_wa_king.py, housing_names.py, the
kept copies build_housing_bundle_46f8f9dd.py (0.7.0), housing_state_wa_8179694a.py and housing_county_wa_king_5a25def2.py,
bundle_core.py and slice_parts.py. Exit code 0 only if every statement holds.
"""
import concurrent.futures, hashlib, json, os, shutil, subprocess, sys

_a = sys.argv[1:]
JOBS, ONLY = 3, None
if '--jobs' in _a:
    _i = _a.index('--jobs'); JOBS = int(_a[_i + 1]); del _a[_i:_i + 2]
if '--states' in _a:
    _i = _a.index('--states'); ONLY = [s.lower() for s in _a[_i + 1].split(',')]; del _a[_i:_i + 2]
TOOLS, WA_IN, WA_MANI, WA_SEALED, SL_IN, SL_SEALED, NKEY, WORK, OUT = _a
SEAL_FILES = ['SHA256SUMS', 'export_meta.json', 'manifest.json']
BUILDER_FIELDS = ['/builder/builder_sha256', '/builder/builder_version']
WA_FIELDS = BUILDER_FIELDS + ['/county_layer/module/sha256', '/state_profile/sha256']
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
problems = []


def need(ok, what):
    if not ok:
        problems.append(what)
    return bool(ok)


def files(d):
    return {os.path.relpath(os.path.join(r, f), d): sha(os.path.join(r, f)) for r, _, fs in os.walk(d) for f in fs}


def seal(d):
    return sha(os.path.join(d, 'SHA256SUMS'))


def manifest(d):
    return json.load(open(os.path.join(d, 'manifest.json'), encoding='utf-8'))


def manifest_diff(a, b, p=''):
    if isinstance(a, dict) and isinstance(b, dict):
        return [x for k in sorted(set(a) | set(b)) for x in (manifest_diff(a[k], b[k], p + '/' + k) if k in a and k in b else [p + '/' + k])]
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return [x for i, (u, v) in enumerate(zip(a, b)) for x in manifest_diff(u, v, f'{p}[{i}]')]
    return [] if a == b else [p]


def differing(a, b):
    fa, fb = files(a), files(b)
    return sorted(k for k in set(fa) | set(fb) if fa.get(k) != fb.get(k)), len(fa), len(fb)


def build(builder, inputs, mani, name, state, more=()):
    out = os.path.join(WORK, name, 'bundle')
    shutil.rmtree(os.path.join(WORK, name), ignore_errors=True)
    r = subprocess.run([sys.executable, '-I', builder, inputs, mani, out, '--state', state, *more], capture_output=True, text=True, cwd=WORK)
    if r.returncode:
        raise RuntimeError(f'build {name} failed: {r.stderr[-800:]}')
    return out


os.makedirs(WORK, exist_ok=True)
NEW = os.path.join(TOOLS, 'build_housing_bundle.py')
OLD_DIR = os.path.join(WORK, 'tools-0.7.0')   # 0.7.0 with the fifth version's profile and county module under their own names; the names module is not there
shutil.rmtree(OLD_DIR, ignore_errors=True); os.makedirs(OLD_DIR)
for src, dst in (('build_housing_bundle_46f8f9dd.py', 'build_housing_bundle.py'), ('housing_state_wa_8179694a.py', 'housing_state_wa.py'),
                 ('housing_county_wa_king_5a25def2.py', 'housing_county_wa_king.py'),
                 ('bundle_core.py', 'bundle_core.py'), ('slice_parts.py', 'slice_parts.py')):
    shutil.copyfile(os.path.join(TOOLS, src), os.path.join(OLD_DIR, dst))
OLD = os.path.join(OLD_DIR, 'build_housing_bundle.py')
res = {'what': 'Housing builder 0.8.1 on inputs with no names rule document: Washington from the fifth version\'s inputs, and every jurisdiction without a profile',
       'why': 'Rule 1 of the stack: a version carries forward every win. 0.8.1 adds the names layer; nothing sealed before it may change.',
       'builder_0_7_0_sha256': sha(OLD), 'builder_0_8_1_sha256': sha(NEW),
       'profile_fifth_version_sha256': sha(os.path.join(OLD_DIR, 'housing_state_wa.py')), 'profile_new_sha256': sha(os.path.join(TOOLS, 'housing_state_wa.py')),
       'county_module_fifth_version_sha256': sha(os.path.join(OLD_DIR, 'housing_county_wa_king.py')), 'county_module_new_sha256': sha(os.path.join(TOOLS, 'housing_county_wa_king.py')),
       'names_module_sha256': sha(os.path.join(TOOLS, 'housing_names.py')),
       'core_sha256': sha(os.path.join(TOOLS, 'bundle_core.py')), 'slice_parts_sha256': sha(os.path.join(TOOLS, 'slice_parts.py')),
       'wa_inputs_manifest_sha256': sha(WA_MANI), 'national_key_sha256': sha(NKEY)}

# ── Washington from the fifth version's inputs ──
wa_files = json.load(open(WA_MANI, encoding='utf-8'))['files']
need(not any(f.startswith('rules/') for f in wa_files), "the fifth version's inputs manifest holds a rule document")
a = build(OLD, WA_IN, WA_MANI, 'wa-070', 'WA')
b = build(NEW, WA_IN, WA_MANI, 'wa-080', 'WA')
ma, mb, ms = manifest(a), manifest(b), manifest(WA_SEALED)
d_ab, n_a, n_b = differing(a, b)
d_sb, n_s, _ = differing(WA_SEALED, b)
d_sa, _, _ = differing(WA_SEALED, a)
md_ab, md_sb, md_sa = manifest_diff(ma, mb), manifest_diff(ms, mb), manifest_diff(ms, ma)
tb = [t['id'] for t in mb['totals']]
res['washington_fifth_version_inputs'] = {
    'sealed_seal': seal(WA_SEALED), 'sealed_builder_version': ms['builder']['builder_version'], 'seal_0_7_0_rebuilt': seal(a), 'seal_0_8_1': seal(b),
    'files_in_bundle': {'sealed': n_s, '0.7.0': n_a, '0.8.1': n_b},
    'files_differing_0_7_0_vs_0_8_1': d_ab, 'manifest_fields_differing_0_7_0_vs_0_8_1': md_ab,
    'files_differing_sealed_vs_0_8_1': d_sb, 'manifest_fields_differing_sealed_vs_0_8_1': md_sb,
    'files_differing_sealed_vs_0_7_0': d_sa, 'manifest_fields_differing_sealed_vs_0_7_0': md_sa,
    'names_layer_in_0_8_1_manifest': 'names_layer' in mb, 'last_total_0_8_1': tb[-1], 'totals_0_8_1': len(tb),
    'supersedes_0_8_1': mb.get('supersedes'), 'title_0_8_1': mb['bundle']}
need(n_s == n_a == n_b, 'Washington: the three bundles hold different numbers of files')
need(d_ab == SEAL_FILES, f'Washington: 0.8.1 differs from 0.7.0 in more than the seal files: {d_ab}')
need(md_ab == WA_FIELDS, f'Washington: the 0.8.1 manifest differs from 0.7.0 beyond the builder and profile fingerprints: {md_ab}')
need(d_sb == SEAL_FILES, f'Washington: 0.8.1 differs from the sealed fifth version in more than the seal files: {d_sb}')
need(md_sb == WA_FIELDS, f'Washington: the 0.8.1 manifest differs from the sealed one beyond the builder and profile fingerprints: {md_sb}')
# The kept 0.7.0 copies are the files that built the sealed fifth version, so their rebuild is the sealed bundle byte for byte (prove_builder_070.py
# compared two different builders there, which is why it allowed the builder fields; the first run of this script copied that statement and failed
# on a rebuild that had no difference at all).
need(d_sa == [] and md_sa == [], f'Washington: 0.7.0 does not rebuild the sealed fifth version byte for byte: {d_sa} {md_sa}')
need('names_layer' not in mb and tb[-1] == 'T42', 'Washington: the build without the rule document carries a names layer or a total after T42')
need(mb.get('supersedes') == ms.get('supersedes'), 'Washington: the build without the rule document names another superseded edition')

# ── every jurisdiction without a profile ──
nkey = json.load(open(NKEY, encoding='utf-8'))
AK_USED = f"{nkey['key_id']} v{nkey['key_version']}"   # the answer key the slices were sealed with (the national key itself)
states = sorted(s for s in os.listdir(SL_SEALED) if os.path.isfile(os.path.join(SL_SEALED, s, 'bundle', 'manifest.json')) and (ONLY is None or s in ONLY))


def one(st):
    ST = st.upper()
    sealed = os.path.join(SL_SEALED, st, 'bundle')
    ms_ = manifest(sealed)
    inp = os.path.join(SL_IN, st)
    more = ['--answer-key', AK_USED, '--supersedes', nkey['per_jurisdiction'][ST]['supersedes']]
    try:
        new = build(NEW, inp, os.path.join(inp, 'manifest-inputs.json'), 'slice-' + st, ST, more)
    except RuntimeError as e:
        return st, {'error': str(e)}
    mn = manifest(new)
    d, n_sealed, n_new = differing(sealed, new)
    r = {'sealed_seal': seal(sealed), 'sealed_builder_version': ms_['builder']['builder_version'], 'profile_file_sealed': ms_['state_profile'].get('file'),
         'seal_0_8_1': seal(new), 'files_in_bundle': n_sealed, 'files_differing': d, 'manifest_fields_differing': manifest_diff(ms_, mn),
         'names_layer_in_0_8_1_manifest': 'names_layer' in mn, 'county_layer_in_0_8_1_manifest': 'county_layer' in mn}
    shutil.rmtree(os.path.join(WORK, 'slice-' + st), ignore_errors=True)   # the test build is not kept
    return st, r


res['answer_key_given_to_the_slice_builds'] = AK_USED
with concurrent.futures.ThreadPoolExecutor(max_workers=JOBS) as ex:
    slices = dict(ex.map(one, states))
res['jurisdictions_without_a_profile'] = {'rebuilt': len(slices), 'all_under_the_sealed_root': ONLY is None, 'per_jurisdiction': slices}
for st, r in sorted(slices.items()):
    if 'error' in r:
        need(False, f'{st}: {r["error"][:300]}')
        continue
    need(r['profile_file_sealed'] is None, f'{st}: the sealed slice was built with a profile')
    need(r['files_differing'] == SEAL_FILES, f'{st}: 0.8.1 differs from the sealed slice in more than the seal files: {r["files_differing"]}')
    need(r['manifest_fields_differing'] == BUILDER_FIELDS, f'{st}: the manifest differs beyond the builder fields: {r["manifest_fields_differing"]}')
    need(not r['names_layer_in_0_8_1_manifest'] and not r['county_layer_in_0_8_1_manifest'], f'{st}: a names or county layer appears')

res['statements_checked'] = 8 + 4 * len(slices)
res['result'] = 'every statement holds' if not problems else problems
json.dump(res, open(OUT, 'w', encoding='utf-8'), indent=1)
print(json.dumps({'washington': {k: v for k, v in res['washington_fifth_version_inputs'].items() if 'differing' in k or k.startswith('seal')},
                  'slices_rebuilt': len(slices), 'slices_as_sealed': sum(1 for r in slices.values() if r.get('files_differing') == SEAL_FILES
                                                                         and r.get('manifest_fields_differing') == BUILDER_FIELDS),
                  'result': res['result']}, indent=1))
sys.exit(1 if problems else 0)
