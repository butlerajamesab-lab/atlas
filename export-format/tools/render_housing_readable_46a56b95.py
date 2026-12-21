#!/usr/bin/env python3
"""Readable PDF of a sealed housing bundle (any state), in the layout of the elder-care v24 readable edition.

Alexander, 2026-12-20 18:31 UTC, about the WA elder-care v24 edition: "All lanes should be like this." This version follows
it section by section (key WA v0.4 packet_format P01-P12, written and committed before this file):

  cover ('What this is', 'In short', edition box) -> the sealed synopsis with its codes as small grey codes ->
  Summary: what this record shows -> How to read this -> The record in numbers -> The findings at a glance and How each
  label is given -> one page per finding (statement, the law it is measured against, what the files can't show, and the
  owners, agents, properties or awards it names, with source rows) -> The vectors side by side (from the sealed
  data/cross_vector.json: what the view can't show, coverage, the overlap grid, property by property) -> What is missing,
  and what it holds back -> Sources (each file's full sha256) -> How to check this yourself.

Every fact printed is read from the sealed files; nothing is computed here that the seal does not hold, apart from
grouping a finding's own records by the entity they name and counting records per year for complaint findings.
The earlier renderer (render_housing_readable_c4df2082.py), which printed the four markdown reports, is kept unchanged.

Editions (Alexander's call, 2026-12-19): 'public' leaves out every item the bundle marks visibility=admin (an address or
name two files share, with no official ID tying them) and says in each place what it left out and why; 'admin' (the admin
and agency edition, the default) prints them, labeled shared detail, not identity. Writes the PDF and an .html beside it.
Needs node with the playwright package. Usage: python3 -I render_housing_readable.py <bundle_dir> <out.pdf> [public|admin]
"""
import collections, datetime, html, json, os, re, subprocess, sys

B, OUT = sys.argv[1], sys.argv[2]
EDITION = sys.argv[3] if len(sys.argv) > 3 else 'admin'
assert EDITION in ('public', 'admin'), EDITION
PUB = EDITION == 'public'
J = lambda *p: json.load(open(os.path.join(B, *p), encoding='utf-8'))
man = J('manifest.json')
TITLE = man['bundle']
ST = (man.get('scope') or {}).get('state', '')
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
D = J('data', 'documents.json')
Q = {q['quote_id']: q for q in J('data', 'quotes.json')}
LAW = {x['quote_id']: x for x in J('data', 'law.json')}
RECS = J('data', 'records.json')
R = {r['record_id']: r for r in RECS}
F = J('data', 'findings.json')
G = J('data', 'gaps.json')
_cvp = os.path.join(B, 'data', 'cross_vector.json')
CV = json.load(open(_cvp, encoding='utf-8')) if os.path.exists(_cvp) else []
_rsp = os.path.join(B, 'data', 'records_spine.json')
ADMIN_R = {r['record_id'] for r in RECS if r.get('visibility') == 'admin'} | (
    {r['record_id'] for r in J('data', 'records_spine.json') if r.get('visibility') == 'admin'} if os.path.exists(_rsp) else set())
ADMIN_Q = {q for q, x in Q.items() if x.get('visibility') == 'admin'}
ADMIN_F = {f['finding_id'] for f in F if f.get('visibility') == 'admin'}
# added for the national v2 slices (2026-12-20): an admin-only finding is held back either because it rests on a single record
# (Alexander's single-evidence rule) or because it rests on address or name text alone; each is described by its own reason.
# Before this, every held finding was described as resting on address text, which was wrong for the single-record score-59 findings.
SINGLE_F = {f['finding_id'] for f in F if f.get('visibility') == 'admin' and f.get('visibility_reason') == 'single_record'}
NAMEONLY_F = ADMIN_F - SINGLE_F
T = {t['id']: t for t in man['totals']}
TV = {k: t['value'] for k, t in T.items()}
e = lambda s: html.escape(str(s), quote=False)
code = lambda kind, i: f"{kind}:{i[:12]}"
cite = lambda *cs: "<span class='cite'>" + ' '.join(cs) + "</span>"
n = lambda v: f'{v:,}' if isinstance(v, int) else str(v)
plural = lambda k, one, many: f"{n(k)} {one if k == 1 else many}"

KIND = {'documented_anomaly': 'documented anomaly', 'documented_contradiction': 'record contradicts a quoted rule',
        'accountability_gap': 'accountability gap', 'legislative_gap': 'legislative gap'}
STATUS = {'found': 'Present in the bundle', 'candidate': 'Candidate'}
TITLES = [('score_30_or_less_contract_and_money_after', 'Scored 30 or less: the contract and the federal money after', '30 or less'),
          ('scores_at_59_unit_rule_not_public', 'Scores of exactly 59: the unit rule behind them is not published', 'Score of 59'),
          ('federal_location_field_misplaces_', "Federal award records whose location field names another state", 'Award location field'),
          ('owner_portfolio_by_participant_id', 'Owners holding two or more properties, by HUD owner ID', 'Owners, 2+ properties'),
          ('management_agent_reach_by_participant_id', 'Management agents running two or more properties, by HUD agent ID', 'Agents, 2+ properties'),
          ('seattle_landlord_tenant_records_at_hud_addresses', 'Seattle landlord and tenant code records at HUD property addresses (address text only)', 'Seattle code records'),
          ('mh_landlord_complaints_without_community_registry', 'Manufactured-home landlord complaints, with no community registry to tie them to', 'MH complaints'),
          ('mortgage_complaints_and_lending_counts', 'Mortgage complaints and home loan counts', 'Mortgage counts')]


def tinfo(d):
    for i, (k, t, s) in enumerate(TITLES):
        if d.split('.')[-1].startswith(k):
            return i, t, s
    return 99, d, d


ORDER = sorted(F, key=lambda f: (tinfo(f['definition_id'])[0], f['definition_id']))
SHOWN = [f for f in ORDER if not (PUB and f['finding_id'] in ADMIN_F)]
HELD_F = [f for f in ORDER if PUB and f['finding_id'] in ADMIN_F]
TITLE_OF = {f['finding_id']: tinfo(f['definition_id'])[1] for f in F}
SHORT_OF = {f['finding_id']: tinfo(f['definition_id'])[2] for f in F}
HELD_PLACES = collections.Counter()   # what the public edition left out, by place

