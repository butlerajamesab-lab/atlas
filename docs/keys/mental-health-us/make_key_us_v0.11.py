#!/usr/bin/env python3
"""Writes US_MENTAL_HEALTH_FEDERAL_SLICE_KEY v0.11 from key v0.10, the sealed v7 slices and roll-up, and the independent
recount key_recount_us_v0.11.py, before builder 0.8.0 is written and before anything is built under v0.11. No number is typed
by hand: every count comes from the recount output, every pin from the sealed v7 files.

Why: Alexander, 2026-12-20 18:31 UTC, about the WA elder-care v24 packet: "All lanes should be like this. Look this output this
is amazing". WA mental health bundle v19 (WA key v0.24) seals that packet's cross-finding part: a hospital-by-hospital view that
sets 11 kinds of public record side by side for each roster hospital, every cell citing its records and every blank saying why.
His standing rule of 2026-12-20 03:23 UTC: what WA carries, every state carries, with WA as the proof set. So each federal
slice (national v8) gets the same view over its own roster, with the same 11 cells in the same order, and the roll-up gets the
sums over the 52 slices. Nothing else changes.

The federal slices state no findings (their gap: the WA line's finding definitions are not run in them), so no hospital is in a
finding and there are no finding pairs: the view's findings column says "not run", never "none". Where a slice does not carry a
cell's source, the cell is blank (value null) with its reason and the gap that names it, never 0:
  cells 5 and 6 (owners) at general hospitals: the slice's existing gap "Owner rows for the general hospitals ...";
  cells 7 and 8 (prescribers linked by official ID, and those of them on the exclusion list): no slice builds these links, so
                v0.11 adds one gap per slice and one in the roll-up that says so (the WA bundle builds them for Washington);
  cell 10 (protection and advocacy reports): the slice's existing gap "Reports of <state>'s protection and advocacy system ...".
A bed count that the CMS POS record itself leaves empty (4 psychiatric hospitals: AR, FL, PR, TX) is blank too, citing that
record, never 0.

What v0.11 adds:
- template.cross_vector_v0.11: the file, its rows, cells, reasons, report 01 section and the readable rules.
- template.synopsis: '## 6. Hospital by hospital' (slices) and '## 5. Hospital by hospital' (roll-up) before the cannot-show list.
- per_jurisdiction[st]: N53, N54, N55 (totals), cross_vector_v0.11 (every value of the view), prescriber_links_v0.11 (the gap),
  synopsis additions, unchanged_from_v7 (the sealed v7 slice pinned).
- rollup: N56, N57, N58 (sums over the slices), cross_vector_v0.11, prescriber_links_v0.11, unchanged_from_v7.
- regression_wa_v0.11: the WA slice's view equals WA bundle v19's (T78, T79) cell for cell: WA is the proof set.
- not_run_from_v0.11: X31, X49, X50, X53, X54, X57 and X59 pin v8 to v2, v5 and v6 files that v8 changes by design (new totals,
  one new gap, one new report 01 section, one new synopsis section). Each passed on v7 (graded 2026-12-20 under v0.10), and X68
  (slices) and X70 (roll-up) pin v8 to v7 byte for byte apart from the one change, so every earlier pin still holds through v7.
  Same precedent as not_run_from_v0.8 (X40 and X42).
- traps X60 to X70.
v0.10 is kept beside this file, unchanged.
Usage: python3 -I make_key_us_v0.11.py <key_v0.10.json> <parent folder of the sealed v7 slices and roll-up> <recount output json> <out.json>
"""
import hashlib, json, os, re, sys
K = json.load(open(sys.argv[1])); V7 = sys.argv[2]; RC = sys.argv[3]; OUT = sys.argv[4]
assert K['version'] == '0.10'
R = json.load(open(RC))
assert R['from_version'] == 'v7' and len(R['per_jurisdiction']) == 52
sha = lambda s: hashlib.sha256(s.encode('utf-8')).hexdigest()
fsha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
sj = lambda x: json.dumps(x, sort_keys=True, ensure_ascii=False)
items_sha = lambda xs: sha('\n'.join(sorted(sj(x) for x in xs)))
S12 = lambda h: h[:12]
GT = 'scope_limit'
MOVE = {'manifest.json', 'data/gaps.json', 'data/slim_index.json', 'report/00-synopsis.md', 'report/01-record.md', 'report/03-gaps-and-conflicts.md'}
SEC = '## Cross-vector view: hospital by hospital (N53 to N55)'
RSEC = '## Hospital by hospital, across the slices (N56 to N58)'
INTRO = ('_Facts set beside each other, hospital by hospital. Nothing is added up across record types and no hospital is put ahead of another. '
         'Every cell in data/cross_vector.json lists the records it comes from, and every blank says why._')
RINTRO = ('_The sums over the 52 slices of the hospital-by-hospital view each slice seals. Nothing is added up across record types and no hospital '
          'or state is put ahead of another._')
H6, H5R = '## 6. Hospital by hospital', '## 5. Hospital by hospital'
CELLS = R['cells']
assert [c['n'] for c in CELLS] == list(range(1, 12))
P_CARRIED, U_CARRIED = R['psych_carried_cells'], R['unit_carried_cells']
assert P_CARRIED == [1, 2, 3, 4, 5, 6, 9, 11] and U_CARRIED == [1, 2, 3, 4, 9, 11]
WHOLE = (2, 3, 9)
SHORT = ['psychiatric beds', 'QCOR citations', 'restraint or seclusion citations', 'rows in the CMS psychiatric quality file', 'organization owners',
         'individual owners', 'prescribers linked by official ID', 'linked prescribers on the exclusion list', 'FY2024 cost reports',
         "protection and advocacy reports naming it", 'NPPES organization provider numbers tied through an enrollment row']
