#!/usr/bin/env python3
"""Grade the US housing roll-up bundle against the rollup block of US_HOUSING_FEDERAL_SLICE_KEY (v0.1 or later).

Usage: python3 -I grade_housing_rollup.py <key.json> <rollup_bundle_dir> <slice_dir_pattern> <wa_bundle_dir> [--blocked names.txt] [--json out.json]
                                       [--sam <SAM extract zip>]   (key v0.6 on: no SAM Number and no excluded person's name may appear)
  Key v0.7 on: the restated state, county and city records gap (R_GAP_V07_n, R_NOT_SAID_V07, R_SYN_V07, R_COUNTY_HELD_V07,
  R_NO_STATEWIDE_CLAIM_V07). With an earlier key none of these items is made, so an earlier roll-up grades as it did.
  Key v0.8 on (the names editions): R_SUM_T46, R_SUM_T47, R_MEMBERS_T46_T47, R_T46_OUT, R_IND_NATIONAL, R_CHECK_T47, R_NAMES_LAYER,
  R_RULEDOC, R_GAP_V08_n, R_SYN_V08, R_OLD_LINE_GONE_V08, R_NO_T48, and with --prev <the superseded roll-up's bundle dir> R_CARRY_V08
  (U01 to U11 are the superseded roll-up's, whole). With an earlier key none of these items is made.
  slice_dir_pattern holds {st} (lower-case code) and points at each slice's sealed bundle folder.

Every item compares a number or a text in the sealed roll-up with the key, which was written from the roll-up recount
before the roll-up was built. Exit 0 only when every item passes.
"""
import csv, hashlib, io, json, os, re, sys, zipfile

argv = sys.argv[1:]
opt = {}
for o in ('--blocked', '--json', '--sam', '--prev'):
    if o in argv:
        i = argv.index(o); opt[o] = argv[i + 1]; del argv[i:i + 2]
KEYP, RU, PATTERN, WA = argv
K = json.load(open(KEYP, encoding='utf-8'))
RB = K['rollup']
man = json.load(open(os.path.join(RU, 'manifest.json'), encoding='utf-8'))
T = {x['id']: x for x in man['totals']}
rep = {f: open(os.path.join(RU, 'report', f), encoding='utf-8').read() for f in sorted(os.listdir(os.path.join(RU, 'report')))}
data = {f[:-5]: json.load(open(os.path.join(RU, 'data', f), encoding='utf-8')) for f in os.listdir(os.path.join(RU, 'data'))}
items = []


def item(iid, ok, detail):
    items.append({'id': iid, 'pass': bool(ok), 'detail': detail})


def eq(iid, got, want):
    item(iid, got == want, f'bundle {json.dumps(got, sort_keys=True)} / key {json.dumps(want, sort_keys=True)}')