H = ['@@COVER@@']

# ── the sealed synopsis, with its codes as small grey codes (key v0.4 restates v0.3: v24 prints them) ──────────────
TOK = re.compile(r'\s*\[([QRLFDGC]):([0-9A-Za-z_.\-]+)\]')


def admin_line(line):
    for kind, v in re.findall(r'\[([QRF]):([0-9a-f]+)\]', line):
        pool = ADMIN_R if kind == 'R' else (ADMIN_Q if kind == 'Q' else ADMIN_F)
        if any(a.startswith(v) for a in pool):
            return True
    return False


_synp = os.path.join(B, 'report', '00-synopsis.md')
if os.path.exists(_synp):
    out, ul, held, tb = [], False, 0, None
    held_single = 0   # held lines that cite a finding held back because it rests on a single record (national v2)
    ci = lambda t: TOK.sub(lambda m: f" <span class='cite'>{m.group(1)}:{m.group(2)}</span>", e(t))
    cells = lambda l: [c.strip() for c in l.strip().strip('|').split('|')]
    for ln in open(_synp, encoding='utf-8').read().splitlines():
        if PUB and admin_line(ln):
            held += 1
            if any(fid.startswith(v) for v in re.findall(r'\[F:([0-9a-f]+)\]', ln) for fid in SINGLE_F):
                held_single += 1
            continue
        # a table in the sealed synopsis is printed whole, every cell and code (the first draft of this layout skipped it; caught by
        # the national v2 grading, 2026-12-20)
        if ln.strip().startswith('|'):
            if tb is None:
                tb = [f"<table class='syntab'><tr>" + ''.join(f'<th>{ci(c)}</th>' for c in cells(ln)) + '</tr>']
            elif not re.fullmatch(r'\|?(\s*:?-+:?\s*\|)+\s*:?-*:?\s*', ln.strip()):
                tb.append('<tr>' + ''.join(f'<td>{ci(c)}</td>' for c in cells(ln)) + '</tr>')
            continue
        if tb is not None:
            out.append(''.join(tb) + '</table>'); tb = None
        if ln.startswith('- '):
            if not ul:
                out.append('<ul>'); ul = True
            out.append(f'<li>{ci(ln[2:])}</li>'); continue
        if ul:
            out.append('</ul>'); ul = False
        if ln.startswith('### '):
            out.append(f'<h4>{e(ln[4:])}</h4>')
        elif ln.startswith('## '):
            out.append(f'<h3>{e(ln[3:])}</h3>')
        elif ln.startswith('# '):
            out.append(f"<h2 class='syn'>{e(ln[2:])}</h2>")
        elif ln.startswith('_') and ln.endswith('_'):
            out.append(f"<p class='lead'>{e(ln[1:-1])}</p>")
        elif ln.strip():
            out.append(f'<p>{ci(ln)}</p>')
    if ul:
        out.append('</ul>')
    if tb is not None:
        out.append(''.join(tb) + '</table>')
    if held:
        HELD_PLACES['synopsis lines'] += held
        _why = ('because each rests on address or name text alone' if not held_single else
                'because each rests on a single record' if held_single == held else 'because each rests on a single record or on address or name text alone')
        out.append(f"<p class='nocopy'>{plural(held, 'line is', 'lines are')} left out of this public edition here, {_why}. They are kept in the admin and agency edition.</p>")
    H.append("<div class='synopsis'>" + '\n'.join(out) + "<p class='note'>This synopsis is sealed in the bundle as report/00-synopsis.md. The small grey codes point to the exact document, record, finding or gap each line rests on.</p></div>")

# ── summary, how to read, the record in numbers ───────────────────────────────────────────────────────────────────────
streams = {r['stream'] for r in RECS}
beside = []
if 'lihtc_project' in streams: beside.append('federal tax-credit housing')
if 'usaspending_award' in streams: beside.append('the federal award records tied to their contracts')
if 'seattle_rental_registration' in streams or 'seattle_code_landlord_tenant' in streams: beside.append("Seattle's rental and code records")
if 'wa_ag_complaint' in streams: beside.append("the Attorney General's complaints against landlords and lenders")
if 'cfpb_mortgage_complaint' in streams or 'hmda_action_count' in streams: beside.append('federal mortgage complaint and home loan counts')
_bes = (', '.join(beside[:-1]) + (', and ' if len(beside) > 1 else '') + beside[-1]) if beside else 'nothing else yet'
H.append("<div class='finding'><h2>Summary: what this record shows</h2>"
         f"<p class='lead'>This is the public record on the {n(TV.get('T01', ''))} rental properties in {e(STNAME)} that hold a HUD rent assistance contract, laid side by side with {e(_bes)}. "
         "Nothing here is an opinion, a score or a ranking of ours: each line is a count from the sealed files, and the small grey code after it names where it comes from. "
         "\"Candidate\" means a field the definition needs is not in public files, so it is a lead, not a conclusion.</p>"
         f"<p><b>What it can't show.</b> {plural(len(G), 'gap is', 'gaps are')} listed at the end, each with what it holds back. The largest: county parcel and sale records, "
         "eviction filings, and the inspection details behind HUD's scores are not in any file this bundle could read.</p>"
         "<p><b>Where to look.</b> The findings follow one per page, each with the law it is measured against where one applies, the owners, agents, properties or awards it names, "
         "and the source rows. Then: the vectors side by side, property by property; what is missing; the sources with their fingerprints; and how to check every number yourself.</p></div>")