COLS = ['Beds', 'Citations', 'Restraint or seclusion', 'Quality rows', 'Owner organizations', 'Owner people', 'Linked prescribers',
        'Linked prescribers excluded', 'Cost reports', 'Protection and advocacy reports', 'Provider numbers']
DOC = {k: v for k, v in R['doc_ids'].items()}
CELL_DOCS = {}
for n, streams in R['cell_doc_streams'].items():
    CELL_DOCS[int(n)] = sorted({S12(DOC[s]) for s in streams})
PARTD_DOC, LEIE_DOC = None, None   # set per slice from documents.json (no record stream reaches the not-built cells)
NC = R['not_carried_reasons']
BLANK = R['blank_on_record_reason']
ZERO = {int(k): v for k, v in R['zero_reasons'].items()}   # cell number (1-based) -> zero reason
assert set(ZERO) == {2, 3, 4, 5, 6, 9, 11}
NOT_SHOWN = [
    ('cause: two facts sitting side by side do not show that one led to the other', ['D:pos']),
    ('whole hospital: at a general hospital, citations and cost reports are filed for the whole hospital, not the psychiatric unit alone',
     ['G:qcor_whole_hospital', 'G:cost_report_whole_hospital']),
    ('self-reported: rows in the CMS psychiatric quality file are what each hospital reports to CMS, unverified', ['D:ipf']),
    ('not built: official-ID links between prescribers and these hospitals are not built in the federal slices, so the two prescriber cells are blank, never zero',
     ['G:links']),
    ("not carried: owner rows are not carried for the general hospitals with psychiatric unit beds, and the reports of the state's protection and advocacy "
     'system are not read, so those cells are blank, never zero', ['G:owners', 'G:pa']),
    ('findings: the finding definitions of the WA line are not run in the federal slices, so no hospital is shown in a finding', ['G:findings']),
    ('counts: every cell is a count or a value as published; nothing is added up across cells and no hospital is put ahead of another', ['D:pos']),
]
VECTORS = sorted({c['vector'] for c in CELLS})
plural = lambda n, one, many: one if n == 1 else many


def sums_of(b):
    out = {}
    for l_ in open(os.path.join(b, 'SHA256SUMS'), encoding='utf-8').read().splitlines():
        h_, p_ = l_.split(None, 1)
        out[p_.strip().lstrip('*')] = h_
    return out


def gap_entry(item, why, blocks, where):
    return {'gap_id': sha(GT + '|' + item), 'gap_type': GT, 'required_item': item, 'why_required': why, 'blocks': blocks,
            'where_it_usually_comes_from': where}


WHY = ('the hospital-by-hospital view has a cell for prescribers tied to each hospital by official ID, and one for those of them on the federal '
       'exclusion list; the federal slices carry the Part D prescribers and the hospitals, but not the CMS reassignment rows that tie the two')
WHERE = 'CMS Revalidation Clinic Group Practice Reassignment file (national, data.cms.gov)'


def links_gap(st, nm):
    item = (f"Official-ID links between prescribers and the hospitals in {nm} (a CMS reassignment row tying a prescriber's NPI to the organization that "
            "holds a hospital's enrollment) are not built in this version of the federal slices, so the two prescriber cells of the hospital-by-hospital "
            'view are blank, never zero')
    if st == 'WA':
        item += "; the Washington mental health bundle builds them for Washington's psychiatric hospitals"
    return gap_entry(item, WHY, ['prescribers linked to each hospital by official ID', 'linked prescribers on the federal exclusion list, hospital by hospital'],
                     WHERE)


def first_fact(text):
    return [l_ for l_ in text.split('\n') if l_.startswith('- ')][0]


def part_p(a, P):
    return f'{a:,} of {P:,} psychiatric {plural(P, "hospital", "hospitals")}' if P else 'no psychiatric hospital on the roster'


def part_u(b_, U, whole):
    if not U:
        return 'no general hospital with psychiatric unit beds on the roster'
    return f'{b_:,} of {U:,} general {plural(U, "hospital", "hospitals")} with psychiatric unit beds' + (' (whole hospital, not the psychiatric unit alone)' if whole else '')


def cell_lines(P, U, n53, n54, n55, gaps, scope='this slice'):
    """The report 01 cell lines, as the builder must write them (citations follow the text)."""
    pv = dict(zip(P_CARRIED, n53)); uv = dict(zip(U_CARRIED, n54))
    out = []
    for c in CELLS:
        n, field = c['n'], c['field']
        starts = f'- {field}: '
        if n in (7, 8):
            text = f'not built in {scope}, for any hospital.'
            cites = [f'G:{S12(gaps["links"])}']
        elif n == 10:
            text = f'not read for {scope}, for any hospital.'
            cites = [f'G:{S12(gaps["pa"])}'] if gaps.get('pa') else []
        elif n in (5, 6):
            text = part_p(pv[n], P) + ('; general hospitals with psychiatric unit beds: not carried' if U else '') + '.'
            cites = [f'D:{d}' for d in CELL_DOCS[n]] + ([f'G:{S12(gaps["owners"])}'] if (U and gaps.get('owners')) else [])
        else:
            text = part_p(pv[n], P) + '; ' + part_u(uv[n], U, n in WHOLE)
            if n == 1 and n55[5]:
                text += f'; blank on the record at {n55[5]:,} psychiatric {plural(n55[5], "hospital", "hospitals")}'
            text += '.'
            cites = [f'D:{d}' for d in CELL_DOCS[n]]
        out.append({'n': n, 'line': starts + text, 'cites': cites})
    return out


