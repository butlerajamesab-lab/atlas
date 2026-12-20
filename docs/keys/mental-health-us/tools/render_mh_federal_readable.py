#!/usr/bin/env python3
"""Readable PDF of one federal mental health slice (any jurisdiction) in format v0.1. Made from the Washington renderer
(render_bundle_readable.py c68c59db); the only changes are that place names and the cover come from the slice itself.
The four reports, in order, with the four reports, in order, with
citation tokens kept (shown small) so every line can be traced. Works for any domain.

Needs node with the playwright package (the PDF is printed by headless Chromium).
Usage: python3 -I render_mh_federal_readable.py <bundle_dir> <out.pdf> [title] [public|admin]
Edition (Alexander's call, the same rule as the elder-care renderer): 'public' leaves out everything the bundle marks
visibility=admin (quotes, and records whose explorer row is admin, such as same-name leads) and prints, in each place,
how many were left out and why; 'admin' (the admin and agency edition, the default) keeps them. A banner says which.
Writes only the PDF (and an .html beside it). The bundle itself is not changed; its seal is printed on page 1.

v8 view (Alexander 2026-12-20, "All lanes should be like this", the elder-care v24 packet; key v0.11): after the cover, the sealed
synopsis is printed with its citation codes; then how to read this, the findings note (the federal slices run no finding
definition yet), and the hospital-by-hospital view (the sealed last section of report 01, moved here and printed once); then the
sealed reports and the appendices; then the sources with their fingerprints (report 01's document index, printed once, as a
table) and how to check this yourself. Every sealed report line is printed exactly once.
"""
import html, json, os, re, sys

B, OUT = sys.argv[1], sys.argv[2]
TITLE = sys.argv[3] if len(sys.argv) > 3 else json.load(open(os.path.join(B, 'manifest.json')))['bundle']
EDITION = sys.argv[4] if len(sys.argv) > 4 else 'admin'
assert EDITION in ('public', 'admin'), EDITION
_q = json.load(open(os.path.join(B, 'data', 'quotes.json'), encoding='utf-8'))
ADMIN_Q = {q['quote_id'] for q in _q if q.get('visibility') == 'admin'}
_rsp = os.path.join(B, 'data', 'records_spine.json')
_rs = json.load(open(_rsp, encoding='utf-8')) if os.path.exists(_rsp) else []
# A record that is a member of a spine's own population (slim_index spines.*.population_ids, such as 'samhsa:<record_id>')
# stays public: only its admin link is held, never the population member itself (as the WA renderer 37464013 does).
_si = os.path.join(B, 'data', 'slim_index.json')
POP_R = set()
if os.path.exists(_si):
    for _sp in (json.load(open(_si, encoding='utf-8')).get('spines') or {}).values():
        for _pid in (_sp.get('population_ids') or []):
            _tail = str(_pid).rsplit(':', 1)[-1]
            if re.fullmatch(r'[0-9a-f]{64}', _tail):
                POP_R.add(_tail)
ADMIN_R = {r['record_id']: r.get('visibility_reason') for r in _rs if r.get('visibility') == 'admin' and r['record_id'] not in POP_R}
_fp = os.path.join(B, 'data', 'findings.json')
_fj = json.load(open(_fp, encoding='utf-8')) if os.path.exists(_fp) else []
_fj = _fj if isinstance(_fj, list) else _fj.get('findings', [])
# A finding the bundle marks admin (it rests on a single record) is held from the public edition like an admin quote or record.
ADMIN_F = {f['finding_id'] for f in _fj if f.get('visibility') == 'admin'}
HELD_LINES = []
seal = json.load(open(os.path.join(B, 'export_meta.json')))['seal']
_bn = json.load(open(os.path.join(B, 'manifest.json')))['bundle']
_pm = re.search(r'Mental health facilities, (.+?) \([A-Z]{2}\)', _bn)
ROLLUP = _pm is None and 'roll-up' in _bn
PLACE = _pm.group(1) if _pm else 'United States'
TOK = re.compile(r'(\[(?:Q|R|L|F|D|G|C):[^\]]+\]|\[user-entered\])')


def inline(s):
    out = []
    for part in TOK.split(s):
        if TOK.fullmatch(part or ''):
            out.append(f'<span class="tok">{html.escape(part)}</span>')
        else:
            t = html.escape(part)
            t = re.sub(r'&quot;(.+?)&quot;', r'<q>\1</q>', t)
            out.append(t)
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
        elif s:
            h.append(f'<p>{inline(s)}</p>')
    if in_list: h.append('</ul>')
    if in_table: h.append('</table>')
    return '\n'.join(h)


