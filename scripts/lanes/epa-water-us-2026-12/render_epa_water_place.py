#!/usr/bin/env python3
"""Readable HTML and PDF of a sealed every-state EPA water bundle (one place, or the national roll-up).

Order, as in the other lanes' packets: cover -> the sealed synopsis without its codes -> how to read this -> the reports,
each finding on its own page. Every word about the place comes from the bundle: the cover text is the sealed manifest's `cover`.
There is one edition, public, because the bundle holds no admin item; the script stops if it finds one.

Usage: python3 -I render_epa_water_place.py <bundle_dir> <out.html> [<bundle_dir> <out.html> ...] [--pdf]
With --pdf, a PDF is written beside each HTML file (needs node with the playwright package). The date of the view is the
one thing not read from the bundle; pass --made YYYY-MM-DD to fix it.
"""
import datetime, html, json, os, re, subprocess, sys

args = sys.argv[1:]
PDF = '--pdf' in args
made = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
if '--made' in args:
    i = args.index('--made'); made = args[i + 1]; del args[i:i + 2]
args = [a for a in args if a != '--pdf']
TOK = re.compile(r'(\[(?:Q|R|L|F|D|G|C):[^\]]+\])')
NOWRAP = re.compile(r'[A-Z0-9]{7,12}|\d{4}-\d{2}-\d{2}|\d\d-\d{4}-\d{4}|\$?[\d,]+(?:\.\d\d)?|[A-Z]{2}\d|yes|no')   # IDs, dates, counts, amounts and codes stay on one line
CSS = """
@page { size: Letter; margin: 0.6in 0.55in; }
body { font-family: 'DejaVu Sans', Arial, sans-serif; font-size: 9.6pt; line-height: 1.38; color: #1b1f24; }
h1 { font-size: 15pt; margin: 18pt 0 6pt; border-bottom: 1.5px solid #2b4a6f; padding-bottom: 3pt; page-break-before: always; }
h2 { font-size: 11.5pt; margin: 12pt 0 4pt; color: #2b4a6f; }
h2.finding { page-break-before: always; font-size: 13pt; border-bottom: 1px solid #c9d1da; padding-bottom: 2pt; }
h3 { font-size: 10pt; margin: 9pt 0 3pt; color: #3d4a57; }
h1, h2, h3 { break-after: avoid; }
ul { margin: 2pt 0 6pt 14pt; padding: 0; } li { margin: 0 0 3pt; overflow-wrap: anywhere; break-inside: avoid; }
li:nth-last-child(-n+2) { break-before: avoid; }   /* never one leftover line alone on a page */
.tok { font-size: 7pt; color: #7a8591; white-space: nowrap; }
q { font-style: italic; color: #333; }
p.note { color: #555; font-style: italic; }
table { border-collapse: collapse; width: 100%; font-size: 7.4pt; margin: 4pt 0 8pt; }
th, td { border: 1px solid #c9d1da; padding: 2pt 3pt; vertical-align: top; text-align: left; overflow-wrap: anywhere; }
td:first-child { overflow-wrap: normal; } td.nw { white-space: nowrap; } td .tok, th .tok { white-space: normal; overflow-wrap: anywhere; }
table.wide { font-size: 6.6pt; } table.wide th, table.wide td { padding: 2pt; } table.wide .tok { font-size: 6pt; }
th { background: #eef2f6; overflow-wrap: normal; } tr { break-inside: avoid; } thead { display: table-header-group; }
.cover { page-break-after: always; padding-top: 4pt; }
.ctitle { font-size: 21pt; font-weight: 700; color: #2b4a6f; margin: 6pt 0; line-height: 1.2; }
.kicker { color: #5b6773; font-size: 10pt; letter-spacing: .5pt; text-transform: uppercase; margin: 0; }
.covermeta th { width: 22%; background: #f6f8fa; } .covermeta td, .covermeta th { font-size: 9.4pt; padding: 3pt 6pt; }
.mono { font-family: monospace; font-size: 9pt; word-break: break-all; }
.synopsis { font-size: 10.3pt; line-height: 1.45; margin: 0 0 4pt; }
.edition { border: 1px solid #9a6b1f; background: #fbf8f2; padding: 6pt 8pt; font-size: 8.6pt; margin: 5pt 0; }
.synopsispage { page-break-after: always; font-size: 9pt; } .synopsispage li { margin-bottom: 2pt; } .synopsispage h1 { page-break-before: avoid; }
"""