def table_rows(E):
    rows = []
    for c in E['roster']:
        vals = E['cell_values_by_ccn'][c]
        cnt = E['cell_record_counts_by_ccn'][c]
        cells = []
        for i, v in enumerate(vals):
            n = i + 1
            if v is not None:
                cells.append(f'{v:,}')
            elif n == 1 and cnt[0]:
                cells.append('blank on the record')
            elif n in (7, 8):
                cells.append('not built')
            elif n == 10:
                cells.append('not read')
            else:
                cells.append('not carried')
        rows.append(f"| {c} | {E['names_as_listed'][c]} | {E['kinds'][c]} | " + ' | '.join(cells) + f" | not run | [R:{S12(E['pos_record_ids'][c])}] |")
    return rows


K['version'] = '0.11'
K['written_before'] = 'builder 0.8.0 and any build or grade under v0.11'
K['basis'] = list(K['basis']) + [
    "v0.11 (Alexander 2026-12-20 18:31 UTC about the WA elder-care v24 packet: \"All lanes should be like this\"; WA key v0.24 seals its hospital-by-hospital "
    "view as WA bundle v19; his standing rule of 2026-12-20 03:23 UTC): every slice gets the same view over its own roster hospitals, the roll-up the sums; "
    "nothing else changes from the sealed v7 slices and roll-up."]
K['recount']['key_recount_v0.11'] = {'script': 'key_recount_us_v0.11.py (reads only the sealed v7 slices; imports no builder)',
                                     'output': 'key_recount_us_v0.11_output.json', 'output_sha256': fsha(RC)}
K['recount']['key_writer_v0.11'] = 'make_key_us_v0.11.py (reads key v0.10, the sealed v7 slices and roll-up, and the recount output)'

