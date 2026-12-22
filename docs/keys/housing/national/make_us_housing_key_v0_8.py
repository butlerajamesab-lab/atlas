#!/usr/bin/env python3
"""Write US_HOUSING_FEDERAL_SLICE_KEY_v0.8.json from v0.7, before any fourth-version slice or the fifth roll-up is built.

Usage: python3 -I make_us_housing_key_v0_8.py <v0.7.json> <WA key v0.8.json> <names_recount_v2_output.json>
           <names_recount_us_v1_output.json> <national-v3-results.json> <builder-081 proof.json>
           <wa_v6_seal> <rollup_v4_seal> <out v0.8.json>

Why an eighth version (2026-12-21). Alexander, 09:13 UTC: "We're not hiding the people's names who are already called out
in the government documentation." Washington's sixth version names system-side people under the frozen Washington key
v0.8. "If it's done in one state, it has to be done in all the states" (2026-12-20 03:23 UTC), so the national parts of
that layer go to every slice: the individual HUD lists as or beside an owner or a management agent (T46), individuals
HUD excluded, by SAM Number (T47), and first-listed defendants in cases the United States brought under the Fair Housing
Act, admin edition (T48). County deed parties, attention lines and city contacts are per-county and per-city work and stay
a named gap in every slice.

Every number written here is read from an independent recount of the raw files (names/recount_names_v2.py, every state;
national/recount_names_us_v1.py, the screen list) or from the frozen Washington key. Nothing is typed. The rules, the
kind wording and the traps are copied from the frozen Washington key, not restated by hand.

Everything of v0.7 is carried unchanged (checked at the end) apart from the fields this version names.
"""
import copy, hashlib, json, sys

K7P, WAKP, RCP, RUSP, V3P, PROOFP, WA6_SEAL, RU4_SEAL, OUT = sys.argv[1:10]
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
k7 = json.load(open(K7P, encoding='utf-8'))
wk = json.load(open(WAKP, encoding='utf-8'))
rc = json.load(open(RCP, encoding='utf-8'))
rus = json.load(open(RUSP, encoding='utf-8'))
v3 = json.load(open(V3P, encoding='utf-8'))
proof = json.load(open(PROOFP, encoding='utf-8'))
EMPTY16 = hashlib.sha256(b'').hexdigest()[:16]

assert k7['key_version'] == '0.7' and wk['key_version'] == '0.8' and len(WA6_SEAL) == 64 and len(RU4_SEAL) == 64
assert sha(WAKP) == 'dccf64ea73a0acc66ed82e083df99d8c4f024ea01551d3f9cb5add357d3b24d4', 'not the frozen Washington key v0.8'
assert wk['recount_v0_8']['output_sha256'] == sha(RCP), 'not the recount the frozen Washington key was written from'
SL = k7['scope']['slices_built_from_this_key']
assert rus['sources']['sam_exclusions_zip'] == wk['recount_v0_8']['sources']['sam_exclusions_zip'] and rus['sources']['fjc_443'] == wk['recount_v0_8']['sources']['fjc_443'] \
    and rus['sources']['hud_mf_properties'] == wk['recount_v0_8']['sources']['hud_mf_properties'], 'the two recounts read different raw files'
# the builder proof: the builder without the rule document writes every third-version slice as sealed, apart from builder fields
BV = next(a for a in proof if a.startswith('builder_0_8_') and a.endswith('_sha256'))   # e.g. builder_0_8_1_sha256
BVER = BV[len('builder_'):-len('_sha256')].replace('_', '.')
assert BVER == '0.8.1', 'this key is written for builder 0.8.1'
PJ = proof['jurisdictions_without_a_profile']
assert proof['result'] == 'every statement holds' and PJ['all_under_the_sealed_root'] and PJ['rebuilt'] == len(SL) and sorted(x.upper() for x in PJ['per_jurisdiction']) == sorted(SL)
V3 = {s['jurisdiction']: s for s in v3['slices']}
assert sorted(V3) == sorted(SL) and not v3['not_passing']
WA5 = k7['scope']['washington']
assert proof['washington_fifth_version_inputs']['sealed_seal'] == WA5['seal']

HUD, SAM, CRT = rc['hud_individuals'], rc['sam_hud_excluded_individuals'], rc['federal_court_individual_defendants']
NOTES = SAM['firm_and_special_entity_notes_by_state']
tot = lambda pj, i: next(t for t in pj['expected_totals'] if t['id'] == i)
watot = lambda i: next(t for t in wk['expected_totals'] if t['id'] == i)


