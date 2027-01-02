#!/usr/bin/env python3
"""Readable PDF of a sealed foster care lane bundle (the child welfare agency's own performance record), in the shape of
the elder-care v24 packet (Alexander, 2026-12-20 18:31 UTC: "All lanes should be like this").

Order: cover (what this is, in short, what is decided, edition, what is missing) -> the sealed synopsis without its codes ->
how to read this and how to check it -> reports 01 to 04, each finding on its own page.

Edition rule (the bundle's manifest, visibility_rule): public by default. In the public edition a line is left out when it
cites an item the bundle marks admin: an admin finding, an admin quote, or an admin record in data/records_spine.json.
The place is marked with how many lines were left out. Nothing else differs. This part holds nothing for the admin edition, so its two
editions carry the same lines; both are made because every packet of the lane has both.

The markdown reader, the edition rule and the page style are the ones the tribal health and ICWA lane's renderer uses
(scripts/lanes/tribal-icwa-2026-12/render_tribal_icwa_readable.py), as in the other two packets of this lane; the cover and the reading notes are this part's own.

Usage: python3 -I render_foster_care_agency_readable.py <bundle_dir> <out.pdf> public|admin
Writes the PDF and an .html beside it. The bundle is not changed; its seal is printed on the cover and in every footer.
Needs node with the playwright package.
"""
import datetime, html, json, os, re, subprocess, sys

B, OUT, EDITION = sys.argv[1], sys.argv[2], sys.argv[3]
assert EDITION in ('public', 'admin'), EDITION
J = lambda p: json.load(open(os.path.join(B, p), encoding='utf-8'))
man, quotes, finds, spine, gaps = J('manifest.json'), J('data/quotes.json'), J('data/findings.json'), J('data/records_spine.json'), J('data/gaps.json')
seal = json.load(open(os.path.join(B, 'export_meta.json')))['seal']
ADMIN = {'Q': {q['quote_id'] for q in quotes if q.get('visibility') == 'admin'},
         'F': {f['finding_id'] for f in finds if f.get('visibility') == 'admin'},
         'R': {r['record_id'] for r in spine if r.get('visibility') == 'admin'}}
T = {t['id']: t['value'] for t in man['totals']}
STATE = man['scope']['state']
TITLE = man['title']
ED = 'Public edition' if EDITION == 'public' else 'Admin edition'
KEYFILE = man['key']
TOK = re.compile(r'(\[(?:Q|R|L|F|D|G|C):[^\]]+\])')
LONG = re.compile(r'[^\s<>&;]{24,}')   # a web or e-mail address too long for a table cell gets places where a line may break; its text is unchanged
FINDING_TITLES = set()
HELD = {'lines': 0, 'places': 0}


def breakable(m):
    """Places where a long address or fingerprint may break across lines. The text itself is unchanged."""
    w = m.group(0)
    if re.search(r'[/@._-]', w):
        return re.sub(r'([/@._-])', r'\1<wbr>', w)
    return '<wbr>'.join(w[i:i + 16] for i in range(0, len(w), 16))


def inline(s):
    out = []
    for part in TOK.split(s):
        if TOK.fullmatch(part or ''):
            out.append(f'<span class="tok">{html.escape(part)}</span>')
        else:
            out.append(LONG.sub(breakable, re.sub(r'&quot;(.+?)&quot;', r'<q>\1</q>', html.escape(part))))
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


def is_held(line):
    if EDITION != 'public':
        return False
    for kind, ids in ADMIN.items():
        for x in re.findall(r'\[' + kind + r':([0-9a-f]+)\]', line):
            if any(a.startswith(x) for a in ids):
                return True
    return False


def note(n):
    one = n == 1
    return (f"_{n} {'line is' if one else 'lines are'} left out of this public edition here: {'it rests' if one else 'they rest'} on an item the bundle "
            f"marks admin (a single piece of evidence). {'It is' if one else 'They are'} kept in the admin edition._")


