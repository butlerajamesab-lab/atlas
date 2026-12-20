#!/usr/bin/env python3
"""Readable PDF of any sealed bundle in format v0.1: the four reports, in order, with
citation tokens kept (shown small) so every line can be traced. Works for any domain.

Needs node with the playwright package (the PDF is printed by headless Chromium).
Usage: python3 -I render_bundle_readable.py <bundle_dir> <out.pdf> [title] [public|admin]
Edition (Alexander's call, the same rule as the elder-care renderer): 'public' leaves out everything the bundle marks
visibility=admin (quotes, and records whose explorer row is admin, such as same-name leads) and prints, in each place,
how many were left out and why; 'admin' (the admin and agency edition, the default) keeps them. A banner says which.
Writes only the PDF (and an .html beside it). The bundle itself is not changed; its seal is printed on page 1.

v19 view (Alexander 2026-12-20, "All lanes should be like this", the elder-care v24 packet): after the cover, the sealed
synopsis is printed with its citation codes; then how to read this, the findings at a glance with the rule for each label,
one page per finding (its statement, the law and code meanings it quotes, what the files can't show, and the hospitals
with their source rows), and the hospital-by-hospital view (the sealed cross-vector section of report 01, moved here and
printed once); then the sealed reports; then the appendices; then the sources with their fingerprints (report 04's
document index, printed once, as a table) and how to check this yourself. Every sealed report line is printed exactly once.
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
# A record that is a member of a spine's own population (slim_index spines.*.population_ids, such as
# 'samhsa:<record_id>') stays public: only its admin link is held, never the population member itself.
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
.tag { display: inline-block; border: 1px solid #2b4a6f; color: #2b4a6f; border-radius: 3px; padding: 1pt 5pt; margin: 0 5pt 3pt 0; font-size: 8.5pt; }
.lead { font-size: 10.2pt; line-height: 1.45; }
.law { border-left: 3px solid #2b4a6f; background: #f6f8fa; padding: 4pt 8pt; margin: 3pt 0 6pt; font-size: 9pt; }
table.src td, table.src th { font-size: 6.8pt; } table.src td.mono { font-size: 6.4pt; } table.src td.url { font-size: 6.2pt; word-break: break-all; }
.words { white-space: pre-wrap; font-size: 8pt; border-left: 2px solid #9fb3c8; padding: 2pt 0 2pt 7pt; margin: 2pt 0 8pt; }
"""
parts = ['@@COVER@@']
# v16 (key v0.18): the plain-language synopsis, report 00 of the sealed bundle, printed right after the cover without its citation codes
# (they stay in the sealed report). Lines citing an admin item would be held from the public edition as everywhere else; key v0.18 keeps none.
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


# ---- v19 packet sections (view only). Built from the sealed data files; every number is a sealed count. ----
_RID = {r['record_id']: r for r in json.load(open(os.path.join(B, 'data', 'records.json'), encoding='utf-8'))}
_QID = {q['quote_id']: q for q in _q}
_LAW = {l['quote_id']: l for l in json.load(open(os.path.join(B, 'data', 'law.json'), encoding='utf-8'))}
_ENT = {x['entity_id']: x.get('name_as_listed', '') for x in json.load(open(os.path.join(B, 'data', 'entities.json'), encoding='utf-8'))}
_DOCS = json.load(open(os.path.join(B, 'data', 'documents.json'), encoding='utf-8'))
_KIND = {'documented_contradiction': 'Record contradicts a stated rule', 'accountability_gap': 'Accountability gap',
         'legislative_gap': 'Gap in the law', 'documented_anomaly': 'Documented anomaly'}
_STAT = {'found': 'Present in the bundle: computed from the files and checked',
         'candidate': 'Candidate: computed, but a stand-in or a missing field is involved'}
