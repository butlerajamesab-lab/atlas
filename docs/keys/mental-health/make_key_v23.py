#!/usr/bin/env python3
"""Writes WA_MENTAL_HEALTH_BUNDLE_KEY v0.23 from key v0.22, recount v23 and the sealed v17 bundle. No count is typed by hand:
every count comes from key_recount_v23.py's output (read straight from the DSHS lists saved unchanged on 2026-12-20) or from
the v17 bundle's own sealed files. Every rule text is cut from the saved law pages by its opening and closing words, and the
key keeps the exact text so the build must quote it word for word.

v18 changes one thing: the residential settings that DSHS lists with a behavior support contract or as an enhanced services
facility become their own population in a new explorer spine, 'residential_support', beside the 33-hospital CCN roster and
never added to it: the 17 enhanced services facilities on DSHS's locator, the adult family homes whose contract list holds
'Expanded Community Services' and the assisted living facilities whose contract list holds 'Assisted Living Services ECS'
(one record per license). No setting is joined to a hospital: DSHS license numbers are not CMS hospital numbers, and no
listed street address equals a roster hospital's address key, so the spine holds no link rows.
Why: Alexander's wider-roster direction (2026-12-20 03:17 UTC: one layer per version; the DSHS homes among them) and his rule
that WA is the proof set (03:23 UTC). Format agreed with the Prism lane (2026-12-20 13:37 UTC): spine id residential_support,
ids dshs:<esf|afh|alf>:<license>, FacilityName as DSHS lists it, contact names, telephone and fax left out, the words
"contract means may serve, not how many do" printed, no CCN join; 13:58 UTC: the enhanced services facility that shows no
license number stays public, its id basis stated.
Usage: python3 -I make_key_v23.py <key v0.22> <recount v23 output> <v17 bundle dir> <DSHS input folder> <out.json>
"""
import hashlib, html, itertools, json, os, re, sys
K = json.load(open(sys.argv[1])); R = json.load(open(sys.argv[2])); B17 = sys.argv[3]; IN = sys.argv[4]
assert K['key_version'] == '0.22'
sha_f = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
sha_s = lambda s: hashlib.sha256(s.encode('utf-8')).hexdigest()
f = lambda v: f'{v:,}'
meta = json.load(open(os.path.join(B17, 'export_meta.json')))
assert meta['seal'] == R['v17_seal'] == '4cf59a5cbda1fccd3c87c511798ea5820620c9ff33060c62bae51d524f722f28'
man = json.load(open(os.path.join(B17, 'manifest.json')))
T = {t['id']: t['value'] for t in man['totals']}
assert [t['id'] for t in man['totals']][-1] == 'T71' and len(man['totals']) == 71
# recount sanity: one record per license, the two contract overlaps nested, no address match, no id already in v17
assert R['population_total'] == sum(R['population_by_type'].values()) == R['esf_listed'] + R['afh_ecs'] + R['alf_ecs']
assert not R['afh_sbs_without_ecs'] and not R['alf_css_without_ecs'] and not R['address_matches_to_roster_hospitals']
assert not R['population_ids_already_entities_in_v17'] and R['alf_ecs_label_variants'] == ['Assisted Living Services ECS']
assert R['esf_with_license_number_shown'] + len(R['esf_without_license_number']) == R['esf_listed']
assert R['afh_rows'] == R['afh_licenses'] and R['alf_rows'] == R['alf_licenses'] + len(R['alf_duplicate_license_rows'])


def markup_text(path):
    """The builder's own rule (bundle_core.markup_text): tags removed, entities unescaped, whitespace collapsed."""
    s = open(path, encoding='utf-8', errors='replace').read()
    return ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', s)).split())


def cut(text, start, end):
    """The text from the opening words to the closing words, both included; each must occur exactly once."""
    assert text.count(start) == 1 and text.count(end) == 1, (start, end)
    i, j = text.index(start), text.index(end) + len(end)
    assert i < j
    return text[i:j]


