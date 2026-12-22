#!/usr/bin/env python3
"""Readable PDFs of one sealed state pharmacy bundle, in the shape of the WA pharmacy v2 view (itself the elder-care v24
shape: Alexander, 2026-12-20 18:31 UTC, "All lanes should be like this"). Under his every-state rule (WA is the proof
set) every state gets the same view WA gets.

What it writes, for one bundle and one edition:
  <ST>-pharmacy-lane-readable-DRAFT-<v>-<edition>.pdf
      cover (what this is, in short, edition) -> the sealed synopsis without its codes -> how to read this ->
      reports 01 to 04 (each finding on its own page) -> Appendix C, owner and control roles by official ID ->
      Appendix D, DEA ARCOS grams by 3-digit ZIP -> Appendix E (0.2.0), the roles at this state's facilities held by
      prescribers whose Part D record is under another state, in facility ID order, the two states side by side.
      Appendix E prints only for a bundle built from the prescriber spine release; an earlier bundle gets none.
  <ST>-pharmacy-lane-inspectors-words-DRAFT-<v>-<edition>-part<k>-of-<n>.pdf
      every inspector statement the bundle carries, printed exactly as carried: Appendix A, CMS's own statement text
      for each nursing-home drug citation; Appendix A2 (WA only), the DSHS copies of the reports the lane read;
      Appendix B, the hospital statements (QCOR). In CCN, survey date and tag order, split into parts of about
      --words-budget characters of statement text, each part with its own short cover. WA v2 printed every word in
      one PDF; California alone carries about 60 MB of statement text, so the words go in companion volumes, all of them.
  render-result-<edition>.json   page counts and sha256 of every PDF written.

Edition rule (key US_PHARMACY_STATE_BUNDLES_KEY v0.2 carries WA v2's): public by default; a nursing-home passage the
lane read wholly or partly by OCR (records_spine visibility admin, reason ocr_only, WA DSHS copies only) is held from
the public edition and its count and reason print where it would be. CMS's own statement text is published by CMS and
prints in every edition. A statement held by the lane's name screen prints in no edition. A bundle with no admin
item has one edition, public; asking for its admin edition is refused.
0.2.0 also reads the bundle's own explorer index (data/slim_index.json, when the bundle has one): a finding the index
marks admin (reason single_record: it rests on one record) is held from the public edition like any admin finding,
its lines replaced by the usual note. The official record it rests on still prints in both editions. Of the 53
state bundles of 2026-12-22 this applies to one finding, in Hawaii.

Usage: python3 -I render_us_pharmacy_readable.py <bundle_dir> <out_dir> public|admin [words_budget_chars]
The bundle is not changed; its seal prints on every cover and in every footer. Needs node with the playwright package.
"""
import datetime as _dt
import hashlib, html, json, os, re, subprocess, sys

RENDERER_VERSION = '0.2.0'
B, OUTD, EDITION = sys.argv[1], sys.argv[2], sys.argv[3]
BUDGET = int(sys.argv[4]) if len(sys.argv) > 4 else 6_000_000
assert EDITION in ('public', 'admin'), EDITION
os.makedirs(OUTD, exist_ok=True)
J = lambda p: json.load(open(os.path.join(B, p), encoding='utf-8'))
man, recs, quotes, finds, spine = J('manifest.json'), J('data/records.json'), J('data/quotes.json'), J('data/findings.json'), J('data/records_spine.json')
seal = J('export_meta.json')['seal']
ST = man['scope']['state']
NAME = man['bundle']
V = NAME.rsplit('-', 1)[1]
WA = ST == 'WA'
STATE_NAMES = {'AK': 'Alaska', 'AL': 'Alabama', 'AR': 'Arkansas', 'AZ': 'Arizona', 'CA': 'California', 'CO': 'Colorado', 'CT': 'Connecticut',
               'DC': 'the District of Columbia', 'DE': 'Delaware', 'FL': 'Florida', 'GA': 'Georgia', 'GU': 'Guam', 'HI': 'Hawaii', 'IA': 'Iowa',
               'ID': 'Idaho', 'IL': 'Illinois', 'IN': 'Indiana', 'KS': 'Kansas', 'KY': 'Kentucky', 'LA': 'Louisiana', 'MA': 'Massachusetts',
               'MD': 'Maryland', 'ME': 'Maine', 'MI': 'Michigan', 'MN': 'Minnesota', 'MO': 'Missouri', 'MS': 'Mississippi', 'MT': 'Montana',
               'NC': 'North Carolina', 'ND': 'North Dakota', 'NE': 'Nebraska', 'NH': 'New Hampshire', 'NJ': 'New Jersey', 'NM': 'New Mexico',
               'NV': 'Nevada', 'NY': 'New York', 'OH': 'Ohio', 'OK': 'Oklahoma', 'OR': 'Oregon', 'PA': 'Pennsylvania', 'PR': 'Puerto Rico',
               'RI': 'Rhode Island', 'SC': 'South Carolina', 'SD': 'South Dakota', 'TN': 'Tennessee', 'TX': 'Texas', 'UT': 'Utah', 'VA': 'Virginia',
               'VT': 'Vermont', 'WA': 'Washington', 'WI': 'Wisconsin', 'WV': 'West Virginia', 'WY': 'Wyoming'}