H.append("<h2>How to read this</h2><ul>"
         "<li><b>Present in the bundle</b> (status \"found\") means every field the definition needs is in the files and the count was recomputed from the records. It does not mean anything was proven about an owner or a property. "
         "<b>Candidate</b> means computed, but a stand-in or a missing field is involved, so it is a lead, not a finding to send. The rule that gave each finding its label is printed in \"How each label is given\".</li>"
         "<li>Each finding also carries a <b>kind</b>. Here every finding is a documented anomaly: records set side by side, with no rule claimed to be broken. The kind sits beside the status; it never replaces it.</li>"
         "<li><b>What these files can't show</b> is listed under every finding. Nothing here says why something happened, or that anyone broke the law.</li>"
         "<li><b>HUD's published score</b> is HUD's own inspection number, printed as HUD lists it with its protocol and date. It is HUD's, never ours, and it never orders a list.</li>"
         "<li><b>Shared detail, not identity</b>: two records that share only an address or a name are not treated as the same property or owner. Such matches print only in the admin and agency edition.</li>"
         "<li>The small grey codes are the source links: D = document, R = record, Q = quoted passage, F = finding, G = gap. Each points to an exact row or passage inside the sealed bundle.</li>"
         "<li>No score, rating, rank or confidence number of ours appears anywhere.</li></ul>")


def fmt_total(t):
    v = t['value']
    if isinstance(v, dict):
        return ' / '.join(f"{k.replace('_', ' ')} {n(x)}" for k, x in v.items())
    if isinstance(v, list):
        return ' / '.join(n(x) for x in v)
    return n(v)


LAB = {'with_contract_rows': "contract rows on HUD's contract file", 'with_inspection_row': "a row on HUD's multifamily inspection file",
       'with_owner_participant_id': 'an owner participant ID', 'with_agent_participant_id': 'a management agent participant ID',
       'with_award_record_by_contract_number': 'an award record found by contract number (FY2025 search window)',
       'with_tax_credit_address_match_shared_detail': 'a tax-credit project at the same address text (shared detail, not identity)',
       'with_seattle_landlord_tenant_address_match_shared_detail': 'a Seattle LandLord/Tenant code record at the same address text (shared detail, not identity)'}
H.append("<h2>The record in numbers</h2><table class='numbers'><tr><th>What</th><th class='num'>Count</th><th>Unit</th><th>Source</th></tr>")
for t in man['totals']:
    unit = ' / '.join(t['count_unit']) if isinstance(t['count_unit'], list) else t['count_unit']
    v = fmt_total(t)
    wh = e(t['what'])
    if isinstance(t['value'], dict) and 'properties' in t['value']:
        # T24: the property count in the count column, each kind of linked record under the description (also in the vectors section)
        v = n(t['value']['properties'])
        wh += "<br><span class='breakdown'>" + e('; '.join(f"{LAB.get(k, k.replace('_', ' '))}: {n(x)}" for k, x in t['value'].items() if k != 'properties')) + '</span>'
    H.append(f"<tr data-total='{t['id']}'><td>{t['id']}. {wh}</td><td class='num'{' style=\"white-space:normal;max-width:2.4in\"' if len(v) > 40 else ''}>{e(v)}</td>"
             f"<td>{e(unit)}</td><td class='cite'>{' '.join(code('D', d) for d in t['doc_ids'])}</td></tr>")
H.append('</table>')

H.append("<h2>The findings at a glance</h2><table class='glance'><tr><th>Finding</th><th class='num'>How many</th><th>Unit</th><th>Status</th><th>Kind</th></tr>")
for f in SHOWN:
    H.append(f"<tr data-glance='{e(f['definition_id'])}'><td>{e(TITLE_OF[f['finding_id']])}</td><td class='num'>{n(f['count'])}</td><td>{e(f['count_unit'])}</td><td>{e(STATUS[f['status']])}</td>"
             f"<td>{e(', '.join(KIND[k] for k in f['kinds']))}</td></tr>")
H.append('</table>')
if HELD_F:
    HELD_PLACES['findings'] += len(HELD_F)
    _hs = [f for f in HELD_F if f['finding_id'] in SINGLE_F]
    _hn = [f for f in HELD_F if f['finding_id'] not in SINGLE_F]
    if _hn and not _hs:
        H.append(f"<p class='nocopy'>{plural(len(HELD_F), 'finding is', 'findings are')} held back from this public edition ({e('; '.join(TITLE_OF[f['finding_id']] for f in HELD_F))}), "
                 "because each rests on address text alone, with no official ID tying the records. They are kept, labeled shared detail, not identity, in the admin and agency edition.</p>")
    else:
        _parts = [f"{plural(len(_hs), 'finding rests', 'findings rest')} on a single record ({e('; '.join(TITLE_OF[f['finding_id']] for f in _hs))})"]
        if _hn:
            _parts.append(f"{plural(len(_hn), 'finding rests', 'findings rest')} on address text alone, with no official ID tying the records ({e('; '.join(TITLE_OF[f['finding_id']] for f in _hn))})")
        H.append(f"<p class='nocopy'>Held back from this public edition: {'; '.join(_parts)}. A single piece of evidence stays behind the admin gate; "
                 "it is kept, labeled, in the admin and agency edition.</p>")
H.append("<h3>How each label is given</h3><table><tr><th>Finding</th><th>Kind, and the rule for it</th><th>Status, and the rule for it</th></tr>")
for f in SHOWN:
    H.append(f"<tr><td>{e(TITLE_OF[f['finding_id']])}</td><td><b>{e(', '.join(KIND[k] for k in f['kinds']))}</b>: {e(f['label_rule']['kind'])}</td>"
             f"<td><b>{e(f['status'])}</b>: {e(f['label_rule']['status'])}</td></tr>")
H.append('</table>')

# ── one page per finding ───────────────────────────────────────────────────────────────────────────────────────────
PROPS = {r['fields']['property_id']: r['fields'] for r in RECS if r['stream'] == 'hud_mf_property'}
pdesc = lambda p: (f"{PROPS[p]['property_name_text']} ({PROPS[p]['city_name_text']})" if p in PROPS else p)
money = lambda x: f"${float(x or 0):,.0f}"


def srcs(rids):
    rids = sorted(rids)
    return ' '.join(code('R', r) for r in rids[:6]) + (f' +{len(rids) - 6} more rows' if len(rids) > 6 else '')


def ent_table(f, head, cols, rows):
    """rows: list of (cells, record_ids); data-rows is the row count the key checks."""
    out = [f"<h3>{e(head)} ({len(rows)})</h3><table class='ents' data-finding='{f['definition_id']}' data-rows='{len(rows)}'><tr>"
           + ''.join(f'<th>{e(c)}</th>' for c in cols) + '<th>Source rows</th></tr>']
    for cells, rids in rows:
        out.append('<tr>' + ''.join(f"<td{' class=rec' if i == len(cells) - 1 else ''}>{c}</td>" for i, c in enumerate(cells))
                   + f"<td class='cite'>{srcs(rids)}</td></tr>")
    return out + ['</table>']


