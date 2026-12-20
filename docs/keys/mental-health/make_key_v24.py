#!/usr/bin/env python3
"""Writes WA_MENTAL_HEALTH_BUNDLE_KEY v0.24 from key v0.23, recount v24 and the sealed v18 bundle. No count is typed by hand:
every value comes from key_recount_v24.py's output (read from the v18 sealed records) or from the v18 bundle's own files.

v19 changes one thing: the hospital-by-hospital cross-vector view that the WA elder-care packet carries
(Alexander, 2026-12-20 18:31 UTC, about the elder-care v24 packet: "All lanes should be like this."). A sealed file
data/cross_vector.json lays 11 record types side by side for each of the 33 roster hospitals, every cell citing the records it
rests on, and counts the hospitals that each pair of findings shares. Report 01 gains a section that states it and the
synopsis gains a short section. Totals T78 to T80 count it. No record, quote, finding, gap, law row, document or spine row
changes.

Psychiatric hospitals and general hospitals with psychiatric unit beds are counted apart in every line (X01: the 9
psychiatric hospitals are never counted with general-hospital units). At a general hospital the citation and cost-report
cells cover the whole hospital. A cell whose source the bundle does not carry (owner rows and prescriber links at the 24
general hospitals, gaps 32f6d8941b5d and b0ff354ca2ed) is blank with that reason, never 0.
Usage: python3 -I make_key_v24.py <key v0.23> <recount v24 output> <v18 bundle dir> <out.json>
"""
import hashlib, json, os, re, sys
K = json.load(open(sys.argv[1])); R = json.load(open(sys.argv[2])); B18 = sys.argv[3]
assert K['key_version'] == '0.23'
sha_f = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
sha_s = lambda s: hashlib.sha256(s.encode('utf-8')).hexdigest()
SJ = lambda items: sha_s('\n'.join(sorted(json.dumps(x, sort_keys=True, ensure_ascii=False) for x in items)))
LJ = lambda v: sha_s(json.dumps(v, sort_keys=True, ensure_ascii=False))
f = lambda v: f'{v:,}'
meta = json.load(open(os.path.join(B18, 'export_meta.json')))
SEAL18 = '5c176382e1b382f8387c3ecd9b4e257d5427d92055e2c17b5174e7fe5a9f5370'
assert meta['seal'] == R['from_seal'] == SEAL18
man = json.load(open(os.path.join(B18, 'manifest.json')))
assert [t['id'] for t in man['totals']][-1] == 'T77' and len(man['totals']) == 77
D18 = lambda n: json.load(open(os.path.join(B18, 'data', n + '.json')))
findings = D18('findings')
gaps = {g['gap_id']: g for g in D18('gaps')}
idx18 = D18('slim_index')
rep18 = {r: open(os.path.join(B18, 'report', r), encoding='utf-8').read() for r in sorted(os.listdir(os.path.join(B18, 'report')))}
assert sorted(rep18) == ['00-synopsis.md', '01-record.md', '02-findings.md', '03-gaps-and-conflicts.md', '04-findings-packet.md']
gfull = lambda p: [g for g in gaps if g.startswith(p)][0]
fid = {x['definition_id']: x['finding_id'] for x in findings}
short = lambda d: d.split('.', 2)[-1] if d.startswith('export.mh.') else d