T = K['template']
T['cross_vector_v0.11'] = {
    'file': 'data/cross_vector.json',
    'order': 'one hospital row per roster hospital (slim_index facility_entity_ids), in CCN order, then the not_shown row; nothing else (no finding_overlap rows: the slices state no findings)',
    'layers': {'hospital': 'L2', 'not_shown': 'L4'},
    'view_id_rule': "sha256 of 'hospital|<CCN>' and 'view|not_shown'",
    'row_keys': {'hospital': ['cells', 'entity_id', 'finding_ids', 'in_findings', 'kind', 'layer', 'name_as_listed', 'view', 'view_id'],
                 'not_shown': ['layer', 'not_shown', 'vectors', 'view', 'view_id']},
    'cell_keys': ['blank_reason', 'field', 'record_ids', 'value', 'vector'],
    'cell_keys_not_carried': ['blank_reason', 'field', 'gap_id', 'record_ids', 'value', 'vector'],
    'cells': CELLS,
    'psych_carried_cells': P_CARRIED, 'unit_carried_cells': U_CARRIED,
    'kinds': ['psychiatric hospital', 'general hospital with psychiatric unit beds'],
    'zero_reasons': {str(k): v for k, v in sorted(ZERO.items())},
    'zero_rule': 'a cell of a carried source that cites no record has value 0 and the zero reason of its cell number, word for word',
    'not_carried_reasons': NC,
    'not_carried_rule': ("cells 7 and 8 at every hospital, cell 10 at every hospital, and cells 5 and 6 at every general hospital with psychiatric unit beds "
                         "have value null, no record ids, the reason of not_carried_reasons word for word (prescriber_links, protection_and_advocacy, "
                         "owners_at_general_hospitals) and gap_id the slice's keyed gap (prescriber_links_v0.11, the protection and advocacy gap, the owners gap)"),
    'blank_on_record_reason': BLANK,
    'blank_on_record_rule': ("a cell 1 whose CMS POS record leaves the bed count empty has value null, cites that record, carries blank_on_record_reason "
                             'word for word and no gap_id; it is never 0'),
    'name_rule': "name_as_listed is the hospital's FAC_NAME on its CMS POS record (the record of cell 1); no other name of any kind is in the file",
    'findings_rule': "every hospital row has in_findings [] and finding_ids []: the WA line's finding definitions are not run in the federal slices",
    'cell_record_ids_rule': "sha256 of the sorted lines '<CCN>|<cell number>|<record ids sorted, comma-joined>', one per cell",
    'not_shown': [t for t, _ in NOT_SHOWN],
    'not_shown_cite_keys': {t: c for t, c in NOT_SHOWN},
    'vectors': VECTORS,
    'section_heading': SEC,
    'section_intro_italic': INTRO,
    'section_first_line_rule': ("the first '- ' line after the intro reads '- data/cross_vector.json holds one row per roster hospital (N04): <N55[0]> rows of 11 "
                                "cells, each cell with its value and the records it rests on, or the reason it is blank (N55). Records are matched by official "
                                "IDs only: CCN, NPI and CMS enrollment and owner IDs.' followed by [D:<pos 12>]"),
    'cell_line_rule': ("then one '- ' line per cell in cell order, exactly as per_jurisdiction[st].cross_vector_v0.11.cell_lines[n].line, followed by a space "
                       "and its cites as [D:...] or [G:...] tokens, in the order keyed"),
    'findings_line': "- The finding definitions of the WA line are not run in this slice, so no hospital is shown in a finding.",
    'findings_line_rule': "then that line, followed by ' [G:<findings gap 12>]'",
    'not_shown_line_rule': "then one line per not_shown text: '- Not shown by this view: <text>. ' followed by its cites (D:pos, D:ipf and the slice's gaps)",
    'table_heading': '### Each hospital, cell by cell',
    'table_header': '| CCN | Hospital as CMS lists it | Kind | ' + ' | '.join(COLS) + ' | Findings | Record |',
    'table_rule': ("under table_heading, a blank line, table_header, the separator row '|' + '---|' * 16, then exactly per_jurisdiction[st].cross_vector_v0.11."
                   "table_rows in order; a number prints with thousands commas, a not-carried cell 'not carried', a not-built cell 'not built', a not-read cell "
                   "'not read', a bed count left empty on its record 'blank on the record'; the findings column says 'not run'"),
    'section_place': "the section is the last section of report 01 before '## Document index'; the N53 to N55 lines are the last lines of '## Totals'",
    'section_ban_regex': r'\b(rank(s|ed|ing)?|top|worst|best|most|least|higher|lower|caused|due to|as a result|more than any|fewer than any|score[sd]?)\b',
    'section_ban_numbers_from': 'per_jurisdiction[st].synopsis.ban_numbers (roll-up: rollup.synopsis.ban_numbers)',
    'rollup_section_heading': RSEC,
    'rollup_section_intro_italic': RINTRO,
    'rollup_first_line_rule': ("'- Each slice's data/cross_vector.json holds one row per roster hospital, 11 cells each; across the 52 slices: <N58[0]> rows, "
                               "<N58[1]> psychiatric hospitals and <N58[2]> general hospitals with psychiatric unit beds, <N58[3]> cells, <N58[4]> blank because "
                               "their source is not carried, built or read, and <N58[5]> blank on the record (N58).' followed by [D:<pos 12>] (numbers with "
                               'thousands commas)'),
    'rollup_cell_line_rule': "then one '- ' line per cell, exactly as rollup.cross_vector_v0.11.cell_lines[n].line, followed by its cites",
    'rollup_tables_line': "- Each slice prints its own table, hospital by hospital; the pinned slices above name each slice and its seal.",
    'rollup_not_shown_rule': "then one '- Not shown by this view: <text>. ' line per not_shown text with its cites (roll-up gaps: links and the state-sources gap)",
    'pdf_rule': ('the readable editions print the section where report 01 has it; they add how-to-read notes, a sources table with fingerprints and a '
                 'how-to-check page (renderer, outside the seal; not graded by this key)'),
}
SY = T['synopsis']
hs = list(SY['headings_in_order_slice']); hr = list(SY['headings_in_order_rollup'])
assert hs[-1] == hr[-1] == '## What public files cannot show' and H6 not in hs and H5R not in hr
SY['headings_in_order_slice'] = hs[:-1] + [H6, hs[-1]]
SY['headings_in_order_rollup'] = hr[:-1] + [H5R, hr[-1]]
SY['pdf_rule'] = ('the readable editions print the synopsis right after the cover, with its codes (v0.11, as WA bundle v19; renderer; not graded by this key)')
SY['section_6_v0.11'] = {
    'slice_lines': [
        "- A hospital-by-hospital table sets 11 kinds of public record side by side for each of the <N04[2]> hospitals on the roster, from beds and inspection "
        "citations to owners, cost reports and provider numbers, matched only by official IDs. [D:<pos 12>]",
        "- Where this slice does not carry a source, the cell is blank and says why, never zero: <'owners at the general hospitals with psychiatric units, ' "
        "when N04[1] > 0>prescriber links and the state's protection and advocacy reports. <[G:owners] when N04[1] > 0> [G:links] [G:pa]",
        "- <only when N55[5] > 0> <N55[5]> psychiatric <hospital(s)> on the roster <has/have> no bed count on <its/their> CMS record; <that cell is/those "
        'cells are> blank, never zero. [D:<pos 12>]'],
    'slice_cannot_show_line': "- Prescribers linked to each hospital by official ID: these federal slices do not build the links yet. [G:links]",
    'rollup_lines': [
        "- Each of the 52 slices sets the same 11 kinds of public record side by side, hospital by hospital, for its roster: <N58[0]> hospitals in all, "
        "<N58[1]> psychiatric hospitals and <N58[2]> general hospitals with psychiatric unit beds, matched only by official IDs. [D:<pos 12>]",
        "- Where a slice does not carry a source, the cell is blank and says why, never zero: owners at the general hospitals with psychiatric units, "
        "prescriber links and each state's protection and advocacy reports. [G:links (roll-up)] [G:0d74138c7c5b]",
        "- <N58[5]> psychiatric hospitals have no bed count on their CMS record; those cells are blank, never zero. [D:<pos 12>]"],
    'rollup_cannot_show_line': "- Prescribers linked to each hospital by official ID: the federal slices do not build the links yet. [G:links (roll-up)]",
    'rule': ('each line exactly as written per jurisdiction (slices: per_jurisdiction[st].synopsis.section_6_lines; roll-up: rollup.synopsis.section_5_lines), '
             'numbers with thousands commas; the cannot-show line is the last line of that list; nothing else in the synopsis moves (X68, X70)'),
}