def by_year(rids, field):
    c = collections.Counter(str(R[r]['fields'].get(field, ''))[:4] or 'blank' for r in rids)
    return sorted(c.items())


def entities(f):
    d = f['definition_id'].split('.')[-1]
    rs = [R[r] for r in f['record_ids']]
    if d.startswith('score_30_or_less'):
        byp = collections.defaultdict(list)
        for r in rs:
            byp[r['fields'].get('property_id') or r['fields'].get('PROPERTY_ID')].append(r)
        rows = []
        for p in sorted(byp, key=int):
            lines = []
            for r in sorted(byp[p], key=lambda r: (r['stream'], r['fields'].get('action_date', ''))):
                fl = r['fields']
                if r['stream'] == 'hud_mf_inspection':
                    lines.append(f"HUD's published score {e(fl['HUD_PUBLISHED_POINTS'])}, {e(fl['INSPECTION_PROTOCOL'])} inspection {e(fl['INSPECTION_ID'])} on {e(fl['INSPECTION_DATE'])}")
                elif r['stream'] == 'hud_mf_contract':
                    lines.append(f"contract {e(fl['contract_number'])} ({e(fl['program_type_name'])}, {e(fl['assisted_units_count'])} assisted units), {e(fl['tracs_status_name'])}, "
                                 f"current term {e(fl['tracs_effective_date'])} to {e(fl['tracs_current_expiration_date'])}")
                elif r['stream'] == 'usaspending_transaction':
                    lines.append(f"obligation {money(fl['federal_action_obligation'])} on award {e(fl['award_id'])}, action date {e(fl['action_date'])} ({e(fl.get('action_type_description', ''))})")
            rows.append(([e(p), e(pdesc(p)), '<br>'.join(lines)], [r['record_id'] for r in byp[p]]))
        return ent_table(f, 'Properties', ['Property ID', 'Property, as HUD lists it', 'What the record shows'], rows)
    if d.startswith('scores_at_59'):
        rows = []
        for r in sorted(rs, key=lambda r: (r['stream'], r['fields'].get('PROPERTY_ID') or r['fields'].get('DEVELOPMENT_ID'))):
            fl = r['fields']
            if r['stream'] == 'hud_mf_inspection':
                i, nm = fl['PROPERTY_ID'], f"{fl['PROPERTY_NAME']} ({fl['CITY']})"
                where = "on HUD's Section 8 property file" if i in PROPS else "not on HUD's Section 8 property file (a multifamily property without a Section 8 contract row)"
            else:
                i, nm = fl['DEVELOPMENT_ID'], f"{fl['DEVELOPMENT_NAME']} ({fl['CITY']}), public housing agency {fl['PHA_NAME']}"
                where = 'a public housing development (no HUD property ID)'
            rows.append(([e(i), e(nm), f"HUD's published score {e(fl['HUD_PUBLISHED_POINTS'])}, {e(fl['INSPECTION_PROTOCOL'])} inspection {e(fl['INSPECTION_ID'])} on {e(fl['INSPECTION_DATE'])}; {e(where)}"],
                         [r['record_id']]))
        return ent_table(f, 'Properties and developments', ['HUD property or development ID', 'Name, as HUD lists it', 'What the record shows'], rows)
    if d.startswith('federal_location_field_misplaces'):
        byp = collections.defaultdict(list)
        for r in rs:
            byp[r['fields']['property_id']].append(r)
        rows = []
        for p in sorted(byp, key=int):
            lines = [f"award {e(r['fields']['Award ID'])} on contract {e(r['fields']['contract_number'])}: place-of-performance code {e(r['fields']['Place of Performance State Code'])}, "
                     f"obligation {money(r['fields']['Award Amount'])}, recipient as listed {e(r['fields']['Recipient Name'])}"
                     for r in sorted(byp[p], key=lambda r: r['fields']['Award ID'])]
            rows.append(([e(p), e(pdesc(p)), '<br>'.join(lines)], [r['record_id'] for r in byp[p]]))
        return ent_table(f, 'Properties', ['Property ID', 'Property, as HUD lists it', "Award records (Award ID begins with the property's contract number)"], rows)
    if d.startswith('owner_portfolio') or d.startswith('management_agent_reach'):
        own = d.startswith('owner')
        idf = 'owner_participant_id' if own else 'mgmt_agent_participant_id'
        byo = collections.defaultdict(list)
        for r in rs:
            byo[r['fields'][idf]].append(r)
        rows = []
        for k in sorted(byo, key=int):
            fl = byo[k][0]['fields']
            nm = (fl['owner_organization_name'] or fl['owner_individual_full_name']) if own else (fl['mgmt_agent_org_name'] or fl['mgmt_agent_full_name'])
            typ = fl['owner_company_type' if own else 'mgmt_agent_company_type'] or 'type not given'
            ps = sorted({r['fields']['property_id'] for r in byo[k]}, key=int)
            rows.append(([e(k), f"{e(nm)}<br><span class='note'>{e(typ)}; {e(fl['owner_city_name' if own else 'mgmt_agent_city_name'])}</span>",
                          f"{plural(len(ps), 'property', 'properties')}: " + '; '.join(f"{e(p)} {e(pdesc(p))}" for p in ps)], [r['record_id'] for r in byo[k]]))
        return ent_table(f, 'Owners' if own else 'Management agents',
                         ['Owner participant ID' if own else 'Agent participant ID', 'Owner, as HUD lists it' if own else 'Management agent, as HUD lists it',
                          'Properties held' if own else 'Properties run'], rows)
    if d.startswith('seattle_landlord_tenant'):
        rows = []
        for r in sorted(rs, key=lambda r: (r['fields']['address_text'], r['fields']['city_text'])):
            fl = r['fields']
            rows.append(([e(fl['address_text'] + ', ' + fl['city_text']), '; '.join(f"{e(p)} {e(pdesc(p))}" for p in fl['hud_property_ids']),
                          f"{plural(len(fl['seattle_code_recordnums']), 'Seattle LandLord/Tenant code record', 'Seattle LandLord/Tenant code records')} at the same address text "
                          f"(shared detail, not identity)"], [r['record_id']]))
        return ent_table(f, 'Addresses', ['Address text', 'HUD properties at it', 'What the record shows'], rows)
    # complaint and count findings: summary counts by source and year, never a row per complaint or complainant
    out = ["<h3>Summary counts</h3><p class='note'>Counts only. The businesses and companies complained about are named in the sealed records; complainants and applicants are never carried.</p>"]
    groups = collections.defaultdict(list)
    for r in rs:
        groups[r['stream']].append(r['record_id'])
    lab = {'wa_ag_complaint': ("Attorney General complaints, by year opened", 'openedyear'),
           'cfpb_mortgage_complaint': ('CFPB mortgage complaints, by year received', 'Date received')}
    for s_, ids in sorted(groups.items()):
        nm, fld = lab.get(s_, (s_, ''))
        if s_ == 'wa_ag_complaint' and d.startswith('mortgage'):
            nm = 'Attorney General complaints in the Mortgage Lending category, by year opened'
        yrs = by_year(ids, fld) if fld else []
        out.append(f"<table class='counts' data-finding='{f['definition_id']}'><tr><th>{e(nm)}</th><th class='num'>Records</th></tr>"
                   + ''.join(f"<tr><td>{e(y)}</td><td class='num'>{n(c)}</td></tr>" for y, c in yrs)
                   + f"<tr><td><b>All years</b></td><td class='num'><b>{n(len(ids))}</b></td></tr></table>")
    if f.get('business_ids'):
        out.append(f"<p>{n(f['business_ids'])} distinct business IDs are named in these complaints, as the Attorney General's file lists them.</p>")
    if f.get('values'):
        out.append("<table><tr><th>Value, as the finding states it</th><th class='num'>Count</th></tr>"
                   + ''.join(f"<tr><td>{e(k.replace('_', ' '))}</td><td class='num'>{n(v)}</td></tr>" for k, v in f['values'].items()) + '</table>')
    return out