NM = STATE_NAMES[ST]
ADJ = NM[4:] if NM.startswith('the ') else NM
ADMIN_Q = {q['quote_id'] for q in quotes if q.get('visibility') == 'admin'}
ADMIN_F = {f['finding_id'] for f in finds if f.get('visibility') == 'admin'}
SINGLE_F = set()
if os.path.exists(os.path.join(B, 'data', 'slim_index.json')):
    SINGLE_F = {f['finding_id'] for f in J('data/slim_index.json').get('findings', []) if f.get('visibility') == 'admin'} - ADMIN_F
    ADMIN_F |= SINGLE_F
ADMIN_R = {r['record_id']: r.get('visibility_reason') for r in spine if r.get('visibility') == 'admin'}
if EDITION == 'admin' and not (ADMIN_Q or ADMIN_F or ADMIN_R):
    sys.exit(f'{NAME} has no admin item, so it has one edition (public); no admin edition is made')
T = {t['id']: t['value'] for t in man['totals']}
TITLE = f'{ADJ} pharmacy lane: what public records show'
ED = 'Public edition' if EDITION == 'public' else 'Admin and agency edition'
TOK = re.compile(r'(\[(?:Q|R|L|F|D|G|C):[^\]]+\])')
FINDING_TITLES = set()
HELD_LINES = 0
CWORDS = 'Statement of Deficiency Text (CMS Full Statement of Deficiencies)'
DWORDS = 'Statement of Deficiency Text (as carried by the lane)'
HWORDS = 'Statement of Deficiency Text (QCOR)'
stream = lambda s: [r for r in recs if r['stream'] == s]
nh_c, nh_d, ho, own = stream('nh_cms_drug_citation'), stream('nh_drug_citation'), stream('hospital_drug_citation'), stream('owner_role_official_id')
zips = stream('dea_arcos_zip3_grams')
assert nh_d == [] or WA, 'only WA carries the DSHS copies'


def f0(v):
    return f'{v:,}' if isinstance(v, int) else str(v)


def pl(v, one, many):
    return f'{f0(v)} {one if v == 1 else many}'


def money(v):
    return f'${float(v):,.2f}'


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
    """Public edition: a line citing an admin quote or admin finding is held."""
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

# ---------- shared facts ----------
order = lambda r: (r['fields']['CCN'], r['fields']['Survey Date'], r['fields']['Deficiency Tag'], r['record_id'])
c_pub = sorted((r for r in nh_c if r['fields'][CWORDS]), key=order)
c_held = [r for r in nh_c if not r['fields'][CWORDS]]
c_trunc = sum(1 for r in c_pub if r['fields']['CMS Statement Carries CMS Truncated Mark'] == 'yes')
d_with = sorted((r for r in nh_d if r['fields'][DWORDS]), key=order)
d_none = sum(1 for r in nh_d if not r['fields'][DWORDS])
d_adm = [r for r in d_with if r['record_id'] in ADMIN_R]
h_pub = sorted((r for r in ho if r['fields'][HWORDS]), key=order)
h_held = len(ho) - len(h_pub)
made = _dt.datetime.now(_dt.timezone.utc).date().isoformat()
fname_front = f'{ST}-pharmacy-lane-readable-DRAFT-{V}-{EDITION}.pdf'
words_stem = f'{ST}-pharmacy-lane-inspectors-words-DRAFT-{V}-{EDITION}'