def t46(st, h):
    o, a = h['owner'], h['management_agent']
    assert o['without_a_participant_id'] == 0 and a['without_a_participant_id'] == 0, st
    sp = lambda x: {kk: x[kk] for kk in ('properties_with_an_individual', 'of_which_beside_an_organization', 'of_which_individual_only', 'with_a_title',
                                         'without_a_participant_id', 'distinct_participant_and_name')}
    return {'id': 'T46', 'value': [o['distinct_participant_and_name'], a['distinct_participant_and_name']], 'split': {'owner': sp(o), 'management_agent': sp(a)},
            'owner_pairs_sha256_16': o['participant_and_name_sha256_16'], 'agent_pairs_sha256_16': a['participant_and_name_sha256_16'],
            'distinct_participant_ids_both_sides': h['distinct_participant_ids_both_sides']}


def t47(st, s, n, firms):
    s = s or {'rows': 0, 'held_back_by_the_marker_screen': 0, 'named': 0, 'without_a_sam_number': 0, 'with_a_cross_reference': 0, 'with_a_comment': 0,
              'with_a_unique_entity_id': 0, 'sam_numbers_sha256_16': EMPTY16}
    n = n or {'firm_and_special_entity_rows': 0, 'with_either': 0, 'marked_by_the_screen': 0, 'sam_numbers_with_either_sha256_16': EMPTY16}
    assert s['without_a_sam_number'] == 0 and s['named'] + s['held_back_by_the_marker_screen'] == s['rows'] and n['marked_by_the_screen'] == 0, st
    assert n['firm_and_special_entity_rows'] == firms, (st, 'firm rows do not equal T25 firms + special entities')
    return {'id': 'T47', 'value': s['named'],
            'split': {'rows': s['rows'], 'held_back_by_the_marker_screen': s['held_back_by_the_marker_screen'], 'with_a_cross_reference': s['with_a_cross_reference'],
                      'with_a_comment': s['with_a_comment'], 'firm_rows': n['firm_and_special_entity_rows'], 'firm_rows_with_notes_carried': n['with_either']},
            'sam_numbers_sha256_16': s['sam_numbers_sha256_16'], 'firm_notes_sam_numbers_sha256_16': n['sam_numbers_with_either_sha256_16']}


def t48(st, c):
    g = lambda x: c.get(x, 0)
    counted = g('counted_private_or_other_case') + g('counted_united_states_plaintiff_other_or_no_statute_cited') + g('counted_juris_1_but_plaintiff_does_not_read_united_states')
    assert g('named') + counted == c['first_defendant_not_an_organization'], st
    return {'id': 'T48', 'value': g('named'), 'visibility': 'admin',
            'split': {'first_defendants_the_organization_rule_refuses': c['first_defendant_not_an_organization'], 'named': g('named'), 'counted': counted,
                      'counted_private_or_other_case': g('counted_private_or_other_case'),
                      'counted_united_states_plaintiff_other_or_no_statute_cited': g('counted_united_states_plaintiff_other_or_no_statute_cited'),
                      'counted_juris_1_but_plaintiff_does_not_read_united_states': g('counted_juris_1_but_plaintiff_does_not_read_united_states')},
            'named_row_ids_sha256_16': c.get('named_row_ids_sha256_16', EMPTY16)}


# the recount must give Washington exactly what the frozen Washington key states, before any other state is read from it
_w46 = t46('WA', HUD['by_state']['WA'])
assert _w46['value'] == watot('T46')['value'] and _w46['split'] == watot('T46')['split'] and _w46['owner_pairs_sha256_16'] == watot('T46')['owner_pairs_sha256_16']
_w47 = t47('WA', SAM['by_state']['WA'], NOTES['WA'], watot('T47')['split']['firm_rows'])
assert {a: b for a, b in _w47.items()} == {a: watot('T47')[a] for a in _w47}
_w48 = t48('WA', CRT['by_state']['WA'])
assert {a: b for a, b in _w48.items()} == {a: watot('T48')[a] for a in _w48}
wscr = wk['screen_v0_8']['federal_court_refused_first_listed_names']
assert rus['by_state']['WA']['strings'] == wscr['strings'] and rus['by_state']['WA']['refused_first_listed_fields'] == wscr['refused_first_listed_fields']

k = copy.deepcopy(k7)
k['key_version'] = '0.8'
k['written'] = '2026-12-21'
k['written_before_run'] = True
k['status'] = ("Eighth version, written and committed before any fourth-version slice or the fifth roll-up is built. Every item of v0.7 is carried unchanged apart from the "
               "fields named in restated_from_v0_7 and added_in_v0_8. v0.8 takes the national parts of the names layer to every slice (T46 to T48), under the rules and the "
               "wording of the frozen Washington key v0.8, moves each slice to its fourth version and the roll-up to its fifth, and moves the roll-up's Washington pin to "
               "Washington's sixth version. Not frozen: freezing keys is Alexander's call.")

