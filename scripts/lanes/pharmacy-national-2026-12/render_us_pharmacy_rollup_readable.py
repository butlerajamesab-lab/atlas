#!/usr/bin/env python3
"""Readable PDF of the sealed pharmacy roll-up (us-pharmacy-lane-2026-12-v1 or a later version), in the same shape as the state views:
cover (what this is, in short) -> the sealed synopsis without its codes -> how to read this -> reports 01 to 04.
The roll-up carries counts and seals only, so it has one edition (public). Its helpers (inline, md) and style are the state
renderer's, copied unchanged from render_us_pharmacy_readable.py.

0.2.0 (2026-12-22): the file name takes the bundle's own version; a roll-up that carries the prescriber spine totals
(U20 to U22) gets one more "in short" line and one more "how to read" line. A v1 roll-up renders as before.

Usage: python3 -I render_us_pharmacy_rollup_readable.py <rollup bundle dir> <out_dir>
"""
import datetime as _dt
import hashlib, html, json, os, re, subprocess, sys

RENDERER_VERSION = '0.2.0'
B, OUTD = sys.argv[1], sys.argv[2]
os.makedirs(OUTD, exist_ok=True)
J = lambda p: json.load(open(os.path.join(B, p), encoding='utf-8'))
man = J('manifest.json')
seal = J('export_meta.json')['seal']
assert man['scope']['state'] == 'US', 'not the roll-up'
V = {t['id']: t['value'] for t in man['totals']}
TITLE = 'United States pharmacy lane: what public records show'
TOK = re.compile(r'(\[(?:Q|R|L|F|D|G|C):[^\]]+\])')
FINDING_TITLES = set()
f0 = lambda v: f'{v:,}'
money = lambda v: f'${float(v):,.2f}'


def inline(s):
    out = []
    for part in TOK.split(s):
        if TOK.fullmatch(part or ''):
            out.append(f'<span class="tok">{html.escape(part)}</span>')
        else:
            out.append(re.sub(r'&quot;(.+?)&quot;', r'<q>\1</q>', html.escape(part)))
    return ''.join(out)


def md(text):
    h, in_list, in_table = [], False, False
    for line in text.splitlines():
        s = line.rstrip()
        if s.startswith('|') and re.fullmatch(r'\|[\s\-|]+\|', s):
            continue
        if s.startswith('|'):
            cells = [c.strip() for c in s.strip('|').split('|')]
            if not in_table:
                h.append('<table><tr>' + ''.join(f'<th>{inline(c)}</th>' for c in cells) + '</tr>'); in_table = True
            else:
                h.append('<tr>' + ''.join(f'<td>{inline(c)}</td>' for c in cells) + '</tr>')
            continue
        if in_table:
            h.append('</table>'); in_table = False
        if s.startswith('- '):
            if not in_list:
                h.append('<ul>'); in_list = True
            h.append(f'<li>{inline(s[2:])}</li>'); continue
        if in_list:
            h.append('</ul>'); in_list = False
        if s.startswith('### '):
            h.append(f'<h3>{inline(s[4:])}</h3>')
        elif s.startswith('## '):
            cls = ' class="finding"' if s[3:].strip() in FINDING_TITLES else ''
            h.append(f'<h2{cls}>{inline(s[3:])}</h2>')
        elif s.startswith('# '):
            h.append(f'<h1>{inline(s[2:])}</h1>')
        elif s.startswith('_') and s.endswith('_'):
            h.append(f'<p class="note">{inline(s[1:-1])}</p>')
        elif s:
            h.append(f'<p>{inline(s)}</p>')
    if in_list: h.append('</ul>')
    if in_table: h.append('</table>')
    return '\n'.join(h)



def report(name, strip_codes=False):
    t = open(os.path.join(B, 'report', name), encoding='utf-8').read()
    return '\n'.join(re.sub(r'\s*\[(?:Q|R|L|F|D|G|C):[^\]]+\]', '', l).rstrip() for l in t.split('\n')) if strip_codes else t