g = lambda tid, i=None, f=None: (T[tid][f] if f else (T[tid]['value'][i] if i is not None else T[tid]['value'])) if tid in T else None
S = RB['sums_over_members']
eq('R_SUM_T01', g('U02', 1), S['T01_properties'])
eq('R_SUM_T03', g('U03', 1), S['T03_contracts'])
eq('R_SUM_T15', g('U06', 1), S['T15_tax_credit_projects'])
eq('R_SUM_T22', g('U08', 1), S['T22_cfpb_complaints'])
eq('R_SUM_T11', g('U07', 1), S['T11_award_records'])
eq('R_SUM_T13', g('U09', 0), S['T13_properties_scored_30_or_less_on_sec8_file'])
N = RB['national_and_outside']
eq('R_MF_PROPS_NATIONAL', g('U02', 0), N['hud_mf_properties']['national'])
eq('R_MF_PROPS_IN', g('U02', 1), N['hud_mf_properties']['in_members'])
eq('R_MF_PROPS_OUT', g('U02', f='outside_by_state_code'), N['hud_mf_properties']['outside_members_by_state_code'])
eq('R_MF_CONTRACTS_NATIONAL', g('U03', 0), N['hud_mf_contracts']['national'])
eq('R_MF_CONTRACTS_OUT', g('U03', f='outside_by_property_state'), N['hud_mf_contracts']['outside_members_by_property_state'])
eq('R_MF_INSP_NATIONAL', g('U04', 0), N['hud_mf_inspections']['national'])
eq('R_MF_INSP_OUT', g('U04', f='outside_by_state'), N['hud_mf_inspections']['outside_members_by_state'])
eq('R_PH_INSP_NATIONAL', g('U05', 0), N['hud_ph_inspections']['national'])
eq('R_PH_INSP_OUT', g('U05', f='outside_by_state'), N['hud_ph_inspections']['outside_members_by_state'])
eq('R_LIHTC_NATIONAL', g('U06', 0), N['lihtc_projects']['national'])
eq('R_LIHTC_OUT', g('U06', f='outside_by_proj_st'), N['lihtc_projects']['outside_members_by_proj_st'])
U = N['usaspending_fy2025_program_pull']
eq('R_USA_DISTINCT', g('U07', 0), U['distinct_award_ids'])
eq('R_USA_IN', g('U07', 1), U['on_contracts_at_member_properties'])
eq('R_USA_OUT', g('U07', f='outside_by_property_state'), U['on_contracts_at_properties_outside_members'])
eq('R_USA_NO_SLICE', g('U07', f='held_by_no_slice'), {k: U[k] for k in ('no_hyphen_equal_to_a_hud_contract_number', 'no_hyphen_not_a_hud_contract_number', 'prefix_is_no_hud_contract_number')})
item('R_USA_RULE', U['rule'] in (T.get('U07') or {}).get('rule', ''), 'the contract-number rule is stated as the key states it')
eq('R_CFPB_NATIONAL', g('U08', 0), N['cfpb_mortgage_complaints_national']['all_states_and_blank'])
eq('R_CFPB_INDEX', g('U08', f='index_last_updated'), N['cfpb_mortgage_complaints_national']['index_last_updated'])
gi = [x['required_item'] for x in data['gaps']]
for i, want in enumerate(RB['gaps_must_name'], 1):
    item(f'R_GAP_{i}', any(want in x for x in gi), want)
if 'sums_over_members_v0_6' in RB:   # key v0.6 on: HUD exclusions (SAM.gov) and 443 court records (FJC)
    S6, N6 = RB['sums_over_members_v0_6'], RB['national_and_outside_v0_6']
    eq('R_SUM_T25', g('U10', 1), S6['T25_hud_exclusions'])
    eq('R_SUM_T27', g('U11', 1), S6['T27_443_case_records'])
    sa, fj = N6['sam_hud_exclusions'], N6['fjc_443_case_records']
    eq('R_SAM_NATIONAL', g('U10', 0), sa['national'])
    eq('R_SAM_IN', g('U10', 1), sa['in_members'])
    eq('R_SAM_OUT', g('U10', f='outside_by_sam_state'), sa['outside_members_by_sam_state'])
    eq('R_SAM_BLANK', g('U10', 3), sa['blank_state'])
    eq('R_SAM_BLANK_COUNTRY', g('U10', f='no_state_by_country'), sa['blank_state_by_country'])
    eq('R_FJC_NATIONAL', g('U11', 0), fj['national'])
    eq('R_FJC_IN', g('U11', 1), fj['in_members'])
    eq('R_FJC_OUT', g('U11', f='outside_by_district_state'), fj['outside_members_by_district_state'])
    eq('R_FJC_DOCKETS', g('U11', f='distinct_dockets_national'), fj['distinct_dockets_national'])
    _gi = [x['required_item'] for x in data['gaps']]
    for i, want in enumerate(RB['gaps_must_name_v0_6'], 1):
        item(f'R_GAP_V06_{i}', any(want in x for x in _gi), want)
    _v = (T.get('U10') or {}).get('value') or [None] * 4
    item('R_CHECK_T25', None not in _v and _v[1] + _v[2] + _v[3] == _v[0] == sa['national'], f'members {_v[1]} + outside {_v[2]} + blank state {_v[3]} = national {_v[0]} (key {sa["national"]})')
    _v = (T.get('U11') or {}).get('value') or [None] * 3
    item('R_CHECK_T27', None not in _v and _v[1] + _v[2] == _v[0] == fj['national'], f'members {_v[1]} + outside districts {_v[2]} = national {_v[0]} (key {fj["national"]})')
if 'gaps_must_name_v0_7' in RB:   # key v0.7 on: the state, county and city records gap says no more than the bundles hold
    _g7 = [x['required_item'] for x in data['gaps']]
    for i, want in enumerate(RB['gaps_must_name_v0_7'], 1):
        item(f'R_GAP_V07_{i}', any(want in x for x in _g7), want)