for f in SHOWN:
    H.append(f"<div class='finding' data-definition='{f['definition_id']}'><h2>{e(TITLE_OF[f['finding_id']])}</h2>")
    H.append(f"<p><span class='tag'>{e(STATUS[f['status']])}</span><span class='tag'>{e(', '.join(KIND[k] for k in f['kinds']))}</span>"
             + (("<span class='tag adm'>admin only: rests on a single record</span>" if f['finding_id'] in SINGLE_F else
                 "<span class='tag adm'>admin only: shared detail, not identity</span>") if f['finding_id'] in ADMIN_F else '') + '</p>')
    H.append(f"<p class='lead'>{e(f['statement'])} {cite(code('F', f['finding_id']))}</p>")
    if f['law_quote_ids']:
        H.append('<h3>What the law says</h3>')
        for q in f['law_quote_ids']:
            H.append(f"<div class='law'>“{e(Q[q]['quote_text'])}”<br><span class='note'>{e(LAW[q]['cite'] if q in LAW else Q[q]['location'])}, "
                     f"{e(Q[q]['location'])}; {e(LAW[q]['read_on'] if q in LAW else '')}</span> {cite(code('Q', q))}</div>")
    else:
        H.append("<p class='note'>This finding sets records side by side. It states no rule and quotes none.</p>")
    if f.get('guidance_quote_ids'):
        H.append('<h3>Other passages quoted</h3>')
        for q in f['guidance_quote_ids']:
            H.append(f"<div class='law'>“{e(Q[q]['quote_text'])}”<br><span class='note'>{e(Q[q]['location'])}</span> {cite(code('Q', q))}</div>")
    H.append("<h3>What these files can't show</h3><ul>" + ''.join(f'<li>{e(x)}</li>' for x in f['not_shown']) + '</ul>')
    H += entities(f)
    H.append('</div>')

