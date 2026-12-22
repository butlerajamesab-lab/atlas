#!/usr/bin/env python3
"""Write WA_TRIBAL_HEALTH_ICWA_KEY_v0.6.json: key v0.5 carried item for item, with one addition.

The one addition: the Washington entries of the designated-agent list in force (91 FR 30665, effective 2026-05-26), as READ FROM ITS
PAGE PICTURES. The Federal Register prints that table as pictures and GPO's text copy omits them, so there is no text to read.
What exists is a reading typed by Claude (an AI) from the pictures, laid cell by cell against a machine reading. No person has checked it.
Under Alexander's rule for items that rest on one reading, it is ADMIN ONLY: the public edition prints none of it.

This repository is public, so this key holds the counts, the positions on the page and a fingerprint of the reading, and NOT the cells.
The cells are in the reading file, which is held in the project with the other pinned inputs (see pinned_inputs_packet_v6_sha256.txt).

Run:  python3 -I make_key_v0_6.py WA_TRIBAL_HEALTH_ICWA_KEY_v0.5.json <fr_2026-10420.pdf> <work dir> <reading_by_claude.json> <machine_cells_300dpi.json> WA_TRIBAL_HEALTH_ICWA_KEY_v0.6.json

The grid of the table is recomputed here from the PDF's own pictures (read_2026_list_grid.py), with no reading of letters.
The separate recount (tribal_icwa_key_recount_v6_list_in_force.py) uses neither the grid nor the typed reading for its counts.
Written before any builder code reads the reading.
"""
import copy
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from read_2026_list_grid import COLUMNS, grid, page_images

old = json.load(open(sys.argv[1], encoding='utf-8'))
PDF, WORK, READING, CELLS, OUT = sys.argv[2:7]
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
K = copy.deepcopy(old)
K['key_version'] = '0.6'
K['status'] = ('answer key for the Washington proof set; v0.6 adds the Washington entries of the designated-agent list in force as read from its page pictures, admin only, '
               'with every cell marked by how it was read. Written before any builder code reads the reading.')
K['supersedes'] = 'WA_TRIBAL_HEALTH_ICWA_KEY v0.5 (every v0.5 item is carried unchanged except the ones named in changed_from_v0_5)'
K['decided'] = old['decided'] + [
    {'when': '2026-12-22T12:35Z', 'who': "the coordinator, under Alexander's rule that reversible steps on the recommended option go ahead; Alexander was told at 12:37 UTC and can reverse it",
     'what': 'Read the list in force from its page pictures into the admin edition only, answer key first, every doubtful cell looked at again before it is marked read.'}]

reading = json.load(open(READING, encoding='utf-8'))
cells = json.load(open(CELLS, encoding='utf-8'))
typed = reading['washington_entries']
machine = {p['pdf_page']: p['table_rows'] for p in cells['pages']}

# the grid, recomputed from the PDF's pictures
pics = page_images(PDF, WORK)
grids = {page: grid(png) for page, png in pics.items()}
rows = {page: [b for b in g['bands'] if b['table_row']] for page, g in grids.items()}
import numpy as np
from PIL import Image
pixels_sha = {page: hashlib.sha256(np.packbits(np.array(Image.open(png).convert('1'), dtype=bool)).tobytes()).hexdigest() for page, png in pics.items()}

squeeze = lambda lines: re.sub(r'\s+', '', ''.join(lines))
entries, differs_by_column, positions = [], {c: 0 for c in COLUMNS}, []
for e in typed:
    page, r = e['pdf_page'], e['row_on_page']
    band, mrow = rows[page][r], machine[page][r]
    assert [c['box'] for c in mrow['cells']] == band['cell_boxes'], (page, r)          # the machine file was cut on this same grid
    differ = []
    for i, col in enumerate(COLUMNS):
        if squeeze(e[col]) != squeeze([l['text'] for l in mrow['cells'][i]['lines']]):
            differ.append(col); differs_by_column[col] += 1
    entries.append({'pdf_page': page, 'fr_page': e['fr_page'], 'row_on_page': r} | {c: e[c] for c in COLUMNS})
    positions.append({'pdf_page': page, 'fr_page': e['fr_page'], 'row_on_page': r, 'cell_boxes_px': band['cell_boxes'], 'columns_where_the_machine_cell_reading_differs': differ})
