#!/usr/bin/env python3
"""Readable PDF of a sealed housing bundle (any state): a cover page with 'What this is', then the plain-language
synopsis (report 00, printed without codes, when the bundle has one), then the four reports in order, with citation tokens kept (shown small) so every line can be traced back to its document, record or law.

Written 2026-12-20 for the first housing bundle, on the pattern of render_bundle_readable.py (mental health) and
render_readable.py (elder care): same layout, same two editions, same cover rule. Nothing domain-specific from those
renderers is reused; the housing cover reads only sealed totals and the streams present, so it works for any state.

Needs node with the playwright package (the PDF is printed by headless Chromium).
Usage: python3 -I render_housing_readable.py <bundle_dir> <out.pdf> [public|admin]
Editions (Alexander's call, 2026-12-19): 'public' leaves out every line that rests on an item the bundle marks
visibility=admin (same-name and same-address leads, each one piece of evidence) and says in each place how many lines
were left out and why; 'admin' (the admin and agency edition, the default) keeps them. Writes the PDF and an .html
beside it. The bundle is not changed; its seal is printed on the cover and in every footer.
"""
import datetime, html, json, os, re, subprocess, sys

B, OUT = sys.argv[1], sys.argv[2]
EDITION = sys.argv[3] if len(sys.argv) > 3 else 'admin'
assert EDITION in ('public', 'admin'), EDITION
J = lambda *p: json.load(open(os.path.join(B, *p), encoding='utf-8'))
manifest = J('manifest.json')
TITLE = manifest['bundle']
ST = (manifest.get('scope') or {}).get('state', '')
STATES = {'AL': 'Alabama', 'AK': 'Alaska', 'AZ': 'Arizona', 'AR': 'Arkansas', 'CA': 'California', 'CO': 'Colorado', 'CT': 'Connecticut',
          'DE': 'Delaware', 'DC': 'the District of Columbia', 'FL': 'Florida', 'GA': 'Georgia', 'HI': 'Hawaii', 'ID': 'Idaho', 'IL': 'Illinois',
          'IN': 'Indiana', 'IA': 'Iowa', 'KS': 'Kansas', 'KY': 'Kentucky', 'LA': 'Louisiana', 'ME': 'Maine', 'MD': 'Maryland',
          'MA': 'Massachusetts', 'MI': 'Michigan', 'MN': 'Minnesota', 'MS': 'Mississippi', 'MO': 'Missouri', 'MT': 'Montana', 'NE': 'Nebraska',
          'NV': 'Nevada', 'NH': 'New Hampshire', 'NJ': 'New Jersey', 'NM': 'New Mexico', 'NY': 'New York', 'NC': 'North Carolina',
          'ND': 'North Dakota', 'OH': 'Ohio', 'OK': 'Oklahoma', 'OR': 'Oregon', 'PA': 'Pennsylvania', 'PR': 'Puerto Rico', 'RI': 'Rhode Island',
          'SC': 'South Carolina', 'SD': 'South Dakota', 'TN': 'Tennessee', 'TX': 'Texas', 'UT': 'Utah', 'VT': 'Vermont', 'VA': 'Virginia',
          'WA': 'Washington', 'WV': 'West Virginia', 'WI': 'Wisconsin', 'WY': 'Wyoming'}
STNAME = STATES.get(ST, ST)
seal = J('export_meta.json')['seal']
quotes = J('data', 'quotes.json')
ADMIN_Q = {q['quote_id'] for q in quotes if q.get('visibility') == 'admin'}
_rsp = os.path.join(B, 'data', 'records_spine.json')
ADMIN_R = {r['record_id']: r.get('visibility_reason') for r in (J('data', 'records_spine.json') if os.path.exists(_rsp) else [])
           if r.get('visibility') == 'admin'}
ADMIN_F = {f['finding_id']: f.get('visibility_reason') for f in J('data', 'findings.json') if f.get('visibility') == 'admin'}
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


def held_reason(ids):
    reasons = sorted({(ADMIN_F.get(i[1]) if isinstance(i, tuple) else ADMIN_R.get(i)) or 'admin' for i in ids})
    words = {'name_only': 'an exact name or address shared by two records, with no official ID tying them',
             'single_record': 'a single record', 'ocr_only': 'a passage read only by OCR'}
    return '; '.join(words.get(r, r) for r in reasons)


HELD_TOTAL = [0]