P = lambda *a: os.path.join(IN, *a)
FS = R['files_sha256']
DOCS = {
    'afh': {'file': 'afh_all_counties_2026-12-20.csv', 'path': P('dshs', 'afh_all_counties_2026-12-20.csv'), 'doc_type': 'agency_lookup_csv',
            'source_url': 'https://fortress.wa.gov/dshs/adsaapps/lookup/AFHAdvResults.aspx',
            'release': 'DSHS adult family home lookup, search by county (every county), CSV output, read 2026-12-20'},
    'alf': {'file': 'alf_all_counties_2026-12-20.csv', 'path': P('dshs', 'alf_all_counties_2026-12-20.csv'), 'doc_type': 'agency_lookup_csv',
            'source_url': 'https://fortress.wa.gov/dshs/adsaapps/lookup/BHAdvResults.aspx',
            'release': 'DSHS assisted living facility lookup, search by county (every county), CSV output, read 2026-12-20'},
    'esf': {'file': 'esf_locator_2026-12-20.html', 'path': P('dshs', 'esf_locator_2026-12-20.html'), 'doc_type': 'agency_web_page',
            'source_url': 'https://fortress.wa.gov/dshs/adsaapps/lookup/ESFLookup.aspx',
            'release': 'DSHS Enhanced Services Facilities Locator as served 2026-12-20'},
    'contracts': {'file': 'residential-ltc-specialty-contracts_2026-12-20.html', 'path': P('dshs', 'residential-ltc-specialty-contracts_2026-12-20.html'),
                  'doc_type': 'agency_web_page', 'source_url': 'https://www.dshs.wa.gov/residential-long-term-care-facilities-specialty-contracts',
                  'release': 'DSHS page "Residential Long-Term Care Facilities Specialty Contracts" as served 2026-12-20'},
    'rcw70.97.010': {'file': 'rcw_70.97.010.html', 'path': P('law', 'rcw_70.97.010.html'), 'doc_type': 'state_statute_html',
                     'source_url': 'https://app.leg.wa.gov/RCW/default.aspx?cite=70.97.010', 'release': 'RCW as served 2026-12-20'},
    'wac388-106-0336': {'file': 'wac_388-106-0336.html', 'path': P('law', 'wac_388-106-0336.html'), 'doc_type': 'state_rule_html',
                        'source_url': 'https://app.leg.wa.gov/WAC/default.aspx?cite=388-106-0336', 'release': 'WAC as served 2026-12-20'},
    'wac388-106-0338': {'file': 'wac_388-106-0338.html', 'path': P('law', 'wac_388-106-0338.html'), 'doc_type': 'state_rule_html',
                        'source_url': 'https://app.leg.wa.gov/WAC/default.aspx?cite=388-106-0338', 'release': 'WAC as served 2026-12-20'}}
DSHS = 'Washington State Department of Social and Health Services'
WALEG = 'Washington State Legislature (app.leg.wa.gov)'
for k, v in DOCS.items():
    v['doc_id'] = sha_f(v['path'])
    v['source_party'] = WALEG if k.startswith(('rcw', 'wac')) else DSHS
    v['read_at_date'] = '2026-12-20'
    if v['file'] in FS:
        assert FS[v['file']] == v['doc_id'], k
docs17 = json.load(open(os.path.join(B17, 'data', 'documents.json')))
assert not ({v['doc_id'] for v in DOCS.values()} & {x['doc_id'] for x in docs17})

# law rows: cut from the saved pages, kept word for word
TX = {k: markup_text(DOCS[k]['path']) for k in ('rcw70.97.010', 'wac388-106-0336', 'wac388-106-0338', 'contracts')}
READ = 'app.leg.wa.gov, read 2026-12-20'
LAW = [
    ('WAC 388-106-0336(1)', 'wac388-106-0336', 'opening words and subsection (1)',
     cut(TX['wac388-106-0336'], 'You may receive the following services under the residential support waiver:', 'Coordination and collaboration with a contracted behavior support provider; (2)')[:-4]),
    ('WAC 388-106-0336(2)', 'wac388-106-0336', 'subsection (2)',
     cut(TX['wac388-106-0336'], '(2) Adult family homes with a specialized behavior support contract', 'six to eight hours a day of individualized staff time;')),
    ('WAC 388-106-0336(3)', 'wac388-106-0336', 'subsection (3)',
     cut(TX['wac388-106-0336'], '(3) Assisted living facilities with a community stability support contract', 'On-site staffing ratios and professional staffing as described in the contract;')),
    ('WAC 388-106-0336(4)', 'wac388-106-0336', 'subsection (4)',
     cut(TX['wac388-106-0336'], '(4) Enhanced services facilities that will provide:', 'as described in WAC 388-107-0230 through 388-107-0270 ;')),
    ('WAC 388-106-0338(1)', 'wac388-106-0338', 'subsection (1), criteria (a) to (g)',
     cut(TX['wac388-106-0338'], '(1) You are eligible for services funded by the residential support waiver if', 'supervision, and behavioral supports to adults with challenging behaviors.')),
    ('RCW 70.97.010(5)', 'rcw70.97.010', 'subsection (5)',
     cut(TX['rcw70.97.010'], '(5) "Enhanced services facility" means', 'for whom acute inpatient treatment is not medically necessary.')),
    ('RCW 70.97.010(6)', 'rcw70.97.010', 'subsection (6)',
     cut(TX['rcw70.97.010'], '(6) "Expanded community services program" means', 'at risk for hospitalization at state hospital geriatric units.'))]