css = """.edition { border: 1px solid #9a6b1f; background: #fbf8f2; padding: 6pt 8pt; font-size: 9.5pt; }

@page { size: Letter; margin: 0.6in 0.55in; }
body { font-family: 'DejaVu Sans', Arial, sans-serif; font-size: 9.6pt; line-height: 1.38; color: #1b1f24; }
h1 { font-size: 15pt; margin: 18pt 0 6pt; border-bottom: 1.5px solid #2b4a6f; padding-bottom: 3pt; page-break-before: always; }
h1:first-of-type { page-break-before: avoid; }
h2 { font-size: 11.5pt; margin: 12pt 0 4pt; color: #2b4a6f; }
ul { margin: 2pt 0 6pt 14pt; padding: 0; } li { margin: 0 0 3pt; }
.tok { font-size: 7pt; color: #7a8591; white-space: nowrap; }
q { font-style: italic; color: #333; }
p.note { color: #555; font-style: italic; }
table { border-collapse: collapse; width: 100%; font-size: 7.6pt; margin: 4pt 0 8pt; }
th, td { border: 1px solid #c9d1da; padding: 2pt 3pt; vertical-align: top; text-align: left; }
th { background: #eef2f6; }
.cover { page-break-after: always; padding-top: 40pt; } .ctitle { font-size: 24pt; font-weight: 700; color: #2b4a6f; margin: 6pt 0; line-height: 1.2; }
.kicker { color: #5b6773; font-size: 10pt; letter-spacing: .5pt; text-transform: uppercase; margin: 0; }
.sub { font-size: 13pt; color: #9a6b1f; margin: 0 0 16pt; font-weight: 600; } .covermeta th { width: 22%; background: #f6f8fa; text-align: left; }
.covermeta td, .covermeta th { font-size: 10pt; padding: 5pt 7pt; } .mono { font-family: monospace; font-size: 9pt; word-break: break-all; }
.cover b { color: #2b4a6f; }
.synopsis { font-size: 10.5pt; line-height: 1.45; margin: 0 0 4pt; }
.cover { padding-top: 4pt !important; } .cover .ctitle { font-size: 22pt; } .cover .edition, .cover .note { font-size: 8.5pt; } .cover h2 { margin: 8pt 0 3pt; } .cover .covermeta td, .cover .covermeta th { padding: 3pt 6pt; font-size: 9.4pt; }
.synopsispage li { font-size: 9.8pt; line-height: 1.4; }
h3 { font-size: 10.2pt; margin: 9pt 0 3pt; color: #2b4a6f; }
.lead { font-size: 10.2pt; line-height: 1.45; }
table.src td, table.src th { font-size: 6.8pt; } table.src td.mono { font-size: 6.4pt; } table.src td.url { font-size: 6.2pt; word-break: break-all; }
.words { white-space: pre-wrap; font-size: 8pt; border-left: 2px solid #9fb3c8; padding: 2pt 0 2pt 7pt; margin: 2pt 0 8pt; }
"""
parts = ['@@COVER@@']
# key v0.5 (builder 0.5.0): the plain-language synopsis, report 00 of the sealed bundle, printed right after the cover without its citation codes
# (they stay in the sealed report). A line citing an admin item is held from the public edition as everywhere else; key v0.5 allows none.
_sp = os.path.join(B, 'report', '00-synopsis.md')
if os.path.exists(_sp):
    _sk = []
    for _l in open(_sp, encoding='utf-8').read().split('\n'):
        if _l.startswith('_') and _l.endswith('_'):
            continue
        if EDITION == 'public' and any(any(a.startswith(x) for a in A) for k_, A in (('Q', ADMIN_Q), ('R', ADMIN_R), ('F', ADMIN_F))
                                       for x in re.findall(r'\[' + k_ + r':([0-9a-f]+)\]', _l)):
            HELD_LINES.append('00-synopsis.md'); _sk.append('One line is left out of this public edition here, because it rests on an item the bundle marks admin.'); continue
        _sk.append(_l.rstrip())
    parts.append('<div class="synopsispage">' + md('\n'.join(_sk)) + '<p class="note">This synopsis is sealed in the bundle as report 00. The small grey code after each line '
                 'names its source, and every number in it comes from the sealed reports printed later in this view.</p></div>')
def _hold(_txt, r):
    """Public edition: a report line that cites an admin quote, record or finding is replaced by a marked note (counted)."""
    if EDITION == 'public' and (ADMIN_Q or ADMIN_R or ADMIN_F):
        _keep = []
        for _l in _txt.split('\n'):
            _qs = [x for x in re.findall(r'\[Q:([0-9a-f]+)\]', _l) if any(a.startswith(x) for a in ADMIN_Q)]
            _rs_ = [x for x in re.findall(r'\[R:([0-9a-f]+)\]', _l) if any(a.startswith(x) for a in ADMIN_R)]
            _fs = [x for x in re.findall(r'\[F:([0-9a-f]+)\]', _l) if any(a.startswith(x) for a in ADMIN_F)]
            if _qs or _rs_ or _fs:
                HELD_LINES.append(r)
                _keep.append('One line is left out of this public edition here, because it rests on an item the bundle marks admin '
                             '(a passage read only by OCR, a same-name lead, or a finding that rests on a single record). It is kept in the admin and agency edition.')
            else:
                _keep.append(_l)
        _txt = '\n'.join(_keep)
    return _txt


# ---- v8 packet sections (view only), from the sealed files ----
_DOCS = json.load(open(os.path.join(B, 'data', 'documents.json'), encoding='utf-8'))
_r01 = open(os.path.join(B, 'report', '01-record.md'), encoding='utf-8').read().split('\n')
_cv_at = next((i for i, l in enumerate(_r01) if l.startswith('## Cross-vector view') or l.startswith('## Hospital by hospital, across the slices')), None)
_cv_end = len(_r01) if _cv_at is None else next((i for i in range(_cv_at + 1, len(_r01)) if _r01[i].startswith('## ')), len(_r01))
_di_at = next((i for i, l in enumerate(_r01) if l == '## Document index'), None)
_di_end = len(_r01) if _di_at is None else next((i for i in range(_di_at + 1, len(_r01)) if _r01[i].startswith('## ')), len(_r01))
_how = (["This summary sums the 52 state records (the 50 states, the District of Columbia and Puerto Rico), each pinned by its seal. It holds no hospital "
         'rows: each state record prints its own hospital-by-hospital table.'] if ROLLUP else
        [f'This record sets public records side by side for the {PLACE} hospitals with Medicare-certified inpatient psychiatric beds, and for the prescribers, '
         'listings and provider numbers beside them, each kept as its own population.'])