rows = R['rows']
CELLS = R['cells']
NC = len(CELLS)
assert NC == 11 and len(rows) == 33 and [r['entity_id'] for r in rows] == idx18['facility_entity_ids']
P = [r for r in rows if r['kind'] == 'psychiatric hospital']
G = [r for r in rows if r['kind'] == 'general hospital with psychiatric unit beds']
assert len(P) == 9 and len(G) == 24
NOTC = [int(k) - 1 for k in R['not_carried']]          # 0-based cells not carried at the general hospitals
G_CELLS = [i for i in range(NC) if i not in NOTC]
assert NOTC == [4, 5, 6, 7] and all(r['cells'][i]['value'] is None for r in G for i in NOTC)
assert all(c['value'] is not None for r in P for c in r['cells']) and all(r['cells'][i]['value'] is not None for r in G for i in G_CELLS)
t78 = [sum(1 for r in P if r['cells'][i]['value']) for i in range(NC)]
t79 = [sum(1 for r in G if r['cells'][i]['value']) for i in G_CELLS]
blank_nc = sum(1 for r in rows for c in r['cells'] if c['value'] is None)
pairs = R['pairs']
multi = R['hospitals_in_more_than_one_finding']
t80 = [len(rows), len(rows) * NC, blank_nc, len(pairs), sum(1 for p in pairs if p['hospitals_in_both']), len(multi)]
assert t80 == [33, 363, 96, 6, 0, 0], t80

CELL_NAMES = ['psychiatric beds', 'QCOR citations', 'restraint or seclusion citations', 'rows in the CMS psychiatric quality file',
              'organization owners', 'individual owners', 'prescribers linked by official ID', 'linked prescribers on the exclusion list',
              'FY2024 cost reports', 'Disability Rights Washington reports naming it', 'NPPES organization provider numbers tied through an enrollment row']
G_NAMES = [CELL_NAMES[i] + (' (whole hospital)' if i in (1, 2, 8) else '') for i in G_CELLS]

K['key_version'] = '0.24'
K['written'] = '2026-12-20, before any v19 builder change'
K['written_before_run'] = True
K['status'] = ('Answer key v0.24 for the WA mental-health facilities bundle, written before any v19 builder change. v19 changes one thing: the '
               'hospital-by-hospital cross-vector view of the WA elder-care packet. data/cross_vector.json lays 11 record types side by side for each '
               'of the 33 roster hospitals (T29), every cell citing the records it rests on, and counts the hospitals each pair of findings shares; '
               'report 01 gains its section, the synopsis gains a short section, and T78 to T80 count it. Psychiatric hospitals and general hospitals '
               'with psychiatric unit beds are counted apart. Every v18 record, quote, finding, gap, law row, document, spine row and total T01 to T77 '
               'stays as sealed.')
K['expected_totals'] += [
    {'id': 'T78', 'what': ('Cross-vector view (data/cross_vector.json), hospital by hospital: of the 9 active psychiatric hospitals (T02), those with a value '
                           f"above zero in each of the 11 cells, in cell order: {' / '.join(CELL_NAMES)}"),
     'value': t78, 'count_unit': 'psychiatric hospitals (CCN) per cell'},
    {'id': 'T79', 'what': ('Cross-vector view: of the 24 general hospitals with psychiatric unit beds (T28), those with a value above zero in each of the 7 '
                           f"cells carried for them, in cell order: {' / '.join(G_NAMES)}; the other 4 cells (owners and linked prescribers) are not "
                           'carried for them and stay blank, never zero'),
     'value': t79, 'count_unit': 'general hospitals with psychiatric unit beds (CCN) per cell'},
    {'id': 'T80', 'what': ('Cross-vector view: hospital rows / cells / cells blank because their source is not carried / pairs of findings / pairs that '
                           "share a hospital / roster hospitals in more than one finding (distinct CCN in both findings' record sets)"),
     'value': t80, 'count_unit': 'rows; cells; cells; pairs; pairs; hospitals (CCN)'}]

DOCC = {0: ['8c83318826ef'], 1: ['65ef35c3bca9'], 2: ['65ef35c3bca9'], 3: ['4fd4cb5df839'], 4: ['4886fc907dd6'], 5: ['4886fc907dd6'],
        6: ['58ce1d32a1f2'], 7: ['af5addad6153', '58ce1d32a1f2'], 8: ['291749abb7dc'], 9: ['cb06bcdc5eff'], 10: ['91968ae618cc', 'd7ce302f7319']}
