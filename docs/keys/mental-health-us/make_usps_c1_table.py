#!/usr/bin/env python3
"""Reads USPS Publication 28, Appendix C1 (Street Suffix Abbreviations) as served by pe.usps.com and writes the table as JSON.
Nothing is typed by hand: every row comes from the page. Usage: python3 -I make_usps_c1_table.py <28apc_002.htm> <out.json> <read date>

to_standard maps a word to the Postal Service standard suffix abbreviation: a standard abbreviation maps to itself; then each
primary suffix name and each commonly used form maps to its row's standard abbreviation. One word is listed two ways (MDW is
the standard abbreviation of MEADOW and also a commonly used form of MEADOWS): a standard abbreviation always stays itself.
"""
import hashlib, html, json, re, sys
SRC, OUT, READ = sys.argv[1:4]
s = open(SRC, encoding='utf-8', errors='replace').read()
rows = []
for tr in re.findall(r'<tr[^>]*>(.*?)</tr>', s, flags=re.S | re.I):
    c = [re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', x))).strip() for x in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', tr, flags=re.S | re.I)]
    if c:
        rows.append(c)
i = [k for k, x in enumerate(rows) if x[0] == 'Primary Street Suffix Name']
assert len(i) == 1 and rows[i[0]] == ['Primary Street Suffix Name', 'Commonly Used Street Suffix or Abbreviation', 'Postal Service Standard Suffix Abbreviation']
table, cur = [], None
for x in rows[i[0] + 1:]:
    if len(x) == 3 and x[0] and x[1] and x[2]:
        cur = (x[0], x[2]); table.append([x[0], x[1], x[2]])
    elif len(x) == 1 and x[0] and cur:
        table.append([cur[0], x[0], cur[1]])
    else:
        assert not any(x), x
assert all(re.fullmatch(r'[A-Z]+', w) for t in table for w in t)
std = {t[2] for t in table}
m = {w: w for w in std}
dup = []
for p, v, a in table:
    for w in (p, v):
        if w in m and m[w] != a:
            dup.append([w, m[w], a]); continue
        m[w] = a
assert dup == [['MDW', 'MDW', 'MDWS']], dup
json.dump({'source': 'USPS Publication 28, Postal Addressing Standards, Appendix C1, Street Suffix Abbreviations',
           'url': 'https://pe.usps.com/text/pub28/28apc_002.htm', 'read': READ, 'page_sha256': hashlib.sha256(open(SRC, 'rb').read()).hexdigest(),
           'columns': rows[i[0]], 'rows': table, 'primary_names': len({t[0] for t in table}),
           'listed_two_ways': [{'word': 'MDW', 'kept_as': 'MDW', 'also_listed_under': 'MEADOWS (MDWS)', 'rule': 'a standard abbreviation stays itself'}],
           'to_standard': dict(sorted(m.items()))}, open(OUT, 'w', encoding='utf-8'), indent=1)
print(len(table), 'rows;', len({t[0] for t in table}), 'primary names;', len(m), 'words')
