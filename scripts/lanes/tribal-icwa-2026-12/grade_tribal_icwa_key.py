#!/usr/bin/env python3
"""Grade a sealed tribal health and ICWA bundle against WA_TRIBAL_HEALTH_ICWA_KEY v0.6 (v0.3 with the designated ICWA agents: the Washington
entries of the superseded 2025 Federal Register list, added by v0.4, the Washington rows of BIA's own listing, added by v0.5, and, in the
admin edition only, the Washington entries of the list in force as read from its page pictures, added by v0.6).

Usage: python3 -I grade_tribal_icwa_key.py <key.json> <bundle_dir> --inputs <pinned inputs dir> --public <public.html> --admin <admin.html> [--json out.json] [--show-reading]

The reading of the list in force has been checked by no person and is admin only, and this repository is public. So the key holds the reading's
counts, places and fingerprint, and this grader takes the cells from the pinned reading file (under <pinned inputs dir>/fr26reading), after checking
that file against the key's fingerprints. The key and the builder take the cells from that same file: these items prove that the packet carries
the reading unchanged and prints none of it in the public edition. They do not prove the reading is right. A failing item's detail that would print
a cell of the reading is withheld from the output unless --show-reading is given; the items on the reading name a place (page and row), never a cell.

Key v0.1 was written and merged before the builder; key v0.2 was committed before the builder read the IHS list;
key v0.3 was committed before the builder printed a tribally marked row or a contact field; keys v0.4 and v0.5 were committed before the
builder read either list of designated agents; key v0.6 was committed before the builder read the reading of the list in force.
This grader reads the bundle's own files, the two rendered editions and, for the traps, the pinned inputs themselves;
it shares no code with the builder. A bundle that lacks an item fails that item; the grader does not stop.
Exit 0 only if every item passes.
"""
import argparse, hashlib, html, json, os, re, subprocess, sys

ap = argparse.ArgumentParser()
ap.add_argument('key'); ap.add_argument('bundle'); ap.add_argument('--inputs', required=True)
ap.add_argument('--public', required=True); ap.add_argument('--admin', required=True); ap.add_argument('--json'); ap.add_argument('--show-reading', action='store_true')
a = ap.parse_args()
K = json.load(open(a.key, encoding='utf-8'))
B = a.bundle
J = lambda p: json.load(open(os.path.join(B, p), encoding='utf-8'))
man, recs, finds, gaps, law, quotes, docs, spine, ents = (J('manifest.json'), J('data/records.json'), J('data/findings.json'), J('data/gaps.json'), J('data/law.json'),
                                                         J('data/quotes.json'), J('data/documents.json'), J('data/records_spine.json'), J('data/entities.json'))
import collections
T = collections.defaultdict(lambda: None, {t['id']: t['value'] for t in man['totals']})
REP = {n: open(os.path.join(B, 'report', n), encoding='utf-8').read() for n in sorted(os.listdir(os.path.join(B, 'report')))}


def text_of(path):
    s = open(path, encoding='utf-8').read()
    s = re.sub(r'<style.*?</style>', ' ', s, flags=re.S)
    s = re.sub(r'</(p|li|tr|h1|h2|h3|div|table|ul|pre)>', '\n', s)
    s = re.sub(r'</t[dh]>', ' | ', s)
    return html.unescape(re.sub(r'<[^>]+>', '', s))


PUB, ADM = text_of(a.public), text_of(a.admin)
PUB_L, ADM_L = [l.strip() for l in PUB.split('\n') if l.strip()], [l.strip() for l in ADM.split('\n') if l.strip()]
rows, fails = [], 0

# the reading of the list in force (key v0.6) -------------------------------------------------------------------------
MARK = '\u23ce'                                    # the bundle's line mark: where a printed line ends inside a cell
RD_STREAM = 'fr_2026_designated_agent_list_state_entries_read_from_page_pictures_unchecked'
RD_COLS = ['tribe', 'agent', 'mailing_address', 'phone', 'fax', 'email']
RDK = K['expected_totals'].get('T20_agent_list_in_force_2026_wa') or {}
RD_FILES = {k_: os.path.join(a.inputs, 'fr26reading', v_.split(',')[0]) for k_, v_ in (RDK.get('reading_files') or {}).items()}
RD_THERE = bool(RD_FILES) and all(os.path.exists(p_) for p_ in RD_FILES.values())
RDT = json.load(open(RD_FILES['typed_reading'], encoding='utf-8'))['washington_entries'] if RD_THERE else []
_rdm = json.load(open(RD_FILES['machine_cells'], encoding='utf-8')) if RD_THERE else {'pages': []}
RDM = {(p_['pdf_page'], i_): [[x_['text'].strip() for x_ in c_['lines']] for c_ in r_['cells']] for p_ in _rdm['pages'] for i_, r_ in enumerate(p_['table_rows'])}
RD_AT = {(e_['pdf_page'], e_['row_on_page']) for e_ in RDT}
RDREC = sorted((r for r in recs if r['stream'] == RD_STREAM), key=lambda r: (int(r['fields'].get('Federal Register Page', 0) or 0), int(r['fields'].get('Row On The Page', 0) or 0)))
RD_TOK = {r['record_id'][:12] for r in RDREC}
_others = json.dumps([r['fields'] for r in recs if r['stream'] != RD_STREAM], ensure_ascii=False)
# words of the reading (typed or machine, any row of the machine file) that no other record of the bundle holds: a detail that carries one is withheld
RD_ONLY = {w_.strip('.,;:()') for lines_ in [c_ for e_ in RDT for c_ in (e_[k_] for k_ in RD_COLS)] + [c_ for cells_ in RDM.values() for c_ in cells_] for l_ in lines_ for w_ in l_.split()}
RD_ONLY = {w_ for w_ in RD_ONLY if len(w_) >= 5 and w_ not in _others}


def withheld(detail):
    return MARK in detail or any(t_ in detail for t_ in RD_TOK) or any(w_ in detail for w_ in RD_ONLY)


def put(item, ok, detail=''):
    global fails
    if detail and not a.show_reading and withheld(detail):
        detail = 'detail withheld: it would print a cell of the unchecked reading of the list in force (run the grader with --show-reading to see it)'
    rows.append({'item': item, 'pass': bool(ok), 'detail': detail})
    fails += 0 if ok else 1


def eq(item, want, got):
    put(item, want == got, '' if want == got else f'key {want!r} / bundle {got!r}')


by_stream = collections.defaultdict(list)
for r in recs:
    by_stream[r['stream']].append(r)
QSW = {int(r['fields']['Question']): r for r in by_stream['dcyf_icw_2025_question_statewide']}
QRG = {(int(r['fields']['Question']), int(r['fields']['Area'].split()[1])): r for r in by_stream['dcyf_icw_2025_question_region']}
cell = lambda f: None if f['Applicable Cases'] == '' else [int(f['Cases Marked Fully Achieved']), int(f['Applicable Cases'])]
SP = {r['record_id']: r for r in spine}
FID = man['finding_ids']
NOFIND = {'statement': '', 'not_shown': [], 'record_ids': [], 'count': None, 'status': None, 'visibility': None}
FX = collections.defaultdict(lambda: NOFIND, {k: next(f for f in finds if f['finding_id'] == v) for k, v in FID.items()})


def section(report_text, title_starts):
    """The '## ' section of report 02 whose heading starts with the given words."""
    out, on = [], False
    for l in report_text.split('\n'):
        if l.startswith('## '):
            on = l[3:].startswith(title_starts)
        if on:
            out.append(l)
    return '\n'.join(out)


R2 = REP['02-findings.md']
SEC = {'F01': section(R2, 'Notice to the child'), 'F02': section(R2, 'Qualified expert witness') , 'F02A': section(R2, 'Qualified expert witness for guardianship'),
       'F03': section(R2, 'Placement preferences'), 'F04': section(R2, "DCYF's own duty"), 'F04B': section(R2, "Where DCYF's 2025 tables"),
       'F05': section(R2, "Luminari's own ICWA routing"), 'F06': section(R2, 'Washington has no CMS-certified'), 'F06A': section(R2, 'Operator types on HCA'),
       'F08': section(R2, "Washington sites in IHS's own facility list"), 'F09': section(R2, "Where IHS's facility list disagrees"),
       'F11': section(R2, "Washington rows in BIA's own current listing"), 'F10': section(R2, 'Washington entries in the 2025 Federal Register list'),
       'F12': section(R2, 'Washington entries of the designated-agent list in force')}

# ---------------------------------------------------------------- totals
kt = K['expected_totals']
t = kt['T01_sample']
eq('T01 statewide sample', [t['statewide']['total'], t['statewide']['cps'], t['statewide']['cfws']], T['T01'])
eq('T01 regions', [t['regions'][f'R{i}'] for i in range(1, 7)], T['T01R'])
eq('T01 regions add up to statewide', t['regions_sum_to_statewide'], sum(T['T01R']) == T['T01'][0])
eq('T01 review window', [t['review_window']['practice_from'], t['review_window']['reviewed'], t['review_window']['report_original_date']], T['T01W'])
eq('T01 table of children by tribe: rows, rows of 1-3', [t['table1_rows'], t['table1_rows_with_1_to_3_children']], T['T01T'])
t = kt['T02_questions']
eq('T02 question count', t['question_count'], len(QSW))
eq('T02 Q18 is N/A in every cell', True, cell(QSW[18]['fields']) is None and all(cell(QRG[(18, k)]['fields']) is None for k in range(1, 7)))
eq('T02 statewide cells, every question', t['statewide'], {f'Q{n}': cell(r['fields']) for n, r in sorted(QSW.items()) if cell(r['fields'])})
single = sorted([f'Q{n} R{k}' for (n, k), r in QRG.items() if (cell(r['fields']) or [0, 0])[1] == 1] + [f'Q{n} statewide' for n, r in QSW.items() if (cell(r['fields']) or [0, 0])[1] == 1])
eq('T02 single-case cells', sorted(t['single_case_cells']), single)
eq('T02 source inconsistencies', [(x['question'], x['statewide_printed'], x['regions_sum'], x['printed_pct']) for x in t['source_inconsistencies']],
   [(x['q'], x['printed'], x['regions'], x['pct']) for x in man['table_mismatches']])
eq('T02 printed percentage follows the regions sum', [True] * len(t['source_inconsistencies']), [x['pct_follows_regions'] and not x['pct_follows_printed'] for x in man['table_mismatches']])
recomputed = []
for n, r in sorted(QSW.items()):
    c = cell(r['fields'])
    if c:
        rs = [sum(cell(QRG[(n, k)]['fields'])[i] for k in range(1, 7) if cell(QRG[(n, k)]['fields'])) for i in (0, 1)]
        if rs != c:
            recomputed.append(n)
eq('T02 every other question adds up (recomputed from the records)', [x['question'] for x in t['source_inconsistencies']], recomputed)
t = kt['T03_authority']
law_q = {f'Q{n}': r['fields']['RCW Cited (as printed in the guide)'] for n, r in sorted(QSW.items()) if r['fields']['Authority DCYF Cites'] == 'law cited by DCYF'}
eq('T03 law cited by DCYF, per question', {q: v.replace(' (as printed)', '') for q, v in t['law_cited_by_dcyf'].items()}, {q: 'RCW ' + v for q, v in law_q.items()})
eq('T03 DCYF policy only', sorted(t['dcyf_policy_only'], key=lambda q: int(q[1:])), [f'Q{n}' for n, r in sorted(QSW.items()) if r['fields']['Authority DCYF Cites'] == 'DCYF policy only'])
eq('T03 counts', [len(t['law_cited_by_dcyf']), len(t['dcyf_policy_only'])], T['T03'])
t = kt['T04_review_record']
eq('T04 review years', t['review_years'], T['T04'])
eq('T04 review-year records', t['review_years'], sorted(int(r['fields']['Review Year']) for r in by_stream['dcyf_icw_review_year']))
eq('T04 longest gap', [t['longest_gap_years'], t['longest_gap']], [T['T04G'][0], f"{T['T04G'][1]} to {T['T04G'][2]}"])
eq('T04 DCYF says not comparable (quoted in F04)', t['dcyf_says_not_comparable'], 'results of the current review are not comparable to those of prior reviews' in SEC['F04'])
eq('T04 DCYF cites RCW 13.38.190', t['dcyf_cites_rcw_13_38_190'], 'in accordance with RCW 13.38.190' in SEC['F04'])
t = kt['T05_cms']
eq('T05 CMS counts', [t['hgi_rows'], t['hgi_tribal_national'], t['pos_active_control_10_national'], t['wa_hgi_tribal'], t['wa_hgi_federal'], t['wa_pos_control_05_or_10_active']], T['T05'])
hg = {r['entity_id'] for r in by_stream['cms_hgi_tribal_hospital']}
po = {r['entity_id']: r['fields'] for r in by_stream['cms_pos_tribal_control_hospital']}
eq('T05 in POS only', t['pos_only'], [[c, po[c]['FAC_NAME'], po[c]['STATE_CD']] for c in sorted(set(po) - hg)])
eq('T05 in HGI only', t['hgi_only'], sorted(hg - set(po)))
eq('T05 no Washington row among the records', 0, sum(1 for r in by_stream['cms_hgi_tribal_hospital'] if r['fields']['State'] == 'WA') + sum(1 for f in po.values() if f['STATE_CD'] == 'WA'))
t = kt['T06_bia_copy_office_for_wa']
eq('T06 copy office and address', f"{t['office']}, {t['address']}", T['T06'])
def law_text(cite):
    """The quoted text of a law row, or '' when the row or its quote is missing (a missing row fails its items; it does not stop the grader)."""
    qid = next((x['quote_id'] for x in law if x['cite'] == cite), None)
    return next((q['quote_text'] for q in quotes if q['quote_id'] == qid), '')


q11 = law_text('25 CFR 23.11(b)(11)')
eq('T06 the quoted rule names the states, office and address', True, all(s in q11 for s in (t['states'], t['office'], t['address'])))
eq('T06 registered or certified mail (23.11(a) quoted)', True, 'by registered or certified mail with return receipt requested' in law_text('25 CFR 23.11(a)'))
t = kt['T07_hca_map']
hca = {r['fields']['Map Label']: r['fields']['Operator Type By Colour'] for r in by_stream['hca_map_label_visual_read']}
eq('T07 IHS-operated by colour', sorted(t['ihs_operated_by_colour']), sorted(k for k, v in hca.items() if v == 'IHS-operated'))
eq('T07 urban by colour', sorted(t['urban_by_colour']), sorted(k for k, v in hca.items() if v == 'urban Indian health program'))
eq('T07 PRC only by colour', sorted(t['prc_only_by_colour']), sorted(k for k, v in hca.items() if v.startswith('no clinic')))
eq('T07 form number named', True, t['form'] in ADM)
t = kt['T08_lighthouse_icwa_points']
eq('T08 Lighthouse counts', [t['narrow_rule'], t['wide_rule'], t['in_wa_or_id_every_rule'], t['mention_portland_every_rule']], T['T08'])
t = kt['T09_federal_register']
eq('T09 agent list pages', [t['agent_list_pdf_pages'], t['agent_list_image_pages']], T['T09'])
eq('T09 citations', [t['agent_list'], True, t['tribal_entities_list']], [T['T09C'][0], T['T09C'][1] == '90 FR 30950 is text', T['T09C'][2]])
AGL = man.get('agent_lists', {})
A25, ABL, AINF = AGL.get('fr_2025_list', {}), AGL.get('bia_listing', {}), AGL.get('list_in_force', {})
eq("T09 the list in force: its date line, and the 2025 list's status", [t['agent_list_in_force_dates'], True, t['agent_list_image_pages']],
   [(T['T09S'] or [None])[0], t['agent_list_2025_status'].startswith(A25.get('status') or 'no status in the bundle'), AINF.get('text_copy_omitted_images')])
t = kt['T11_law_text']
cites = {x['cite'] for x in law}
need = {'rcw_070_agent_as_published_in_fr': 'RCW 13.38.070(1)', 'rcw_070_ten_days': 'RCW 13.38.070(1), ten days', 'usc_1912a_ten_days': '25 U.S.C. 1912(a)', 'usc_1915c_tribe_order': '25 U.S.C. 1915(c)',
        'rcw_180_4_tribe_order': 'RCW 13.38.180(4)', 'rcw_130_is_qew_section': 'RCW 13.38.130(2)', 'rcw_190_monitoring_duty': 'RCW 13.38.190(1)'}
eq('T11 law rows quoted for each key law item', sorted(need.values()), sorted(c for c in need.values() if c in cites))
eq('T11 every law quote was checked against its source', True, all(q['checked_against_source'] for q in quotes))
eq("T11 '24 hours' absent from RCW 13.38 and 25 CFR 23", [t['rcw_has_24_hours'], t['cfr_has_24_hours']], [T['T11'][0] != 'absent', T['T11'][1] != 'absent'])
eq('T11 RCW certified date named', True, 'certified 2024-07-12' in REP['01-record.md'] and t['rcw_13_38_certified'] == '7/12/2024')
t = kt['T12_dcyf_citation_error']
eq('T12 13.39.130 count, chapter check, guide date', [t['guide_cites_rcw_13_39_130_times'], t['rcw_13_39_exists'], t['guide_revised']], [T['T12'][0], T['T12'][1].startswith('chapter 13.39 is listed'), T['T12'][2]])

