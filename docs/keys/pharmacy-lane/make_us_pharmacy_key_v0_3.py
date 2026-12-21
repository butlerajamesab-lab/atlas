#!/usr/bin/env python3
"""Writes US_PHARMACY_STATE_BUNDLES_KEY_v0.3.json: v0.2 with the national roll-up's expectations added, written before the
roll-up builder exists, and the readable-view decisions recorded. Every v0.2 item is carried and the script stops if one differs.

The roll-up numbers come from the same independent recounts the key already rests on, never from a built bundle:
  us_pharmacy_national_recount_v1_output.json (per-state and per-code counts read from the raw CMS files), and
  dea_arcos_recount_v1_output.json (DEA's Report 02 state rows and total lines, read with pypdf).

Usage: python3 -I make_us_pharmacy_key_v0_3.py <key v0.2 json> <national recount output json> <DEA ARCOS recount output json> <out json>"""
import copy, hashlib, json, sys
from decimal import Decimal

V2 = json.load(open(sys.argv[1], encoding='utf-8'))
R = json.load(open(sys.argv[2], encoding='utf-8'))
A = json.load(open(sys.argv[3], encoding='utf-8'))
K = copy.deepcopy(V2)
K['key_version'] = '0.3'
K['written'] = '2026-12-21, before the roll-up builder and the state readable-view renderer were committed'
K['amends'] = {'key': 'US_PHARMACY_STATE_BUNDLES_KEY_v0.2.json', 'sha256': hashlib.sha256(open(sys.argv[1], 'rb').read()).hexdigest(),
               'what_changes': ['expected.rollup added (members, national sums from the recounts, codes without a bundle, DEA total lines)',
                                'definitions.rollup and definitions.readable_view added', 'decided: three lines added', 'traps: roll-up traps added'],
               'unchanged': 'every other item of v0.2, checked by this script'}
K['decided'] = V2['decided'] + [
    "Mine, his to change: the roll-up us-pharmacy-lane-2026-12-v1 carries no prescriber, citation or role row (each lives in its state bundle) and runs no finding; "
    "it pins every member seal, carries one summary record per member, one record per code without a bundle, and DEA's national lines.",
    "Mine, his to change: every state's readable view prints every inspector statement the bundle carries, in companion volumes when the words are long "
    "(California alone carries about 60 MB); CMS's <BR/> line marks print as line breaks in the view, and the records keep CMS's text exactly.",
    "Mine, his to change: a bundle with no admin item has one edition (public). WA keeps its two editions, as in v2.",
]
J = V2['definitions']['jurisdictions']
EXTRA = sorted(V2['expected']['extra_codes_prescribers'])
assert EXTRA == sorted(R['extra_codes']) and R['extra_codes'] == V2['expected']['extra_codes_prescribers']
D = lambda v: Decimal(v) if v not in ('', None) else Decimal(0)
ps = V2['expected']['per_state']

# members, from the key's own per-state expectations
mem_presc = sum(ps[s]['partd']['prescribers'] for s in J)
mem_op = [sum(ps[s]['open_payments']['general'][0] for s in J), sum(ps[s]['open_payments']['general'][1] for s in J),
          str(sum(D(ps[s]['open_payments']['general'][2]) for s in J))]
mem_roles = [sum(ps[s]['owner_roles'][0] for s in J), sum(ps[s]['owner_roles'][1] for s in J)]
mem_nh = {k: sum(ps[s]['nursing_homes'][k] for s in J) for k in ('citations', 'homes', 'name_screen_held', 'fsod_truncated_mark', 'fsod_text_present')}
mem_nh['g_to_l_citations'] = sum(ps[s]['nursing_homes']['g_to_l'][0] for s in J)
mem_nh['g_to_l_homes'] = sum(ps[s]['nursing_homes']['g_to_l'][1] for s in J)
mem_ho = {k: sum(ps[s]['hospitals'][k] for s in J) for k in ('citations', 'hospitals', 'survey_events', 'name_screen_held')}
med = [s for s in J if ps[s]['medicaid']]
mem_med = [sum(ps[s]['medicaid'][0] for s in med), str(sum(D(ps[s]['medicaid'][1]) for s in med))]
# codes without a bundle, from the national recount
ex_op = {c: R['open_payments'][c]['general'][:3] for c in EXTRA}
ex_roles = {c: R['owner_roles'][c][:2] for c in EXTRA}
ex_ho = V2['expected']['hospitals_outside_the_53']
assert mem_nh['citations'] == V2['expected']['fsod_join']['both']
# DEA ARCOS: members' sum, AS and VI, and DEA's own total line, per year and drug; the roll-up prints them side by side and adds nothing across drugs
arcos = {}
for y, Y in A['years'].items():
    for dc, X in Y['drugs'].items():
        st_ = X['states']
        m = sum(D(st_[s][4]) for s in J if s in st_)
        arcos.setdefault(y, {})[dc] = {'members_sum_total_grams': f'{m:.2f}', 'members_with_a_row': sum(1 for s in J if s in st_),
                                       'AS': st_['AS'][4] if 'AS' in st_ else None, 'VI': st_['VI'][4] if 'VI' in st_ else None,
                                       'dea_total_line': X['total_line'][4],
                                       'dea_total_line_minus_all_rows': str(D(X['total_line'][4]) - m - D(st_.get('AS', ['', '', '', '', ''])[4]) - D(st_.get('VI', ['', '', '', '', ''])[4]))}
        assert set(st_) <= set(J) | {'AS', 'VI'}, set(st_) - set(J)