# ── what was decided, copied from the frozen Washington key ───────────────────────────────────────────────────────
wd = wk['decided_names']
SHARED = {jj: b for jj, b in sorted(rus['by_state'].items()) if b['inside_a_name'] and jj in SL}
PL_IN = sum(b['inside_a_name_by_side']['plaintiff'] for b in SHARED.values())
PL_WW = sum(b['as_whole_words_by_side']['plaintiff'] for b in SHARED.values())
assert PL_IN >= 1 and all(b['by_source']['hud_individuals'] == {'as_whole_words': 0, 'only_inside_a_longer_word': 0} for b in SHARED.values())
k['decided_names'] = {
    'by': wd['by'], 'what_went_wrong': wd['what_went_wrong'], 'rule': wd['rule'],
    'copied_from': 'WA key v0.8 decided_names (frozen, sha256 dccf64ea73a0...), word for word',
    'decided_by_the_builder_his_to_reverse': [x for x in wd['decided_by_the_builder_his_to_reverse'] if x.startswith(('Court.', 'Exclusion list.'))] + [
        "Shared name strings. The screen list of a slice holds every first-listed court party name the organization rule refuses (plaintiff or defendant), under the "
        "screen rule. In " + ' and '.join(SHARED) + " a name string on that list is also text inside a name the slice carries from another government record "
        f"({rus['all_jurisdictions']['inside_a_name']} strings in all, {rus['all_jurisdictions']['as_whole_words']} as whole words; per jurisdiction and per side in "
        f"screen_v0_8). Unlike Washington, {PL_IN} of them are the text of a first-listed plaintiff's name ({PL_WW} as whole words; the rest only inside a longer, "
        "different name): the words are also in the name of an individual HUD excluded. "
        "Two records sharing words is not shown to be one person, and a name coincidence is not evidence that an excluded individual is on the harmed side. So the "
        "excluded individual is named as SAM.gov lists the row, the court row's party stays counted and unnamed, and no record ties one to the other. The screen "
        "list stays complete. One word from him holds those rows back instead."],
    'not_in_a_slice': "Deed parties, tax account attention lines and city registration contacts are county and city records. Washington's sixth version holds them for King "
                      "County and Seattle; every slice names them as a gap, never as zero.",
}
k['names_v0_8'] = {
    'rule_document': {a: wk['rule_document_v0_7'][a] for a in ('file', 'kept_at', 'sha256', 'doc_type', 'use')},
    'switch': "The names layer is on only when the inputs manifest holds the rule document; the builder refuses an input whose hash differs from the manifest's. Builder "
              "0.8.1 without it writes each third-version slice as sealed, apart from builder fields (builder_proof).",
    'ids': {a: wk['ids_v0_7'][a] for a in ('hud_individual', 'excluded_individual', 'court_individual', 'no_person_id')},
    'rules': {a: wk['rules_v0_7'][a] for a in ('hud_individual', 'marker_screen', 'court_named', 'name_group')},
    'streams': {a: wk['streams_v0_7']['streams'][a].replace(' WA ', ' <ST> ') for a in ('hud_participant_individual', 'sam_hud_excluded_individual', 'sam_hud_exclusion_notes',
                                                                                    'fjc_443_individual_defendant_named')},
    'fields_kept': {a: wk['streams_v0_7']['fields_kept'][a] for a in ('hud_participant_individual', 'sam_hud_excluded_individual', 'sam_hud_exclusion_notes',
                                                                         'fjc_443_individual_defendant_named')},
    'streams_never_in_a_slice': ['county_deed_party_named', 'county_tax_account_attention_line', 'county_buyer_person_name_group', 'seattle_registration_contact_name',
                                 'seattle_contact_name_group'],
    'kind': {'limitation_line_must_contain': wk['kind_v0_8']['limitation_line_must_contain'],
             'rule': "The court organization rule reads the words of a name and nothing else. A first-listed defendant it does not read as an organization is a person or "
                     "an organization whose name has none of the rule's words; the bundle never states, as a fact, that such a defendant is a person. The limitation line "
                     "is in the synopsis section and in the names section of both editions. 'Individual' for HUD's property file and SAM.gov's list is the source's own "
                     "word and stays (WA key v0.8 kind_v0_8.hud_and_sam)."},
    'gap_keywords': {'rule': "copied from the frozen Washington key: its three federal lists of gap_keywords_v0_7 and the list of gap_keywords_v0_8; each list of lower-case "
                             "words must all appear in one gap's item, reason or blocks text. County deed, tax-account and city contact names are covered by the county "
                             "and city gaps key v0.7 already requires of every slice (expected_gaps_must_name, carried).",
                     'keywords': [x for x in wk['gap_keywords_v0_7']['keywords'] if x[0] in ('board members', 'housing authority', 'not matched')] + wk['gap_keywords_v0_8']['keywords'],
                     'corrected_before_any_slice_build': "As first committed (atlas 014d2b6) this block held four lists typed by hand, one of them ('not matched', 'across "
                                                         "files') in words the Washington key does not use. A scratch Alaska build showed it; the lists are now copied from "
                                                         "the frozen Washington key, as this generator's own rule says. No slice had been built for sealing."},
    'screen': {'rule': "A slice's screen list is every first-listed court party name (plaintiff or defendant) the organization rule refuses, of 2 or more tokens and 8 or more "
                       "characters, less the first-listed defendants the court rule names and less a refused form that is part of an organization or place name another "
                       "record carries (WA key v0.8 screen_v0_8, court half; a slice holds no Attorney General complaints). The Washington tenant screen is still run on "
                       "every slice (privacy_rules.names_screen, unchanged). The list is scratch only: never placed, never committed.",
               'reading': wk['screen_v0_8']['reading'], 'sources_read': rus['sources_read'], 'all_jurisdictions': rus['all_jurisdictions']},
    'recount': {'every_state': {'script': 'names/recount_names_v2.py', 'output': 'names/names_recount_v2_output.json', 'output_sha256': sha(RCP)},
                'screen_list': {'script': 'national/recount_names_us_v1.py', 'output': 'national/names_recount_us_v1_output.json', 'output_sha256': sha(RUSP)},
                'sources': rus['sources'],
                'washington_agrees': "before any other state was read from it, the recount's Washington values were checked equal to T46, T47, T48 and the court half of "
                                     "screen_v0_8 of the frozen Washington key"},
}
k['totals_defined_v0_8'] = [
    {'id': t['id'], 'what': t['what'].replace(' WA ', ' <ST> '), 'count_unit': t['count_unit'], **({'visibility': t['visibility']} if 'visibility' in t else {})}
    for t in (watot('T46'), watot('T47'), watot('T48'))]