assert LAW[0][3].endswith('behavior support provider;') and '(2)' not in LAW[0][3]
for c, _, _, q in LAW:
    assert c not in K['expected_law'], c
ESFQ = cut(TX['contracts'], 'ESFs only accept clients discharging', 'clients on the State hospital waiting list.')
assert ESFQ == 'ESFs only accept clients discharging from Western or Eastern State Psychiatric hospitals and clients on the State hospital waiting list.'

STREAMS = {'esf': 'dshs_esf_listed', 'afh': 'dshs_afh_ecs_contract', 'alf': 'dshs_alf_ecs_contract'}
LABEL = 'listed_by_dshs'
UNIT = 'settings that DSHS lists with a behavior support contract or as an enhanced services facility'
HEAD = '## DSHS residential settings with behavior support contracts, a separate population (T72 to T77)'
PT, BT = R['population_total'], R['population_by_type']
NEW = PT
UNNUM = R['esf_without_license_number']
assert len(UNNUM) == 1 and UNNUM[0]['id'].startswith('dshs:esf:unnumbered:')

K['key_version'] = '0.23'
K['written'] = '2026-12-20, before any v18 builder change'
K['written_before_run'] = True
K['status'] = ('Answer key v0.23 for the WA mental-health facilities bundle, written before any v18 builder change. v18 changes one thing: '
               f'the {f(PT)} residential settings that DSHS lists with a behavior support contract or as an enhanced services facility '
               f"({BT['esf']} enhanced services facilities, {f(BT['afh'])} adult family homes and {BT['alf']} assisted living facilities with an expanded "
               "community services contract) become their own population in a new explorer spine, 'residential_support', beside the 33-hospital CCN "
               'roster and never added to it. No setting is joined to a hospital (no official ID is shared and no listed address matches), so the spine '
               'holds no link rows. What each contract covers and who may be served are quoted from WAC 388-106-0336 and 0338 and RCW 70.97.010. Every '
               'v17 record, quote, finding, law row and total T01 to T71 stays as sealed.')
K['expected_totals'] += [
    {'id': 'T72', 'what': (f'Settings that DSHS lists with a behavior support contract or as an enhanced services facility (DSHS lists read 2026-12-20), a '
                           'separate population, never added to the roster or to any other population: settings / enhanced services facilities on the DSHS '
                           "locator / adult family homes whose contract list holds 'Expanded Community Services' / assisted living facilities whose contract "
                           "list holds 'Assisted Living Services ECS' (one record per license)"),
     'value': [PT, BT['esf'], BT['afh'], BT['alf']], 'count_unit': 'settings (DSHS listing or license)'},
    {'id': 'T73', 'what': ("Of T72: adult family homes whose contract list also holds 'Specialized Behavior Support' / assisted living facilities whose "
                           "contract list also holds 'Community Stability Supports' (each also counted in T72, never added to it)"),
     'value': [R['afh_sbs'], R['alf_css']], 'count_unit': 'settings (DSHS license)'},
    {'id': 'T74', 'what': ('Licensed beds as DSHS lists them (LicensedBedCount): T72 adult family homes / of them the T73 adult family homes / T72 assisted '
                           'living facilities; every licensed bed of the setting, not beds set aside for a contract; the enhanced services facility locator '
                           'lists no bed count'),
     'value': [R['afh_ecs_beds'], R['afh_sbs_beds'], R['alf_ecs_beds']], 'count_unit': 'licensed beds'},
    {'id': 'T75', 'what': ('Context, not a population: open adult family home licenses on the DSHS lookup / of them listing the mental health specialty '
                           '(SpecialityCode SPMI) / assisted living facility licenses on the DSHS lookup (one license listed on two identical rows is counted once)'),
     'value': [R['afh_licenses'], R['afh_with_mental_health_specialty'], R['alf_licenses']], 'count_unit': 'licenses (DSHS)'},
    {'id': 'T76', 'what': ('Enhanced services facilities on the DSHS locator: with a license number shown (its reports link) / with none shown (id made from '
                           'the name, street and city as listed)'),
     'value': [R['esf_with_license_number_shown'], len(UNNUM)], 'count_unit': 'settings (DSHS listing)'},
    {'id': 'T77', 'what': ('Explorer files (residential_support spine): link rows / links to a roster hospital by an official ID / T72 settings whose listed '
                           "street address equals a roster hospital's address key"),
     'value': [0, 0, len(R['address_matches_to_roster_hospitals'])], 'count_unit': 'rows; links; settings'}]