if 'sums_over_members_v0_8' in RB:   # key v0.8 on: the members name system-side people; the roll-up carries the counts only
    S8, N8 = RB['sums_over_members_v0_8'], RB['national_and_outside_v0_8']
    eq('R_SUM_T46', g('U12'), [S8['T46_owner_pairs'], S8['T46_agent_pairs']])
    _u13 = g('U13') or [None] * 5
    eq('R_SUM_T47', [_u13[1], _u13[2], g('U13', f='hud_excluded_firm_rows_whose_notes_the_members_carry')],
       [S8['T47_named'], S8['T47_held_back'], S8['T47_firm_rows_with_notes_carried']])
    # the same sums read here from the pinned members' own manifests, and each member a names edition
    _mt, _nolayer = [0, 0, 0, 0, 0], []
    for _st in sorted(list(K['per_jurisdiction']) + ['WA']):
        _mm = json.load(open(os.path.join(WA if _st == 'WA' else PATTERN.replace('{st}', _st.lower()), 'manifest.json'), encoding='utf-8'))
        _tt = {x['id']: x for x in _mm['totals']}
        if (_mm.get('names_layer') or {}).get('rule_document') != K['names_v0_8']['rule_document']['file'] or 'T46' not in _tt or 'T47' not in _tt:
            _nolayer.append(_st); continue
        _mt[0] += _tt['T46']['value'][0]; _mt[1] += _tt['T46']['value'][1]; _mt[2] += _tt['T47']['value']
        _mt[3] += _tt['T47']['split']['held_back_by_the_marker_screen']; _mt[4] += _tt['T47']['split']['firm_rows_with_notes_carried']
    item('R_NAMES_LAYER', not _nolayer, f'pinned members whose manifest has no names layer resting on the rule document: {_nolayer}')
    eq('R_MEMBERS_T46_T47', [(g('U12') or [None, None])[0], (g('U12') or [None, None])[1], _u13[1], _u13[2], g('U13', f='hud_excluded_firm_rows_whose_notes_the_members_carry')], _mt)
    _po = g('U12', f='outside_members_on_the_national_file_owner_side_agent_side') or {}
    _ko = N8['hud_individual_pairs']['outside_members_by_state']
    _extra = {k: v for k, v in _po.items() if k not in _ko and v != [0, 0]}
    item('R_T46_OUT', {k: _po.get(k) for k in _ko} == _ko and not _extra,
         f"outside the members, owner side / agent side: bundle {json.dumps(_po, sort_keys=True)} / key {json.dumps(_ko, sort_keys=True)}; a state the key does not list must hold none: {_extra}")
    _si = N8['sam_hud_excluded_individuals']
    eq('R_IND_NATIONAL', [_u13[0], g('U13', f='outside_by_sam_state'), _u13[4]], [_si['national'], _si['outside_members_by_sam_state'], _si['no_two_letter_state']])
    item('R_CHECK_T47', None not in _u13 and _u13[1] + _u13[2] + _u13[3] + _u13[4] == _u13[0] == _si['national'],
         f'named {_u13[1]} + held back {_u13[2]} + outside {_u13[3]} + no state {_u13[4]} = national {_u13[0]} (key {_si["national"]})')
    _g8 = [x['required_item'] for x in data['gaps']]
    for i, want in enumerate(RB['gaps_must_name_v0_8'], 1):
        item(f'R_GAP_V08_{i}', any(want in x for x in _g8), want)
    _syn8 = rep.get('00-synopsis.md', '').lower()
    _miss8 = [w for w in RB['synopsis_must_contain_v0_8'] if w not in _syn8]
    item('R_SYN_V08', not _miss8 and '## people the records name' in _syn8, f"synopsis has the section People the records name; phrases the key requires, missing: {_miss8}")
    _rt = '\n'.join(rep.values())
    item('R_OLD_LINE_GONE_V08', 'people are counted, never named' not in _rt and 'names only firms' not in _rt,
         'the earlier line that said excluded people are counted, never named, is not in any report')
    _rd = K['names_v0_8']['rule_document']
    item('R_RULEDOC', any(d.get('doc_id') == _rd['sha256'] and d.get('doc_type') == _rd['doc_type'] for d in data['documents']),
         f"the names rule document is among the sealed documents by its fingerprint ({_rd['sha256'][:12]}), as a {_rd['doc_type']}")
    # T48 is admin-only in every member and the roll-up has one edition: none of its values may be printed as a number, and no total may carry it
    _a8 = RB['admin_only_not_in_the_rollup_v0_8']
    _vals = sorted({_a8['T48']['T48_named'], _a8['T48']['T48_counted'], _a8['national_named']})
    # key v0.12: U16 to U19 print a count for each member, and one of them (Florida's properties with three scores) is by chance the same number; R_HIST_* holds every one of those numbers to the key
    _own = ('U16', 'U17', 'U18', 'U19') if 'inspection_history_v0_12' in RB else ()
    _txt8 = '\n'.join(l for l in _rt.split('\n') if not l.startswith(tuple(f'- {u}. ' for u in _own))) + json.dumps([t_ for t_ in man.get('totals', []) if t_['id'] not in _own]) + json.dumps(data.get('gaps'))
    _seen = [v for v in _vals for f in {str(v), f'{v:,}'} if re.search(r'(?<![\w,.])' + re.escape(f) + r'(?![\w,])', _txt8)]
    _t48 = [x['id'] for x in man.get('totals', []) if re.search(r'first-listed defendant|T48', x.get('what', '') + x.get('rule', ''), re.I)]
    item('R_NO_T48', not _seen and not _t48, f"admin-only court-defendant values printed as a number in the reports, totals or gaps: {len(_seen)}; totals that carry them: {_t48}")
    if '--prev' in opt:   # U01 to U11 are the superseded roll-up's, whole: what, value, rule, unit, documents and every extra field
        _pm = {x['id']: x for x in json.load(open(os.path.join(opt['--prev'], 'manifest.json'), encoding='utf-8'))['totals']}
        # U01 cites the roll-up's own input list, which is a new file whenever an input is added (here the names rule document), so that one
        # citation is compared by what it is (doc_type lane_input_manifest), and every other document by its sha256
        def _roles(bdir, t):
            own = {x['doc_id'] for x in json.load(open(os.path.join(bdir, 'data', 'documents.json'), encoding='utf-8')) if x.get('doc_type') == 'lane_input_manifest'}
            return {**t, 'doc_ids': ['lane_input_manifest' if i in own else i for i in t.get('doc_ids', [])]} if t else t
        _ch = [i for i in sorted(_pm) if _roles(opt['--prev'], _pm[i]) != _roles(sys.argv[2], T.get(i))]
        _np, _add = (13, ['U14', 'U15']) if 'city_code_v0_10' in RB else (11, ['U12', 'U13'])   # key v0.10: the superseded roll-up is the fifth, with U01 to U13
        _two = 'periods' in RB.get('city_code_v0_10', {})   # key v0.11: the superseded roll-up is the sixth, with U01 to U15; the two city lines grow
        if _two and 'inspection_history_v0_12' not in RB:
            _np, _add, _ch = 15, [], [i for i in _ch if i not in ('U14', 'U15')]
            _old = [(u, c) for u in ('U14', 'U15') for c, x in _pm[u]['by_city'].items() if (g(u, f='by_city') or {}).get(c) != x]
            item('R_CITY_CARRIED', not _old and len(_pm['U14']['by_city']) == 8, f'lines of the first eight cities that differ from the superseded roll-up: {_old}')
        if 'inspection_history_v0_12' in RB:   # key v0.12: the superseded roll-up is the seventh; U01 to U15 are carried whole
            _np, _add, _ch = 15, ['U16', 'U17', 'U18', 'U19'], [i for i in _pm if _roles(opt['--prev'], _pm[i]) != _roles(sys.argv[2], T.get(i))]
        item('R_CARRY_V08', sorted(_pm) == [f'U{i:02d}' for i in range(1, _np + 1)] and not _ch and sorted(set(T) - set(_pm)) == _add,
             f"totals of the superseded roll-up {sorted(_pm)[0]} to {sorted(_pm)[-1]}; changed here: {_ch}; added here: {sorted(set(T) - set(_pm))}")