_TITLE = {'export.mh.psych_hospital_terminated_health_safety': 'Psychiatric hospitals terminated from Medicare for failing health and safety requirements',
          'export.mh.deemed_psych_hospital_survey_not_disclosable': 'Psychiatric hospitals deemed by an accreditor, whose survey reports the law keeps closed',
          'export.mh.psych_unit_no_ipf_quality_row': 'Psychiatric units with no row in the CMS psychiatric quality file',
          'export.mh.active_psych_no_ipf_quality_row': 'Active psychiatric hospitals nationwide with no row in the CMS psychiatric quality file'}
_ORDER = ['export.mh.psych_hospital_terminated_health_safety', 'export.mh.deemed_psych_hospital_survey_not_disclosable',
          'export.mh.psych_unit_no_ipf_quality_row', 'export.mh.active_psych_no_ipf_quality_row']
_FS = sorted(_fj, key=lambda f: (_ORDER.index(f['definition_id']) if f['definition_id'] in _ORDER else 99, f['definition_id']))
def _ttl(f): return _TITLE.get(f['definition_id'], f['definition_id'])
def _iso(v): return f'{v[:4]}-{v[4:6]}-{v[6:]}' if re.fullmatch(r'\d{8}', v or '') else (v or '')
# What the record shows, per hospital row: field names as CMS writes them in the Provider of Services file, values as carried
# (8-digit dates printed as year-month-day). Code meanings are quoted on the same page from CMS's own record layout.
_SHOW = {'export.mh.psych_hospital_terminated_health_safety': [('CITY_NAME', 'city'), ('GNRL_CNTL_TYPE_CD', 'control type code'), ('BED_CNT', 'beds listed'),
                                                              ('CRTFD_BED_CNT', 'beds certified'), ('PGM_TRMNTN_CD', 'termination code'), ('TRMNTN_EXPRTN_DT', 'termination date')],
         'export.mh.deemed_psych_hospital_survey_not_disclosable': [('CITY_NAME', 'city'), ('BED_CNT', 'beds listed'), ('ACRDTN_TYPE_CD', 'accreditation code'),
                                                                   ('ACRDTN_EFCTV_DT', 'accreditation effective'), ('ACRDTN_EXPRTN_DT', 'accreditation expires')],
         'export.mh.psych_unit_no_ipf_quality_row': [('CITY_NAME', 'city'), ('PSYCH_UNIT_BED_CNT', 'psychiatric unit beds'), ('BED_CNT', 'beds listed, whole hospital')],
         'export.mh.active_psych_no_ipf_quality_row': [('STATE_CD', 'state'), ('CITY_NAME', 'city'), ('BED_CNT', 'beds listed')]}
def _shows(f, r):
    fd = r['fields']
    out = []
    for k, lab in _SHOW.get(f['definition_id'], []):
        v = fd.get(k, '')
        if v not in ('', None):
            out.append(f"{lab} {_iso(v) if k.endswith('_DT') else v}")
    return '; '.join(out) or 'provider record only'
def _qblock(qid):
    q = _QID[qid]
    if EDITION == 'public' and qid in ADMIN_Q:
        return None
    lw = _LAW.get(qid, {})
    where = (lw.get('cite') or q.get('location', '')) + ((', ' + lw['read_on']) if lw.get('read_on') else '')
    return (f"<div class='law'>\u201c{html.escape(q['quote_text'])}\u201d<br><span class='note'>{html.escape(where)}</span> "
            f"<span class='tok'>[Q:{qid[:12]}]</span></div>")