K['expected_law'] += [c for c, _, _, _ in LAW]
NEWGAP = ('How many residents each DSHS-contracted setting serves under these contracts, and which contracts are in use: the DSHS lists name the '
          'contract types a setting holds, not residents or use')
K['expected_gaps_must_name'] += [NEWGAP]
K['gap_keywords_v23'] = {'id': 'dshsuse', 'keywords': ['dshs lists', 'residents'], 'note': 'grader GAPKW entry added with key v0.23, before the v18 build'}
K['x92_rule_v23'] = ("X92's gap clause also leaves out v18's new gap (the gap matched by gap_keywords_v23), as key v0.21 left out v17's")
K['spines_without_rows_v23'] = ['residential_support']
K['x62_rule_v23'] = ("X62 compares the spine ids found in spine.json with spine_order less spines_without_rows_v23: a spine that holds a population "
                     'and no link rows is declared in the slim index (rows 0) and has no row in spine.json')

SL = K['slice']
SL['spine_order'] = SL['spine_order'] + ['residential_support']
VE = SL['visibility_expected']
VE['quotes'] = {'public': VE['quotes']['public'] + len(LAW) + 1, 'admin': VE['quotes']['admin']}
VE['per_spine']['residential_support'] = {'public': 0, 'admin': 0}
RB = SL['records']
RB['record_count'] += NEW
RB['added_after_v6'] = RB.get('added_after_v6', []) + [STREAMS['esf'], STREAMS['afh'], STREAMS['alf']]
RB['rule'] += (f"; from key v0.23 also the {NEW} records of {', '.join(STREAMS.values())} (v18), which are not v6 records either")
fk = R['fields_kept']
SL['spines']['residential_support'] = {
    'spine_id': 'residential_support', 'streams': STREAMS, 'record_label': LABEL,
    'population_total': PT, 'population_unit': UNIT, 'population_by_type': BT,
    'population_id_basis': ('the DSHS license number as listed, dshs:<esf|afh|alf>:<license>; one enhanced services facility shows no license number, '
                            'so its id is dshs:esf:unnumbered: and the first 12 hex of the sha256 of its name, street and city as listed'),
    'population_ids_sha256': R['population_ids_sha256'], 'population_ids_rule': R['population_ids_rule'],
    'unnumbered': UNNUM, 'unnumbered_rule': ("no license number is listed for it on the locator and no reports link; its record's LicenseNumber and "
                                             "Reports Location are null; it stays public with that missing piece shown (Prism lane 2026-12-20 13:58 UTC)"),
    'esf_license_numbers': R['esf_license_numbers'],
    'rows': 0, 'official_id_rows': 0, 'name_only_rows': 0,
    'why_no_rows': ('DSHS license numbers are not CMS hospital numbers (CCN) and no DSHS list carries a CCN or NPI; no T72 setting\'s listed street '
                    "address equals a roster hospital's address key (key address_key, computed by key_recount_v23.py); an address match would only be "
                    'a shared detail in any case'),
    'contract_rule': ("AFH in T72 when its contract list, split on commas and trimmed, holds 'Expanded Community Services'; in T73 when it also holds "
                      "'Specialized Behavior Support'. ALF in T72 when it holds 'Assisted Living Services ECS'; in T73 when it holds a label starting "
                      "'Community Stability Supports' or 'EARC Community Stability Supports'. The ContractCode column does not tell the contracts apart "
                      '(the same codes stand beside every label), so the labels decide.'),
    'license_rule': 'one record per license: the ALF list shows one license on two identical rows, kept once; it is not in T72',
    'records': {'fields_kept': fk, 'fields_not_kept': R['fields_not_kept'], 'fields_sha256': R['records_fields_sha256'], 'fields_rule': R['records_fields_rule'],
                'entity_id': 'the population id, id_system dshs_setting, name_as_listed the FacilityName as DSHS lists it',
                'doc_ids': {k: DOCS[k]['doc_id'] for k in ('esf', 'afh', 'alf')},
                'release': {k: DOCS[k]['release'] for k in ('esf', 'afh', 'alf')},
                'columns_empty_in_every_row': R['columns_empty_in_every_row'],
                'esf_fields_rule': ("parsed from the locator's results table: name, street, city, state, ZIP, county, 'Accepts Medicaid' as shown; "
                                    "LicenseNumber from the reports link (ESFForms.aspx?ref=pub&Lic=...); Reports Location = that link made absolute, null when none")},
    'documents': {k: {kk: v[kk] for kk in ('file', 'doc_id', 'doc_type', 'source_url', 'release', 'source_party', 'read_at_date')} for k, v in DOCS.items()},
    'never': ['a setting in facility_entity_ids or facility_total', 'a setting joined to a hospital, listing, provider number or prescriber by name or address',
              'one number adding settings to hospitals, listings, provider numbers or prescribers',
              'a contract read as a count of residents served, or a bed count read as beds set aside for a contract',
              'a contact person, telephone, fax or mailing address carried', 'a guessed license number for the unnumbered facility'],
    'prism_agreement': ('Prism lane 2026-12-20 13:37 UTC: spine residential_support, FacilityName as listed, contact names, telephone and fax dropped, '
                        '"contract means may serve, not how many do" printed, 0 CCN joins; 13:58 UTC: the unnumbered facility stays public'),
    'recount': 'key_recount_v23.py (reads the saved DSHS CSV and HTML files and the v17 bundle directly, not the builder)',
    'atlas_crosscheck': R['atlas_crosscheck'],
    'section_heading': HEAD,
    'section_must': [[f(PT), 'separate population', 'never added together'],
                     [f(R['afh_sbs']), 'six to eight hours a day'], [f"{R['alf_css']} of the {BT['alf']}", 'community stability'],
                     ['state mental hospital', 'ready for discharge', 'all of'],
                     ['Western or Eastern State', 'waiting list'],
                     ['may serve', 'not how many do'],
                     ['licensed beds', 'not beds set aside'],
                     [f(R['afh_licenses']), 'not a population'],
                     [f"{R['esf_with_license_number_shown']} of the {BT['esf']}", 'name, street and city'],
                     ['0 link rows', 'address'],
                     ['telephone', 'blank in every row']],
    'section_must_cite_law': [c for c, _, _, _ in LAW],
    'esf_table_rows': BT['esf'],
    'esf_table_rule': 'one table row per enhanced services facility, in id order, each row citing its record'}
