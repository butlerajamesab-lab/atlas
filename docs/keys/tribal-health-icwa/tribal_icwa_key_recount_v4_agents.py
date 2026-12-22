#!/usr/bin/env python3
"""Second reading of BIA's 2025 list of designated tribal agents (90 FR 30950), for answer key v0.4.

The key reads GPO's text copy of the notice by fixed column positions. This script reads GPO's PDF of the same notice
by word positions on the page, with its own code, and shares nothing with the key maker.

Run:  python3 -I tribal_icwa_key_recount_v4_agents.py <2025-13018.pdf> > recount_v4_agents_output.json
Needs poppler's pdftotext on the path (it gives each word with its place on the page).

How it reads the table:
- the Northwest Region table is every word below the table heading that follows "7. Northwest Region", down to "8. Pacific Region", page by page;
- the six columns are the five widest strips of the page that no word of the table touches;
- an entry starts on a line whose first word sits at the left edge of the first column (a continued line is indented);
- a Washington entry is one whose mailing address cell holds "WA" followed by a ZIP code.
"""
import html
import json
import re
import subprocess
import sys

PDF = sys.argv[1]
xml = subprocess.run(['pdftotext', '-bbox', PDF, '-'], check=True, capture_output=True, text=True).stdout
WORD = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>')


def words(page):
    return [(float(a), float(b), float(c), float(d), html.unescape(t)) for a, b, c, d, t in WORD.findall(page)]


def line_of(ws, y):
    return sorted((w for w in ws if abs(w[1] - y) < 2.5), key=lambda w: w[0])


def find(ws, *texts, after=0.0):
    """y of the first line, below `after`, that holds these words side by side."""
    for w in sorted(ws, key=lambda w: w[1]):
        if w[1] > after and w[4] == texts[0]:
            ln = [x[4] for x in line_of(ws, w[1]) if x[0] >= w[0] - 0.1]
            if ln[:len(texts)] == list(texts):
                return w[1]
    return None


pages = [words(p) for p in xml.split('<page ')[1:]]
strips, in_table = [], False            # (fr_page, table words) for each page that holds part of the Northwest table
for ws in pages:
    fr = next((int(w[4]) for w in ws if w[1] < 50 and re.fullmatch(r'\d{5}', w[4])), None)
    top, bottom = None, min((w[1] for w in ws if w[4] == 'VerDate'), default=1e9) - 3
    start = find(ws, '7.', 'Northwest', 'Region')
    if start is not None and find(ws, 'Northwest', 'Regional', 'Director,', after=start) is not None:
        in_table = True
        top = find(ws, 'Tribe', 'ICWA', 'agent', after=start)
    elif in_table:
        top = find(ws, 'Tribe', 'ICWA', 'agent')
    if not in_table:
        continue
    end = find(ws, '8.', 'Pacific', 'Region')
    if end is not None:
        bottom, in_table = end - 3, False
    body = [w for w in ws if top + 6 < w[1] < bottom and w[0] > 30 and (w[3] - w[1]) < 12]   # under the heading row; margin print (set sideways) is taller than a line
    strips.append((fr, body))

allw = [w for _, b in strips for w in b]
left, right = min(w[0] for w in allw), max(w[2] for w in allw)
edges = sorted([(w[0], w[2]) for w in allw])
gaps, reach = [], left
for x0, x1 in edges:
    if x0 > reach:
        gaps.append((x0 - reach, reach, x0))
    reach = max(reach, x1)
cuts = sorted((g[1] + g[2]) / 2 for g in sorted(gaps, reverse=True)[:5])
bounds = [left - 1] + cuts + [right + 1]
col = lambda w: next(i for i in range(6) if bounds[i] <= (w[0] + w[2]) / 2 < bounds[i + 1])

entries = []
for fr, body in strips:
    ys = sorted({round(w[1], 0) for w in body})
    lines, cur = [], []
    for w in sorted(body, key=lambda w: (w[1], w[0])):
        if cur and abs(w[1] - cur[0][1]) > 2.5:
            lines.append(cur)
            cur = []
        cur.append(w)
    if cur:
        lines.append(cur)
    for ln in lines:
        ln.sort(key=lambda w: w[0])
        if abs(ln[0][0] - left) < 1.5:
            entries.append({'fr_page': fr, 'cells': [[] for _ in range(6)]})
        for w in ln:
            entries[-1]['cells'][col(w)].append(w[4])

NAMES = ['tribe', 'agent', 'mailing_address', 'phone', 'fax', 'email']
out_entries = []
for e in entries:
    r = {n: ' '.join(c) for n, c in zip(NAMES, e['cells'])}
    r['fr_page'] = e['fr_page']
    out_entries.append(r)
wa = [r for r in out_entries if re.search(r'\bWA \d{5}', r['mailing_address'])]
alnum = lambda s: re.sub(r'[^A-Za-z0-9]', '', s)
out = {
    'source_pdf_sha256': __import__('hashlib').sha256(open(PDF, 'rb').read()).hexdigest(),
    'column_cuts_pt': [round(c, 1) for c in cuts],
    'northwest_region_entries': len(out_entries),
    'washington_entries': len(wa),
    'entries_on_page': {str(p): sum(1 for r in wa if r['fr_page'] == p) for p in sorted({r['fr_page'] for r in wa})},
    'entries_with_no_fax_printed': sum(1 for r in wa if not alnum(r['fax'])),
    'washington': wa,
}
json.dump(out, sys.stdout, indent=1, ensure_ascii=False)
print()