docs18 = {x['doc_id'][:12] for x in D18('documents')}
assert all(p in docs18 for v in DOCC.values() for p in v)
HEAD = '## Cross-vector view: hospital by hospital (T78 to T80)'
PAIR_HEAD = '### Hospitals in both of two findings'
NOT_SHOWN = [
    ('cause: two facts sitting side by side do not show that one led to the other', ['D:8c83318826ef']),
    ('whole hospital: at a general hospital, citations and cost reports are filed for the whole hospital, not the psychiatric unit alone',
     ['G:' + '2d47d418f944', 'G:' + '81b862ac97fd']),
    ('self-reported: rows in the CMS psychiatric quality file are what each hospital reports to CMS, unverified', ['D:4fd4cb5df839']),
    ("links: a prescriber linked by official ID reassigns Medicare billing to the organization that holds the hospital's enrollment; the link does not "
     'show where the prescriber practices or whom they see', ['D:58ce1d32a1f2']),
    ('not carried: owner rows and official-ID prescriber links are not carried for the 24 general hospitals, so those cells are blank, never zero',
     ['G:32f6d8941b5d', 'G:b0ff354ca2ed']),
    ('names: a Disability Rights Washington report is counted only where it names the hospital by its exact CMS name; a report that uses another name '
     'for it is not counted', ['D:cb06bcdc5eff']),
    ('counts: every cell is a count or a value as published; nothing is added up across cells and no hospital is put ahead of another', ['D:8c83318826ef'])]
for _, cs in NOT_SHOWN:
    for c in cs:
        k, p = c.split(':')
        assert (p in docs18) if k == 'D' else any(g.startswith(p) for g in gaps), c

cell_lines = []
for i, (cv, cf) in enumerate(zip(CELLS, CELL_NAMES)):
    field = cv['field']
    pp = f"{t78[i]} of 9 psychiatric hospitals"
    if i in NOTC:
        gg = 'general hospitals with psychiatric unit beds: not carried'
        g_tok = R['not_carried'][str(i + 1)]['gap_id_prefix']
    else:
        gg = f"{t79[G_CELLS.index(i)]} of 24 general hospitals with psychiatric unit beds"
        if i in (1, 2, 8):
            gg += ' (whole hospital, not the psychiatric unit alone)'
        g_tok = None
    cell_lines.append({'n': i + 1, 'starts': f'- {field}: ', 'must': [pp, gg], 'doc_prefixes': DOCC[i], 'gap_prefix': g_tok})

def cell_txt(v):
    return 'not carried' if v is None else f(v)

table_rows = {}
for r in rows:
    fs = '; '.join(short(x) for x in r['in_findings']) or 'none'
    table_rows[r['entity_id']] = [r['entity_id'], r['name_as_listed'], r['kind']] + [cell_txt(c['value']) for c in r['cells']] + [fs]
pos_rid = {r['entity_id']: r['cells'][0]['record_ids'][0] for r in rows}
assert all(len(r['cells'][0]['record_ids']) == 1 for r in rows)

