#!/usr/bin/env python3
"""Write WA_TRIBAL_HEALTH_ICWA_KEY_v0.4.json: key v0.3 carried item for item, with one addition.

The one addition: the Washington entries of BIA's 2025 list of designated tribal agents for service of ICWA notice
(90 FR 30950, FR Doc. 2025-13018, July 11, 2025), each as the Federal Register prints it. That list is the last one
printed as text. It was superseded on May 26, 2026 by 91 FR 30665, which prints its entries as page images, so every
item here is a fact about the 2025 list and nothing here says who a tribe's agent is today.

Run:  python3 -I make_key_v0_4.py WA_TRIBAL_HEALTH_ICWA_KEY_v0.3.json <pinned fr dir> WA_TRIBAL_HEALTH_ICWA_KEY_v0.4.json

The entries below are read from the pinned text copy (fr_2025-13018.htm), by fixed column positions.
The separate recount (tribal_icwa_key_recount_v4_agents.py) reads GPO's PDF of the same notice instead, by word positions.
Written before any builder code reads the list.
"""
import copy
import hashlib
import html
import json
import os
import re
import sys

old = json.load(open(sys.argv[1], encoding='utf-8'))
FR_DIR = sys.argv[2]
K = copy.deepcopy(old)
K['key_version'] = '0.4'
K['status'] = ("answer key for the Washington proof set; v0.4 adds the Washington entries of BIA's 2025 list of designated tribal agents, as the Federal Register prints them, "
               'labeled as a superseded list. Written before any builder code reads the list.')
K['supersedes'] = 'WA_TRIBAL_HEALTH_ICWA_KEY v0.3 (every v0.3 item is carried unchanged except the ones named in changed_from_v0_3)'

# ---- the 2025 list, read from the pinned text copy
HTM = os.path.join(FR_DIR, 'fr_2025-13018.htm')
raw = open(HTM, encoding='utf-8', errors='strict').read()
HTM_SHA = hashlib.sha256(open(HTM, 'rb').read()).hexdigest()
J26 = json.load(open(os.path.join(FR_DIR, 'fr_2026-10420.json'), encoding='utf-8'))

START, END = '7. Northwest Region', '8. Pacific Region'
a = raw.rfind(START)          # the last one is the section heading; the first is the list of regions near the top
b = raw.find(END, a)
assert raw.count(START) == 2 and b > a
sec = raw[a:b]
page_before = int(re.findall(r'\[\[Page (\d+)\]\]', raw[:a])[-1])

COLS = [('tribe', 0, 39), ('agent', 39, 65), ('address', 65, 91), ('phones', 91, 124), ('email', 124, None)]
BROKEN = re.compile(r'<a href="/cdn-cgi/l/email-protection#[0-9a-f]+" http: [^"]*">[^<]*</a>">')
ENCODED = re.compile(r'data-cfemail="([0-9a-f]+)"')


def cf(h):
    """The page's own rule for its encoded e-mail values: every byte after the first, XOR the first."""
    bs = bytes.fromhex(h)
    return ''.join(chr(x ^ bs[0]) for x in bs[1:])


def email_cell(cell):
    broken = bool(BROKEN.search(cell))
    cell = BROKEN.sub('', cell)
    encoded = bool(ENCODED.search(cell))
    cell = re.sub(r'<a [^>]*>\s*<span class="__cf_email__" data-cfemail="([0-9a-f]+)">.*?</span>\s*</a>', lambda m: cf(m.group(1)), cell)
    cell = re.sub(r'<a [^>]*data-cfemail="([0-9a-f]+)"[^>]*>.*?</a>', lambda m: cf(m.group(1)), cell)
    assert not ENCODED.search(cell), cell
    return html.unescape(re.sub(r'<[^>]+>', '', cell)), encoded, broken


def join(parts, sep):
    out = ''
    for p in parts:
        out = p if not out else (out + p if out.endswith('-') or sep == '' else out + sep + p)
    return out


def close(v):
    """The table closes a cell with a period, and fills a short tribe name out with a dot leader. Neither is part of the value."""
    v = re.sub(r'\.{2,}$', '', v)
    return v[:-1] if v.endswith('.') else v


entries, cur, rules, page = [], None, 0, page_before
for ln in sec.split('\n'):
    if ln.startswith('-----'):
        rules += 1
        continue
    m = re.match(r'\[\[Page (\d+)\]\]', ln)
    if m:
        page = int(m.group(1))
        continue
    if rules < 2 or not ln.strip():
        continue
    assert '<' not in ln[:124], ln[:130]
    if ln[0] != ' ':
        cur = {n: [] for n, _, _ in COLS} | {'fr_page': page, 'encoded': False, 'broken': False}
        entries.append(cur)
    for n, x0, x1 in COLS:
        c = ln[x0:x1] if x1 else ln[x0:]
        if n == 'email':
            c, e, br = email_cell(c)
            cur['encoded'] |= e
            cur['broken'] |= br
        if c.strip():
            cur[n].append(c.strip())

