#!/usr/bin/env python3
"""Proof for housing builder 0.6.1 (code review of atlas PR 181): a check that was not run is never written as 0.

Builds Washington from its real, pinned inputs eight times and compares the results:

  both inputs      builder 0.6.0  -> must reproduce the sealed fourth Washington version (seal given on the command line)
  both inputs      builder 0.6.1  -> every data file and report byte for byte as 0.6.0 wrote it; only the builder's own
                                     version and fingerprint in manifest.json differ (and so the seal)
  courts only      0.6.0 / 0.6.1  -> 0.6.0 writes the two exclusion kinds into T30 as 0 and excluded_name_hits into T29 as 0;
                                     0.6.1 leaves them out, says the extract was not read, and lists it as a gap
  exclusions only  0.6.0 / 0.6.1  -> 0.6.0 writes the court kind into T30 as 0; 0.6.1 leaves it out and lists the court
                                     file as a gap
  neither input    0.6.0 / 0.6.1  -> the same files byte for byte, apart from the builder's version and fingerprint

"Courts only" and "exclusions only" are made by taking the other input (and the law files only that input uses) out of the
inputs manifest; no input file is changed and nothing is made up. The one-input bundles are test builds: they are never
placed, sealed for use or registered.

Usage: python3 -I prove_builder_061.py <builder_0.6.0.py> <builder_0.6.1.py> <inputs_dir> <manifest_inputs.json>
                                       <sealed_wa_v4_seal> <check_bundle.py> <blocked_names.txt> <work_dir> <out.json>
The builders must sit beside bundle_core.py, slice_parts.py and housing_state_wa.py. The blocked-names list is the
Washington screen list (scratch only, never committed). Exit code 0 only if every statement below holds.
"""
import hashlib, json, os, re, shutil, subprocess, sys

B060, B061, IN, MANI, SEALED, CHECK, BLOCKED, WORK, OUT = sys.argv[1:10]
SAM_ONLY_FILES = ['SAM_Exclusions_Public_Extract_V2_26354.ZIP', 'law/ecfr_2cfr180_2026-12-01.xml', 'law/ecfr_2cfr2424_2026-12-01.xml']
FJC_ONLY_FILES = ['fjc_idb_civil_nos443.tsv', 'civil_codebook_1988_forward_10252023.pdf', 'filter_idb_nos_v2.py', 'law/govinfo_usc42_3613.htm',
                  'law/govinfo_usc42_3614.htm']
EX_KINDS = ['with_award_recipient_uei_on_exclusion_list', 'with_owner_or_agent_name_equal_excluded_firm_shared_detail']
CT_KINDS = ['with_owner_or_agent_name_equal_court_defendant_shared_detail']
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
problems = []


def need(ok, what):
    if not ok:
        problems.append(what)
    return bool(ok)


def manifest_without(name, drop):
    m = json.load(open(MANI, encoding='utf-8'))
    for f in drop:
        del m['files'][f]
    d = os.path.join(WORK, 'm-' + name)
    os.makedirs(d, exist_ok=True)
    json.dump(m, open(os.path.join(d, 'manifest-inputs.json'), 'w', encoding='utf-8'), indent=1)
    return os.path.join(d, 'manifest-inputs.json')


def build(builder, mani, name):
    out = os.path.join(WORK, name, 'bundle')
    shutil.rmtree(os.path.join(WORK, name), ignore_errors=True)
    r = subprocess.run([sys.executable, '-I', builder, IN, mani, out, '--state', 'WA'], capture_output=True, text=True, cwd=WORK)
    if r.returncode:
        raise SystemExit(f'build {name} failed: {r.stderr[-800:]}')
    return out


def files(d):
    return {os.path.relpath(os.path.join(r, f), d): sha(os.path.join(r, f)) for r, _, fs in os.walk(d) for f in fs}


def totals(d):
    return {t['id']: t for t in json.load(open(os.path.join(d, 'manifest.json'), encoding='utf-8'))['totals']}


def gaps(d):
    g = json.load(open(os.path.join(d, 'data', 'gaps.json'), encoding='utf-8'))
    return g['gaps'] if isinstance(g, dict) else g


def seal(d):
    return sha(os.path.join(d, 'SHA256SUMS'))


def manifest_diff(a, b, p=''):
    if isinstance(a, dict) and isinstance(b, dict):
        return [x for k in sorted(set(a) | set(b)) for x in (manifest_diff(a[k], b[k], p + '/' + k) if k in a and k in b else [p + '/' + k])]
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return [x for i, (u, v) in enumerate(zip(a, b)) for x in manifest_diff(u, v, f'{p}[{i}]')]
    return [] if a == b else [p]