def covermeta(extra_rows=''):
    return ("<table class='covermeta'>"
            f"<tr><th>Scope</th><td>{html.escape(ADJ)} prescribers (NPI), the facilities where they hold owner or control roles (CCN), nursing-home and hospital drug "
            f"citations, {html.escape(ADJ)} Medicaid drug spending, DEA ARCOS grams of controlled drugs sold to registrants"
            + (", and state controlled-substance dispensing" if WA else '') + "</td></tr>"
            "<tr><th>Data as of</th><td>Medicare Part D 2024 and Open Payments program year 2024 (CMS); CMS owner files 2026-11-12; nursing-home citations and "
            "CMS's statement text, November 2026" + (" (with the DSHS copies of the CMS-2567)" if WA else '') + "; hospital statements, CMS QCOR; Medicaid State Drug "
            "Utilization Data 2024; DEA ARCOS 2024 and 2025" + ("; WA DOH PMP, 2012Q1 to 2026Q2" if WA else '') + "; eCFR title 42, point in time 2026-12-07. "
            "Each source is listed in report 01 with its fingerprint.</td></tr>"
            f"<tr><th>This view made</th><td>{made}</td></tr><tr><th>Edition</th><td>{ED}</td></tr>"
            f"<tr><th>Inspectors' words</th><td>printed in full in {pl(NW, 'companion volume', 'companion volumes')}, listed under How to read this</td></tr>{extra_rows}"
            f"<tr><th>Seal</th><td class='mono'>{seal}</td></tr>"
            "<tr><th>Status</th><td>Draft. Not a notice. Nothing has been sent.</td></tr></table>")


if WA:
    if EDITION == 'public':
        ed_note = (f"<p class='edition'><b>Public edition.</b> {len(d_adm)} passages from the DSHS copies of the reports are left out, because each was read wholly or partly "
                   "by OCR from a scanned page and can't be checked word for word against a text layer, so it rests on a single piece of evidence. Their places are marked "
                   "with a count. CMS's own statement text for the same citations prints in full, in the companion volumes. The passages are kept, labeled, in the "
                   "admin and agency edition. Everything else in the record is the same in both editions.</p>")
    else:
        ed_note = (f"<p class='edition'><b>Admin and agency edition.</b> This edition also prints the {len(d_adm)} passages from the DSHS copies read wholly or partly by "
                   "OCR, each labeled with how it was read. OCR text can't be checked word for word against a text layer; treat each as a lead to check against the "
                   "scanned page it names, or against CMS's own statement text, which prints in both editions. Everything else in the record is the same in both editions.</p>")
elif SINGLE_F:
    n_ = pl(len(SINGLE_F), 'finding rests', 'findings rest')
    ed_note = ((f"<p class='edition'><b>Public edition.</b> {n_} on a single record, so the lines that state it are left out here and their places are marked. The record "
                "itself is CMS's own and prints in both editions, with CMS's statement text in the companion volumes. The lines are kept in the admin and agency edition. "
                "Everything else is the same in both editions.</p>") if EDITION == 'public' else
               (f"<p class='edition'><b>Admin and agency edition.</b> This edition also prints the lines for {pl(len(SINGLE_F), 'finding that rests', 'findings that rest')} on a single "
                "record. One record is one piece of evidence: treat the finding as a lead to check against the record it names. Everything else is the same in both editions.</p>"))
else:
    ed_note = ("<p class='edition'><b>One edition.</b> Every item in this bundle prints here: CMS publishes the statement text itself, and no item rests on a single "
               "piece of evidence. " + (f"{pl(len(c_held) + h_held, 'statement is', 'statements are')} held by the lane's name screen and print in no edition; "
                                       "report 03 says why." if (c_held or h_held) else "No statement is held by the lane's name screen.") + "</p>")

# ---------- words volumes (built first, so the front cover can name them) ----------
BR = re.compile(r'<br\s*/?>', re.I)


def words(t):
    """CMS's statement text marks its line breaks with <BR/>; this view prints each as a line break. The record keeps CMS's text exactly."""
    return html.escape(BR.sub('\n', t))


def label_dshs(f):
    st = f.get('Read Status', '')
    lab = {'text layer': 'read from the text layer', 'mixed (text layer + OCR)': 'read partly by OCR, not checkable word for word',
           'OCR (scanned pages)': 'read by OCR from scanned pages, not checkable word for word'}.get(st, st)
    if f.get('Begins Mid Citation') == 'yes':
        lab += '; begins partway into the citation'
    return lab


sections = []  # (key, title, intro_html, [(ccn, block_html, chars)])
blocks = []
for r in c_pub:
    f = r['fields']
    lab = "CMS's own text" + ("; ends with CMS's own [TRUNCATED] mark" if f['CMS Statement Carries CMS Truncated Mark'] == 'yes' else '')
    blocks.append((f['CCN'], f"<div class='wh'>{html.escape(f['CCN'])} {html.escape(f['Facility Name'])}, {html.escape(f['City'])}, survey {html.escape(f['Survey Date'])}: "
                   f"{html.escape(f['Deficiency Tag'])}, CMS grade letter {html.escape(f['CMS Scope Severity'])} <span class='label'>{html.escape(lab)}</span> "
                   f"<span class='tok'>[R:{r['record_id'][:12]}]</span></div><div class='words'>{words(f[CWORDS])}</div>", len(f[CWORDS])))