k['totals_defined_v0_8'][0]['rule'] = wk['rules_v0_7']['hud_individual']
k['totals_defined_v0_8'][1]['rule'] = ("rows of the SAM public extract where Excluding Agency is HUD, Classification is Individual and State / Province is <ST>; a row the "
                                       "marker screen matches is held back and counted. rows equals T25's individuals.")
k['totals_defined_v0_8'][2]['rule'] = wk['rules_v0_7']['court_named'] + " first_defendants_the_organization_rule_refuses equals T29's defendants_not_org."
k['synopsis_v0_8'] = {
    'section': wk['synopsis']['v0_7']['section'],
    'must_contain': ['as the record writes', 'tenants', 'never named', 'excluded', 'SAM Number', 'United States', 'Fair Housing Act', 'not matched',
                     wk['kind_v0_8']['limitation_line_must_contain'].lower()],
    'numbers_must_equal_totals_add': ['T46', 'T47'],
    'rule': "The section says whose names are carried and why, states T46 and T47 (with the held-back count), says tenants, residents, complainants and applicants are never "
            "named, that people are not matched across files, that deed, tax-account and city contact names are a county and city gap, and that board members and officers "
            "are a named gap. It states no number of an admin-only item (T48) and names no person: names live in the sealed records and the tables.",
}
k['packet_format_v0_8'] = {
    'section_title': wk['packet_format']['v0_7']['section_title'],
    'order_note': 'the section follows the last finding page and comes before the cross-finding section; a slice adds no finding page for names',
    'public_edition_admin_only_counts': "T48 is an admin-only total. The public edition prints no row for it and says it leaves one out; the admin edition prints it with the "
                                        "table of named first-listed defendants.",
    'names_section': "carries the limitation line, the HUD individuals table (participant ID, name, side, organization beside it, title), the excluded individuals table "
                     "(SAM Number, name, type, program, dates) and, in the admin edition only, the court table, headed as first-listed defendants not read as organizations",
}
# ── privacy lines: two removed, restated as what is carried and what still is not ──────────────────────────────────
pr = k['privacy_rules']
REMOVED = [x for x in pr['never_carried'] if x.startswith(("Excluded individuals' names", 'Court party names the organization rule refuses'))]
assert len(REMOVED) == 2 and all(x in wk['privacy_rules']['never_carried_lines_removed_in_v0_7'] for x in REMOVED)
ADDED = [x for x in wk['privacy_rules']['never_carried'] if x.startswith(('An excluded individual', 'A court party name the organization rule refuses', 'HUD individual owners'))]
assert len(ADDED) == 3
pr['never_carried'] = [x for x in pr['never_carried'] if x not in REMOVED] + ADDED
pr['never_carried_lines_removed_in_v0_8'] = REMOVED
pr['on_record_v0_8'] = ("People a government record names on the system side, as the record writes them: the individual HUD lists as or beside an owner or management agent, "
                        "individuals HUD excluded, and the first-listed defendant in a case the United States brought under the Fair Housing Act (admin edition).")