def check(bundle, mani_dir):
    r = subprocess.run([sys.executable, '-I', CHECK, bundle, '--docs', IN, '--docs', os.path.join(IN, 'law'), '--docs', mani_dir, '--blocked', BLOCKED, '--json'],
                       capture_output=True, text=True)
    d = json.loads(r.stdout)
    return {'status': d['status'], 'passed': sum(1 for v in d['checks'].values() if v['pass']), 'of': len(d['checks']), 'flags_raised': d['flags_raised']}


os.makedirs(WORK, exist_ok=True)
res = {'what': 'Housing builder 0.6.1 against 0.6.0 on the real Washington inputs: both inputs, federal courts only, federal exclusions only',
       'why': 'Code review of atlas PR 181: with one of the two inputs absent, 0.6.0 wrote the absent check into totals T30 and T29 as 0',
       'builder_0_6_0_sha256': sha(B060), 'builder_0_6_1_sha256': sha(B061), 'inputs_manifest_sha256': sha(MANI), 'check_bundle_sha256': sha(CHECK)}

# ── both inputs ──
a, b = build(B060, MANI, 'both-060'), build(B061, MANI, 'both-061')
fa, fb = files(a), files(b)
differing = sorted(k for k in set(fa) | set(fb) if fa.get(k) != fb.get(k))
md = manifest_diff(json.load(open(a + '/manifest.json')), json.load(open(b + '/manifest.json')))
res['both_inputs'] = {'seal_0_6_0': seal(a), 'sealed_wa_v4_seal': SEALED, 'seal_0_6_1': seal(b), 'files_in_bundle': len(fa), 'files_differing': differing,
                      'manifest_fields_differing': md}
need(seal(a) == SEALED, 'builder 0.6.0 does not reproduce the sealed Washington v4')
need(set(fa) == set(fb), 'the two builders write different file lists with both inputs')
need(differing == ['SHA256SUMS', 'export_meta.json', 'manifest.json'], f'with both inputs, more than the manifest and the seal files differ: {differing}')
need(md == ['/builder/builder_sha256', '/builder/builder_version'], f'with both inputs, the manifests differ beyond the builder fields: {md}')

# ── neither input: nothing about exclusions or courts is in the bundle, and 0.6.1 writes what 0.6.0 wrote ──
mani0 = manifest_without('neither', SAM_ONLY_FILES + FJC_ONLY_FILES)
a0, b0 = build(B060, mani0, 'neither-060'), build(B061, mani0, 'neither-061')
f0a, f0b = files(a0), files(b0)
d0 = sorted(k for k in set(f0a) | set(f0b) if f0a.get(k) != f0b.get(k))
md0 = manifest_diff(json.load(open(a0 + '/manifest.json')), json.load(open(b0 + '/manifest.json')))
res['neither_input'] = {'left_out_of_the_manifest': SAM_ONLY_FILES + FJC_ONLY_FILES, 'files_in_bundle': len(f0a), 'files_differing': d0,
                        'manifest_fields_differing': md0, 'totals_T25_to_T30_present': sorted(t for t in totals(b0) if t in ('T25', 'T26', 'T27', 'T28', 'T29', 'T30')),
                        'gaps_input_not_read': [g['required_item'] for g in gaps(b0) if g['gap_type'] == 'input_not_read']}
need(d0 == ['SHA256SUMS', 'export_meta.json', 'manifest.json'] and md0 == ['/builder/builder_sha256', '/builder/builder_version'],
     f'with neither input, 0.6.1 differs from 0.6.0 beyond the builder fields: {d0} {md0}')
need(not res['neither_input']['totals_T25_to_T30_present'] and not res['neither_input']['gaps_input_not_read'], 'with neither input, a total or gap of the new layer appears')