rid_lines = sorted(f"{r['entity_id']}|{n + 1}|{','.join(c['record_ids'])}" for r in rows for n, c in enumerate(r['cells']))
K['cross_vector_v24'] = {
    'file': 'data/cross_vector.json',
    'order': '33 hospital rows in CCN order, then the 6 finding_overlap rows in pair order (definition ids sorted), then the not_shown row; nothing else',
    'layers': {'hospital': 'L2', 'finding_overlap': 'L2', 'not_shown': 'L4'},
    'view_id_rule': "sha256 of 'hospital|<CCN>', 'overlap|<finding_id>|<finding_id>' (the pair in definition id order) and 'view|not_shown'",
    'row_keys': {'hospital': ['cells', 'entity_id', 'finding_ids', 'in_findings', 'kind', 'layer', 'name_as_listed', 'view', 'view_id'],
                 'finding_overlap': ['ccns', 'finding_ids', 'findings', 'hospitals_in_both', 'layer', 'rule', 'view', 'view_id'],
                 'not_shown': ['layer', 'not_shown', 'vectors', 'view', 'view_id']},
    'cell_keys': ['blank_reason', 'field', 'record_ids', 'value', 'vector'],
    'cell_keys_not_carried': ['blank_reason', 'field', 'gap_id', 'record_ids', 'value', 'vector'],
    'cells': CELLS,
    'kinds': {r['entity_id']: r['kind'] for r in rows},
    'names_as_listed': {r['entity_id']: r['name_as_listed'] for r in rows},
    'name_rule': "name_as_listed is the hospital's FAC_NAME on its CMS POS record (the record of cell 1); no other name of any kind is in the file",
    'cell_values_by_ccn': R['cell_values_by_ccn'],
    'cell_record_counts_by_ccn': R['cell_record_counts_by_ccn'],
    'cell_record_ids_sha256': sha_s('\n'.join(rid_lines)),
    'cell_record_ids_rule': "sha256 of the sorted lines '<CCN>|<cell number>|<record ids sorted, comma-joined>', one per cell",
    'zero_reasons': R['zero_reasons'],
    'zero_rule': 'a cell that cites no record has value 0 and the zero reason of its cell number, word for word',
    'not_carried': {k: {'gap_id': gfull(v['gap_id_prefix']), 'reason': v['reason']} for k, v in R['not_carried'].items()},
    'not_carried_rule': ('at each general hospital with psychiatric unit beds, cells 5 to 8 have value null, no record ids, the not-carried reason of their '
                         'cell number word for word and gap_id the keyed gap; no psychiatric hospital cell is null'),
    'in_findings_by_ccn': {r['entity_id']: r['in_findings'] for r in rows},
    'finding_ids': fid,
    'pairs': [{'findings': p['findings'], 'finding_ids': [fid[x] for x in p['findings']], 'ccns': p['ccns'], 'hospitals_in_both': p['hospitals_in_both']}
              for p in pairs],
    'pair_rule': "distinct CCN in both findings' record sets",
    'vectors': sorted({c['vector'] for c in CELLS}),
    'not_shown': [t for t, _ in NOT_SHOWN],
    'section_heading': HEAD,
    'section_intro_italic': True,
    'section_first_line_must': ['data/cross_vector.json', '33 rows of 11 cells', 'official IDs'],
    'cell_lines': cell_lines,
    'pair_heading': PAIR_HEAD,
    'pair_line_rule': "'- <definition id without export.mh.> and <definition id without export.mh.>: <n> hospitals in both. [F:<first 12 of each finding id>]'",
    'none_in_two_line_must': ['No roster hospital is in more than one finding'],
    'not_shown_line_rule': "'- Not shown by this view: <not_shown text>. ' followed by its cites",
    'not_shown_cites': {t: cs for t, cs in NOT_SHOWN},
    'table_header_starts': '| CCN | Hospital as CMS lists it | Kind |',
    'table_rows': table_rows,
    'table_row_rule': ("one row per roster hospital, in CCN order: '| ' + the cells of table_rows joined by ' | ' + ' | [R:<first 12 of its CMS POS "
                       "record id>] |'; a null value prints 'not carried', a number prints with thousands commas"),
    'pos_record_ids': pos_rid,
    'section_ban_regex': r'\b(rank(s|ed|ing)?|top|worst|best|most|least|higher|lower|caused|due to|as a result|more than any|fewer than any|score[sd]?)\b',
    'section_ban_numbers_from': 'synopsis.ban_numbers (sums of populations never added together)'}

# synopsis: a new section before 'What public files cannot show'
SY = K['synopsis']
H6 = '## 6. Hospital by hospital'
assert SY['headings_in_order'][-1] == '## What public files cannot show' and H6 not in SY['headings_in_order']
SY['headings_in_order'] = SY['headings_in_order'][:-1] + [H6, SY['headings_in_order'][-1]]
SY['section_must'][H6] = [['11 kinds', '33 hospitals', 'official IDs'], ['more than one', '6 pairs', '0 hospitals'],
                          ['24 general', 'not carried', 'never zero']]