# checks block
p = T.get('U02', {}).get('value') or [None, None, None]
item('R_CHECK_T01', p[1] is not None and p[1] + sum(T['U02']['outside_by_state_code'].values()) == p[0] == N['hud_mf_properties']['national'],
     f'members {p[1]} + outside {sum((T.get("U02") or {}).get("outside_by_state_code", {}).values())} = national {p[0]} (key {N["hud_mf_properties"]["national"]})')
pins = man.get('pins', [])
want_members = sorted(list(K['per_jurisdiction']) + ['WA'])
item('R_PINS_COUNT', len(pins) == RB['members'] and sorted(x['jurisdiction'] for x in pins) == want_members, f'{len(pins)} pins; key {RB["members"]} members')
bad = []
for x in pins:
    st = x['jurisdiction']
    folder = K['scope']['washington']['folder'] if st == 'WA' else K['per_jurisdiction'].get(st, {}).get('folder')
    d = WA if st == 'WA' else PATTERN.replace('{st}', st.lower())
    seal = hashlib.sha256(open(os.path.join(d, 'SHA256SUMS'), 'rb').read()).hexdigest()
    if x['seal'] != seal or x['bundle'] != folder:
        bad.append(st)
item('R_PINS_SEALS', pins and not bad, f'every pinned seal equals the member folder seal; differ: {bad}')
wa_pin = next((x['seal'] for x in pins if x['jurisdiction'] == 'WA'), None)
item('R_WA_EDITION', wa_pin == K['scope']['washington']['seal'], f"Washington pinned {wa_pin}; the key pins {K['scope']['washington']['seal']} ({K['scope']['washington']['folder']})")
if 'supersedes' in RB:   # key v0.3 on: the roll-up names the roll-up it replaces, by folder and seal
    item('R_SUPERSEDES', man.get('supersedes') == RB['supersedes'], f"manifest supersedes {man.get('supersedes')!r}; key {RB['supersedes']!r}")
    _pf = {x['jurisdiction']: x['bundle'] for x in man.get('pins', [])}
    _wf = {st: (K['scope']['washington']['folder'] if st == 'WA' else K['per_jurisdiction'][st]['folder']) for st in _pf}
    item('R_PINS_FOLDERS', _pf == _wf, f"pinned folders equal the key's (slices, Washington {K['scope']['washington']['folder']}); differ: {sorted(k for k in _pf if _pf[k] != _wf.get(k))[:5]}")
