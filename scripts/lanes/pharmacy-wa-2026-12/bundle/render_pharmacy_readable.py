#!/usr/bin/env python3
"""Readable PDF of the sealed WA pharmacy-lane bundle, in the shape of the elder-care v24 packet
(Alexander, 2026-12-20 18:31 UTC: "All lanes should be like this").

Order: cover (what this is, in short, edition) -> the sealed synopsis without its codes -> how to read this ->
reports 01 to 04 (each finding on its own page) -> appendix of the inspectors' own words (nursing homes, then
hospitals) -> appendix of owner and control roles by official ID.

Edition rule (key WA_PHARMACY_BUNDLE_KEY v0.1, decided.visibility): public by default; a nursing-home inspector
passage read wholly or partly by OCR (records_spine visibility admin, reason ocr_only) is held from the public
edition and its count and reason are printed where it would be. The citation facts on the same row (CCN, home,
survey date, tag, CMS grade letter) come from the CMS citation file and print in both editions. Lines citing an
admin quote or admin finding would be held too; this bundle has none.

Usage: python3 -I render_pharmacy_readable.py <bundle_dir> <out.pdf> public|admin
Writes the PDF and an .html beside it. The bundle is not changed; its seal is printed on the cover and in every footer.
Needs node with the playwright package. Run it from a folder you trust (node resolves playwright from the working folder).
"""
import html, json, os, re, subprocess, sys

B, OUT, EDITION = sys.argv[1], sys.argv[2], sys.argv[3]
assert EDITION in ('public', 'admin'), EDITION
J = lambda p: json.load(open(os.path.join(B, p), encoding='utf-8'))
man, recs, docs, quotes, finds = J('manifest.json'), J('data/records.json'), J('data/documents.json'), J('data/quotes.json'), J('data/findings.json')
spine = J('data/records_spine.json')
seal = json.load(open(os.path.join(B, 'export_meta.json')))['seal']
ADMIN_Q = {q['quote_id'] for q in quotes if q.get('visibility') == 'admin'}
ADMIN_F = {f['finding_id'] for f in finds if f.get('visibility') == 'admin'}
ADMIN_R = {r['record_id']: r.get('visibility_reason') for r in spine if r.get('visibility') == 'admin'}
T = {t['id']: t['value'] for t in man['totals']}
TITLE = 'Washington pharmacy lane: what public records show'
ED = 'Public edition' if EDITION == 'public' else 'Admin and agency edition'
TOK = re.compile(r'(\[(?:Q|R|L|F|D|G|C):[^\]]+\])')
FINDING_TITLES = set()
HELD_LINES = 0
WORDS = 'Statement of Deficiency Text (as carried by the lane)'
HWORDS = 'Statement of Deficiency Text (QCOR)'


def f0(v):
    return f'{v:,}' if isinstance(v, int) else str(v)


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


def held_line(line):
    """Public edition: a line citing an admin quote or admin finding is held (this bundle has none)."""
    if EDITION != 'public':
        return False
    for k_, A in (('Q', ADMIN_Q), ('F', ADMIN_F)):
        for x in re.findall(r'\[' + k_ + r':([0-9a-f]+)\]', line):
            if any(a.startswith(x) for a in A):
                return True
    return False


def report(name, strip_codes=False):
    global HELD_LINES
    out = []
    for l in open(os.path.join(B, 'report', name), encoding='utf-8').read().split('\n'):
        if held_line(l):
            HELD_LINES += 1
            out.append('_One line is left out of this public edition here, because it rests on an item the bundle marks admin. It is kept in the admin and agency edition._')
            continue
        out.append(re.sub(r'\s*\[(?:Q|R|L|F|D|G|C):[^\]]+\]', '', l).rstrip() if strip_codes else l)
    return '\n'.join(out)