_how += ['It states no findings: the finding definitions of the Washington line are not run in the federal slices yet, so no hospital is shown in a finding. '
         'Report 02 says so and cites the gap that names it.',
         'Psychiatric hospitals and general hospitals with a psychiatric unit are counted apart. For a general hospital, inspection citations and cost reports '
         'cover the whole hospital, not the psychiatric unit alone.',
         'Records are joined only by official IDs: CMS certification numbers (CCN), provider numbers (NPI), and CMS enrollment and owner IDs. A shared name or '
         'street address is a shared detail, not identity; it is labeled that way wherever it appears.',
         'A blank says why it is blank: not carried, not built, not read, or blank on the record. A blank is never a zero.',
         'The small grey codes are the source links: D document, R record, Q quote, L law cite, F finding, G gap, C contradiction. Each one points to an exact '
         'file, row or passage inside the sealed bundle.',
         'No score, rating, rank or confidence number appears anywhere.',
         'Report 01, printed after the hospital-by-hospital view, opens with every total in the record, each with its source.']
parts.append('<h1>How to read this</h1><ul>' + ''.join(f'<li>{html.escape(x)}</li>' for x in _how) + '</ul>'
             '<h2>Findings</h2><p>No finding definition is run in this version of the federal slices, so there is no finding page. Every count stands on '
             'its own in report 01, and every gap is listed in report 03.</p>')
if _cv_at is not None:
    parts.append(f"<h1>{'Hospital by hospital, across the slices' if ROLLUP else 'Hospital by hospital'}</h1>"
                 "<p class='note'>This is the last section of the sealed report 01, printed here so it sits right after the synopsis. It is not printed again inside report 01.</p>"
                 + md(_hold('\n'.join(_r01[_cv_at:_cv_end]), '01-record.md')))
parts.append('<p class="note">Each line ends with its citation: D = document, R = record, Q = quote, L = law cite, F = finding, G = gap. The sealed files are the evidence; this view only prints them.</p>')
for r in ['01-record.md', '02-findings.md', '03-gaps-and-conflicts.md', '04-findings-packet.md']:
    _txt = open(os.path.join(B, 'report', r), encoding='utf-8').read()
    if r == '01-record.md':
        _ls = _txt.split('\n')
        _cut = []
        if _cv_at is not None:
            _cut.append((_cv_at, _cv_end, ['_The hospital-by-hospital view, the last section of this report, is printed above, after the synopsis._', '']))
        if _di_at is not None:
            _cut.append((_di_at + 1, _di_end, ['', f'_The document index ({len(_DOCS)} documents) is printed at the end of this view as the Sources table, with each fingerprint in full._', '']))
        for a_, e_, rep_ in sorted(_cut, reverse=True):
            _ls = _ls[:a_] + rep_ + _ls[e_:]
        _txt = '\n'.join(_ls)
    parts.append(md(_hold(_txt, r)))
# Inspectors' words carried in records (any field named 'Statement of Deficiency Text ...'); printed as carried, after the reports
recs = json.load(open(os.path.join(B, 'data', 'records.json'), encoding='utf-8'))
wr = [r for r in recs if any(k.startswith('Statement of Deficiency Text') for k in r['fields'])]
APPX_HELD = {}   # public edition: records the bundle marks admin are left out of every appendix too, counted where they would be
def _pub(rows, where):
    if EDITION != 'public':
        return rows
    held = [r for r in rows if r['record_id'] in ADMIN_R]
    if held:
        APPX_HELD[where] = len(held)
    return [r for r in rows if r['record_id'] not in ADMIN_R]
def _held_note(where):
    n = APPX_HELD.get(where, 0)
    return (f"<p class=\"note\">{n} {'record is' if n == 1 else 'records are'} left out of this public edition here, because the bundle marks "
            f"{'it' if n == 1 else 'them'} admin (each rests on a single piece of evidence). {'It is' if n == 1 else 'They are'} kept in the admin and agency edition.</p>") if n else ''
wr = _pub(wr, 'words')
if wr or APPX_HELD.get('words'):
    wr.sort(key=lambda r: (r['fields'].get('CCN', ''), r['fields'].get('Survey Date', ''), r['fields'].get('Deficiency Tag', ''), r['record_id']))
    w = ["<h1>Appendix. The inspectors' own words</h1>", *([_held_note('words')] if APPX_HELD.get('words') else []),
         f"<p class=\"note\">Printed exactly as carried in the bundle's records ({len(wr)} citations), in hospital and date order. Patients appear only as the report's own labels. "
         "Each block names its record; the record names its source row.</p>"]
    for r in wr:
        f = r['fields']; txt = next(v for k, v in f.items() if k.startswith('Statement of Deficiency Text'))
        w.append(f"<h2>{html.escape(f.get('CCN', ''))} {html.escape(f.get('Facility Name', ''))}, {html.escape(f.get('Survey Date', ''))} ({html.escape(f.get('Survey Type', ''))}): "
                 f"{html.escape(f.get('Deficiency Tag', ''))} {html.escape(f.get('Deficiency Description', ''))} <span class=\"tok\">[R:{r['record_id'][:12]}]</span></h2>"
                 f"<div class=\"words\">{html.escape(txt)}</div>")
    parts.append('\n'.join(w))