def quoted(part):
    """Quoted text becomes a <q> element; a quotation that holds marks of its own stays one quotation."""
    out, depth, start = [], 0, 0
    for i, ch in enumerate(part):
        if ch != '"':
            continue
        opens, closes = i == 0 or part[i - 1] in ' (', i == len(part) - 1 or part[i + 1] in ' .,;:)'
        if opens and not (closes and depth):
            if depth == 0:
                out.append(html.escape(part[start:i])); start = i + 1
            depth += 1
        elif closes and depth:
            depth -= 1
            if depth == 0:
                out.append('<q>' + html.escape(part[start:i]) + '</q>'); start = i + 1
    return ''.join(out) + html.escape(part[start:] if depth == 0 else '"' + part[start:])


inline = lambda s: ''.join(f'<span class="tok">{html.escape(p)}</span>' if TOK.fullmatch(p) else quoted(p) for p in TOK.split(s) if p)


def md(text, titles=()):
    h, in_list, in_table = [], False, False
    for s in map(str.rstrip, text.split('\n')):
        if s.startswith('|') and re.fullmatch(r'\|[\s\-|]+\|', s):
            continue
        if s.startswith('|'):
            cells = [c.strip() for c in s[1:-1].split('|')]
            if not in_table:
                h.append(f"<table{' class=wide' if len(cells) > 8 else ''}><thead><tr>" + ''.join(f'<th>{inline(c)}</th>' for c in cells) + '</tr></thead><tbody>'); in_table = True
            else:
                h.append('<tr>' + ''.join(f"<td{' class=nw' if NOWRAP.fullmatch(c) else ''}>{inline(c)}</td>" for c in cells) + '</tr>')
            continue
        if in_table:
            h.append('</tbody></table>'); in_table = False
        if s.startswith('- '):
            if not in_list:
                h.append('<ul>'); in_list = True
            h.append(f'<li>{inline(s[2:])}</li>'); continue
        if in_list:
            h.append('</ul>'); in_list = False
        if s.startswith('### '):
            h.append(f'<h3>{inline(s[4:])}</h3>')
        elif s.startswith('## '):
            h.append(f"<h2{' class=finding' if s[3:] in titles else ''}>{inline(s[3:])}</h2>")
        elif s.startswith('# '):
            h.append(f'<h1>{inline(s[2:])}</h1>')
        elif s.startswith('_') and s.endswith('_'):
            h.append(f'<p class="note">{inline(s[1:-1])}</p>')
        elif s:
            h.append(f'<p>{inline(s)}</p>')
    return '\n'.join(h + ['</ul>'] * in_list + ['</tbody></table>'] * in_table)


