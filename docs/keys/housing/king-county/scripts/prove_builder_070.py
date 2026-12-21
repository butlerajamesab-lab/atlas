#!/usr/bin/env python3
"""Proof for housing builder 0.7.0: a build whose inputs hold no county files is what the sealed editions are.

Builder 0.7.0 gains the places a state's profile can add county land records to (King County, Washington, from the fifth
Washington version). Every sealed housing bundle was built before that. This script shows, on the real pinned inputs,
that nothing sealed is lost:

  Washington, the fourth version's inputs (no county files)
      builder 0.6.1 + the fourth version's profile  -> a
      builder 0.7.0 + the new profile               -> b
      a and b and the sealed fourth version hold every data file and report byte for byte the same. Only SHA256SUMS,
      export_meta.json and manifest.json differ, and manifest.json only in the builder's version and fingerprint and
      the profile's fingerprint. b carries no county_layer, no total after T30 and no finding after f13.

  Every jurisdiction without a profile (the sealed third-version slices, built by 0.6.0)
      builder 0.7.0 from the slice's staged inputs, with the answer key and the superseded edition the slice was sealed
      with -> every data file and report byte for byte as sealed; manifest.json differs only in the builder's version
      and fingerprint.

  The one change in 0.7.0 that is not behind a profile: where a total's report line prints the pairs of a split (or of
  another of the dicts that line reads), a pair whose key ends in _year is printed as a year. No sealed total has such
  a pair, so no sealed report line can change; the scan here reads exactly the dicts the builder's line reads. (A
  total-level field whose own name ends in _year is not a pair of such a dict, is not read by that rule, and is listed
  for information.) The byte-for-byte comparisons above are the stronger statement of the same thing.

Nothing is placed, sealed for use or registered by this script; its builds are test builds in the work folder.

Usage: python3 -I prove_builder_070.py <tools_dir> <wa_v4_inputs_dir> <wa_v4_manifest_inputs.json> <sealed_wa_v4_bundle>
                                       <slices_inputs_root> <slices_sealed_root> <national_key.json> <work_dir> <out.json>
                                       [--jobs N] [--states ST,ST,...]
<tools_dir> holds build_housing_bundle.py (0.7.0), build_housing_bundle_89b491c4.py (0.6.1), housing_state_wa.py,
housing_state_wa_0503c181.py, housing_county_wa_king.py, bundle_core.py and slice_parts.py. <slices_inputs_root>/<st>
holds a slice's staged inputs and manifest-inputs.json; <slices_sealed_root>/<st>/bundle the sealed slice. Without
--states, every jurisdiction found under <slices_sealed_root> is rebuilt. Exit code 0 only if every statement holds.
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


TLINE_DICTS = ('split', 'rows', 'of', 'of_rows', 'national', 'assisted_units', 'business_ids', 'dates', 'property_ids', 'filed_years', 'districts')


def rule_year_keys(totals):
    """The pairs the 0.7.0 rule would print as a year: keys ending in _year inside the dicts a total's report line prints (tline in the builder)."""
    return [f"{t['id']}/{k}/{kk}" for t in totals for k in TLINE_DICTS if isinstance(t.get(k), dict) for kk in t[k] if kk.endswith('_year')]


def other_year_fields(totals):
    """For information: fields of a total whose own name ends in _year. The rule does not read them."""
    return sorted({k for t in totals for k in t if k.endswith('_year')})


os.makedirs(WORK, exist_ok=True)
NEW = os.path.join(TOOLS, 'build_housing_bundle.py')
OLD_DIR = os.path.join(WORK, 'tools-0.6.1')   # 0.6.1 and the fourth version's profile under their own names; the county module is not there
shutil.rmtree(OLD_DIR, ignore_errors=True); os.makedirs(OLD_DIR)
for src, dst in (('build_housing_bundle_89b491c4.py', 'build_housing_bundle.py'), ('housing_state_wa_0503c181.py', 'housing_state_wa.py'),
                 ('bundle_core.py', 'bundle_core.py'), ('slice_parts.py', 'slice_parts.py')):
    shutil.copyfile(os.path.join(TOOLS, src), os.path.join(OLD_DIR, dst))
OLD = os.path.join(OLD_DIR, 'build_housing_bundle.py')
res = {'what': 'Housing builder 0.7.0 on inputs with no county files: Washington from the fourth version\'s inputs, and every jurisdiction without a profile',
       'why': 'Rule 1 of the stack: a version carries forward every win. 0.7.0 adds county land records; nothing sealed before it may change.',
       'builder_0_6_1_sha256': sha(OLD), 'builder_0_7_0_sha256': sha(NEW),
       'profile_fourth_version_sha256': sha(os.path.join(OLD_DIR, 'housing_state_wa.py')), 'profile_new_sha256': sha(os.path.join(TOOLS, 'housing_state_wa.py')),
       'county_module_sha256': sha(os.path.join(TOOLS, 'housing_county_wa_king.py')),
       'core_sha256': sha(os.path.join(TOOLS, 'bundle_core.py')), 'slice_parts_sha256': sha(os.path.join(TOOLS, 'slice_parts.py')),
       'wa_inputs_manifest_sha256': sha(WA_MANI), 'national_key_sha256': sha(NKEY)}