# Prescribers tied to a facility by a link record (official ID or shared address); printed as carried, in NPI order
lk = _pub([r for r in recs if r['stream'] in ('prescriber_official_id_link', 'prescriber_address_link')], 'links')
if lk or APPX_HELD.get('links'):
    npr = sum(1 for r in recs if r['stream'] == 'partd_prescriber_2024')
    lk.sort(key=lambda r: (r['entity_id'], r['fields'].get('facility_ccn', ''), r['stream'], r['record_id']))
    w = ["<h1>Appendix. Prescribers tied to a facility by a link record</h1>", *([_held_note('links')] if APPX_HELD.get('links') else []),
         f"<p class=\"note\">{len(lk)} link records for {len({r['entity_id'] for r in lk})} prescribers, in NPI order, printed as carried. "
         "Official ID: the prescriber's CMS reassignment record names the organization that holds the facility's enrollment (label official_id_reassignment or "
         "official_id_physician_assistant_record). Shared address: the prescriber's NPPES practice location has the facility's address key (label shared_detail). "
         "Neither shows where the prescriber practices or whom they treat. "
         f"All {npr:,} {PLACE} prescribers with 2024 Part D claims are records in the bundle's data (stream partd_prescriber_2024).</p>",
         '<table><tr><th>NPI</th><th>Name as listed</th><th>Facility (CCN)</th><th>Basis</th><th>Record</th></tr>']
    for r in lk:
        f = r['fields']
        nm = f.get('prescriber_name') or f.get('name_in_nppes', '')
        w.append(f"<tr><td>{html.escape(r['entity_id'])}</td><td>{html.escape(nm)}</td><td>{html.escape(f.get('facility_name_as_listed', ''))} ({html.escape(f.get('facility_ccn', ''))})</td>"
                 f"<td>{html.escape(r.get('label', ''))}</td><td><span class=\"tok\">[R:{r['record_id'][:12]}]</span></td></tr>")
    w.append('</table>')
    parts.append('\n'.join(w))
# Owners named in the CMS owner file, then owner-to-prescriber links; printed as carried
ow = _pub([r for r in recs if r['stream'] == 'cms_hospital_owner_individual'], 'owners')
if ow or APPX_HELD.get('owners'):
    fac = {r['entity_id']: r['fields']['FAC_NAME'] for r in recs if r['stream'] == 'cms_pos_psych_hospital'}
    ow.sort(key=lambda r: (r['entity_id'], r['fields']['LAST NAME - OWNER'], r['fields']['FIRST NAME - OWNER'], r['fields']['ROLE CODE - OWNER'], r['record_id']))
    w = ["<h1>Appendix. Owners named in the CMS owner file</h1>", *([_held_note('owners')] if APPX_HELD.get('owners') else []),
         f"<p class=\"note\">{len(ow)} rows for {len({r['fields']['ASSOCIATE ID - OWNER'] for r in ow})} people at {len({r['entity_id'] for r in ow})} active {PLACE} psychiatric hospitals, "
         "printed as CMS lists them in its hospital owner file (2026-11-12): name, title, role, the date the role began, and the ownership percentage where CMS gives one. "
         "No street address or ZIP is carried. A role is what CMS records; it is not a finding about the person.</p>",
         '<table><tr><th>Hospital (CCN)</th><th>Name as listed</th><th>Title</th><th>Role</th><th>Since</th><th>%</th><th>Record</th></tr>']
    for r in ow:
        f = r['fields']
        nm = ' '.join(x for x in (f['FIRST NAME - OWNER'], f['MIDDLE NAME - OWNER'], f['LAST NAME - OWNER']) if x)
        w.append(f"<tr><td>{html.escape(fac.get(r['entity_id'], ''))} ({html.escape(r['entity_id'])})</td><td>{html.escape(nm)}</td><td>{html.escape(f['TITLE - OWNER'])}</td>"
                 f"<td>{html.escape(f['ROLE TEXT - OWNER'])}</td><td>{html.escape(f['ASSOCIATION DATE - OWNER'])}</td><td>{html.escape(f['PERCENTAGE OWNERSHIP'])}</td>"
                 f"<td><span class=\"tok\">[R:{r['record_id'][:12]}]</span></td></tr>")
    w.append('</table>')
    il = sorted((r for r in recs if r['stream'] == 'prescriber_owner_official_id_link'), key=lambda r: (r['entity_id'], r['fields']['CCN']))
    w += ["<h2>Prescribers who are owner-file individuals by official ID</h2>",
          "<p class=\"note\">The owner's PAC ID in the CMS owner file is the PECOS associate control ID of the prescriber's NPI in the Medicare provider enrollment file.</p>",
          '<table><tr><th>NPI</th><th>Prescriber (Part D)</th><th>Owner-file name</th><th>Role</th><th>Hospital (CCN, state)</th><th>Record</th></tr>']
    for r in il:
        f = r['fields']
        w.append(f"<tr><td>{html.escape(f['Prscrbr_NPI'])}</td><td>{html.escape(f['Prscrbr_First_Name'] + ' ' + f['Prscrbr_Last_Org_Name'])}</td>"
                 f"<td>{html.escape(' '.join(x for x in (f['FIRST NAME - OWNER'], f['MIDDLE NAME - OWNER'], f['LAST NAME - OWNER']) if x))}</td><td>{html.escape(f['ROLE TEXT - OWNER'])}</td>"
                 f"<td>{html.escape(f['Hospital name (POS)'])} ({html.escape(f['CCN'])}, {html.escape(f['Hospital state (POS)'])})</td><td><span class=\"tok\">[R:{r['record_id'][:12]}]</span></td></tr>")
    w.append('</table>')
    nl = sorted((r for r in recs if r['stream'] == 'prescriber_owner_name_match'), key=lambda r: (r['entity_id'], r['fields']['ASSOCIATE ID - OWNER']))
    nl_held = [r for r in nl if EDITION == 'public' and r['record_id'] in ADMIN_R]
    nl = [r for r in nl if r not in nl_held]
    if nl_held:
        w += ["<h2>Same-name leads: not shown to be the same person</h2>",
              f"<p class=\"note\">{len(nl_held)} same-name pairs are left out of this public edition. In each, a {PLACE} prescriber's first and last name equal an owner-file "
              "individual's, but no official ID ties the two records, so a same name is the only piece of evidence. They are kept, labeled shared_detail_not_identity, "
              "in the admin and agency edition. A pair moves here only if an official ID ties the two records; no finding uses them.</p>"]
    if nl:
      w += ["<h2>Same-name leads: not shown to be the same person</h2>",
          f"<p class=\"note\">{len(nl)} pairs where a {PLACE} prescriber's first and last name equal an owner-file individual's and the owner's PAC ID has no row in the Medicare provider enrollment file, "
          "so no NPI can be compared. A same name is not proof of the same person. These are leads to check, labeled shared_detail_not_identity; no finding uses them.</p>",
          '<table><tr><th>NPI</th><th>Prescriber (Part D)</th><th>Owner-file hospitals and roles</th><th>Record</th></tr>']
      for r in nl:
        f = r['fields']
        w.append(f"<tr><td>{html.escape(f['Prscrbr_NPI'])}</td><td>{html.escape(f['Prscrbr_First_Name'] + ' ' + f['Prscrbr_Last_Org_Name'])}</td>"
                 f"<td>{html.escape(f['Hospitals and roles in the owner file'])}</td><td><span class=\"tok\">[R:{r['record_id'][:12]}]</span></td></tr>")
      w.append('</table>')
    parts.append('\n'.join(w))