css = """
@page { size: Letter; margin: 0.6in 0.55in; }
body { font-family: 'DejaVu Sans', Arial, sans-serif; font-size: 9.6pt; line-height: 1.38; color: #1b1f24; }
h1 { font-size: 15pt; margin: 18pt 0 6pt; border-bottom: 1.5px solid #2b4a6f; padding-bottom: 3pt; page-break-before: always; }
h2 { font-size: 11.5pt; margin: 12pt 0 4pt; color: #2b4a6f; }
h2.finding { page-break-before: always; font-size: 13pt; border-bottom: 1px solid #c9d1da; padding-bottom: 2pt; }
h3 { font-size: 10pt; margin: 9pt 0 3pt; color: #3d4a57; }
ul { margin: 2pt 0 6pt 14pt; padding: 0; } li { margin: 0 0 3pt; }
.tok { font-size: 7pt; color: #7a8591; white-space: nowrap; }
q { font-style: italic; color: #333; }
p.note { color: #555; font-style: italic; }
table { border-collapse: collapse; width: 100%; font-size: 7.6pt; margin: 4pt 0 8pt; }
th, td { border: 1px solid #c9d1da; padding: 2pt 3pt; vertical-align: top; text-align: left; }
th { background: #eef2f6; }
td.n { text-align: right; white-space: nowrap; }
.cover { page-break-after: always; padding-top: 4pt; }
.ctitle { font-size: 22pt; font-weight: 700; color: #2b4a6f; margin: 6pt 0; line-height: 1.2; }
.kicker { color: #5b6773; font-size: 10pt; letter-spacing: .5pt; text-transform: uppercase; margin: 0; }
.sub { font-size: 13pt; color: #9a6b1f; margin: 0 0 12pt; font-weight: 600; }
.covermeta th { width: 22%; background: #f6f8fa; }
.covermeta td, .covermeta th { font-size: 9.4pt; padding: 3pt 6pt; }
.mono { font-family: monospace; font-size: 9pt; word-break: break-all; }
.cover h2 { margin: 8pt 0 3pt; }
.synopsis { font-size: 10.3pt; line-height: 1.45; margin: 0 0 4pt; }
.edition { border: 1px solid #9a6b1f; background: #fbf8f2; padding: 6pt 8pt; font-size: 8.6pt; }
.synopsispage { page-break-after: always; }
.synopsispage h1 { page-break-before: avoid; }
.synopsispage li { font-size: 9.6pt; line-height: 1.4; }
.words { white-space: pre-wrap; font-size: 8pt; border-left: 2px solid #9fb3c8; padding: 2pt 0 2pt 7pt; margin: 2pt 0 8pt; }
.wh { font-size: 9pt; margin: 9pt 0 2pt; color: #2b4a6f; page-break-after: avoid; }
.label { font-size: 7.5pt; color: #9a6b1f; font-weight: 600; }
.cover + h1 { page-break-before: avoid; }
"""

made = _dt.datetime.now(_dt.timezone.utc).date().isoformat()
short = [f"{f0(V['U02'][0])} prescribers wrote Medicare Part D prescriptions in 2024; {f0(V['U05'][0])} of them received {money(V['U04'][0])} from drug and device companies in {f0(V['U03'][0])} general payment records (U02 to U05).",
         f"{f0(V['U07'][0])} prescribers hold {f0(V['U06'][0])} owner or control roles at Medicare-enrolled facilities, matched by official ID, never by name (U06, U07).",
         f"Inspectors cited {f0(V['U08'][0])} drug deficiencies at {f0(V['U08'][1])} nursing homes and {f0(V['U10'][0])} at hospitals (U08, U10).",
         f"Medicaid paid for {f0(V['U12'][1])} prescriptions in 2024 in the {V['U12'][0]} bundles with Medicaid rows, {money(V['U12'][2])} before rebates (U12).",
         f"DEA's ARCOS total line for each of {V['U13'][0]} controlled drugs prints beside the sum of the state rows (U13)."]
if 'U20' in V:
    short.append(f"{f0(V['U20'][1])} of those prescribers hold {f0(V['U20'][0])} roles at {f0(V['U20'][2])} facilities enrolled in the 53; {f0(V['U22'][0])} hold a role at a facility "
                 f"enrolled in a state other than the state of their Part D record (U20, U22).")
what = ("This roll-up stands over the 53 sealed state pharmacy bundles: one for each of the 50 states, the District of Columbia, Guam and Puerto Rico. "
        "Each bundle names its prescribers and facilities and carries its own findings, the law, the inspectors' words and DEA's rows for the state; the roll-up "
        "repeats none of that. It pins every bundle by its seal, checks each bundle's totals against the national files they came from, and adds what no bundle "
        "holds: prescribers and hospitals in codes with no bundle, and DEA's national line for each drug. Nothing is added across companies, facilities or drugs, "
        "and no score, rank or rating is given.")