DOC_POS, DOC_IPF = S12(DOC['cms_pos_psych_hospital']), S12(DOC['cms_ipf_quality_facility'])
n = 0
WA_E = None
for st, E in K['per_jurisdiction'].items():
    C = R['per_jurisdiction'][st]
    name = f'{st.lower()}-mental-health-federal-cms-2026q3-v7'
    assert E['bundle_name'] == name and C['from_bundle'] == name
    b = os.path.join(V7, name, 'bundle')
    seal = fsha(os.path.join(b, 'SHA256SUMS'))
    assert seal == C['from_seal'], st
    sums = sums_of(b)
    for p_ in sums:
        assert fsha(os.path.join(b, p_)) == sums[p_], (st, p_)
    assert 'data/cross_vector.json' not in sums
    gaps = json.load(open(os.path.join(b, 'data', 'gaps.json')))
    gids = {g['gap_id'] for g in gaps}
    fg = [g for g in gaps if g['required_item'].startswith('Finding definitions of the WA line')]
    assert len(fg) == 1, st
    nm = C['state_name']
    LG = links_gap(st, nm)
    assert LG['gap_id'] not in gids
    G = dict(C['gaps']); G['links'] = LG['gap_id']; G['findings'] = fg[0]['gap_id']
    assert all(G[k] in gids for k in ('owners', 'pa', 'qcor_whole_hospital', 'cost_report_whole_hospital', 'findings'))
    rep03 = open(os.path.join(b, 'report', '03-gaps-and-conflicts.md'), encoding='utf-8').read()
    first03 = first_fact(rep03)
    m03 = re.search(r'\[G:([0-9a-f]{12})\]', first03)
    assert m03 and m03.group(1) != S12(LG['gap_id']), st   # the builder's first report 03 line cites the lowest gap id among the gaps v5 had; it stays
    syn = open(os.path.join(b, 'report', '00-synopsis.md'), encoding='utf-8').read()
    r01 = open(os.path.join(b, 'report', '01-record.md'), encoding='utf-8').read()
    assert SEC not in r01 and '\n## Document index' in r01
    si = json.load(open(os.path.join(b, 'data', 'slim_index.json')))
    man = json.load(open(os.path.join(b, 'manifest.json')))
    assert sorted(si['facility_entity_ids']) == C['roster'], st
    n04 = E['N04_roster_psych_unit_together']
    P, U = n04[0], n04[1]
    assert [C['N55'][1], C['N55'][2], C['N55'][0]] == [P, U, n04[2]], st
    tv = {t['id'] for t in man['totals']}
    assert not tv & {'N53', 'N54', 'N55'}
    n53, n54, n55 = C['N53'], C['N54'], C['N55']
    E['N53_cross_vector_psych_hospitals_cell_above_zero'] = n53
    E['N54_cross_vector_unit_hospitals_cell_above_zero'] = n54
    E['N55_cross_vector_rows_psych_unit_cells_blank_not_carried_blank_on_record'] = n55
    cites_tok = {'D:pos': f'D:{DOC_POS}', 'D:ipf': f'D:{DOC_IPF}'}
    for k in ('qcor_whole_hospital', 'cost_report_whole_hospital', 'links', 'owners', 'pa', 'findings'):
        cites_tok['G:' + k] = f'G:{S12(G[k])}'
    ns_lines = []
    for t_, cs in NOT_SHOWN:
        ns_lines.append({'line': f'- Not shown by this view: {t_}.', 'cites': [cites_tok[c] for c in cs]})
    E['cross_vector_v0.11'] = {
        'gaps': {k: G[k] for k in ('owners', 'links', 'pa', 'findings', 'qcor_whole_hospital', 'cost_report_whole_hospital')},
        'roster': C['roster'], 'kinds': C['kinds'], 'names_as_listed': C['names_as_listed'], 'pos_record_ids': C['pos_record_ids'],
        'cell_values_by_ccn': C['cell_values_by_ccn'], 'cell_record_counts_by_ccn': C['cell_record_counts_by_ccn'],
        'cell_record_ids_sha256': C['cell_record_ids_sha256'],
        'first_line': (f"- data/cross_vector.json holds one row per roster hospital (N04): {n55[0]:,} rows of 11 cells, each cell with its value and the "
                       "records it rests on, or the reason it is blank (N55). Records are matched by official IDs only: CCN, NPI and CMS enrollment and owner IDs."),
        'first_line_cites': [f'D:{DOC_POS}'],
        'cell_lines': cell_lines(P, U, n53, n54, n55, G),
        'findings_line_cites': [f'G:{S12(G["findings"])}'],
        'not_shown_lines': ns_lines,
        'table_rows': table_rows(C),
    }
    E['prescriber_links_v0.11'] = LG
    sec6 = [f"- A hospital-by-hospital table sets 11 kinds of public record side by side for each of the {n04[2]:,} hospitals on the roster, from beds and "
            f"inspection citations to owners, cost reports and provider numbers, matched only by official IDs. [D:{DOC_POS}]",
            "- Where this slice does not carry a source, the cell is blank and says why, never zero: " + ('owners at the general hospitals with psychiatric units, ' if U else '')
            + "prescriber links and the state's protection and advocacy reports. " + (f'[G:{S12(G["owners"])}] ' if U else '')
            + f'[G:{S12(G["links"])}] [G:{S12(G["pa"])}]']
    if n55[5]:
        k5 = n55[5]
        sec6.append(f"- {k5} psychiatric {plural(k5, 'hospital', 'hospitals')} on the roster {plural(k5, 'has', 'have')} no bed count on "
                    f"{plural(k5, 'its', 'their')} CMS record; {plural(k5, 'that cell is', 'those cells are')} blank, never zero. [D:{DOC_POS}]")
    E['synopsis']['section_6_lines'] = sec6
    E['synopsis']['cannot_show_line_v0.11'] = f'- Prescribers linked to each hospital by official ID: these federal slices do not build the links yet. [G:{S12(G["links"])}]'
    E['synopsis']['must_cite_gaps_anywhere'] = sorted(set(E['synopsis']['must_cite_gaps_anywhere']) | {LG['gap_id']})
    E['synopsis']['cannot_show_must_cite_gaps'] = sorted(set(E['synopsis']['cannot_show_must_cite_gaps']) | {LG['gap_id']})
    E['unchanged_from_v7'] = {
        'bundle': name, 'seal': seal,
        'file_sha256': {p_: h_ for p_, h_ in sorted(sums.items()) if p_ not in MOVE},
        'gaps_sha256': items_sha(gaps), 'gaps_count': len(gaps),
        'report_03_sha256': sha(rep03), 'report_03_first_line': first03,
        'synopsis_sha256': sha(syn),
        'report_01_sha256': sha(r01),
        'slim_index_rest_sha256': sha(sj({k_: v_ for k_, v_ in si.items() if k_ not in ('gaps', 'supersedes', 'totals')})),
        'totals_sha256': sha(sj(man['totals'])),
        'rule': ("v8 = v7 plus data/cross_vector.json, totals N53 to N55, the gap prescriber_links_v0.11, its report 03 line, the report 01 section with the "
                 "N53 to N55 lines, synopsis section 6 and the cannot-show line citing the new gap. So: every sealed file of v7 other than manifest.json, "
                 "data/gaps.json, data/slim_index.json and reports 00, 01 and 03 equals file_sha256, and SHA256SUMS lists exactly those files plus these six "
                 "and data/cross_vector.json; gaps minus the new gap hash to gaps_sha256 and number gaps_count + 1; report 03 without the new gap's line "
                 "equals v7's byte for byte and its first fact line is report_03_first_line; report 01 without the N53 to N55 lines and without the new "
                 "section (from its heading to the line before '## Document index') equals v7's byte for byte; the synopsis without section 6 (heading, "
                 "blank lines and lines) and without the cannot-show line citing the new gap equals v7's byte for byte; manifest totals without N53 to N55 "
                 "hash to totals_sha256 and the three come last; the slim index without gaps, supersedes and totals equals v7's, its totals equal the "
                 "manifest's and its gaps equal gaps.json as {gap_id, gap_type, required_item, blocks} in gap_id order; the manifest supersedes line names "
                 "this v7 slice and its seal")}
    E['bundle_name'] = f'{st.lower()}-mental-health-federal-cms-2026q3-v8'
    if st == 'WA':
        WA_E = E
    n += 1