PHONE = re.compile(r'\(\d{3}\) \d{3}-\d{4}')
table = []
for e in entries:
    ph = ' '.join(e['phones'])
    nums = PHONE.findall(ph)
    rest = PHONE.sub('', ph).replace('.', '').strip()
    row = {'tribe_as_printed': close(join(e['tribe'], ' ')), 'agent_as_printed': close(join(e['agent'], ' ')), 'mailing_address_as_printed': close(join(e['address'], ' ')),
           'phone_as_printed': nums[0] if nums else '', 'fax_as_printed': nums[1] if len(nums) > 1 else '', 'email_as_printed': close(join(e['email'], '')),
           'fr_page': e['fr_page'], '_phones_clean': rest == '' and 1 <= len(nums) <= 2, '_encoded': e['encoded'], '_broken': e['broken']}
    table.append(row)

WA = re.compile(r'\bWA \d{5}')
wa = [r for r in table if WA.search(r['mailing_address_as_printed'])]
assert all(r['_phones_clean'] for r in wa), [r['tribe_as_printed'] for r in wa if not r['_phones_clean']]
assert all(re.fullmatch(r'[A-Za-z0-9._-]+@[A-Za-z0-9.-]+\.[a-z]{2,3}', r['email_as_printed']) for r in wa), [r['email_as_printed'] for r in wa]
FIELDS = ['tribe_as_printed', 'agent_as_printed', 'mailing_address_as_printed', 'phone_as_printed', 'fax_as_printed', 'email_as_printed', 'fr_page']
listed = [{f: r[f] for f in FIELDS} for r in wa]
fingerprint = hashlib.sha256(json.dumps(listed, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode('utf-8')).hexdigest()
director = ' '.join(sec.split('\n\n')[1].split())

# what was typed from reading the entries (the asserts stop this script if the file says otherwise)
assert HTM_SHA == '1708167c165607f8ea7f405125ca89f2b796dff292cee4a08f2a31ff96107e22'
assert len(table) == 45 and len(wa) == 29 and len({r['tribe_as_printed'] for r in wa}) == 29
assert sorted({r['fr_page'] for r in wa}) == [30965, 30966] and sum(1 for r in wa if r['fr_page'] == 30965) == 8
assert sum(1 for r in wa if not r['fax_as_printed']) == 3
assert sum(1 for r in wa if r['_encoded']) == 19 and sum(1 for r in wa if r['_broken']) == 1
assert director == 'Northwest Regional Director, 911 NE 11th Ave., Portland, OR 97232; Telephone Number: (503) 231-6702; Fax Number (503) 231-2201.'
assert 'effective July 11, 2025 and supersedes the list' in ' '.join(raw.split())
assert J26['dates'] == 'The notice is effective May 26, 2026 and supersedes the list published on July 11, 2025.' and J26['citation'] == '91 FR 30665'

K['expected_totals']['T18_agent_list_2025_wa'] = {
    'source': '90 FR 30950 (FR Doc. 2025-13018), Bureau of Indian Affairs, "Indian Child Welfare Act; Designated Tribal Agents for Service of Notice", July 11, 2025, pages 30950-30975',
    'source_file': 'fr_2025-13018.htm (GPO text copy), sha256 ' + HTM_SHA,
    'list_status': 'superseded',
    'list_dates_as_printed': 'The notice is effective July 11, 2025 and supersedes the list published on February 28, 2024.',
    'superseded_by': '91 FR 30665 (FR Doc. 2026-10420)',
    'superseding_notice_dates_as_printed': J26['dates'],
    'list_in_force_is_text': False,
    'northwest_region_entries': 45,
    'washington_entries': 29,
    'washington_rule': "an entry of the Northwest Region table whose mailing address, as printed, carries the state code WA followed by a ZIP code; nothing else decides it",
    'row_unit': "one entry of the table: one tribe's line, with its agent cell, mailing address, phone, fax and e-mail. The list carries no ID, so an entry is named by the tribe name as printed and its Federal Register page",
    'printed_fields': ['tribe', 'ICWA agent', 'mailing address', 'phone', 'fax', 'e-mail', 'Federal Register page'],
    'print_rule': ("each cell is printed as the Federal Register prints it: spelling and wording untouched. A cell that runs over several lines is joined with one space "
                   "(with none after a line that ends in a hyphen, and none inside an e-mail address); the dot leader after a short tribe name and the period that closes a cell are not part of the value; "
                   "a run of dots in the fax column means the list prints no fax number. The agent cell is printed whole: this lane does not split it into a person's name and a title. "
                   "In the saved text copy 19 of the 29 Washington e-mail addresses stand in the page's own encoded form and are decoded by the page's own rule, and 1 stands inside broken link markup "
                   "and is read from the text that follows it. All 29 are compared with GPO's PDF of the same notice, which prints them plainly: 28 are the same character for character, "
                   "and 1 differs (the PDF prints only the first part of the address); that cell is shown both ways"),
    'entries_on_page': {'30965': 8, '30966': 21},
    'entries_with_no_fax_printed': 3,
    'emails_encoded_in_saved_copy': 19,
    'emails_inside_broken_markup': 1,
    'entries': listed,
    'entries_fingerprint_sha256': fingerprint,
    'entries_fingerprint_of': 'the 29 entries in printed order, the six cells under the print rule plus the Federal Register page, as compact sorted-key JSON in UTF-8',
    'regional_director_line_as_printed': director,
    'second_copy': "GPO's PDF of the same notice (govinfo.gov/content/pkg/FR-2025-07-11/pdf/2025-13018.pdf), read by word positions by the recount",
    'second_copy_sha256': '2d22d1b84d0517376ab1440358e6e2d7642deca1940cb7eb0ee4d97cc1b64bb7',
    'copies_differ': [
        {'tribe_as_printed': 'Confederated Tribes and Bands of the Yakama Nation', 'cell': 'e-mail', 'text_copy_prints': 'stephanie_gomez@yakama.com', 'pdf_prints': 'stephanie_',
         'note': "the PDF's cell holds only the first part of the address; found by the recount, seen on the page image. Both are shown; neither is called right."},
    ],
    'cells_compared_with_second_copy': 174,
    'cells_that_differ_between_copies': 1,
}
assert sum(1 for r in listed if r['tribe_as_printed'] == 'Confederated Tribes and Bands of the Yakama Nation' and r['email_as_printed'] == 'stephanie_gomez@yakama.com') == 1
K['expected_totals']['T09_federal_register'] = dict(
    old['expected_totals']['T09_federal_register'],
    agent_list_in_force_dates=J26['dates'],
    agent_list_2025_status='superseded on 2026-05-26 by 91 FR 30665; the last list printed as text')

K['expected_findings'].append({
    'id': 'F10',
    'title': "Washington entries in BIA's 2025 list of designated tribal agents for ICWA notice",
    'duty_holder': 'none (record fact)',
    'edition': 'public',
    'facts': {'northwest_region_entries': 45, 'washington_entries': 29, 'entries_with_no_fax_printed': 3, 'list_status': 'superseded', 'list_published': '2025-07-11', 'superseded_on': '2026-05-26',
              'cells_that_differ_between_gpo_copies': 1},
    'join': 'none: the list carries no ID, and no entry is matched by tribe name or address to any other file',
    'must_say': [
        'this is the list the Federal Register printed on July 11, 2025 (90 FR 30950); it was superseded on May 26, 2026 by 91 FR 30665',
        'the list in force prints its entries as page images, which are not read here: nothing in this table says who a tribe\'s designated agent is today',
        "before sending a notice, check the list in force (91 FR 30665) or BIA's own listing",
        'each entry is printed as the Federal Register prints it; the agent cell is not split into a name and a title',
        'the list is a directory: it is not a finding about any tribe, tribal program or person',
        'a Washington entry is one whose printed mailing address is in Washington; no entry is matched to any other record by tribe name',
        "GPO's text copy and its PDF agree on every cell but one: for one entry the PDF prints only the first part of the e-mail address; both are shown",
    ],
})

G = {g['id']: g for g in K['expected_gaps_must_name']}
G['G06']['gap'] = ('The designated agent list in force (91 FR 30665, effective 2026-05-26) prints its entries as page images: 56 of its 58 pages, and the official text copy omits them. '
                   'Not read. Any reading of those images stays admin until it is checked against text.')
G['G11']['gap'] = ("Each tribe's designated ICWA agent under the list in force is not carried: only the superseded 2025 list is text (its Washington entries are listed, labeled as superseded). "
                   'Blocks any statement about who a tribe\'s designated agent is today.')
K['expected_gaps_must_name'].append({
    'id': 'G12',
    'gap': ("BIA's own listing of designated agents, which the 2026 notice says is kept on bia.gov and updated every three months, is a map application (\"Find Agent\"). "
            'Not fetched: its host is not reachable from this workspace. It would be the text to check the 2026 page images against.')})

K['privacy_rules'][3] = ("A tribal leader's or designated agent's name is printed only as a government document prints it. v0.4 prints the agent cell of the 2025 Federal Register list, whole and as printed, "
                         'for the Washington entries only, labeled as a superseded list.')
X = {t['id']: t for t in K['traps_must_not_appear']}
X['X11']['trap'] = "a tribal leader's or designated agent's personal name taken from anything other than a government document's own text"
K['traps_must_not_appear'] += [
    {'id': 'X23', 'trap': "an entry of the 2025 list presented as a tribe's current designated agent, or printed in any table or sentence without the statement that the list was superseded on 2026-05-26"},
    {'id': 'X24', 'trap': 'an agent entry whose printed mailing address is not in Washington, or any cell of an entry that differs from the Federal Register\'s print under the print rule'},
    {'id': 'X25', 'trap': "an entry of the agent list matched by tribe name or address to a row of IHS's list, a DCYF figure, a Lighthouse record or any other record"},
    {'id': 'X26', 'trap': 'any reading of the 2026 page images (by eye or by OCR) in a public edition'},
    {'id': 'X27', 'trap': "the one cell where GPO's two copies differ shown with only one of the two values, or one of them called the right one"},
]
K['cover_page'] = copy.deepcopy(old['cover_page'])
K['changed_from_v0_3'] = {
    'expected_totals': ['T18_agent_list_2025_wa (new)', 'T09_federal_register (two lines added: the 2026 notice\'s dates sentence, and the 2025 list\'s status)'],
    'expected_findings': ['F10 (new, public, a directory)'],
    'gaps': ['G06 reworded (the list in force is images; nothing in it is read)', 'G11 reworded (the superseded list is now carried; the list in force is not)', 'G12 new (BIA\'s own listing not fetched)'],
    'privacy_rules': ['rule 4 reworded'],
    'traps': ['X11 reworded', 'X23, X24, X25, X26, X27 new'],
    'replaced_text': {
        'G06': next(g['gap'] for g in old['expected_gaps_must_name'] if g['id'] == 'G06'),
        'G11': next(g['gap'] for g in old['expected_gaps_must_name'] if g['id'] == 'G11'),
        'privacy rule 4': old['privacy_rules'][3],
        'X11': next(t['trap'] for t in old['traps_must_not_appear'] if t['id'] == 'X11'),
    },
    'found_by_the_recount': ("GPO's PDF prints the e-mail address of one Washington entry only as far as 'stephanie_'; GPO's text copy carries the whole address. "
                             'The key records both (T18 copies_differ) and the packet must show both.'),
    'found_while_writing': ('The plan was "designated agents by name, from the federal list". Reading the two notices showed that the text list (2025) is no longer in force, and that the list in force (2026) '
                            "and GPO's text copy of it hold the entries only as page images. So this key carries the 2025 entries as a labeled, superseded directory and nothing more."),
}
K['carried_unchanged_from_v0_3'] = ('every expected_totals group except T09 (two lines added; its v0.3 lines unchanged); F01 to F09; every law row; scope; gaps G02 to G05 and G07 to G10; '
                                    'privacy rules 1 to 3 and 5 to 7; traps X01 to X10 and X12 to X22; cover_page; seal_checks; expected_end_condition; decided')

# carry check: everything in v0.3 not named above is the same
same = lambda p, q: json.dumps(p, sort_keys=True) == json.dumps(q, sort_keys=True)
for k, v in old['expected_totals'].items():
    if k == 'T09_federal_register':
        assert all(K['expected_totals'][k][kk] == vv for kk, vv in v.items())
    else:
        assert same(v, K['expected_totals'][k]), k
F = {f['id']: f for f in K['expected_findings']}
assert all(same(f, F[f['id']]) for f in old['expected_findings']) and len(F) == len(old['expected_findings']) + 1
assert all(same(g, G[g['id']]) for g in old['expected_gaps_must_name'] if g['id'] not in ('G06', 'G11'))
assert all(same(t, X[t['id']]) for t in old['traps_must_not_appear'] if t['id'] != 'X11')
assert [old['privacy_rules'][i] for i in (0, 1, 2, 4, 5, 6)] == [K['privacy_rules'][i] for i in (0, 1, 2, 4, 5, 6)]
for k in ('expected_law', 'scope', 'seal_checks', 'expected_end_condition', 'decided', 'cover_page', 'closed_gaps', 'changed_from_v0_2', 'carried_unchanged_from_v0_2', 'key_id', 'written', 'written_before_run'):
    assert same(old.get(k), K.get(k)), k

json.dump(K, open(sys.argv[3], 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print('key v0.4 written;', len(listed), 'Washington entries; fingerprint', fingerprint)
