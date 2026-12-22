#!/usr/bin/env python3
"""A second count of the Washington entries of the list in force (91 FR 30665), by other means than the key's.

The key's reading was typed from the page pictures and laid on the ruled grid. This recount uses neither the grid nor that typing
for its own counts: it takes the whole-page machine reading (200 dpi, text boxes with positions), finds the column starts from the
header words it read on PDF page 33, groups boxes into entries by the gaps in the tribe column, and counts:
  - entries on PDF pages 33-37 whose address column holds WA and a ZIP code;
  - of those, the ones with no fax number.
Then, as a report and not as a pass mark, it says in how many Washington entries the digits of the phone number, the digits of the fax
number and the e-mail address it read are the same as in the typed reading. A difference there is a reading fault of one of the two;
this script cannot say which.

Run:  python3 -I tribal_icwa_key_recount_v6_list_in_force.py <machine_pages_200dpi.json> <reading_by_claude.json> <out.json>
The output holds counts and page/row positions only, no cell text.
"""
import json
import re
import sys

pages = {p['pdf_page']: p['boxes'] for p in json.load(open(sys.argv[1], encoding='utf-8'))['pages']}
typed = json.load(open(sys.argv[2], encoding='utf-8'))['washington_entries']

# column starts from the header words on PDF page 33
head = {}
for b in pages[33]:
    for word, col in (('Tribe', 'tribe'), ('ICWA Agent', 'agent'), ('Mailing', 'mailing_address'), ('Phone', 'phone'), ('Fax', 'fax'), ('mail Address', 'email')):
        if b['y0'] < 260 and word in b['text'] and col not in head:
            # the machine read "Phone No. Fax No." as one box: place the fax column where the word Fax starts inside it
            head[col] = b['x0'] + (round((b['x1'] - b['x0']) * b['text'].index(word) / len(b['text'])) if col == 'fax' else 0)
order = ['tribe', 'agent', 'mailing_address', 'phone', 'fax', 'email']
assert sorted(head) == sorted(order), head
starts = [head[c] - 12 for c in order]


def column(x):
    k = 0
    for i, s in enumerate(starts):
        if x >= s:
            k = i
    return order[k]


digits = lambda s: re.sub(r'\D', '', s)
squeeze = lambda s: re.sub(r'\s', '', s)
found = []
for page in (33, 34, 35, 36, 37):
    boxes = [b for b in pages[page] if b['y0'] > 140]          # below the running head
    tribe_tops, last = [], -999
    for b in boxes:
        if column(b['x0']) == 'tribe' and not re.match(r'^\d+\.\s', b['text']):
            if b['y0'] - last > 55:
                tribe_tops.append(b['y0'])
            last = b['y0']
    for i, top in enumerate(tribe_tops):
        end = tribe_tops[i + 1] if i + 1 < len(tribe_tops) else 10 ** 6
        cells = {c: [] for c in order}
        for b in boxes:
            if top - 12 <= b['y0'] < end - 12:
                cells[column(b['x0'])].append(b)
        everything = ' '.join(b['text'] for c in order for b in cells[c])
        if re.search(r'\bWA\s*9\d{4}|\bWA\b\s*$|, WA\b', ' '.join(b['text'] for b in cells['mailing_address'])) or re.search(r'\bWA ?9\d{4}', everything):
            found.append({'pdf_page': page, 'top': top, 'phone': digits(''.join(b['text'] for b in cells['phone']))[:10], 'fax': digits(''.join(b['text'] for b in cells['fax']))[:10],
                          'all': squeeze(everything)})

# pair each found entry with the typed entry of the same page in page order (order only; no name is compared)
by_page = {}
for e in typed:
    by_page.setdefault(e['pdf_page'], []).append(e)
per_page_found = {p: sum(1 for f in found if f['pdf_page'] == p) for p in (33, 34, 35, 36, 37)}
per_page_typed = {p: len(by_page.get(p, [])) for p in (33, 34, 35, 36, 37)}
phone_same = fax_same = email_same = paired = 0
if per_page_found == per_page_typed:
    for p in (33, 34, 35, 36, 37):
        for f, t in zip([f for f in found if f['pdf_page'] == p], by_page[p]):
            paired += 1
            phone_same += f['phone'] == digits(''.join(t['phone']))
            fax_same += f['fax'] == digits(''.join(t['fax']))
            email_same += squeeze(''.join(t['email'])) in f['all']
out = {
    'what': 'second count of the Washington entries of 91 FR 30665, from the whole-page machine reading at 200 dpi; counts and positions only',
    'column_starts_from_the_header_words': dict(zip(order, starts)),
    'washington_entries_found': len(found),
    'washington_entries_found_per_pdf_page': {str(k): v for k, v in per_page_found.items()},
    'washington_entries_with_no_fax_number': sum(1 for f in found if not f['fax']),
    'paired_with_the_typed_reading_by_page_order': paired,
    'report_not_a_pass_mark': {'phone_digits_same': phone_same, 'fax_digits_same': fax_same, 'email_same_ignoring_spaces': email_same, 'of': paired},
}
json.dump(out, open(sys.argv[3], 'w', encoding='utf-8'), indent=1)
print(json.dumps(out, indent=1))