def public_filter(txt):
    """Public edition: every line resting on an admin record or quote is left out; a run of such lines becomes one note
    that says how many lines were left out here and why. Table rows are counted and the note follows the table."""
    out, run, run_ids, table_held, table_ids = [], 0, set(), 0, set()

    def flush():
        nonlocal run, run_ids
        if run:
            out.append(f"@@HELD@@{run} {'line is' if run == 1 else 'lines are'} left out of this public edition here, because "
                       f"{'it rests' if run == 1 else 'each rests'} on one piece of evidence ({held_reason(run_ids)}). "
                       f"{'It is' if run == 1 else 'They are'} kept, labeled, in the admin and agency edition.")
            HELD_TOTAL[0] += run
        run, run_ids = 0, set()

    for l in txt.split('\n'):
        rids = {a for x in re.findall(r'\[R:([0-9a-f]+)\]', l) for a in ADMIN_R if a.startswith(x)}
        qids = {a for x in re.findall(r'\[Q:([0-9a-f]+)\]', l) for a in ADMIN_Q if a.startswith(x)}
        fids = {a for x in re.findall(r'\[F:([0-9a-f]+)\]', l) for a in ADMIN_F if a.startswith(x)}
        rids |= {('F', a) for a in fids}
        if rids or qids:
            if l.startswith('|'):
                table_held += 1; table_ids |= rids
            else:
                run += 1; run_ids |= rids
            continue
        if table_held and not l.startswith('|'):
            out.append('')
            out.append(f"@@HELD@@{table_held} {'row' if table_held == 1 else 'rows'} of the table above {'is' if table_held == 1 else 'are'} left out of this public "
                       f"edition, because each rests on one piece of evidence ({held_reason(table_ids)}). They are kept, labeled, in the admin and agency edition.")
            HELD_TOTAL[0] += table_held
            table_held, table_ids = 0, set()
        flush()
        out.append(l)
    flush()
    return '\n'.join(out)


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

# ── the four reports ──────────────────────────────────────────────────────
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
# Plain-language synopsis right after the cover (Alexander, 2026-12-20 07:36 UTC), printed without codes; key v0.3 checks it sits here.
if os.path.exists(os.path.join(B, 'report', '00-synopsis.md')):
    _s = open(os.path.join(B, 'report', '00-synopsis.md'), encoding='utf-8').read()
    if EDITION == 'public' and (ADMIN_Q or ADMIN_R or ADMIN_F):
        _s = public_filter(_s)
    parts.append('<div class="synopsispage">' + md(plain(_s)) + '<p class="note">This synopsis prints without its codes; each line\'s source is in report 00 of '
                 'the sealed bundle, and every number in it comes from the reports that follow.</p></div>')
parts.append('<p class="note">Each line ends with its citation: D = document, R = record, Q = quote, L = law cite, F = finding, '
             'G = gap. The sealed files are the evidence; this view only prints them.</p>')
for r in ['01-record.md', '02-findings.md', '03-gaps-and-conflicts.md', '04-findings-packet.md']:
    txt = open(os.path.join(B, 'report', r), encoding='utf-8').read()
    if EDITION == 'public' and (ADMIN_Q or ADMIN_R or ADMIN_F):
        txt = public_filter(txt)
    parts.append(md(txt))

# ── cover: sealed totals only ─────────────────────────────────────────────
idx = J('data', 'slim_index.json')
T = {x['id']: x['value'] for x in idx.get('totals', [])}
streams = {r['stream'] for r in J('data', 'records.json')}
n = lambda v: f'{v:,}' if isinstance(v, int) else str(v)

beside = []
if 'lihtc_project' in streams:
    beside.append('tax-credit housing')
if 'seattle_rental_registration' in streams or 'seattle_code_landlord_tenant' in streams:
    beside.append("Seattle's rental and code records")
if 'wa_ag_complaint' in streams:
    beside.append("the Attorney General's complaints against landlords and lenders")
if 'cfpb_mortgage_complaint' in streams or 'hmda_action_count' in streams:
    beside.append('federal mortgage data')
syn = ''
if 'T01' in T:
    syn = (f"This is a collection of public records about the {n(T['T01'])} rental properties in {STNAME} that hold a HUD rent assistance contract"
           + ((', set beside ' + ', '.join(beside[:-1]) + (', and ' if len(beside) > 1 else '') + beside[-1]) if beside else '') + '. '
           "HUD pays part of the rent in these homes, inspects them and lists who owns each one. "
           "This record names those owners by HUD's own ID and follows the federal money by contract number. "
           "Every fact comes from a government file and points back to it. Nothing here is an opinion, a score or a ranking. "
           "Tenants and people who complained are never named.")
short = []
if 'T01' in T and 'T04' in T:
    o = T['T04']
    short.append(f"{n(T['T01'])} {STNAME} properties hold a HUD rent assistance contract. HUD's own owner ID names {n(o[0])} owners; "
                 f"{n(o[1])} of them own two or more of these properties, {n(o[2])} in all (T01, T04).")