# Directory spine rows (a treatment directory listing and a roster hospital share a street address key): printed in the
# admin and agency edition; the public edition says how many are held and why. The listings themselves stay public either way.
_spp = os.path.join(B, 'data', 'spine.json')
_dir = [s for s in json.load(open(_spp, encoding='utf-8')) if s.get('spine_id') == 'directory'] if os.path.exists(_spp) else []
if _dir:
    _rid = {r['record_id']: r for r in recs}
    _hn = {r['entity_id']: r['fields']['FAC_NAME'] for r in recs if r['stream'] in ('cms_pos_psych_hospital', 'cms_pos_psych_unit_hospital')}
    _dh = [s for s in _dir if EDITION == 'public' and s.get('visibility') == 'admin']
    _ds = sorted((s for s in _dir if s not in _dh), key=lambda s: (s['key_value'], s['record_id']))
    w = ["<h1>Appendix. Treatment directory listings that share a street address with a roster hospital</h1>"]
    if _dh:
        w.append(f"<p class=\"note\">{len(_dh)} address {'match' if len(_dh) == 1 else 'matches'} between a SAMHSA directory listing and a roster hospital {'is' if len(_dh) == 1 else 'are'} left out of this public edition. "
                 "A shared street address is a shared detail, not identity: SAMHSA publishes no facility ID, so nothing ties a listing to a hospital. "
                 "They are kept, labeled shared_detail_not_identity, in the admin and agency edition, and count toward no total. The listings themselves are printed in the record above.</p>")
    if _ds:
        w += [f"<p class=\"note\">{len(_ds)} address {'match' if len(_ds) == 1 else 'matches'}. The listing's street line 1 and city give the same address key (house number, first street word that is not a direction, city) "
              "as the hospital's street address and city in the CMS Provider of Services file. A shared street address is a shared detail, not identity: SAMHSA publishes no facility ID, so nothing ties a listing to a hospital. "
              "Labeled shared_detail_not_identity; counted in no total; no finding uses them.</p>",
              '<table><tr><th>Listing (as self-reported to SAMHSA)</th><th>City</th><th>Roster hospital (POS name, CCN)</th><th>Label</th><th>Record</th></tr>']
        for s in _ds:
            f = _rid[s['record_id']]['fields']
            nm = ' / '.join(x for x in (f.get('name1', ''), f.get('name2', '')) if x)
            w.append(f"<tr><td>{html.escape(nm)}</td><td>{html.escape(f.get('city', ''))}</td><td>{html.escape(_hn.get(s['key_value'], ''))} ({html.escape(s['key_value'])})</td>"
                     f"<td>{html.escape(s['label'])}</td><td><span class=\"tok\">[R:{s['record_id'][:12]}]</span></td></tr>")
        w.append('</table>')
    parts.append('\n'.join(w))