cover = ("<div class='cover'><p class='kicker'>Luminari export · readable view of a sealed bundle</p>"
         f"<div class='ctitle'>{html.escape(TITLE)}</div><p class='sub'>Roll-up of the 53 state bundles · one edition</p><table class='covermeta'>"
         "<tr><th>Scope</th><td>The 53 sealed state pharmacy bundles, pinned by seal, and what no bundle holds</td></tr>"
         "<tr><th>Data as of</th><td>Medicare Part D 2024 and Open Payments program year 2024 (CMS); CMS owner files 2026-11-12; nursing-home citations, November 2026; "
         "hospital statements, CMS QCOR; Medicaid 2024; DEA ARCOS 2024 and 2025. Each source is listed in report 01 with its fingerprint.</td></tr>"
         f"<tr><th>This view made</th><td>{made}</td></tr><tr><th>Edition</th><td>One edition: every item is a count or a seal from public files and sealed bundles</td></tr>"
         f"<tr><th>Seal</th><td class='mono'>{seal}</td></tr><tr><th>Status</th><td>Draft. Not a notice. Nothing has been sent.</td></tr></table>"
         f"<h2>What this is</h2><p class='synopsis'>{html.escape(what)}</p><h2>In short</h2><ul>" + ''.join(f'<li>{html.escape(x)}</li>' for x in short) + "</ul>"
         "<p class='note'>Every list is in state-code order, never by size. The seal above names the exact sealed bundle this view was made from; anyone holding "
         "the bundle can recompute it, and each member's seal, from the files themselves.</p></div>")
parts = [cover, '<div class="synopsispage">' + md(report('00-synopsis.md', strip_codes=True)) +
         "<p class='note'>This synopsis prints without its codes; each line's source is in report 00 of the sealed bundle.</p></div>"]
how = ("# How to read this\n\n"
       "- Each line ends with its citation: D = document, R = record, G = gap. The first 12 characters of an ID are printed; the full ID is in the bundle's data files.\n"
       "- A member's seal is the sha256 of its SHA256SUMS file. Recompute it from the member's folder and compare it with the table in report 01.\n"
       "- \"Codes with no bundle\" are Part D state codes with no nursing home in CMS's provider file: military mail (AA, AE, AP), American Samoa, Micronesia, the Northern "
       "Mariana Islands, the U.S. Virgin Islands, no state given (XX) and outside the U.S. (ZZ). Their prescribers are named in the national release files.\n"
       "- DEA ARCOS figures are grams sold to registrants, as reported to DEA, one drug at a time. They are not doses given and are never added across drugs.\n")
if 'U20' in V:
    how += ("- Each state's bundle lists the owner and control roles at its own facilities. Two states print side by side: the Part D file's state for the prescriber (2024) and the "
            "Enrollments file's state for the facility (2026). Neither file says why the two differ, and a role is a listed position, not care given there. The roll-up names no prescriber.\n"
            "- A prescriber with roles in two states is in both states' bundles, so the states' prescriber counts are not added; the national counts are counted once each (U20).\n")
parts.append(md(how))
for r in ('01-record.md', '02-findings.md', '03-gaps-and-conflicts.md', '04-findings-packet.md'):
    parts.append(re.sub(r'\b([a-z]{2}-pharmacy-lane-2026-12-v\d+)\b', r'<span style="white-space:nowrap">\1</span>', md(report(r))))
JS = """const { chromium } = require('playwright');
(async () => { const [hp, out, footer] = process.argv.slice(1);
  const b = await chromium.launch(); const p = await b.newPage(); p.setDefaultTimeout(0);
  await p.goto('file://' + hp, { timeout: 0 });
  await p.pdf({ path: out, format: 'Letter', printBackground: true, displayHeaderFooter: true, headerTemplate: '<div></div>', footerTemplate: footer,
                margin: { top: '0.6in', bottom: '0.65in', left: '0.55in', right: '0.55in' }, timeout: 0 });
  await b.close(); })();"""
fn = f"US-pharmacy-lane-rollup-readable-DRAFT-{man['bundle'].rsplit('-', 1)[-1]}.pdf"
hp = os.path.join(OUTD, fn[:-4] + '.html')
open(hp, 'w', encoding='utf-8').write(f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>{html.escape(TITLE)}</title><style>{css}</style></head><body>' + '\n'.join(parts) + '</body></html>')
footer = (f'<div style="font-size:7px;width:100%;text-align:center;color:#777;font-family:sans-serif">Draft, not a notice. United States pharmacy lane roll-up. '
          f'Seal {seal[:16]}… · page <span class="pageNumber"></span> of <span class="totalPages"></span></div>')
out = os.path.join(OUTD, fn)
subprocess.run(['node', '-e', JS, os.path.abspath(hp), os.path.abspath(out), footer], check=True)
os.remove(hp)
import pypdf
r = {'renderer': os.path.basename(__file__), 'renderer_version': RENDERER_VERSION, 'renderer_sha256': hashlib.sha256(open(__file__, 'rb').read()).hexdigest(),
     'bundle': man['bundle'], 'seal': seal, 'made': made,
     'pdfs': [{'file': fn, 'pages': len(pypdf.PdfReader(out).pages), 'bytes': os.path.getsize(out), 'sha256': hashlib.sha256(open(out, 'rb').read()).hexdigest()}]}
json.dump(r, open(os.path.join(OUTD, 'render-result.json'), 'w'), indent=1)
print(json.dumps({'pdfs': [(x['file'], x['pages']) for x in r['pdfs']]}))