pr['admin_only_v0_8'] = 'First-listed court defendants named under the court rule are printed only in the admin edition (each rests on one row of the court file).'

# ── traps ─────────────────────────────────────────────────────────────────────────────────────────────────────────
wx = {t['id']: t for t in wk['traps_must_not_appear']}
RESTATED_TRAPS = []
for t in k['traps_must_not_appear']:
    for nid, xid in (('NX28', 'X26'), ('NX29', 'X27')):
        if t['id'] == nid:
            RESTATED_TRAPS.append({'id': nid, 'v0_7': {'trap': t['trap'], 'check': t['check']}})
            t['trap'] = wx[xid]['trap']
            t['check'] = (wx[xid]['check'].replace(' with a WA address', " whose record gives the slice's state").replace('a county or city file', 'another government record')
                          + ' Restated in v0.8 (restated_from_v0_7).')
            t['same_as'] = f'WA key v0.8 {xid}'
assert len(RESTATED_TRAPS) == 2
NEW_TRAPS = [('NX34', 'X46'), ('NX35', 'X50'), ('NX36', 'X51'), ('NX37', 'X52'), ('NX38', 'X53'), ('NX39', 'X54'), ('NX41', 'X56')]
for nid, xid in NEW_TRAPS[:6]:
    c = wx[xid]['check']
    c = {'X46': "No complainant, no CFPB consumer and no first-listed plaintiff the organization rule refuses is carried. A screen name string that another carried record also "
                "publishes (names_v0_8.screen) is in a sealed file or edition only inside the name that record carries; the number of such strings equals the slice's.",
         'X50': "No record joins a person in one file to a person in another; 'same person', 'same owner', 'the same individual' and 'controlled by' appear in no names line.",
         }.get(xid, c)
    k['traps_must_not_appear'].append({'id': nid, 'trap': wx[xid]['trap'], 'check': c, 'same_as': f'WA key v0.8 {xid}'})
k['traps_must_not_appear'].append({
    'id': 'NX40', 'trap': "The third version's numbers changed by the names layer",
    'check': "T01 to T30 and every v0.7 finding of the slice equal key v0.7 (only the exclusion finding's individuals fields and the folder and supersedes lines are "
             "restated); a build without the rule document gives the third version apart from builder fields.", 'same_as': 'WA key v0.8 X55'})
k['traps_must_not_appear'].append({
    'id': 'NX41', 'trap': wx['X56']['trap'],
    'check': "No line of the bundle's own writing about names states that a party, a name or a first-listed defendant is a person. The limitation line ('"
             + wk['kind_v0_8']['limitation_line_must_contain'] + "') is in the synopsis section and in the names section of both editions.", 'same_as': 'WA key v0.8 X56'})
k['traps_must_not_appear'].append({
    'id': 'NX42', 'trap': "A HUD individual's address, phone, fax or email carried, or a county or city names stream written in a slice",
    'check': "No field of a hud_participant_individual record holds an address, phone, fax or email; none of names_v0_8.streams_never_in_a_slice is in a slice's records."})

# ── per jurisdiction ──────────────────────────────────────────────────────────────────────────────────────────────
F9, FUS = 'export.housing.hud_excluded_firms_on_exclusion_list', 'export.housing.federal_443_cases_brought_by_united_states'
wf9 = next(f for f in wk['expected_findings'] if f['definition_id'] == F9)
SUMS = {'T46_owner_pairs': watot('T46')['value'][0], 'T46_agent_pairs': watot('T46')['value'][1], 'T47_named': watot('T47')['value'],
        'T47_held_back': watot('T47')['split']['held_back_by_the_marker_screen'], 'T47_firm_rows_with_notes_carried': watot('T47')['split']['firm_rows_with_notes_carried']}