item('R_KEY_NAMED', man.get('answer_key') == f"{K['key_id']} v{K['key_version']}", f"manifest answer_key {man.get('answer_key')!r}")
item('R_NO_ROWS', not data.get('records') and not data.get('findings'), f"{len(data.get('records', []))} records, {len(data.get('findings', []))} findings (the roll-up carries none)")
syn = rep.get('00-synopsis.md', '')
item('R_SYN', syn.startswith('# ') and '## At a glance' in syn and 'cannot show' in syn, 'report/00-synopsis.md opens the roll-up with scope, sources, method, numbers and what the files cannot show')
alltext = '\n'.join(rep.values()) + json.dumps(man)
if 'must_not_say_v0_7' in RB:   # key v0.7 on
    _all7 = '\n'.join(rep.values()) + json.dumps(man) + json.dumps(data)
    _said = [w for w in RB['must_not_say_v0_7'] if w in _all7]
    item('R_NOT_SAID_V07', not _said, f'wordings the key retires, found anywhere in the reports, the manifest or the data files: {_said}')
    _miss = [w for w in RB['synopsis_must_contain_v0_7'] if w not in syn]
    # the fifth roll-up says 'held for no state' of board members too, so the phrase alone no longer shows it is said of the state records:
    # it must stand in the sentence that names the business registry (found by an altered copy on the fifth roll-up)
    if 'held for no state' in RB['synopsis_must_contain_v0_7'] and not any(
            'held for no state' in x and 'business registry' in x for l in syn.splitlines() for x in re.split(r'(?<=[.;])\s+', l)):
        _miss.append('held for no state, in the sentence that names the business registry')
    item('R_SYN_V07', not _miss, f'synopsis phrases the key requires, missing: {_miss}')
    # the county is read from the pinned Washington bundle's own manifest, and the roll-up names that county and no other
    _wc = json.load(open(os.path.join(WA, 'manifest.json'), encoding='utf-8')).get('county_layer') or {}
    _held = RB['county_land_records_held_v0_7']
    _g7t = ' '.join(x['required_item'] for x in data['gaps'])
    item('R_COUNTY_HELD_V07', [x['county'] for x in _held] == [_wc.get('county')] and [x['county_fips'] for x in _held] == [_wc.get('county_fips')]
         and all(x['county'] in syn and x['county'] in _g7t for x in _held),
         f"key {[(x['county'], x['county_fips']) for x in _held]}; Washington's manifest county_layer {(_wc.get('county'), _wc.get('county_fips'))}; named in the synopsis and in a gap")
    # no line may say that county parcels, a business registry, a manufactured-home registry or eviction filings are held for a whole state
    # Read sentence by sentence (split after a full stop or a semicolon), not line by line: on the first altered-copy run a sentence saying a
    # business registry is held for Washington, added to a gap text whose other sentence holds the word "not", passed the line-level reading.
    # A gap line ends with 'Usually from: <where such a record comes from>', which points at a source and claims nothing held. That tail is
    # left out only when it is word for word the gap's own where_it_usually_comes_from field (found on the fifth roll-up's board-members gap).
    _tails = sorted({f"Usually from: {x['where_it_usually_comes_from']}" for x in data['gaps'] if x.get('where_it_usually_comes_from')}, key=len, reverse=True)
    def _no_tail(l):
        for w in _tails:
            l = l.replace(w, '')
        return l
    _lines = [x.strip() for l in [_no_tail(l) for t in rep.values() for l in t.splitlines()] + [x['required_item'] for x in data['gaps']]
              for x in re.split(r'(?<=[.;])\s+', l) if x.strip()]
    _over = [l[:160] for l in _lines
             if (re.search(r'county parcels', l, re.I) and not re.search(r'one county only|\bnot\b|\bno\b', l, re.I))
             or (re.search(r'business registr|manufactured-home (community )?registr|eviction filings', l, re.I) and not re.search(r'no state|\bnot\b|\bno\b', l, re.I))]
    item('R_NO_STATEWIDE_CLAIM_V07', not _over, f'{len(_lines)} sentences of the reports and gap texts read; sentences that name those records without saying one county only, no state or not: {_over[:3]}')