def page(B, out):
    J = lambda p: json.load(open(os.path.join(B, p), encoding='utf-8'))
    man, finds, gaps, seal = J('manifest.json'), J('data/findings.json'), J('data/gaps.json'), J('export_meta.json')['seal']
    if any(x.get('visibility') == 'admin' for f in ('findings', 'quotes', 'records_spine', 'spine') for x in J(f'data/{f}.json')):
        raise SystemExit(B + ' holds an admin item: this renderer makes one public edition only')
    C, asof = man['cover'], man['as_of']
    q = asof['drinking_water']
    word, months = dict(Q1=('first', 'October to December'), Q2=('second', 'January to March'), Q3=('third', 'April to June'), Q4=('fourth', 'July to September'))[q[4:]]
    qw = f"the {word} quarter of EPA's fiscal year {q[:4]}, {months} {int(q[:4]) - (q[4:] == 'Q1')}"
    names = sorted(x for x in os.listdir(os.path.join(B, 'report')) if x.endswith('.md'))
    rep = {x: open(os.path.join(B, 'report', x), encoding='utf-8').read() for x in names}
    title = rep[names[0]].split('\n')[0][2:]
    li = lambda xs: '<ul>' + ''.join(f'<li>{html.escape(x)}</li>' for x in xs) + '</ul>'
    US = man.get('form') == 'national_roll_up'
    named = ("" if US else ", and a water system's organization and administrative contact name are printed as EPA's file prints them. The contact's e-mail, phone, fax and street address were not cut from EPA's file")
    cover = ("<div class='cover'><p class='kicker'>Luminari export · readable view of a sealed bundle</p>"
             f"<div class='ctitle'>{html.escape(title)}</div><table class='covermeta'><tr><th>Scope</th><td>{html.escape(man['scope']['what'])}</td></tr>"
             f"<tr><th>Data as of</th><td>Discharge permits: {asof['permits']} (EPA's ICIS-NPDES file). Drinking water: {qw} (EPA's SDWIS file). Federal cases: {asof['federal_cases']} (EPA's ICIS case file). No figure combines two dates.</td></tr>"
             f"<tr><th>This view made</th><td>{made}</td></tr><tr><th>Edition</th><td>Public. Nothing is held back: every finding rests on more than one official record.</td></tr><tr><th>Seal</th><td class='mono'>{seal}</td></tr>"
             f"<tr><th>Status</th><td>Draft. Not a notice. Nothing has been sent.</td></tr></table><h2>What this is</h2><p class='synopsis'>{html.escape(C['what'])}</p><h2>In short</h2>{li(C['short'])}<h2>Who holds the duty</h2>{li(C['who'])}"
             "<p class='edition'><b>Listed as EPA's file names them.</b> Permits and water systems that EPA marks as tribal are listed like every other, by ID and name as EPA's file prints them. The duty shown beside them is the regulator's.</p>"
             f"<h2>What is missing</h2>{li(sorted(g['required_item'] for g in gaps))}"
             "<p class='note'>Agencies, companies, facilities and water systems are named as EPA's files name them" + named + ". Private people are not named: where a permit holder or a water system carries the name of a private person, or may, the words [name left out] stand in place of the name, and the permit or system number leads to EPA's own record. "
             "Anyone holding the bundle can recompute the seal above from its files.</p></div>")
    how = ("# How to read this, and how to check it\n\n"
           "- Each line ends with its citation: D = document, R = record, Q = quote, L = law cite, F = finding, G = gap. The first 12 characters of an ID are printed; the full ID is in the bundle's data files.\n"
           "- Continued and Expired are two of EPA's status words for a permit past its end date. They are counted side by side and never merged. Neither is said to mean that a permit is, or is not, still in force.\n"
           "- Whole years past counts full years from a permit's end date to the date of EPA's file.\n"
           "- Resolved, Archived, Addressed and Unaddressed are EPA's four status words for a drinking water violation, " + ("each quoted from EPA's own definition in the places' packets" if US else "each quoted from EPA's own definition where it is used") + ". Unaddressed does not say that nothing was done, only that EPA's drinking water file links no formal action to the violation.\n"
           "- A violation is one distinct pair of system ID and violation ID. EPA's file repeats a violation once for each action linked to it, so file rows are not violations.\n"
           "- EPA runs some water systems itself. Those it lists as serving a place, and those tied to the place only by a tribe code or an ID number, are shown apart and never added to the place's own.\n"
           "- A visit is an inspection EPA's permit file records, whatever its type, leaving out visits to industrial users. A survey is a complete sanitary survey in EPA's drinking water file. A blank means none is recorded in EPA's file, not that nobody went.\n"
           "- A penalty is counted once per action, however many permits the action names. Federal and state amounts are never added together.\n"
           + ("" if US else "- A population figure is EPA's estimate for one system. Where estimates are added up the page says so, and the sum is not a count of people.\n")
           + ("- Places are in alphabetical order, never by size. Every permit, system, violation and order is listed in the place's own packet.\n" if US else "- Lists are in permit number or system ID order, never by size.\n"))
    body = [cover, "<div class='synopsispage'>" + md(re.sub(r'\s*\[(?:Q|R|L|F|D|G|C):[^\]]+\]', '', rep[names[0]])) + '</div>', md(how)] + [md(rep[x], {f['title'] for f in finds}) for x in names[1:]]
    open(out, 'w', encoding='utf-8').write(f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><title>{html.escape(title)}</title><style>{CSS}</style></head><body>" + '\n'.join(body) + '</body></html>')
    foot = (f"<div style='font-size:7px;width:100%;text-align:center;color:#777;font-family:sans-serif'>Draft, not a notice. {html.escape(C['subject_place'])}: water permits ({asof['permits']}) and drinking water ({q}). "
            f"Seal {seal[:16]} · page <span class='pageNumber'></span> of <span class='totalPages'></span></div>")
    return [os.path.abspath(out), os.path.abspath(out)[:-5] + '.pdf', foot]


jobs = [page(args[i], args[i + 1]) for i in range(0, len(args), 2)]
if PDF:
    js = """const { chromium } = require('playwright');
(async () => { const jobs = JSON.parse(require('fs').readFileSync(0, 'utf8')); const b = await chromium.launch();
  for (const [hp, out, foot] of jobs) { const p = await b.newPage(); await p.setViewportSize({ width: 710, height: 960 }); await p.emulateMedia({ media: 'print' });
    await p.goto('file://' + hp, { timeout: 120000 }); const w = await p.evaluate(() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]);
    if (w[0] > w[1]) { console.error(hp + ': content is ' + w[0] + ' px wide on a ' + w[1] + ' px page, so the PDF would be shrunk'); process.exit(1); }
    await p.pdf({ path: out, format: 'Letter', printBackground: true, displayHeaderFooter: true, headerTemplate: '<div></div>', footerTemplate: foot, timeout: 300000,
                  margin: { top: '0.6in', bottom: '0.65in', left: '0.55in', right: '0.55in' } }); await p.close(); }
  await b.close(); })();"""
    subprocess.run(['node', '-e', js], input=json.dumps(jobs), text=True, check=True)
print(len(jobs), 'rendered')
