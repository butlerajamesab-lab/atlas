#!/usr/bin/env python3
"""Compare the designated-agent items of WA_TRIBAL_HEALTH_ICWA_KEY v0.4 (T18) with the second reading from GPO's PDF, item by item.

Run:  python3 -I compare_key_to_recount_v4_agents.py <key_v0.4.json> <recount_v4_agents_output.json>
Exits 1 if any item differs. Earlier items are compared by the v1 and v3 compare scripts, which read this key too.

How two readings of one cell are held equal: the PDF breaks words with a hyphen at line ends and uses printer's quotes and dashes, and the text copy does not.
So the tribe, agent and address cells are compared on their letters and digits, in order, with case kept; phone and fax on their digits;
the e-mail address character for character once spaces and the cell's closing period are gone.
Where the key itself says GPO's two copies differ in a cell, the recount must show exactly the PDF value the key records.
"""
import json
import re
import sys

T = json.load(open(sys.argv[1], encoding='utf-8'))['expected_totals']['T18_agent_list_2025_wa']
R = json.load(open(sys.argv[2], encoding='utf-8'))
rows = []


def eq(item, key_val, recount_val):
    rows.append((item, key_val == recount_val, key_val, recount_val))


alnum = lambda s: re.sub(r'[^A-Za-z0-9]', '', s)
digits = lambda s: re.sub(r'\D', '', s)
mail = lambda s: re.sub(r'\.$', '', re.sub(r'\s', '', s))
differ = {(d['tribe_as_printed'], d['cell']): d for d in T.get('copies_differ', [])}

eq('T18 PDF is the pinned one', T['second_copy_sha256'], R['source_pdf_sha256'])
eq('T18 Northwest Region entries', T['northwest_region_entries'], R['northwest_region_entries'])
eq('T18 Washington entries', T['washington_entries'], R['washington_entries'])
eq('T18 entries on each Federal Register page', T['entries_on_page'], R['entries_on_page'])
eq('T18 entries with no fax printed', T['entries_with_no_fax_printed'], R['entries_with_no_fax_printed'])
eq('T18 entries: how many', len(T['entries']), len(R['washington']))
eq('T18 entries: same tribes in the same order', [alnum(e['tribe_as_printed']) for e in T['entries']], [alnum(r['tribe']) for r in R['washington']])
n_diff = 0
for e, r in zip(T['entries'], R['washington']):
    t = e['tribe_as_printed']
    eq(f'T18 {t}: tribe', alnum(e['tribe_as_printed']), alnum(r['tribe']))
    eq(f'T18 {t}: agent', alnum(e['agent_as_printed']), alnum(r['agent']))
    eq(f'T18 {t}: mailing address', alnum(e['mailing_address_as_printed']), alnum(r['mailing_address']))
    eq(f'T18 {t}: phone', digits(e['phone_as_printed']), digits(r['phone']))
    eq(f'T18 {t}: fax', digits(e['fax_as_printed']), digits(r['fax']))
    if (t, 'e-mail') in differ:
        n_diff += 1
        eq(f'T18 {t}: e-mail (the key says the copies differ; the PDF value it records)', differ[(t, 'e-mail')]['pdf_prints'], mail(r['email']))
        eq(f'T18 {t}: e-mail (the text copy value the key records is the entry\'s value)', differ[(t, 'e-mail')]['text_copy_prints'], e['email_as_printed'])
    else:
        eq(f'T18 {t}: e-mail', e['email_as_printed'], mail(r['email']))
    eq(f'T18 {t}: Federal Register page', e['fr_page'], r['fr_page'])
eq('T18 cells where the two copies differ: every one the key names was met', len(differ), n_diff)

bad = [r for r in rows if not r[1]]
for item, ok, a, b in rows:
    print(('MATCH ' if ok else 'DIFF  ') + item + ('' if ok else f'\n      key {a!r}\n      recount {b!r}'))
print(f'{len(rows) - len(bad)} of {len(rows)} items match')
sys.exit(1 if bad else 0)