sections.append(('A', "Appendix A. The inspectors' own words: nursing homes (CMS's statement text)",
                 f"<p class='note'>{pl(len(c_pub), 'statement', 'statements')} from CMS's Full Statement of Deficiencies file (November 2026), one for each nursing-home "
                 "drug citation, printed exactly as CMS publishes it (CMS's &lt;BR/&gt; line marks print as line breaks), in CCN, survey date and tag order. Residents appear only as the report's own labels. "
                 + (f"{pl(c_trunc, 'statement ends', 'statements end')} with CMS's own [TRUNCATED] mark; CMS cut it, not the lane. " if c_trunc else '')
                 + (f"{pl(len(c_held), 'statement is', 'statements are')} held by the lane's name screen and print nowhere (see report 03)." if c_held else '')
                 + "</p>", blocks))
if WA:
    shown = d_with if EDITION == 'admin' else [r for r in d_with if r['record_id'] not in ADMIN_R]
    blocks = []
    for r in shown:
        f = r['fields']
        blocks.append((f['CCN'], f"<div class='wh'>{html.escape(f['CCN'])} {html.escape(f['Facility Name'])}, {html.escape(f['City'])}, survey {html.escape(f['Survey Date'])}: "
                       f"{html.escape(f['Deficiency Tag'])}, CMS grade letter {html.escape(f['CMS Scope Severity'])} <span class='label'>{html.escape(label_dshs(f))}</span> "
                       f"<span class='tok'>[R:{r['record_id'][:12]}]</span></div><div class='words'>{html.escape(f[DWORDS])}</div>", len(f[DWORDS])))
    held_note = (f"{len(d_adm)} passages are left out of this public edition here: each was read wholly or partly by OCR from a scanned page (reason ocr_only), so it "
                 "can't be checked word for word. They are kept, labeled, in the admin and agency edition. " if EDITION == 'public' else '')
    sections.append(('A2', "Appendix A2. The inspectors' own words: nursing homes (the DSHS copies the lane read)",
                     f"<p class='note'>{held_note}{d_none} citations have no DSHS passage held at all; CMS's own text for every one of them is in Appendix A. "
                     f"{pl(len(shown), 'passage', 'passages')}, printed exactly as carried in the bundle's records, in CCN, survey date and tag order. Each block names "
                     "its record and how it was read; the record names its source copy and pages.</p>", blocks))
blocks = []
for r in h_pub:
    f = r['fields']
    blocks.append((f['CCN'], f"<div class='wh'>{html.escape(f['CCN'])} {html.escape(f['Facility Name'])}, {html.escape(f['City'])}, survey {html.escape(f['Survey Date'])} "
                   f"({html.escape(f['Survey Type'])}): {html.escape(f['Deficiency Tag'])} {html.escape(f['Deficiency Description'])}, {html.escape(f['Provision'])} "
                   f"<span class='tok'>[R:{r['record_id'][:12]}]</span></div><div class='words'>{words(f[HWORDS])}</div>", len(f[HWORDS])))
sections.append(('B', "Appendix B. The inspectors' own words: hospitals (QCOR)",
                 f"<p class='note'>{pl(len(h_pub), 'statement', 'statements')} from CMS's hospital inspection file (QCOR), printed exactly as carried, in CCN, survey date "
                 "and tag order. " + (f"{pl(h_held, 'statement is', 'statements are')} held by the lane's name screen and print nowhere (see report 03)." if h_held else '')
                 + "</p>", blocks))

# split into parts of about BUDGET characters of statement text; a facility's statements stay together unless one facility alone passes the budget
parts_w, cur, cur_n = [], [], 0
for key, title, intro, bl in sections:
    first = True
    i = 0
    while i <= len(bl):
        if first:
            cur.append(('h', key, title, intro)); first = False
        if i == len(bl):
            break
        ccn = bl[i][0]
        grp = []
        while i < len(bl) and bl[i][0] == ccn:
            grp.append(bl[i]); i += 1
        gchars = sum(x[2] for x in grp)
        if cur_n and cur_n + gchars > BUDGET:
            parts_w.append(cur); cur, cur_n = [('h', key, title + ' (continued)', '')], 0
        for x in grp:
            if cur_n and cur_n + x[2] > BUDGET and gchars > BUDGET:
                parts_w.append(cur); cur, cur_n = [('h', key, title + ' (continued)', '')], 0
            cur.append(('b', x)); cur_n += x[2]
parts_w.append(cur)
NW = len(parts_w)
wfiles = [f'{words_stem}-part{k}-of-{NW}.pdf' for k in range(1, NW + 1)]


def ccn_range(p):
    cs = [x[1][0] for x in p if x[0] == 'b']
    return (min(cs), max(cs), len(cs)) if cs else (None, None, 0)