if 'T07' in T and 'T08' in T:
    short.append(f"HUD's published inspection file holds {n(T['T07'])} inspections of {STNAME} multifamily properties, with HUD's score printed as HUD lists it. "
                 f"{n(T['T08'])} {'property is' if T['T08'] == 1 else 'properties are'} at or below 30, where HUD's rule sends a property for enforcement review (T07, T08).")
if 'T13' in T and T['T13']:
    short.append("Federal money was obligated on that property's contract after the inspection, and the contract was renewed. HUD's rule lets routine business "
                 "continue during the review: a fact on the record, not a finding of wrongdoing (T13).")
if 'T15' in T:
    short.append(f"The federal tax-credit database lists {n(T['T15'])} {STNAME} projects (T15).")
if 'T17' in T and 'T18' in T:
    short.append(f"Seattle lists {n(T['T17'])} rental registrations and {n(T['T18'])} housing code records about landlord and tenant matters (T17, T18).")
if 'T20' in T:
    a = T['T20']
    short.append(f"The Attorney General's complaint file holds {n(a[0])} complaints against residential landlords, {n(a[1])} against manufactured-home landlords "
                 f"and {n(a[2])} against mortgage lenders (T20).")
if 'T22' in T and 'T23' in T:
    short.append(f"The federal consumer bureau (CFPB) lists {n(T['T22'])} mortgage complaints about {STNAME}, and lenders reported {n(T['T23'])} home loan "
                 "applications there for 2025 (T22, T23).")

l01 = open(os.path.join(B, 'report', '01-record.md'), encoding='utf-8').read().split('\n')
src = next((l.strip('_ ') for l in l01 if l.startswith('_')), '')
src = src.split('. Each count', 1)[0] + '.' if src else ''
src = re.sub(r'^[^.]*, first version\. ', '', src)
ed = 'Public edition' if EDITION == 'public' else 'Admin and agency edition'
n_admin = len(ADMIN_R)
if EDITION == 'public':
    edp = (f"<p class='edition'><b>Public edition.</b> Left out: {HELD_TOTAL[0]:,} report lines resting on the {n_admin:,} records the bundle marks admin, each an exact "
           "name or address two government files share with no official ID tying them. Each place says so. They are kept, labeled, in the admin and agency edition. "
           "Everything else is the same in both editions.</p>")
else:
    edp = (f"<p class='edition'><b>Admin and agency edition.</b> Keeps the {n_admin:,} records the bundle marks admin, each an exact name or address two government "
           "files share, labeled shared_detail_not_identity: a lead to check, not proof of the same owner or place. The public edition leaves them out and marks "
           "their places. Everything else is the same in both editions.</p>")
cover = ("<div class='cover'>"
         "<p class='kicker'>Luminari export · readable view of a sealed bundle</p>"
         f"<div class='ctitle'>{html.escape(TITLE)}</div>"
         f"<p class='sub'>{ed}</p>"
         "<table class='covermeta'>"
         f"<tr><th>Scope</th><td>{html.escape(STNAME)}: the {n(T.get('T01', ''))} properties on HUD's Section 8 property file, with national counts beside them, "
         "and the state and city records that could be reached</td></tr>"
         f"<tr><th>Data as of</th><td>{inline(src)} Each source is listed in the record with its fingerprint.</td></tr>"
         f"<tr><th>This view made</th><td>{datetime.datetime.now(datetime.timezone.utc).date().isoformat()}</td></tr>"
         f"<tr><th>Seal</th><td class='mono'>{seal}</td></tr>"
         "<tr><th>Status</th><td>Draft. Not a notice. Nothing has been sent.</td></tr>"
         "</table>"
         + (("<h2>What this is</h2><p class='synopsis'>" + html.escape(syn, quote=False) + "</p>") if syn else '')
         + (("<h2>In short</h2><ul>" + ''.join(f"<li>{html.escape(x, quote=False)}</li>" for x in short) + "</ul>") if short else '')
         + "<p class='note'>Facts side by side, from public records. No scores, star ratings or rankings. Tenants, residents, applicants and people who complained "
         "are never named. Anyone holding the bundle can recompute the seal above from its own files.</p>"
         + edp + "</div>")
parts = [x.replace('@@COVER@@', cover) for x in parts]
doc = (f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>{html.escape(TITLE)}</title><style>{css}</style></head><body>'
       + '\n'.join(parts) + '</body></html>')
hp = OUT[:-4] + '.html'
open(hp, 'w', encoding='utf-8').write(doc)
footer = (f'<div style="font-size:7px;width:100%;text-align:center;color:#777">{html.escape(ed)} · Draft, not a notice · seal {seal[:16]} · '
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
print(OUT, f'held lines {HELD_TOTAL[0]}' if EDITION == 'public' else '')