_nd_adm = sum(1 for s in _dir if s.get('visibility') == 'admin')
_nl_all = sum(1 for r in recs if r['stream'] == 'prescriber_owner_name_match' and r['record_id'] in ADMIN_R)
_nq = len(_q)
def _adm_items(public):
    # the admin items this bundle holds, named only when there are any
    it = []
    if _nl_all:
        it.append(f"{_nl_all:,} same-name leads" + (f" (a {PLACE} prescriber and an owner-file individual who share a first and last name, with no official ID tying them)" if public else ''))
    if _nd_adm:
        it.append(f"{_nd_adm:,} address {'match' if _nd_adm == 1 else 'matches'} between a treatment directory listing and a roster hospital" + (" (a shared street address, with no facility ID tying them)" if public else ''))
    if ADMIN_F:
        it.append(f"{len(ADMIN_F):,} {'finding that rests' if len(ADMIN_F) == 1 else 'findings that rest'} on a single record")
    if ADMIN_Q:
        it.append(f"{len(ADMIN_Q):,} of the bundle's {_nq:,} quoted passages" + (" (passages read only by OCR from a scanned image, which can't be checked word for word)" if public else ' read only by OCR, labeled "OCR, not checkable"'))
    return ', '.join(it[:-1]) + (' and ' if len(it) > 1 else '') + it[-1]
if not ADMIN_Q and not ADMIN_R and not _nd_adm and not ADMIN_F:
    _ed = (f"<p class='edition'><b>{'Public edition' if EDITION == 'public' else 'Admin and agency edition'}.</b> This {'roll-up' if ROLLUP else 'slice'} carries no item marked admin: "
           "no same-name lead and no passage read only by OCR. Every row is an official record as published, so the public and admin editions print the same record; "
           "only this banner differs.</p>")
elif _nd_adm and not ADMIN_Q and not _nl_all and not ADMIN_F:
    # key v0.4 slices: the only admin items are directory address matches (the listings themselves are public)
    _ed = (f"<p class='edition'><b>{'Public edition' if EDITION == 'public' else 'Admin and agency edition'}.</b> "
           + (f"The {_adm_items(True)} {'is' if _nd_adm == 1 else 'are'} left out, because a shared street address is a single piece of evidence: SAMHSA publishes no facility ID. "
              "The appendix says how many and why; the listings themselves are printed in the record. They are kept, labeled shared_detail_not_identity, in the admin and agency edition. "
              if EDITION == 'public' else
              f"This edition keeps the items the bundle marks admin: {_adm_items(False)}, labeled shared_detail_not_identity, in the last appendix. The public edition leaves them out and says how many. ")
           + "Everything else in the record is the same in both editions.</p>")
elif EDITION == 'public':
    _ed = (f"<p class='edition'><b>Public edition.</b> Items the bundle marks admin are left out, because each rests on a single piece of evidence: "
           f"{_adm_items(True)}. "
           f"Each place is marked with a count{(' (' + str(len(HELD_LINES)) + ' report lines)') if HELD_LINES else ''}. They are kept, labeled, in the admin and agency edition, and an item moves into this edition "
           "once it rests on more than one piece of evidence: an official ID, or a checkable copy. Everything else in the record is the same in both editions.</p>")
else:
    _ed = (f"<p class='edition'><b>Admin and agency edition.</b> This edition keeps the items the bundle marks admin: {_adm_items(False)}; leads and matches are labeled "
           f"shared_detail_not_identity. "
           "The public edition leaves them out and marks their places. Everything else in the record is the same in both editions.</p>")
parts.append('<h1>Sources</h1><p class="note">Every document the bundle carries, as listed in its document index, in file-name order. The fingerprint is the '
             'sha256 of the file; the record and the reports cite each document by the first twelve characters of it.</p>'
             '<table class="src"><tr><th>File</th><th>From</th><th>Where to get it</th><th>Release</th><th>Fingerprint (sha256)</th></tr>'
             + ''.join(f"<tr><td>{html.escape(d['file_name'])}</td><td>{html.escape(d.get('source_party') or '')}</td><td class='url'>{html.escape(d.get('source_url') or '')}</td><td>{html.escape(str(d.get('release') or ''))}</td>"
                       f"<td class='mono'>{d['doc_id']}</td></tr>" for d in sorted(_DOCS, key=lambda d: (d['file_name'], d['doc_id'])))
             + '</table>')
_bld = json.load(open(os.path.join(B, 'manifest.json'), encoding='utf-8')).get('builder') or {}
parts.append('<h2>How to check this yourself</h2><ol>'
             f'<li>Get the {len(_DOCS)} source files listed above, each from the address in its Where to get it column (the address the document index gives), and check that each matches its fingerprint.</li>'
             f"<li>Run the bundle builder ({html.escape(str(_bld.get('builder_id', '')))}, version {html.escape(str(_bld.get('builder_version', '')))}, sha256 "
             f"{html.escape(str(_bld.get('builder_sha256', ''))[:16])}…) on them. It must produce the same seal, byte for byte.</li>"
             + ('<li>Recompute the seal of each pinned state record from its own files and compare it with the pin in report 01.</li>' if ROLLUP else '')
             + '<li>Run the shared checker on the bundle. All twelve end checks must pass. The answer-key grades for this bundle sit in the files beside it; '
             'this view does not restate them, so they cannot go stale.</li></ol>'
             f'<p class="note">Made from sealed bundle {seal}. This readable view is not part of the seal.</p>')