# ── Washington from the fourth version's inputs ──
wa_files = json.load(open(WA_MANI, encoding='utf-8'))['files']
need(not any(f.startswith('county/') for f in wa_files), "the fourth version's inputs manifest holds a county file")
a = build(OLD, WA_IN, WA_MANI, 'wa-061', 'WA')
b = build(NEW, WA_IN, WA_MANI, 'wa-070', 'WA')
ma, mb, ms = manifest(a), manifest(b), manifest(WA_SEALED)
d_ab, n_a, n_b = differing(a, b)
d_sb, n_s, _ = differing(WA_SEALED, b)
d_sa, _, _ = differing(WA_SEALED, a)
md_ab, md_sb, md_sa = manifest_diff(ma, mb), manifest_diff(ms, mb), manifest_diff(ms, ma)
tb = [t['id'] for t in mb['totals']]
res['washington_fourth_version_inputs'] = {
    'sealed_seal': seal(WA_SEALED), 'sealed_builder_version': ms['builder']['builder_version'], 'seal_0_6_1': seal(a), 'seal_0_7_0': seal(b),
    'files_in_bundle': {'sealed': n_s, '0.6.1': n_a, '0.7.0': n_b},
    'files_differing_0_6_1_vs_0_7_0': d_ab, 'manifest_fields_differing_0_6_1_vs_0_7_0': md_ab,
    'files_differing_sealed_vs_0_7_0': d_sb, 'manifest_fields_differing_sealed_vs_0_7_0': md_sb,
    'files_differing_sealed_vs_0_6_1': d_sa, 'manifest_fields_differing_sealed_vs_0_6_1': md_sa,
    'county_layer_in_0_7_0_manifest': 'county_layer' in mb, 'last_total_0_7_0': tb[-1], 'totals_0_7_0': len(tb),
    'supersedes_0_7_0': mb.get('supersedes'), 'title_0_7_0': mb['bundle']}
need(n_s == n_a == n_b, 'Washington: the three bundles hold different numbers of files')
need(d_ab == SEAL_FILES, f'Washington: 0.7.0 differs from 0.6.1 in more than the seal files: {d_ab}')
need(md_ab == BUILDER_FIELDS + ['/state_profile/sha256'], f'Washington: the 0.7.0 manifest differs from 0.6.1 beyond the builder and profile fingerprints: {md_ab}')
need(d_sb == SEAL_FILES, f'Washington: 0.7.0 differs from the sealed fourth version in more than the seal files: {d_sb}')
need(md_sb == BUILDER_FIELDS + ['/state_profile/sha256'], f'Washington: the 0.7.0 manifest differs from the sealed one beyond the builder and profile fingerprints: {md_sb}')
need(d_sa == SEAL_FILES and md_sa == BUILDER_FIELDS, f'Washington: 0.6.1 does not rebuild the sealed fourth version: {d_sa} {md_sa}')
need('county_layer' not in mb and tb[-1] == 'T30', 'Washington: the no-county build carries a county layer or a total after T30')
need(mb.get('supersedes') == ms.get('supersedes'), 'Washington: the no-county build names another superseded edition')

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
         'seal_0_7_0': seal(new), 'files_in_bundle': n_sealed, 'files_differing': d, 'manifest_fields_differing': manifest_diff(ms_, mn),
         'county_layer_in_0_7_0_manifest': 'county_layer' in mn, 'year_pairs_the_rule_would_read': rule_year_keys(ms_['totals']),
         'total_fields_named_year_not_read_by_the_rule': other_year_fields(ms_['totals'])}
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
    need(r['files_differing'] == SEAL_FILES, f'{st}: 0.7.0 differs from the sealed slice in more than the seal files: {r["files_differing"]}')
    need(r['manifest_fields_differing'] == BUILDER_FIELDS, f'{st}: the manifest differs beyond the builder fields: {r["manifest_fields_differing"]}')
    need(not r['county_layer_in_0_7_0_manifest'], f'{st}: a county layer appears')
    need(not r['year_pairs_the_rule_would_read'], f'{st}: a sealed total has a pair the _year rule would print differently')

# ── the _year rule: no sealed total has a pair it would print differently ──
wa_year = rule_year_keys(ms['totals'])
res['year_rule'] = {'rule': "0.7.0 prints a pair whose key ends in _year, inside one of the dicts a total's report line prints, as a year (no thousands comma)",
                    'dicts_read': list(TLINE_DICTS),
                    'pairs_the_rule_would_read_in_sealed_washington_v4': wa_year,
                    'sealed_bundles_scanned': 1 + len([r for r in slices.values() if 'error' not in r]),
                    'sealed_bundles_with_such_a_pair': sorted(st for st, r in slices.items() if r.get('year_pairs_the_rule_would_read')) + (['wa'] if wa_year else []),
                    'total_fields_named_year_not_read_by_the_rule': sorted({k for r in slices.values() for k in r.get('total_fields_named_year_not_read_by_the_rule', [])}
                                                                         | set(other_year_fields(ms['totals'])))}
need(not wa_year, 'the sealed Washington fourth version has a pair the _year rule would print differently')

res['statements_checked'] = 8 + 5 * len(slices) + 1
res['result'] = 'every statement holds' if not problems else problems
json.dump(res, open(OUT, 'w', encoding='utf-8'), indent=1)
print(json.dumps({'washington': {k: v for k, v in res['washington_fourth_version_inputs'].items() if 'differing' in k or k.startswith('seal')},
                  'slices_rebuilt': len(slices), 'slices_as_sealed': sum(1 for r in slices.values() if r.get('files_differing') == SEAL_FILES
                                                                         and r.get('manifest_fields_differing') == BUILDER_FIELDS),
                  'result': res['result']}, indent=1))
sys.exit(1 if problems else 0)