# the roll-up: sums over the 52 slices, its own gap, its section and synopsis lines
RU = K['rollup']
rname = 'us-mental-health-federal-cms-2026q3-v7'
rb = os.path.join(V7, rname, 'bundle')
rseal = fsha(os.path.join(rb, 'SHA256SUMS'))
rsums = sums_of(rb)
for p_ in rsums:
    assert fsha(os.path.join(rb, p_)) == rsums[p_], p_
rgaps = json.load(open(os.path.join(rb, 'data', 'gaps.json')))
rgids = {g['gap_id'] for g in rgaps}
rrep = {f: open(os.path.join(rb, 'report', f), encoding='utf-8').read() for f in ('00-synopsis.md', '01-record.md', '03-gaps-and-conflicts.md')}
rman = json.load(open(os.path.join(rb, 'manifest.json')))
assert not {t['id'] for t in rman['totals']} & {'N56', 'N57', 'N58'}
RG = gap_entry("Official-ID links between prescribers and the hospitals are not built in the federal slices; each slice names this for its jurisdiction, and "
               "the Washington mental health bundle builds them for Washington's psychiatric hospitals",
               WHY, ['a national count of prescribers tied to these hospitals by official ID'], WHERE)
assert RG['gap_id'] not in rgids
first03r = first_fact(rrep['03-gaps-and-conflicts.md'])
assert first03r == RU['unchanged_from_v6']['report_03_first_line']
m03r = re.search(r'\[G:([0-9a-f]{12})\]', first03r)
assert m03r and m03r.group(1) != S12(RG['gap_id'])
SS = R['sums_over_slices']
state_gap = [g['gap_id'] for g in rgaps if g['required_item'].startswith('Psychiatric places licensed only by a state, protection and advocacy reports')]
assert len(state_gap) == 1
RUG = {'links': RG['gap_id'], 'pa': state_gap[0]}
n56, n57, n58 = SS['N53'], SS['N54'], SS['N55']
for k_, v_ in (('N53', n56), ('N54', n57), ('N55', n58)):
    assert v_ == [sum(x) for x in zip(*[R['per_jurisdiction'][s][k_] for s in R['per_jurisdiction']])]
RN = RU['national']
RN['N56_cross_vector_psych_hospitals_cell_above_zero_all_slices'] = n56
RN['N57_cross_vector_unit_hospitals_cell_above_zero_all_slices'] = n57
RN['N58_cross_vector_rows_psych_unit_cells_blank_not_carried_blank_on_record_all_slices'] = n58
rcl = cell_lines(n58[1], n58[2], n56, n57, n58, {'links': RG['gap_id'], 'pa': state_gap[0], 'owners': None}, scope='the federal slices')   # no owners gap in the roll-up: its owner lines cite the owner file only
# the roll-up holds no whole-hospital, owners or findings gap of its own: those not-shown lines cite the documents the slices read
_D = lambda s: f'D:{S12(DOC[s])}'
RNS = {NOT_SHOWN[0][0]: [_D('cms_pos_psych_hospital')],
       NOT_SHOWN[1][0]: [_D('qcor_psych_citation'), _D('hcris_hosp_pharmacy_lines')],
       NOT_SHOWN[2][0]: [_D('cms_ipf_quality_facility')],
       NOT_SHOWN[3][0]: [f'G:{S12(RG["gap_id"])}'],
       NOT_SHOWN[4][0]: [_D('cms_hospital_owner_org'), f'G:{S12(state_gap[0])}'],
       NOT_SHOWN[5][0]: [_D('cms_pos_psych_hospital')],
       NOT_SHOWN[6][0]: [_D('cms_pos_psych_hospital')]}
