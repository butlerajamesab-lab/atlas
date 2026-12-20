#!/usr/bin/env python3
"""Readable PDF of the sealed US housing roll-up: a cover page with 'What this is', the plain-language synopsis (report 00,
printed with its codes small and grey, as the elder-care v24 packet does), then the four reports with citation tokens kept
(shown small), and how to check the bundle yourself.

Changed 2026-12-20 for roll-up v2 (Alexander: "All lanes should be like this", about the WA elder-care v24 packet): the synopsis
now prints with every code and every table row, and a closing section says how to recompute the seal and each member's seal.

Written 2026-12-20 for the housing roll-up. The slice renderer (render_housing_readable.py) reads a slice's explorer index,
which a roll-up does not carry, so this is a separate script; its markdown, style and plain-text helpers are copied from
that renderer unchanged, and the slice renderer itself is not changed. The roll-up carries no admin items (no records, quotes
or findings), so it has one edition, readable by anyone; the cover says so.

Needs node with the playwright package (the PDF is printed by headless Chromium).
Usage: python3 -I render_housing_rollup_readable.py <rollup_bundle_dir> <out.pdf>
"""
import datetime, html, json, os, re, subprocess, sys

B, OUT = sys.argv[1], sys.argv[2]
J = lambda *p: json.load(open(os.path.join(B, *p), encoding='utf-8'))
manifest = J('manifest.json')
if 'pins' not in manifest:
    raise SystemExit('not a roll-up bundle (no pins in the manifest)')
if J('data', 'records.json') or J('data', 'quotes.json') or J('data', 'findings.json'):
    raise SystemExit('this roll-up carries rows; it needs the two-edition renderer')
TITLE = manifest['bundle']
seal = J('export_meta.json')['seal']
TOK = re.compile(r'(\[(?:Q|R|L|F|D|G|C):[^\]]+\]|\[user-entered\])')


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
            h.append(f'<h2>{inline(s[3:])}</h2>')
        elif s.startswith('# '):
            h.append(f'<h1>{inline(s[2:])}</h1>')
        elif s.startswith('_') and s.endswith('_'):
            h.append(f'<p class="note">{inline(s[1:-1])}</p>')
        elif s.startswith('@@HELD@@'):
            h.append(f'<p class="note held">{html.escape(s[8:])}</p>')
        elif s:
            h.append(f'<p>{inline(s)}</p>')
    if in_list: h.append('</ul>')
    if in_table: h.append('</table>')
    return '\n'.join(h)


css = """@page { size: Letter; margin: 0.6in 0.55in; }
body { font-family: 'DejaVu Sans', Arial, sans-serif; font-size: 9.6pt; line-height: 1.38; color: #1b1f24; }
h1 { font-size: 15pt; margin: 18pt 0 6pt; border-bottom: 1.5px solid #2b4a6f; padding-bottom: 3pt; page-break-before: always; }
h2 { font-size: 11.5pt; margin: 12pt 0 4pt; color: #2b4a6f; }
ul { margin: 2pt 0 6pt 14pt; padding: 0; } li { margin: 0 0 3pt; }
.tok { font-size: 7pt; color: #7a8591; white-space: nowrap; }
q { font-style: italic; color: #333; }
p.note { color: #555; font-style: italic; } p.held { border-left: 2px solid #9a6b1f; padding-left: 6pt; }
table { border-collapse: collapse; width: 100%; font-size: 7.6pt; margin: 4pt 0 8pt; }
th, td { border: 1px solid #c9d1da; padding: 2pt 3pt; vertical-align: top; text-align: left; }
th { background: #eef2f6; }
.edition { border: 1px solid #9a6b1f; background: #fbf8f2; padding: 4pt 7pt; font-size: 8pt; margin: 4pt 0 0; }
.cover { page-break-after: always; padding-top: 0; }
.ctitle { font-size: 17pt; font-weight: 700; color: #2b4a6f; margin: 6pt 0; line-height: 1.2; }
.kicker { color: #5b6773; font-size: 9pt; letter-spacing: .5pt; text-transform: uppercase; margin: 0; }
.sub { font-size: 13pt; color: #9a6b1f; margin: 0 0 12pt; font-weight: 600; }
.covermeta th { width: 22%; background: #f6f8fa; } .covermeta td, .covermeta th { font-size: 8.8pt; padding: 2pt 5pt; }
.mono { font-family: monospace; font-size: 9pt; word-break: break-all; }
.cover h2 { margin: 6pt 0 2pt; } .cover .note { font-size: 8.5pt; }
.synopsis { font-size: 9.8pt; line-height: 1.38; margin: 0 0 4pt; }
.synopsispage { page-break-after: always; } .synopsispage li { font-size: 9.8pt; line-height: 1.4; }
.cover li { font-size: 8.8pt; margin: 0 0 1.5pt; } .sub { margin-bottom: 8pt !important; }
"""