# ── the vectors side by side (sealed data/cross_vector.json) ─────────────────────────────────────────────────────────
if CV:
    H.append("<div class='finding vectors'><h2>The vectors side by side</h2>")
    H.append(f"<p class='lead'>Each {e(STNAME)} property on HUD's Section 8 file, with what every source says about it, set next to each other: its contracts, HUD's published score, "
             "who owns and runs it as HUD lists them, and the federal award records found by its contract numbers. Nothing here is added together into one number for a property, "
             "and a property's findings are named, never counted. Where two findings share properties, the number of shared properties is given.</p>")
    ns = next(x for x in CV if x['view'] == 'not_shown')
    H.append("<h3>What this view can't show</h3><ul class='cvns'>" + ''.join(f'<li>{e(x)}</li>' for x in ns['not_shown']) + '</ul>')
    t24 = TV.get('T24', {})
    H.append(f"<h3>How many of the {n(t24.get('properties', ''))} properties each source covers</h3><table class='coverage'><tr><th>Source</th><th class='num'>Properties</th></tr>"
             + ''.join(f"<tr data-key='{k}' data-count='{v}'><td>{e(LAB.get(k, k))}</td><td class='num'>{n(v)}</td></tr>" for k, v in t24.items() if k != 'properties')
             + f"</table><p class='note'>From total T24. {cite(*(code('D', d) for d in T['T24']['doc_ids']))}</p>")
    sets = {x['finding_id']: x for x in CV if x['view'] == 'finding_property_set'}
    grid = [f['finding_id'] for f in SHOWN if f['finding_id'] in sets]
    ov = {tuple(sorted(x['finding_ids'])): x['properties_in_both'] for x in CV if x['view'] == 'finding_overlap'}
    H.append("<h3>Properties that sit in two findings at once</h3><p class='note'>Each box is the number of properties in both the row finding and the column finding. "
             "The shaded diagonal is the finding's own number of properties: for the owner and agent findings, the properties those owners hold or agents run; for the "
             "score-of-59 finding, multifamily properties only, since public housing developments carry no HUD property ID.</p>"
             "<table class='grid'><tr><th></th>" + ''.join(f"<th class='vh'>{e(SHORT_OF[a])}</th>" for a in grid) + '</tr>')
    for a in grid:
        H.append(f"<tr><th>{e(SHORT_OF[a])}</th>" + ''.join(f"<td class='num diag' data-pair='{a[:12]}|{a[:12]}'>{sets[a]['properties']}</td>" if a == b2 else
                                                         f"<td class='num' data-pair='{min(a, b2)[:12]}|{max(a, b2)[:12]}'>{ov[tuple(sorted((a, b2)))]}</td>" for b2 in grid) + '</tr>')
    H.append('</table>')
    held_pairs = [x for x in CV if x['view'] == 'finding_overlap' and set(x['finding_ids']) & ADMIN_F] if PUB else []
    if held_pairs:
        HELD_PLACES['grid boxes'] += len(held_pairs)
        _why = ('which rests on address text alone' if not (ADMIN_F & SINGLE_F) else
                'which rests on a single record' if not NAMEONLY_F else 'each resting on a single record or on address text alone')
        H.append(f"<p class='nocopy'>{plural(len(held_pairs), 'box is', 'boxes are')} left out of this public edition: the pairs with the finding held back above, {_why}.</p>")
    if ns.get('findings_touching_no_property'):
        H.append(f"<p class='note'>Not in the grid: {e('; '.join(tinfo(d)[1] for d in ns['findings_touching_no_property']))}. Their records carry no HUD property ID.</p>")
    rows = [x for x in CV if x['view'] == 'property']
    sd_cols = [] if (PUB or not rows) else [c['field'] for c in rows[0]['cells'] if c['visibility'] == 'admin']
    H.append("<h3 class='newpage'>Property by property</h3><p class='note'>One row per property, in property ID order, never by score. A dash means the source holds nothing for that property; "
             "the reason is in data/cross_vector.json inside the sealed bundle, with the source rows for every cell. Award amounts are obligations, not money paid out."
             + (" The address columns are shared detail, not identity: an address two files share is not proof they describe the same property." if sd_cols else
                " The address-only columns are left out of this public edition.") + "</p>")
    SDH = {"tax-credit projects at the same address text (LIHTC hud_id)": 'Tax-credit projects, same address text',
           'Seattle LandLord/Tenant code records at the same address text (count of recordnum)': 'Seattle code records, same address text'}
    H.append("<table class='props'><tr><th>Property ID</th><th>Property, as HUD lists it</th><th>Contracts (assisted units)</th><th>HUD's published score (protocol, date)</th>"
             "<th>Owner, as HUD lists it</th><th>Management agent, as HUD lists it</th><th>Award records (obligated)</th>"
             + ''.join(f'<th>{e(SDH.get(c, c))}</th>' for c in sd_cols) + '<th>In findings</th></tr>')
    if PUB and rows:
        HELD_PLACES['address cells'] += sum(1 for x in rows for c in x['cells'] if c['visibility'] == 'admin' and c['record_ids'])

    def cv(x, start):
        return next((c for c in x['cells'] if c['field'].startswith(start)), None)

    dash = '–'
    for x in rows:
        con, un, sc, ow, ag, aw, am = (cv(x, k) for k in ("Section 8 contracts", 'assisted units', "HUD's published score", 'owner participant', 'management agent participant',
                                                          'USAspending award records', 'award amounts'))
        tds = [e(x['property_id']), e(f"{x['name_as_listed']} ({x['city']})"),
               (e(', '.join(con['value'])) + f" ({n(un['value'])})") if con['record_ids'] else dash,
               e(sc['value']) if sc['record_ids'] else dash, e(ow['value']) if ow['record_ids'] else dash, e(ag['value']) if ag['record_ids'] else dash,
               (f"{len(aw['value'])} ({money(am['value'])})") if aw['record_ids'] else dash]
        for c in sd_cols:
            cc = cv(x, c)
            tds.append(e(', '.join(cc['value']) if isinstance(cc['value'], list) else n(cc['value'])) if cc['record_ids'] else dash)
        inf = [SHORT_OF[f] for f in x['finding_ids'] if not (PUB and f in ADMIN_F)]
        H.append(f"<tr data-pid='{e(x['property_id'])}'>" + ''.join(f'<td>{t}</td>' for t in tds) + f"<td>{e('; '.join(inf))}</td></tr>")
    H.append('</table></div>')

# ── gaps, sources, how to check ───────────────────────────────────────────────────────────────────────────────────────
H.append("<div class='finding'><h2>What is missing, and what it holds back</h2><ul>")
for g in sorted(G, key=lambda g: (g['gap_type'], g['required_item'])):
    blocks = [('a finding held back from this edition' if (PUB and x in ADMIN_F) else TITLE_OF[x]) if x in TITLE_OF else x for x in g['blocks']]
    H.append(f"<li data-gap='{g['gap_id'][:12]}'><b>{e(g['required_item'])}.</b> <i>Needed for:</i> {e(g['why_required'])}. <i>Holds back:</i> {e('; '.join(blocks))}."
             + (f" <i>Usually comes from:</i> {e(g['where_it_usually_comes_from'])}." if g['where_it_usually_comes_from'] else '') + f" {cite(code('G', g['gap_id']))}</li>")
H.append('</ul><p>No contradictions are recorded. A contradiction needs passages from two different documents that conflict; none were found.</p>')
H.append("<h2>Sources</h2><table class='sources'><tr><th>File</th><th>From</th><th>Release</th><th>Fingerprint (sha256)</th></tr>")
for d_ in sorted(D, key=lambda x: x['file_name']):
    H.append(f"<tr><td>{e(d_['file_name'])}</td><td>{e(d_['source_party'])}</td><td>{e(d_['release'])}</td><td class='mono'>{d_['doc_id']}</td></tr>")
H.append('</table>')
H.append("<h2>How to check this yourself</h2><ol>"
         f"<li>Get the {len(D)} source files listed above (each from its address, or from the lane that made it); each must match its fingerprint.</li>"
         "<li>Run the bundle builder on them. It must produce the same seal, byte for byte.</li>"
         "<li>Run the checker. All twelve end checks must pass. The answer-key grade for this bundle is in its grade file beside it; this view does not restate it, so it cannot go stale.</li></ol>"
         f"<p class='note'>Made from sealed bundle {seal}. This readable view is not part of the seal.</p></div>")