P = []
P.append('<h1>How to read this</h1><ul>'
         '<li><b>Present in the bundle</b> (status "found") means every field the definition needs is in the files and the count was recomputed from the records. '
         'It does not mean anything was proven about a hospital. <b>Candidate</b> means computed, but a stand-in or a missing field is involved, so it is a lead, '
         'not a finding to send. The rule that gave each finding its label is printed in "How each label is given".</li>'
         '<li>Each finding also carries a <b>kind</b>: a documented anomaly, a gap in the law, an accountability gap, or a record that contradicts a stated rule. '
         'The kind sits beside the status; it never replaces it.</li>'
         '<li><b>What these files can\'t show</b> is listed under every finding. Nothing here says why something happened, or that anyone broke the law.</li>'
         '<li>Psychiatric hospitals and general hospitals with a psychiatric unit are counted apart. For a general hospital, inspection citations and cost reports '
         'cover the whole hospital, not the psychiatric unit alone.</li>'
         '<li>Records are joined only by official IDs: CMS certification numbers (CCN), provider numbers (NPI), and CMS enrollment and owner IDs. A shared name or '
         'street address is a shared detail, not identity; it is labeled that way wherever it appears, and no finding rests on one.</li>'
         '<li>The small grey codes are the source links: D document, R record, Q quote, L law cite, F finding, G gap, C contradiction. Each one points to an exact '
         'file, row or passage inside the sealed bundle.</li>'
         '<li>No score, rating, rank or confidence number appears anywhere.</li>'
         '<li>Report 01, printed after the findings, opens with every total in the bundle, each with its source.</li></ul>')
P.append('<h2>The findings at a glance</h2><table><tr><th>Finding</th><th>How many</th><th>Status</th><th>Kind</th></tr>')
for f in _FS:
    if EDITION == 'public' and f['finding_id'] in ADMIN_F:
        P.append(f"<tr><td colspan='4'>One finding is left out of this public edition, because it rests on a single record. It is kept in the admin and agency edition.</td></tr>")
        continue
    P.append(f"<tr><td>{html.escape(_ttl(f))} <span class='tok'>[F:{f['finding_id'][:12]}]</span></td><td>{f['count']:,} {html.escape(f['count_unit'])}</td>"
             f"<td>{html.escape(f['status'])}</td><td>{html.escape(', '.join(_KIND.get(k, k) for k in f['kinds']))}</td></tr>")
P.append('</table><h2>How each label is given</h2><table><tr><th>Finding</th><th>Kind, and the rule for it</th><th>Status, and the rule for it</th></tr>')
for f in _FS:
    if (EDITION == 'public' and f['finding_id'] in ADMIN_F) or not f.get('label_rule'):
        continue
    P.append(f"<tr><td>{html.escape(_ttl(f))}</td><td><b>{html.escape(', '.join(_KIND.get(k, k) for k in f['kinds']))}</b>: {html.escape(f['label_rule']['kind'])}</td>"
             f"<td><b>{html.escape(f['status'])}</b>: {html.escape(f['label_rule']['status'])}</td></tr>")
P.append('</table>')
_PKT_HELD = 0
for i, f in enumerate(_FS, 1):
    if EDITION == 'public' and f['finding_id'] in ADMIN_F:
        P.append(f"<h1>Finding {i} of {len(_FS)}</h1><p class='note'>This finding is left out of this public edition, because it rests on a single record. "
                 "It is kept in the admin and agency edition.</p>")
        continue
    P.append(f"<h1>Finding {i} of {len(_FS)}: {html.escape(_ttl(f))}</h1>")
    P.append(f"<p><span class='tag'>{html.escape(_STAT.get(f['status'], f['status']))}</span>"
             f"<span class='tag'>{html.escape(', '.join(_KIND.get(k, k) for k in f['kinds']))}</span></p>")
    P.append(f"<p class='lead'>{html.escape(f['statement'])} <span class='tok'>[F:{f['finding_id'][:12]}]</span></p>")
    for key, head in (('law_quote_ids', 'What the law says'), ('code_quote_ids', "What CMS's own file layout says the codes mean"),
                      ('guidance_quote_ids', "What CMS's guidance says")):
        ids = f.get(key) or []
        if not ids:
            if key == 'law_quote_ids':
                P.append("<h2>What the law says</h2><p class='note'>This finding sets records side by side. It quotes no rule; what the law does and does not say "
                         "about it is in the list below.</p>")
            continue
        blocks = [b for b in (_qblock(q) for q in ids) if b]
        _PKT_HELD += len(ids) - len(blocks)
        P.append(f"<h2>{head}</h2>" + ''.join(blocks)
                 + (f"<p class='note'>{len(ids) - len(blocks)} quoted passage(s) left out of this public edition here, because each was read only by OCR.</p>" if len(blocks) < len(ids) else ''))
    P.append("<h2>What these files can't show</h2><ul>" + ''.join(f'<li>{html.escape(n)}</li>' for n in f['not_shown']) + '</ul>')
    rows = [_RID[x] for x in f['record_ids']]
    held = [r for r in rows if EDITION == 'public' and r['record_id'] in ADMIN_R]
    rows = sorted((r for r in rows if r not in held), key=lambda r: (r['fields'].get('STATE_CD', ''), _ENT.get(r['entity_id'], r['fields'].get('FAC_NAME', '')).lower(), r['entity_id']))
    P.append(f"<h2>Hospitals ({len({r['entity_id'] for r in rows})})</h2>"
             + (f"<p class='note'>{len(held)} record(s) left out of this public edition here, because each rests on a single piece of evidence.</p>" if held else '')
             + "<table><tr><th>CCN</th><th>Hospital, as CMS lists it</th><th>What the record shows</th><th>Source row</th></tr>")
    for r in rows:
        P.append(f"<tr><td>{html.escape(r['entity_id'])}</td><td>{html.escape(_ENT.get(r['entity_id']) or r['fields'].get('FAC_NAME', ''))}</td>"
                 f"<td>{html.escape(_shows(f, r))}</td><td><span class='tok'>[R:{r['record_id'][:12]}]</span></td></tr>")
    P.append('</table>')