import datetime as _dt
_idx_p = os.path.join(B, 'data', 'slim_index.json')
_idx = json.load(open(_idx_p, encoding='utf-8')) if os.path.exists(_idx_p) else {}
_T = {x['id']: x['value'] for x in (_idx.get('totals') or json.load(open(os.path.join(B, 'manifest.json'))).get('totals', []))}
def _n(v): return f'{v:,}' if isinstance(v, int) else str(v)
def _p(v, one, many): return f'{_n(v)} {one if v == 1 else many}'
_short = []
if 'N04' in _T and 'N02' in _T and 'N03' in _T:
    _short.append(f"{_n(_T['N04'][2])} {PLACE} {'hospital has' if _T['N04'][2] == 1 else 'hospitals have'} Medicare-certified inpatient psychiatric beds: {_p(_T['N04'][0], 'active psychiatric hospital', 'active psychiatric hospitals')} with {_p(_T['N02'], 'bed', 'beds')}, "
                  f"and {_p(_T['N04'][1], 'general hospital', 'general hospitals')} with {_p(_T['N03'][1], 'psychiatric unit bed', 'psychiatric unit beds')} (N04, N02, N03).")
if 'N08' in _T and 'N09' in _T:
    _short.append(f"CMS's hospital inspection file (QCOR) holds {_p(_T['N08'][2], 'citation', 'citations')} at {_n(_T['N08'][3])} {PLACE} {'psychiatric hospital' if _T['N08'][3] == 1 else 'psychiatric hospitals'} of any status; "
                  f"{_n(_T['N09'][0])} of them {'is a restraint or seclusion citation' if _T['N09'][0] == 1 else 'are restraint or seclusion citations'}, at {_p(_T['N09'][1], 'hospital', 'hospitals')} (N08, N09).")
if 'N16' in _T:
    _short.append(f"All {_n(_T['N16'][0])} {PLACE} prescribers with 2024 Medicare Part D claims are named as CMS publishes them (N16)."
                  + (f" {_n(_T['N17'][1])} of them {'is' if _T['N17'][1] == 1 else 'are'} on the current federal exclusion list, joined by NPI only (N17)." if 'N17' in _T else ''))
if 'N13' in _T:
    _short.append(f"CMS's owner file names {_p(_T['N13'][1], 'person', 'people')} (owners, directors, officers and managing employees) at {_n(_T['N13'][2])} active {PLACE} {'psychiatric hospital' if _T['N13'][2] == 1 else 'psychiatric hospitals'}, as CMS lists them (N13).")
if not ROLLUP and 'N36' in _T:
    _m = _T['N36']
    _short.append(f"{_n(_m[1])} of the {_p(_m[2], PLACE + ' hospital', PLACE + ' hospitals')} {'has' if _m[1] == 1 else 'have'} a fiscal year 2024 cost report in CMS's file, joined by CCN ({_p(_m[0], 'report', 'reports')}); "
                  "a general hospital's report covers the whole hospital, not the psychiatric unit alone, and a blank line is not zero"
                  + (f"; the other {_n(_m[2] - _m[1])} {'has' if _m[2] - _m[1] == 1 else 'have'} none in the file, so {'its amounts are' if _m[2] - _m[1] == 1 else 'their amounts are'} unknown" if _m[1] < _m[2] else '')
                  + " (N36, N35).")
if not ROLLUP and 'N41' in _T:
    _short.append(f"{_p(_T['N41'][0], 'listing', 'listings')} in SAMHSA's national treatment directory (FindTreatment.gov), self-reported by each place, are counted on their own beside the hospitals, never added to them; "
                  "SAMHSA publishes no facility ID, so no listing is joined to a hospital (N41).")
if ROLLUP and 'N43' in _T:
    _short.append(f"{_n(_T['N43'][0])} SAMHSA treatment directory listings, self-reported, are carried in {_n(_T['N43'][2])} state records as their own population; Puerto Rico has no state ID in that directory's search (N43).")
if ROLLUP and 'N39' in _T:
    _short.append(f"{_n(_T['N39'][1])} of the {_n(_T['N39'][2])} places have a fiscal year 2024 cost report in CMS's file ({_n(_T['N39'][0])} reports, carried in the slices) (N39).")
if ROLLUP and 'N22' in _T and 'N20' in _T and 'N21' in _T:
    _short.append(f"{_n(_T['N22'][0])} places nationally have Medicare-certified inpatient psychiatric beds, in {_n(_T['N22'][1])} jurisdictions, one slice each: "
                  f"{_n(_T['N20'][1])} active psychiatric hospitals and {_n(_T['N21'][0])} general hospitals with {_n(_T['N21'][1])} psychiatric unit beds (N22, N20, N21).")
if ROLLUP and 'N26' in _T and 'N30' in _T and 'N31' in _T:
    _short.append(f"{_n(_T['N26'][1])} prescribers had 2024 Medicare Part D claims: {_n(_T['N30'])} are carried in the slices and {_n(_T['N31'][0])} here, "
                  f"because their Part D state has no slice (N26, N30, N31).")
if ROLLUP and 'N32' in _T:
    _short.append(f"{_n(_T['N32'])} of those prescribers are on the current federal exclusion list, joined by NPI only (N32).")
if ROLLUP:
    _short.append('This roll-up pins one sealed slice per jurisdiction and carries no facility rows, so nothing is counted twice beside the slices.')
_scope = 'National totals and one pinned seal per jurisdiction for the US mental health federal slices; facility rows are in the slices' if ROLLUP else (f"The {_n(_idx['facility_total'])} {PLACE} {'hospital' if _idx['facility_total'] == 1 else 'hospitals'} with Medicare-certified inpatient psychiatric beds (CMS certification numbers), "
          f"and every {PLACE} prescriber with 2024 Medicare Part D claims (NPI). Federal files only; state-only sources are listed as gaps") if _idx.get('facility_total') else html.escape(TITLE)