# ---------- front volume ----------
short = [f"{pl(int(T['T01']), ADJ + ' prescriber', ADJ + ' prescribers')} wrote Medicare Part D prescriptions in 2024; every one is named in the bundle's data with their own "
         f"opioid and antipsychotic numbers beside the {ADJ} median for their specialty (T01, T03)."]
t2 = T['T02']
short.append(f"{f0(t2[1])} of them received {money(t2[2])} from {pl(t2[3], 'drug or device company', 'drug and device companies')} in "
             f"{pl(t2[0], 'general payment record', 'general payment records')} (T02)." if t2[0] else "No general payment record names one of them (T02).")
t4 = T['T04']
short.append(f"{pl(t4[1], 'prescriber holds', 'prescribers hold')} {pl(t4[0], 'owner or control role', 'owner or control roles')} at "
             f"{pl(t4[2], 'Medicare-enrolled facility', 'Medicare-enrolled facilities')}, matched by official ID, never by name (T04)." if t4[0]
             else f"No {ADJ} prescriber holds an owner or control role in the CMS owner files, by official ID (T04).")
t5, t8 = T['T05'], T['T08']
short.append(f"Inspectors cited {pl(t5[0], 'drug deficiency', 'drug deficiencies')} at {pl(t5[1], 'nursing home', 'nursing homes')} and "
             f"{f0(t8[0])} at {pl(t8[1], 'hospital', 'hospitals')}; CMS's own statement text for each prints in the companion volumes (T05, T08, T12).")
if 'T10' in T:
    short.append(f"{ADJ} Medicaid paid for {f0(T['T10'][0])} prescriptions in 2024, {money(T['T10'][1])} before rebates (T10)."
                 + (f" Pharmacies dispensed {f0(T['T11'][0])} controlled-substance prescriptions from {T['T11'][2]} to {T['T11'][3]} (T11)." if 'T11' in T else ''))
else:
    short.append(f"The Medicaid drug file holds no rows for {NM} (report 03).")
short.append(f"DEA's ARCOS records the grams of {pl(len(T['T13']), 'controlled drug', 'controlled drugs')} sold to registrants in {NM} in 2024 and 2025, "
             "by 3-digit ZIP and by type of buyer (T13).")
what = (f"This is a collection of public records about prescription drugs in {NM}: who prescribes them, what drug and device companies pay the people who "
        "prescribe, which prescribers also own or run care facilities, what inspectors cited at nursing homes and hospitals under the federal drug rules, what "
        "Medicaid pays for, how many grams of controlled drugs DEA records as sold to pharmacies, hospitals and practitioners"
        + (", and what the state's pharmacies dispense" if WA else '') + ". The federal government publishes the prescriber, payment, ownership, inspection and "
        "Medicaid files (CMS) and the shipment reports (DEA)" + ("; the Washington Department of Health publishes the dispensing file" if WA else '')
        + "; FDA's drug directory supplies drug classes. This record lays those files side by side, joined only by official IDs (NPI for prescribers, CCN for "
        "facilities, NDC for drugs, the CMS PAC ID for owners, DEA's drug codes). Every fact comes from a public file and points back to it. No score, rank or "
        "rating is given, and nothing here is an opinion. Where a fact needs information the public files don't hold, it is marked \u201ccandidate\u201d, and "
        "what is missing is said.")
def vol_line(fn, p):
    lo, hi, n_ = ccn_range(p)
    return f"<li>{html.escape(fn)}: " + (f"CCN {lo} to {hi}, {pl(n_, 'statement', 'statements')}" if n_ else 'no statement') + "</li>"


vol_rows = ''.join(vol_line(fn, p) for fn, p in zip(wfiles, parts_w))
cover = ("<div class='cover'><p class='kicker'>Luminari export · readable view of a sealed bundle</p>"
         f"<div class='ctitle'>{html.escape(TITLE)}</div><p class='sub'>{ED}</p>" + covermeta() +
         f"<h2>What this is</h2><p class='synopsis'>{html.escape(what)}</p>"
         "<h2>In short</h2><ul>" + ''.join(f'<li>{html.escape(x)}</li>' for x in short) + "</ul>"
         "<p class='note'>Facts side by side, from public records; every list is in ID order. Prescribers, facilities, owners and officers are named as the "
         "government publishes them. Patients, residents, families, witnesses and people who reported are never named. The seal above names the exact sealed "
         "bundle this view was made from; anyone holding the bundle can recompute it from the bundle's own files.</p>" + ed_note + "</div>")
parts = [cover]
parts.append('<div class="synopsispage">' + md(report('00-synopsis.md', strip_codes=True)) +
             "<p class='note'>This synopsis prints without its codes; each line's source is in report 00 of the sealed bundle, and every number in it "
             "comes from the reports that follow.</p></div>")