def plain(txt):
    """Report 00 for reading: citation codes taken out (they stay in the sealed report), and a table column left empty by that dropped."""
    out, drop = [], False
    for line in txt.splitlines():
        if line.startswith('_') and line.endswith('_'):
            continue
        if line.startswith('|'):
            cells = line.strip().strip('|').split('|')
            if not re.fullmatch(r'\|[\s\-|]+\|', line.strip()) and cells[-1].strip().startswith('Records ('):
                drop = True
            if drop:
                cells = cells[:-1]
            line = '|' + '|'.join(cells) + '|'
        else:
            drop = False
        out.append(re.sub(r'\s+(?=[.;,]?$)', '', TOK.sub('', line)).rstrip())
    return '\n'.join(out)



parts = ['@@COVER@@']
_s = open(os.path.join(B, 'report', '00-synopsis.md'), encoding='utf-8').read()
parts.append('<div class="synopsispage">' + md(_s) + '<p class="note">This synopsis is sealed in the bundle as report/00-synopsis.md. The small grey codes point to '
             'the exact document or gap each line rests on, and every number in it comes from the reports that follow.</p></div>')
parts.append('<p class="note">Each line ends with its citation: D = document, G = gap. The sealed files are the evidence; this view only prints them.</p>')
for r in ['01-record.md', '02-findings.md', '03-gaps-and-conflicts.md', '04-findings-packet.md']:
    parts.append(md(open(os.path.join(B, 'report', r), encoding='utf-8').read()))

T = {x['id']: x for x in manifest['totals']}
_pins = manifest['pins']
_np = len(_pins) if isinstance(_pins, (list, dict)) else 0
parts.append("<h1>How to check this yourself</h1><ul>"
             "<li>The seal is the SHA-256 of the bundle's SHA256SUMS file. Run <span class='mono'>sha256sum -c SHA256SUMS</span> inside the bundle, then "
             "<span class='mono'>sha256sum SHA256SUMS</span>: the second must print the seal on the cover.</li>"
             f"<li>The manifest pins {_np} member bundles by their seals. Each member, checked the same way inside its own folder, must print the seal pinned here; "
             "a member with any other seal is not the one this roll-up stands over.</li>"
             "<li>Every total in report 01 is a sum over the members' own sealed totals, or a count read from the national file named beside it in the document "
             "index, with that file's fingerprint. The builder stops if any member's sum differs from the national file.</li>"
             "<li>Anyone holding the same pinned inputs and the builder named in the manifest can rebuild the bundle in another folder and must get the same seal.</li>"
             "</ul>")