# ── cover: sealed totals only ────────────────────────────────────────────────────────────────────────────────────────
syn = (f"This is a collection of public records about the {n(TV.get('T01', ''))} rental properties in {STNAME} that hold a HUD rent assistance contract"
       + (', set beside ' + _bes if beside else '') + '. '
       "HUD pays part of the rent in these homes, inspects them and lists who owns each one. "
       "This record names those owners by HUD's own ID and follows the federal money by contract number. "
       "Every fact comes from a government file and points back to it. Nothing here is an opinion, a score or a ranking. "
       "Tenants and people who complained are never named.")
short = []
if 'T01' in TV and 'T04' in TV:
    o = TV['T04']
    short.append(f"{n(TV['T01'])} {STNAME} properties hold a HUD rent assistance contract. HUD's own owner ID names {n(o[0])} owners; "
                 f"{n(o[1])} of them own two or more of these properties, {n(o[2])} in all (T01, T04).")
if 'T07' in TV and 'T08' in TV:
    short.append(f"HUD's published inspection file holds {n(TV['T07'])} inspections of {STNAME} multifamily properties, with HUD's score printed as HUD lists it. "
                 f"{n(TV['T08'])} {'property is' if TV['T08'] == 1 else 'properties are'} at or below 30, where HUD's rule sends a property for enforcement review (T07, T08).")
if TV.get('T13'):
    short.append("Federal money was obligated on that property's contract after the inspection, and the contract was renewed. HUD's rule lets routine business "
                 "continue during the review: a fact on the record, not a finding of wrongdoing (T13)." if TV['T13'] == 1 else
                 f"For the {n(TV['T13'])} properties at or below 30 on the Section 8 file, their contracts and the federal obligations dated after each inspection are listed inside (T13).")
if 'T15' in TV:
    short.append(f"The federal tax-credit database lists {n(TV['T15'])} {STNAME} projects (T15).")
if 'T17' in TV and 'T18' in TV:
    short.append(f"Seattle lists {n(TV['T17'])} rental registrations and {n(TV['T18'])} housing code records about landlord and tenant matters (T17, T18).")
if 'T20' in TV:
    a = TV['T20']
    short.append(f"The Attorney General's complaint file holds {n(a[0])} complaints against residential landlords, {n(a[1])} against manufactured-home landlords "
                 f"and {n(a[2])} against mortgage lenders (T20).")
if 'T22' in TV and 'T23' in TV:
    short.append(f"The federal consumer bureau (CFPB) lists {n(TV['T22'])} mortgage complaints about {STNAME}, and lenders reported {n(TV['T23'])} home loan "
                 "applications there for 2025 (T22, T23).")
l01 = open(os.path.join(B, 'report', '01-record.md'), encoding='utf-8').read().split('\n')
src = next((l.strip('_ ') for l in l01 if l.startswith('_')), '')
src = src.split('. Each count', 1)[0] + '.' if src else ''
src = re.sub(r'^Housing in [^,]+, [^.]*?\. ', '', src)
edname = 'Public edition' if PUB else 'Admin and agency edition'
nar, naf = len({r['record_id'] for r in RECS if r.get('visibility') == 'admin'}), len(ADMIN_F)
if PUB and not (naf or nar):
    edp = ("<p class='edition'><b>Public edition.</b> Nothing in this bundle rests on one piece of evidence alone (an address or a name two government files share, "
           "with no official ID tying them), so nothing is left out. The two editions are the same.</p>")
elif PUB and SINGLE_F:
    # added for the national v2 slices: a finding held back because it rests on a single record is not "of that kind" (address text)
    _lo = [f"{plural(len(SINGLE_F), 'finding', 'findings')} that {'rests' if len(SINGLE_F) == 1 else 'rest'} on a single record, with the grid boxes that include {'it' if len(SINGLE_F) == 1 else 'them'}"]
    if NAMEONLY_F:
        _lo.append(f"{plural(len(NAMEONLY_F), 'finding', 'findings')} that {'rests' if len(NAMEONLY_F) == 1 else 'rest'} on address text alone, with the grid boxes that include {'it' if len(NAMEONLY_F) == 1 else 'them'}")
    if nar:
        _lo.append(f"the {plural(nar, 'record', 'records')} that share only an address or a name with another government file, with no official ID tying them, and the address columns that rest on them")
    edp = (f"<p class='edition'><b>Public edition.</b> This edition leaves out anything that rests on one piece of evidence alone. Left out: {'; and '.join(_lo)}. "
           "Each place says so. They are kept, labeled, in the admin and agency edition. Everything else is the same in both editions.</p>")
elif PUB:
    _lo = (f"{plural(naf, 'finding', 'findings')} and the {plural(nar, 'record', 'records')} of that kind, with the grid boxes and address columns that rest on them"
           if naf else f"the {plural(nar, 'record', 'records')} of that kind, with the address columns that rest on them")
    edp = (f"<p class='edition'><b>Public edition.</b> This edition leaves out anything that rests on one piece of evidence: an address or a name two government files share, "
           f"with no official ID tying them. Left out: {_lo}; each place says so. They are kept, labeled shared detail, not identity, in the admin and agency edition. "
           "Everything else is the same in both editions.</p>")
elif SINGLE_F:
    _kp = [f"{plural(len(SINGLE_F), 'finding', 'findings')} that {'rests' if len(SINGLE_F) == 1 else 'rest'} on a single record, labeled admin only: rests on a single record"]
    if NAMEONLY_F or nar:
        _kp.append(f"{plural(len(NAMEONLY_F), 'finding', 'findings') + ' and ' if NAMEONLY_F else ''}{plural(nar, 'record', 'records')} that rest on an address or a name "
                   "two government files share, with no official ID tying them, labeled shared detail, not identity: each a lead to check, not proof of the same owner or place")
    edp = (f"<p class='edition'><b>Admin and agency edition.</b> This edition keeps what the public edition leaves out: {'; and '.join(_kp)}. "
           "The public edition leaves them out and marks their places. Everything else is the same in both editions.</p>")