def report(name, strip_codes=False):
    """The report's text for this edition. Public: held lines are dropped and counted. Rows held inside a table are counted
    after the table, so the table stays whole. A section whose every cited line is held prints its heading and one note."""
    lines = open(os.path.join(B, 'report', name), encoding='utf-8').read().split('\n')
    # split into sections at '## ' headings
    sections, cur = [], []
    for l in lines:
        if l.startswith('## ') and cur:
            sections.append(cur); cur = []
        cur.append(l)
    sections.append(cur)
    out = []
    for sec in sections:
        cited = [l for l in sec if TOK.search(l)]
        if EDITION == 'public' and cited and all(is_held(l) for l in cited) and sec[0].startswith('## '):
            HELD['lines'] += len(cited); HELD['places'] += 1
            FINDING_TITLES.discard(sec[0][3:].strip())
            out += [sec[0], '', f"_This part is left out of the public edition ({len(cited)} lines): it rests on an item the bundle marks admin (a single piece of evidence). It is kept in the admin edition._", '']
            continue
        run = 0
        for l in sec:
            if is_held(l):
                run += 1
                continue
            if run and l.strip() and not l.startswith('|') and not l.startswith('- '):
                HELD['lines'] += run; HELD['places'] += 1
                out += ['', note(run), '']
                run = 0
            out.append(re.sub(r'\s*\[(?:Q|R|L|F|D|G|C):[^\]]+\]', '', l).rstrip() if strip_codes else l)
        if run:
            HELD['lines'] += run; HELD['places'] += 1
            out += ['', note(run), '']
    return '\n'.join(out)