# ── one input ──
for name, drop, absent_kinds, kept_kinds, gap_word in (('courts-only', SAM_ONLY_FILES, EX_KINDS, CT_KINDS, "SAM.gov's exclusion extract is not among this bundle's inputs"),
                                                      ('exclusions-only', FJC_ONLY_FILES, CT_KINDS, EX_KINDS, "The federal court file")):
    mani = manifest_without(name, drop)
    old, new = build(B060, mani, name + '-060'), build(B061, mani, name + '-061')
    to, tn = totals(old), totals(new)
    g_new = [g for g in gaps(new) if g['gap_type'] == 'input_not_read']
    syn = open(os.path.join(new, 'report', '00-synopsis.md'), encoding='utf-8').read()
    r01 = open(os.path.join(new, 'report', '01-record.md'), encoding='utf-8').read()
    one = {'left_out_of_the_manifest': drop,
           'T30_value_0_6_0': to['T30']['value'], 'T30_value_0_6_1': tn['T30']['value'],
           'T29_excluded_name_hits_0_6_0': to.get('T29', {}).get('split', {}).get('excluded_name_hits', 'no T29'),
           'T29_excluded_name_hits_0_6_1': tn.get('T29', {}).get('split', {}).get('excluded_name_hits', 'no T29' if 'T29' not in tn else 'left out'),
           'T30_rule_end_0_6_1': tn['T30']['rule'][-120:],
           'gaps_input_not_read_0_6_0': [g['required_item'] for g in gaps(old) if g['gap_type'] == 'input_not_read'],
           'gaps_input_not_read_0_6_1': [g['required_item'] for g in g_new],
           'synopsis_headings_0_6_1': [h for h in re.findall(r'^## (.+)$', syn, re.M) if re.search(r'xclusion|court', h, re.I)],
           'report_01_headings_0_6_1': [h for h in re.findall(r'^## (.+)$', r01, re.M) if re.search(r'xclusion|court', h, re.I)],
           'not_read_sentences_in_synopsis_0_6_1': [l.strip() for l in syn.split('\n') if 'was not read for this bundle' in l],
           'check_bundle_0_6_1': check(new, os.path.dirname(mani))}
    res[name.replace('-', '_')] = one
    need(all(to['T30']['value'].get(k) == 0 for k in absent_kinds), f'{name}: 0.6.0 does not show the defect (the absent kinds as 0)')
    need(not any(k in tn['T30']['value'] for k in absent_kinds), f'{name}: 0.6.1 still lists a kind whose input was not read')
    need(all(k in tn['T30']['value'] and tn['T30']['value'][k] == to['T30']['value'][k] for k in kept_kinds + ['properties']),
         f'{name}: 0.6.1 changed a kind whose input was read')
    need('not checked, never 0' in tn['T30']['rule'], f'{name}: T30 does not say which input was not read')
    if name == 'courts-only':
        need(to['T29']['split']['excluded_name_hits'] == {'court_records': 0, 'names': 0}, 'courts-only: 0.6.0 does not show the T29 defect')
        need('excluded_name_hits' not in tn['T29']['split'], 'courts-only: 0.6.1 still carries excluded_name_hits')
        need({k: v for k, v in to['T29']['split'].items() if k != 'excluded_name_hits'} == tn['T29']['split'] and to['T29']['value'] == tn['T29']['value'],
             'courts-only: 0.6.1 changed another T29 field')
    need(len(g_new) == 1 and g_new[0]['required_item'].startswith(gap_word) and g_new[0]['blocks'] == ['T30'], f'{name}: the input not read is not one named gap')
    need(len(one['not_read_sentences_in_synopsis_0_6_1']) == 1 and '[G:' in one['not_read_sentences_in_synopsis_0_6_1'][0], f'{name}: the synopsis has no cited not-read line')
    need(len(one['synopsis_headings_0_6_1']) == 1 and len(one['report_01_headings_0_6_1']) == 1
         and not any(re.search('xclusion' if name == 'courts-only' else 'court', h, re.I) for h in one['synopsis_headings_0_6_1'] + one['report_01_headings_0_6_1']),
         f'{name}: a heading names the input that was not read')
    need(one['check_bundle_0_6_1']['status'] == 'complete' and one['check_bundle_0_6_1']['passed'] == one['check_bundle_0_6_1']['of'] == 12
         and 'input_not_read' in one['check_bundle_0_6_1']['flags_raised'], f'{name}: the 0.6.1 bundle does not pass the 12 shared checks with the flag raised')
    # every total other than T29 and T30 is what 0.6.0 wrote
    need(all(json.dumps(to[k], sort_keys=True) == json.dumps(tn[k], sort_keys=True) for k in to if k not in ('T29', 'T30')) and set(to) == set(tn),
         f'{name}: 0.6.1 changed a total other than T29 and T30')

res['result'] = 'every statement holds' if not problems else problems
json.dump(res, open(OUT, 'w', encoding='utf-8'), indent=1)
print(json.dumps({k: res[k] for k in ('both_inputs', 'neither_input', 'result')}, indent=1))
sys.exit(1 if problems else 0)