how = ("# How to read this\n\n"
       "- Each line ends with its citation: D = document, R = record, Q = quote, L = law cite, F = finding, G = gap. The first 12 characters of an ID are printed; the full ID is in the bundle's data files.\n"
       "- \"found\" means the finding was computed from the files and checked. \"candidate\" means a piece is missing, and the line says which piece.\n"
       f"- A prescriber's own numbers are printed beside the {ADJ} median for the same specialty, as CMS's figures. A blank means CMS hid a count from 1 to 10, or there was none; it is never zero.\n"
       "- A payment record is what a company reported to CMS. It is not proof of influence. An owner or control role is what CMS records; it is not a finding about the person.\n"
       "- Grades (G to L, immediate jeopardy, no actual harm) are CMS's own. Words in an inspector statement are the inspector's, printed as carried.\n"
       "- DEA ARCOS figures are grams sold to registrants, as registrants reported them to DEA. Grams sold are not doses given, and no figure is added across drugs.\n"
       "- Every list is in ID order (NPI, CCN, NDC, ZIP, quarter), never by size.\n")
parts.append(md(how) + f"<h2>The companion volumes: the inspectors' own words</h2><p class='note'>Every inspector statement the bundle carries prints in full in "
             f"{pl(NW, 'companion volume', 'companion volumes')}, in CCN order:</p><ul>{vol_rows}</ul>")
for r in ('01-record.md', '02-findings.md', '03-gaps-and-conflicts.md', '04-findings-packet.md'):
    parts.append(md(report(r)))

own_s = sorted(own, key=lambda r: (r['fields']['prescriber_npi'], r['fields']['facility_ccn'], r['fields']['role_code'], r['record_id']))
w = [f"<h1>Appendix C. Owner and control roles held by {html.escape(ADJ)} prescribers</h1>"]
if own_s:
    w.append(f"<p class='note'>{pl(len(own_s), 'role', 'roles')} held by {pl(len({r['fields']['prescriber_npi'] for r in own_s}), 'prescriber', 'prescribers')} at "
             f"{pl(len({r['fields']['facility_ccn'] for r in own_s}), 'facility', 'facilities')}, in NPI order, printed as CMS lists them in its owner files (2026-11-12). "
             "Each is matched by official ID: the owner's PAC ID in the CMS owner file is the PECOS associate control ID of the prescriber's NPI. A name alone never "
             "makes a match. A role is what CMS records; it is not a finding about the person.</p>")
    w.append('<table><tr><th>NPI</th><th>Prescriber (Part D)</th><th>Specialty</th><th>Owner file name</th><th>Role as CMS gives it</th><th>Since</th><th>%</th>'
             '<th>Facility (CCN, state)</th><th>Record</th></tr>')
    for r in own_s:
        f = r['fields']
        w.append(f"<tr><td>{html.escape(f['prescriber_npi'])}</td><td>{html.escape(f['prescriber_name'])}</td><td>{html.escape(f['prescriber_type'])}</td>"
                 f"<td>{html.escape(f['owner_name_as_published'])}</td><td>{html.escape(f['role_text'])}</td><td>{html.escape(f['association_date'])}</td>"
                 f"<td>{html.escape(f['percentage_ownership'])}</td><td>{html.escape(f['facility_name_as_published'])} ({html.escape(f['facility_ccn'])}, "
                 f"{html.escape(f['facility_enrollment_state'])})</td><td><span class='tok'>[R:{r['record_id'][:12]}]</span></td></tr>")
    w.append('</table>')
else:
    w.append(f"<p class='note'>No {html.escape(ADJ)} prescriber holds an owner or control role in the CMS owner files, matched by official ID.</p>")
parts.append('\n'.join(w))

zs = sorted(zips, key=lambda r: (r['fields']['registrant_zip3'], r['fields']['drug_code'], r['fields']['year'], r['record_id']))
w = [f"<h1>Appendix D. DEA ARCOS: grams sold to registrants in {html.escape(NM)}, by 3-digit ZIP</h1>",
     f"<p class='note'>{pl(len(zs), 'row', 'rows')} from DEA's ARCOS Retail Drug Summary Report 1 (2024 and 2025), in ZIP, drug code and year order, printed as DEA "
     "publishes them. A ZIP here is the first three digits of the registrant's ZIP code, as DEA groups it. Grams are what registrants reported as sold to "
     "pharmacies, hospitals, practitioners, mid-level practitioners, teaching institutions and narcotic treatment programs; they are not doses given. "
     "DEA's per-person figures are ratios and are left out.</p>",
     '<table><tr><th>ZIP</th><th>Year</th><th>DEA code</th><th>Drug (as DEA names it)</th><th>Q1</th><th>Q2</th><th>Q3</th><th>Q4</th><th>Total grams</th><th>Record</th></tr>']
