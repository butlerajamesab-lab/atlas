#!/usr/bin/env python3
"""Replay a sealed housing edition with the exact builder and state profile its manifest names.

Usage: python3 -I replay_housing_edition.py <sealed bundle dir> <inputs_dir> <manifest_inputs.json> <out_dir>

Why (code review on atlas PR 161): the live builder loads housing_state_<st>.py from its own folder, so an archived
builder run from this folder picks up the live profile, not the one its edition was built with. This script stages the
matching pair in a fresh folder instead. It reads the sealed manifest (builder_sha256, core_sha256, state_profile and the
scope's state), finds in this tools folder the builder file and the profile file whose sha256 equal the ones named there,
and copies them under their working names (build_housing_bundle.py, housing_state_<st>.py) beside bundle_core.py (its
sha256 must equal core_sha256) and slice_parts.py. File bytes are never changed, so every fingerprint the manifest names
still holds. It then runs the staged builder and compares the new SHA256SUMS with the sealed one.

slice_parts.py is not fingerprinted in the manifest; the SHA256SUMS comparison at the end is what shows the replay matches.
The first Washington edition (builder 45b85376) recorded the input list's project-files path, so it replays to the same
seal only with the input list at project files housing-lane/wa-2026-12-v1/manifest-inputs.json.
"""
import glob, hashlib, json, os, shutil, subprocess, sys, tempfile

if len(sys.argv) != 5:
    sys.exit(__doc__)
SEALED, IN, MANI, OUT = sys.argv[1:5]
HERE = os.path.dirname(os.path.abspath(__file__))
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
m = json.load(open(os.path.join(SEALED, 'manifest.json'), encoding='utf-8'))
st = m['scope']['state']
want_b, want_c = m['builder']['builder_sha256'], m['builder']['core_sha256']
prof = m.get('state_profile') or {}


def find(pattern, want):
    hits = [p for p in sorted(glob.glob(os.path.join(HERE, pattern))) if sha(p) == want]
    if not hits:
        sys.exit(f'no file matching {pattern} in {HERE} has sha256 {want}')
    return hits[0]


builder = find('build_housing_bundle*.py', want_b)
core = os.path.join(HERE, 'bundle_core.py')
if sha(core) != want_c:
    sys.exit(f'bundle_core.py here has sha256 {sha(core)}, the edition names {want_c}')
stage = tempfile.mkdtemp(prefix='housing-replay-')
shutil.copy2(builder, os.path.join(stage, 'build_housing_bundle.py'))
shutil.copy2(core, os.path.join(stage, 'bundle_core.py'))
shutil.copy2(os.path.join(HERE, 'slice_parts.py'), os.path.join(stage, 'slice_parts.py'))
if prof.get('file'):
    shutil.copy2(find(f'housing_state_{st.lower()}*.py', prof['sha256']), os.path.join(stage, prof['file']))
print(f"builder {os.path.basename(builder)}, profile {prof.get('file') and os.path.basename(find(f'housing_state_{st.lower()}*.py', prof['sha256']))}, staged in {stage}")
subprocess.run([sys.executable, '-I', os.path.join(stage, 'build_housing_bundle.py'), IN, MANI, OUT, '--state', st], check=True,
               stdout=subprocess.DEVNULL)
same = open(os.path.join(OUT, 'SHA256SUMS'), 'rb').read() == open(os.path.join(SEALED, 'SHA256SUMS'), 'rb').read()
print('replay SHA256SUMS', 'IDENTICAL to the sealed edition' if same else 'DIFFERS from the sealed edition',
      f"(seal {sha(os.path.join(OUT, 'SHA256SUMS'))})")
shutil.rmtree(stage)
sys.exit(0 if same else 1)