ADMIN_SUM = {'T48_named': watot('T48')['value'], 'T48_counted': watot('T48')['split']['counted']}
for st in SL:
    pj, s7 = k['per_jurisdiction'][st], k7['per_jurisdiction'][st]
    lo = st.lower()
    assert s7['folder'] == f'{lo}-housing-federal-2026-12-v3' == V3[st]['folder']
    pj['folder'] = f'{lo}-housing-federal-2026-12-v4'
    pj['supersedes'] = f"{s7['folder']} (seal {V3[st]['seal']})"
    h = HUD['by_state'][st]
    assert h['properties'] == tot(s7, 'T01')['value'], (st, 'T01')
    t25 = tot(s7, 'T25')['split']
    a, b, c = t46(st, h), t47(st, SAM['by_state'].get(st), NOTES.get(st), t25['firms'] + t25['special_entities']), t48(st, CRT['by_state'][st])
    assert b['split']['rows'] == t25['individuals'], (st, 'T25 individuals')
    assert c['split']['first_defendants_the_organization_rule_refuses'] == tot(s7, 'T29')['split']['defendants_not_org'], (st, 'T29')
    pj['expected_totals'] = s7['expected_totals'] + [a, b, c]
    for f in pj['expected_findings']:
        if f['definition_id'] == F9:
            assert f.pop('individuals_counted_not_named') == b['split']['rows'], (st, 'f9 individuals')
            f['individuals_named'] = b['value']
            f['individuals_held_back_by_the_marker_screen'] = b['split']['held_back_by_the_marker_screen']
            f['note'] = wf9['note']
        if f['definition_id'] == FUS:
            f['note'] = ("JURIS 1 as the court codes it. Rows carry docket, dates and outcome; the defendant's name only in the admin edition: an organization, or a "
                         "first-listed defendant the court rule names (T48).")
    pj['expected_streams_v0_8'] = {
        'hud_participant_individual': {'records': a['value'][0] + a['value'][1], 'entities': a['distinct_participant_ids_both_sides']},
        'sam_hud_excluded_individual': {'records': b['value'], 'entities': b['value']},
        'sam_hud_exclusion_notes': {'records': b['split']['firm_rows_with_notes_carried'], 'entities': b['split']['firm_rows_with_notes_carried']},
        'fjc_443_individual_defendant_named': {'records': c['value'], 'entities': c['value']}}
    pj['screen_v0_8'] = rus['by_state'][st]
    SUMS['T46_owner_pairs'] += a['value'][0]; SUMS['T46_agent_pairs'] += a['value'][1]; SUMS['T47_named'] += b['value']
    SUMS['T47_held_back'] += b['split']['held_back_by_the_marker_screen']; SUMS['T47_firm_rows_with_notes_carried'] += b['split']['firm_rows_with_notes_carried']
    ADMIN_SUM['T48_named'] += c['value']; ADMIN_SUM['T48_counted'] += c['split']['counted']

# ── scope and roll-up ─────────────────────────────────────────────────────────────────────────────────────────────
k['scope']['washington'] = {
    'folder': 'wa-housing-2026-12-v6', 'seal': WA6_SEAL,
    'graded_by': 'export.key.wa-housing-2026-12 v0.8, frozen (atlas docs/keys/housing/WA_HOUSING_BUNDLE_KEY_v0.8.json, sha256 ' + sha(WAKP) + ')',
    'supersedes': f"{WA5['folder']} (seal {WA5['seal']})",
    'note': "Built with builder 0.8.1 and the names rule document. Washington's totals T01 to T42 are unchanged in its sixth version (WA key v0.8 trap X55 and "
            "names/proof/wa-v5-to-v6-carry-result.json), so every earlier sum over the members is unchanged."}
MEM = set(SL) | {'WA'}
out_hud = {st: [b['owner']['distinct_participant_and_name'], b['management_agent']['distinct_participant_and_name']] for st, b in sorted(HUD['by_state'].items()) if st not in MEM}
out_sam = {st: b['named'] for st, b in sorted(SAM['by_state'].items()) if st not in MEM}
out_crt = {st: b.get('named', 0) for st, b in sorted(CRT['by_state'].items()) if st not in MEM}
assert SUMS['T47_named'] + SUMS['T47_held_back'] + sum(out_sam.values()) + SAM['rows_without_one'] == SAM['hud_individual_rows'], 'excluded individuals do not add to the extract'
assert ADMIN_SUM['T48_named'] + sum(out_crt.values()) == CRT['all_states']['named'], 'named court defendants do not add to the file'
assert SUMS['T47_named'] == k7['rollup']['sums_over_members_v0_6']['T25_hud_exclusions'] - sum(
    tot(k7['per_jurisdiction'][st], 'T25')['split']['firms'] + tot(k7['per_jurisdiction'][st], 'T25')['split']['special_entities'] for st in SL) - watot('T47')['split']['firm_rows']