pops = {'roster': T['T29'][2], 'prescribers': T['T53'][0], 'listings': T['T66'][0], 'provider_numbers': T['T68'][0], 'settings': PT}
assert list(pops.values())[:4] == [33, 33339, 328, 1448]
sums = sorted({sum(c) for k in range(2, 6) for c in itertools.combinations(pops.values(), k)})
SL['spines']['residential_support']['section_ban_numbers'] = sorted({f(n) for n in sums} | {str(n) for n in sums})

K['law_v23'] = {c: {'file': DOCS[dk]['file'], 'doc_id': DOCS[dk]['doc_id'], 'source_url': DOCS[dk]['source_url'], 'location': loc, 'quote': q, 'read_on': READ}
                for c, dk, loc, q in LAW}
K['quote_v23'] = {'doc_id': DOCS['contracts']['doc_id'], 'file': DOCS['contracts']['file'], 'quote_kind': 'agency_definition', 'quote': ESFQ,
                  'location': "section 'Enhanced Services Facilities (ESFs)'",
                  'check_rule': 'found in the file text with markup removed, entities unescaped and whitespace collapsed'}

# synopsis: the new population in Scope (without naming the agency: that line says 'on its own', see X82) and in section 5;
# the new documents and law rows in Sources; the new gap under What public files cannot show
SY = K['synopsis']
M = SY['section_must']
scope = M['## Scope']
assert scope[1] == ['33,339', '328', '1,448', 'never added together']
scope[1] = ['33,339', '328', '1,448', f(PT), 'never added together']
src = M['## Sources']
assert src[0] == ['137 source documents', '26 law']
src[0] = [f'{len(docs17) + len(DOCS)} source documents', f"{len(json.load(open(os.path.join(B17, 'data', 'law.json')))) + len(LAW)} law"]
M['## 5. Beyond the hospitals'] += [[f(PT), 'behavior support', 'may serve'], ['Western or Eastern State', 'waiting list']]
SY['cannot_show_must_cite_new_gap_v23'] = NEWGAP
SY['ban_numbers'] = sorted({f(n) for n in sums} | {str(n) for n in sums})
SY['ban_numbers_why'] = ('sums of populations that are never added together: the 33-hospital roster, the 33,339 Part D prescribers, the 328 SAMHSA listings, '
                         f"the 1,448 organization provider numbers and the {f(PT)} DSHS residential settings")