if 'inspection_history_v0_12' in RB:   # key v0.12: HUD's inspection file of December 1, 2026, summed over the members
    _h = RB['inspection_history_v0_12']
    for u in ('U16', 'U17', 'U18', 'U19'):
        eq(f'R_HIST_{u}', g(u), _h[u]['value'])
        eq(f'R_HIST_{u}_MEMBERS', g(u, f='by_member'), _h[u]['by_member'])
        eq(f'R_HIST_{u}_OUT', g(u, f='outside_members'), _h[u]['outside_members'])
        _bm = (g(u, f='by_member') or {})
        item(f'R_HIST_{u}_ADDS', len(_bm) == RB['members'] and [sum(x) for x in zip(*_bm.values())] == g(u) and list(_bm) == sorted(_bm), 'the members add to the value, and stand in alphabetical order')
    _want = [f"{v:,}" for v in (_h['U16']['value'][0], _h['U16']['value'][2], _h['U16']['value'][3], *_h['U17']['value'], *_h['U18']['value'], _h['U19']['value'][0], _h['U19']['value'][1], _h['U19']['value'][3])]
    _sec = syn.split("## HUD's December 2026 inspection file")[-1].split('\n## ')[0]
    _toks = re.findall(r'\d[\d,]*', re.sub(r'\[[DG]:[^\]]*\]', '', _sec))
    item('R_HIST_SYN', _sec != syn and not [w for w in _want if w.rstrip(',') not in [t_.rstrip(',') for t_ in _toks]], f"numbers of the key not in the synopsis section: {[w for w in _want if w not in [t_.rstrip(',') for t_ in _toks]]}")
    item('R_HIST_SAYS', all(x in _sec for x in ('may be referred', 'shall be referred', 'does not say whether HUD referred', 'not known', 'Public housing is not in it')), 'the section says what the file does not show')
    item('R_HIST_NO_TREND', not re.search(r'improv|worsen|declin|average|worst|rank', _sec, re.I), 'no trend, average or ranking word in the section')
    item('R_HIST_APRIL_DATED', 'on HUD\'s file of April 8, 2026' in syn, 'the line on the April file carries its date')
    _lack = []
    for x in pins:
        _md = WA if x['jurisdiction'] == 'WA' else PATTERN.replace('{st}', x['jurisdiction'].lower())
        if not json.load(open(os.path.join(_md, 'manifest.json'), encoding='utf-8')).get('inspection_history_layer'):
            _lack.append(x['jurisdiction'])
    item('R_HIST_LAYER', not _lack, f'members without the layer: {_lack}')