SY['section_6_rule_v24'] = ("section 6 cites the four findings in its 'more than one' line and gaps 32f6d8941b5d and b0ff354ca2ed in its 'not carried' "
                            'line; it holds no new number beyond the T78 to T80 totals and the roster counts')

K['retired_traps'] += [{'id': 'X120', 'replaced_by': 'X128',
                        'why': ('X120 checked v18 against v17; v19 adds data/cross_vector.json, totals T78 to T80, a report 01 section and a synopsis '
                                'section. X128 checks v19 against v18.')}]
K['traps_must_not_appear'] = [t for t in K['traps_must_not_appear'] if t['id'] != 'X120']
for t in K['traps_must_not_appear']:
    if t['id'] == 'X100':
        t['check'] += ' [v0.24: headings_in_order holds the new section 6 before the last section]'
assert sum(1 for t in K['traps_must_not_appear'] if '[v0.24:' in t['check']) == 1
K['traps_must_not_appear'] += [
    {'id': 'X121', 'trap': 'A cross-vector file that is not the one view keyed here',
     'check': ('data/cross_vector.json is listed in SHA256SUMS and hashes to its listed value; it holds, in order, the 33 hospital rows (CCN order, entity '
               'ids = slim_index facility_entity_ids), the 6 finding_overlap rows (pair order) and the not_shown row, nothing else; each row carries '
               "exactly its row_keys, its layer and the view_id of view_id_rule; each hospital row's kind and name_as_listed are as keyed and the name equals "
               'FAC_NAME on the CMS POS record of its cell 1')},
    {'id': 'X122', 'trap': 'A cell that does not say what the records say, or a blank counted as zero',
     'check': ('each hospital row has the 11 cells in keyed order, vector and field word for word, exactly the keyed cell keys; values equal '
               'cell_values_by_ccn; record id counts equal cell_record_counts_by_ccn and the record ids hash to cell_record_ids_sha256; every cited record '
               'is in records.json; zero_rule and not_carried_rule hold; no cell value is a string or a fraction')},
    {'id': 'X123', 'trap': 'A hospital put in a finding it is not in, or an overlap counted another way',
     'check': ("each hospital row's in_findings equals in_findings_by_ccn and its finding_ids the matching finding ids; the 6 finding_overlap rows carry "
               'the keyed pairs (definition ids and finding ids), ccns and hospitals_in_both, rule = pair_rule; the not_shown row lists not_shown word for '
               'word and the keyed vectors')},
    {'id': 'X124', 'trap': 'The view counted in a total that mixes psychiatric hospitals with general-hospital units',
     'check': ('T78, T79 and T80 equal the keyed values in the manifest and the slim index; T78 counts the 9 psychiatric hospitals only and T79 the 24 '
               'general hospitals only (recounted from cross_vector.json); T80 is recounted from cross_vector.json')},
    {'id': 'X125', 'trap': 'The cross-vector section without its counts, pairs, limits or table',
     'check': ("report 01 has the section headed section_heading; its first line after the heading is italic; its first '- ' line holds every "
               "section_first_line_must string; for each cell line, exactly one '- ' line starts with its starts text, holds both must strings and cites "
               'every doc prefix as [D:...] and the gap prefix as [G:...] when keyed; under pair_heading, one line per pair as pair_line_rule says; one line '
               'holding none_in_two_line_must; one line per not_shown text as not_shown_line_rule says, with its keyed cites; one table whose header starts '
               'table_header_starts and whose rows are exactly table_row_rule, every row with the same number of cells')},
    {'id': 'X126', 'trap': 'The view read as a ranking, a cause or a sum of populations',
     'check': ('no line of the cross-vector section or of synopsis section 6 matches section_ban_regex (case-insensitive) or holds a synopsis.ban_numbers '
               'value at a number boundary; synopsis section 6 cites the four findings and gaps 32f6d8941b5d and b0ff354ca2ed')},
    {'id': 'X127', 'trap': 'A person named in the cross-vector file',
     'check': ('the only name in data/cross_vector.json is name_as_listed of the hospital rows (name_rule); no cell carries any field beyond its cell keys, '
               'so no prescriber, owner or listing name is copied into it')},
    {'id': 'X128', 'trap': 'Anything besides the cross-vector view moving in v19',
     'check': ("contradictions, documents, entities, findings, gaps, law, quotes, records, records_spine, routing and spine are byte-identical to v18's; "
               "manifest totals and slim index totals without T78 to T80 equal v18's; the slim index equals v18's apart from its totals and supersedes "
               "(which names v18 and its seal); reports 02, 03 and 04 are byte-identical; report 01 without the T78 to T80 lines and the new section, "
               "and the synopsis without section 6, equal v18's (trailing newlines aside)")}]