# The hospital-by-hospital view: the sealed cross-vector section of report 01, printed here once (and not again inside report 01)
_r01 = open(os.path.join(B, 'report', '01-record.md'), encoding='utf-8').read().split('\n')
_cv_at = next((i for i, l in enumerate(_r01) if l.startswith('## Cross-vector view')), None)
_cv_end = len(_r01) if _cv_at is None else next((i for i in range(_cv_at + 1, len(_r01)) if _r01[i].startswith('## ')), len(_r01))
if _cv_at is not None:
    P.append("<h1>Across the findings: hospital by hospital</h1>"
             "<p class='note'>This is the last section of the sealed report 01, printed here so it sits beside the findings. It is not printed again inside report 01.</p>"
             + md(_hold('\n'.join(_r01[_cv_at:_cv_end]), '01-record.md')))
parts.extend(P)
parts.append('<p class="note">Each line ends with its citation: D = document, R = record, Q = quote, L = law cite, F = finding, G = gap. The sealed files are the evidence; this view only prints them.</p>')
for r in ['01-record.md', '02-findings.md', '03-gaps-and-conflicts.md', '04-findings-packet.md']:
    _txt = open(os.path.join(B, 'report', r), encoding='utf-8').read()
    if r == '01-record.md' and _cv_at is not None:
        _ls = _txt.split('\n')
        _txt = '\n'.join(_ls[:_cv_at] + ['_The cross-vector view, the last section of this report, is printed above, after the findings._'] + _ls[_cv_end:])
    if r == '04-findings-packet.md':
        _ls = _txt.split('\n')
        _di = next((i for i, l in enumerate(_ls) if l.startswith('## 5. Document index')), None)
        if _di is not None:
            _de = next((i for i in range(_di + 1, len(_ls)) if _ls[i].startswith('## ')), len(_ls))
            _txt = '\n'.join(_ls[:_di + 1] + [f'_The document index ({len(_DOCS)} documents) is printed at the end of this view as the Sources table, with each fingerprint in full._'] + _ls[_de:])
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
         f"All {npr:,} WA prescribers with 2024 Part D claims are records in the bundle's data (stream partd_prescriber_2024).</p>",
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
         f"<p class=\"note\">{len(ow)} rows for {len({r['fields']['ASSOCIATE ID - OWNER'] for r in ow})} people at {len({r['entity_id'] for r in ow})} active WA psychiatric hospitals, "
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
              f"<p class=\"note\">{len(nl_held)} same-name pairs are left out of this public edition. In each, a WA prescriber's first and last name equal an owner-file "
              "individual's, but no official ID ties the two records, so a same name is the only piece of evidence. They are kept, labeled shared_detail_not_identity, "
              "in the admin and agency edition. A pair moves here only if an official ID ties the two records; no finding uses them.</p>"]
    if nl:
      w += ["<h2>Same-name leads: not shown to be the same person</h2>",
          f"<p class=\"note\">{len(nl)} pairs where a WA prescriber's first and last name equal an owner-file individual's and the owner's PAC ID has no row in the Medicare provider enrollment file, "
          "so no NPI can be compared. A same name is not proof of the same person. These are leads to check, labeled shared_detail_not_identity; no finding uses them.</p>",
          '<table><tr><th>NPI</th><th>Prescriber (Part D)</th><th>Owner-file hospitals and roles</th><th>Record</th></tr>']
      for r in nl:
        f = r['fields']
        w.append(f"<tr><td>{html.escape(f['Prscrbr_NPI'])}</td><td>{html.escape(f['Prscrbr_First_Name'] + ' ' + f['Prscrbr_Last_Org_Name'])}</td>"
                 f"<td>{html.escape(f['Hospitals and roles in the owner file'])}</td><td><span class=\"tok\">[R:{r['record_id'][:12]}]</span></td></tr>")
      w.append('</table>')
    parts.append('\n'.join(w))