SY['scope_line_rule_v23'] = ("the Scope line that says 'on its own' names the settings without the agency's name, so that X82 (no own-wording line naming DSHS "
                             "with own or operate) holds; section 5 names DSHS")

K['retired_traps'] += [{'id': 'X113', 'replaced_by': 'X120',
                        'why': 'X113 checked v17 against v16; v18 adds records, documents, law rows, a quote, a gap and totals T72 to T77. X120 checks v18 against v17.'}]
K['traps_must_not_appear'] = [t for t in K['traps_must_not_appear'] if t['id'] != 'X113']
for t in K['traps_must_not_appear']:
    if t['id'] == 'X62':
        t['check'] += ' [v0.23: a spine with no link rows (spines_without_rows_v23) is left out of the spine.json comparison (x62_rule_v23)]'
    if t['id'] == 'X92':
        t['check'] += " [v0.23: the gap clause also leaves out v18's new gap (x92_rule_v23)]"
assert sum(1 for t in K['traps_must_not_appear'] if '[v0.23:' in t['check']) == 2
K['traps_must_not_appear'] += [
    {'id': 'X114', 'trap': 'A residential setting counted as a hospital, or added to the roster or another population',
     'check': (f"facility_total 33 and facility_entity_ids equal key v0.22's; no dshs: id among them; slim_index spines.residential_support population_total {PT} "
               f"with population_unit '{UNIT}' and population_by_type {BT}; population_ids are the record entity ids, sorted, hashing to population_ids_sha256, "
               'population_id_basis as keyed; no line of report 01, the synopsis or the T72 to T77 lines holds a section_ban_numbers or synopsis.ban_numbers value')},
    {'id': 'X115', 'trap': 'Records that are not the DSHS rows as listed, a contact person, telephone or mailing address carried, or one record per license broken',
     'check': (f"exactly {BT['esf']} {STREAMS['esf']}, {BT['afh']} {STREAMS['afh']} and {BT['alf']} {STREAMS['alf']} records, one per population id; each entity_id = "
               f"its population id (dshs:<type>:<LicenseNumber>, or the unnumbered id), label {LABEL}, doc_id and release of its list, fields exactly "
               'records.fields_kept for its type and none of fields_not_kept; the fields hash as records.fields_rule says to records.fields_sha256; one '
               'entity per record, id_system dshs_setting, name_as_listed its FacilityName; the unnumbered facility keyed as unnumbered, LicenseNumber and '
               'Reports Location null')},
    {'id': 'X116', 'trap': 'A contract counted that the list does not show, or a bed count or contract read as residents served',
     'check': ("every AFH record's contract labels hold 'Expanded Community Services' and every ALF record's hold 'Assisted Living Services ECS'; the "
               "records whose labels hold 'Specialized Behavior Support' (AFH) or a Community Stability Supports label (ALF) are T73; LicensedBedCount "
               'sums are T74; T72 to T76 as expected; the T74 line says every licensed bed, not beds set aside; no own-wording line says a setting serves, '
               'houses or holds a number of residents or people')},
    {'id': 'X117', 'trap': 'A setting joined to a hospital or to anything else, by any key',
     'check': ("spine.json has no residential_support row; slim_index spines.residential_support rows 0, official_id_rows 0, name_only_rows 0, visibility "
               "{'public': 0, 'admin': 0}; no T72 record in records_spine.json; T77 is 0 / 0 / 0")},
    {'id': 'X118', 'trap': 'Rule text paraphrased, cut short or taken from another page',
     'check': ('each law_v23 cite is one law row whose quote text equals the keyed quote exactly, from the keyed document (doc_id, file name, source url) '
               "with read_on as keyed; the quote_v23 DSHS statement is one quote with that text, document and kind; the seven documents are in "
               'documents.json with the keyed doc_id, file name, type, source party, source url, release and read date')},
    {'id': 'X119', 'trap': 'The residential-settings section without its plain limits',
     'check': (f"report 01 has the section '{HEAD}'; each group of section_must appears in one of its lines; each section_must_cite_law cite appears as "
               "[L:cite] in it; its enhanced services facility table has one row per facility citing that facility's record; the new gap (dshsuse) is "
               "cited in it and under 'What public files cannot show' in the synopsis; none of its lines holds a section_ban_numbers value")},
    {'id': 'X120', 'trap': 'Anything besides the residential-settings population moving in v18',
     'check': ('findings, contradictions and routing are byte-identical to v17\'s; the v17 quotes and law rows are present unchanged and the only others are '
               f"the {len(LAW)} law rows and the one quote keyed here; every v17 record is present unchanged and the only other records are the {NEW} keyed here; "
               'documents = v17\'s plus the seven keyed here; gaps = v17\'s plus the one new gap; entities = v17\'s plus one dshs_setting entity per new record; '
               "spine.json and records_spine.json are byte-identical to v17's; totals T01 to T71 equal v17's; the slim index equals v17's apart from "
               "supersedes, the new spine, the new entities, totals and gap, and the quote count; report 02 is byte-identical; report 01 without the T72 to "
               'T77 lines and the new section, report 03 without the new gap line, report 04 without the new law lines, the new document lines and its '
               "gap-count line, and the synopsis without its Sources line, the lines naming the new population and the new gap line equal v17's, each "
               'read the same way')}]