fingerprint = hashlib.sha256(json.dumps(entries, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode('utf-8')).hexdigest()
n_differ = sum(differs_by_column.values())
per_page = {str(p): sum(1 for e in typed if e['pdf_page'] == p) for p in (33, 34, 35, 36, 37)}
no_fax = sum(1 for e in typed if not e['fax'])

# what was typed from looking at the pictures (the asserts stop this script if the files say otherwise)
assert sha(PDF) == reading['source_pdf_sha256'] == '309b1ad92814123ffed5410c6136e74e1a14bd8a08628f7f38753cfae27c925a'
assert {p: len(r) for p, r in rows.items()} == {32: 4, 33: 10, 34: 10, 35: 10, 36: 11, 37: 5}          # table rows found by pixel count
assert {int(p): n for p, n in reading['table_rows_per_pdf_page'].items()} == {p: len(rows[p]) for p in (33, 34, 35, 36, 37)}
assert sum(len(rows[p]) for p in (33, 34, 35, 36, 37)) - 1 == 45 == reading['entries_in_the_table']      # one header row
assert len(typed) == 29 and len({(e['pdf_page'], e['row_on_page']) for e in typed}) == 29
assert all(re.search(r'\bWA \d{5}', ' '.join(e['mailing_address'])) or re.search(r'\bWA$', e['mailing_address'][-2]) for e in typed)
other = {(int(p), int(r)): s for p, d in reading['other_entries_state_as_read'].items() for r, s in d.items()}
assert len(other) == 16 and not set(other) & {(e['pdf_page'], e['row_on_page']) for e in typed} and 'WA' not in other.values()
assert len(other) + len(typed) == 45 and (33, 0) not in other
assert per_page == {'33': 3, '34': 4, '35': 7, '36': 10, '37': 5} and no_fax == 3
assert n_differ == 41 and 29 * 6 - n_differ == 133, differs_by_column
assert reading['checked_by_a_person'] is False and cells['checked_by_a_person'] is False

K['expected_totals']['T20_agent_list_in_force_2026_wa'] = {
    'source': 'Federal Register, 91 FR 30665 (FR Doc 2026-10420, May 26, 2026), "Indian Child Welfare Act; Designated Tribal Agents for Service of Notice": the Northwest Region table',
    'source_file': 'fr_2026-10420.pdf (GPO), sha256 ' + sha(PDF),
    'list_status': 'in force',
    'list_dates_as_printed': old['expected_totals']['T09_federal_register']['agent_list_in_force_dates'],
    'printed_as': 'page pictures: each PDF page holds one embedded picture at 300 dpi, one bit per pixel; GPO\'s text copy omits them',
    'where': 'PDF pages 33 to 37 (Federal Register pages 30697 to 30701); the region heading and the regional director\'s lines are at the foot of PDF page 32 (30696)',
    'page_picture_pixels_sha256': {str(p): h for p, h in sorted(pixels_sha.items())},
    'table_rows_found_by_pixel_count': {str(p): len(r) for p, r in sorted(rows.items())},
    'grid_rule': 'a horizontal rule is a run of pixel rows more than 90% black; between two of them a vertical rule is a run of pixel columns more than 97% black; a band with 7 vertical rules is a table row of 6 cells',
    'northwest_region_entries': 45,
    'washington_entries': 29,
    'washington_entries_per_pdf_page': per_page,
    'washington_rule': reading['washington_rule'] + '; nothing else decides it, and no entry is matched by tribe name to any other record',
    'entries_with_no_fax_printed': no_fax,
    'printed_fields': COLUMNS,
    'row_unit': 'one table row of the Northwest Region table: a tribe, its agent cell (name and title as one printed cell), mailing address, phone, fax and e-mail address',
    'print_rule': reading['line_rule'] + '. ' + reading['glyph_rule'],
    'how_read': {
        'typed_reading': reading['read_by'] + ', on ' + reading['read_on'],
        'machine_reading': cells['what'] + ' (' + cells['engine'] + ')',
        'cells': 29 * 6,
        'cells_where_the_machine_reading_equals_the_typed_one': 29 * 6 - n_differ,
        'equal_means': 'the same characters once spaces and line breaks are taken out',
        'cells_where_it_differs': n_differ,
        'cells_where_it_differs_by_column': differs_by_column,
        'second_look': reading['second_look'],
        'checked_by_a_person': False,
        'checked_against_text': 'not possible: no text copy of the entries exists',
        'second_engine': 'none: both machine readings use the same engine (a second one could not be installed in the workspace)',
    },
    'edition': 'admin only',
    'why_admin': "it rests on a reading that no person has checked (Alexander's rule of 2026-12-19 for items with a single piece of evidence; key v0.2 gap G06: a reading of the pictures stays admin until it is checked against text)",
    'reading_files': {
        'typed_reading': os.path.basename(READING) + ', sha256 ' + sha(READING),
        'machine_cells': os.path.basename(CELLS) + ', sha256 ' + sha(CELLS),
    },
    'cells_held_outside_this_repository': 'this repository is public; the cells are in the typed reading file, kept in the project with the pinned inputs',
    'washington_rows': positions,
    'entries_fingerprint_sha256': fingerprint,
    'entries_fingerprint_of': 'the 29 entries in page and row order, each with pdf_page, fr_page, row_on_page and the six cells as lists of printed lines, as compact sorted-key JSON in UTF-8',
}

K['expected_findings'].append({
    'id': 'F12',
    'title': 'Washington entries of the designated-agent list in force, as read from the Federal Register\'s page pictures',
    'duty_holder': 'none (record fact)',
    'edition': 'admin',
    'facts': {'northwest_region_entries': 45, 'washington_entries': 29, 'entries_with_no_fax_printed': no_fax, 'cells': 174,
              'cells_where_the_machine_reading_equals_the_typed_one': 133, 'cells_where_it_differs': 41, 'cells_checked_by_a_person': 0,
              'list_effective': '2026-05-26', 'fr_pages': '30697-30701'},
    'join': 'none: the list carries no ID. An entry is placed by its page and its row on the page, and is matched by tribe name or address to nothing',
    'must_say': [
        'this is a reading of pictures: the Federal Register prints the entries of the list in force (91 FR 30665, effective May 26, 2026) as page pictures, and GPO\'s text copy omits them',
        'the reading was typed by Claude, an AI, looking at the pictures, and laid cell by cell against a machine reading; no person has checked it',
        'the machine reading is the same on 133 of the 174 cells; on the other 41 the cell was looked at again, enlarged, and both readings are shown',
        'it is held in the admin edition and printed nowhere in the public edition, because it rests on a reading that no person has checked',
        'before sending a notice, check the Federal Register page itself: each entry carries its page number',
        'each cell is shown line by line as the page prints it; lines are not joined, so an address or a number that the page breaks across lines is shown on separate lines',
        'the reading is a directory: it is not a finding about any tribe, tribal program or person',
        "it is a separate table: no entry is matched by tribe name or address to BIA's listing or to the 2025 list, and nothing is said about whether they agree",
    ],
})

# two must-say lines of v0.5 said the pictures are "not read here"; in v0.6 the admin edition holds a reading, so they are reworded to stay true in both editions
F = {f['id']: f for f in K['expected_findings']}
f10_was, f11_was = F['F10']['must_say'][1], F['F11']['must_say'][2]
F['F10']['must_say'][1] = "the list in force prints its entries as page pictures; this table is not that list, and nothing in this table says who a tribe's designated agent is today"
F['F11']['must_say'][2] = ("Washington's law sends notice to the tribal agent as published by BIA in the Federal Register (RCW 13.38.070); the Federal Register list in force (91 FR 30665) prints its entries "
                           'as page pictures, and nothing here says this listing and that list agree')

G = {g['id']: g for g in K['expected_gaps_must_name']}
g06_was, g11_was = G['G06']['gap'], G['G11']['gap']
G['G06']['gap'] = ('The designated agent list in force (91 FR 30665, effective 2026-05-26) prints its entries as page pictures: 56 of its 58 pages, and the official text copy omits them. '
                   'The Washington entries were read from the pictures by Claude and by a machine; no person has checked the reading and no text exists to check it against, so it is held in the admin edition. '
                   'Blocks any public statement of what the list in force prints.')
G['G11']['gap'] = ("Each tribe's designated ICWA agent under the Federal Register list in force (91 FR 30665) is not carried in the public edition: that list is page pictures, and the reading of it is unchecked and admin only. "
                   "BIA's own current listing is carried instead. Blocks any statement that a row of the listing is what the Federal Register list in force prints.")

p4_was = K['privacy_rules'][3]
K['privacy_rules'][3] = ("A tribal leader's or designated agent's name is printed only as a government document prints it. The public edition prints the agent and title fields of BIA's own listing, and the agent cell of the "
                         '2025 Federal Register list, for the Washington rows only, each labeled with its source and date. v0.6 adds, in the admin edition only, the agent cell of the list in force as read from its page pictures.')
X = {t['id']: t for t in K['traps_must_not_appear']}
x25_was = X['X25']['trap']
X['X25']['trap'] = ("a row of BIA's listing, an entry of the 2025 list or an entry of the reading of the list in force matched by tribe name or address to each other, to a row of IHS's list, a DCYF figure, "
                    'a Lighthouse record or any other record')
K['traps_must_not_appear'] += [
    {'id': 'X31', 'trap': 'the reading of the list in force printed in any table or sentence without the statement that it was read from page pictures and that no person has checked it, or without its Federal Register page'},
    {'id': 'X32', 'trap': "one of the 41 cells where the two readings differ shown without the machine's reading beside it, or the machine's reading printed as the cell's value"},
    {'id': 'X33', 'trap': "a statement that an entry of the reading agrees with, differs from or changed from BIA's listing or the 2025 list, or that an agent changed, stayed, left or was replaced"},
    {'id': 'X34', 'trap': 'an entry of the reading that is not one of the 29 Washington rows, or any cell that differs from the typed reading, line for line'},
]
K['expected_end_condition'] = ('A builder run on the same pinned inputs reproduces every T value (T01-T20); prints in the public edition every finding the key marks public, with its law or source, all 68 Washington rows of '
                               "IHS's list, the 29 Washington rows of BIA's listing and the 29 Washington entries of the 2025 list; prints the 29 entries of the reading of the list in force in the admin edition only, "
                               'each cell line for line with how it was read; holds every admin item behind the admin edition; names every open gap and shows the closed ones as closed; and shows none of X01-X34.')
K['changed_from_v0_5'] = {
    'expected_totals': ['T20_agent_list_in_force_2026_wa (new)'],
    'expected_findings': ['F12 (new, admin, a directory read from pictures)', 'F10 must-say line 2 and F11 must-say line 3 reworded: they said the pictures are not read here'],
    'gaps': ['G06 reworded (a reading exists and is admin only)', 'G11 reworded'],
    'privacy_rules': ['rule 4 reworded'],
    'traps': ['X25 reworded (it now names the reading too)', 'X31, X32, X33, X34 new'],
    'decided': ['one entry added: the reading goes into the admin edition'],
    'expected_end_condition': ['restated for v0.6 (it had read as in v0.3 since then)'],
    'replaced_text': {'F10 must-say 2': f10_was, 'F11 must-say 3': f11_was, 'G06': g06_was, 'G11': g11_was, 'privacy rule 4': p4_was, 'X25': x25_was,
                      'expected_end_condition': old['expected_end_condition']},
}
K['carried_unchanged_from_v0_5'] = ('every expected_totals group T01 to T19; F01 to F09 and every other line of F10 and F11; every law row; scope; gaps G02 to G05, G07 to G10 and G13; privacy rules 1 to 3 and 5 to 7; '
                                    'traps X01 to X24 and X26 to X30; cover_page; seal_checks')

# carry check: everything in v0.5 not named above is the same
same = lambda p, q: json.dumps(p, sort_keys=True) == json.dumps(q, sort_keys=True)
assert all(same(v, K['expected_totals'][k]) for k, v in old['expected_totals'].items()) and len(K['expected_totals']) == len(old['expected_totals']) + 1
F2 = {f['id']: f for f in K['expected_findings']}
for f in old['expected_findings']:
    g = copy.deepcopy(F2[f['id']])
    if f['id'] == 'F10': g['must_say'][1] = f10_was
    if f['id'] == 'F11': g['must_say'][2] = f11_was
    assert same(f, g), f['id']
assert len(F2) == len(old['expected_findings']) + 1
G2 = {g['id']: g for g in K['expected_gaps_must_name']}
assert all(same(g, G2[g['id']]) for g in old['expected_gaps_must_name'] if g['id'] not in ('G06', 'G11')) and len(G2) == len(old['expected_gaps_must_name'])
assert all(same(t, X[t['id']]) for t in old['traps_must_not_appear'] if t['id'] != 'X25') and len(K['traps_must_not_appear']) == len(old['traps_must_not_appear']) + 4
assert [old['privacy_rules'][i] for i in (0, 1, 2, 4, 5, 6)] == [K['privacy_rules'][i] for i in (0, 1, 2, 4, 5, 6)]
for k in ('expected_law', 'scope', 'seal_checks', 'cover_page', 'changed_from_v0_2', 'carried_unchanged_from_v0_2', 'changed_from_v0_3', 'carried_unchanged_from_v0_3',
          'changed_from_v0_4', 'carried_unchanged_from_v0_4', 'closed_gaps', 'key_id', 'written', 'written_before_run'):
    assert same(old.get(k), K.get(k)), k
assert same(old['decided'], K['decided'][:-1])
# nothing of the reading's cells is in what this version adds (the public directories carried from v0.5 print their own cells, as before)
blob = json.dumps([K['expected_totals']['T20_agent_list_in_force_2026_wa'], F2['F12'], K['changed_from_v0_5']], ensure_ascii=False)
for e in typed:
    for line in e['agent'][:1] + e['phone'] + e['fax'] + e['email']:          # the name line of the agent cell, every number and every e-mail line
        assert len(line) < 6 or line not in blob, 'a cell line of the reading is in the part of the key that v0.6 adds'

json.dump(K, open(OUT, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print('key v0.6 written;', len(entries), 'Washington entries; fingerprint', fingerprint, '; machine differs', differs_by_column)