K['definitions']['rollup'] = {
    'name': 'us-pharmacy-lane-2026-12-v1',
    'members': {s: ('wa-pharmacy-lane-2026-12-v3' if s == 'WA' else f'{s.lower()}-pharmacy-lane-2026-12-v1') for s in J},
    'pin_rule': "a member's seal is the sha256 of its SHA256SUMS; its manifest.json must match its own SHA256SUMS line before a total is read from it",
    'streams': {'rollup_member': 'one record per member: its seal, folder and manifest totals as the member states them',
                'rollup_code_without_a_bundle': 'one record per Part D state code with no bundle (AA AE AP AS FM MP VI XX ZZ): prescribers, general payment records, prescribers with one, dollars, owner roles, prescribers with one, from the national release files',
                'rollup_hospitals_outside_the_53': 'one record per hospital state code with no bundle (MP, VI): citations, hospitals, survey events, from the national release file',
                'rollup_dea_national_line': "one record per year and drug: DEA's total line, the members' sum, and the AS and VI rows, side by side"},
    'not_summed': ['paying companies (one company pays in many states)', 'facilities with a prescriber owner role (one facility can hold roles of prescribers from several states)',
                   'grams across drugs'],
}
K['definitions']['readable_view'] = {
    'renderer': 'scripts/lanes/pharmacy-national-2026-12/render_us_pharmacy_readable.py',
    'front': 'cover, sealed synopsis without codes, how to read, reports 01-04, Appendix C owner roles, Appendix D DEA ARCOS by 3-digit ZIP',
    'words': 'Appendix A CMS statement text, Appendix A2 (WA) DSHS copies, Appendix B hospital statements, in companion volumes of about 6,000,000 characters each, CCN order',
    'editions': 'public for every bundle; admin also for WA (OCR passages of the DSHS copies)'}
K['expected']['rollup'] = {
    'members': len(J),
    'prescribers': {'members_sum': mem_presc, 'codes_without_a_bundle': sum(R['extra_codes'].values()), 'national': mem_presc + sum(R['extra_codes'].values())},
    'open_payments_general': {'members_sum': mem_op, 'codes_without_a_bundle': ex_op,
                              'national': [mem_op[0] + sum(v[0] for v in ex_op.values()), mem_op[1] + sum(v[1] for v in ex_op.values()),
                                           str(D(mem_op[2]) + sum(D(v[2]) for v in ex_op.values()))],
                              'unit': '[records, prescribers with a record, US dollars]'},
    'owner_roles': {'members_sum': mem_roles, 'codes_without_a_bundle': ex_roles,
                    'national': [mem_roles[0] + sum(v[0] for v in ex_roles.values()), mem_roles[1] + sum(v[1] for v in ex_roles.values())],
                    'unit': '[roles, prescribers holding one]'},
    'nursing_homes': mem_nh,
    'hospitals': {'members_sum': mem_ho, 'outside_the_53': {c: {k: ex_ho[c][k] for k in ('citations', 'hospitals', 'survey_events')} for c in sorted(ex_ho)},
                  'national_citations': mem_ho['citations'] + sum(ex_ho[c]['citations'] for c in ex_ho)},
    'medicaid_members_with_rows': {'members': len(med), 'sum': mem_med, 'unit': '[prescriptions, US dollars before rebates]'},
    'dea_arcos': arcos,
}
K['traps'] = V2['traps'] + [
    'the roll-up carries no prescriber, citation or owner-role row and runs no finding definition',
    'the roll-up never adds paying companies, facilities or grams across drugs; every member line is in state-code order',
    "every roll-up member seal equals the sha256 of that member's SHA256SUMS, and the member's manifest matches its own SHA256SUMS line",
    "a readable view prints CMS's statement text in full (no statement left out except name-screen holds), and the bundle's records stay byte-equal to the FSOD cell",
]
for k_, v_ in V2.items():
    if k_ in ('key_version', 'written', 'decided', 'definitions', 'expected', 'traps', 'amends'):
        continue
    assert K[k_] == v_, k_
assert K['decided'][:len(V2['decided'])] == V2['decided'] and K['traps'][:len(V2['traps'])] == V2['traps']
assert all(K['definitions'][k] == v for k, v in V2['definitions'].items()) and all(K['expected'][k] == v for k, v in V2['expected'].items())
json.dump(K, open(sys.argv[4], 'w'), indent=1)
r = K['expected']['rollup']
print(K['key_id'], K['key_version'], 'prescribers', r['prescribers']['national'], 'OP', r['open_payments_general']['national'], 'roles', r['owner_roles']['national'],
      'NH', r['nursing_homes']['citations'], 'hosp', r['hospitals']['national_citations'],
      'ARCOS max |diff|', max(abs(D(v['dea_total_line_minus_all_rows'])) for y in arcos.values() for v in y.values()))
