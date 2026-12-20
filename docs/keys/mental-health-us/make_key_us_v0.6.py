#!/usr/bin/env python3
"""Writes US_MENTAL_HEALTH_FEDERAL_SLICE_KEY v0.6 from key v0.5 and the sealed v4 slices and roll-up. No number is typed by hand:
every number is read from the v4 slice's own sealed totals and synopsis.

v0.6 corrects one line. In the v4 synopses the money line about the general hospitals with psychiatric unit beds read
"The <U> general hospitals with psychiatric units filed <R> reports", with U the unit-hospital roster (N35[2]). Where fewer hospitals
filed than are on the roster (AL, AR, CA, DC, GA, ME, MS, NY, PA, TN), that line reads as if every hospital filed. Where every
hospital filed and some filed more than one report (IA, KS, OK, TX), the v4 line was true; the corrected form is used everywhere. The sealed totals were right; the sentence used the wrong one of them. Found by Codex's review of atlas
PR 160 (comment 4992415617, 2026-12-20 10:02 UTC) and confirmed on the published v4 slices.

The corrected line reads "<H> of the <U> general hospital(s) with psychiatric units filed <R> fiscal year 2024 cost report(s) between
them" (no "between them" when H is 1), H = N35[1] (hospitals with a report), U = N35[2], R = N35[0]. Nothing else moves: every data file, total and report 01 to 04
stays as sealed in v3 and v4, and every other synopsis line stays as v4 wrote it. v0.5 is kept beside this file, unchanged.
Usage: python3 -I make_key_us_v0.6.py <key_v0.5.json> <v4 slices parent (holds every <st>-...-v4 and us-...-v4)> <out.json>
"""
import hashlib, json, os, re, sys
K = json.load(open(sys.argv[1])); V4 = sys.argv[2]
assert K['version'] == '0.5'
sha = lambda s: hashlib.sha256(s.encode('utf-8')).hexdigest()
fsha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
n = lambda v: f'{v:,}' if isinstance(v, int) else str(v)
TOK = re.compile(r'\[(Q|R|L|F|D|G|C):([^\]]+)\]')
OLD_LINE = re.compile(r'^- The [\d,]+ general hospitals? with psychiatric units filed ', re.M)


def unit_money_lines(text, gap_id):
    """Fact lines under '## 4. Money' that cite the slice's unit-money gap (the line this key corrects)."""
    out, on = [], False
    for i, l in enumerate(text.splitlines()):
        if l.startswith('## '):
            on = (l == '## 4. Money')
            continue
        if on and l.startswith('- ') and any(m.group(1) == 'G' and gap_id.startswith(m.group(2)) for m in TOK.finditer(l)):
            out.append(i)
    return out


def without_lines(text, idx):
    ls = text.splitlines()
    return '\n'.join(l for i, l in enumerate(ls) if i not in set(idx))


K['version'] = '0.6'
K['written'] = '2026-12-20'
K['written_before'] = 'builder 0.5.2 (the corrected unit-hospital money line in every slice synopsis) and the rebuild of every slice and the roll-up under it as -v5'
K['basis'] = list(K['basis']) + [
    "Codex's review of atlas PR 160 (comment 4992415617, 2026-12-20 10:02 UTC): the v4 money line about unit hospitals used the roster (N35[2]) as the number of "
    'hospitals that filed. Confirmed on the published v4 slices: 10 slices read wrong (AL, AR, CA, DC, GA, ME, MS, NY, PA, TN). A published misstatement is '
    'corrected by a new version, key first (rules of this lane: one change per version; the key is written and pushed before the builder changes).']
K['recount'] = dict(K['recount'], key_writer_v0_6='make_key_us_v0.6.py',
                    note_v0_6='no recount: v0.6 changes no count; the corrected line restates N35 of the sealed v4 slice')
T = K['template']
T['builder'] = 'build_mh_federal_slice.py 0.5.2 (written after this key)'
T['bundle_name_rule'] = '<jurisdiction, lower case>-mental-health-federal-cms-2026q3-v5'
T['synopsis']['unit_money_rule'] = (
    "when the slice has general hospitals with psychiatric unit beds (N03[0] > 0), the '## 4. Money' line that cites the unit-money gap reads "
    "'<N35[1]> of the <N35[2]> general hospital(s) with psychiatric units filed <N35[0]> fiscal year 2024 cost report(s)', with ' between them' when N35[1] > 1, followed by the "
    "whole-hospital limit; it never states the roster N35[2] as the number of hospitals that filed")
T['synopsis']['unit_money_old_form_regex'] = OLD_LINE.pattern