else:
    edp = (f"<p class='edition'><b>Admin and agency edition.</b> This edition keeps, labeled shared detail, not identity, the {plural(naf, 'finding', 'findings')} and "
           f"{plural(nar, 'record', 'records')} that rest on an address or a name two government files share, with no official ID tying them: each a lead to check, "
           "not proof of the same owner or place. The public edition leaves them out and marks their places. Everything else is the same in both editions.</p>")
cover = ("<div class='cover'>"
         "<p class='kicker'>Luminari export · readable view of a sealed bundle</p>"
         f"<div class='ctitle'>{e(TITLE)}</div>"
         f"<p class='sub'>{edname}</p>"
         "<table class='covermeta'>"
         f"<tr><th>Scope</th><td>{e(STNAME)}: the {n(TV.get('T01', ''))} properties on HUD's Section 8 property file, with national counts beside them, "
         "and the state and city records that could be reached</td></tr>"
         f"<tr><th>Data as of</th><td>{e(src)} Each source is listed at the end with its fingerprint.</td></tr>"
         f"<tr><th>This view made</th><td>{datetime.datetime.now(datetime.timezone.utc).date().isoformat()}</td></tr>"
         f"<tr><th>Edition</th><td>{edname}</td></tr>"
         f"<tr><th>Seal</th><td class='mono'>{seal}</td></tr>"
         "<tr><th>Status</th><td>Draft. Not a notice. Nothing has been sent.</td></tr>"
         "</table>"
         "<h2>What this is</h2><p class='synopsis'>" + e(syn) + "</p>"
         + (("<h2>In short</h2><ul>" + ''.join(f"<li>{e(x)}</li>" for x in short) + "</ul>") if short else '')
         + "<p class='note'>Facts side by side, from public records. No scores, star ratings or rankings of ours. Tenants, residents, applicants and people who complained "
         "are never named. The seal above identifies the exact sealed bundle this view was made from; anyone holding the bundle can rebuild it and must get the same seal.</p>"
         + "</div>" + edp)
# The edition box opens page 2, right above the sealed synopsis (key v0.4 P02), so the cover stays one page.
H = [x.replace('@@COVER@@', cover) for x in H]

css = """@page { size: Letter; margin: 0.6in 0.55in; }
body { font-family: 'DejaVu Sans', Arial, sans-serif; font-size: 9.4pt; line-height: 1.36; color: #1b1f24; }
h2 { font-size: 13pt; margin: 14pt 0 5pt; color: #2b4a6f; border-bottom: 1.2px solid #2b4a6f; padding-bottom: 2pt; }
h3 { font-size: 10.5pt; margin: 10pt 0 3pt; color: #2b4a6f; } h4 { font-size: 9.6pt; margin: 8pt 0 2pt; }
.finding { page-break-before: always; } .synopsis h2.syn { font-size: 13pt; } .synopsis { page-break-before: avoid; }
ul { margin: 2pt 0 6pt 14pt; padding: 0; } li { margin: 0 0 3pt; }
.cite { font-size: 6.8pt; color: #7a8591; white-space: nowrap; } td.cite { white-space: normal; word-break: break-all; }
p.note, span.note { color: #555; font-style: italic; } p.lead { font-size: 9.8pt; }
.nocopy { border-left: 2px solid #9a6b1f; padding-left: 6pt; color: #5a4a2a; font-size: 8.6pt; }
.tag { display: inline-block; border: 1px solid #9fb0c2; border-radius: 3px; padding: 0 4pt; margin-right: 4pt; font-size: 7.6pt; color: #2b4a6f; }
.tag.adm { border-color: #9a6b1f; color: #9a6b1f; }
.law { border-left: 3px solid #2b4a6f; background: #f4f7fa; padding: 3pt 6pt; margin: 3pt 0 6pt; font-size: 8.8pt; }
table { border-collapse: collapse; width: 100%; font-size: 7.6pt; margin: 4pt 0 8pt; }
th, td { border: 1px solid #c9d1da; padding: 2pt 3pt; vertical-align: top; text-align: left; }
th { background: #eef2f6; } td.num, th.num { text-align: right; white-space: nowrap; }
table.props { font-size: 6.4pt; } table.props td { padding: 1pt 2pt; }
table.grid td { text-align: center; } table.grid td.diag { background: #e3e9f0; font-weight: 700; } table.grid th.vh { font-size: 6.8pt; }
.edition { border: 1px solid #9a6b1f; background: #fbf8f2; padding: 4pt 7pt; font-size: 8pt; margin: 4pt 0 0; }
.cover { page-break-after: always; } h3.newpage { page-break-before: always; }
.ctitle { font-size: 17pt; font-weight: 700; color: #2b4a6f; margin: 6pt 0; line-height: 1.2; }
.kicker { color: #5b6773; font-size: 9pt; letter-spacing: .5pt; text-transform: uppercase; margin: 0; }
.sub { font-size: 13pt; color: #9a6b1f; margin: 0 0 8pt; font-weight: 600; }
.covermeta th { width: 22%; background: #f6f8fa; } .covermeta td, .covermeta th { font-size: 8.8pt; padding: 2pt 5pt; }
.mono { font-family: monospace; font-size: 7.4pt; word-break: break-all; }
.cover h2 { margin: 6pt 0 2pt; border: 0; } .cover .note { font-size: 8.5pt; } .cover li { font-size: 8.8pt; margin: 0 0 1.5pt; }
p.synopsis { font-size: 9.8pt; line-height: 1.38; margin: 0 0 4pt; }
.breakdown { font-size: 6.8pt; color: #4a5560; }
table.syntab { font-size: 6.8pt; } table.syntab td, table.syntab th { padding: 1pt 2pt; }
"""
doc = (f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>{e(TITLE)}</title><style>{css}</style></head><body>'
       + '\n'.join(H) + '</body></html>')
hp = OUT[:-4] + '.html'
open(hp, 'w', encoding='utf-8').write(doc)
footer = (f'<div style="font-size:7px;width:100%;text-align:center;color:#777">{e(edname)} · Draft, not a notice · seal {seal[:16]} · '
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
print(OUT, dict(HELD_PLACES) if PUB else '')
