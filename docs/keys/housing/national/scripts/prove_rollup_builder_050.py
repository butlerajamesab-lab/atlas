#!/usr/bin/env python3
"""Proof that roll-up builder 0.5.0 changes nothing sealed before.

Usage: python3 -I prove_rollup_builder_050.py <builder.py> <rollup_inputs_dir> <manifest-inputs.json> <key_v0.7.json> <slice_dir_pattern>
                                              <wa_v5_bundle_dir> <sealed_rollup_v4_bundle_dir> <work_dir> <out.json>

Builds the fourth roll-up again with builder 0.5.0 from the same inputs, key v0.7, the same 51 third-version slices and Washington's
fifth version, and compares every file with the sealed fourth roll-up. Builder 0.5.0 writes the names totals, section and gaps only when
the key holds `rollup.sums_over_members_v0_8`; key v0.7 does not, so every data file and report must be the sealed bytes, and the manifest may
differ only in the builder's own fingerprint and version. Writes only under work_dir and the result file. Exit 0 only when every
statement holds.
"""
import hashlib, json, os, shutil, subprocess, sys
BUILDER, INPUTS, MANI, KEYP, PATTERN, WA5, SEALED, WORK, OUT = sys.argv[1:10]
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


def manifest_diff(a, b, p=''):
    if isinstance(a, dict) and isinstance(b, dict):
        return [x for k in sorted(set(a) | set(b)) for x in (manifest_diff(a[k], b[k], p + '/' + k) if k in a and k in b else [p + '/' + k])]
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return [x for i, (u, v) in enumerate(zip(a, b)) for x in manifest_diff(u, v, f'{p}[{i}]')]
    return [] if a == b else [p]


K = json.load(open(KEYP, encoding='utf-8'))
need('sums_over_members_v0_8' not in K['rollup'], 'the key given holds the v0.8 roll-up items; this proof needs key v0.7')
out = os.path.join(WORK, 'rebuilt', 'bundle')
shutil.rmtree(os.path.join(WORK, 'rebuilt'), ignore_errors=True)
os.makedirs(WORK, exist_ok=True)
r = subprocess.run([sys.executable, '-I', BUILDER, INPUTS, MANI, KEYP, PATTERN, WA5, out, '--answer-key', f"{K['key_id']} v{K['key_version']}"],
                   capture_output=True, text=True, cwd=WORK)
if r.returncode:
    raise SystemExit('the rebuild failed: ' + r.stderr[-1200:])
fa, fb = files(SEALED), files(out)
diff = sorted(k for k in set(fa) | set(fb) if fa.get(k) != fb.get(k))
ma, mb = (json.load(open(os.path.join(d, 'manifest.json'), encoding='utf-8')) for d in (SEALED, out))
md = manifest_diff(ma, mb)
need(set(fa) == set(fb), f'the two bundles hold different files: {sorted(set(fa) ^ set(fb))}')
need(set(diff) <= set(SEAL_FILES), f'files other than the seal files differ: {[x for x in diff if x not in SEAL_FILES]}')
need(set(md) <= set(BUILDER_FIELDS), f'manifest fields other than the builder fingerprint differ: {[x for x in md if x not in BUILDER_FIELDS]}')
need(mb['builder']['builder_version'] == '0.5.0', f"the rebuild names builder {mb['builder'].get('builder_version')}")
res = {'what': 'The fourth housing roll-up built again with roll-up builder 0.5.0 from key v0.7, the same inputs, the same 51 third-version slices and Washington v5',
       'why': 'builder 0.5.0 writes the names totals, synopsis section and gaps only when the key asks for them; with key v0.7 it must write what 0.4.0 wrote',
       'builder_sha256': sha(BUILDER), 'key': f"{K['key_id']} v{K['key_version']}", 'key_sha256': sha(KEYP),
       'sealed_seal': sha(os.path.join(SEALED, 'SHA256SUMS')), 'sealed_builder_version': ma['builder'].get('builder_version'),
       'rebuilt_seal': sha(os.path.join(out, 'SHA256SUMS')), 'rebuilt_builder_version': mb['builder'].get('builder_version'),
       'files_in_bundle': [len(fa), len(fb)], 'files_differing': diff, 'manifest_fields_differing': md,
       'statements_checked': ['same file names in both bundles', 'only SHA256SUMS, export_meta.json and manifest.json differ',
                              "the manifest differs only in the builder's fingerprint and version", 'the rebuild names builder 0.5.0'],
       'result': 'every statement holds' if not problems else problems}
open(OUT, 'w', encoding='utf-8').write(json.dumps(res, indent=1) + '\n')
shutil.rmtree(os.path.join(WORK, 'rebuilt'), ignore_errors=True)
print(json.dumps({k: res[k] for k in ('sealed_seal', 'rebuilt_seal', 'files_differing', 'manifest_fields_differing', 'result')}, indent=1))
sys.exit(0 if not problems else 1)