RU['cross_vector_v0.11'] = {
    'gaps': RUG,
    'first_line': (f"- Each slice's data/cross_vector.json holds one row per roster hospital, 11 cells each; across the 52 slices: {n58[0]:,} rows, "
                   f"{n58[1]:,} psychiatric hospitals and {n58[2]:,} general hospitals with psychiatric unit beds, {n58[3]:,} cells, {n58[4]:,} blank because "
                   f"their source is not carried, built or read, and {n58[5]:,} blank on the record (N58)."),
    'first_line_cites': [f'D:{DOC_POS}'],
    'cell_lines': rcl,
    'tables_line': T['cross_vector_v0.11']['rollup_tables_line'],
    'tables_line_cites': [f'D:{DOC_POS}'],
    'not_shown_lines': [{'line': f'- Not shown by this view: {t_}.', 'cites': RNS[t_]} for t_, _ in NOT_SHOWN],
    'sums_rule': 'N56, N57 and N58 are the element-wise sums of N53, N54 and N55 over the 52 pinned v8 slices, recounted from their data/cross_vector.json',
}
RU['prescriber_links_v0.11'] = RG
RU['synopsis']['section_5_lines'] = [
    f"- Each of the 52 slices sets the same 11 kinds of public record side by side, hospital by hospital, for its roster: {n58[0]:,} hospitals in all, "
    f"{n58[1]:,} psychiatric hospitals and {n58[2]:,} general hospitals with psychiatric unit beds, matched only by official IDs. [D:{DOC_POS}]",
    "- Where a slice does not carry a source, the cell is blank and says why, never zero: owners at the general hospitals with psychiatric units, prescriber "
    f"links and each state's protection and advocacy reports. [G:{S12(RG['gap_id'])}] [G:{S12(state_gap[0])}]",
    f"- {n58[5]} psychiatric hospitals have no bed count on their CMS record; those cells are blank, never zero. [D:{DOC_POS}]"]
RU['synopsis']['cannot_show_line_v0.11'] = f"- Prescribers linked to each hospital by official ID: the federal slices do not build the links yet. [G:{S12(RG['gap_id'])}]"
RU['synopsis']['must_cite_gaps_anywhere'] = sorted(set(RU['synopsis']['must_cite_gaps_anywhere']) | {RG['gap_id']})
RU['synopsis']['cannot_show_must_cite_gaps'] = sorted(set(RU['synopsis']['cannot_show_must_cite_gaps']) | {RG['gap_id']})
PIN_LINE = re.compile(r'^_([A-Z]{2}) ([^:]+): [a-z]{2}-mental-health-federal-cms-2026q3-v\d+, seal [0-9a-f]{64} ', re.M)
pin_normal = lambda text: PIN_LINE.sub(lambda m: f'_{m.group(1)} {m.group(2)}: PIN ', text)
assert len(PIN_LINE.findall(rrep['01-record.md'])) == 52 and RSEC not in rrep['01-record.md']
RU['unchanged_from_v7'] = {
    'bundle': rname, 'seal': rseal,
    'file_sha256': {p_: h_ for p_, h_ in sorted(rsums.items()) if p_ not in MOVE},
    'gaps_sha256': items_sha(rgaps), 'gaps_count': len(rgaps),
    'report_03_sha256': sha(rrep['03-gaps-and-conflicts.md']), 'report_03_first_line': first03r,
    'synopsis_sha256': sha(rrep['00-synopsis.md']),
    'report_01_pin_normal_sha256': sha(pin_normal(rrep['01-record.md'])),
    'totals_sha256': sha(sj(rman['totals'])),
    'pin_line_rule': "a slice pin line of report 01 reads '_<ST> <name>: <bundle>, seal <64 hex> ...'; reduced to '_<ST> <name>: PIN ...'",
    'rule': ("roll-up v8 = v7 plus totals N56 to N58, the gap prescriber_links_v0.11, its report 03 line, the report 01 section with the N56 to N58 lines, "
             "synopsis section 5 and the cannot-show line citing the new gap, and the 52 new slice pins. So: every sealed file other than manifest.json, "
             "data/gaps.json, data/slim_index.json and reports 00, 01 and 03 equals file_sha256; gaps minus the new gap hash to gaps_sha256 and number "
             "gaps_count + 1; report 03 without the new gap's line equals v7's and its first fact line is report_03_first_line; the synopsis without section "
             "5 and without the cannot-show line citing the new gap equals v7's; report 01 without the N56 to N58 lines and the new section, with every slice "
             "pin line reduced to PIN, equals v7's reduced the same way; manifest totals without N56 to N58 equal v7's; the manifest supersedes line names "
             "this v7 roll-up and its seal; the manifest pins name the 52 v8 slices")}
RU['bundle_name'] = 'us-mental-health-federal-cms-2026q3-v8'
T['bundle_name_rule'] = '<jurisdiction, lower case>-mental-health-federal-cms-2026q3-v8'

# WA is the proof set: the WA slice's view equals WA bundle v19's, cell for cell, on the cells both carry
WA19 = {'bundle': 'wa-mental-health-facilities-cms-2026q3-v19', 'seal': 'f88d86484dc35f0bb827e50220af8c3215f8df680b6f93a68f13903949b8ef88',
        'T78': [9, 8, 6, 9, 8, 9, 8, 0, 9, 4, 9], 'T79': [24, 24, 15, 9, 24, 2, 7], 'T79_cells': [1, 2, 3, 4, 9, 10, 11]}
wa_n53, wa_n54 = WA_E['N53_cross_vector_psych_hospitals_cell_above_zero'], WA_E['N54_cross_vector_unit_hospitals_cell_above_zero']
assert wa_n53 == [WA19['T78'][c - 1] for c in P_CARRIED], wa_n53
assert wa_n54 == [WA19['T79'][WA19['T79_cells'].index(c)] for c in U_CARRIED], wa_n54
K['regression_wa_v0.11'] = dict(WA19, rule=("the WA slice's N53 equals WA bundle v19's T78 on cells 1, 2, 3, 4, 5, 6, 9 and 11, and its N54 equals T79 on cells "
                                            "1, 2, 3, 4, 9 and 11 (the cells both carry); checked when this key was written"),
                                wa_slice_N53=wa_n53, wa_slice_N54=wa_n54)