n = lambda v: f'{v:,}'
u01, u02, u03, u06, u07, u08, u09 = (T[k]['value'] for k in ('U01', 'U02', 'U03', 'U06', 'U07', 'U08', 'U09'))
syn = (f"This is the national roll-up of the housing records: it stands over {u01[2]} sealed bundles, one for each of the 50 states, the District of Columbia "
       f"and Puerto Rico, and checks that they add up to the national files they came from. It holds no property, owner or complaint rows of its own, so nothing "
       "is counted twice. It lists what no state bundle holds yet: the territories, properties with no state on HUD's file, and federal award records that tie "
       "to no HUD contract. Every fact comes from a government file and points back to it. Nothing here is an opinion, a score or a ranking.")
short = [f"HUD's Section 8 file lists {n(u02[0])} properties; the {u01[2]} bundles hold {n(u02[1])}, and {n(u02[2])} are in the territories or have no state (U02).",
         f"{n(u09[0])} properties in {u09[1]} jurisdictions carry HUD's published score at 30 or less, where HUD's rule sends a property for enforcement review (U09).",
         f"The tax-credit database lists {n(u06[0])} projects; {n(u06[2])} are in the territories (U06).",
         f"{n(u07[0])} federal award records for four HUD rent programs; {n(sum(T['U07']['held_by_no_slice'].values()))} tie to no HUD contract by contract number (U07).",
         f"The CFPB lists {n(u08[0])} mortgage complaints; {n(u08[2])} are from territories, military addresses or no state (U08)."]
cover = ("<div class='cover'>"
         "<p class='kicker'>Luminari export · readable view of a sealed bundle</p>"
         f"<div class='ctitle'>{html.escape(TITLE)}</div>"
         "<p class='sub'>One edition (the roll-up carries no admin items)</p>"
         "<table class='covermeta'>"
         f"<tr><th>Scope</th><td>United States: {u01[2]} sealed housing bundles pinned by seal, and what the national files hold outside them</td></tr>"
         "<tr><th>Data as of</th><td>HUD files and the USAspending and CFPB reads listed in the record, each with its fingerprint.</td></tr>"
         f"<tr><th>This view made</th><td>{datetime.datetime.now(datetime.timezone.utc).date().isoformat()}</td></tr>"
         f"<tr><th>Seal</th><td class='mono'>{seal}</td></tr>"
         "<tr><th>Status</th><td>Draft. Not a notice. Nothing has been sent.</td></tr>"
         "</table>"
         "<h2>What this is</h2><p class='synopsis'>" + html.escape(syn, quote=False) + "</p>"
         "<h2>In short</h2><ul>" + ''.join(f"<li>{html.escape(x, quote=False)}</li>" for x in short) + "</ul>"
         "<p class='note'>Facts side by side, from public records. No scores, star ratings or rankings. Tenants, residents, applicants and people who complained "
         "are never named. Anyone holding the bundle can recompute the seal above from its own files.</p></div>")
parts = [x.replace('@@COVER@@', cover) for x in parts]
doc = (f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>{html.escape(TITLE)}</title><style>{css}</style></head><body>'
       + '\n'.join(parts) + '</body></html>')
hp = OUT[:-4] + '.html'
open(hp, 'w', encoding='utf-8').write(doc)
footer = (f'<div style="font-size:7px;width:100%;text-align:center;color:#777">One edition · Draft, not a notice · seal {seal[:16]} · '
          'page <span class="pageNumber"></span> of <span class="totalPages"></span></div>')
js = """const { chromium } = require('playwright');
(async () => { const [hp, out, footer] = process.argv.slice(1);
  const b = await chromium.launch(); const p = await b.newPage();
  await p.goto('file://' + hp);
  await p.pdf({ path: out, format: 'Letter', printBackground: true, displayHeaderFooter: true, headerTemplate: '<div></div>', footerTemplate: footer,
                margin: { top: '0.6in', bottom: '0.6in', left: '0.55in', right: '0.55in' } });
  await b.close(); })();"""
# Node resolves playwright from the caller's working directory, so run this from a folder you trust, not from inside downloaded inputs.
subprocess.run(['node', '-e', js, os.path.abspath(hp), os.path.abspath(OUT), footer], check=True)
print(OUT)