_l01 = open(os.path.join(B, 'report', '01-record.md'), encoding='utf-8').read().split('\n')
_src = next((l.strip('_ ') for l in _l01 if l.startswith('_')), '')
_src = _src.split('federal files only: ', 1)[-1].split(' Each count', 1)[0] if _src else ''
if ROLLUP: _src = 'The same federal files as the slices (CMS Provider of Services Q3 2026, CMS psychiatric quality files 2026-10-19, CMS QCOR, CMS enrollment and owner files 2026-11-12, CMS Part D 2024, HHS OIG exclusion list, CMS HCRIS hospital cost reports for fiscal year 2024).'
_edname = 'Public edition' if EDITION == 'public' else 'Admin and agency edition'

# Plain-words synopsis on the cover (Alexander, 2026-12-20), in the shared pattern of every slice: what the record is, the system it
# looks at and who runs it, where the facts come from, how to read it. One paragraph; numbers only from sealed totals.
if ROLLUP:
    _syn = (f"This is the national summary of the mental health records: one record for each state, the District of Columbia and Puerto Rico, about the "
            f"{_n(_T['N22'][0]) if 'N22' in _T else ''} places where Medicare pays for inpatient mental health care. "
            "The federal government (CMS) sets the rules these hospitals must follow, sends inspectors to check them, and publishes who owns them. "
            "This summary holds the national totals and the seal of each state record, so a reader can be sure which records it sums up; the hospital rows are in the state records. "
            "Every fact comes from a government file and points back to it. Nothing here is an opinion, a score or a ranking.")
else:
    _syn = (f"This is a collection of public records about the {_n(_idx.get('facility_total', ''))} places in {PLACE} where Medicare pays for inpatient mental health care: "
            "psychiatric hospitals, and general hospitals with a psychiatric unit. "
            "The federal government (CMS) sets the rules these hospitals must follow, sends inspectors to check them, and publishes who owns them. "
            f"This record lays those government files side by side: beds, what the inspectors cited, who owns and runs each hospital, the quality figures hospitals report about themselves, "
            "the yearly cost report each hospital files with CMS (a general hospital's covers the whole hospital, not the psychiatric unit alone), "
            f"and every {PLACE} prescriber paid by Medicare's drug program in 2024, checked against the federal list of people barred from federal health programs. "
            "Every fact comes from a government file and points back to it. Nothing here is an opinion, a score or a ranking. "
            + (f"It also lists the {_n(_T['N41'][0])} places that describe themselves in SAMHSA's national treatment directory, counted on their own: the directory gives no ID that ties a listing to a hospital. " if 'N41' in _T else '')
            + "What the public files don't hold, such as places licensed only by the state, is listed as a gap, and what is missing is said.")
_synh = "<h2>What this is</h2><p class='synopsis'>" + _syn + "</p>"
_cover = ("<div class='cover'>"
          "<p class='kicker'>Luminari export · readable view of a sealed bundle</p>"
          f"<div class='ctitle'>{html.escape(TITLE)}</div>"
          f"<p class='sub'>{_edname}</p>"
          "<table class='covermeta'>"
          f"<tr><th>Scope</th><td>{_scope}</td></tr>"
          f"<tr><th>Data as of</th><td>{html.escape(_src)} Each source is listed in the record with its fingerprint.</td></tr>"
          f"<tr><th>This view made</th><td>{_dt.datetime.now(_dt.timezone.utc).date().isoformat()}</td></tr>"
          f"<tr><th>Edition</th><td>{_edname}</td></tr>"
          f"<tr><th>Seal</th><td class='mono'>{seal}</td></tr>"
          "<tr><th>Status</th><td>Draft. Not a notice. Nothing has been sent.</td></tr>"
          "</table>"
          + _synh
          + (("<h2>In short</h2><ul>" + ''.join(f"<li>{html.escape(x)}</li>" for x in _short) + "</ul>") if _short else '')
          + "<p class='note'>Facts side by side, from public records. No scores, star ratings or rankings. Patients, families, witnesses and people who reported are never named. "
          "The seal above names the exact sealed bundle this view was made from; anyone holding the bundle can recompute it from the bundle's own files.</p>"
          + _ed + "</div>")
parts = [x.replace('@@COVER@@', _cover) for x in parts]
doc = f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>{html.escape(TITLE)}</title><style>{css}</style></head><body>' + '\n'.join(parts) + '</body></html>'
hp = OUT[:-4] + '.html'
open(hp, 'w', encoding='utf-8').write(doc)
import subprocess
footer = f'<div style="font-size:7px;width:100%;text-align:center;color:#777">{html.escape(TITLE)} · seal {seal[:16]} · page <span class="pageNumber"></span> of <span class="totalPages"></span></div>'
js = """const { chromium } = require('playwright');
(async () => { const [hp, out, footer] = process.argv.slice(1);
  const b = await chromium.launch(); const p = await b.newPage();
  await p.goto('file://' + hp);
  await p.pdf({ path: out, format: 'Letter', printBackground: true, displayHeaderFooter: true, headerTemplate: '<div></div>', footerTemplate: footer,
                margin: { top: '0.6in', bottom: '0.6in', left: '0.55in', right: '0.55in' } });
  await b.close(); })();"""
# Node resolves playwright from the caller's working directory (its node_modules, then global installs), so the
# caller's folder is kept. Run this from a folder you trust, not from inside downloaded inputs.
subprocess.run(['node', '-e', js, os.path.abspath(hp), os.path.abspath(OUT), footer], check=True)
print(OUT)