if 'city_code_v0_10' in RB:   # key v0.10: the city code layer of seven members, city by city and never added up
    _c = RB['city_code_v0_10']
    for u in ('U14', 'U15'):
        eq('R_CITY_' + u, [g(u), g(u, f='by_city'), list(g(u, f='by_city') or {})], [_c[u]['value'], _c[u]['by_city'], sorted(_c[u]['by_city'])])
    _g10 = [x['required_item'] for x in data['gaps']]
    item('R_CITY_GAPS', all(any(w in x for x in _g10) for w in _c['gaps_must_name']), f"{len(_c['gaps_must_name'])} city gaps named")
    _m10 = [w for w in _c['synopsis_must_contain'] if w not in syn] + [c for c, x in _c['U14']['by_city'].items() if (f"- {c}: {x['looked_up']:,} HUD-assisted addresses were looked up; how many have a city record is not known" if x['with_a_city_record'] == 'not known' else
             f"- {c}: {x['with_a_city_record']:,} of {x['looked_up']:,} ") not in syn]
    item('R_CITY_SYN', not _m10, f'synopsis phrases and city lines missing: {_m10}')
    _a10 = '\n'.join(rep.values()) + json.dumps(man, ensure_ascii=False) + json.dumps(data, ensure_ascii=False)
    item('R_CITY_NOT_SAID', not [w for w in _c['must_not_say'] if w in _a10], f"wordings the key retires: {[w[:60] for w in _c['must_not_say'] if w in _a10]}")
    _sum = [sum(x[k] for x in _c[u]['by_city'].values() if isinstance(x.get(k), int)) for u in ('U14', 'U15') for k in ('city_records', 'rows_the_city_calls_a_violation', 'still_open', 'cases_still_open')]
    _sum = [v for v in _sum if v > 100]
    item('R_CITY_NOT_ADDED', not [v for v in _sum if v and re.search(r'(?<![\d,])(' + str(v) + '|' + f'{v:,}' + r')(?![\d,])', _a10)], 'no count of city records, violations or open violations added up over cities')
    if 'periods' in _c:   # key v0.11: what each added city needs said beside its count
        _ln = {c: next((l for l in syn.split('\n') if l.startswith(f'- {c}: ')), '') for c in _c['U14']['by_city']}
        _x = [c for c, w in _c['periods'].items() if c != 'must_say' and w not in _ln[c]]
        _x += ['Cleveland'] * ('935 of the records are about elevators' not in _ln['Cleveland']) + ['Detroit'] * ('dismissed ones are not counted' not in _ln['Detroit'])
        _x += ['Columbus'] * ('32 are cases still open' not in _ln['Columbus'] or 'does not say which are violations' not in _ln['Columbus'])
        item('R_CITY_LIMITS', not _x, f'city lines without their limit: {_x}')
        item('R_CITY_NAMED', all(any(c in l for l in syn.split('\n')) for c in _c['U14']['by_city']), 'every city is named in the synopsis')
    item('R_CITY_WORDS', not re.search(r'\b(clean|cleared|worst|ranked first)\b', '\n'.join(rep.values()), re.I), 'never clean, cleared or worst')
    _lay = {x['jurisdiction'] for x in man['pins'] if x['jurisdiction'] != 'WA' and json.load(open(os.path.join(PATTERN.replace('{st}', x['jurisdiction'].lower()), 'manifest.json'), encoding='utf-8')).get('city_code_layer')}
    item('R_CITY_MEMBERS', sorted(_lay) == K['city_code_v0_10']['states'], f'members that hold a city layer: {sorted(_lay)}')