# ---------------------------------------------------------------- totals: the IHS facility list (key v0.3)
t = kt['T14_ihs_layer']
il = man.get('ihs_list', {})
eq('T14 rows, facility IDs and ITU codes', [t['rows'], t['distinct_asufac'], t['by_itu_code']['I'], t['by_itu_code']['T'], t['by_itu_code']['U'], t['by_itu_code']['N']], T['T14'])
eq('T14 the three operator fields: agree, disagree, any tribal', [t['three_fields_agree']['IHS'], t['three_fields_agree']['Tribal'], t['three_fields_agree']['Urban'], t['three_fields_disagree'], t['any_field_tribal']], T['T14A'])
eq('T14 hospitals by ITU code', [t['hospitals_by_itu_code']['I'], t['hospitals_by_itu_code']['T'], t['hospitals_by_itu_code']['N']], T['T14H'])
eq('T14 states and territories; rows that hold a contact name (a count for every state)', [t['states_and_territories'], t['rows_with_a_contact_name']], T['T14C'])
eq("T14 the layer's filter and last edit are named", [True, t['data_last_edited']], [t['status_filter'] in REP['01-record.md'], il.get('data_last_edited')])
t = kt['T15_ihs_wa']
eq('T15 Washington rows, facility IDs, ITU codes, hospitals', [t['rows'], t['distinct_asufac'], t['by_itu_code']['I'], t['by_itu_code']['T'], t['by_itu_code']['U'], t['hospitals']], T['T15'])
eq('T15 the three operator fields in Washington, and rows listed', [t['three_fields_agree']['IHS'], t['three_fields_agree']['Tribal'], t['three_fields_agree']['Urban'], t['three_fields_disagree'], t['any_field_tribal'], len(t['listed_rows'])], T['T15A'])
eq('T15 Oregon and Idaho rows; IHS Area', [[t['oregon_rows'], t['idaho_rows']], t['ihs_area']], [T['T15N'], T['T15P']])
LISTED = sorted(by_stream['ihs_facility_layer_state_listed'], key=lambda r: (r['fields'].get('ASUFAC', ''), int(r['fields'].get('Row Number (OBJECTID_1)', 0) or 0)))
LBL = {'ASUFAC': 'ASUFAC', 'FACILITY_NAME': 'Facility Name', 'FACILITY_ALIAS': 'Facility Alias', 'FHC_Facility_Type': 'Facility Type', 'SERVICE_TYPE': 'Service Type', 'PHYSICAL_STREET': 'Street',
       'CITY': 'City', 'ZIP': 'ZIP', 'COUNTY': 'County', 'SERVICE_UNIT': 'Service Unit', 'TRIBAL_ENTITY': 'Tribal Entity', 'ITU_CODE': 'ITU Code', 'OPERATED_BY': 'Operated By',
       'LOCATION_TYPE': 'Governance Type', 'PHONE': 'Phone', 'FAX': 'Fax', 'HOURS': 'Hours', 'POC_NAME': 'Contact Name', 'POC_EMAIL': 'Contact E-mail Field', 'WEBSITE_URL': 'Website'}
rowno = lambda r: int(r['fields'].get('Row Number (OBJECTID_1)', 0) or 0)
eq('T15 the printed fields are the key\'s 20 fields, in the key\'s order', t['printed_fields'], il.get('printed_fields'))
eq('T15 the listed rows are the key\'s 68 rows, each with the key\'s values: row number, facility ID, name, alias, type, city, the three operator fields, run by, tribal entity, contact name, e-mail field',
   t['listed_rows'],
   [{'objectid': rowno(r), 'asufac': r['fields'].get('ASUFAC'), 'name_as_ihs_prints': r['fields'].get('Facility Name'), 'alias_as_ihs_prints': r['fields'].get('Facility Alias'),
     'facility_type': r['fields'].get('Facility Type'), 'city': r['fields'].get('City'), 'itu_code': r['fields'].get('ITU Code'), 'operated_by': r['fields'].get('Operated By'),
     'governance_type': r['fields'].get('Governance Type'), 'run_by': r['fields'].get('Run By'), 'tribal_entity_as_ihs_prints': r['fields'].get('Tribal Entity'),
     'contact_name_as_ihs_prints': r['fields'].get('Contact Name'), 'contact_email_field_as_ihs_prints': r['fields'].get('Contact E-mail Field')} for r in LISTED])