wrong = []
for st, E in sorted(K['per_jurisdiction'].items()):
    v4name = E['bundle_name']
    assert v4name.endswith('-v4'), st
    b = os.path.join(V4, v4name, 'bundle')
    man = json.load(open(os.path.join(b, 'manifest.json')))
    tv = {t['id']: t['value'] for t in man['totals']}
    N03, N35 = tv['N03'], tv['N35']
    gaps = json.load(open(os.path.join(b, 'data', 'gaps.json')))
    um = [g['gap_id'] for g in gaps if g['required_item'].startswith('Amounts in the ') and "general hospitals' cost reports" in g['required_item']]
    assert len(um) == 1, st
    syn = open(os.path.join(b, 'report', '00-synopsis.md'), encoding='utf-8').read()
    idx = unit_money_lines(syn, um[0])
    assert len(idx) == 1, (st, idx)
    old = syn.splitlines()[idx[0]]
    SM = E['synopsis']['section_must']['## 4. Money']
    if N03[0]:
        assert OLD_LINE.search(old) and [n(N35[0]), 'whole hospital'] in SM, st
        if N35[1] != N35[2]:   # fewer hospitals filed than the roster holds: the v4 line read as if all had filed
            wrong.append(st)
        SM[SM.index([n(N35[0]), 'whole hospital'])] = [f'{n(N35[1])} of the {n(N35[2])}', f'{n(N35[0])} fiscal year 2024 cost report'] + (['between them'] if N35[1] > 1 else []) + ['whole hospital']
    E['synopsis']['unit_money_gap'] = um[0]
    E['synopsis']['unit_money_line_must'] = bool(N03[0])
    E['synopsis_from_v4'] = {
        'bundle': v4name, 'seal': fsha(os.path.join(b, 'SHA256SUMS')),
        'synopsis_sha256': fsha(os.path.join(b, 'report', '00-synopsis.md')),
        'without_unit_money_line_sha256': sha(without_lines(syn, idx)),
        'rule': ('the v5 synopsis, with its one unit-money line removed, equals the v4 synopsis with its one removed; with no unit hospitals '
                 '(N03[0] = 0) the two synopses are byte-identical')}
    E['bundle_name'] = f'{st.lower()}-mental-health-federal-cms-2026q3-v5'
assert wrong == ['AL', 'AR', 'CA', 'DC', 'GA', 'ME', 'MS', 'NY', 'PA', 'TN'], wrong

RU = K['rollup']
rb = os.path.join(V4, RU['bundle_name'], 'bundle')
assert RU['bundle_name'].endswith('-v4') and os.path.isdir(rb)
rsyn = open(os.path.join(rb, 'report', '00-synopsis.md'), encoding='utf-8').read()
assert not OLD_LINE.search(rsyn)
RU['synopsis_from_v4'] = {'bundle': RU['bundle_name'], 'seal': fsha(os.path.join(rb, 'SHA256SUMS')),
                          'synopsis_sha256': fsha(os.path.join(rb, 'report', '00-synopsis.md')),
                          'rule': 'the roll-up synopsis has no unit-money line of the old form and is byte-identical to v4\'s'}
RU['bundle_name'] = 'us-mental-health-federal-cms-2026q3-v5'
RU['pins_rule_v0.6'] = 'the v5 roll-up pins the v5 slices (per_jurisdiction.bundle_name) by their seals; nothing else in the roll-up moves except the supersedes line'

K['traps']['X41'] = ("the unit-hospital money line: in a slice with unit hospitals, exactly one '## 4. Money' line cites the unit-money gap, it holds "
                     "'<N35[1]> of the <N35[2]>' and '<N35[0]> fiscal year 2024 cost report' at number boundaries (and 'between them' when N35[1] > 1), and no synopsis line matches "
                     'template.synopsis.unit_money_old_form_regex')
K['traps']['X42'] = ('nothing else in the synopsis moved (synopsis_from_v4): the v5 synopsis without its unit-money line equals the v4 synopsis without its '
                     'unit-money line; slices without unit hospitals and the roll-up keep the v4 synopsis byte for byte')
K['changes_from_v0.5'] = [{'what': 'the unit-hospital money line of every slice synopsis restated as H of the U hospitals filed R reports (X41, X42); bundle names -v5',
                           'why': "Codex's finding on atlas PR 160, confirmed on 10 published v4 slices; the sealed totals were right, the sentence used the roster"}]
json.dump(K, open(sys.argv[3], 'w'), indent=1, ensure_ascii=False)
print('written v0.6', len(K['per_jurisdiction']), RU['bundle_name'], 'wrong in v4:', wrong)
for st in ('AL', 'CA', 'HI', 'WA'):
    print(st, K['per_jurisdiction'][st]['synopsis']['section_must']['## 4. Money'])