g = lambda v: f'{float(v):,.2f}' if v not in ('', None) else ''
for r in zs:
    f = r['fields']
    w.append(f"<tr><td>{html.escape(f['registrant_zip3'])}xx</td><td>{html.escape(f['year'])}</td><td>{html.escape(f['drug_code'])}</td><td>{html.escape(f['drug_name'])}</td>"
             + ''.join(f"<td class='n'>{g(f[k])}</td>" for k in ('grams_q1', 'grams_q2', 'grams_q3', 'grams_q4', 'grams_total'))
             + f"<td><span class='tok'>[R:{r['record_id'][:12]}]</span></td></tr>")
w.append('</table>')
parts.append('\n'.join(w))

# Appendix E (0.2.0): roles at this state's facilities held by prescribers whose Part D record is under another state.
# Facility ID order, then NPI, then role code: never by count. Two states side by side, each named by its file.
# Printed only for a bundle that names the prescriber spine release it was built from. An earlier bundle (WA v3, another state's
# v1) has neither stream; that is "not in this bundle", never "no roles", so no appendix and no statement is made for it.
HAS_SPINE = bool(man.get('prescriber_spine_release'))
sroles = stream('prescriber_owner_role_by_facility_state')
npop = len(stream('cms_facility_enrollment'))
xs_ = sorted((r for r in sroles if r['fields']['prescriber_part_d_state_2024'] != ST),
             key=lambda r: (r['fields']['facility_entity_id'], r['fields']['prescriber_npi'], r['fields']['role_code'], r['record_id']))
w = [f"<h1>Appendix E. Roles at {html.escape(ADJ)} facilities held by prescribers whose Part D record is under another state</h1>"]
if sroles:
    w.append(f"<p class='note'>{pl(len({r['fields']['prescriber_npi'] for r in sroles}), 'Part D prescriber holds', 'Part D prescribers hold')} {pl(len(sroles), 'owner or control role', 'owner or control roles')} at "
             f"{pl(len({r['fields']['facility_entity_id'] for r in sroles}), 'facility', 'facilities')} enrolled in {html.escape(NM)}, of {pl(npop, 'facility', 'facilities')} enrolled there in CMS's hospital, "
             "skilled nursing, home health, hospice, FQHC and rural health clinic Enrollments files. Each is matched by official ID: the owner's PAC ID in the CMS owner file is the PECOS "
             "associate control ID of the prescriber's NPI. A name alone never makes a match.</p>")
else:
    w.append(f"<p class='note'>No Part D prescriber holds an owner or control role, by official ID, at any of the {pl(npop, 'facility', 'facilities')} enrolled in {html.escape(NM)} in CMS's six Enrollments files.</p>")
if xs_:
    w.append(f"<p class='note'>This appendix prints the {pl(len(xs_), 'role', 'roles')} of the {pl(len({r['fields']['prescriber_npi'] for r in xs_}), 'prescriber', 'prescribers')} whose Part D record is under another state "
             f"or code, in facility ID order. The roles of prescribers whose Part D record is under {html.escape(ST)} are in Appendix C. Two states stand side by side on each line: the state CMS's Part D file "
             "prints for the prescriber (2024 claims) and the state CMS's Enrollments file prints for the facility (2026). The two files have different dates, and neither says why the states differ. "
             "A role is a listed position of ownership or control. It is not a finding about the person, and it doesn't show care given at the facility.</p>")
    w.append('<table><tr><th>Facility ID</th><th>Facility (as CMS lists it), city</th><th>Owner file</th><th>NPI</th><th>Prescriber (Part D)</th><th>Specialty</th><th>Part D state 2024</th>'
             '<th>Facility state</th><th>Role as CMS gives it</th><th>Since</th><th>Record</th></tr>')
    for r in xs_:
        f = r['fields']
        w.append(f"<tr><td>{html.escape(f['facility_entity_id'])}</td><td>{html.escape(f['facility_name_as_published'])}, {html.escape(f['facility_city'])}</td><td>{html.escape(f['owner_file'])}</td>"
                 f"<td>{html.escape(f['prescriber_npi'])}</td><td>{html.escape(f['prescriber_name'])}</td><td>{html.escape(f['prescriber_type'])}</td><td>{html.escape(f['prescriber_part_d_state_2024'])}</td>"
                 f"<td>{html.escape(f['facility_enrollment_state'])}</td><td>{html.escape(f['role_text'])}</td><td>{html.escape(f['association_date'])}</td>"
                 f"<td><span class='tok'>[R:{r['record_id'][:12]}]</span></td></tr>")
    w.append('</table>')