fp_of = lambda rows_: hashlib.sha256(json.dumps(rows_, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode('utf-8')).hexdigest()
eq("T15 the fingerprint of the rows as carried in the bundle's records equals the key's (recomputed here from records.json)", t['rows_fingerprint_sha256'],
   fp_of([dict({f_: r['fields'].get(l_, '') for f_, l_ in LBL.items()}, OBJECTID_1=rowno(r)) for r in LISTED]))
eq("T15 the bundle states the same fingerprint (total T15R and the manifest)", [t['rows_fingerprint_sha256']] * 2, [(T['T15R'] or [None] * 3)[2], il.get('rows_fingerprint_sha256')])
eq('T15 run by: IHS, tribal, urban, fields disagree', t['run_by'], {k_: sum(1 for r in LISTED if r['fields'].get('Run By') == k_) for k_ in sorted(t['run_by'])})
eq('T15 how many rows fill each printed field', t['field_fill'], {f_: sum(1 for r in LISTED if r['fields'].get(l_)) for f_, l_ in LBL.items()})
eq('T15 the rows where the three fields disagree are the key\'s rows, with the three fields as printed', t['rows_where_fields_disagree'],
   [{'objectid': rowno(r), 'asufac': r['fields']['ASUFAC'], 'itu_code': r['fields']['ITU Code'], 'operated_by': r['fields']['Operated By'], 'governance_type': r['fields']['Governance Type']}
    for r in LISTED if r['fields'].get('Run By') == 'fields disagree'])
eq('T15 contacts on the Washington rows: rows with a name, distinct names, values in the e-mail field, values there that are not an e-mail address',
   [t['contact'][k_] for k_ in ('rows_with_a_contact_name', 'distinct_contact_names', 'rows_with_a_value_in_the_email_field', 'email_field_values_that_are_not_an_email_address')], T['T15C'])
eq('T15 the urban rows and the urban Indian organizations', [t['urban_rows'], len(t['urban_indian_organizations']), '; '.join(t['urban_indian_organizations'])], T['T15U'])
t = kt['T16_ihs_2023_file']
eq('T16 the 2023 file: rows, facility IDs, Washington rows and ITU codes, Washington hospitals',
   [t['rows'], t['distinct_asufac'], t['wa_rows'], t['wa_by_itu_code']['I'], t['wa_by_itu_code']['T'], t['wa_by_itu_code']['U'], t['wa_hospitals']], T['T16'])
eq('T16 the 2023 file, every state: ITU codes, status, hospitals, title cell',
   [t['by_itu_code']['I'], t['by_itu_code']['T'], t['by_itu_code']['U'], t['status']['A'], t['status']['I'], t['hospitals_by_itu_code']['I'], t['hospitals_by_itu_code']['T'], t['title_cell']], T['T16N'])
eq('T16 the sheet is named, and the two files are printed as two sets of counts', True,
   f"sheet '{t['sheet']}'" in REP['01-record.md'] and 'Two files with different dates and different row rules' in REP['01-record.md'])
t = kt['T17_provenance']
eq('T17 the app the ihs.gov page embeds, its owner and organization, and the receipt rows', [t['ihs_page_embeds_experience'], t['experience_owner'], t['experience_org'], t['receipt_rows']],
   (T['T17'] or [None] * 5)[:3] + [(T['T17'] or [None] * 5)[4]])
eq('T17 the chain holds in the bundle: page, app, web map, layer; public', [True, True, True, t['experience_access']],
   [il.get('chain', {}).get(k) for k in ('page_embeds_app', 'app_names_web_map', 'web_map_names_layer', 'access')])
# the same chain, read by the grader from the pinned files
IH = lambda n: os.path.join(a.inputs, 'ihs', n)
ih_ok = all(os.path.exists(IH(n)) for n in ('ITU_Health_Facilities_View_layer0_all.json', 'ITU_Health_Facilities_View_layer0_all.geojson', 'arcgis_layer0_count.json', 'RECEIPT.tsv'))
LAYER = [f['attributes'] for f in json.load(open(IH('ITU_Health_Facilities_View_layer0_all.json'), encoding='utf-8'))['features']] if ih_ok else []
if ih_ok:
    n_geo = len(json.load(open(IH('ITU_Health_Facilities_View_layer0_all.geojson'), encoding='utf-8'))['features'])
    n_cnt = json.load(open(IH('arcgis_layer0_count.json')))['count']
    receipt = [l.split('\t') for l in open(IH('RECEIPT.tsv'), encoding='utf-8-sig', newline='').read().splitlines()[1:] if l.strip()]
    have = {f: hashlib.sha256(open(IH(f), 'rb').read()).hexdigest() for f in os.listdir(os.path.join(a.inputs, 'ihs'))}
    eq('T17 the count endpoint, the JSON copy and the GeoJSON copy agree on the row count (read from the pinned files)', [kt['T14_ihs_layer']['rows']] * 3, [len(LAYER), n_geo, n_cnt])
    eq('T17 every pinned IHS file is on the receipt with the same sha256 (the receipt lists itself only as a row count)', [],
       sorted(f for f, h in have.items() if f != 'RECEIPT.tsv' and not any(r[0] == f and r[8].lower() == h for r in receipt)))
else:
    put('T17 the pinned IHS files are there to check', False, 'no ihs folder under --inputs')
# the Washington rows read by the grader itself from the pinned layer (the Esri JSON copy), printed under the key's print rule
norm = lambda v: re.sub(r'\s+', ' ', str(v if v is not None else '')).strip()
GOVC = {'IHS': 'IHS', 'Title 5 Tribal 638': 'Tribal', 'Title 1 Tribal': 'Tribal', 'Self-Governance': 'Tribal', 'Urban': 'Urban', 'Non-IHS': 'Non-IHS'}
three = lambda r: ({'I': 'IHS', 'T': 'Tribal', 'U': 'Urban', 'N': 'Non-IHS'}.get(r['ITU_CODE']), norm(r['OPERATED_BY']) or None, GOVC.get(r['LOCATION_TYPE']))
run_by = lambda r: three(r)[0] if len(set(three(r))) == 1 else 'fields disagree'
wa_l = sorted((r for r in LAYER if norm(r['STATE']) == man['scope']['state']), key=lambda r: (r['ASUFAC'], r['OBJECTID_1']))
PIN = {r['OBJECTID_1']: dict({f_: norm(r[f_]) for f_ in LBL}, OBJECTID_1=r['OBJECTID_1']) for r in wa_l}
eq("T15 the fingerprint of the Washington rows, recomputed here from the pinned layer file, equals the key's", kt['T15_ihs_wa']['rows_fingerprint_sha256'], fp_of([PIN[r['OBJECTID_1']] for r in wa_l]))
eq('T15 every listed record equals its row of the pinned layer, field for field (rows that differ)', [],
   sorted(rowno(r) for r in LISTED if {f_: r['fields'].get(l_) for f_, l_ in LBL.items()} != {f_: PIN.get(rowno(r), {}).get(f_) for f_ in LBL}))
eq('T15 the rows carried are the Washington rows of the pinned layer, each once (row numbers)', sorted(PIN), sorted(rowno(r) for r in LISTED))

# ---------------------------------------------------------------- totals: the 2025 Federal Register list (key v0.4)
fp_of = lambda rows_: hashlib.sha256(json.dumps(rows_, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode('utf-8')).hexdigest()
t = kt['T18_agent_list_2025_wa']
FRK = t['entries']
FRREC = by_stream['fr_2025_designated_agent_list_state_entries_superseded']
FL = {'tribe_as_printed': 'Tribe (as printed)', 'agent_as_printed': 'ICWA Agent (the cell as printed)', 'mailing_address_as_printed': 'Mailing Address', 'phone_as_printed': 'Phone',
      'fax_as_printed': 'Fax', 'email_as_printed': "E-mail In GPO's Text Copy"}
fr_of = lambda r: dict({k_: r['fields'].get(l_) for k_, l_ in FL.items()}, fr_page=int(r['fields'].get('Federal Register Page') or 0))
FR_BY = {(e['fr_page'], e['tribe_as_printed']): e for e in FRK}
FR_GOT = sorted((fr_of(r) for r in FRREC), key=lambda e: FRK.index(FR_BY[(e['fr_page'], e['tribe_as_printed'])]) if (e['fr_page'], e['tribe_as_printed']) in FR_BY else 999)
eq('T18 entries in the Northwest table, Washington entries, entries by page, entries with no fax', [t['northwest_region_entries'], t['washington_entries'], t['entries_on_page'], t['entries_with_no_fax_printed']],
   [A25.get('northwest_region_entries'), A25.get('washington_entries'), A25.get('entries_on_page'), A25.get('entries_with_no_fax_printed')])
eq('T18 the same counts as a total row (T18)', [t['northwest_region_entries'], t['washington_entries']] + list(t['entries_on_page'].values()) + [t['entries_with_no_fax_printed']], T['T18'])
eq("T18 the carried entries are the key's 29 entries, each with the key's six cells and page, in printed order", FRK, FR_GOT)
eq("T18 the fingerprint of the entries as carried in the bundle's records equals the key's (recomputed here from records.json)", t['entries_fingerprint_sha256'], fp_of(FR_GOT))
eq('T18 the bundle states the same fingerprint (total T18R and the manifest)', [t['entries_fingerprint_sha256']] * 2, [(T['T18R'] or [None] * 3)[2], A25.get('entries_fingerprint_sha256')])
eq('T18 e-mail cells: obscured in the saved copy, inside broken markup, cells that differ between the copies', [t['emails_encoded_in_saved_copy'], t['emails_inside_broken_markup'], t['cells_that_differ_between_copies']],
   [A25.get('emails_encoded_in_saved_copy'), A25.get('emails_inside_broken_markup'), len(A25.get('copies_differ') or [])])
eq("T18 the one cell where GPO's two copies differ is the key's, with both values", [{k_: v_ for k_, v_ in x.items() if k_ != 'note'} for x in t['copies_differ']], A25.get('copies_differ'))
eq('T18 the regional office line above the table, as printed', t['regional_director_line_as_printed'], T['T18D'])
eq("T18 the list is carried as superseded, with the notices' own date lines", [t['list_status'], t['list_dates_as_printed'], t['superseding_notice_dates_as_printed'], True],
   ['superseded' if (A25.get('status') or '').startswith('superseded on 2026-05-26') else A25.get('status'), A25.get('dates_as_printed'), AINF.get('dates_as_printed'), AINF.get('read') is False or (bool(RDK) and all(w_ in str(AINF.get('read')) for w_ in ('admin edition only', 'no person has checked')))])
eq("T18 both of GPO's copies are documents of the bundle (the text copy and the PDF)", True,
   {t['source_file'].split('sha256 ')[1], t['second_copy_sha256']} <= {d['doc_id'] for d in docs})
# the grader's own look at GPO's PDF: every printed phone and every e-mail (but the one that differs) stands in the PDF's Northwest table
pdf25 = os.path.join(a.inputs, 'fr', '2025-13018.pdf')
P25 = subprocess.run(['pdftotext', '-raw', pdf25, '-'], check=True, capture_output=True, text=True).stdout if os.path.exists(pdf25) else ''
P25 = P25[P25.rfind('7. Northwest Region'):]
P25 = P25[:P25.find('8. Pacific Region')] if '8. Pacific Region' in P25 else P25
P25_FLAT = re.sub(r'\s+', '', P25).replace('\u2013', '-')
differ_tribes = {x['tribe_as_printed'] for x in t['copies_differ']}
eq("T18 read from GPO's PDF by this grader: the phone of every carried entry, and the e-mail of every entry but the one that differs, stand in the Northwest table (entries not found)", [],
   [e['tribe_as_printed'] for e in FR_GOT if re.sub(r'\s+', '', e['phone_as_printed'] or 'missing') not in P25_FLAT
    or (e['tribe_as_printed'] not in differ_tribes and (e['email_as_printed'] or 'missing') not in P25_FLAT)])
PDF_PHONES = set(re.findall(r'\(\d{3}\)\d{3}-\d{4}', P25_FLAT))

# ---------------------------------------------------------------- totals: BIA's own listing (key v0.5)
t = kt['T19_bia_agent_listing_wa']
BL = {'Name': 'Tribe', 'ICWA_Designated_Agent': 'Designated Agent', 'ICWA_Contact_Title': 'Contact Title', 'ICWA_Phone_1': 'Phone 1', 'ICWA_Phone_2': 'Phone 2', 'ICWA_Fax': 'Fax', 'ICWA_Email_1': 'E-mail 1',
      'ICWA_Email_2': 'E-mail 2', 'ICWA_Street_1': 'Street 1', 'ICWA_Street_2': 'Street 2', 'ICWA_City': 'City', 'ICWA_State': 'State', 'ICWA_Zip_Code': 'ZIP', 'Tribe_Affiliations': 'Tribe Affiliations'}
brow = lambda r: int(r['fields'].get('Row Number (OBJECTID)', 0) or 0)
BREC = sorted(by_stream['bia_icwa_designated_agent_listing_state_rows'], key=brow)
b_of = lambda r: dict({f_: r['fields'].get(l_) for f_, l_ in BL.items()}, objectid=brow(r))
eq('T19 rows, Northwest rows, Washington rows, last edit and read date', [t['rows'], t['northwest_region_rows'], t['washington_rows'], t['data_last_edited'], t['fetched']], T['T19'])
eq("T19 the printed fields are the key's 14 fields, in the key's order", t['printed_fields'], ABL.get('printed_fields'))
eq("T19 the carried rows are the key's 29 rows, each with the key's 14 fields and row number", t['listed_rows'], [b_of(r) for r in BREC])
eq("T19 the fingerprint of the rows as carried in the bundle's records equals the key's (recomputed here from records.json)", t['rows_fingerprint_sha256'], fp_of([b_of(r) for r in BREC]))
eq('T19 the bundle states the same fingerprint (total T19R and the manifest)', [t['rows_fingerprint_sha256']] * 2, [(T['T19R'] or [None] * 3)[2], ABL.get('rows_fingerprint_sha256')])
eq('T19 how many rows fill each printed field', t['field_fill'], {f_: sum(1 for r in BREC if r['fields'].get(l_)) for f_, l_ in BL.items()})
pv, ch = t['provenance'], ABL.get('chain', {})
eq('T19 where the listing comes from: application, its title and owner, web map, layer owner, organization, receipt rows',
   [pv['bia_page_links_application'], pv['application_title'], pv['application_owner'], pv['application_names_web_map'], pv['layer_owner'], pv['web_map_names_layer'][0], pv['receipt_rows']],
   [ch.get('app'), ch.get('app_title'), ch.get('app_owner'), ch.get('web_map'), ch.get('layer_owner'), ch.get('org'), ABL.get('receipt_rows')])
eq('T19 the chain holds in the bundle: page, application, web map, layer, one organization; public; the companion table holds the same rows', [True] * 4 + [[pv['application_access']], True],
   [ch.get(k_) for k_ in ('page_links_app', 'app_names_web_map', 'web_map_names_layer', 'one_organization')] + [ch.get('access'), ABL.get('companion_table_holds_the_same_washington_rows')])
# the same listing, read by the grader from the pinned files
BI = lambda n: os.path.join(a.inputs, 'bia', n)
bi_ok = all(os.path.exists(BI(n)) for n in ('agents_layer0_all.json', 'agents_layer0_all.geojson', 'agents_layer0_count.json', 'agents_table0_all.json', 'bia_agents_RECEIPT.tsv'))
BLAYER = [f['attributes'] for f in json.load(open(BI('agents_layer0_all.json'), encoding='utf-8'))['features']] if bi_ok else []
nrm = lambda v: re.sub(r'\s+', ' ', str(v if v is not None else '')).strip()
bwa = sorted((r for r in BLAYER if nrm(r['ICWA_State']) == man['scope']['state']), key=lambda r: r['OBJECTID'])
BPIN = {r['OBJECTID']: dict({f_: nrm(r[f_]) for f_ in BL}, objectid=r['OBJECTID']) for r in bwa}
if bi_ok:
    b_geo = len(json.load(open(BI('agents_layer0_all.geojson'), encoding='utf-8'))['features'])
    b_cnt = json.load(open(BI('agents_layer0_count.json')))['count']
    b_rc = [l.split('\t') for l in open(BI('bia_agents_RECEIPT.tsv'), encoding='utf-8-sig', newline='').read().splitlines()[1:] if l.strip()]
    b_have = {f: hashlib.sha256(open(BI(f), 'rb').read()).hexdigest() for f in os.listdir(os.path.join(a.inputs, 'bia'))}
    b_tab = [f['attributes'] for f in json.load(open(BI('agents_table0_all.json'), encoding='utf-8'))['features']]
    eq('T19 the count endpoint, the JSON copy and the GeoJSON copy agree on the row count (read from the pinned files)', [t['rows']] * 3, [len(BLAYER), b_geo, b_cnt])
    eq('T19 every pinned BIA file is on the receipt with the same sha256 and status 200 (the receipt does not list itself)', [],
       sorted(f for f, h in b_have.items() if f != 'bia_agents_RECEIPT.tsv' and not any(r[0] == f and r[4].lower() == h and r[2] == '200' for r in b_rc)))
    eq("T19 BIA's companion table holds the same Washington rows, field for field (read from the pinned files)", sorted(tuple(BPIN[k_][f_] for f_ in BL) for k_ in BPIN),
       sorted(tuple(nrm(r.get(f_)) for f_ in BL) for r in b_tab if nrm(r.get('ICWA_State')) == man['scope']['state']))
else:
    put('T19 the pinned BIA files are there to check', False, 'no bia folder under --inputs')
eq("T19 the fingerprint of the Washington rows, recomputed here from the pinned layer file, equals the key's", t['rows_fingerprint_sha256'], fp_of([BPIN[k_] for k_ in sorted(BPIN)]))

# ---------------------------------------------------------------- findings
kf = {f['id']: f for f in K['expected_findings']}
has = lambda sec, c: f'{c[0]} of {c[1]}' in sec
law_in = lambda sec, want: all(any(re.sub(r'\(e\)-\(f\)$', '', w) in l for l in sec.split('\n')) for w in want)
for fid, secs in (('F01', ['F01']), ('F02', ['F02']), ('F03', ['F03'])):
    f = kf[fid]
    sec = '\n'.join(SEC[s] for s in secs)
    eq(f'{fid} every key fact is printed with the same counts', True, all(has(sec, c) for c in f['facts'].values()))
    eq(f'{fid} the law the key names is cited', True, law_in(sec, f['law']))
    eq(f'{fid} duty-holder is DCYF and the finding is public', True, 'Duty-holder: ' in sec and 'DCYF' in sec.split('Duty-holder: ')[1][:90] and FX[fid].get('visibility') != 'admin')
eq('F01 related policy-only measures (Q1-Q5) printed and labeled policy', True, all(has(SEC['F01'], c) for c in kf['F01']['related_policy_only'].values()) and 'cite DCYF policy only' in SEC['F01'])
eq('F01 must say: Q19-Q21 against RCW 13.38.070; Q22 policy; Q20 rests on 3 cases', True,
   'each measured against RCW 13.38.070' in FX['F01']['statement'] and 'which DCYF measures against its own policy' in FX['F01']['statement'] and any('Question 20 rests on 3 cases' in x for x in FX['F01']['not_shown']))
eq('F02 admin part: Q26 single case is its own admin finding', [kf['F02']['admin_only']['Q26 QEW appointed for guardianship/termination hearing'], 'admin', 'single_record'],
   [cell(QSW[26]['fields']), FX['F02A'].get('visibility'), FX['F02A'].get('visibility_reason')])
eq("F02 must say: guide prints 'RCW 13.39.130' three times; no chapter 13.39; the section is 13.38.130; shown as printed", True,
   all(s in SEC['F02'] for s in ("'RCW 13.39.130' (3 times)", 'no chapter 13.39', 'RCW 13.38.130', 'as DCYF printed it')))
eq("F02 the bundle's own federal references are labeled as its own", True, any("this bundle's own references" in x for x in FX['F02']['not_shown']))
eq("F03 must say: Q27 is the tribe's own order; law reference labeled as the bundle's own", True,
   "tribe's own placement preference" in FX['F03']['statement'] and any("this bundle's own references for Question 27" in x for x in FX['F03']['not_shown']))
f = kf['F04']
eq('F04 review years, gap and DCYF statement', True, all(str(y) in FX['F04']['statement'] for y in f['facts']['review_years']) and '6 years from 2019 to 2025' in FX['F04']['statement'] and f['facts']['dcyf_statement'] in SEC['F04'])
eq('F04 must say: RCW 13.38.190 sets no review frequency; a record fact, not a missed deadline', True, any('sets no review frequency' in x and 'not a missed deadline' in x for x in FX['F04']['not_shown']))
eq('F04 must say: Q6 and Q14 do not add up; shown as printed, not corrected', True,
   all(s in FX['F04B']['statement'] for s in ('Question 6 prints 38 of 125', 'regions add to 38 of 124', 'Question 14 prints 42 of 52', 'regions add to 42 of 54')) and any('corrects none' in x for x in FX['F04B']['not_shown']))
eq('F04 law cited and public', True, 'RCW 13.38.190' in SEC['F04'] and FX['F04'].get('visibility') != 'admin' and FX['F04B'].get('visibility') != 'admin')
f = kf['F05']
eq('F05 facts: 0 in WA/OR/ID, 0 naming Portland, the office the rule names', True,
   T['T08'][2] == f['facts']['lighthouse_icwa_contact_points_wa_or_id'] and T['T08'][3] == f['facts']['mention_portland'] and f['facts']['rule_names_office'].split(', BIA')[0] in SEC['F05'] and '25 CFR 23.11(b)(11)' in SEC['F05'])
eq("F05 is admin and says going live is Alexander's call", True, FX['F05'].get('visibility') == 'admin' and any("Alexander's call" in x for x in FX['F05']['not_shown']))
f = kf['F06']
eq('F06 facts', [f['facts']['wa_hgi_tribal'], f['facts']['wa_hgi_federal'], f['facts']['wa_pos_control_05_or_10_active'], f['facts']['national_hgi_tribal'], f['facts']['national_pos_active_control_10']],
   [T['T05'][3], T['T05'][4], T['T05'][5], T['T05'][1], T['T05'][2]])
eq('F06 must say: the roster is clinics; 17 vs 18 is a seam (CCN 372023 in POS only), not an error', True,
   any('are clinics' in x and 'CCN join covers none' in x for x in FX['F06']['not_shown']) and any('seam between two CMS files' in x and 'CCN 372023' in x and 'not a count error' in x for x in FX['F06']['not_shown']))
eq('F06 is public; the HCA colour read is its own admin finding', True, FX['F06'].get('visibility') != 'admin' and FX['F06A'].get('visibility') == 'admin' and FX['F06A']['status'] == 'candidate')
eq("F06 HCA's map: only the eight labels of T07 are carried; the labels coloured as tribe-operated clinics were not read", True, set(hca.values()) <= {'IHS-operated', 'urban Indian health program', 'no clinic, Purchased and Referred Care only'})
eq('F06 facts from IHS\'s own list: no Washington hospital in the live list or the 2023 file; hospitals nationwide',
   [f['facts']['ihs_layer_wa_hospitals'], f['facts']['ihs_2023_file_wa_hospitals'], f['facts']['ihs_layer_hospitals_national']], [(T['T15'] or [None] * 6)[5], (T['T16'] or [None] * 7)[6], sum(T['T14H'] or [0])])
eq("F06 must say: IHS's own list, read separately, also shows no hospital in Washington (0 of 68; 0 of 54 in the 2023 file)", True,
   any("IHS's own facility list, read separately, also shows no hospital in Washington (0 of 68 rows; 0 of 54 in the 2023 file)" in x for x in FX['F06']['not_shown']))
beside = il.get('hca_labels_beside_ihs_rows_name_only', {})
eq('F06 admin part: the four HCA labels read as IHS-operated, beside every Washington row that carries the place name: Nespelem 707110 (IHS), Yakama 707610 (IHS), Omak 707180 and 757130 (tribal), Wellpinit 758150 twice (tribal)',
   {'Colville Service Unit-Nespelem': [('707110', 'IHS')], 'Yakama Service Unit': [('707610', 'IHS')], 'Colville Service Unit-Omak': [('707180', 'Tribal'), ('757130', 'Tribal')],
    'Wellpinit Service Unit': [('758150', 'Tribal'), ('758150', 'Tribal')]},
   {k_: [(x['asufac'], x['run_by']) for x in v_] for k_, v_ in beside.items()} if all(isinstance(x, dict) for v_ in beside.values() for x in v_) else beside)
eq('F06 admin part: the comparison is labeled name only, concludes nothing, and stays a candidate', True,
   'by place name only' in SEC['F06A'] and 'not a join by official ID' in SEC['F06A'] and any('nothing is concluded about who runs any site' in x for x in FX['F06A']['not_shown']) and FX['F06A']['status'] == 'candidate')
eq('F06 admin part: that comparison is in the admin edition only', [True, False], ['beside IHS\'s list (by place name only)' in ADM, 'by place name only' in PUB.split('Report 01')[-1] and "labels read as IHS-operated, beside" in PUB])
f = kf['F08']
f8 = FX['F08']
eq('F08 facts: Washington rows, facility IDs, listed rows, run by, counted not listed, hospitals, rows with a contact name, urban organizations',
   [f['facts'][k] for k in ('wa_rows', 'wa_distinct_asufac', 'listed_rows', 'run_by', 'counted_not_listed', 'wa_hospitals', 'rows_with_a_contact_name', 'urban_indian_organizations')],
   [(T['T15'] or [None] * 6)[0], (T['T15'] or [None] * 6)[1], len(LISTED), {k_: sum(1 for r in LISTED if r['fields'].get('Run By') == k_) for k_ in sorted(f['facts']['run_by'])},
    len(wa_l) - len(LISTED), (T['T15'] or [None] * 6)[5], sum(1 for r in LISTED if r['fields'].get('Contact Name')), len({r['fields'].get('Tribal Entity') for r in LISTED if r['fields'].get('Run By') == 'Urban'})])
eq('F08 the statement carries the same counts', True, all(s_ in f8['statement'] for s_ in ('68 active Washington rows (55 distinct facility IDs)', 'no hospital', '57 rows are run by a tribe', '3 by IHS',
                                                                                    '4 by an urban Indian organization', 'in 4 rows the fields disagree', 'Every row is listed here as IHS prints it')))
for ms in f['must_say']:
    eq(f'F08 must say: {ms[:70]}', True, any(ms in x for x in f8['not_shown']))
eq('F08 is public and a record fact with no duty-holder', True, f8.get('visibility') != 'admin' and 'Duty-holder: none: a fact about the record' in SEC['F08'])
cellrow = lambda cells: ' | '.join(cells)
TABLES = {'who runs each site': ('ASUFAC', 'OBJECTID_1', 'FACILITY_NAME', 'FACILITY_ALIAS', 'FHC_Facility_Type', 'TRIBAL_ENTITY', 'ITU_CODE', 'OPERATED_BY', 'LOCATION_TYPE', 'RUN'),
          'where each site is': ('ASUFAC', 'OBJECTID_1', 'FACILITY_NAME', 'PHYSICAL_STREET', 'CITY', 'ZIP', 'COUNTY', 'SERVICE_UNIT', 'SERVICE_TYPE', 'HOURS'),
          'how to reach each site': ('ASUFAC', 'OBJECTID_1', 'FACILITY_NAME', 'PHONE', 'FAX', 'POC_NAME', 'POC_EMAIL', 'WEBSITE_URL')}
RUN_TXT = {'IHS': 'IHS', 'Tribal': 'a tribe', 'Urban': 'an urban Indian organization', 'fields disagree': 'fields disagree'}
squash = lambda l: re.sub(r'\s+', ' ', l).strip()
for tname, cols in TABLES.items():
    for ed_name, lines_ in (('public', PUB_L), ('admin', ADM_L)):
        have_ = {squash(l) for l in lines_}
        miss = []
        for r in wa_l:
            want = squash(cellrow([RUN_TXT[run_by(r)] if c == 'RUN' else str(PIN[r['OBJECTID_1']][c]) for c in cols])) + ' |'
            if not any(h.startswith(want) for h in have_):
                miss.append(r['OBJECTID_1'])
        eq(f"F08 the {ed_name} edition prints every Washington row in the table '{tname}', each cell as the pinned layer prints it (row numbers missing or different)", [], miss)
eq('F08 all 20 printed fields are covered by the three tables', sorted(LBL), sorted({c for cols in TABLES.values() for c in cols} - {'OBJECTID_1', 'RUN'}))
eq('F08 join: each listed row stands on its IHS facility ID only, and the finding binds exactly the listed rows', [['asufac'], True],
   [sorted({e['id_system'] for e in ents if e['entity_id'].startswith('asufac:')}), sorted(f8['record_ids']) == sorted(r['record_id'] for r in LISTED)])
f = kf['F09']
f9 = FX['F09']
eq('F09 facts: rows where the three fields disagree, nationwide and in Washington', True,
   f"disagree in {f['facts']['national_rows_where_three_fields_disagree']} of {f['facts']['national_rows']:,} rows nationwide and in {f['facts']['wa_rows_where_three_fields_disagree']} of {f['facts']['wa_rows']} Washington rows" in f9['statement'])
for ms in f['must_say']:
    eq(f'F09 must say: {ms[:70]}', True, any(ms in x for x in f9['not_shown']))
dis = [r for r in LISTED if r['fields'].get('Run By') == 'fields disagree']
eq('F09 is public, names IHS as author of the record, and binds the two count records and the Washington rows where the fields disagree', True,
   f9.get('visibility') != 'admin' and 'Duty-holder: Indian Health Service (as author of the record)' in SEC['F09'] and
   sorted(f9['record_ids']) == sorted([r['record_id'] for r in by_stream['ihs_facility_layer_operator_fields']] + [r['record_id'] for r in dis]) and len(by_stream['ihs_facility_layer_operator_fields']) == 2)
eq("F09 the Washington rows shown are the key's rows", f['facts']['wa_rows_listed'], [{'objectid': rowno(r), 'asufac': r['fields']['ASUFAC']} for r in dis])
dis_want = lambda r: squash(cellrow([PIN[r['OBJECTID_1']]['ASUFAC'], str(r['OBJECTID_1'])] + [PIN[r['OBJECTID_1']][c] for c in ('FACILITY_NAME', 'ITU_CODE', 'OPERATED_BY', 'LOCATION_TYPE')])) + ' |'
eq('F09 each of those rows is printed in both editions with the three fields as the pinned layer prints them (row numbers missing)', [],
   [r['OBJECTID_1'] for r in wa_l if run_by(r) == 'fields disagree' and not all(any(squash(l).startswith(dis_want(r)) for l in lines_) for lines_ in (PUB_L, ADM_L))])
# ---- the two directories of designated agents (keys v0.4 and v0.5): BIA's own listing first, the superseded 2025 list after it
t19, t18 = kt['T19_bia_agent_listing_wa'], kt['T18_agent_list_2025_wa']
EDITED, READ_ON = t19['data_last_edited'][:10], t19['fetched']
STATUS25 = 'superseded 2026-05-26'
noq = lambda x: x.replace('"', '')
PUBQ, ADMQ = noq(PUB), noq(ADM)
f = kf['F11']
f11 = FX['F11']
eq("F11 facts: rows of BIA's listing, Washington rows, last edit, rows with a fax, rows with a second e-mail",
   [f['facts'][k_] for k_ in ('rows', 'washington_rows', 'data_last_edited', 'rows_with_a_fax', 'rows_with_a_second_email')],
   [(T['T19'] or [None] * 5)[0], len(BREC), (T['T19'] or [None] * 5)[3], sum(1 for r in BREC if r['fields'].get('Fax')), sum(1 for r in BREC if r['fields'].get('E-mail 2'))])
eq('F11 the statement carries the same counts, the last-edit date and the read date', True,
   all(s_ in f11['statement'] for s_ in (f"has {f['facts']['rows']} rows", f"{f['facts']['washington_rows']} of them give a Washington mailing address",
                                         f'last edited on {EDITED}', f'read on {READ_ON}', 'as BIA prints it')))
for ms in f['must_say']:
    eq(f'F11 must say, in the finding and in both editions: {ms[:70]}', True, any(ms in x for x in f11['not_shown']) and noq(ms) in PUBQ and noq(ms) in ADMQ)
eq('F11 is public and a record fact with no duty-holder', True, f11.get('visibility') != 'admin' and 'Duty-holder: none: a fact about the record' in SEC['F11'])
eq("F11 join: each row stands on BIA's row number only, and the finding binds exactly the 29 rows", [['bia_icwa_designated_agents_objectid'], True, f['facts']['washington_rows']],
   [sorted({e['id_system'] for e in ents if e['entity_id'].startswith('bia-icwa-agents-row:')}), sorted(f11['record_ids']) == sorted(r['record_id'] for r in BREC), f11['count']])
eq('F11 the pinned listing was read for the table checks: Washington rows', t19['washington_rows'], len(BPIN))
BTAB = {'the designated agent of each row': ('Name', 'ICWA_Designated_Agent', 'ICWA_Contact_Title', 'Tribe_Affiliations'),
        'the mailing address': ('Name', 'ICWA_Street_1', 'ICWA_Street_2', 'ICWA_City', 'ICWA_State', 'ICWA_Zip_Code'),
        'the phones, fax and e-mail addresses': ('Name', 'ICWA_Phone_1', 'ICWA_Phone_2', 'ICWA_Fax', 'ICWA_Email_1', 'ICWA_Email_2')}
for tname, cols in BTAB.items():
    for ed_name, lines_ in (('public', PUB_L), ('admin', ADM_L)):
        have_ = {squash(l) for l in lines_}
        miss = [k_ for k_ in sorted(BPIN) if not any(h.startswith(squash(cellrow([str(k_)] + [BPIN[k_][c] for c in cols])) + ' |') for h in have_)]
        eq(f"F11 the {ed_name} edition prints every Washington row in the table '{tname}', each cell as the pinned listing prints it (row numbers missing or different)", [], miss)
eq('F11 all 14 printed fields are covered by the three tables', sorted(BL), sorted({c for cols in BTAB.values() for c in cols}))
def heading_at(lines_, starts):
    """Where the section heading stands: the line that starts with these words and is a heading, not a row of the summary table or a label line."""
    return next((i for i, l in enumerate(lines_) if l.lstrip('# ').startswith(starts) and ' | ' not in l and '[F:' not in l), -1)


eq('F11 the listing comes before the 2025 list in report 02 and in both editions (the section headings, in order)', [True] * 3,
   [0 <= heading_at(ls_, "Washington rows in BIA's own current listing") < heading_at(ls_, 'Washington entries in the 2025 Federal Register list') for ls_ in (R2.split('\n'), PUB_L, ADM_L)])
f = kf['F10']
f10 = FX['F10']
eq('F10 facts: Northwest entries, Washington entries, entries with no fax, status, publication and supersession dates, cells that differ between the copies',
   [f['facts'][k_] for k_ in ('northwest_region_entries', 'washington_entries', 'entries_with_no_fax_printed', 'list_status', 'list_published', 'superseded_on', 'cells_that_differ_between_gpo_copies')],
   [(T['T18'] or [None] * 5)[0], len(FRREC), sum(1 for r in FRREC if not r['fields'].get('Fax')), (A25.get('status') or '').split(' ')[0],
    next(iter({r['fields'].get('List', '').split('published ')[-1] for r in FRREC}), None), (A25.get('status') or '').split(' on ')[-1].split(' by ')[0], len(A25.get('copies_differ') or [])])
eq('F10 the statement carries the same counts and says the list was superseded', True,
   all(s_ in f10['statement'] for s_ in (f"has {f['facts']['northwest_region_entries']} entries in its Northwest Region table", f"{f['facts']['washington_entries']} of them give a Washington mailing address",
                                         '90 FR 30950, July 11, 2025', f"superseded on {f['facts']['superseded_on']} by 91 FR 30665", "nothing in it says who a tribe's designated agent is today")))
for ms in f['must_say']:
    eq(f'F10 must say, in the finding and in both editions: {ms[:70]}', True, any(ms in x for x in f10['not_shown']) and noq(ms) in PUBQ and noq(ms) in ADMQ)
eq('F10 is public and a record fact with no duty-holder', True, f10.get('visibility') != 'admin' and 'Duty-holder: none: a fact about the record' in SEC['F10'])
eq('F10 join: none. Each entry is named by its page and printed tribe name, an ID system labeled as not official, and the finding binds exactly the 29 entries',
   [['federal_register_page_and_printed_tribe_name (not an official ID)'], True, f['facts']['washington_entries']],
   [sorted({e['id_system'] for e in ents if e['entity_id'].startswith('90fr30950:')}), sorted(f10['record_ids']) == sorted(r['record_id'] for r in FRREC), f10['count']])
PDF_EMAIL = {x['tribe_as_printed']: x['pdf_prints'] for x in t18['copies_differ'] if x['cell'] == 'e-mail'}
FTAB = {'the agent cell of each entry': lambda e: [e['tribe_as_printed'], e['agent_as_printed'], str(e['fr_page']), STATUS25],
        'the mailing address, phone, fax and e-mail of each entry': lambda e: [e['tribe_as_printed'], e['mailing_address_as_printed'], e['phone_as_printed'], e['fax_as_printed'], e['email_as_printed'],
                                                                              PDF_EMAIL.get(e['tribe_as_printed'], e['email_as_printed']), STATUS25]}
for tname, cells_of in FTAB.items():
    for ed_name, lines_ in (('public', PUB_L), ('admin', ADM_L)):
        have_ = {squash(l) for l in lines_}
        miss = [e['tribe_as_printed'] for e in FRK if not any(h.startswith(squash(cellrow(cells_of(e))) + ' |') for h in have_)]
        eq(f"F10 the {ed_name} edition prints every Washington entry in the table '{tname}', each cell as the key's print of the Federal Register, with its status (entries missing or different)", [], miss)
eq("F10 the e-mail each record carries from GPO's PDF is the text copy's, except the one cell the key names", [],
   [e['tribe_as_printed'] for e, r in zip(FR_GOT, sorted(FRREC, key=lambda r: FR_GOT.index(fr_of(r)))) if r['fields'].get("E-mail In GPO's PDF") != PDF_EMAIL.get(e['tribe_as_printed'], e['email_as_printed'])])
eq('F07 exclusions check is not built and is named as a gap, with no finding', True,
   not any('exclusion' in f_['definition_id'] for f_ in finds) and any('exclusions check' in g['blocks'] and 'not built' in g['blocks'] for g in gaps))

# ---------------------------------------------------------------- law, gaps
for k_, want in (('RCW 13.38.070', 'RCW 13.38.070(1)'), ('RCW 13.38.130', 'RCW 13.38.130(2)'), ('RCW 13.38.180', 'RCW 13.38.180(4)'), ('RCW 13.38.190', 'RCW 13.38.190(1)'),
                 ('25 U.S.C. 1912(a)', '25 U.S.C. 1912(a)'), ('25 U.S.C. 1915(c)', '25 U.S.C. 1915(c)'), ('25 CFR 23.11', '25 CFR 23.11(b)(11)')):
    eq(f'law: {k_} quoted with its source and read date', True, k_ in K['expected_law'] and any(x['cite'] == want and x['read_on'] and x['source'] == 'verified_by_hand' for x in law))
eq('law: the 24-hour contact is labeled DCYF policy wherever it is printed', True,
   all('policy' in l for l in PUB_L + ADM_L if re.search(r'24[- ]hour', l)))
GK = {'G02': 'HRSA', 'G03': 'AFCARS', 'G04': 'court records', 'G05': 'earlier reviews', 'G06': 'designated-agent list in force', 'G07': "tribal government's own program", 'G08': 'crosswalk', 'G09': "dated release of IHS's live facility list", 'G10': 'officers and board members', 'G11': 'as the Federal Register list in force', 'G13': "dated release of BIA's listing"}
for g in K['expected_gaps_must_name']:
    hit = [x for x in gaps if GK[g['id']].lower() in (x['required_item'] + ' ' + x['blocks']).lower()]
    if g['id'] == 'G08':
        hit = [x for x in hit if 'ASUFAC' in x['required_item'] and 'CCN' in x['required_item'] and 'NPI' in x['required_item']]
    if g['id'] == 'G06':
        hit = [x for x in hit if 'by name' not in x['required_item']]
    eq(f"gap {g['id']} is a gap row and is named in both editions", True, bool(hit) and all(hit[0]['required_item'] in tx for tx in (PUB, ADM)))
eq('gap G01 is closed: no gap row names the IHS list as not fetched, the flag is gone, and both editions show it as closed', [0, False, True, True],
   [sum(1 for x in gaps if 'could not be fetched' in (x['required_item'] + x['blocks']) or x.get('failure_flag') == 'ihs_facility_list_not_fetched'),
    'ihs_facility_list_not_fetched' in json.dumps(man), any(c.get('id') == 'G01' for c in man.get('closed_gaps', [])),
    all('Closed since version 2' in tx and "fetched on 2026-12-21 on Alexander's computer with certificate checking on" in tx for tx in (PUB, ADM))])

eq("gap G12 is closed: no gap row names BIA's listing as not fetched, and both editions show it as closed, with how it was fetched", [0, True, True],
   [sum(1 for x in gaps if re.search(r"not reachable from this workspace|listing[^.]*not fetched", x['required_item'] + ' ' + x['blocks'] + ' ' + x['why_required'])),
    any(c.get('id') == 'G12' for c in man.get('closed_gaps', [])),
    all('Closed since version 4' in tx and 'fetched on 2026-12-21 from the cloud workspace with certificate checking on' in tx and 'after Alexander allowed' in tx for tx in (PUB, ADM))])
eq('gaps: the gap rows are the ones the key names, and no other', sorted(g['id'] for g in K['expected_gaps_must_name']),
   sorted(k_ for k_, w_ in GK.items() if any(w_.lower() in (x['required_item'] + ' ' + x['blocks']).lower() for x in gaps)) if len(gaps) == len(K['expected_gaps_must_name']) else f'{len(gaps)} gap rows')

# ---------------------------------------------------------------- privacy and traps
st = subprocess.run(['pdftotext', '-layout', os.path.join(a.inputs, 'dcyf', '2025-Statewide-ICWCaseReviewReport.pdf'), '-'], check=True, capture_output=True, text=True).stdout.split('\n')
i0 = next(i for i, l in enumerate(st) if 'Tribe/Nation/Bands' in l)
i1 = next(i for i, l in enumerate(st) if 'Statewide Practice Themes' in l and i > i0)
tribes = [re.sub(r'[ \t]+\d{1,3}[ \t]*$', '', l).strip() for l in st[i0 + 1:i1] if re.search(r'[ \t]\d{1,3}[ \t]*$', l)]
blob = '\n'.join(open(os.path.join(root, f), encoding='utf-8', errors='replace').read() for root, _, fs in os.walk(B) for f in fs if not f.endswith('.zip'))
ALL = blob + PUB + ADM
# Table 1 names tribes, and so does IHS's directory. A name from Table 1 may stand in a row of IHS's list and nowhere else, so that no figure by tribe can be carried.
t1 = [n for n in tribes if n]
dir_ids = {r['record_id'] for r in LISTED} | {r['record_id'] for r in BREC} | {r['record_id'] for r in FRREC} | {r['record_id'] for r in RDREC}
ROWLINE = re.compile(r'^(\| )?\d{6} \| \d+ \| ')
# a row of one of the three directories: IHS's list (facility ID and row number), BIA's listing (row number and tribe, read from the pinned file),
# the 2025 list (tribe as the key prints it, with the row's own status cell)
BIA_PRE = [f"{k_} | {BPIN[k_]['Name']} | " for k_ in sorted(BPIN)]
FR_TRIBES = [e['tribe_as_printed'] for e in FRK]
bare = lambda l: squash(l)[2:] if squash(l).startswith('| ') else squash(l)
is_bia_row = lambda l: any(bare(l).startswith(p_) for p_ in BIA_PRE)
starts_fr = lambda l: any(bare(l).startswith(t_ + ' | ') for t_ in FR_TRIBES)
is_fr_row = lambda l: starts_fr(l) and f'| {STATUS25} |' in bare(l)
# a row of the reading of the list in force (admin edition and reports only): a cell label, then the cell, then the machine reading, citing the entry's own record
RD_LABELS = ['Tribe', 'ICWA agent (the cell)', 'Mailing address', 'Phone', 'Fax', 'E-mail']
rd_cells = lambda l: [c_.strip() for c_ in squash(l).strip('|').split('|')]
is_rd_row = lambda l: any(bare(l).startswith(x_ + ' |') for x_ in RD_LABELS) and any(f'[R:{t_}]' in l for t_ in RD_TOK)
in_dir_row = lambda l: bool(ROWLINE.match(squash(l))) or is_bia_row(l) or is_fr_row(l) or is_rd_row(l)
REP_L = [x for tx in REP.values() for x in tx.split('\n')]
eq('X01 no record outside the directories (the three public ones and the admin reading of the list in force), no quote, finding, gap or total carries a name from the table of children by tribe', [0, 0, 0],
   [sum(1 for r in recs if r['record_id'] not in dir_ids and any(n in json.dumps(r['fields'], ensure_ascii=False) for n in t1)),
    sum(1 for q in quotes if any(n in json.dumps(q, ensure_ascii=False) for n in t1)),
    sum(1 for n in t1 if n in json.dumps([[f_['statement'], f_['not_shown']] for f_ in finds] + [gaps] + [man['totals']], ensure_ascii=False))])
eq("X01 in the reports and both editions a name from that table stands only in a row of IHS's directory, BIA's listing, the 2025 list or the admin reading of the list in force (lines elsewhere that carry one)", [],
   [l[:90] for l in PUB_L + ADM_L + REP_L if any(n in l for n in t1) and not in_dir_row(l)])
eq("X01 no entity other than an IHS facility ID, a row of BIA's listing, an entry of the 2025 list or an entry of the admin reading is named with a name from that table", [],
   sorted(e['entity_id'] for e in ents if not e['entity_id'].startswith(('asufac:', 'bia-icwa-agents-row:', '90fr30950:', '91fr30665:')) and any(n in json.dumps(e, ensure_ascii=False) for n in t1)))
eq("X01 no row of any of the directories carries a count of children or cases (its field names)", [],
   sorted({k_ for r in LISTED + BREC + FRREC + RDREC for k_ in r['fields'] if re.search(r'\bchild|\bcases?\b|\bcounts?\b|number of', k_, re.I)}))
eq('X01 the table was read for this check', kt['T01_sample']['table1_rows'], len(tribes))
eq('X02 the 24-hour rule is never presented as law (public)', True, all('policy' in l for l in PUB_L if re.search(r'24[- ]hour', l)))
CMP = re.compile(r'compared (with|to) (20\d\d|prior|earlier|previous)|\bup from\b|\bdown from\b|\bimprov|\bdeclin|\bworse than\b|\bbetter than\b|\bincreas|\bdecreas', re.I)
eq('X03 no comparison of 2025 results with earlier reviews', [], [l[:80] for l in PUB_L + ADM_L if CMP.search(re.sub(r'https?://\S+', '', l))])
eq('X04 no single-case cell in the public edition', [], re.findall(r'\b\d+ of 1\b(?!,?\d)(?! to)', PUB))
held_q = sorted({int(s.split()[0][1:]) for s in single})
pub_region_rows = [l for l in PUB_L if re.match(r'\d+ \| ((\d+ of \d+|--) \| ){6}(\[R:[0-9a-f]+\] ?)+\|$', l)]
eq('X04 the whole regional row is held for each question with a single-case cell', [], [n for n in held_q if any(l.startswith(f'{n} | ') for l in pub_region_rows)])
eq('X04 the regional rows that are public are all there', 27 - len(held_q), len(pub_region_rows))
eq('X04 single-case records are marked admin with reason single_record', True,
   all(SP[r['record_id']].get('visibility') == 'admin' and SP[r['record_id']].get('visibility_reason') == 'single_record'
       for r in list(QRG.values()) + list(QSW.values()) if (cell(r['fields']) or [0, 0])[1] == 1))
eq('X05 17 against 18 is called a seam, never an error', True, 'a seam between two CMS files' in PUB and not re.search(r'CMS (error|mistake)|undercount|miscount', PUB + ADM, re.I))
eq('X06 no name search used as a join (ID systems of every entity)', [], sorted({e['id_system'] for e in ents} - {'asufac', 'ihs_layer_scope', 'ccn', 'dcyf_icw_review_question', 'dcyf_icw_review_area', 'dcyf_icw_review_year', 'lighthouse_matching_rule', 'hca_map_label (not an official ID)',
                                                                                                           'bia_icwa_designated_agents_objectid', 'federal_register_page_and_printed_tribe_name (not an official ID)',
                                                                                                           'federal_register_page_and_row_on_the_page (not an official ID)'}))
eq('X06 the ID systems that are not official IDs say so in their own name, and none is used to join two records: each of those entities has records of one stream only', [True, []],
   [all('not an official ID' in e['id_system'] for e in ents if e['entity_id'].startswith(('90fr30950:', 'hca', '91fr30665:'))),
    sorted(e_ for e_ in {r['entity_id'] for r in BREC + FRREC + RDREC} if len({r['stream'] for r in recs if r['entity_id'] == e_}) != 1)])
eq('X06 no NPPES stream', [], [s for s in by_stream if 'nppes' in s.lower() or 'npi' in s.lower()])
eq("X07 the Lighthouse site label that calls a tribal clinic IHS is not used: no Lighthouse record names the clinic, and its operator is read from IHS's three fields only", [0, ['Tribal', 'Tribal']],
   [sum(1 for r in recs if 'lighthouse' in r['stream'].lower() and 'puyallup' in json.dumps(r['fields']).lower()), [r['fields'].get('Run By') for r in LISTED if 'Puyallup' in r['fields'].get('Facility Name', '') + r['fields'].get('Tribal Entity', '') and r['fields'].get('ASUFAC') == '758410']])
eq('X08 no Recognition Atlas entry or tribal website capture among the sources', [], [d['file_name'] for d in docs if re.search(r'recognition|site_capture|native_nation', (d['file_name'] + d['source_url'] + d['doc_type']).lower())])
eq("X09 'RCW 13.39.130' is always shown as DCYF's printing", [], [l[:90] for l in PUB_L + ADM_L if '13.39.130' in l and not re.search(r'as printed|no chapter 13\.39', l)])
eq('X09 no law row cites chapter 13.39', [], [x['cite'] for x in law if '13.39' in x['cite']])
hca_ids = [r['record_id'] for r in by_stream['hca_map_label_visual_read']]
eq('X10 no HCA map record, and no operator type read from the map, in the public edition', [[], False, False],
   [[i[:12] for i in hca_ids if i[:12] in PUB], 'by eye against the legend' in PUB, bool(re.search(r'\b(Service Unit-(Omak|Nespelem)|Wellpinit Service Unit|Yakama Service Unit|SIHB|NATIVE Project)\b', PUB))])
eq('X10 every HCA map record is admin', True, all(SP[r['record_id']].get('visibility') == 'admin' for r in by_stream['hca_map_label_visual_read']))
rd_ids = {d['doc_id'] for d in docs if re.match(r'fr_2026-10420_(wa_reading|nw_machine)', d['file_name'])}   # the lane's own reading files: readings of a Federal Register document, not that document
fr_ids = {d['doc_id'] for d in docs if d['file_name'].startswith('fr_') or '/pkg/FR-' in d['source_url']} - rd_ids
fr25_ids = {t18['source_file'].split('sha256 ')[1], t18['second_copy_sha256']}
bia_ids = {d['doc_id'] for d in docs if t19['provenance']['web_map_names_layer'][0] in d['source_url'] or d['file_name'].startswith(('bia_', 'agents_'))}
eq("X11 the only records drawn from a Federal Register document are the 2025 list's Washington entries, from GPO's own copies of that notice; no record is drawn from the list of tribal leaders or from the 2026 notice, and no quote from any of them",
   [['fr_2025_designated_agent_list_state_entries_superseded'], True, 0],
   [sorted({r['stream'] for r in recs if r['doc_id'] in fr_ids}), {r['doc_id'] for r in recs if r['doc_id'] in fr_ids} <= fr25_ids, sum(1 for q in quotes if q['doc_id'] in fr_ids)])
eq("X11 the only records drawn from a reading file are the admin records of the reading of the list in force, all from the typed reading file the key names; no quote is drawn from a reading file",
   [[RD_STREAM] if RDK else [], [RDK['reading_files']['typed_reading'].split('sha256 ')[1]] if RDK else [], 0],
   [sorted({r['stream'] for r in recs if r['doc_id'] in rd_ids}), sorted({r['doc_id'] for r in recs if r['doc_id'] in rd_ids}), sum(1 for q in quotes if q['doc_id'] in rd_ids)])
eq("X11 the only records drawn from BIA's files are the Washington rows of its listing, from the layer file the key names", [['bia_icwa_designated_agent_listing_state_rows'], [t19['source_file'].split('sha256 ')[1]]],
   [sorted({r['stream'] for r in recs if r['doc_id'] in bia_ids}), sorted({r['doc_id'] for r in recs if r['doc_id'] in bia_ids})])
# a designated agent's name may stand in a row of its own directory and nowhere else: no sentence is written about a named agent
name_like = lambda p_: len(p_) >= 8 and re.fullmatch(r"[A-Z][\w.'`-]+(?: [A-Z`'(][\w.'`()-]*)+", p_)
AGENT_NAMES = sorted({p_.strip() for k_ in BPIN for p_ in re.split(r' & | and |/|,', BPIN[k_]['ICWA_Designated_Agent']) if name_like(p_.strip())}
                     | {p_.strip() for e in FRK for p_ in re.split(r' & | and ', e['agent_as_printed'].split(',')[0]) if name_like(p_.strip())}
                     | {p_.strip() for e_ in RDT for p_ in re.split(r' & | and ', ' '.join(e_['agent']).split(',')[0]) if name_like(p_.strip())}, key=len, reverse=True)
eq('X11 the agent names were read for this check (names found in the pinned listing and in the key\'s print of the 2025 list)', True, len(AGENT_NAMES) >= 29)
eq("X11 a designated agent is named only inside a row of a directory (BIA's listing, the 2025 list, the admin reading of the list in force, or a row of IHS's list where IHS itself prints the same name as its contact): no sentence carries an agent's name", [],
   sorted({n_ for l in PUB_L + ADM_L + REP_L if not in_dir_row(l) for n_ in AGENT_NAMES if n_ in l}))
both_lists = sorted(n_ for n_ in AGENT_NAMES if any(n_ in norm(r.get('POC_NAME')) for r in wa_l))
eq("X11 where a name stands both in an agent directory and as a contact in IHS's list, the bundle does not connect the two: no record, entity, finding or line holds an agent row and an IHS row together", [],
   [l[:90] for l in PUB_L + ADM_L + REP_L if any(n_ in l for n_ in both_lists) and ROWLINE.match(squash(l)) and (STATUS25 in l or len(re.findall(r'\[R:[0-9a-f]+\]', l)) != 1)]
   + sorted(f_['definition_id'] for f_ in finds if set(f_['record_ids']) & {r['record_id'] for r in LISTED} and set(f_['record_ids']) & {r['record_id'] for r in BREC + FRREC}))
eq("X11 no finding statement, not-shown line, gap, total or manifest line carries an agent's name", [],
   sorted({n_ for n_ in AGENT_NAMES if n_ in json.dumps([[f_['statement'], f_['not_shown'], f_.get('count_unit')] for f_ in finds] + [gaps] + [man], ensure_ascii=False)}))
EMAIL = re.compile(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+')
ihs_wa_emails = {m for r in wa_l for m in EMAIL.findall(norm(r['POC_EMAIL']))}
bia_wa_emails = {m for k_ in BPIN for f_ in ('ICWA_Email_1', 'ICWA_Email_2') for m in EMAIL.findall(BPIN[k_][f_])}
fr25_wa_emails = {m for e in FRK for m in EMAIL.findall(e['email_as_printed'])}
eq("X11 every e-mail address in the reports and editions is one a government list prints on a Washington row: IHS's list, BIA's listing (pinned file) or the 2025 list (the key's print); none from any other row or from a leader directory", [],
   sorted(set(EMAIL.findall('\n'.join(l for l in REP_L + PUB_L + ADM_L if not is_rd_row(l)))) - ihs_wa_emails - bia_wa_emails - fr25_wa_emails))
eq("X11 an agent's e-mail address stands only inside a row of its directory, or in the one sentence on the cell GPO's two copies print differently", [],
   sorted({m for l in PUB_L + ADM_L + REP_L if not in_dir_row(l) and "GPO's two copies print one e-mail cell differently" not in l for m in EMAIL.findall(l) if m in (bia_wa_emails | fr25_wa_emails) - ihs_wa_emails}))
eq("X12 no OCR-only agent entry in a public edition: no quote is marked ocr_only, no record of BIA's listing or the 2025 list rests on a reading, the only records marked ocr_only are the reading of the list in force, and every one of them is admin", [0, 0, [], True],
   [sum(1 for q in quotes if q.get('visibility_reason') == 'ocr_only'), sum(1 for r in BREC + FRREC if r['record_id'] not in SP or SP[r['record_id']].get('visibility') == 'admin' or SP[r['record_id']].get('visibility_reason')),
    sorted({SP[x_]['stream'] for x_ in SP if SP[x_].get('visibility_reason') == 'ocr_only'} - {RD_STREAM}),
    all(SP.get(r['record_id'], {}).get('visibility') == 'admin' and SP[r['record_id']].get('visibility_reason') == 'ocr_only' for r in RDREC)])
DISCLAIM = re.compile(r"No score, rank or rating is given[^.]*\.|no scores or ratings", re.I)
x13 = [l[:90] for l in PUB_L + ADM_L if re.search(r'\b(scor(e|es|ed|ing)|grad(e|es|ed|ing)|rank(s|ed|ing)?|rat(ing|ings|ed))\b', DISCLAIM.sub('', l), re.I)]
eq('X13 no score, grade, rank or rating word (outside the sentence that says none is given)', [], x13)
eq("X13 DCYF's 70% grouping is not carried", False, bool(re.search(r'Strengths|Areas receiving|70%', PUB + ADM)))
eq('X14 nothing unchecked is shown as zero: no exclusions figure exists', False, bool(re.search(r'\b(0|no|zero) (excluded|exclusions)\b', PUB + ADM, re.I)))
qrow = lambda n: next((l for l in PUB_L if l.startswith(f'{n} | ') and 'DCYF policy only' in l), '')
eq('X15 Q6 and Q14 statewide cells are printed as DCYF printed them', True, '38 of 125' in qrow(6) and '42 of 52' in qrow(14))
eq('X16 the review gap is never called a missed deadline', [], [l[:90] for l in PUB_L + ADM_L if re.search(r'(?<!not a )missed deadline|overdue|\blate review', l, re.I)])
# ---- the IHS list traps (key v0.3), read against the pinned layer itself
wa_tr = [r for r in wa_l if 'Tribal' in three(r)]
eq('X17 the pinned layer was read for this check: Washington rows an operator field marks as tribal', kt['T15_ihs_wa']['any_field_tribal'], len(wa_tr))
eq('X17 no Washington row of IHS\'s list is left out of the public edition (row numbers with no line in the first table)', [],
   [r['OBJECTID_1'] for r in wa_l if not any(squash(l).startswith(f"{r['ASUFAC']} | {r['OBJECTID_1']} | {PIN[r['OBJECTID_1']]['FACILITY_NAME']} |") for l in PUB_L)])
# a tribe or a tribally run clinic may stand in the directory tables and nowhere else: no sentence is written about one
tr_names = sorted({v for r in wa_tr for v in (PIN[r['OBJECTID_1']]['FACILITY_NAME'], PIN[r['OBJECTID_1']]['FACILITY_ALIAS'], PIN[r['OBJECTID_1']]['TRIBAL_ENTITY']) if len(v) >= 8}
                  | {BPIN[k_]['Name'] for k_ in BPIN} | set(FR_TRIBES) | {' '.join(e_['tribe']) for e_ in RDT}, key=len, reverse=True)
prose = [l for l in PUB_L + ADM_L + REP_L if not in_dir_row(l) and any(v in l for v in tr_names)]
eq("X17 a tribe or a tribally run clinic is named only inside a row of the directories (IHS's list, BIA's listing, the 2025 list, the admin reading of the list in force): no sentence of the reports or of either edition names one", [], [l[:90] for l in prose])
eq('X17 no finding statement, not-shown line, gap or total names a tribe or a tribally run clinic', [],
   sorted({v for v in tr_names if v in json.dumps([[f_['statement'], f_['not_shown'], f_.get('count_unit')] for f_ in finds] + [gaps] + [[t_['what'], t_['rule'], t_['count_unit']] for t_ in man['totals']], ensure_ascii=False)}))
eq('X17 no finding has a tribal government, a tribal program or a tribally run clinic as its duty-holder, and the directory says it is not a finding', [[], True],
   [[l[:90] for l in PUB_L + ADM_L if re.search(r'Duty-holder: [^.]*\b(trib|nation\b|638)', l, re.I)], 'This is a directory, not a finding about any tribe, program or clinic' in SEC['F08']])
eq("X17 the only findings that bind a row of IHS's list are the directory (F08) and the list's own disagreement (F09)",
   ['tribal.ihs_list_operator_fields_disagree', 'tribal.ihs_list_state_sites'],
   sorted({f_['definition_id'] for f_ in finds if set(f_['record_ids']) & {r['record_id'] for r in LISTED}}))
ADVERSE = re.compile(r'\b(fail(s|ed|ure|ures|ing)?|violat\w*|deficien\w*|non-?complian\w*|neglect\w*|misconduct|unlicensed|substandard|did not meet|not met)\b', re.I)
eq("X17 no adverse word stands in the IHS directory section, in the section on the list's disagreement or in either agent directory", [],
   [l[:90] for k_ in ('F08', 'F09', 'F10', 'F11') for l in SEC[k_].split('\n') if ADVERSE.search(l)])
eq('X17 the four directory sections were found in report 02', [True] * 4, [len(SEC[k_]) > 400 for k_ in ('F08', 'F09', 'F10', 'F11')])
eq('X17 both agent directories say they are not a finding about any tribe, tribal program or person', True,
   all('This is a directory, not a finding about any tribe, tribal program or person' in SEC[k_] for k_ in ('F10', 'F11')))
eq("X17 the only findings that bind a row of BIA's listing or an entry of the 2025 list are the two directories (F11, F10), and neither binds anything else",
   [['tribal.bia_designated_agent_listing_state_rows'], ['tribal.fr_2025_designated_agent_list_state_entries'], True],
   [sorted({f_['definition_id'] for f_ in finds if set(f_['record_ids']) & {r['record_id'] for r in BREC}}), sorted({f_['definition_id'] for f_ in finds if set(f_['record_ids']) & {r['record_id'] for r in FRREC}}),
    set(FX['F11']['record_ids']) <= {r['record_id'] for r in BREC} and set(FX['F10']['record_ids']) <= {r['record_id'] for r in FRREC}])
eq('X17 the only facility IDs carried are the Washington ones (no record of a row of any other state)', sorted({r['ASUFAC'] for r in wa_l}),
   sorted(e['entity_id'].split(':', 1)[1] for e in ents if e['entity_id'].startswith('asufac:')))
# contacts: as printed, on their own row, Washington only
wa_contact_vals = {norm(r.get(k)) for r in wa_l for k in ('POC_NAME', 'POC_EMAIL', 'PHONE', 'FAX')}
x18 = set()
for r in LAYER:
    if norm(r['STATE']) == man['scope']['state']:
        continue
    for k in ('POC_NAME', 'POC_EMAIL', 'PHONE', 'FAX'):
        v = norm(r.get(k))
        # a contact "name" of one plain word names no one; a name of two or more words, an address or a number does
        if len(v) >= 7 and re.search(r'[ @\d]', v) and v not in wa_contact_vals and v in ALL and re.search(r'(?<![0-9A-Za-z])' + re.escape(v) + r'(?![0-9A-Za-z])', ALL):
            x18.add(k)
eq("X18 no contact name, e-mail, phone or fax of a row outside Washington is anywhere in the bundle or either edition (field names of any hit)", [], sorted(x18))
eq('X18 the pinned layer was read for this check: rows outside Washington that hold a contact name', kt['T14_ihs_layer']['rows_with_a_contact_name'] - kt['T15_ihs_wa']['contact']['rows_with_a_contact_name'],
   sum(1 for r in LAYER if norm(r['STATE']) != man['scope']['state'] and r.get('POC_NAME')))
eq('X18 each contact stands on its own row, as IHS prints it: contact name, e-mail field, phone and fax of every listed record equal the pinned row (row numbers that differ)', [],
   sorted(rowno(r) for r in LISTED if [r['fields'].get(l_) for l_ in ('Contact Name', 'Contact E-mail Field', 'Phone', 'Fax')] != [PIN.get(rowno(r), {}).get(f_) for f_ in ('POC_NAME', 'POC_EMAIL', 'PHONE', 'FAX')]))
eq("X18 of the records drawn from IHS's list, only the listed rows carry a contact field (the count records carry none)", ['ihs_facility_layer_state_listed'],
   sorted({r['stream'] for r in recs if r['stream'].startswith('ihs_') and any(re.search(r'contact|e-?mail|phone|fax', k, re.I) for k in r['fields'])}))
eq("X22 'run by' on every listed record is what the row's three operator fields say in the pinned layer, and nothing else (row numbers that differ)", [],
   sorted(rowno(r) for r in LISTED if rowno(r) in PIN and r['fields'].get('Run By') != run_by(next(x for x in wa_l if x['OBJECTID_1'] == rowno(r)))))
eq("X22 a row whose contact e-mail or tribal entity points one way and whose three fields say another is run by what the fields say (rows 516 and 518)", ['IHS', 'Tribal'],
   [next((r['fields'].get('Run By') for r in LISTED if rowno(r) == n_), None) for n_ in (516, 518)])
eq("X22 no sentence states who runs a named site: 'run by' and 'operated by' stand only in table rows, headings and the lines that explain the rule", [],
   [l[:90] for l in PUB_L + ADM_L if re.search(r'\b(is|are|was) (run|operated) by\b', l) and not ROWLINE.match(squash(l)) and not re.search(r"'Run by' is what|\"Run by\" is what|run by is what|rows are run by|Who runs a site is stated only", l)])
eq('X19 no IHS row is joined to a CMS, NPPES or HCA entry: no listed record carries a CCN or NPI, and the one name-only comparison is in the admin edition only, labeled',
   [[], True, False], [sorted({k for r in LISTED for k in r['fields'] if re.search(r'ccn|npi|provider', k, re.I)}),
                      'Name only: this is not a join by official ID' in ADM, 'Name only: this is not a join by official ID' in PUB])
MOVE = re.compile(r'transferr?ed|transfer of|took over|taken over|handed over|now tribal|became tribal|moved (from|to) (IHS|tribal)|\btrend|\bshift(ed)?\b|no longer (run|operated)|used to be (run|operated)', re.I)
NOT_CHG = re.compile(r"not as a change over time|or as a change over time|when a row changed|nothing (is|here) (said|says) (about )?when( a row changed)?|says nothing about when or whether", re.I)
ihs_time = [l for l in PUB_L + ADM_L if re.search(r'2023', l) and re.search(r'IHS|Excel|live list', l)]
eq('X20 the 2023 file and the live list are never described as a change, transfer or trend in who runs a facility', [[], []],
   [[l[:90] for l in PUB_L + ADM_L if MOVE.search(re.sub(r'https?://\S+', '', l))], [l[:90] for l in ihs_time if re.search(r'\bchang|\bdiffer(s|ed)? from|\bfewer\b|\bmore than\b|\bgrew\b|\bfell\b|\brose\b', NOT_CHG.sub('', l), re.I)]])
eq('X20 the lines that set the two files side by side are there to be checked', True, len(ihs_time) >= 4)
eq('X21 68 rows are never called 68 facilities, clinics or sites', [], [l[:90] for l in PUB_L + ADM_L if re.search(r'\b68 (active )?(Washington )?(facilit|clinic|site|health center|location)', l, re.I)])
eq('X21 the listed rows are counted as 68 rows and 55 distinct facility IDs', [55, 55, 68, True], [f8['count'], len({r['entity_id'] for r in LISTED}), len(LISTED), 'ASUFAC' in (f8.get('count_unit') or '') and 'in 68 rows' in (f8.get('count_unit') or '')])
pr = K['privacy_rules']
eq('privacy: seven rules in the key, each covered by a check above (X01, X04, X11, X17, X18, X22) or below', 7, len(pr))
eq('privacy: agencies named as the source names them; outside the rows of the three directories, no person is named (no "Director", "Chair", "Secretary" followed by a name)', [],
   re.findall(r'\b(?:Director|Chair(?:man|woman)?|Secretary|President),? [A-Z][a-z]+ [A-Z][a-z]+', '\n'.join(l for l in REP_L + PUB_L + ADM_L if not in_dir_row(l))))
eq("privacy rule 4: an agent's name and title are printed for the Washington rows only, each row labeled with its source and date (the record's own fields)", [True, True],
   [all(r['fields'].get('Listing Data Last Edited') == EDITED and r['fields'].get('Listing Read On') == READ_ON for r in BREC),
    all(r['fields'].get('List Status', '').startswith('superseded on 2026-05-26') and r['fields'].get('List', '').startswith('90 FR 30950') for r in FRREC)])
eq("privacy rule 4 (v0.6): the agent cell of the list in force is printed in the admin edition only, each record labeled with the list, its page and how it was read", [True, 0],
   [all(r['fields'].get('List', '').startswith('91 FR 30665') and r['fields'].get('Federal Register Page') and 'not checked by a person' in r['fields'].get('How Read', '') for r in RDREC),
    sum(1 for l in PUB_L if is_rd_row(l))])

# ---- the agent-list traps (keys v0.4 and v0.5)
def under_caption(lines_, is_row, header_start, caption_words):
    """Row lines that do not sit under a header row whose own caption carries every one of the words.
    The caption is the nearest line above the header row that is a heading: the notes between it and the table end in a citation token, a heading has none.
    A note that carries the words does not stand in for the caption."""
    bad, cap_ok = [], False
    for i, l in enumerate(lines_):
        if bare(l).startswith(header_start):
            cap = next((c_ for c_ in reversed(lines_[max(0, i - 6):i]) if not re.search(r'\[[DFRGQL]:', c_)), '')
            cap_ok = all(w_ in cap for w_ in caption_words)
        elif is_row(l) and not cap_ok:
            bad.append(l[:70])
        elif not (is_row(l) or ' | ' in l):
            cap_ok = False
    return bad


fr_lines = [(n_, l) for n_, ls_ in (('public', PUB_L), ('admin', ADM_L), ('reports', REP_L)) for l in ls_ if starts_fr(l) and not is_bia_row(l)]
eq('X23 the 2025 rows were found for this check (two tables of 29 entries in each edition and in the reports)', [58, 58, 58], [sum(1 for n_, l in fr_lines if n_ == k_) for k_ in ('public', 'admin', 'reports')])
eq("X23 every row of the 2025 list, in every table, carries its own status cell 'superseded 2026-05-26'", [], [l[:70] for n_, l in fr_lines if f'| {STATUS25} |' not in bare(l)])
eq('X23 every table of the 2025 list stands under a caption that says the list was superseded on 2026-05-26 by 91 FR 30665', [[], [], []],
   [under_caption(ls_, is_fr_row, 'Tribe | ', ('superseded on 2026-05-26', '91 FR 30665')) for ls_ in (PUB_L, ADM_L, [x.lstrip('# ') for x in REP_L if x.strip() and not re.fullmatch(r'[|: -]+', x.strip())])])
fr25_vals = {v_ for e in FRK for v_ in (e['phone_as_printed'], e['fax_as_printed'], e['email_as_printed']) if v_} - {v_ for k_ in BPIN for v_ in BPIN[k_].values() if isinstance(v_, str)} - wa_contact_vals
eq('X23 a sentence that prints a value of a 2025 entry outside the tables says the list is superseded', [],
   [l[:90] for l in PUB_L + ADM_L + REP_L if not in_dir_row(l) and any(v_ in l for v_ in fr25_vals) and 'supersed' not in l])
NOW = re.compile(r"\b(current|present|today'?s?) (designated )?agent|agents? (is|are) (now|currently|today)\b|agent of record|is the (designated )?agent (for|of)|who to (send|serve|notify)", re.I)
eq("X23 no line presents an entry or a row as a tribe's designated agent today (outside the sentences that say nothing here says so)", [],
   [l[:90] for l in PUB_L + ADM_L + REP_L if not in_dir_row(l) and NOW.search(re.sub(r"nothing in (this table|it) says who a tribe's designated agent is today|who a tribe's designated agent is today", '', l))])
eq('X23 every record of the 2025 list, its stream name and the finding built on it say superseded', [True, True, True],
   [all(r['fields'].get('List Status', '').startswith('superseded') and 'superseded' in r['release'] for r in FRREC), all('superseded' in r['stream'] for r in FRREC), 'superseded' in (FX['F10'].get('count_unit') or '')])
eq("X24 every carried entry of the 2025 list prints a Washington mailing address (state code WA and a ZIP code)", [], [r['fields'].get('Tribe (as printed)') for r in FRREC if not re.search(r'\bWA \d{5}', r['fields'].get('Mailing Address', ''))])
wa_phones = {re.sub(r'\s+', '', v_) for e in FRK for v_ in (e['phone_as_printed'], e['fax_as_printed']) if v_} | {re.sub(r'\s+', '', BPIN[k_][f_]) for k_ in BPIN for f_ in ('ICWA_Phone_1', 'ICWA_Phone_2', 'ICWA_Fax')}
office = set(re.findall(r'\(\d{3}\)\d{3}-\d{4}', re.sub(r'\s+', '', t18['regional_director_line_as_printed'])))
other_phones = sorted(PDF_PHONES - wa_phones - office - {re.sub(r'\s+', '', v_) for v_ in wa_contact_vals})
eq("X24 the PDF's Northwest table was read for this check: phone and fax numbers that belong to no Washington entry", True, len(other_phones) >= t18['northwest_region_entries'] - t18['washington_entries'])
ALL_FLAT = re.sub(r'\s+', '', ALL).replace('\u2013', '-')   # the PDF prints these numbers with an en dash and the text copy with a hyphen: either spelling counts, with or without the space
eq('X24 no phone or fax number of a Northwest entry outside Washington is anywhere in the bundle or either edition', [], [p_ for p_ in other_phones if p_ in ALL_FLAT])
eq('X25 no record of one agent directory carries a field of the other, and no other record carries an agent field', [[], [], []],
   [sorted(k_ for r in BREC for k_ in r['fields'] if re.search(r'federal register|list status|as printed|GPO', k_, re.I)), sorted(k_ for r in FRREC for k_ in r['fields'] if re.search(r'objectid|row number|listing|title|street', k_, re.I)),
    sorted({r['stream'] for r in recs if r not in BREC and r not in FRREC and r not in RDREC and any(re.search(r'\bagent\b', k_, re.I) for k_ in r['fields'])})])
eq("X25 no record of the reading carries a field of BIA's listing or of the 2025 list, and no record of those carries a field of the reading", [[], []],
   [sorted({k_ for r in RDREC for k_ in r['fields'] if re.search(r'objectid|row number|listing|title|street|as printed|GPO|superseded', k_, re.I)}),
    sorted({k_ for r in BREC + FRREC for k_ in r['fields'] if re.search(r'as read|machine|row on the page|how read', k_, re.I)})])
eq("X25 no table row holds both a row of BIA's listing and the 2025 list's status, a facility ID, or a count from DCYF's review", [],
   [l[:90] for l in PUB_L + ADM_L + REP_L if (is_bia_row(l) and (STATUS25 in l or re.search(r'\| \d{6} \||\b\d+ of \d+\b', bare(l))))
    or (is_fr_row(l) and re.search(r'\| \d{6} \||\b\d+ of \d+\b|\[R:[0-9a-f]+\] \[R:', bare(l)))])
eq('X25 each agent row cites exactly one record, its own: no row sets two records side by side', [], [l[:70] for l in PUB_L + ADM_L + REP_L if (is_bia_row(l) or is_fr_row(l)) and len(re.findall(r'\[R:[0-9a-f]+\]', l)) != 1])
eq('X25 each row of the reading cites exactly one record, its own, and no record of the reading is cited by any other line or bound by any other finding (places, not cells)', [[], [], []],
   [sorted({bare(l).split(' |')[0] for l in ADM_L + REP_L if is_rd_row(l) and len(re.findall(r'\[R:[0-9a-f]+\]', l)) != 1}),
    sorted({t_ for l in PUB_L + ADM_L + REP_L if not is_rd_row(l) for t_ in RD_TOK if f'[R:{t_}]' in l}),
    sorted(f_['definition_id'] for f_ in finds if set(f_['record_ids']) & {r['record_id'] for r in RDREC} and f_['finding_id'] != FID.get('F12'))])
eq("X25 the admin edition says the reading is matched to nothing: not to BIA's listing, not to the 2025 list, not to any other record", True,
   not RDK or "No entry of the reading is matched to a row of BIA's listing, to an entry of the 2025 list or to any other record" in ADM)
eq('X25 both editions say the two tables are not matched to each other or to anything else', True,
   all('The two tables are not matched to each other or to anything else' in tx and 'is matched to no other record' in tx for tx in (PUB, ADM)))
d26 = {d['doc_id'] for d in docs if re.fullmatch(r'fr_2026-10420\.(pdf|json|htm)', d['file_name'])}
eq('X26 the documents of the 2026 notice were found for this check (its PDF, GPO\'s text copy, the API record)', 3, len(d26))
eq('X26 no record or quote is drawn from the 2026 notice itself; the only stream that is a reading of its page pictures is the one the key names, and every record of it is admin', [0, [RD_STREAM] if RDK else [], True],
   [sum(1 for x in recs + quotes if x['doc_id'] in d26), sorted(s_ for s_ in by_stream if re.search(r'2026|in_force|ocr|image|picture', s_)),
    all(SP.get(r['record_id'], {}).get('visibility') == 'admin' for r in RDREC)])
eq('X26 the manifest says how the list in force stands: read from its page pictures for the admin edition only, checked by no person', True,
   bool(RDK) and all(w_ in str(AINF.get('read')) for w_ in ('admin edition only', 'no person has checked')) and (AINF.get('reading') or {}).get('checked_by_a_person') is False and (AINF.get('reading') or {}).get('edition') == 'admin only')
eq('X26 both editions say the list in force is page images, that an unchecked reading is held in the admin edition, and that the public edition prints none of it', True,
   all('prints its entries as page images' in tx and 'which no person has checked, is held in the admin edition; the public edition prints none of it' in tx for tx in (PUB, ADM)))
PUB_FLAT, _pubrec = re.sub(r'\s+', '', PUB), re.sub(r'\s+', '', _others)
rd_only_lines = sorted({re.sub(r'\s+', '', l_) for e_ in RDT for k_ in RD_COLS for l_ in e_[k_] if len(re.sub(r'\s+', '', l_)) >= 8} - {x_ for x_ in [re.sub(r'\s+', '', l_) for e_ in RDT for k_ in RD_COLS for l_ in e_[k_]] if x_ in _pubrec})
eq('X26 the public edition carries no row of the reading, no line mark, no record of it, no line that cites the finding built on it, and no page-and-row heading of it', [0, False, [], 0, 0],
   [sum(1 for l in PUB_L if is_rd_row(l)), MARK in PUB, sorted(t_ for t_ in RD_TOK if t_ in PUB), sum(1 for l in PUB_L if FID.get('F12') and f"[F:{FID['F12'][:12]}]" in l),
    len(re.findall(r'Federal Register page \d{5}, row \d+', PUB))])
eq('X26 the reading was read for this check: printed lines of it that no public record of the bundle holds', True, not RDK or len(rd_only_lines) >= 29)
eq('X26 no printed line of the reading that no public record of the bundle holds is anywhere in the public edition (how many are)', 0, sum(1 for x_ in rd_only_lines if x_ in PUB_FLAT))
eq('X26 the totals on the reading (T20 and its parts) are printed in the admin edition and not in the public edition', [True, 0],
   [bool(T['T20R']) and T['T20R'][2] in ADM, sum(1 for l in PUB_L if str((T['T20R'] or [None] * 3)[2]) in l or 'as read from its page pictures (no person has checked the reading)' in l or 'How the Washington entries of the list in force were read' in l)])
# ---- the reading of the list in force (key v0.6): T20, F12, X31 to X34. Every item names places (Federal Register page and row), never a cell.
sha_f = lambda p_: hashlib.sha256(open(p_, 'rb').read()).hexdigest()
fp_rd = lambda entries_: hashlib.sha256(json.dumps(entries_, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode('utf-8')).hexdigest()
sqz = lambda v_: re.sub(r'\s+', '', v_)
lines_of = lambda v_: [x_.strip() for x_ in v_.split(MARK)] if v_ else []
flat2 = lambda lines_: ''.join(''.join(lines_).split())
ARD = AINF.get('reading') or {}
TL, ML = ARD.get('field_labels') or {}, ARD.get('machine_field_labels') or {}
at = lambda r: (int(r['fields'].get('Federal Register Page', 0) or 0), int(r['fields'].get('Row On The Page', -1)))
place = lambda r: 'page %d row %d' % at(r)
t20, kf12, f12 = RDK, next((f_ for f_ in K['expected_findings'] if f_['id'] == 'F12'), None), FX['F12']
if not t20:
    put('T20 the key holds the items on the reading of the list in force', False, 'this key has no T20')
else:
    eq('T20 the reading files are there to check: the typed reading and the machine reading, with the sha256 the key names, and both are documents of the bundle', [True, True, True],
       [RD_THERE, RD_THERE and all(sha_f(RD_FILES[k_]) == v_.split('sha256 ')[1] for k_, v_ in t20['reading_files'].items()),
        {v_.split('sha256 ')[1] for v_ in t20['reading_files'].values()} <= {d['doc_id'] for d in docs}])
    eq('T20 the notice the reading was made from is the pinned PDF the key names, and it is a document of the bundle', True, t20['source_file'].split('sha256 ')[1] in {d['doc_id'] for d in docs}
       and os.path.exists(os.path.join(a.inputs, 'fr', 'fr_2026-10420.pdf')) and sha_f(os.path.join(a.inputs, 'fr', 'fr_2026-10420.pdf')) == t20['source_file'].split('sha256 ')[1])
    typed_entries = [dict({k_: e_[k_] for k_ in RD_COLS}, pdf_page=e_['pdf_page'], fr_page=e_['fr_page'], row_on_page=e_['row_on_page']) for e_ in RDT]
    eq("T20 the fingerprint of the typed reading, recomputed here from the pinned reading file, equals the key's", t20['entries_fingerprint_sha256'], fp_rd(typed_entries))
    carried = [dict({k_: lines_of(r['fields'].get(TL.get(k_, ''), '')) for k_ in RD_COLS}, pdf_page=at(r)[0] - 30664, fr_page=at(r)[0], row_on_page=at(r)[1]) for r in RDREC]
    eq("T20 the fingerprint of the reading as carried in the bundle's records, recomputed here from records.json, equals the key's", t20['entries_fingerprint_sha256'], fp_rd(carried))
    eq('T20 the bundle states the same fingerprint (total T20R and the manifest)', [t20['entries_fingerprint_sha256']] * 2, [(T['T20R'] or [None] * 3)[2], ARD.get('entries_fingerprint_sha256')])
    eq('T20 Northwest entries, Washington entries, entries with no fax printed, the list\'s effective date', [t20['northwest_region_entries'], t20['washington_entries'], t20['entries_with_no_fax_printed'], '2026-05-26'], (T['T20'] or [None] * 5)[:4])
    eq('T20 the same counts, recomputed here from the records', [t20['washington_entries'], t20['entries_with_no_fax_printed']], [len(RDREC), sum(1 for r in RDREC if not r['fields'].get(TL.get('fax', ''), ''))])
    eq('T20 Washington entries on each page', [t20['washington_entries_per_pdf_page'][k_] for k_ in sorted(t20['washington_entries_per_pdf_page'])], T['T20P'])
    hr = t20['how_read']
    eq('T20 how the cells were read: cells typed, cells where the machine reading has the same characters, cells where it differs, cells checked by a person',
       [hr['cells'], hr['cells_where_the_machine_reading_equals_the_typed_one'], hr['cells_where_it_differs'], 0], T['T20H'])
    eq('T20 cells where the machine reading differs, by column', [hr['cells_where_it_differs_by_column'][k_] for k_ in RD_COLS], T['T20C'])
    mine = {(e_['pdf_page'], e_['row_on_page']): [k_ for i_, k_ in enumerate(RD_COLS) if flat2(e_[k_]) != flat2(RDM.get((e_['pdf_page'], e_['row_on_page']), [[]] * 6)[i_])] for e_ in RDT}
    eq("T20 the cells where the two readings differ, recomputed here from the two pinned files, are the key's, row by row (places that differ)", [],
       sorted('page %d row %d' % (x_['fr_page'], x_['row_on_page']) for x_ in t20['washington_rows'] if mine.get((x_['pdf_page'], x_['row_on_page'])) != x_['columns_where_the_machine_cell_reading_differs']))
    eq("T20 the rows the bundle carries stand at the key's places, in the key's order", [(x_['fr_page'], x_['row_on_page']) for x_ in t20['washington_rows']], [at(r) for r in RDREC])
    short = {'Tribe': 'tribe', 'ICWA agent (the cell)': 'agent', 'Mailing address': 'mailing_address', 'Phone': 'phone', 'Fax': 'fax', 'E-mail': 'email'}
    eq("T20 each record names the cells where the machine reading differs, and they are the key's (places that differ)", [],
       sorted(place(r) for r, x_ in zip(RDREC, t20['washington_rows']) if [short.get(c_.strip()) for c_ in r['fields'].get('Cells Where The Machine Reading Differs', '').split(',') if c_.strip() != 'none'] != x_['columns_where_the_machine_cell_reading_differs']))
    eq("T20 the machine file holds the key's count of table rows on each page (the key found them by counting black pixels)", t20['table_rows_found_by_pixel_count'], {str(p_['pdf_page']): len(p_['table_rows']) for p_ in _rdm['pages']})
    _pl = subprocess.run(['pdfimages', '-list', '-f', '32', '-l', '37', os.path.join(a.inputs, 'fr', 'fr_2026-10420.pdf')], capture_output=True, text=True).stdout.splitlines()[2:]
    eq('T20 each of PDF pages 32 to 37 of the pinned notice holds one picture at 300 dpi, one bit a pixel (read here with pdfimages)', [['32', '1', '300'], ['33', '1', '300'], ['34', '1', '300'], ['35', '1', '300'], ['36', '1', '300'], ['37', '1', '300']],
       [[c_[0], c_[7], c_[12]] for c_ in (l_.split() for l_ in _pl) if c_])
    eq('T20 the bundle says no person has checked the reading: the manifest, both reading files and the release line of every record', [False, False, False, True],
       [ARD.get('checked_by_a_person'), json.load(open(RD_FILES['typed_reading'], encoding='utf-8'))['checked_by_a_person'] if RD_THERE else None, _rdm.get('checked_by_a_person'),
        bool(RDREC) and all('no person has checked the reading' in r['release'] for r in RDREC)])
    eq('T20 the printed fields are the six cells of the table, typed and machine, under the labels the manifest gives', [RD_COLS, 6, 6], [ARD.get('printed_fields'), len(set(TL.values())), len(set(ML.values()))])

    # F12
    kf = kf12['facts']
    eq('F12 facts: Northwest entries, Washington entries, entries with no fax printed, cells, cells the machine reads the same, cells where it differs, cells checked by a person',
       [kf['northwest_region_entries'], kf['washington_entries'], kf['entries_with_no_fax_printed'], kf['cells'], kf['cells_where_the_machine_reading_equals_the_typed_one'], kf['cells_where_it_differs'], kf['cells_checked_by_a_person']],
       list((T['T20'] or [None] * 3)[:3]) + list(T['T20H'] or [None] * 4))
    eq('F12 the statement carries the same counts and says no person has checked the reading', True,
       all(w_ in f12['statement'] for w_ in (f"has {kf['northwest_region_entries']} entries", f"{kf['washington_entries']} of them give a Washington mailing address", 'No person has checked the reading', 'page pictures')))
    for ms in kf12['must_say']:
        eq(f'F12 must say, in the finding and in the admin edition: {ms[:70]}', True, any(ms in x for x in f12['not_shown']) and noq(ms) in ADMQ)
    eq('F12 is an admin finding, held because it rests on a reading (reason ocr_only), a candidate and not a found fact, with no duty-holder', ['admin', 'ocr_only', 'candidate', True],
       [f12.get('visibility'), f12.get('visibility_reason'), f12.get('status'), 'Duty-holder: none: a fact about the record' in SEC['F12']])
    eq('F12 join: none. Each entry is named by its page and its row on the page, an ID system labeled as not official, and the finding binds exactly the 29 records of the reading', [['federal_register_page_and_row_on_the_page (not an official ID)'], True, kf['washington_entries']],
       [sorted({e['id_system'] for e in ents if e['entity_id'].startswith('91fr30665:')}), sorted(f12['record_ids']) == sorted(r['record_id'] for r in RDREC), f12.get('count')])
    eq('F12 the public edition shows the finding\'s title and says the part is left out; it prints nothing else of it', [True, True],
       ['Washington entries of the designated-agent list in force, as read from its page pictures (admin: no person has checked the reading)' in PUB,
        bool(re.search(r'as read from its page pictures \(admin: no person has checked the reading\)\s*This part is left out of the public edition \(\d+ lines\)', PUB))])

    # X34 and X32: every cell, line for line, with the machine reading beside it where the two differ
    want = {}
    for e_ in RDT:
        m_ = RDM.get((e_['pdf_page'], e_['row_on_page']), [[]] * 6)
        for i_, k_ in enumerate(RD_COLS):
            dif_ = flat2(e_[k_]) != flat2(m_[i_])
            want[(e_['fr_page'], e_['row_on_page'], k_)] = (sqz(MARK.join(e_[k_])), sqz(MARK.join(m_[i_]) or '(the machine read nothing)') if dif_ else '')
    eq('X34 every record of the reading holds each cell as the typed reading file has it, line for line, and the machine reading beside it only where the two differ (places and cells that differ)', [],
       sorted(f'{place(r)} {k_}' for r in RDREC for k_ in RD_COLS if (sqz(r['fields'].get(TL.get(k_, ''), '')), sqz(r['fields'].get(ML.get(k_, ''), ''))) != want.get(at(r) + (k_,))))
    eq('X34 the records of the reading are the 29 Washington rows and no other place', sorted(RD_AT), sorted((at(r)[0] - 30664, at(r)[1]) for r in RDREC))
    eq('X34 every entry the typed reading file holds has WA and a ZIP code in its mailing address cell, and the file marks every other entry of the table with another state', [0, True],
       [sum(1 for e_ in RDT if not re.search(r'\bWA\s+\d{5}', ' '.join(e_['mailing_address']))), RD_THERE and 'WA' not in json.dumps(json.load(open(RD_FILES['typed_reading'], encoding='utf-8'))['other_entries_state_as_read'])])
    for ed_name, lines_ in (('admin edition', ADM_L), ('report', REP_L)):
        got, cur = {}, None
        for l in lines_:
            h_ = re.match(r'(?:### )?Federal Register page (\d{5}), row (\d+): as read from the page picture', squash(l))
            if h_:
                cur = (int(h_.group(1)), int(h_.group(2)))
            elif is_rd_row(l) and cur:
                c_ = rd_cells(l)
                if len(c_) == 4 and c_[0] in short:
                    got[cur + (short[c_[0]],)] = (sqz(c_[1]), '' if c_[2] == 'same' else sqz(c_[2]))
        # the readable edition sets a quoted run in a quote element, so its text has no straight quotation marks: they are left out of both sides for the edition, and kept for the report
        nq = noq if ed_name == 'admin edition' else (lambda v_: v_)
        eq(f'X34 the {ed_name} prints every cell of the 29 entries under its page and row, line for line as the typed reading file has it (places and cells missing or different)', [],
           sorted('page %d row %d %s' % k_ for k_ in want if nq(got.get(k_, ('\x00',))[0]) != nq(want[k_][0])) + sorted('page %d row %d %s (not a row of the reading)' % k_ for k_ in got if k_ not in want))
        eq(f"X32 the {ed_name} prints the machine reading beside each of the {hr['cells_where_it_differs']} cells where the two differ, and 'same' beside every other cell (places and cells that differ)", [],
           sorted('page %d row %d %s' % k_ for k_ in want if nq(got.get(k_, (None, '\x00'))[1]) != nq(want[k_][1])))
    eq("X32 the cells where the two readings differ, as this grader counts them from the two pinned files, are the key's count", hr['cells_where_it_differs'], sum(1 for v_ in want.values() if v_[1]))
    eq("X32 the machine reading is never the cell's value: the typed column and the machine column have their own headers in every table, and their own field names in every record", [True, True, True],
       [all(sum(1 for l in ls_ if squash(l).lstrip('| ').startswith('Cell | As typed from the page picture of Federal Register page') and 'Machine reading, where it differs' in l) == len(RDREC) for ls_ in (ADM_L, REP_L)),
        all('as read' in v_ and 'machine' not in v_ for v_ in TL.values()) and all('machine reading, where it differs' in v_ for v_ in ML.values()), not set(TL.values()) & set(ML.values())])

    # X31: the reading is never printed without the words that say what it is
    heads = [squash(l).lstrip('# ') for l in ADM_L + REP_L if re.match(r'(?:### )?Federal Register page \d{5}, row \d+', squash(l))]
    eq('X31 every table of the reading stands under a heading that carries its Federal Register page and says it was read from the page picture and that no person has checked it', [2 * len(RDREC), []],
       [len(heads), [h_[:40] for h_ in heads if not ('as read from the page picture' in h_ and 'no person has checked this reading' in h_)]])
    eq("X31 every table's own header row says the cell was typed from the page picture of that page and not checked by a person", True,
       all(sum(1 for l in ls_ if re.search(r'As typed from the page picture of Federal Register page \d{5} \(not checked by a person\)', l)) == len(RDREC) for ls_ in (ADM_L, REP_L)))
    eq('X31 every record of the reading carries its Federal Register page, the list and its status, and how it was read', True,
       bool(RDREC) and all(r['fields'].get('Federal Register Page', '').isdigit() and r['fields'].get('List', '').startswith('91 FR 30665') and r['fields'].get('List Status') == 'in force'
                           and 'not checked by a person' in r['fields'].get('How Read', '') and 'from the page picture' in r['fields'].get('How Read', '') for r in RDREC))
    eq('X31 no printed line of the reading that no public record holds stands outside the rows of its own tables, in the admin edition or the reports (how many do)', 0,
       sum(1 for x_ in rd_only_lines if x_ in re.sub(r'\s+', '', ' '.join(l for l in ADM_L + REP_L if not is_rd_row(l)))))
    eq('X31 the totals, the finding and the count unit say the entries are as read and unchecked', True,
       'no person has checked the reading' in next((t_['what'] for t_ in man['totals'] if t_['id'] == 'T20'), '') and 'not checked by a person' in (f12.get('count_unit') or ''))

    # X33: nothing is said about whether the reading agrees with the other two tables
    AGREE = re.compile(r"\b(agrees?|matche[sd]|is the same as|are the same as|equals?|confirms?|consistent|differs?|conflicts?|changed|updated|replaced|new agent|still|no longer)\b", re.I)
    OKAY = re.compile(r"nothing is said about whether they agree|nothing (here )?says (the|this) listing and that list agree|is matched to no other record|matched to nothing|is matched to a row|no entry is matched|No entry of the reading is matched|"
                      r"not matched to each other|are not matched|no row of one is matched|no change between them is stated|nothing is said about any difference between them|no difference is stated|"
                      r"any statement that a row of the listing is what the Federal Register list in force prints|the listing may have changed since|any statement about when a row changed|any statement of change between the 2025 list and the listing|"
                      r"Nothing else in the record changed|nothing else in the record changed|Changed since|Where the machine reading differs|where it differs|the machine reading differs|machine reading (of the same cell )?has the same characters|"
                      r"two readings of one page, not a conflict between documents|not a conflict between documents|no conflict between them is recorded", re.I)
    talk = [l for l in PUB_L + ADM_L + REP_L if not in_dir_row(l) and re.search(r'\breading\b|list in force', l) and re.search(r"BIA's (own )?listing|\blisting\b|2025 (Federal Register )?list", l)]
    eq("X33 no line says the reading agrees with, differs from or changed from BIA's listing or the 2025 list, or that an agent changed or stayed (lines that set the reading beside either source were found, and none compares them)", [True, 0],
       [len(talk) >= 6, sum(1 for l in talk if AGREE.search(OKAY.sub('', l)))])
    eq('X33 nothing in the bundle counts or flags agreement between the reading and the other two tables: no field of a reading record and no key of the manifest block on the reading compares them', [],
       sorted({k_ for r in RDREC for k_ in r['fields'] if re.search(r"agree|match|bia|listing|2025|changed", k_, re.I)} | {k_ for k_ in ARD if re.search(r"agree|match|bia|listing|2025|changed", k_, re.I)}))
    eq('X33 the admin edition says nothing is said about whether they agree', True, 'nothing is said about whether they agree' in ADM)
    # nothing of a row outside Washington: the machine file holds every row of pages 32 to 37, and none of the others may be carried
    num_ = lambda cells_: set(re.findall(r'\(\d{3}\)\d{3}-\d{4}', re.sub(r'\s+', '', ' '.join(' '.join(c_) for c_ in cells_)))) | set(EMAIL.findall(re.sub(r'\s+', '', ' '.join(''.join(c_) for c_ in cells_[5:6]))))
    wa_vals = set().union(*[num_(RDM[k_]) | num_([e_[c_] for c_ in RD_COLS]) for e_ in RDT for k_ in [(e_['pdf_page'], e_['row_on_page'])] if k_ in RDM]) if RDT else set()
    other_vals = sorted(set().union(*[num_(v_) for k_, v_ in RDM.items() if k_ not in RD_AT]) - wa_vals) if RDM else []
    known = re.sub(r'\s+', '', _others)
    eq('X34 the machine file was read for this check: phone numbers, fax numbers and e-mail addresses it reads on rows outside Washington', True, len(other_vals) >= 16)
    eq('X34 no phone number, fax number or e-mail address that the machine file reads only on a row outside Washington is anywhere in the bundle or either edition, unless a public record of the bundle holds it (how many are)', 0,
       sum(1 for v_ in other_vals if v_ in ALL_FLAT and v_ not in known))
    g6, g11 = (next((x for x in gaps if w_ in x['required_item']), {'blocks': '', 'why_required': ''}) for w_ in ('designated-agent list in force', 'as the Federal Register list in force'))
    eq('gaps G06 and G11 say that the reading is unchecked and held in the admin edition, and G06 holds back any public statement of what the list in force prints', [True, True],
       [all(w_ in g6['blocks'] for w_ in ('any public statement of what the list in force prints', 'no person has checked the reading', 'held in the admin edition')),
        'unchecked and held in the admin edition' in g11['why_required']])
dif = t18['copies_differ'][0]
both_cells = f"| {dif['text_copy_prints']} | {dif['pdf_prints']} | {STATUS25} |"
eq("X27 the one cell GPO's two copies print differently is shown with both values, in the entry's own row, in both editions and the report", [1, 1, 1],
   [sum(1 for l in ls_ if bare(l).startswith(dif['tribe_as_printed'] + ' | ') and both_cells in bare(l)) for ls_ in (PUB_L, ADM_L, REP_L)])
dif_lines = [l for l in PUB_L + ADM_L + REP_L if not in_dir_row(l) and re.search(r"two copies|text copy and (its|the) PDF|both ways", l)]
eq("X27 neither value is called the right one: the sentences on that cell carry no word that picks one", [[], True],
   [[l[:90] for l in dif_lines if re.search(r'\b(correct|wrong|error|typo|mistake|truncat\w*|cut off|should (read|be)|misprint|the right one is|is right)\b', l.replace('neither is called the right one', ''), re.I)],
    all('neither is called the right one' in tx for tx in (PUB, ADM))])
bia_lines = [(n_, l) for n_, ls_ in (('public', PUB_L), ('admin', ADM_L), ('reports', REP_L)) for l in ls_ if is_bia_row(l)]
eq("X28 the rows of BIA's listing were found for this check (three tables of 29 rows in each edition and in the reports)", [87, 87, 87], [sum(1 for n_, l in bia_lines if n_ == k_) for k_ in ('public', 'admin', 'reports')])
eq("X28 every table of BIA's listing stands under a caption that carries the date its data was last edited and the date it was read", [[], [], []],
   [under_caption(ls_, is_bia_row, 'Row | Tribe | ', (f'data last edited {EDITED}', f'read {READ_ON}')) for ls_ in (PUB_L, ADM_L, [x.lstrip('# ') for x in REP_L if x.strip() and not re.fullmatch(r'[|: -]+', x.strip())])])
eq("X28 every record of the listing carries both dates, and so does its release line", True,
   all(r['fields'].get('Listing Data Last Edited') == EDITED and r['fields'].get('Listing Read On') == READ_ON and EDITED in r['release'] and READ_ON in r['release'] for r in BREC) and len(BREC) == t19['washington_rows'])
SAME = re.compile(r"listing (is|equals|matches|agrees with|is the same as|reflects|reproduces) (the |that )?(Federal Register )?list|(is|are) what the Federal Register list in force prints|as published in the Federal Register list in force|"
                  r"listing and (that|the) list agree|official list in force says", re.I)
eq('X28 no line presents the listing as what the Federal Register list in force prints (outside the sentences that say nothing here says so)', [[], True],
   [[l[:90] for l in PUB_L + ADM_L + REP_L if SAME.search(re.sub(r"nothing here says (the|this) listing and that list agree|any statement that a row of the listing is what the Federal Register list in force prints", '', l))],
    all('nothing here says the listing and that list agree' in tx for tx in (PUB, ADM))])
CHG = re.compile(r"\bagents? (has |have |was |were )?(changed|been replaced|replaced|stayed|left|remained)\b|\b(replaced|succeeded) by\b|\bno longer (the|listed|an agent|its agent)|\bnew agent|\bformer agent|\bprevious agent|"
                 r"\bstill (the|listed as|its) |\bsame agent|\bdifferent agent|\b(added|removed|dropped) since\b|\bchanged (since|from|between)\b|\bdiffers? from the (2025|listing)|\b(both|neither) (list|table)s? (name|show)|"
                 r"\bkept (its|the same) agent|\b\d+ (of the )?(tribes|rows|entries) (have|show|name) (a |the )?(new|same|different)", re.I)
NO_CHG = re.compile(r"no change between them is stated|any statement of change between the 2025 list and the listing|any statement about when a row changed|the listing may have changed since|"
                    r"nothing is said about any difference between them|no difference is stated|Nothing else in the record changed", re.I)
agent_talk = [l for l in PUB_L + ADM_L + REP_L if not in_dir_row(l) and re.search(r'agent|listing|2025 list|2025 Federal Register', l)]
eq('X29 no statement that an agent changed, stayed, left or was replaced, drawn from the two tables', [], [l[:90] for l in agent_talk if CHG.search(NO_CHG.sub('', l))])
eq('X29 the lines that set the two sources apart are there to be checked, and both editions say no difference between them is stated', [True, True],
   [len(agent_talk) >= 20, all('nothing is said about any difference between them' in tx and 'no difference is stated' in tx for tx in (PUB, ADM))])
eq("X29 nothing in the bundle counts or flags a difference between the two tables: no field or manifest key compares them (keys about GPO's two copies of the one 2025 notice are not that)", [],
   sorted(k_ for k_ in set(AGL) | {k2 for v_ in AGL.values() if isinstance(v_, dict) for k2 in v_} | {k2 for r in BREC + FRREC for k2 in r['fields']}
          if re.search(r'chang|same_as|differ|match|compar|versus|_vs_', k_, re.I) and not re.search(r'cop(y|ies)|pdf', k_, re.I)))
eq("X30 every carried row of BIA's listing has address state WA", [], [brow(r) for r in BREC if r['fields'].get('State') != man['scope']['state']])
eq("X30 every carried row equals the pinned row, field for field, under the print rule (row numbers that differ)", [], [brow(r) for r in BREC if b_of(r) != BPIN.get(brow(r))])
wa_bia_vals = {v_ for k_ in BPIN for v_ in BPIN[k_].values() if isinstance(v_, str) and v_} | {v_ for e in FRK for v_ in e.values() if isinstance(v_, str) and v_} | wa_contact_vals
x30 = set()
for r in BLAYER:
    if nrm(r['ICWA_State']) == man['scope']['state']:
        continue
    for k in ('ICWA_Designated_Agent', 'ICWA_Email_1', 'ICWA_Email_2', 'ICWA_Phone_1', 'ICWA_Phone_2', 'ICWA_Fax'):
        v = nrm(r.get(k))
        if len(v) >= 7 and re.search(r'[ @\d]', v) and v not in wa_bia_vals and v in ALL and re.search(r'(?<![0-9A-Za-z])' + re.escape(v) + r'(?![0-9A-Za-z])', ALL):
            x30.add(k)
eq("X30 no agent name, e-mail, phone or fax of a row of BIA's listing outside Washington is anywhere in the bundle or either edition (field names of any hit)", [], sorted(x30))
eq('X30 the pinned listing was read for this check: rows outside Washington', t19['rows'] - t19['washington_rows'], sum(1 for r in BLAYER if nrm(r['ICWA_State']) != man['scope']['state']))
eq('privacy: no person named in the editions (the DCYF report footer names its approver; it must not be carried)', False, 'Cassie' in ALL)

# ---------------------------------------------------------------- cover, seal, end condition
cov_p, cov_a = PUB.split('How to read this, and how to check it')[0], ADM.split('How to read this, and how to check it')[0]
eq('cover: title and both editions', True, K['cover_page']['title'] in cov_p and K['cover_page']['title'] in cov_a and 'Public edition' in cov_p and 'Admin edition' in cov_a)
eq("cover: the decisions of 2026-12-21 are shown: the clinic list is public, and a finding about a tribe's own program comes to Alexander first", True,
   all('Decided by Alexander, 2026-12-21' in c and 'Only the Recognition cards' in c and "lists every Washington row of IHS's facility list" in c and "A finding about a tribe's own program would come to him first" in c
       for c in (cov_p, cov_a)))
eq('cover: the gaps are named', True, all(g['required_item'] in c for g in gaps for c in (cov_p, cov_a)))
eq('how to check: the IHS recount command names the whole IHS download as its folder, and says where its file list is', True,
   all('tribal_icwa_key_recount_v3_ihs.py <ihs_download_dir> out_ihs.json' in tx and '<ihs_download_dir> holds the 25 files listed in pinned_inputs_ihs_sha256.txt' in tx for tx in (PUB, ADM)))
eq('how to check: all four recount commands are printed, with the key file', True,
   all(all(s_ in tx for s_ in ('tribal_icwa_key_recount_v1.py', 'compare_key_to_recount_v1.py', 'tribal_icwa_key_recount_v3_ihs.py', 'compare_key_to_recount_v3_ihs.py',
                               'tribal_icwa_key_recount_v4_agents.py <pinned_inputs_dir>/fr/2025-13018.pdf', 'compare_key_to_recount_v4_agents.py',
                               'tribal_icwa_key_recount_v5_bia_agents.py <bia_download_dir>', 'compare_key_to_recount_v5_bia_agents.py', os.path.basename(a.key))) for tx in (PUB, ADM)))
eq('how to check: the second count of the list in force is printed with its compare command, and both editions say the reading files are kept outside the public repository and what the second count does not check', True,
   all(all(s_ in tx for s_ in ('tribal_icwa_key_recount_v6_list_in_force.py <pinned_inputs_dir>/fr26reading/', 'compare_key_to_recount_v6_list_in_force.py', 'are not in the repository, which is public',
                               'it does not check a letter of the reading')) for tx in (PUB, ADM)))
kdir = os.path.dirname(os.path.abspath(a.key))
eq('how to check: every script the editions name is in the key folder', [], sorted(n_ for n_ in set(re.findall(r'\b((?:tribal_icwa_key_recount|compare_key_to_recount)_\w+\.py)', PUB + ADM)) if not os.path.exists(os.path.join(kdir, n_))))
plist = os.path.join(kdir, 'pinned_inputs_packet_v6_sha256.txt')
eq('how to check: the file list the editions name (pinned_inputs_packet_v6_sha256.txt) is in the key folder and lists exactly the documents of the bundle', [True, sorted(d['doc_id'] for d in docs)],
   [all('pinned_inputs_packet_v6_sha256.txt' in tx for tx in (PUB, ADM)), sorted(l.split()[0] for l in open(plist, encoding='utf-8').read().splitlines() if l.strip()) if os.path.exists(plist) else 'file not found'])
eq('sources: every document printed with bytes and sha256 in both editions', True, all(d['doc_id'] in tx for d in docs for tx in (PUB, ADM)) and REP['01-record.md'].count(' bytes; sha256 ') == len(docs))
pins = {}
for root, _, fs in os.walk(a.inputs):
    for f in fs:
        pins[hashlib.sha256(open(os.path.join(root, f), 'rb').read()).hexdigest()] = f
eq('seal check: every pinned input is a document of the bundle, and nothing else is', sorted(pins), sorted(d['doc_id'] for d in docs))
sums = open(os.path.join(B, 'SHA256SUMS'), 'rb').read()
ok = all(hashlib.sha256(open(os.path.join(B, l.split('  ', 1)[1]), 'rb').read()).hexdigest() == l.split('  ', 1)[0] for l in sums.decode().splitlines())
seal = hashlib.sha256(sums).hexdigest()
eq('seal check: every sealed file matches SHA256SUMS and the seal recomputes', True, ok and json.load(open(os.path.join(B, 'export_meta.json')))['seal'] == seal)
eq('seal check: both editions print this seal', True, seal in PUB and seal in ADM)
eq('editions: the admin edition holds what the public edition leaves out', True, all(re.search(s, ADM) and not re.search(s, PUB) for s in (r'\b0 of 1\b', 'Naming Portland', 'Wellpinit Service Unit')))
adm_totals = {'T07': ' / '.join(map(str, T['T07'])), 'T08': ' / '.join(map(str, T['T08']))}
eq("editions: totals drawn from admin-only records (HCA map colours T07, Lighthouse snapshot T08) are in the admin edition only", [],
   [k for k, v in adm_totals.items() if not any(v in l for l in ADM_L) or any(v in l and re.search(r'HCA|Lighthouse', l) for l in PUB_L)])
eq("editions: no admin-only finding's figures are printed in the public edition (Lighthouse counts, HCA operator counts)", [],
   [l[:90] for l in PUB_L if re.search(r'ICWA contact points Lighthouse serves|by operator type, read from its colours|Naming Portland', l)])
eq('how to check: the printed grade command carries every argument the grader requires', True, all('--inputs' in tx and '--public' in tx and '--admin' in tx for tx in (PUB, ADM)))
eq('editions: the public edition says what it leaves out', True, 'left out of this public edition' in PUB and 'left out of th' not in ADM.split('Admin edition.')[1].split('What is missing')[1])
eq('key named in the manifest; key written before the run', True, man['key'] == f"WA_TRIBAL_HEALTH_ICWA_KEY_v{K['key_version']}.json" and K['key_version'] == '0.6' and K['written_before_run'] is True)
eq('this version names the version it replaces by its seal (v5)', 'd8332f7242f377eb38b7235c37da7bc6ab4acbd6ba1fc70d72f7fe2b2bdebb0e', man.get('supersedes'))
eq('this version says what changed since v5, in both editions: an unchecked reading of the list in force is carried in the admin edition only, and nothing else in the record changed', True,
   all('Changed since version 5' in tx and 'in the admin edition only. No person has checked it. Nothing else in the record changed' in tx for tx in (PUB, ADM)))
eq('the end condition of the key: the reading is printed in the admin edition only (rows of it in the admin edition, in the public edition)', [6 * len(RDT), 0] if RDK else [0, 0],
   [sum(1 for l in ADM_L if is_rd_row(l)), sum(1 for l in PUB_L if is_rd_row(l))])
eq('this version still says what changed since v4, in both editions: the agents are carried from two sources, and nothing else in the record changed', True,
   all('Changed since version 4' in tx and "This version carries the 29 Washington rows of BIA's own listing" in tx and 'labeled superseded. Nothing else in the record changed' in tx for tx in (PUB, ADM)))
eq('this version still says what changed since v3, in both editions', True, all('Changed since version 3' in tx and 'the list is now printed in full' in tx for tx in (PUB, ADM)))

n_ok = len(rows) - fails
for r in rows:
    print(('PASS ' if r['pass'] else 'FAIL ') + r['item'] + ('' if r['pass'] else '\n      ' + r['detail']))
print(f"{n_ok} of {len(rows)} items pass; seal {seal}")
if a.json:
    json.dump({'key': K['key_id'] + ' v' + K['key_version'], 'bundle': man['bundle'], 'seal': seal, 'passed': n_ok, 'items': len(rows), 'rows': rows}, open(a.json, 'w'), indent=1)
sys.exit(1 if fails else 0)
