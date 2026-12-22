#!/usr/bin/env python3
"""Compare the list-in-force items of WA_TRIBAL_HEALTH_ICWA_KEY v0.6 (T20) with the second count, item by item.

Run:  python3 -I compare_key_to_recount_v6_list_in_force.py <key_v0.6.json> <recount_v6_list_in_force_output.json>
Exits 1 if any item differs. Earlier items are compared by the v1, v3, v4 and v5 compare scripts, which read this key too.

What this can and cannot show: the second count finds the Washington entries by other means (whole-page machine reading, no grid,
no typing), so it checks HOW MANY entries there are, where they sit and how many print no fax number. It does not check a single
letter of the typed reading. The three "same" figures it reports are printed here as a report, not compared.
"""
import json
import sys

T = json.load(open(sys.argv[1], encoding='utf-8'))['expected_totals']['T20_agent_list_in_force_2026_wa']
R = json.load(open(sys.argv[2], encoding='utf-8'))
rows = []


def eq(item, key_val, recount_val):
    rows.append((item, key_val == recount_val, key_val, recount_val))


eq('T20 Washington entries', T['washington_entries'], R['washington_entries_found'])
for page in sorted(T['washington_entries_per_pdf_page']):
    eq(f'T20 Washington entries on PDF page {page}', T['washington_entries_per_pdf_page'][page], R['washington_entries_found_per_pdf_page'].get(page))
eq('T20 entries with no fax printed', T['entries_with_no_fax_printed'], R['washington_entries_with_no_fax_number'])
eq('T20 every Washington row of the key has an entry of the second count at the same place in page order', len(T['washington_rows']), R['paired_with_the_typed_reading_by_page_order'])
eq('T20 rows listed in the key', T['washington_entries'], len(T['washington_rows']))
eq('T20 cells', T['how_read']['cells'], 6 * R['washington_entries_found'])

bad = [r for r in rows if not r[1]]
for item, ok, a, b in rows:
    print(('MATCH ' if ok else 'DIFF  ') + item + ('' if ok else f'\n      key {a!r}\n      recount {b!r}'))
print(f'{len(rows) - len(bad)} of {len(rows)} items match')
rep = R['report_not_a_pass_mark']
print(f"report, not a pass mark: of {rep['of']} Washington entries, the whole-page machine reading has the same phone digits as the typed reading in {rep['phone_digits_same']}, "
      f"the same fax digits in {rep['fax_digits_same']} and the same e-mail address in {rep['email_same_ignoring_spaces']}")
sys.exit(1 if bad else 0)
