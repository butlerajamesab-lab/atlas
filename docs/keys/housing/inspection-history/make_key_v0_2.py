#!/usr/bin/env python3
"""Write US_HOUSING_INSPECTION_HISTORY_KEY_v0.2.json, national key v0.12 and Washington key v0.10 from the second recount and the keys before them.
Usage: python3 -I make_key_v0_2.py <seals-before-v0_12.txt>. No number is read from a bundle; the seal list only names the editions that are superseded."""
import copy, hashlib, json, os, sys
H = os.path.dirname(os.path.abspath(__file__)); J = lambda p: json.load(open(os.path.join(H, p), encoding='utf-8')); sha = lambda p: hashlib.sha256(open(os.path.join(H, p), 'rb').read()).hexdigest()
def put(p, o):
    with open(os.path.join(H, p), 'w', encoding='utf-8') as f: json.dump(o, f, indent=1, ensure_ascii=False); f.write('\n')
R, V1, R1 = J('recount_v2_output.json'), J('US_HOUSING_INSPECTION_HISTORY_KEY_v0.1.json'), J('recount_v1_output.json')
S = R['by_state']; SUM = lambda f, xs=S: sum(f(S[x]) for x in xs)
SEAL = {l.split()[0]: l.split()[1:] for l in open(sys.argv[1])}
OUTSIDE = ['GU', 'MP', 'VI']; MEM = [s for s in S if s not in OUTSIDE]; assert len(MEM) == 52 and set(SEAL) == {s.lower() for s in MEM} | {'us'}
K = copy.deepcopy(V1); K.pop('expected'); K.pop('checks')
K.update(key_version='0.2', status='Second version, written and committed before any builder code. Alexander chose "Build it for every state" on 2026-12-23 07:00 UTC.')
K['rules']['R3b_state'] = "A property is placed by the Excel edition's state code; one only the PDF lists, by the PDF's own state heading (756 of 761 agree with the April or Section 8 file, 5 are in neither)."
K['rules']['R4b_successive'] = 'Two scores are successive only when no inspection without a score is listed between them. Where one is, the pair is "not known" and in no count.'
K['rules']['R4c_latest'] = 'The latest score is the newest inspection with a score and a date. Properties whose newest listed inspection has no score are counted apart.'
K['rules']['R11_edition'] = "The April 8, 2026 counts (T07 to T13) and their findings stand unchanged and dated; the December file's counts are T101 to T106. The two are never added."
K['restated_from_v0_1'] = [{'what': 'two latest scores under 60', 'v0_1': 190, 'v0_2': 189, 'why': "one property in the District of Columbia (800054049) has 0 in November 2024 and 42c* in 2019 with an April 2024 inspection between them that carries no score, so whether the two are successive is not known; on the Section 8 file 157 becomes 156"}]
K['totals_defined'] = {'T101': 'properties on either December edition; both and equal, Excel only, PDF only, editions differ, on the Section 8 file, inspections counted, entries without score or date',
 'T102': '[settled properties (not in editions_differ), with two or more scores, with three]', 'T103': 'two latest scores both under 60: count, on the Section 8 file, property IDs, letters, year of the latest, not known',
 'T104': 'latest score under 60; 30 or less; those on the Section 8 file; property IDs at 30 or less; newest listed inspection has no score', 'T105': 'letter c at least once, twice or more; asterisk; no letter on any score',
 'T106': 'against the April file: its properties, not listed in December, newer inspection listed, 60 or more then and under 60 now, the reverse, same date with another score, and each April property at 30 or less with its December latest'}
K['findings_defined'] = {'export.housing.two_successive_scores_under_60': 'T103 value', 'export.housing.latest_december_score_30_or_less': 'T104 at_or_below_30', 'export.housing.life_threatening_letter_on_two_or_more_inspections': 'T105 letter_c_twice_or_more',
 'rule': 'none where the count is 0 (the total then says a counted 0). Records: the property\'s December row or rows, and for the first two its Section 8 contract rows. A finding resting on one record is admin only, and no public sentence prints it.'}
K['must_appear'] = ["HUD's published score", 'December 1, 2026', 'whether HUD referred any of them is not in the file', 'may be referred', 'a score with no letter does not say whether hazards were found', 'which dates are old: each score carries its date']
K['must_not_appear'] += ['improved, worsened, declining, trend, average', 'the April count and the December count added together', '190 as the national count']
K['gaps'].append('Properties the two December editions print differently: 8, shown with both')
K['by_state'] = S
nat = {'T101': {k: SUM(lambda v: v['T101'][k]) for k in ('properties', 'in_both_and_equal', 'excel_only', 'pdf_only', 'on_section_8_file', 'inspections_counted', 'entries_without_score_or_date')}, 'T102': [SUM(lambda v, i=i: v['T102'][i]) for i in range(3)],
       'T103': [SUM(lambda v: v['T103'][k]) for k in ('value', 'on_section_8_file')], 'T104': [SUM(lambda v: v['T104'][k]) for k in ('under_60', 'at_or_below_30', 'at_or_below_30_on_section_8_file')],
       'T105': [SUM(lambda v: v['T105'][k]) for k in ('letter_c_at_least_once', 'letter_c_twice_or_more', 'asterisk_at_least_once', 'no_letter_on_any')]}