# Directory spine rows (a treatment directory listing and a roster hospital share a street address key): printed in the
# admin and agency edition; the public edition says how many are held and why. A listing itself stays public either way.
_spp = os.path.join(B, 'data', 'spine.json')
_dir = [s for s in json.load(open(_spp, encoding='utf-8')) if s.get('spine_id') == 'directory'] if os.path.exists(_spp) else []
if _dir:
    _rid = {r['record_id']: r for r in recs}
    _hn = {r['entity_id']: r['fields']['FAC_NAME'] for r in recs if r['stream'] in ('cms_pos_psych_hospital', 'cms_pos_psych_unit_hospital')}
    _dh = [s for s in _dir if EDITION == 'public' and s.get('visibility') == 'admin']
    _ds = sorted((s for s in _dir if s not in _dh), key=lambda s: (s['key_value'], s['record_id']))
    w = ["<h1>Appendix. Treatment directory listings that share a street address with a roster hospital</h1>"]
    if _dh:
        w.append(f"<p class=\"note\">{len(_dh)} address matches between a SAMHSA directory listing and a roster hospital are left out of this public edition. "
                 "A shared street address is a shared detail, not identity: SAMHSA publishes no facility ID, so nothing ties a listing to a hospital. "
                 "They are kept, labeled shared_detail_not_identity, in the admin and agency edition, and count toward no total. The listings themselves are printed in the record above.</p>")
    if _ds:
        w += [f"<p class=\"note\">{len(_ds)} address matches. The listing's street line 1 and city give the same address key as the hospital's street address and city in the CMS Provider of Services file "
              "(the key is described in the prescriber section). A shared street address is a shared detail, not identity: SAMHSA publishes no facility ID, so nothing ties a listing to a hospital. "
              "Labeled shared_detail_not_identity; counted in no total; no finding uses them.</p>",
              '<table><tr><th>Listing (as self-reported to SAMHSA)</th><th>City</th><th>Roster hospital (POS name, CCN)</th><th>Label</th><th>Record</th></tr>']
        for s in _ds:
            f = _rid[s['record_id']]['fields']
            nm = ' / '.join(x for x in (f.get('name1', ''), f.get('name2', '')) if x)
            w.append(f"<tr><td>{html.escape(nm)}</td><td>{html.escape(f.get('city', ''))}</td><td>{html.escape(_hn.get(s['key_value'], ''))} ({html.escape(s['key_value'])})</td>"
                     f"<td>{html.escape(s['label'])}</td><td><span class=\"tok\">[R:{s['record_id'][:12]}]</span></td></tr>")
        w.append('</table>')
    parts.append('\n'.join(w))
