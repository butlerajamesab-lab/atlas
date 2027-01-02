#!/usr/bin/env python3
"""Readable PDF of a sealed EPA water bundle, in the shape of the elder-care v24 packet
(Alexander, 2026-12-20 18:31 UTC: "All lanes should be like this").

Order: cover (what this is, the two as-of dates, in short, edition) -> the sealed synopsis without its codes ->
how to read this and how to check it -> reports 01 to 04, each finding starting on its own page.

Edition rule (the bundle's manifest, visibility_rule): public by default. In the public edition a line is left out
when it cites an item the bundle marks admin (an admin finding, quote or record), and the place is marked with how
many lines were left out. In version 1 nothing is admin, so the two editions print the same pages; the rule is kept
so that a later version that holds something does not need a new renderer.

Usage: python3 -I render_epa_water_readable.py <bundle_dir> <out.pdf> public|admin
Writes the PDF and an .html beside it. The bundle is not changed; its seal is printed on the cover and in every footer.
The only thing here that is not read from the bundle is the date this view was made. Needs node with the playwright package.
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
STATE, AS_OF, QUARTER = man['scope']['state'], man['as_of']['permits'], man['as_of']['drinking_water']
QW = f'fiscal {QUARTER[:4]} {dict(Q1="first", Q2="second", Q3="third", Q4="fourth")[QUARTER[4:]]} quarter'
MONTHS = man['quarter_months']
synopsis_md = open(os.path.join(B, 'report', '00-synopsis.md'), encoding='utf-8').read()
TITLE = synopsis_md.splitlines()[0][2:].strip()
ED = 'Public edition' if EDITION == 'public' else 'Admin edition'
KEYFILE = man['key']
TOK = re.compile(r'(\[(?:Q|R|L|F|D|G|C):[^\]]+\])')
FINDING_TITLES = set()
NOWRAP = re.compile(r'\(blank\)|\d{3}-\d{3}-\d{4}|[A-Z0-9]{7,12}|\d{4}-\d{2}-\d{2}|[\d,]+|[A-Z]{2}\d|yes|no')   # IDs, dates, counts and codes stay on one line in a table cell
HELD = {'lines': 0, 'places': 0}


def inline(s):
    out = []
    for part in TOK.split(s):
        if TOK.fullmatch(part or ''):
            out.append(f'<span class="tok">{html.escape(part)}</span>')
        else:
            out.append(quoted(part))
    return ''.join(out)


def quoted(part):
    """Quoted text becomes a <q> element. A quote mark opens after a space, a bracket or the start, and closes before a
    space, punctuation or the end, so a quotation that holds marks of its own (A "0" indicates ...) stays one quotation."""
    out, depth, start, i = [], 0, 0, 0
    for i, ch in enumerate(part):
        if ch != '"':
            continue
        opens = i == 0 or part[i - 1] in ' ('
        closes = i == len(part) - 1 or part[i + 1] in ' .,;:)'
        if opens and not (closes and depth):
            if depth == 0:
                out.append(html.escape(part[start:i])); start = i + 1
            depth += 1
        elif closes and depth:
            depth -= 1
            if depth == 0:
                out.append('<q>' + html.escape(part[start:i]) + '</q>'); start = i + 1
    tail = part[start:] if depth == 0 else '"' + part[start:]
    return ''.join(out) + html.escape(tail)


def md(text):
    h, in_list, in_table = [], False, False
    for line in text.splitlines():
        s = line.rstrip()
        if s.startswith('|') and re.fullmatch(r'\|[\s\-|]+\|', s):
            continue
        if s.startswith('|'):
            cells = [c.strip() for c in s.strip('|').split('|')]
            if not in_table:
                h.append(('<table class="wide"><tr>' if len(cells) > 9 else '<table class="contacts"><tr>' if 'E-mail' in cells else '<table><tr>') + ''.join(f'<th>{inline(c)}</th>' for c in cells) + '</tr>'); in_table = True
            else:
                h.append('<tr>' + ''.join(f'<td class="nw">{inline(c)}</td>' if NOWRAP.fullmatch(c) else f'<td>{inline(c)}</td>' for c in cells) + '</tr>')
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
    return (f"_{n} {'line is' if one else 'lines are'} left out of this public edition here, because {'it rests' if one else 'they rest'} on an item the bundle "
            f"marks admin (a single piece of evidence). {'It is' if one else 'They are'} kept in the admin edition._")


def report(name, strip_codes=False):
    """The report's text for this edition. Public: held lines are dropped and counted, and the place is marked."""
    lines = open(os.path.join(B, 'report', name), encoding='utf-8').read().split('\n')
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
            out += [sec[0], '', f"_This part is left out of the public edition ({len(cited)} lines), because it rests on an item the bundle marks admin (a single piece of evidence). It is kept in the admin edition._", '']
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
    if l.startswith('| ') and '[F:' in l and not l.startswith('| Finding') and l.count('|') == 7:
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
table { border-collapse: collapse; width: 100%; font-size: 7.4pt; margin: 4pt 0 8pt; }
th, td { border: 1px solid #c9d1da; padding: 2pt 3pt; vertical-align: top; text-align: left; }
td.nw { white-space: nowrap; } td .tok, table.wide th .tok { white-space: normal; overflow-wrap: anywhere; }
table.contacts { font-size: 6.6pt; } table.contacts th, table.contacts td { padding: 2pt; overflow-wrap: anywhere; } table.wide { font-size: 6.6pt; } table.wide th, table.wide td { padding: 2pt; } table.wide .tok { font-size: 6pt; }
th { background: #eef2f6; } tr { page-break-inside: avoid; } thead { display: table-header-group; }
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

P3, P4, P5, P7, D2, D4, D9 = T['P03'], T['P04'], T['P05'], T['P07'], T['D02'], T['D04'], T['D09']
D4A, U, A, UR = D4['health_based_on_active_systems_by_status'], T['D05'], T['D06'], D9['unaddressed_health_based_active']
SCOPE_WORDS = man['scope']['what']
what = (f"This is a collection of public records about water in {TITLE.split(':')[0]}, drawn from files the U.S. Environmental Protection Agency publishes. One is EPA's record of "
        "discharge permits: the permits that let a city sewage plant, a mill or a federal facility release treated water, each issued for at most five years. The other is "
        "EPA's record of public drinking water systems and the violations logged against them. The two files have different dates and are kept apart on every page. A third, EPA's file of federal enforcement cases, was read only for orders at the water systems named here. "
        "EPA's files are the national copy: the state's own permit and drinking water systems were not read, and the record says so wherever that matters. "
        "A continued permit remains in effect and enforceable; these rows are a record of how long the terms have stood, not breaches. "
        "It also shows when EPA's files record a visit, a formal enforcement action or a sanitary survey. A blank in EPA's file is not proof that nobody went: it means EPA's file records none. "
        "Every fact points back to its file. Nothing here is an opinion, and lists are in ID order, never by size.")
short = [
    f"{P3['continued']} of the {P3['in_force']} individual discharge permits in force are running past their end date ({P3['continued_share_pct']}%), {P5['by_issuer_code'][man['issuer_codes']['state']]} issued by the state and "
    f"{P5['by_issuer_code'][man['issuer_codes']['epa']]} by EPA (P03, P05).",
    f"{P4['five_years_or_more']} are five years or more past their end date and {P4['all']['over_10']} are ten years or more past it (P04).",
    f"The two earliest end dates, {T['P06'][0]['end_date']} and {T['P06'][1]['end_date']}, are on permits EPA itself issued (P06).",
    f"Under state oversight, {U['violations']} health-based drinking water violations at {U['systems']} active systems are marked Unaddressed and {A['violations']} at {A['systems']} systems are marked Addressed (D05, D06).",
    f"{D4A['Archived']:,} health-based violations at active systems are marked Archived (D04, D07).",
    f"Under EPA Region {man['epa_region']}'s own oversight, {UR['violations']} health-based violations at {UR['systems']} of {D9['active']} active systems are marked Unaddressed; "
    f"EPA's drinking water file links a formal enforcement action to {UR['with_formal_enforcement']} of them (D09).",
    f"EPA leaves the state blank for some systems it runs. {T['D12']['by_activity']['A']} more active ones are tied to the state another way, {T['D12']['tied_by_tribe_code']['active']} by EPA's tribe code and {T['D12']['tied_by_id_number_only']['active']} by ID number only; "
    f"{len(T['D12']['active_unaddressed'])} of those tied by tribe code each have a health-based violation marked Unaddressed. They are shown apart and never added to the {D9['systems']} (D12).",
    f"EPA's separate federal case file holds formal orders at {T['D11']['systems_with_an_order']} of the {T['D11']['systems_checked']} systems with an Unaddressed violation that EPA lists under the state, {T['D11']['state_primacy_systems_with_an_order']} under state oversight and "
    f"{T['D11']['region_10_systems_with_an_order']} under EPA's. Every one is dated before the violations listed began (D11).",
    f"EPA's file records a visit in the last year at {T['P11']['majors']['visited_in_last_year']} of the {T['P11']['majors']['permits']} major permits in force, and in the last two years at {T['P11']['majors']['visited_in_last_2_years']} (P11).",
    f"Since the end date printed on them, {T['P11']['continued']['visited_since_end_date']} of the {T['P11']['continued']['permits']} continued permits have a visit on record, {T['P12']['continued_with_an_action_since_end_date']} have a formal enforcement action, and {T['P12']['continued_with_neither']} have neither (P11, P12).",
    f"EPA's file records a complete sanitary survey in five years at {T['D13']['state_active']['CWS']['in_five_years']:,} of the {T['D13']['state_active']['CWS']['systems']:,} active community water systems under state oversight, and in three years at {T['D13']['state_active']['CWS']['in_three_years']:,} (D13)."]
tribal = ("<p class='edition'><b>Listed as EPA's file names them.</b> Permits and water systems that EPA marks as tribal are listed like every other, by ID and name as EPA's file prints them "
          "(Alexander, 2026-12-21: only the Recognition cards wait for a tribal council; the rest of the tribal material stays in public view). "
          "The duty shown beside them is the regulator's: EPA Region " + man['epa_region'] + " issues those permits and is the primacy agency for those water systems.</p>")
n_admin = len(ADMIN['F']) + len(ADMIN['R']) + len(ADMIN['Q'])
if EDITION == 'public':
    ed_note = ("<p class='edition'><b>Public edition.</b> " + ("Nothing is left out: every finding in this version rests on more than one official record, so the admin edition prints the same pages."
               if not n_admin else f"{len(ADMIN['F'])} findings and {len(ADMIN['R'])} records are left out, because each rests on a single piece of evidence. Their places are marked. They are kept in the admin edition.") + "</p>")
else:
    ed_note = ("<p class='edition'><b>Admin edition.</b> " + ("Nothing in this version rests on a single piece of evidence, so this edition prints the same pages as the public edition."
               if not n_admin else f"This edition also prints the {len(ADMIN['F'])} findings and {len(ADMIN['R'])} records that rest on a single piece of evidence. Treat each as a lead to check.") + "</p>")
gap_names = ''.join(f"<li>{html.escape(g['required_item'])}</li>" for g in sorted(gaps, key=lambda g: g['required_item']))
cover = ("<div class='cover'><p class='kicker'>Luminari export · readable view of a sealed bundle</p>"
         f"<div class='ctitle'>{html.escape(TITLE)}</div><p class='sub'>{ED}</p><table class='covermeta'>"
         f"<tr><th>Scope</th><td>{html.escape(SCOPE_WORDS)}</td></tr>"
         f"<tr><th>Data as of</th><td><b>Discharge permits: {AS_OF}</b> (the date of EPA's ICIS-NPDES file). <b>Drinking water: {QW}</b> (EPA's SDWIS file, {QUARTER}). EPA names its quarters by fiscal year, so that is {MONTHS}. "
         f"The two dates are different, and no figure combines them. <b>Federal cases: {man['as_of']['federal_cases']}</b> (EPA's ICIS case file), read only for orders at the water systems named. EPA's files are the national copy; the state's own systems were not read. "
         "Each source is listed in report 01 with its address and fingerprint.</td></tr>"
         f"<tr><th>This view made</th><td>{datetime.datetime.now(datetime.timezone.utc).date().isoformat()}</td></tr>"
         f"<tr><th>Edition</th><td>{ED}</td></tr><tr><th>Seal</th><td class='mono'>{seal}</td></tr>"
         "<tr><th>Status</th><td>Draft. Not a notice. Nothing has been sent.</td></tr></table>"
         f"<h2>What this is</h2><p class='synopsis'>{html.escape(what)}</p>"
         "<h2>In short</h2><ul>" + ''.join(f'<li>{html.escape(x)}</li>' for x in short) + "</ul>" + tribal + ed_note +
         "<h2>What is missing</h2><ul>" + gap_names + "</ul>"
         "<p class='note'>Agencies, permit holders and water systems are named as EPA's files name them, and a water system's organization and administrative contact name are "
         "printed as EPA's file prints them. The contact's e-mail, phone, fax and mailing address are in the last part of report 01. No person served by a water system is named. "
         "The seal above names the exact sealed bundle this view was made from; anyone holding the bundle can recompute it from the bundle's own files.</p></div>")

parts = [cover]
parts.append('<div class="synopsispage">' + md(report('00-synopsis.md', strip_codes=True)) +
             "<p class='note'>This synopsis prints without its codes; each line's source is in report 00 of the sealed bundle, and every number in it "
             "comes from the reports that follow.</p></div>")
how = ("# How to read this, and how to check it\n\n"
       "- Each line ends with its citation: D = document, R = record, Q = quote, L = law cite, F = finding, G = gap. The first 12 characters of an ID are printed; the full ID is in the bundle's data files.\n"
       f"- Two subjects, two dates. Permit figures are as of {AS_OF}. Drinking water figures are for {QW}, which is {MONTHS}. They are never added together.\n"
       "- \"In force\" means EPA's status is Effective or Administratively Continued. \"Continued\" means Administratively Continued: the permit is past the end date printed on it and stays in effect and enforceable while its renewal is pending.\n"
       "- \"Whole years past\" counts full years from the permit's end date to the date of EPA's file.\n"
       "- Resolved, Archived, Addressed and Unaddressed are EPA's four status words for a drinking water violation. Each is quoted from EPA's own definition where it is used. Unaddressed is EPA's status word: not Resolved or Archived, and not addressed by formal enforcement. It does not say that nothing was done, only that EPA's drinking water file links no formal action to these violations. EPA keeps its federal cases in a separate file; the formal orders it holds at the systems named here are listed beside them.\n"
       "- A violation is one distinct pair of system ID and violation ID. EPA's file repeats a violation once for each enforcement action linked to it, so file rows are not violations.\n"
       "- A water system is counted under the agency EPA names as its primacy agency. The mailing address in a system's row is never used to place it.\n"
       "- EPA leaves the state blank for some systems it runs directly. The ones tied to the state by EPA's tribe code, or only by the pattern of their ID number, have a finding of their own and each says which. They are never added to the systems EPA lists as serving the state.\n"
       "- A visit is any inspection row in EPA's permit file except visits to industrial users. A sanitary survey is a site visit EPA codes as a complete survey. 'None recorded' means EPA's file records none; it does not mean nobody went.\n"
       "- A penalty is counted once for each enforcement action. Federal and state amounts are printed apart and never added together.\n"
       "- A population figure is EPA's estimate for one system. Where estimates are added up, the page says so; the sum is not a count of people affected.\n"
       "- \"found\" means the finding was computed from the files and checked. Every finding here is a documented anomaly: records set side by side, with no rule claimed to be broken.\n"
       "- Lists are in permit number or system ID order, never by size.\n")
parts.append(md(how))
parts.append("<h2>To recount the answer key from the same public files</h2>"
             f"<pre>python3 -I epa_water_key_recount_v1.py {STATE} &lt;pinned_inputs_dir&gt;/{STATE} {AS_OF} out.json\n"
             f"python3 -I compare_key_to_recount_v1.py {KEYFILE} out.json &lt;pinned_inputs_dir&gt;\n"
             f"python3 -I grade_epa_water_key.py {KEYFILE} &lt;bundle_dir&gt; --inputs &lt;pinned_inputs_dir&gt; --public public.html --admin admin.html</pre>"
             "<p class='note'>The key and its recount are in the Atlas repository under docs/keys/epa-water/; the checker that compares this packet with the key is beside the builder under "
             "scripts/lanes/epa-water-2026-12/. The pinned input files are listed in report 01 with their sha256.</p>")
for r in ('01-record.md', '02-findings.md', '03-gaps-and-conflicts.md', '04-findings-packet.md'):
    parts.append(md(report(r)))

css += '\nh2,h3{break-after:avoid;page-break-after:avoid} h3+p,h3+p em{break-after:avoid;page-break-after:avoid} tr{break-inside:avoid}'
doc = f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>{html.escape(TITLE)}</title><style>{css}</style></head><body>' + '\n'.join(parts) + '</body></html>'
hp = OUT[:-4] + '.html'
open(hp, 'w', encoding='utf-8').write(doc)
footer = (f'<div style="font-size:7px;width:100%;text-align:center;color:#777;font-family:sans-serif">Draft, not a notice. {STATE} water permits ({AS_OF}) and drinking water ({QUARTER}), {ED.lower()}. '
          f'Seal {seal[:16]}… · page <span class="pageNumber"></span> of <span class="totalPages"></span></div>')
js = """const { chromium } = require('playwright');
(async () => { const [hp, out, footer] = process.argv.slice(1);
  const b = await chromium.launch(); const p = await b.newPage();
  await p.setViewportSize({ width: 710, height: 960 }); await p.emulateMedia({ media: 'print' }); await p.goto('file://' + hp);
  const over = await p.evaluate(() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]);
  if (over[0] > over[1]) { console.error('page content is ' + over[0] + ' px wide on a ' + over[1] + ' px page: the PDF would be shrunk'); process.exit(1); }
  await p.pdf({ path: out, format: 'Letter', printBackground: true, displayHeaderFooter: true, headerTemplate: '<div></div>', footerTemplate: footer,
                margin: { top: '0.6in', bottom: '0.65in', left: '0.55in', right: '0.55in' } });
  await b.close(); })();"""
subprocess.run(['node', '-e', js, os.path.abspath(hp), os.path.abspath(OUT), footer], check=True)
print(OUT, 'held lines:', HELD['lines'], 'in', HELD['places'], 'places')