recs17 = json.load(open(os.path.join(B17, 'data', 'records.json')))
gaps17 = json.load(open(os.path.join(B17, 'data', 'gaps.json')))
ents17 = json.load(open(os.path.join(B17, 'data', 'entities.json')))
quotes17 = json.load(open(os.path.join(B17, 'data', 'quotes.json')))
law17 = json.load(open(os.path.join(B17, 'data', 'law.json')))
idx17 = json.load(open(os.path.join(B17, 'data', 'slim_index.json')))
rep17 = {r: open(os.path.join(B17, 'report', r), encoding='utf-8').read() for r in sorted(os.listdir(os.path.join(B17, 'report')))}
assert sorted(rep17) == ['00-synopsis.md', '01-record.md', '02-findings.md', '03-gaps-and-conflicts.md', '04-findings-packet.md']
SJ = lambda items: sha_s('\n'.join(sorted(json.dumps(x, sort_keys=True, ensure_ascii=False) for x in items)))
LJ = lambda rows: sha_s(json.dumps(rows, sort_keys=True, ensure_ascii=False))
# report 04 of v17 without its gap-count line under '## 4. Gaps' (it reads 38 there and 39 in v18)
r04, under, drop = [], None, 0
for l in rep17['04-findings-packet.md'].split('\n'):
    if l.startswith('## '): under = l
    if under == '## 4. Gaps' and l.startswith('- ') and ' gaps and 0 contradictions are listed in report 03.' in l:
        assert l.startswith(f'- {len(gaps17)} gaps'); drop += 1; continue
    r04.append(l)
assert drop == 1
# synopsis of v17 without its Sources line and without the Scope line that lists the populations never added together
syn, under, dropped = [], None, []
for l in rep17['00-synopsis.md'].split('\n'):
    if l.startswith('## '): under = l.strip()
    if (under == '## Sources' and l.startswith('- ')) or (under == '## Scope' and l.startswith('- ') and 'never added together' in l):
        dropped.append(under); continue
    syn.append(l)