elif sroles:
    w.append(f"<p class='note'>Every one of those roles is held by a prescriber whose Part D record is under {html.escape(ST)}; they are printed in Appendix C.</p>")
if HAS_SPINE:
    parts.append('\n'.join(w))

JS = """const { chromium } = require('playwright');
(async () => { const [hp, out, footer] = process.argv.slice(1);
  const b = await chromium.launch(); const p = await b.newPage(); p.setDefaultTimeout(0);
  await p.goto('file://' + hp, { timeout: 0 });
  await p.pdf({ path: out, format: 'Letter', printBackground: true, displayHeaderFooter: true, headerTemplate: '<div></div>', footerTemplate: footer,
                margin: { top: '0.6in', bottom: '0.65in', left: '0.55in', right: '0.55in' }, timeout: 0 });
  await b.close(); })();"""


def write_pdf(fn, body, label):
    doc = f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>{html.escape(TITLE)}</title><style>{css}</style></head><body>' + body + '</body></html>'
    hp = os.path.join(OUTD, fn[:-4] + '.html')
    open(hp, 'w', encoding='utf-8').write(doc)
    footer = (f'<div style="font-size:7px;width:100%;text-align:center;color:#777;font-family:sans-serif">Draft, not a notice. {html.escape(ADJ)} pharmacy lane, '
              f'{html.escape(label)}, {ED.lower()}. Seal {seal[:16]}… · page <span class="pageNumber"></span> of <span class="totalPages"></span></div>')
    out = os.path.join(OUTD, fn)
    subprocess.run(['node', '-e', JS, os.path.abspath(hp), os.path.abspath(out), footer], check=True)
    os.remove(hp)
    import pypdf
    pages = len(pypdf.PdfReader(out).pages)
    h = hashlib.sha256(open(out, 'rb').read()).hexdigest()
    return {'file': fn, 'pages': pages, 'bytes': os.path.getsize(out), 'sha256': h}


result = {'renderer': os.path.basename(__file__), 'renderer_version': RENDERER_VERSION,
          'renderer_sha256': hashlib.sha256(open(__file__, 'rb').read()).hexdigest(), 'bundle': NAME, 'seal': seal, 'edition': EDITION,
          'made': made, 'words_budget_chars': BUDGET, 'held_report_lines': None,
          'statements': {'nh_cms_printed': len(c_pub), 'nh_cms_held_name_screen': len(c_held), 'nh_cms_truncated_mark': c_trunc,
                         'nh_dshs_printed': (len(d_with) if EDITION == 'admin' else len(d_with) - len(d_adm)) if WA else 0,
                         'nh_dshs_left_out_ocr': (len(d_adm) if EDITION == 'public' else 0) if WA else 0,
                         'hospital_printed': len(h_pub), 'hospital_held_name_screen': h_held},
          'pdfs': []}
result['pdfs'].append(write_pdf(fname_front, '\n'.join(parts), 'readable view'))
result['held_report_lines'] = HELD_LINES
for k, (fn, p) in enumerate(zip(wfiles, parts_w), 1):
    lo, hi, n_ = ccn_range(p)
    body = ["<div class='cover'><p class='kicker'>Luminari export · companion volume of a sealed bundle</p>"
            f"<div class='ctitle'>{html.escape(ADJ)} pharmacy lane: the inspectors' own words</div><p class='sub'>Part {k} of {NW} · {ED}</p>"
            + covermeta(f"<tr><th>This part</th><td>{pl(n_, 'statement', 'statements')}" + (f", CCN {lo} to {hi}" if n_ else '') + "</td></tr>") +
            f"<p class='note'>Every statement the bundle carries is printed in these {pl(NW, 'volume', 'volumes')}, exactly as carried, in CCN, survey date and tag order. "
            f"The findings, the law and the record are in the readable view, {html.escape(fname_front)}. Each block names its record; the record holds the same "
            "words, and the seal above lets anyone check them against the sealed bundle.</p>" + ed_note + "</div>"]
    for x in p:
        if x[0] == 'h':
            body.append(f"<h1>{html.escape(x[2])}</h1>" + x[3])
        else:
            body.append(x[1][1])
    result['pdfs'].append(write_pdf(fn, '\n'.join(body), f'inspectors\' words part {k} of {NW}'))
json.dump(result, open(os.path.join(OUTD, f'render-result-{EDITION}.json'), 'w'), indent=1)
print(json.dumps({'bundle': NAME, 'edition': EDITION, 'pdfs': [(x['file'], x['pages']) for x in result['pdfs']], 'held_report_lines': HELD_LINES}))