item('R_NX18', '13,402' not in alltext and 'boosted' not in alltext.lower(), "never '13,402'; never scores 'boosted'")
if 'checks_v0_9' in RB:   # key v0.9: participant ID 0 is "none listed"; the roll-up counts no owner or agent by ID, and no member still counts ID 0
    _id0 = [l[:160] for l in alltext.splitlines() if re.search(r'participant IDs? "?0"?(?!\d)|hud_(owner|mgmt_agent):0(?!\d)', l, re.I)]
    _own = [t for t in man['totals'] if re.search(r'\b(T04|T05)\b', json.dumps(t))]
    _mem = []
    for _x in pins:
        _bd = WA if _x['jurisdiction'] == 'WA' else PATTERN.replace('{st}', _x['jurisdiction'].lower())
        _mt = {t['id']: t for t in json.load(open(os.path.join(_bd, 'manifest.json'), encoding='utf-8'))['totals']}
        if not all('properties_none_listed' in _mt[i] for i in ('T04', 'T05')): _mem.append(_x['jurisdiction'])
    item('R_NO_ID_0_V09', not _id0 and not _own and not _mem, f'lines that name participant ID 0: {_id0[:2]}; roll-up totals resting on T04 or T05: {len(_own)}; members whose T04 or T05 does not say how many properties have none listed: {_mem[:5]}')
rank = [l for l in alltext.splitlines() if re.search(r'\brank', l, re.I) and not re.search(r'\b(no|not|nothing|never)\b', l, re.I)]
item('R_NO_RANK', not rank, f'lines that rank: {rank[:3]}')
# the same banned field names the slice grader reads (grade_housing_national.py), plus any field naming a tenant, complainant or applicant
BANF = {'owner_main_phone_number_text', 'owner_main_fax_number_text', 'owner_contact_email_text', 'mgmt_agent_main_phone_number',
        'mgmt_agent_main_fax_number', 'mgmt_contact_email_text', 'owner_address_line1', 'owner_address_line2', 'owner_zip_code',
        'owner_zip4_code', 'mgmt_agent_address_line1', 'mgmt_agent_address_line2', 'ZIP code', 'Consumer complaint narrative',
        'applicant_age', 'applicant_sex', 'applicant_race-1', 'applicant_ethnicity-1', 'income', 'loan_amount'}
names = set()


def _keys(o):
    if isinstance(o, dict):
        for k, v in o.items():
            names.add(k); _keys(v)
    elif isinstance(o, list):
        for v in o:
            _keys(v)


for f in data.values():
    _keys(f)
_keys(man)
bad_f = sorted(x for x in names if x in BANF or re.search(r'tenant|complainant|applicant|resident_name', x, re.I))
item('R_PRIVACY', not bad_f, f'privacy field names carried: {bad_f} ({len(names)} field names read across every data file and the manifest)')
if '--sam' in opt:   # the roll-up carries no exclusion rows: no SAM Number, and no excluded person's name, may appear anywhere in it
    with zipfile.ZipFile(opt['--sam']) as _z:
        _rows = list(csv.DictReader(io.StringIO(_z.read(_z.namelist()[0]).decode('utf-8'), newline='')))
    _hud = [r for r in _rows if r['Excluding Agency'] == 'HUD']
    _alltx = '\n'.join(rep.values()) + json.dumps(man) + json.dumps(data)
    _sn = [r['SAM Number'] for r in _hud if r['SAM Number'] and r['SAM Number'] in _alltx]
    _pp = [1 for r in _hud if r['Classification'] == 'Individual' and r['First'] and r['Last'] and len(r['Last']) >= 4
           and re.search(r'\b' + re.escape(f"{r['First']} {r['Last']}") + r'\b', _alltx, re.I)]
    item('R_NO_PEOPLE', not _sn and not _pp, f'{len(_hud)} HUD exclusion rows read; SAM Numbers found {len(_sn)}; individuals named {len(_pp)} (names not printed)')
if '--blocked' in opt:
    bl = [l.strip() for l in open(opt['--blocked'], encoding='utf-8') if l.strip()]
    hit = [x for x in bl if x.lower() in alltext.lower()]
    item('R_BLOCKED', not hit, f'{len(bl)} screened names; found {len(hit)}')
ok = sum(i['pass'] for i in items)
print(f'rollup: {ok}/{len(items)} graded items pass' + ('' if ok == len(items) else '; failing ' + ', '.join(i['id'] for i in items if not i['pass'])))
for i in items:
    if not i['pass']:
        print('  FAIL', i['id'], i['detail'])
if '--json' in opt:
    open(opt['--json'], 'w', encoding='utf-8').write(json.dumps({'key': f"{K['key_id']} v{K['key_version']}", 'passed': ok, 'items': items}, indent=1) + '\n')
sys.exit(0 if ok == len(items) else 1)