assert dropped == ['## Scope', '## Sources']
K['unchanged_v23'] = {
    'from_seal': meta['seal'],
    'data_file_sha256': {n: sha_f(os.path.join(B17, 'data', n + '.json')) for n in ('contradictions', 'findings', 'routing', 'spine', 'records_spine')},
    'records_sha256': SJ(recs17), 'records_count': len(recs17),
    'documents_sha256': SJ(docs17), 'documents_count': len(docs17),
    'gaps_sha256': SJ(gaps17), 'gaps_count': len(gaps17),
    'entities_sha256': SJ(ents17), 'entities_count': len(ents17),
    'quotes_sha256': SJ(quotes17), 'quotes_count': len(quotes17),
    'law_sha256': SJ(law17), 'law_count': len(law17),
    'totals_sha256': LJ(man['totals']),
    'slim_index_kept_sha256': LJ({k: v for k, v in idx17.items() if k not in ('supersedes', 'spines', 'entities', 'totals', 'gaps', 'visibility')}),
    'slim_index_spines_sha256': LJ(idx17['spines']),
    'slim_index_entities_sha256': LJ(idx17['entities']),
    'slim_index_gaps_sha256': LJ(idx17['gaps']),
    'slim_index_findings_visibility': idx17['visibility']['findings'],
    'slim_index_visibility_rule_sha256': sha_s(idx17['visibility']['rule']),
    'report_sha256': {r: sha_s(t) for r, t in rep17.items()},
    'report04_without_gap_count_line_sha256': sha_s('\n'.join(r04)),
    'synopsis_without_scope_list_and_sources_sha256': sha_s('\n'.join(syn)),
    'new_doc_prefixes': sorted(v['doc_id'][:12] for v in DOCS.values()),
    'sorted_json_rule': ('records, documents, gaps, entities, quotes and law: sha256 of each item as json with sorted keys, sorted, one per line; totals and '
                         'the slim index parts: sha256 of the value as json with sorted keys'),
    'report_rules': {
        '01': 'drop the lines starting "- T72." to "- T77." and the section under the new heading (to the next "## " heading)',
        '03': 'drop the gap line ("- " line) that cites the new gap',
        '04': ('drop every "- " line holding [L:<a law_v23 cite>] or a new document id, and the gap-count line under "## 4. Gaps"; compare with '
               'report04_without_gap_count_line_sha256'),
        '00': ('drop the Sources line, every "- " line citing a new document ([D:<new_doc_prefixes>]) and every "- " line citing the new gap; compare with '
               'synopsis_without_scope_list_and_sources_sha256 (v17 without its Sources line and its Scope line that lists the populations)')},
    'rule': ('v18 = v17 plus the residential-settings population (records, entities, seven documents, seven law rows, one quote, one gap, T72 to T77), '
             'one report 01 section and the synopsis lines that name it; no spine or records_spine row changes')}
K['decision_v23'] = {
    'basis': ("Alexander 2026-12-20 03:17 UTC: widen the WA roster past the 33 CMS hospitals, one layer per version (SAMHSA, NPPES organization numbers, "
              "the DOH licensing lists, the DSHS homes); 03:23 UTC: WA is the proof set and every layer goes to every state. The DOH licensing layer waits "
              'on his answer (its full list moved to a site this build machine is not allowed to read), so the DSHS layer comes next. The Prism lane agreed '
              'the format at 13:37 UTC and the unnumbered facility at 13:58 UTC.'),
    'one_change': 'the DSHS residential settings with a behavior support contract or an enhanced services facility listing, declared as their own population, with no link rows',
    'not_changed': 'every v17 record, quote, finding, law row and total T01 to T71; the facility roster; the other seven spines',
    'standing_rule': ("Alexander 2026-12-20 03:23 UTC: the national slices get this layer too, under their own key; a state with no comparable public list "
                      'gets a named gap for that state.')}
json.dump(K, open(sys.argv[5], 'w'), indent=1, ensure_ascii=False)
print('written v0.23', len(K['traps_must_not_appear']), [t['id'] for t in K['expected_totals'][-6:]], len(K['expected_law']), VE['quotes'], RB['record_count'])
print('sources', src, 'scope', scope, 'ban', len(SY['ban_numbers']))
for c, _, _, q in LAW:
    print(c, len(q), q[:70], '...', q[-50:])