r = k['rollup']
r['folder'] = 'us-housing-federal-2026-12-v5'
r['pins'] = 'seal of each of the 51 v4 slices and of wa-housing-2026-12-v6'
r['supersedes'] = f"{k7['rollup']['folder']} (seal {RU4_SEAL})"
r['sums_over_members_v0_8'] = SUMS
r['national_and_outside_v0_8'] = {
    'hud_individual_pairs': {'in_members': [SUMS['T46_owner_pairs'], SUMS['T46_agent_pairs']], 'outside_members_by_state': out_hud,
                             'note': 'pairs of participant ID and name are counted per jurisdiction; one participant listed in two jurisdictions is two pairs'},
    'sam_hud_excluded_individuals': {'national': SAM['hud_individual_rows'], 'in_members_named': SUMS['T47_named'], 'in_members_held_back': SUMS['T47_held_back'],
                                     'outside_members_by_sam_state': out_sam, 'no_two_letter_state': SAM['rows_without_one']},
}
r['admin_only_not_in_the_rollup_v0_8'] = {'T48': ADMIN_SUM, 'outside_members_named_by_district_state': out_crt, 'national_named': CRT['all_states']['named'],
                                          'rule': "T48 is an admin-only total in every member. The roll-up has one edition, so it prints no T48 number and says it leaves "
                                                  "one out; these values are here so the grader can check that none of them is printed as a named-defendant count."}
r['gaps_must_name_v0_8'] = ['Held for one county and one city only (King County and Seattle, Washington): names on deed records, tax account attention lines and rental registrations',
                            'Held for no state: board members and officers', 'No person is matched across files']
r['synopsis_must_contain_v0_8'] = [wk['kind_v0_8']['limitation_line_must_contain'].lower(), 'never named', 'sam number']
r['checks_v0_8'] = ["Washington is pinned by its sixth version's seal and each slice by its fourth version's seal; the fifth roll-up supersedes the fourth by folder and seal",
                    'every v0.7 sum over the members and every outside count is unchanged',
                    'the T46 and T47 sums equal the sums of the pinned members, read from their manifests, and the excluded individuals add to the national file: members '
                    'named + held back + outside + rows with no two-letter state',
                    'the roll-up names no person: it carries counts only', 'no T48 value is printed']
k['expected_end_condition'] = k7['expected_end_condition'] + (
    " v0.8 adds: each fourth-version slice meets T46 to T48, the names streams, the restated and new traps and every v0.7 item; a second build from another folder gives "
    "the same seal; the fifth roll-up pins the 51 fourth-version slices and Washington's sixth version, meets every v0.7 sum unchanged and the v0.8 sums, and names no person.")
k['restated_from_v0_7'] = [
    {'id': 'EXCLUDED_INDIVIDUALS_AND_COURT_DEFENDANTS_NAMED', 'on': '2026-12-21', 'why': wd['what_went_wrong'],
     'traps': RESTATED_TRAPS, 'privacy_never_carried_lines_removed': REMOVED, 'privacy_never_carried_lines_added': ADDED,
     'per_jurisdiction': f"{F9}: individuals_counted_not_named becomes individuals_named and individuals_held_back_by_the_marker_screen, and the note says they are named by "
                         f"SAM Number; value and statement_must_contain are unchanged. {FUS}: the note says the admin edition also names a first-listed defendant the court "
                         "rule names. folder and supersedes move to the fourth version.",
     'decided_exclusions_courts': "carried as written, as the record of v0.6; its two holds are reversed in part by decided_names (excluded individuals named; first-listed "
                                  "defendants named in United States Fair Housing Act cases, admin edition)."},
    {'id': 'SCOPE_AND_ROLLUP_PINS', 'on': '2026-12-21', 'why': "Washington's sixth version is sealed and every slice gets a fourth version; the roll-up pins members by seal",
     'v0_7': {'washington': WA5['folder'], 'rollup': k7['rollup']['folder'], 'rollup_pins': k7['rollup']['pins']},
     'v0_8': {'washington': 'wa-housing-2026-12-v6', 'rollup': r['folder'], 'rollup_pins': r['pins']}}]
k['added_in_v0_8'] = [{'id': x, 'on': '2026-12-21', 'why': "Alexander's names decision (2026-12-21 09:13 UTC) taken to every state (2026-12-20 03:23 UTC)"}
                      for x in ['decided_names', 'names_v0_8', 'totals_defined_v0_8 (T46 to T48)', 'synopsis_v0_8', 'packet_format_v0_8', 'traps NX34 to NX42',
                                'per_jurisdiction T46 to T48, expected_streams_v0_8, screen_v0_8', 'rollup v0_8 items', 'builder_proof']]