# finding titles in report 02 start a new page (v24: one finding per page)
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
th, td { border: 1px solid #c9d1da; padding: 2pt 3pt; vertical-align: top; text-align: left; }
th { background: #eef2f6; }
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
"""

# ---------- cover ----------
nh = [r for r in recs if r['stream'] == 'nh_drug_citation']
ho = [r for r in recs if r['stream'] == 'hospital_drug_citation']
own = [r for r in recs if r['stream'] == 'owner_role_official_id']
adm_words = [r for r in nh if r['record_id'] in ADMIN_R and r['fields'][WORDS]]
n_adm = len([r for r in nh if r['record_id'] in ADMIN_R])
rel = sorted({d['release'] for d in docs if not d['source_party'].startswith('Luminari')})
_src_rel = {
    'Medicare Part D prescribers': '2024 (CMS)', 'Open Payments general payments': 'program year 2024 (CMS)',
    'CMS owner files, six facility types': '2026-11-12', 'Nursing-home citations': 'CMS, November 2026, with the DSHS copies of the CMS-2567',
    'Hospital citations': 'CMS QCOR CMS-2567 statements', 'Medicaid State Drug Utilization Data': '2024 (CMS)',
    'WA PMP public use data': 'WA DOH, 2012Q1 to 2026Q2, file updated 2026-10-23', 'Federal rules': 'eCFR title 42, point in time 2026-12-07'}
data_as_of = '; '.join(f'{k}: {v}' for k, v in _src_rel.items())
what = (
    "This is a collection of public records about prescription drugs in Washington: who prescribes them, what drug and device "
    "companies pay the people who prescribe, which prescribers also own or run care facilities, what inspectors cited at nursing "
    "homes and hospitals under the federal drug rules, what Medicaid pays for, and what the state's pharmacies dispense. "
    "The federal government (CMS) publishes the prescriber, payment, ownership, inspection and Medicaid files; the Washington "
    "Department of Health publishes the dispensing file; FDA's drug directory supplies drug classes. This record lays those files "
    "side by side, joined only by official IDs (NPI for prescribers, CCN for facilities, NDC for drugs, the CMS PAC ID for owners). "
    "Every fact comes from a public file and points back to it. No score, rank or rating is given, and nothing here is an opinion. Where a fact needs "
    "information the public files don't hold, it is marked \u201ccandidate\u201d, and what is missing is said.")
short = [
    f"{f0(T['T01'])} Washington prescribers wrote Medicare Part D prescriptions in 2024; every one is named in the bundle's data with their own opioid and antipsychotic numbers beside the Washington median for their specialty (T01, T03).",
    f"{f0(T['T02'][1])} of them received ${float(T['T02'][2]):,.2f} from {f0(T['T02'][3])} drug and device companies in {f0(T['T02'][0])} general payment records (T02).",
    f"{f0(T['T04'][1])} prescribers hold {f0(T['T04'][0])} owner or control roles at {f0(T['T04'][2])} Medicare-enrolled facilities, matched by official ID, never by name (T04).",
    f"Inspectors cited {f0(T['T05'][0])} drug deficiencies at {f0(T['T05'][1])} nursing homes and {f0(T['T08'][0])} at {f0(T['T08'][1])} hospitals (T05, T08).",
    f"Washington Medicaid paid for {f0(T['T10'][0])} prescriptions in 2024, ${float(T['T10'][1]):,.2f} before rebates; pharmacies dispensed {f0(T['T11'][0])} controlled-substance prescriptions from {T['T11'][2]} to {T['T11'][3]} (T10, T11)."]
if EDITION == 'public':
    ed_note = (f"<p class='edition'><b>Public edition.</b> {n_adm} nursing-home inspector passages are left out, because each was read wholly or partly by OCR "
               "from a scanned page and can't be checked word for word against a text layer, so it rests on a single piece of evidence. Their places are marked with a count. "
               "The citation facts beside them (home, survey date, tag, CMS grade letter) come from the CMS citation file and print here. "
               "The passages are kept, labeled, in the admin and agency edition. Everything else in the record is the same in both editions.</p>")
else:
    ed_note = (f"<p class='edition'><b>Admin and agency edition.</b> This edition also prints the {n_adm} nursing-home inspector passages read wholly or partly by OCR, "
               "each labeled with how it was read. OCR text can't be checked word for word against a text layer; treat each as a lead to check against the scanned page it names. "
               "The public edition leaves them out and marks their places. Everything else in the record is the same in both editions.</p>")
import datetime as _dt
cover = ("<div class='cover'><p class='kicker'>Luminari export · readable view of a sealed bundle</p>"
         f"<div class='ctitle'>{html.escape(TITLE)}</div><p class='sub'>{ED}</p><table class='covermeta'>"
         "<tr><th>Scope</th><td>Washington prescribers (NPI), the facilities where they hold owner or control roles (CCN), nursing-home and hospital drug citations, "
         "Washington Medicaid drug spending and state controlled-substance dispensing</td></tr>"
         f"<tr><th>Data as of</th><td>{html.escape(data_as_of)}. Each source is listed in report 01 with its fingerprint.</td></tr>"
         f"<tr><th>This view made</th><td>{_dt.datetime.now(_dt.timezone.utc).date().isoformat()}</td></tr>"
         f"<tr><th>Edition</th><td>{ED}</td></tr><tr><th>Seal</th><td class='mono'>{seal}</td></tr>"
         "<tr><th>Status</th><td>Draft. Not a notice. Nothing has been sent.</td></tr></table>"
         f"<h2>What this is</h2><p class='synopsis'>{html.escape(what)}</p>"
         "<h2>In short</h2><ul>" + ''.join(f'<li>{html.escape(x)}</li>' for x in short) + "</ul>"
         "<p class='note'>Facts side by side, from public records; every list is in ID order. Prescribers, facilities, owners and officers "
         "are named as the government publishes them. Patients, residents, families, witnesses and people who reported are never named. The seal above names the exact sealed "
         "bundle this view was made from; anyone holding the bundle can recompute it from the bundle's own files.</p>" + ed_note + "</div>")

parts = [cover]
parts.append('<div class="synopsispage">' + md(report('00-synopsis.md', strip_codes=True)) +
             "<p class='note'>This synopsis prints without its codes; each line's source is in report 00 of the sealed bundle, and every number in it "
             "comes from the reports that follow.</p></div>")
how = ("# How to read this\n\n"
       "- Each line ends with its citation: D = document, R = record, Q = quote, L = law cite, F = finding, G = gap. The first 12 characters of an ID are printed; the full ID is in the bundle's data files.\n"
       "- \"found\" means the finding was computed from the files and checked. \"candidate\" means a piece is missing, and the line says which piece.\n"
       "- A prescriber's own numbers are printed beside the Washington median for the same specialty, as CMS's figures. A blank means CMS hid a count from 1 to 10, or there was none; it is never zero.\n"
       "- A payment record is what a company reported to CMS. It is not proof of influence. An owner or control role is what CMS records; it is not a finding about the person.\n"
       "- Grades (G to L, immediate jeopardy, no actual harm) are CMS's own. Words in an inspector passage are the inspector's, printed as carried.\n"
       f"- Every list is in ID order (NPI, CCN, NDC, quarter), never by size.\n")
parts.append(md(how))
for r in ('01-record.md', '02-findings.md', '03-gaps-and-conflicts.md', '04-findings-packet.md'):
    parts.append(md(report(r)))

# ---------- appendix: the inspectors' own words ----------
def label(f):
    st = f.get('Read Status', '')
    lab = {'text layer': 'read from the text layer', 'mixed (text layer + OCR)': 'read partly by OCR, not checkable word for word',
           'OCR (scanned pages)': 'read by OCR from scanned pages, not checkable word for word'}.get(st, st)
    if f.get('Begins Mid Citation') == 'yes':
        lab += '; begins partway into the citation'
    return lab

w = ["<h1>Appendix A. The inspectors' own words: nursing homes</h1>"]
nh_w = sorted((r for r in nh if r['fields'][WORDS]), key=lambda r: (r['fields']['CCN'], r['fields']['Survey Date'], r['fields']['Deficiency Tag'], r['record_id']))
nh_held_n = sum(1 for r in nh if not r['fields'][WORDS])
if EDITION == 'public':
    shown = [r for r in nh_w if r['record_id'] not in ADMIN_R]
    w.append(f"<p class='note'>{len(adm_words)} passages are left out of this public edition here: each was read wholly or partly by OCR from a scanned page "
             "(reason ocr_only), so it can't be checked word for word. They are kept, labeled, in the admin and agency edition. "
             f"{nh_held_n} citations have no passage held at all (see report 03).</p>")
else:
    shown = nh_w
    w.append(f"<p class='note'>{nh_held_n} citations have no passage held at all (see report 03).</p>")
w.append(f"<p class='note'>{len(shown)} passages, printed exactly as carried in the bundle's records, in CCN, survey date and tag order. "
         "Residents appear only as the report's own labels. Each block names its record and how it was read; the record names its source copy and pages.</p>")
for r in shown:
    f = r['fields']
    w.append(f"<div class='wh'>{html.escape(f['CCN'])} {html.escape(f['Facility Name'])}, {html.escape(f['City'])}, survey {html.escape(f['Survey Date'])}: "
             f"{html.escape(f['Deficiency Tag'])}, CMS grade letter {html.escape(f['CMS Scope Severity'])} <span class='label'>{html.escape(label(f))}</span> "
             f"<span class='tok'>[R:{r['record_id'][:12]}]</span></div><div class='words'>{html.escape(f[WORDS])}</div>")
parts.append('\n'.join(w))

ho_w = sorted((r for r in ho if r['fields'][HWORDS]), key=lambda r: (r['fields']['CCN'], r['fields']['Survey Date'], r['fields']['Deficiency Tag'], r['record_id']))
w = ["<h1>Appendix B. The inspectors' own words: hospitals</h1>",
     f"<p class='note'>{len(ho_w)} statements from CMS's hospital inspection file (QCOR), printed exactly as carried, in CCN, survey date and tag order. "
     f"{len(ho) - len(ho_w)} statement is held by the lane's name screen and prints nowhere (see report 03).</p>"]
for r in ho_w:
    f = r['fields']
    w.append(f"<div class='wh'>{html.escape(f['CCN'])} {html.escape(f['Facility Name'])}, {html.escape(f['City'])}, survey {html.escape(f['Survey Date'])} ({html.escape(f['Survey Type'])}): "
             f"{html.escape(f['Deficiency Tag'])} {html.escape(f['Deficiency Description'])}, {html.escape(f['Provision'])} <span class='tok'>[R:{r['record_id'][:12]}]</span></div>"
             f"<div class='words'>{html.escape(f[HWORDS])}</div>")
parts.append('\n'.join(w))

# ---------- appendix: owner and control roles ----------
own_s = sorted(own, key=lambda r: (r['fields']['prescriber_npi'], r['fields']['facility_ccn'], r['fields']['role_code'], r['record_id']))
w = ["<h1>Appendix C. Owner and control roles held by Washington prescribers</h1>",
     f"<p class='note'>{len(own_s)} roles held by {len({r['fields']['prescriber_npi'] for r in own_s})} prescribers at {len({r['fields']['facility_ccn'] for r in own_s})} facilities, "
     "in NPI order, printed as CMS lists them in its owner files (2026-11-12). Each is matched by official ID: the owner's PAC ID in the CMS owner file is the PECOS "
     "associate control ID of the prescriber's NPI. A name alone never makes a match. A role is what CMS records; it is not a finding about the person.</p>",
     '<table><tr><th>NPI</th><th>Prescriber (Part D)</th><th>Specialty</th><th>Owner file name</th><th>Role as CMS gives it</th><th>Since</th><th>%</th><th>Facility (CCN, state)</th><th>Record</th></tr>']
for r in own_s:
    f = r['fields']
    w.append(f"<tr><td>{html.escape(f['prescriber_npi'])}</td><td>{html.escape(f['prescriber_name'])}</td><td>{html.escape(f['prescriber_type'])}</td>"
             f"<td>{html.escape(f['owner_name_as_published'])}</td><td>{html.escape(f['role_text'])}</td><td>{html.escape(f['association_date'])}</td>"
             f"<td>{html.escape(f['percentage_ownership'])}</td><td>{html.escape(f['facility_name_as_published'])} ({html.escape(f['facility_ccn'])}, {html.escape(f['facility_enrollment_state'])})</td>"
             f"<td><span class='tok'>[R:{r['record_id'][:12]}]</span></td></tr>")
w.append('</table>')
parts.append('\n'.join(w))

doc = f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>{html.escape(TITLE)}</title><style>{css}</style></head><body>' + '\n'.join(parts) + '</body></html>'
hp = OUT[:-4] + '.html'
open(hp, 'w', encoding='utf-8').write(doc)
footer = (f'<div style="font-size:7px;width:100%;text-align:center;color:#777;font-family:sans-serif">Draft, not a notice. WA pharmacy lane, {ED.lower()}. '
          f'Seal {seal[:16]}… · page <span class="pageNumber"></span> of <span class="totalPages"></span></div>')
js = """const { chromium } = require('playwright');
(async () => { const [hp, out, footer] = process.argv.slice(1);
  const b = await chromium.launch(); const p = await b.newPage();
  await p.goto('file://' + hp);
  await p.pdf({ path: out, format: 'Letter', printBackground: true, displayHeaderFooter: true, headerTemplate: '<div></div>', footerTemplate: footer,
                margin: { top: '0.6in', bottom: '0.65in', left: '0.55in', right: '0.55in' } });
  await b.close(); })();"""
subprocess.run(['node', '-e', js, os.path.abspath(hp), os.path.abspath(OUT), footer], check=True)
print(OUT, 'held report lines:', HELD_LINES)