_nl_all = sum(1 for r in recs if r['stream'] == 'prescriber_owner_name_match' and r['record_id'] in ADMIN_R)
_nq = len(_q)
_nd_adm = sum(1 for s in _dir if s.get('visibility') == 'admin')
if EDITION == 'public':
    _ed = (f"<p class='edition'><b>Public edition.</b> Items the bundle marks admin are left out, because each rests on a single piece of evidence: "
           f"{_nl_all:,} same-name leads (a WA prescriber and an owner-file individual who share a first and last name, with no official ID tying them), "
           + (f"{_nd_adm:,} address matches between a treatment directory listing and a roster hospital (a shared street address, with no facility ID tying them), " if _nd_adm else '')
           + (f"{len(ADMIN_F):,} {'finding that rests' if len(ADMIN_F) == 1 else 'findings that rest'} on a single record, " if ADMIN_F else '')
           + f"and {len(ADMIN_Q):,} of the bundle's {_nq:,} quoted passages (passages read only by OCR from a scanned image, which can't be checked word for word). "
           f"Each place is marked with a count{(' (' + str(len(HELD_LINES)) + ' report lines)') if HELD_LINES else ''}. They are kept, labeled, in the admin and agency edition, and an item moves into this edition "
           "once it rests on more than one piece of evidence: an official ID, or a checkable copy. Everything else in the record is the same in both editions.</p>")
else:
    _ed = (f"<p class='edition'><b>Admin and agency edition.</b> This edition keeps the items the bundle marks admin: {_nl_all:,} same-name leads"
           + (f", {_nd_adm:,} directory address matches" if _nd_adm else '')
           + (f", {len(ADMIN_F):,} {'finding that rests' if len(ADMIN_F) == 1 else 'findings that rest'} on a single record" if ADMIN_F else '')
           + f", labeled shared_detail_not_identity, and {len(ADMIN_Q):,} of the bundle's {_nq:,} quoted passages read only by OCR, labeled \"OCR, not checkable\". "
           "The public edition leaves them out and marks their places. Everything else in the record is the same in both editions.</p>")
import datetime as _dt
_idx_p = os.path.join(B, 'data', 'slim_index.json')
_idx = json.load(open(_idx_p, encoding='utf-8')) if os.path.exists(_idx_p) else {}
_T = {x['id']: x['value'] for x in _idx.get('totals', [])}
def _n(v): return f'{v:,}' if isinstance(v, int) else str(v)
_short = []
if 'T29' in _T and 'T03' in _T and 'T28' in _T:
    _short.append(f"{_n(_T['T29'][2])} Washington hospitals have Medicare-certified inpatient psychiatric beds: {_n(_T['T29'][0])} psychiatric hospitals with {_n(_T['T03'])} beds, "
                  f"and {_n(_T['T29'][1])} general hospitals with {_n(_T['T28'][1])} psychiatric unit beds (T29, T03, T28).")
if 'T31' in _T and 'T32' in _T:
    _short.append(f"CMS's hospital inspection file (QCOR) holds {_n(_T['T31'][2])} citations at {_n(_T['T31'][3])} Washington psychiatric hospitals; "
                  f"{_n(_T['T32'][0])} of them are restraint or seclusion citations, at {_n(_T['T32'][1])} hospitals (T31, T32).")
if 'T53' in _T:
    _short.append(f"All {_n(_T['T53'][0])} Washington prescribers with 2024 Medicare Part D claims are named as CMS publishes them (T53)."
                  + (f" {_n(_T['T61'][1])} of them are on the current federal exclusion list, joined by NPI only (T61)." if 'T61' in _T else ''))
if 'T57' in _T:
    _short.append(f"CMS's owner file names {_n(_T['T57'][1])} people (owners, directors, officers and managing employees) at the {_n(_T['T57'][2])} active psychiatric hospitals, as CMS lists them (T57).")
_scope = (f"The {_n(_idx['facility_total'])} Washington hospitals with Medicare-certified inpatient psychiatric beds (CMS certification numbers), national counts beside them, "
          "and every Washington prescriber with 2024 Medicare Part D claims (NPI)") if _idx.get('facility_total') else html.escape(TITLE)