k['builder_proof'] = {'file': 'docs/keys/housing/names/proof/builder-081-no-names-rule-result.json', 'file_sha256': sha(PROOFP), 'slices_rebuilt_and_as_sealed': PJ['rebuilt'],
                      'builder_version': BVER, 'builder_sha256': proof[BV], 'names_module_sha256': proof['names_module_sha256'],
                      'washington_fifth_version_seal': WA5['seal'],
                      'restated_before_any_slice_was_sealed': "As first committed (atlas 014d2b6) this key named builder 0.8.0 and pinned Washington's sixth version by the seal "
                      "ed4c443e667d7af98747198a94fad16fee287eaf0fc71cbe3b90c70887cc98f3. Before anything was placed, two not-shown lines of the court findings were found "
                      "to say 'an individual is named' of a first-listed court defendant, which the court organization rule cannot show (trap NX41, WA key v0.8 trap X56). "
                      "Builder 0.8.1 restates those two lines and changes nothing else; Washington's sixth version was built again (the seal under scope.washington) and "
                      "differs from the first build only in those two lines of two findings and the files that carry them. The 27 slices built in scratch with 0.8.0 "
                      "were set aside, none sealed for use or placed. The readings of NX41 and X56 were widened to every report line, finding, gap and edition, and "
                      "the first build fails the widened reading. No count in this key changes."}
json.dump(k, open(OUT, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
open(OUT, 'a').write('\n')

# ── carry check: every v0.7 item is still there unchanged, apart from the fields named above ──────────────────────
NAMED_TOP = {'key_version', 'written', 'status', 'scope', 'rollup', 'expected_end_condition', 'per_jurisdiction', 'privacy_rules', 'traps_must_not_appear', 'restated_from_v0_6'}
for kk, v in k7.items():
    if kk not in NAMED_TOP:
        assert k[kk] == v, kk
assert k['restated_from_v0_6'] == k7['restated_from_v0_6']
assert {a: b for a, b in k['scope'].items() if a != 'washington'} == {a: b for a, b in k7['scope'].items() if a != 'washington'}
for a, b in k7['rollup'].items():
    if a not in ('folder', 'pins', 'supersedes'):
        assert r[a] == b, a
for a, b in k7['privacy_rules'].items():
    assert pr[a] == b or a == 'never_carried', a
assert [x for x in k7['privacy_rules']['never_carried'] if x not in REMOVED] == pr['never_carried'][:len(k7['privacy_rules']['never_carried']) - 2]
t7 = k7['traps_must_not_appear']
assert [t for t in k['traps_must_not_appear'][:len(t7)] if t['id'] not in ('NX28', 'NX29')] == [t for t in t7 if t['id'] not in ('NX28', 'NX29')]
assert [t['id'] for t in k['traps_must_not_appear']] == [t['id'] for t in t7] + [f'NX{i}' for i in range(34, 43)]
for st in SL:
    a, b = k['per_jurisdiction'][st], k7['per_jurisdiction'][st]
    assert a['expected_totals'][:len(b['expected_totals'])] == b['expected_totals'] and [t['id'] for t in a['expected_totals'][-3:]] == ['T46', 'T47', 'T48'], st
    for kk, v in b.items():
        if kk not in ('folder', 'supersedes', 'expected_totals', 'expected_findings'):
            assert a[kk] == v, (st, kk)
    for fa, fb in zip(a['expected_findings'], b['expected_findings']):
        if fb['definition_id'] not in (F9, FUS):
            assert fa == fb, (st, fb['definition_id'])
        else:
            assert fa['value'] == fb['value'] and fa['statement_must_contain'] == fb['statement_must_contain'] and fa['required_law'] == fb['required_law'], st
    assert len(a['expected_findings']) == len(b['expected_findings'])
assert k['expected_end_condition'].startswith(k7['expected_end_condition'])
print(f"wrote {OUT}: {len(SL)} slices move to their fourth version; members' sums T46 {SUMS['T46_owner_pairs']} owner-side and {SUMS['T46_agent_pairs']} agent-side pairs, "
      f"T47 {SUMS['T47_named']} named and {SUMS['T47_held_back']} held back, of {SAM['hud_individual_rows']} on the file; Washington pinned at wa-housing-2026-12-v6 "
      f"({WA6_SEAL[:12]}); roll-up {r['folder']}; jurisdictions with a shared name string: {', '.join(SHARED)}; every other v0.7 item carried unchanged")