nat['T101']['editions_differ'] = SUM(lambda v: len(v['T101']['editions_differ'])); K['national'] = nat
a = R1['settled_by_state']
assert sum(x['properties'] for x in a.values()) == nat['T102'][0] and sum(x['latest_two_under_60'] for x in a.values()) == nat['T103'][0] + 1 and sum(x['any_letter_c'] for x in a.values()) == nat['T105'][0]
K['checks'] = {'recounts': 'two, written apart: recount_v1.py (xlrd, layout text) and recount_v2.py (calamine, raw text with the state headings). Every state agrees on every count both give, but for the five properties v1 left without a state and the pair R4b holds back.',
               'recount_v2': {'script_sha256': sha('recount_v2.py'), 'output_sha256': sha('recount_v2_output.json')}}
put('US_HOUSING_INSPECTION_HISTORY_KEY_v0.2.json', K); KS = sha('US_HOUSING_INSPECTION_HISTORY_KEY_v0.2.json'); REF = {'key_id': K['key_id'], 'key_version': '0.2', 'file': 'docs/keys/housing/inspection-history/US_HOUSING_INSPECTION_HISTORY_KEY_v0.2.json', 'sha256': KS}
fnd = lambda v: {k: n for k, n in (('export.housing.two_successive_scores_under_60', v['T103']['value']), ('export.housing.latest_december_score_30_or_less', v['T104']['at_or_below_30']), ('export.housing.life_threatening_letter_on_two_or_more_inspections', v['T105']['letter_c_twice_or_more'])) if n}
def edition(st):
    f, seal = SEAL[st]; n = int(f.rsplit('-v', 1)[1]); return f'{f.rsplit("-v", 1)[0]}-v{n + 1}', f'{f} (seal {seal})'
# national key
B = J('../national/US_HOUSING_FEDERAL_SLICE_KEY_v0.11.json'); N = copy.deepcopy(B)
for s in MEM:
    if s == 'WA': continue
    j = N['per_jurisdiction'][s]; assert j['folder'] == SEAL[s.lower()][0], s
    j['folder'], j['supersedes'] = edition(s.lower()); j['inspection_history_v0_12'] = {'totals': S[s], 'findings': fnd(S[s])}
N['inspection_history_v0_12'] = {'key': REF, 'outside_members': {x: S[x] for x in OUTSIDE}}
RB = N['rollup']; RB['folder'], RB['supersedes'] = edition('us'); assert SEAL['us'][0] == B['rollup']['folder']
RB['pins'] = 'seal of the 51 slices built from this key and wa-housing-2026-12-v8'
g = lambda f: {'value': [sum(f(S[s])[i] for s in MEM) for i in range(len(f(S[MEM[0]])))], 'by_member': {s: f(S[s]) for s in MEM}, 'outside_members': {x: f(S[x]) for x in OUTSIDE}}
RB['inspection_history_v0_12'] = {'U16': g(lambda v: [v['T101']['properties'], *v['T102']]), 'U17': g(lambda v: [v['T103']['value'], v['T103']['on_section_8_file']]), 'U18': g(lambda v: [v['T104'][k] for k in ('under_60', 'at_or_below_30', 'at_or_below_30_on_section_8_file')]),
    'U19': g(lambda v: [v['T105'][k] for k in ('letter_c_at_least_once', 'letter_c_twice_or_more', 'asterisk_at_least_once', 'no_letter_on_any')]), 'carried': 'U01 to U15 equal the seventh roll-up, whole', 'order': 'members in alphabetical order, never by count'}
N.update(key_version='0.12', written='2026-12-23', status='Twelfth version of the national housing key: HUD\'s last three inspections per property (file of December 1, 2026) in all 51 slices, and the eighth roll-up. Written and committed before any builder code or build for them. Every other line of v0.11 is carried unchanged.')
N['restated_from_v0_11'] = [{'id': 'ALL_FOLDERS', 'why': 'each slice gains one version; everything outside the inspection history layer must equal the version it supersedes'}]
assert all(N[k] == B[k] for k in B if k not in ('per_jurisdiction', 'key_version', 'written', 'status', 'rollup')) and all(RB[k] == B['rollup'][k] for k in B['rollup'] if k not in ('folder', 'supersedes', 'pins'))
assert all(N['per_jurisdiction'][s][k] == v for s, b in B['per_jurisdiction'].items() for k, v in b.items() if k not in ('folder', 'supersedes'))
put('../national/US_HOUSING_FEDERAL_SLICE_KEY_v0.12.json', N)
# Washington key
B = J('../WA_HOUSING_BUNDLE_KEY_v0.9.json'); W = copy.deepcopy(B); f, sp = edition('wa')
W['inspection_history_v0_10'] = {'key': REF, 'totals': S['WA'], 'findings': fnd(S['WA'])}; W['edition_v0_10'] = {'folder': f, 'supersedes': sp}
W.update(key_version='0.10', written='2026-12-23', status="Tenth version of the Washington key: HUD's last three inspections per property (file of December 1, 2026). Written and committed before the eighth edition is built. Every line of v0.9 is carried unchanged, apart from the edition name.")
assert all(W[k] == B[k] for k in B if k not in ('key_version', 'written', 'status')); put('../WA_HOUSING_BUNDLE_KEY_v0.10.json', W)
print(nat); print({u: RB['inspection_history_v0_12'][u]['value'] for u in ('U16', 'U17', 'U18', 'U19')}, RB['folder'], f); print(sorted({N['per_jurisdiction'][s]['folder'][-2:] for s in MEM if s != 'WA'}))