_l01 = open(os.path.join(B, 'report', '01-record.md'), encoding='utf-8').read().split('\n')
_src = next((l.strip('_ ') for l in _l01 if l.startswith('_')), '')
_src = _src.split('beside it. ', 1)[-1].split(' Each count', 1)[0] if _src else ''
_edname = 'Public edition' if EDITION == 'public' else 'Admin and agency edition'

# Plain-words synopsis on the cover (Alexander, 2026-12-20), in the shared pattern of every slice: what the record is, the system it
# looks at and who runs it, where the facts come from, how to read it. One paragraph; numbers only from sealed totals.
_streams = {r['stream'] for r in recs}
_wa_lists = [x for x, k in (("state licensing counts", 'wa_doh_credential_counts'), ("the federal treatment directory", 'samhsa_findtreatment_wa_mh'),
             ("the state's reports on people waiting in jail for court-ordered competency evaluations", 'dshs_trueblood_totals'),
             ("the reports of Disability Rights Washington, the state's protection and advocacy agency", 'drw_report')) if k in _streams]
_syn = ''
if 'T29' in _T:
    _syn = (f"This is a collection of public records about the {_n(_T['T29'][2])} places in Washington where Medicare pays for inpatient mental health care: "
            "psychiatric hospitals, and general hospitals with a psychiatric unit, with national counts beside them. "
            "The federal government (CMS) sets the rules these hospitals must follow, sends inspectors to check them, and publishes who owns them. "
            "This record lays those government files side by side with the other Washington lists that could be reached"
            + ((": " + ', '.join(_wa_lists[:-1]) + (', and ' if len(_wa_lists) > 1 else '') + _wa_lists[-1]) if _wa_lists else '') + ". "
            "It also names every Washington prescriber paid by Medicare's drug program in 2024, checked against the federal list of people barred from federal health programs. "
            "Every fact comes from a public file and points back to it. Nothing here is an opinion, a score or a ranking. "
            "Where a fact needs information the public files don't hold, it is marked \u201ccandidate\u201d, and what is missing is said.")
_synh = ("<h2>What this is</h2><p class='synopsis'>" + _syn + "</p>") if _syn else ''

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
parts.append('<h1>Sources</h1><p class="note">Every document the bundle carries, as listed in its document index, in file-name order. The fingerprint is the '
             'sha256 of the file; the record and the reports cite each document by the first twelve characters of it.</p>'
             '<table class="src"><tr><th>File</th><th>From</th><th>Where to get it</th><th>Release</th><th>Fingerprint (sha256)</th></tr>'
             + ''.join(f"<tr><td>{html.escape(d['file_name'])}</td><td>{html.escape(d.get('source_party') or '')}</td><td class='url'>{html.escape(d.get('source_url') or '')}</td><td>{html.escape(str(d.get('release') or ''))}</td>"
                       f"<td class='mono'>{d['doc_id']}</td></tr>" for d in sorted(_DOCS, key=lambda d: (d['file_name'], d['doc_id'])))
             + '</table>')
_man = json.load(open(os.path.join(B, 'manifest.json'), encoding='utf-8'))
_bld = _man.get('builder') or {}
parts.append('<h2>How to check this yourself</h2><ol>'
             f'<li>Get the {len(_DOCS)} source files listed above, each from the address in its Where to get it column (the address the document index gives), and check that each matches its fingerprint.</li>'
             f"<li>Run the bundle builder ({html.escape(str(_bld.get('builder_id', '')))}, version {html.escape(str(_bld.get('builder_version', '')))}, sha256 "
             f"{html.escape(str(_bld.get('builder_sha256', ''))[:16])}…) on them. It must produce the same seal, byte for byte.</li>"
             '<li>Run the shared checker on the bundle. All twelve end checks must pass. The answer-key grades for this bundle sit in the files beside it; '
             'this view does not restate them, so they cannot go stale.</li></ol>'
             f'<p class="note">Made from sealed bundle {seal}. This readable view is not part of the seal.</p>')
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