K['not_run_from_v0.11'] = {
    'X31': 'pinned to v2; v8 adds totals N53 to N55 to the slim index. Passed on v7; X68 pins v8 to v7',
    'X49': 'pinned to the v5 synopsis; v8 adds section 6 and one cannot-show line. Passed on v7; X68 pins v8 to v7',
    'X50': 'pinned to v5 (gaps, totals, report 01, report 03); v8 adds one gap, three totals and one report 01 section. Passed on v7; X68 pins v8 to v7',
    'X53': 'roll-up pinned to v5; v8 adds one gap, three totals and one report 01 section. Passed on v7; X70 pins v8 to v7',
    'X54': 'roll-up synopsis pinned to v5; v8 adds section 5 and one cannot-show line. Passed on v7; X70 pins v8 to v7',
    'X57': 'pinned to v6; v8 changes report 01, the gaps, totals and synopsis by the one change. Passed on v7; X68 pins v8 to v7',
    'X59': 'roll-up pinned to v6; same. Passed on v7; X70 pins v8 to v7',
    'why_no_win_is_lost': ('every v7 slice and the v7 roll-up passed these checks under v0.10 (2026-12-20, 53 of 53); X68 and X70 prove v8 equals v7 byte for '
                           'byte apart from the declared change, so what each pin protected is still in v8 exactly as v7 held it'),
}
TR = K['traps']
TR['X60'] = ("slice: data/cross_vector.json is listed in SHA256SUMS and hashes to its listed value; it holds, in order, one hospital row per roster hospital "
             "(CCN order; entity ids = slim_index facility_entity_ids) and the not_shown row, nothing else; each row carries exactly its row_keys, its layer "
             "and the view_id of view_id_rule; each hospital row's kind and name_as_listed are as keyed and the name equals FAC_NAME on the CMS POS record "
             "of its cell 1")
TR['X61'] = ("slice: each hospital row has the 11 cells in keyed order, vector and field word for word, exactly the keyed cell keys; values equal "
             "cell_values_by_ccn; record id counts equal cell_record_counts_by_ccn and the record ids hash to cell_record_ids_sha256; every cited record "
             "is in records.json; zero_rule, not_carried_rule and blank_on_record_rule hold, each gap_id as keyed; no value is a string or a fraction")
TR['X62'] = "slice: every hospital row has in_findings [] and finding_ids []; the not_shown row lists not_shown word for word and the keyed vectors"
TR['X63'] = ("slice: N53, N54 and N55 equal the keyed values in the manifest and the slim index and come last in the totals; each is recounted from "
             "data/cross_vector.json (N53 over psychiatric hospitals only, N54 over general hospitals only)")
TR['X64'] = ("slice: report 01 has the section headed section_heading, last before '## Document index'; then the intro, the first line, the 11 cell lines, the "
             "findings line and the not-shown lines exactly as keyed with their cites; then table_heading, table_header and exactly the keyed table rows; "
             "'## Totals' ends with one '- N53. ', '- N54. ' and '- N55. ' line")
TR['X65'] = ("slice: no '- ' line of the section and no line of synopsis section 6 matches section_ban_regex (case-insensitive) or holds a synopsis.ban_numbers "
             "value at a number boundary, with citation codes and total references (N and two digits) set aside (table rows print values as published and are checked by X64); synopsis section 6 holds exactly section_6_lines under its heading, and the cannot-show list ends with cannot_show_line_v0.11")
TR['X66'] = ("slice: the only name in data/cross_vector.json is name_as_listed of the hospital rows; no cell carries any key beyond its cell keys, so no "
             "prescriber, owner or listing name is copied into it")
TR['X67'] = ("slice: the gap prescriber_links_v0.11 is carried exactly as keyed (every field); report 03 has exactly one line citing it; it is cited in "
             "synopsis section 6 and by the cannot-show line")
TR['X68'] = 'slice unchanged from v7 (per_jurisdiction[st].unchanged_from_v7): everything its rule lists'
TR['X69'] = ("roll-up: N56, N57 and N58 equal the keyed values and the element-wise sums of N53, N54 and N55 recounted from the cross_vector.json of the 52 "
             "pinned v8 slices; the manifest pins name exactly the 52 v8 slices with their seals; report 01 has the section headed rollup_section_heading "
             "last before '## Document index', with the intro, first line, cell lines, tables line and not-shown lines as keyed, and '## Totals' ends with "
             "the N56 to N58 lines; synopsis section 5 holds exactly section_5_lines and the cannot-show list ends with cannot_show_line_v0.11; the gap "
             "prescriber_links_v0.11 is carried as keyed with exactly one report 03 line; no '- ' line of the section and no line of section 5 matches "
             "section_ban_regex or holds a ban number (citation codes and total references set aside)")
TR['X70'] = 'roll-up unchanged from v7 (rollup.unchanged_from_v7): everything its rule lists'
K['changes_from_v0.10'] = [{'what': ('the hospital-by-hospital view (data/cross_vector.json, 11 cells per roster hospital, blanks that say why) in every slice, '
                                     'totals N53 to N55, one gap per slice for the prescriber links the slices do not build, a report 01 section and synopsis '
                                     'section 6; in the roll-up, the sums N56 to N58, its own gap, a report 01 section and synopsis section 5; pins of the '
                                     'sealed v7 slices and roll-up; X31, X49, X50, X53, X54, X57 and X59 not run (passed on v7; X68 and X70 pin v8 to v7); '
                                     'X60 to X70 added'),
                            'why': ("Alexander 2026-12-20 18:31 UTC, about the WA elder-care v24 packet: \"All lanes should be like this\"; his standing rule "
                                    "of 2026-12-20 03:23 UTC: what WA carries (WA bundle v19), every state carries")}]
json.dump(K, open(OUT, 'w'), indent=1, ensure_ascii=False)
print('written', OUT, 'slices', n, 'roll-up gap', RG['gap_id'][:12], 'WA links gap', WA_E['prescriber_links_v0.11']['gap_id'][:12],
      'N56', n56, 'N57', n57, 'N58', n58)