kept = {k: v for k, v in idx18.items() if k not in ('supersedes', 'totals')}
K['unchanged_v24'] = {
    'from_seal': SEAL18,
    'data_file_sha256': {n: sha_f(os.path.join(B18, 'data', n + '.json'))
                         for n in ('contradictions', 'documents', 'entities', 'findings', 'gaps', 'law', 'quotes', 'records', 'records_spine', 'routing', 'spine')},
    'totals_sha256': LJ(man['totals']),
    'slim_index_without_totals_and_supersedes_sha256': LJ(kept),
    'slim_index_totals_sha256': LJ(idx18['totals']),
    'supersedes': 'wa-mental-health-facilities-cms-2026q3-v18, seal ' + SEAL18,
    'report_sha256': {r: sha_s(t) for r, t in rep18.items()},
    'report_sha256_rstripped': {r: sha_s(t.rstrip('\n')) for r, t in rep18.items()},
    'report_rules': {
        '02': 'byte-identical', '03': 'byte-identical', '04': 'byte-identical',
        '01': ('split on newlines; drop the lines starting "- T78.", "- T79." and "- T80." and every line from the new section heading to the next "## " '
               'heading or the end; join with newlines, strip trailing newlines and compare with report_sha256_rstripped'),
        '00': ('split on newlines; drop every line from "## 6. Hospital by hospital" to the next "## " heading; join with newlines, strip trailing newlines '
               'and compare with report_sha256_rstripped')},
    'rule': 'v19 = v18 plus data/cross_vector.json, totals T78 to T80, one report 01 section and synopsis section 6'}
K['decision_v24'] = {
    'basis': ("Alexander 2026-12-20 18:31 UTC, about the WA elder-care v24 packet: \"All lanes should be like this. Look this output this is amazing\". "
              'The coordinator listed what to match: cover, cited synopsis, one page per finding with its law and named entities, a cross-finding '
              'section, sources with fingerprints and how to check, public and admin editions; key first. The cover, the synopsis and the two editions '
              'were already in place. The cross-finding section is sealed (this key); the finding pages, sources table and how-to-check pages are the '
              'readable view (renderer, outside the seal).'),
    'one_change': 'the hospital-by-hospital cross-vector view (data/cross_vector.json), its report 01 section, synopsis section 6 and totals T78 to T80',
    'not_changed': 'every v18 data file other than the slim index totals; reports 02 to 04; every total T01 to T77',
    'standing_rule': ("Alexander 2026-12-20 03:23 UTC: the national slices get the same view, under their own key.")}
json.dump(K, open(sys.argv[4], 'w'), indent=1, ensure_ascii=False)
print('written v0.24', len(K['traps_must_not_appear']), [t['id'] for t in K['expected_totals'][-3:]], t78, t79, t80)
for cl in cell_lines:
    print(cl['starts'], '|', ' ; '.join(cl['must']), cl['doc_prefixes'], cl['gap_prefix'])