for l in open(os.path.join(B, 'report', '02-findings.md'), encoding='utf-8'):
    if l.startswith('| ') and '[F:' in l and not l.startswith('| Finding'):
        FINDING_TITLES.add(l.split('|')[1].strip())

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
th, td { border: 1px solid #c9d1da; padding: 2pt 3pt; vertical-align: top; text-align: left; overflow-wrap: break-word; }
th { background: #eef2f6; }
tr { page-break-inside: avoid; }
.cover { page-break-after: always; padding-top: 4pt; }
.ctitle { font-size: 21pt; font-weight: 700; color: #2b4a6f; margin: 6pt 0; line-height: 1.2; }
.kicker { color: #5b6773; font-size: 10pt; letter-spacing: .5pt; text-transform: uppercase; margin: 0; }
.sub { font-size: 13pt; color: #9a6b1f; margin: 0 0 12pt; font-weight: 600; }
.covermeta th { width: 22%; background: #f6f8fa; }
.covermeta td, .covermeta th { font-size: 9.4pt; padding: 3pt 6pt; }
.mono { font-family: monospace; font-size: 9pt; word-break: break-all; }
.cover h2 { margin: 8pt 0 3pt; }
.synopsis { font-size: 10.3pt; line-height: 1.45; margin: 0 0 4pt; }
.edition { border: 1px solid #9a6b1f; background: #fbf8f2; padding: 6pt 8pt; font-size: 8.6pt; margin: 5pt 0; }
.synopsispage { page-break-after: always; }
.synopsispage h1 { page-break-before: avoid; }
.synopsispage li { font-size: 9.6pt; line-height: 1.4; }
pre { font-size: 7.8pt; background: #f6f8fa; border: 1px solid #c9d1da; padding: 4pt 6pt; white-space: pre-wrap; }
"""

PIN = man['pinned_inputs']
FNO = {man['finding_ids'][k]: i for i, k in enumerate(man['finding_order'])}   # the bundle's finding id -> its place; finding 12 stands directly after finding 1
pub_f = sorted((f for f in finds if f.get('visibility') != 'admin'), key=lambda f: FNO[f['finding_id']])
assert not any(ADMIN.values()), 'this part holds nothing for the admin edition; the cover and the edition notes below say so'
what = ("This is a record, in plain words, of what Washington's Department of Children, Youth, and Families publishes about its own work: first contact after a report, "
        "monthly visits, moves between placements, calls and accepted intakes, and how many children are in out-of-home care. Beside it stand the statute, the rule and the department's own policies, in their own words. "
        "Every count is made from a file saved on "
        f"{man['scope']['sources_pinned_on']} and can be made again from it. No score, rank or rating is given, no cause is stated, and nothing here is an opinion or legal advice.")
first = ("<p class='edition'><b>Third part of the foster care lane.</b> This packet covers the agency's own record in Washington. "
         "Not in it: " + '; '.join(html.escape(x) for x in man['scope']['not_in_this_part']) + ". " + html.escape(man['decided']) + "</p>")
ed_note = (f"<p class='edition'><b>{ED}.</b> Nothing in this part rests on a single piece of evidence or on a match by name, so nothing is held for the admin edition. "
           "The public and the admin edition carry the same lines.</p>")
eye = (f"<p class='edition'><b>Read by eye.</b> Some words here come from two pictures of the department's dashboards, saved on {html.escape(man['scope']['sources_pinned_on'])}. "
       "They were read by eye, by two readers separately, and no script counted them. Each line that uses them says they are the dashboard's words. "
       "The data file itself does not define its measures.</p>")
two = ("<p class='edition'><b>Two first contact rates.</b> For fiscal years 2023 to 2025 the department has published two different first contact rates for the same years: one in its data file and one in its yearly reports to the Legislature. "
       "Wherever this packet prints one for a year, the other stands with it. Nothing read says why both are published, and neither is called the right one. See finding 12.</p>")
GID = {v: k for k, v in man['gap_ids'].items()}   # the bundle's gap id -> the key's G number
gap_names = ''.join(f"<li>{html.escape(g['required_item'])}</li>" for g in sorted(gaps, key=lambda g: GID[g['gap_id']]))
short = ''.join(f"<li>{html.escape(f['title'])} <span class='tok'>({html.escape(f['status'])})</span></li>" for f in pub_f)
cover = ("<div class='cover'><p class='kicker'>Luminari export · readable view of a sealed bundle</p>"
         f"<div class='ctitle'>{html.escape(TITLE)}</div><p class='sub'>{ED}</p><table class='covermeta'>"
         f"<tr><th>Scope</th><td>{html.escape(man['scope']['state'])}: {html.escape(man['scope']['part'])}, the third part of the {html.escape(man['scope']['lane'])} lane</td></tr>"
         f"<tr><th>Sources</th><td>{PIN['files']} official files saved on {html.escape(man['scope']['sources_pinned_on'])} ({PIN['bytes']:,} bytes) and {PIN['dashboard_pictures']} dashboard pictures saved the same day, and {PIN['reports']} of the department's reports saved on {html.escape(PIN['reports_read_on'])} UTC ({PIN['reports_bytes']:,} bytes), read for first contact only. "
         "Each is listed in report 01 with its address, size and sha256.</td></tr>"
         f"<tr><th>The main file</th><td>The department's performance file says its rows were last updated on {html.escape(PIN['rows_last_updated'])}.</td></tr>"
         f"<tr><th>Answer key</th><td>{html.escape(KEYFILE)}, written and counted a second time before this packet was built</td></tr>"
         f"<tr><th>Bundle</th><td>{html.escape(man['bundle'])}, builder {html.escape(man['builder']['builder_version'])}</td></tr>"
         f"<tr><th>Seal</th><td class='mono'>{seal}</td></tr>"
         f"<tr><th>Made</th><td>{datetime.date.today().isoformat()} · draft, not a notice · nothing here has been sent anywhere</td></tr></table>"
         f"<h2>What this is</h2><p class='synopsis'>{html.escape(what)}</p>"
         f"<h2>The {len(pub_f)} findings in this edition</h2><ul>{short}</ul>" + two + first + eye + ed_note +
         "<h2>What is missing</h2><ul>" + gap_names + "</ul>"
         "<p class='note'>No child, parent, foster parent, relative caregiver, family member, reporter or caseworker is named. Only statewide rows are printed, with the file's own race and ethnicity labels for two measures. "
         "No single region is shown and no number below 10 is shown. Nothing is tied to a case, a family, a home, a facility or an agency. The seal above names the exact sealed bundle this "
         "view was made from; anyone holding the bundle can recompute it from the bundle's own files.</p></div>")

parts = [cover]
parts.append('<div class="synopsispage">' + md(report('00-synopsis.md', strip_codes=True)) +
             "<p class='note'>This synopsis prints without its codes; each line's source is in report 00 of the sealed bundle, and every number in it "
             "comes from the reports that follow.</p></div>")
how = ("# How to read this, and how to check it\n\n"
       "- Each line ends with its citation: D = document, R = record, Q = quote, F = finding, G = gap. The first 12 characters of an ID are printed; the full ID is in the bundle's data files.\n"
       "- A sentence of law, rule or policy in quotation marks is copied from the saved page. Where this record says in its own words what a section does, the quoted sentence is beside it.\n"
       "- A policy is the department's own instruction to its staff. It is not law, and it is printed under its own heading.\n"
       "- \"found\" means the finding was computed from the files and checked.\n"
       "- Every rate is printed as the file prints it. None is worked out again.\n"
       "- For fiscal years 2021 to 2025 the yearly report's first contact rate stands beside the data file's. From fiscal year 2023 on the two are far apart, and the yearly reports stopped counting extensions and attempted contacts as compliant as of 12/2022.\n"
       "- The file does not define its labels. Where a label could be read as more than it says, the line says what the file does not say.\n"
       "- The years stand side by side. No direction is named and no reason is given for any difference.\n"
       "- Where one year has several rows, they are not added or averaged. The lowest and the highest are shown.\n"
       "- Words from the department's dashboards were read by eye from a picture and are marked that way. They are not a machine count.\n"
       "- A state target on a dashboard, a federal percentage in a statute and a rule's time frame are three different things, and none is treated as another.\n"
       "- Lists are in alphabetical, year or printed order, never by size.\n")
parts.append(md(how) +
             "<h2>How to check it</h2>"
             "<pre>python3 -I foster_care_agency_key_recount_v1.py &lt;pinned_inputs_dir&gt; out_v1.json\n"
             "python3 -I foster_care_agency_key_recount_v2_additions.py &lt;pinned_inputs_dir&gt; &lt;dashboard_read_dir&gt; out_v1.json out_v2.json\n"
             "python3 -I foster_care_agency_key_recount_v3_additions.py &lt;pinned_inputs_dir&gt; &lt;first_contact_reports_dir&gt; out_v2.json out_v3.json\n"
             f"python3 -I compare_agency_key_to_recount_v1.py {KEYFILE} out_v3.json\n"
             f"python3 -I build_foster_care_agency_bundle.py WA &lt;pinned_inputs_dir&gt; &lt;dashboard_read_dir&gt; &lt;first_contact_reports_dir&gt; &lt;export-format tools dir&gt; &lt;bundle_dir&gt; {KEYFILE}\n"
             f"python3 -I grade_foster_care_agency_key.py {KEYFILE} &lt;bundle_dir&gt; --inputs &lt;pinned_inputs_dir&gt; --pictures &lt;dashboard_read_dir&gt; --reports &lt;first_contact_reports_dir&gt; --public public.html --admin admin.html</pre>"
             "<p class='note'>The key and its second counts are in the Atlas repository under docs/keys/foster-care/; the builder and the grader are under "
             "scripts/lanes/foster-care-agency-2026-12/. The pinned input files are listed in report 01 and in pinned_inputs_agency_sha256.txt in the key folder, "
             "and are kept with the project's pinned inputs. A second build from the same files gives the same seal.</p>")
for r in ('01-record.md', '02-findings.md', '03-gaps-and-conflicts.md', '04-findings-packet.md'):
    parts.append(md(report(r)))

doc = f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>{html.escape(TITLE)}</title><style>{css}</style></head><body>' + '\n'.join(parts) + '</body></html>'
hp = OUT[:-4] + '.html'
open(hp, 'w', encoding='utf-8').write(doc)
footer = (f'<div style="font-size:7px;width:100%;text-align:center;color:#777;font-family:sans-serif">Draft, not a notice. {STATE} child welfare agency performance record, {ED.lower()}. '
          f'Seal {seal[:16]}… · page <span class="pageNumber"></span> of <span class="totalPages"></span></div>')
PDF_SCALE = '0.8'   # the wide tables fit and stay readable at 80%
js = """const { chromium } = require('playwright');
(async () => { const [hp, out, footer, scale] = process.argv.slice(1); const PDF_SCALE = Number(scale);
  const b = await chromium.launch(); const p = await b.newPage();
  await p.goto('file://' + hp);
  await p.pdf({ path: out, format: 'Letter', printBackground: true, scale: PDF_SCALE, displayHeaderFooter: true, headerTemplate: '<div></div>', footerTemplate: footer,
                margin: { top: '0.6in', bottom: '0.65in', left: '0.55in', right: '0.55in' } });
  await b.close(); })();"""
subprocess.run(['node', '-e', js, os.path.abspath(hp), os.path.abspath(OUT), footer, PDF_SCALE], check=True)
print(OUT, 'held lines:', HELD['lines'], 'in', HELD['places'], 'places')
