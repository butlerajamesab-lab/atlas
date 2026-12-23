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

Exclusions and federal court cases (bundle builder 0.6.0, key WA v0.5 packet_format v0_5 and entity tables v0_5): five finding pages
after the earlier ones (f9 to f13, titles as the key gives them), T30 under T24 in the vectors coverage table, an exclusions column
in the property table, and two name columns (admin only). A bundle without that layer renders exactly as before.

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
          ('mortgage_complaints_and_lending_counts', 'Mortgage complaints and home loan counts', 'Mortgage counts'),
          ('hud_excluded_firms_on_exclusion_list', 'Firms HUD has excluded, on the federal exclusion list', 'Excluded firms'),
          ('federal_443_civil_rights_cases', 'Federal civil rights cases over housing or public accommodation (nature of suit 443)', '443 cases'),
          ('federal_443_cases_brought_by_united_states', 'Nature-of-suit 443 cases the United States brought', '443 cases, US'),
          ('hud_owner_agent_names_equal_443_defendants', 'HUD owners and agents whose names match a defendant in those cases (name only)', 'Name = 443 defendant'),
          ('hud_owner_agent_names_equal_excluded_firms', 'HUD owners and agents whose names match an excluded firm (name only)', 'Name = excluded firm'),
          # key v0.6 (King County land and owners): the nine titles are the key's own, in its order
          ('king_county_apartment_complexes_with_exempt_tax_account', 'King County apartment complexes with a tax account listed as exempt', 'Exempt tax account'),
          ('king_county_sales_marked_corporate_affiliates', 'Sales the assessor marks as between corporate affiliates', 'Affiliate sales'),
          ('king_county_bulk_portfolio_sales', 'Sales the assessor marks as bulk portfolio sales', 'Bulk sales'),
          ('king_county_distress_sales', 'Bankruptcy, forced, sheriff, short and foreclosure sales of rental housing', 'Distress sales'),
          ('king_county_buyer_names_on_two_or_more_parcels', 'Buyer names that are the latest recorded buyer of two or more parcels (name only)', 'Buyer name, 2+ parcels'),
          ('king_county_tax_bills_sent_to_one_address', 'Parcels whose tax bills go to one mailing address (address only)', 'One tax mailing address'),
          ('king_county_parcels_at_hud_property_addresses', 'County parcels at the address of a HUD property (address only)', 'County parcel, same address'),
          ('seattle_landlord_tenant_records_at_king_county_complex_addresses', 'Seattle code records at the address of an apartment complex (address only)', 'Seattle code, complex address'),
          ('king_county_park_names_equal_ag_mh_landlord_business_names', 'Mobile home park names that match a business in an Attorney General complaint (name only)', 'Park name = AG business'),
          # key v0.7 (the people the records name): the two titles are the key's own, after f22 in the order f23, f24
          ('king_county_people_named_as_latest_buyer_of_two_or_more_parcels', 'Names not read as organizations that are the latest recorded buyer of two or more parcels (name only)', 'Name not read as an organization, 2+ parcels'),
          ('seattle_contact_names_on_two_or_more_registrations', 'Registered property contact names on two or more Seattle registrations (name only)', 'Contact name, 2+ registrations')]

# key US_HOUSING_CITY_CODE v0.6 (2026-12-23): city code records at HUD addresses, when the manifest carries a city layer. Printed only then,
# so a bundle without the layer renders exactly as before.
CITYL = man.get('city_code_layer') or {}
CITY_OF = {'nyc': 'New York City', 'chi': 'Chicago', 'la': 'Los Angeles', 'sf': 'San Francisco', 'bos': 'Boston', 'phl': 'Philadelphia', 'aus': 'Austin', 'cin': 'Cincinnati',
           'cle': 'Cleveland', 'col': 'Columbus', 'pit': 'Pittsburgh', 'det': 'Detroit', 'ind': 'Indianapolis', 'lou': 'Louisville', 'stl': 'St. Louis'}   # the second line: key v0.8
for _c, _n in CITY_OF.items() if CITYL else ():
    TITLES += [(f'city_code_records_at_properties_{_c}', f'{_n} code records at HUD-assisted properties', f'{_n} code records'),
               (f'city_code_open_violations_{_c}', f'{_n} code violations still open at HUD-assisted properties', f'{_n} open violations')]
    if _c == 'col':   # a case is not a violation
        TITLES.append(('city_code_open_cases_col', 'Columbus code cases still open at HUD-assisted properties', 'Columbus open cases'))
    if _c == 'nyc':
        TITLES.append(('city_code_open_class_c_violations_nyc', 'Open violations New York City calls immediately hazardous (class C)', 'NYC open class C'))
    TITLES += [(f'city_code_records_at_public_housing_{_c}', f'{_n} code records at public housing', f'{_n} public housing'),
               (f'city_code_address_text_only_{_c}', f'{_n} code records matched by address text only', f'{_n} address text only')]


# key US_HOUSING_INSPECTION_HISTORY v0.2 (2026-12-23): up to three inspections per property, when the manifest carries that layer. Printed only then.
HISTL = man.get('inspection_history_layer') or {}
if HISTL:
    TITLES += [('two_successive_scores_under_60', "HUD's published score under 60 on the two latest inspections", 'Two under 60'),
               ('latest_december_score_30_or_less', "Latest score 30 or less in HUD's file dated December 1, 2026", 'December 30 or less'),
               ('life_threatening_letter_on_two_or_more_inspections', "HUD's life-threatening mark on two or more inspections", 'Letter c, 2+')]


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
# key v0.6 (2026-12-21): a county land layer, when the manifest carries one. Every county wording below is printed only then, so a
# bundle without the layer renders exactly as before (proved on the fourth Washington version, both editions byte for byte).
CL = man.get('county_layer') or {}
COUNTY = bool(CL)
# key v0.7 (2026-12-21): the people the records name, when the manifest carries a names layer. Every names wording below is printed only
# then, so a bundle without the layer renders exactly as before.
NL = man.get('names_layer') or {}
NAMES = bool(NL)
NW = lambda before, after: after if NAMES else before
CNAME = (CL.get('county') or '').split(',')[0]
CFIPS = CL.get('county_fips', '')
_oc = re.match(r'The (other \d+ [A-Za-z ]+ counties) are a named gap', CL.get('other_counties', ''))
OTHERC = ('the ' + _oc.group(1)) if _oc else 'the other counties'
if COUNTY: beside.append(f"{CNAME}'s assessor records on apartment complexes, mobile home parks and their sales")
HAS_SAM = any(d_['file_name'].startswith('SAM_Exclusions_Public_Extract') for d_ in D)
EXC = NAMEC = False
HAS_FJC = any(d_['file_name'] == 'fjc_idb_civil_nos443.tsv' for d_ in D)
WIDE = HAS_SAM or HAS_FJC   # the new layer's columns and cover line: a compact property table and cover text, so both fit
if CITYL: beside.append((lambda c: ', '.join(c[:-1]) + ' and ' + c[-1] if len(c) > 1 else c[0])(list(CITYL['cities'])) + ' code records at the same addresses')
if HAS_SAM or HAS_FJC: beside.append('federal exclusions and court cases' if HAS_SAM and HAS_FJC else ('federal exclusions' if HAS_SAM else 'federal court cases'))
_bes = (', '.join(beside[:-1]) + (', and ' if len(beside) > 1 else '') + beside[-1]) if beside else 'nothing else yet'
H.append("<div class='finding'><h2>Summary: what this record shows</h2>"
         f"<p class='lead'>This is the public record on the {n(TV.get('T01', ''))} rental properties in {e(STNAME)} that hold a HUD rent assistance contract, laid side by side with {e(_bes)}. "
         "Nothing here is an opinion, a score or a ranking of ours: each line is a count from the sealed files, and the small grey code after it names where it comes from. "
         "\"Candidate\" means a field the definition needs is not in public files, so it is a lead, not a conclusion.</p>"
         f"<p><b>What it can't show.</b> {plural(len(G), 'gap is', 'gaps are')} listed at the end, each with what it holds back. "
         + (f"The largest: only {e(CNAME)}'s parcel and sale records are held ({e(OTHERC)} are a named gap); eviction filings and the inspection details behind HUD's scores "
            "are not in any file this bundle could read.</p>" if COUNTY else
            "The largest: county parcel and sale records, "
            "eviction filings, and the inspection details behind HUD's scores are not in any file this bundle could read.</p>") +
         "<p><b>Where to look.</b> The findings follow one per page, each with the law it is measured against where one applies, the owners, agents, properties or awards it names, "
         "and the source rows. Then: the vectors side by side, property by property; what is missing; the sources with their fingerprints; and how to check every number yourself.</p></div>")
H.append("<h2>How to read this</h2><ul>"
         "<li><b>Present in the bundle</b> (status \"found\") means every field the definition needs is in the files and the count was recomputed from the records. It does not mean anything was proven about an owner or a property. "
         "<b>Candidate</b> means computed, but a stand-in or a missing field is involved, so it is a lead, not a finding to send. The rule that gave each finding its label is printed in \"How each label is given\".</li>"
         "<li>Each finding also carries a <b>kind</b>. Here every finding is a documented anomaly: records set side by side, with no rule claimed to be broken. The kind sits beside the status; it never replaces it.</li>"
         "<li><b>What these files can't show</b> is listed under every finding. Nothing here says why something happened, or that anyone broke the law.</li>"
         "<li><b>HUD's published score</b> is HUD's own inspection number, printed as HUD lists it with its protocol and date. It is HUD's, never ours, and it never orders a list.</li>"
         "<li><b>Shared detail, not identity</b>: two records that share only an address or a name are not treated as the same property or owner. Such matches print only in the admin and agency edition.</li>"
         + (f"<li><b>Latest recorded buyer</b> is the buyer on the newest deed record the {e(CNAME)} assessor's sale file holds for a parcel. It is what the file records, and it is not printed as who holds the parcel today. "
            + NW("A buyer or seller is named only when it is an organization; people on deeds are counted, never named.</li>",
               "These pages print a buyer or seller when the organization rule reads it as an organization. Any other party on a deed record of rental housing (a "
               "person, a trust, an estate, or an organization the rule does not recognize) is named in the sealed records under the deed rule: see People the "
               "records name.</li>") if COUNTY else '') +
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
       'with_seattle_landlord_tenant_address_match_shared_detail': 'a Seattle LandLord/Tenant code record at the same address text (shared detail, not identity)',
       'with_award_recipient_uei_on_exclusion_list': "an award recipient UEI on SAM.gov's current exclusion list",
       'with_owner_or_agent_name_equal_excluded_firm_shared_detail': "an owner or agent name the same as an excluded firm's (shared detail, not identity)",
       'with_owner_or_agent_name_equal_court_defendant_shared_detail': "an owner or agent name the same as a 443 court defendant's (shared detail, not identity)"}
H.append("<h2>The record in numbers</h2><table class='numbers'><tr><th>What</th><th class='num'>Count</th><th>Unit</th><th>Source</th></tr>")
for t in man['totals']:
    if PUB and t.get('visibility') == 'admin':
        HELD_PLACES['counts'] += 1
        continue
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
if HELD_PLACES['counts']:
    H.append(f"<p class='nocopy' data-held-counts='{HELD_PLACES['counts']}'>{plural(HELD_PLACES['counts'], 'count is', 'counts are')} left out of this public edition "
             f"({e(', '.join(t['id'] for t in man['totals'] if t.get('visibility') == 'admin'))}): each counts items kept only in the admin and agency edition, "
             "because they rest on " + ("name or address text alone" if CITYL else "name text alone") + " or on one row of one file.</p>")

H.append("<h2>The findings at a glance</h2><table class='glance'><tr><th>Finding</th><th class='num'>How many</th><th>Unit</th><th>Status</th><th>Kind</th></tr>")
for f in SHOWN:
    H.append(f"<tr data-glance='{e(f['definition_id'])}'><td>{e(TITLE_OF[f['finding_id']])}</td><td class='num'>{n(f['count'])}</td><td>{e(f['count_unit'])}</td><td>{e(STATUS[f['status']])}</td>"
             f"<td>{e(', '.join(KIND[k] for k in f['kinds']))}</td></tr>")
H.append('</table>')
if HELD_F:
    HELD_PLACES['findings'] += len(HELD_F)
    _hs = [f for f in HELD_F if f['finding_id'] in SINGLE_F]
    _hn = [f for f in HELD_F if f['finding_id'] not in SINGLE_F]
    if _hn and not _hs and COUNTY:
        H.append(f"<p class='nocopy'>{plural(len(HELD_F), 'finding is', 'findings are')} held back from this public edition ({e('; '.join(TITLE_OF[f['finding_id']] for f in HELD_F))}), "
                 "because each rests on address or name text alone, with no official ID tying the records. They are kept, labeled shared detail, not identity, in the admin and agency edition.</p>")
    elif _hn and not _hs:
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


def counts_table(f, part, head, col, rows):
    """Summary counts with a row hook (key v0.6): rows are (key, label, count); data-k carries the sealed key."""
    return [f"<table class='counts' data-finding='{f['definition_id']}' data-part='{part}'><tr><th>{e(head)}</th><th class='num'>{e(col)}</th></tr>"
            + ''.join(f"<tr data-k='{html.escape(str(k), quote=True)}'><td>{e(lab)}</td><td class='num'>{n(c)}</td></tr>" for k, lab, c in rows) + '</table>']


MARKS = {'bankruptcy_receiver_or_trustee': "assessor's warning: bankruptcy, receiver or trustee", 'sheriff_or_tax_sale': "assessor's warning: sheriff or tax sale",
         'forced_sale': "assessor's warning: forced sale", 'short_sale': "assessor's warning: short sale", 'sale_reason_foreclosure': 'sale reason: Foreclosure'}


def county_entities(f, d, rs):
    """Key v0.6 pages (expected_entity_tables.rules_v0_6). Everything printed is in the sealed finding or its sealed records."""
    fd = lambda r: r['fields']
    plist = lambda ps, k=10: ', '.join(e(x) for x in ps[:k]) + (f' and {n(len(ps) - k)} more' if len(ps) > k else '')
    _nc, _nc1 = NW('not carried', 'not read as an organization: see People the records name'), NW(', not carried', ' not read as an organization: see People the records name')
    orgs = lambda names, left: (('; '.join(e(x) for x in names) + (f" <span class='note'>(and {plural(left, 'party', 'parties')} {_nc})</span>" if left else '')) if names else
                                (f"<span class='note'>{plural(left, 'party', 'parties')}{_nc1}</span>" if left else "<span class='note'>blank on the county's row</span>"))
    if d.endswith('apartment_complexes_with_exempt_tax_account'):
        dist = {fd(r)['parcel_number']: fd(r)['district_name'] for r in rs if r['stream'] == 'county_apartment_complex'}
        byd = collections.defaultdict(list)
        for r in rs:
            byd[dist.get(fd(r)['parcel_number'])].append(r['record_id'])
        rows = [([e(k), n(v['complexes']), n(v['units']), n(v['exempt_account_rows'])], byd.get(k, [])) for k, v in sorted(f['district_table'].items())]
        out = ent_table(f, 'City districts, as the county lists them', ['City district', 'Complexes with an exempt account', 'Their units', 'Exempt account rows'], rows)
        out.append("<p class='note'>One row per city district, never a row per complex. The complexes and their account rows are in the sealed records.</p>")
        out += counts_table(f, 'reason', "The county's reason code on the exempt rows (the county's own words for each code are quoted above)", 'Complexes',
                            [(k, k, v) for k, v in f['by_reason_on_exempt_rows'].items()])
        out += counts_table(f, 'present_use', "The assessor's present-use class, as the county writes it (the class names are the assessor's labels, not HUD's)", 'Complexes',
                            [(k, k, v) for k, v in f['by_present_use'].items()])
        return out
    if d.endswith('sales_marked_corporate_affiliates') or d.endswith('king_county_distress_sales'):
        out = ["<h3>Summary counts</h3><p class='note'>Counts only, never a row per sale. A sale is counted once, by its excise tax number, however many parcels it covers. "
               f"Of these sales, {n(f['sales_price_above_0'])} carry a price above 0 and {n(f['sales_with_a_kept_organization_buyer'])} have a buyer that is an organization.</p>"]
        if 'by_mark' in f:
            out += counts_table(f, 'mark', 'Sales by mark (a sale can carry more than one)', 'Sales', [(k, MARKS.get(k, k.replace('_', ' ')), v) for k, v in f['by_mark'].items()])
        out += counts_table(f, 'year', 'Sales by year of the document date', 'Sales', [(k, k, v) for k, v in f['by_year'].items()])
        return out
    if d.endswith('bulk_portfolio_sales'):
        byx = collections.defaultdict(list)
        for r in rs:
            byx[fd(r)['excise_tax_number']].append(r['record_id'])
        rows = [([e(x['excise_tax_number']), e(x['document_date']), f"${x['sale_price']:,}",
                  plist(x['roster_parcels']) + f" <span class='note'>({plural(x['parcels_on_the_sale_in_the_whole_file'], 'parcel', 'parcels')} on the sale in the whole file)</span>",
                  orgs(x['buyer_organizations_as_recorded'], x['buyer_parties_not_carried']), orgs(x['seller_organizations_as_recorded'], x['seller_parties_not_carried'])],
                 byx.get(x['excise_tax_number'], [])) for x in f['sales']]
        out = ent_table(f, 'Sales, in excise tax number order', ['Excise tax number', 'Document date', 'Price, once per sale', f'Roster parcels (county {CFIPS})',
                                                               'Buyer organizations, as recorded', 'Seller organizations, as recorded'], rows)
        out.append("<p class='note'>The price is the sale's, printed once: a sale that covers several parcels repeats its price on each of the county's rows, so prices are never added up over rows. "
                   + NW("A party that is not an organization is counted, never named.</p>",
                        "A party the organization rule does not read as an organization is not printed in this table: where the deed rule names it, it is a sealed record of its own.</p>"))
        out += counts_table(f, 'year', 'Sales by year of the document date', 'Sales', [(k, k, v) for k, v in f['by_year'].items()])
        return out
    if d.endswith('buyer_names_on_two_or_more_parcels'):
        rows = [([e(fd(r)['name_text']), f"{plural(fd(r)['parcels'], 'parcel', 'parcels')}: {plist(fd(r)['parcel_numbers'])}", n(fd(r)['complex_units'])], [r['record_id']])
                for r in sorted(rs, key=lambda r: fd(r)['name_text'])]
        return ent_table(f, 'Buyer names (shared detail, not identity)', ['Name (exact-name rule)', f'Parcels where it is the latest recorded buyer (county {CFIPS})', 'Units in those complexes'], rows)
    if d.endswith('people_named_as_latest_buyer_of_two_or_more_parcels'):
        g = sorted((r for r in rs if r['stream'] == 'county_buyer_person_name_group'), key=lambda r: fd(r)['name_text'])
        rows = [([e('; '.join(fd(r)['names_as_recorded'])), f"{plural(fd(r)['parcels'], 'parcel', 'parcels')}: {plist(fd(r)['parcel_numbers'])}", n(fd(r)['complex_units'])], [r['record_id']])
                for r in g]
        out = ent_table(f, 'Names, as recorded (shared detail, not identity)', ['Name, as the county recorded it', f'Parcels where it is the latest recorded buyer (county {CFIPS})',
                                                                              'Units in those complexes'], rows)
        out.append("<p class='note'>One row per name, in name order. The first 10 parcel numbers of a name are printed; the rest are in its sealed record. A name is text on a deed "
                   "record: the county file carries no ID for a party, so two deeds with one name are not shown to be one person or one organization. The names here are those "
                   "the organization rule does not read as organizations; an organization whose name has none of the rule's words is among them.</p>")
        return out
    if d.endswith('tax_bills_sent_to_one_address'):
        rows = [([e(fd(r)['group_name']), f"{plural(fd(r)['parcels'], 'parcel', 'parcels')}: {plist(fd(r)['parcel_numbers'])}", n(fd(r)['complex_units']),
                  n(fd(r)['different_latest_buyer_organization_names'])], [r['record_id']]) for r in sorted(rs, key=lambda r: fd(r)['group_name'])]
        out = ent_table(f, 'Address groups (shared detail, not identity)', ['Group (named by its lowest parcel number)', f'Parcels in the group (county {CFIPS})', 'Units in those complexes',
                                                                          'Different latest-buyer organization names'], rows)
        out.append("<p class='note'>The mailing address itself is never carried: it is read only to group parcels. A group is a lead to check, not a statement about who holds the parcels.</p>")
        return out
    if d.endswith('parcels_at_hud_property_addresses'):
        rows = []
        for r in sorted(rs, key=lambda r: (fd(r)['address_text'], fd(r)['zip_text'])):
            lb = fd(r)['latest_recorded_buyer_organizations_by_parcel']
            rows.append(([f"{e(fd(r)['address_text'])} {e(fd(r)['zip_text'])}", '; '.join(f"{e(p)} {e(pdesc(p))}" for p in fd(r)['hud_property_ids']), plist(fd(r)['parcel_numbers']),
                          '<br>'.join(f"{e(p)}: {'; '.join(e(x) for x in lb[p]) if lb.get(p) else 'no organization kept'}" for p in fd(r)['parcel_numbers'])], [r['record_id']]))
        return ent_table(f, 'Addresses (shared detail, not identity)', ['Street text and ZIP', 'HUD property IDs, as HUD lists them', f'County parcels (county {CFIPS})',
                                                                     'Latest recorded buyer organization, by parcel'], rows)
    if d.endswith('records_at_king_county_complex_addresses'):
        out = [f"<h3>Summary counts</h3><p class='note'>Counts only: {n(f['code_records'])} Seattle code records at {n(f['count'])} addresses, on {n(f['parcels'])} parcels. "
               "The addresses and record numbers are in the sealed records, admin only. Complainants are never carried.</p>"]
        out += counts_table(f, 'year_opened', 'Seattle code records at those addresses, by year opened', 'Records', [(k, k, v) for k, v in f['by_year_opened'].items()])
        return out
    if d.endswith('park_names_equal_ag_mh_landlord_business_names'):
        rows = [([e(fd(r)['name_text']), plist(fd(r)['parcel_numbers']), ', '.join(e(x) for x in fd(r)['ag_business_ids']), n(fd(r)['complaints'])], [r['record_id']])
                for r in sorted(rs, key=lambda r: fd(r)['name_text'])]
        return ent_table(f, 'Names (shared detail, not identity)', ['Name (exact-name rule)', f'Mobile home park parcels (county {CFIPS})', 'Attorney General business IDs', 'Complaints'], rows)
    return []


def city_entities(f, d, rs):
    """City code pages: one row per HUD property, or per public housing development. Counts are of the records at that address; rows are never added up, since two HUD
    addresses can share a city place."""
    fd = lambda r: r['fields']
    span = lambda x: ' to '.join(x) if x else 'no usable date'
    tie = "<p class='note'>In HUD ID order. Each row counts the city records at that address. Rows are not added up: two HUD addresses can share one place in the city's file.</p>"
    if 'public_housing' in d or 'address_text_only' in d:
        by = collections.defaultdict(list)
        for r in rs:
            by[(0, int(fd(r)['hud_property_ids'][0]), fd(r)['hud_property_ids'][0]) if fd(r)['hud_property_ids'] else (1, 0, fd(r)['hud_development_code'])].append(r)
        nycha = any('nycha_file' in fd(r) for r in rs)
        rows = []
        for k in sorted(by):
            a = [r for r in by[k] if fd(r)['records']]
            b = [r for r in by[k] if 'nycha_file' in fd(r)]
            rows.append(([e(k[2]), e(pdesc(k[2])) if not k[0] else 'public housing development', n(len(a))] + ([n(len(b))] if nycha else []), [r['record_id'] for r in by[k]]))
        what = 'Addresses with a record in the city file' if not nycha else "Addresses with a record in the city's main file"
        out = ent_table(f, 'Developments' if 'public_housing' in d else 'Properties and developments (shared detail, not identity)',
                        ['HUD ID', 'What it is', what] + (["Addresses with a record in the city's NYCHA file"] if nycha else []), rows)
        out.append("<p class='note'>In HUD ID order. The records at each address are counted in " + ('report 01, address by address.</p>' if 'public_housing' in d else 'report 04, one line per address.</p>'))
        return out
    op, cl = 'open_violations' in fd(rs[0]), 'open_by_class' in fd(rs[0])
    oc, lift = 'open_cases' in fd(rs[0]), fd(rs[0])['city'] == 'Cleveland'
    if 'open_class_c' in d:
        cols, val = ['Open class C violations'], lambda x: [n(x['open_by_class'].get('C', 0))]
    elif 'open_violations' in d:
        cols, val = ['Violations still open'], lambda x: [n(x['open_violations'])]
        if lift:
            cols, val = cols + ['About elevators'], lambda x: [n(x['open_violations']), n(x['open_by_type'].get('Elevator', 0))]
    elif 'open_cases' in d:
        cols, val = ['Cases still open'], lambda x: [n(x['open_cases'])]
    else:
        cols = ['City records', 'City calls it a violation'] + (['Still open'] if op else []) + (['Cases still open'] if oc else []) + (['About elevators'] if lift else [])
        val = lambda x: [n(x['records']), n(x['violations'])] + ([n(x['open_violations'])] if op else []) + ([n(x['open_cases'])] if oc else []) + ([n(x['by_type'].get('Elevator', 0))] if lift else [])
    rows = [([e(fd(r)['hud_property_ids'][0]), e(pdesc(fd(r)['hud_property_ids'][0])), e(f"{fd(r)['address_text']}, {fd(r)['zip_text']}")] + val(fd(r)) + [span(fd(r)['record_dates'])], [r['record_id']])
            for r in sorted(rs, key=lambda r: int(fd(r)['hud_property_ids'][0]))]
    return ent_table(f, 'Properties', ['Property ID', 'Property, as HUD lists it', 'Address, as HUD lists it'] + cols + ['Dates of all its city records'], rows) + [tie]


def entities(f):
    d = f['definition_id'].split('.')[-1]
    rs = [R[r] for r in f['record_ids']]
    if d.startswith('city_code_'):
        return city_entities(f, d, rs)
    if d.startswith('seattle_contact_names_on_two_or_more_registrations'):
        g = sorted((r for r in rs if r['stream'] == 'seattle_contact_name_group'), key=lambda r: r['fields']['name_text'])
        big = [r for r in g if r['fields']['registrations'] >= 10]
        rows = [([e('; '.join(r['fields']['names_as_published'])), n(r['fields']['registrations'])], [r['record_id']]) for r in big]
        out = ent_table(f, 'Contact names on 10 or more registrations, as the city publishes them (shared detail, not identity)',
                        ['Registered property contact name, as published', 'Registrations'], rows)
        out.append(f"<p class='note' data-printed='{len(big)}' data-groups='{len(g)}'>{n(len(big))} of the {n(len(g))} names are printed: those on 10 or more registrations, in name order. "
                   "Every name group is a sealed record. The city publishes no ID for a contact, so two registrations with one contact name are not shown to be one person or one company.</p>")
        return out
    if 'king_county' in d:
        return county_entities(f, d, rs)
    if HISTL and f['definition_id'] in HISTL['finding_ids']:
        byp = collections.defaultdict(list)
        for r in rs:
            byp[r['fields']['property_id']].append(r)
        rows = []
        for p in sorted(byp, key=int):
            h = [r for r in byp[p] if r['stream'] == 'hud_mf_inspection_history'][0]['fields']
            con = sorted((r['fields'] for r in byp[p] if r['stream'] == 'hud_mf_contract'), key=lambda x: x['contract_number'])
            cells = [e(p), e(h['PROPERTY_NAME'] + (f" ({h['CITY']})" if h['CITY'] else '')), '<br>'.join(f"{e(x['HUD_PUBLISHED_POINTS'] or 'no score printed')} on {e(x['RELEASE_DATE'] or 'no date printed')}" for x in h['inspections'])]
            if not d.startswith('life_threatening'):
                cells.append('<br>'.join(f"{e(c['contract_number'])} ({e(c['program_type_name'])}, {e(c['assisted_units_count'])} assisted units), {e(c['tracs_status_name'])}" for c in con)
                             or "none: not on HUD's Section 8 property file")
            rows.append((cells, [r['record_id'] for r in byp[p]]))
        out = ent_table(f, 'Properties', ['Property ID', 'Property, as HUD lists it', "HUD's published scores, newest first"]
                        + ([] if d.startswith('life_threatening') else ['Rent assistance contracts']), rows)
        out.append("<p class='note'>In HUD ID order. The date beside each score is HUD's Release Date; some are many years old. A letter is HUD's own: a, no health and safety deficiency; b, none that is "
                   "life-threatening; c, at least one life-threatening; an asterisk, a smoke detector not working or missing. A score with no letter does not say whether hazards were found.</p>")
        return out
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
    # ── 0.6.0: exclusions and federal court cases (key WA v0.5 entity tables v0_5) ──
    if d.startswith('hud_excluded_firms_on_exclusion_list'):
        rows = []
        for r in sorted(rs, key=lambda r: r['fields']['SAM Number']):
            fl = r['fields']
            rows.append(([e(fl['SAM Number']), f"{e(fl['Name'])}<br><span class='note'>{e(fl['City'])}, {e(fl['State / Province'])}</span>", e(fl['Classification']),
                          e(fl['Exclusion Type']), e(fl['Exclusion Program']), e(fl['CT Code'] or 'not given'),
                          f"{e(fl['Active Date'] or 'active date blank')} to {e(fl['Termination Date'] or 'not given')}"], [r['record_id']]))
        out = ent_table(f, 'Firms and special entities, as SAM lists them', ['SAM Number', 'Name, as SAM lists it (city, state)', 'Classification', 'Exclusion type',
                                                                               'Program', 'CT code', 'Active to termination'], rows)
        if f.get('individuals_named') is not None:
            _hb = f.get('individuals_held_back_by_the_marker_screen') or 0
            out.append(f"<p class='note'>{plural(f['individuals_named'], 'individual', 'individuals')} HUD excluded with a {e(STNAME)} address "
                       f"{'is' if f['individuals_named'] == 1 else 'are'} named as SAM.gov lists them, in the section People the records name. "
                       + (f"{plural(_hb, 'row', 'rows')} whose own text marks a tenant or a person receiving assistance {'is' if _hb == 1 else 'are'} held back and counted.</p>" if _hb else
                          "No row's own text marks a tenant or a person receiving assistance, so none is held back.</p>"))
        if f.get('individuals_counted_not_named') is not None:
            out.append(f"<p class='note'>{plural(f['individuals_counted_not_named'], 'individual', 'individuals')} HUD excluded with a {e(STNAME)} address "
                       f"{'is' if f['individuals_counted_not_named'] == 1 else 'are'} counted and not named: HUD's rules list subsidized tenants among the persons it can exclude.</p>")
        return out
    if d.startswith('federal_443_civil_rights_cases'):
        out = ["<h3>Summary counts</h3><p class='note'>Counts only, never a row per case: party names are not printed here, and a filing is an allegation.</p>",
               f"<p data-dockets='{f['distinct_dockets']}'>{n(f['count'])} case records (FJC row) on {n(f['distinct_dockets'])} distinct dockets: "
               "the court file can hold more than one row for a docket.</p>"]
        out.append(f"<table class='counts' data-finding='{f['definition_id']}' data-part='year'><tr><th>Records, by year filed</th><th class='num'>Records</th></tr>"
                   + ''.join(f"<tr><td>{e(y)}</td><td class='num'>{n(c)}</td></tr>" for y, c in sorted(f['by_year_filed'].items()))
                   + f"<tr><td><b>All years</b></td><td class='num'><b>{n(f['count'])}</b></td></tr></table>")
        out.append(f"<table class='counts' data-finding='{f['definition_id']}' data-part='disposition'><tr><th>Ended records, by how they ended (the codebook's groups and words)</th>"
                   "<th class='num'>Records</th></tr>")
        # group counts from the finding, code counts from sealed total T28, each code's words and group from the finding's own records
        _w = {r['fields']['DISP']: (r['fields']['disposition_group'], r['fields']['disposition_words']) for r in rs if r['fields']['status'] == 'terminated'}
        _bc = T['T28']['split']['by_code'] if 'T28' in T else {}
        for g_, gc in f['by_group'].items():
            _cs = sorted((c for c in _bc if _w.get(c, ('',))[0] == g_), key=int)
            out.append(f"<tr><td><b>{e(g_.replace('_', ' '))}</b></td><td class='num'><b>{n(gc)}</b></td></tr>"
                       + ''.join(f"<tr><td>&nbsp;&nbsp;{e(_w[c][1])} (code {e(c)})</td><td class='num'>{n(_bc[c])}</td></tr>" for c in _cs))
        out.append('</table>')
        out.append(f"<table class='counts' data-finding='{f['definition_id']}' data-part='judgment'><tr><th>Judgments of every kind, judgment for</th><th class='num'>Records</th></tr>"
                   + ''.join(f"<tr><td>{e(k.replace('_', ' '))}</td><td class='num'>{n(c)}</td></tr>" for k, c in f['judgment_for'].items()) + '</table>')
        return out
    if d.startswith('federal_443_cases_brought_by_united_states'):
        pdef = collections.defaultdict(list)
        if not PUB:
            for r_ in RECS:
                if r_['stream'] == 'fjc_443_party_org_name' and r_['fields']['side'] == 'defendant':
                    pdef[r_['fields']['fjc_row_id']].append(r_)
        rows = []
        for r in sorted(rs, key=lambda r: (r['fields']['DISTRICT'], r['fields']['OFFICE'], r['fields']['DOCKET'], r['fields']['filed'], r['fields']['fjc_row_id'])):
            fl = r['fields']
            dd = pdef.get(fl['fjc_row_id'], [])
            cells = [e(f"{fl['district_name']}, office {fl['OFFICE']}"), e(fl['DOCKET'] or 'not carried'), e(fl['filed']),
                     e(fl['terminated'] or 'pending'), e(fl['disposition_words'] or 'pending'), e(fl['judgment_for'] or '–'),
                     'yes' if fl['fair_housing_act_section_cited'] else 'no']
            if not PUB:
                cells.append(e('; '.join(x['fields']['name_as_filed'] for x in dd)) if dd else NW("<span class='note'>first defendant not an organization by the rule, so not kept</span>",
                                                                                                 "<span class='note'>first defendant not an organization by the rule: not printed here</span>"))
            rows.append((cells, [r['record_id']] + [x['record_id'] for x in dd]))
        cols = ['District', 'Docket', 'Filed', 'Ended', 'How it ended (codebook words)', 'Judgment for', 'Fair Housing Act section cited']
        out = ent_table(f, 'Case records', cols + ([] if PUB else ['First defendant, as filed (organizations only; admin edition)']), rows)
        if PUB:
            out.append("<p class='nocopy'>The defendant column is left out of this public edition: each name rests on one row of the court file. "
                       + NW("Organization names are kept in the admin and agency edition; other names are never kept.</p>",
                            "Organization names, and a first-listed defendant not read as an organization where the United States sued under the Fair Housing Act, are kept in the admin and "
                            "agency edition; "
                            "no other party name is kept.</p>"))
            HELD_PLACES['defendant names'] += len(rows)
        return out
    if d.startswith('hud_owner_agent_names_equal_443_defendants') or d.startswith('hud_owner_agent_names_equal_excluded_firms'):
        court = '443' in d
        rows = []
        for r in sorted(rs, key=lambda r: r['fields']['name_text']):
            fl = r['fields']
            ids = ([f"owner {e(x)}" for x in fl['hud_owner_participant_ids']] + [f"agent {e(x)}" for x in fl['hud_agent_participant_ids']])
            ps = fl['hud_property_ids']
            if court:
                other = '<br>'.join(f"{e(c['district_name'])}, filed {e(c['filed'])}" + (f", docket {e(c['DOCKET'])}" if c['DOCKET'] else '')
                                    + f": {e(c['disposition_words'] or 'pending')}" + (f", judgment for {e(c['judgment_for'])}" if c['judgment_for'] else '')
                                    for c in fl['court_records'])
            else:
                other = '<br>'.join(f"{e(x['name_as_listed'])} ({e(x['sam_number'])}): {e(x['excluding_agency'])}, {e(x['exclusion_type'])}, "
                                    f"{e(x['active_date'] or 'active date blank')} to {e(x['termination_date'])}" for x in fl['sam_records'])
            rows.append(([e(fl['name_text']), '; '.join(ids), f"{plural(len(ps), 'property', 'properties')}: " + '; '.join(f"{e(p)} {e(pdesc(p))}" for p in ps), other],
                         [r['record_id']]))
        return ent_table(f, 'Names (shared detail, not identity)', ['Name (exact-name rule)', 'HUD participant IDs', 'Properties',
                                                                    'Court records, with how each ended' if court else 'SAM records'], rows)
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

# ── the people the records name (key v0.7): printed only when the manifest carries a names layer ─────────────────────
def names_section():
    by = collections.defaultdict(list)
    for r in RECS:
        by[r['stream']].append(r)
    ENT = {x['entity_id']: x.get('name_as_listed') or '' for x in J('data', 'entities.json')}
    fd = lambda r: r['fields']
    jn = lambda xs: '; '.join(e(x) for x in xs if x) or '–'

    def table(stream, head, cols, rows):
        out = [f"<h3>{e(head)} ({len(rows)})</h3><table class='ents names' data-stream='{stream}' data-rows='{len(rows)}'><tr>"
               + ''.join(f'<th>{e(c)}</th>' for c in cols) + '<th>Source rows</th></tr>']
        for cells, rids in rows:
            out.append('<tr>' + ''.join(f'<td>{c}</td>' for c in cells) + f"<td class='cite'>{srcs(rids)}</td></tr>")
        return out + ['</table>']

    def counts(stream, head, col, rows):
        return [f"<table class='counts names' data-stream='{stream}'><tr><th>{e(head)}</th><th class='num'>{e(col)}</th></tr>"
                + ''.join(f"<tr data-k='{html.escape(str(k), quote=True)}'><td>{e(lab)}</td><td class='num'>{n(c)}</td></tr>" for k, lab, c in rows) + '</table>']

    out = ["<div class='finding names' data-section='people-the-records-name'><h2>People the records name</h2>",
           "<p class='lead'>A person on the owning or managing side whom a government record names is named here as the record writes the name. "
           f"Never named, in any edition: {e(NL.get('never_named', 'tenants, residents, complainants, applicants and reporters'))}. They are counts only.</p>",
           "<ul><li>No file carries an ID for a person. Two records with one name are two records: people are not matched across files, and a name that repeats is "
           "not shown to be one person.</li>"
           "<li>The organization rules read the words of a name and nothing else. A name a rule does not read as an organization is a person, a trust, an estate, "
           "or an organization whose name has none of the rule's words. No party is called a person on the rule alone.</li>"
           f"<li>Not carried: {e(NL.get('not_carried', ''))}.</li>"
           "<li>Being on a list or in a case is what the record says, and nothing more: an exclusion is HUD's administrative action, and a court case is a filing until the "
           "court's recorded outcome says otherwise.</li>"
           "<li>Board members and officers are in none of these files. That is listed under What is missing.</li></ul>"]
    hp = sorted(by.get('hud_participant_individual', []), key=lambda r: (int(fd(r)['participant_id']), fd(r)['side']))
    if hp:
        rows = [([e(fd(r)['participant_id']), e(fd(r)['side'].replace('_', ' ')), jn(fd(r)['individual_names_as_listed']), jn(fd(r)['individual_titles_as_listed']),
                  jn(fd(r)['organization_names_listed_beside_it']), ', '.join(e(x) for x in fd(r)['hud_property_ids'])], [r['record_id']]) for r in hp]
        out += table('hud_participant_individual', "Individuals HUD lists as or beside an owner or a management agent",
                     ['HUD participant ID', 'Side', 'Name, as HUD lists it', 'Title, as HUD lists it', 'Organization listed beside it', 'HUD property IDs'], rows)
    xi = sorted(by.get('sam_hud_excluded_individual', []), key=lambda r: fd(r)['SAM Number'])
    if xi or 'T47' in T:
        full = lambda x: (x.get('Name') or '').strip() or ' '.join(v for v in (x.get('Prefix'), x.get('First'), x.get('Middle'), x.get('Last'), x.get('Suffix')) if v)   # as housing_names.person_name()
        rows = [([e(fd(r)['SAM Number']), e(full(fd(r))), e(f"{fd(r)['City']}, {fd(r)['State / Province']}"), e(fd(r)['Exclusion Type']), e(fd(r)['Exclusion Program']),
                  e(fd(r)['Active Date'] or 'blank'), e(fd(r)['Termination Date'] or 'not given'), e(fd(r)['Cross-Reference'] or '–')], [r['record_id']]) for r in xi]
        out += table('sam_hud_excluded_individual', f"Individuals HUD excluded, with a {STNAME} address on SAM.gov's list",
                     ['SAM Number', 'Name, as SAM.gov lists it', 'City, state', 'Exclusion type', 'Program', 'Active date', 'Termination date', 'Cross-reference, as listed'], rows)
        _hb = (T.get('T47', {}).get('split') or {}).get('held_back_by_the_marker_screen', 0)
        out.append("<p class='note'>An individual is listed by SAM Number. Street address, ZIP code and other ID numbers of an individual are not carried. "
                   + (f"{plural(_hb, 'row', 'rows')} whose own text marks a tenant or a person receiving assistance {'is' if _hb == 1 else 'are'} held back and counted. " if _hb else
                      "No row's own text marks a tenant or a person receiving assistance, so none is held back. ")
                   + "No excluded individual is tied here to a property, an owner or a deed party: the list carries no ID that would tie them.</p>")
    xn = sorted(by.get('sam_hud_exclusion_notes', []), key=lambda r: fd(r)['SAM Number'])
    if xn:
        rows = [([e(fd(r)['SAM Number']), e(ENT.get(r['entity_id'], '')), e(fd(r)['Cross-Reference'] or '–'), e(fd(r)['Additional Comments'] or '–')], [r['record_id']]) for r in xn]
        out += table('sam_hud_exclusion_notes', "Cross-reference and comment text on excluded firms, as SAM.gov lists it",
                     ['SAM Number', 'Firm, as SAM.gov lists it', 'Cross-reference, as listed', 'Comment, as listed'], rows)
    if 'T43' in T:
        sp = T['T43']['split']
        cw = {'a': 'the parcel is a mobile home park parcel', 'b': 'the sale is dated in or after the year the complex was built',
              'c': "the sale's principal use is APT(4+ UNITS)", 'd': 'buyer on the last deed record before the year built'}
        out.append(f"<h3>Parties not read as organizations on {e(CNAME)} deed records: summary counts</h3><p class='note'>Counts only, never a row per entry: the {n(TV['T43'])} named entries are "
                   "sealed records, each with the county's excise tax number and parcel number beside the name. An entry is a buyer or a seller on the deed record.</p>")
        out += counts('county_deed_party_named', 'Entries named, by the clause of the deed rule that names them', 'Entries',
                      [(k, f"Clause ({k[0]}): {cw.get(k[0], k)}", v) for k, v in sp['by_clause'].items()])
        kw = {'person_or_unrecognized_organization': 'person, or an organization the rule does not recognize'}
        out += counts('county_deed_party_named', 'Entries named, by kind', 'Entries', [(k, kw.get(k, k), v) for k, v in sp['by_kind'].items()])
        _shk = next((k for k in sp if k.startswith('shapes_of_')), None)
        if _shk:
            sh = sp[_shk]
            out += counts('county_deed_party_named', 'Entries of the kind the rule cannot read further, by the shape of the name (an entry can be in more than one)', 'Entries',
                          [('shape_one_word', 'the name is one word', sh['one_word']), ('shape_with_a_digit', 'the name holds a digit', sh['with_a_digit']),
                           ('shape_with_an_ampersand', 'the name holds an ampersand', sh['with_an_ampersand'])])
        out += counts('county_deed_party_named', 'Entries named, by side of the deed record', 'Entries', [('buyers', 'buyer', sp['buyers']), ('sellers', 'seller', sp['sellers'])])
        out += counts('county_deed_party_named', 'Entries named, by decade of the document date', 'Entries', [(k, k, v) for k, v in sp['by_decade_of_document_date'].items()])
        if 'named_sellers_on_distress_marked_sales' in sp:
            dn = sp['named_sellers_on_distress_marked_sales']
            pw = {'complex_of_5_or_more_units': 'on a complex of 5 or more units', 'complex_under_5_units': 'on a complex of fewer than 5 units',
                  'mobile_home_park_parcel': 'on a mobile home park parcel'}
            out += counts('county_deed_party_named', 'Named sellers on a sale the assessor marks as a distress sale (bankruptcy, forced, sheriff or tax, short sale, or sale reason Foreclosure)',
                          'Entries', [('distress_sellers', 'All such seller entries', dn['value'])] + [('distress_' + k, pw.get(k, k), v) for k, v in dn['by_parcel'].items()])
            out.append("<p class='note'>These sellers are on the county's record as holding rental housing, so they are named under the deed rule. The mark is the assessor's, "
                       "made for valuing property; it does not say why a sale happened.</p>")
        out += counts('county_deed_party_named', 'Counted, not named', 'Entries',
                      [('counted_not_named', 'On a record dated before the complex existed: the record does not show them on title while the parcel was rental housing',
                        sp['counted_not_named'])])
    if 'T44' in T:
        sp = T['T44']['split']
        out.append(f"<h3>The attention line on the tax account: summary counts</h3><p class='note'>Counts only, never a row per line: the lines are sealed records, as the county "
                   "publishes them. An attention line is the line the county prints on the account. What that line is to the parcel is not stated by the file.</p>")
        out += counts('county_tax_account_attention_line', 'Tax account rows of roster parcels', 'Count',
                      [('value', 'Account rows with an attention line', TV['T44']), ('parcels', 'Parcels with one', sp['parcels']), ('distinct_lines', 'Distinct lines', sp['distinct_lines'])])
    if 'T45' in T:
        sp = T['T45']['split']
        out.append("<h3>The registered property contact on Seattle rental registrations: summary counts</h3><p class='note'>Counts only, never a row per registration: the names "
                   "are sealed records, each with the city's registration number. The file gives the registered property contact's name with no role.</p>")
        out += counts('seattle_registration_contact_name', 'Seattle rental registrations', 'Count',
                      [('value', 'Registrations with a registered property contact name', TV['T45']), ('blank', 'Registrations with a blank contact name', sp['blank']),
                       ('distinct_names', 'Distinct contact names', sp['distinct_names'])])
    cd = by.get('fjc_443_individual_defendant_named', [])
    if cd and PUB:
        HELD_PLACES['named court defendants (table)'] += 1
        out.append("<p class='nocopy'>A table of first-listed defendants not read as organizations, in cases the United States brought under the Fair Housing Act, is left out of this "
                   "public edition: each row rests on one row of the "
                   "court file. It is kept in the admin and agency edition.</p>")
    elif cd:
        case = {r['entity_id']: r for r in by.get('fjc_443_case_record', [])}
        rows = []
        for r in sorted(cd, key=lambda r: (fd(case[r['entity_id']])['filed'], fd(case[r['entity_id']])['DISTRICT'], fd(case[r['entity_id']])['DOCKET'], r['entity_id'])):
            c = fd(case[r['entity_id']])
            rows.append(([e(f"{c['district_name']}, office {c['OFFICE']}"), e(c['DOCKET'] or 'not carried'), e(c['filed']), e(fd(r)['first_defendant_as_filed']), e(fd(r)['SECTION']),
                          e(c['disposition_words'] or 'pending')], [r['record_id'], case[r['entity_id']]['record_id']]))
        out += table('fjc_443_individual_defendant_named', 'First-listed defendants not read as organizations, in cases the United States brought under the Fair Housing Act, by filing date (admin edition)',
                     ['District', 'Docket', 'Filed', 'First defendant, as filed', 'Section cited', 'Recorded outcome (codebook words)'], rows)
        out.append("<p class='note'>Named only where the record's own fields agree: the United States is the plaintiff and the cited section is in the Fair Housing Act. "
                   "A case is a filing; the recorded outcome is printed as the court file gives it. A first-listed defendant not read as an organization in any other case is counted, not named.</p>")
    return out + ['</div>']


if NAMES:
    H += names_section()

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
             + ''.join(f"<tr data-key='{k}' data-count='{v}'><td>{e(LAB.get(k, k))}</td><td class='num'>{n(v)}</td></tr>" for k, v in TV.get('T30', {}).items() if k != 'properties')
             + (f"<tr data-key='properties_with_king_county_parcel_same_address' data-count='{T['T40']['split']['hud_properties_matched']}'>"
                f"<td>a {e(CNAME)} parcel at the same street text and ZIP (shared detail, not identity)</td><td class='num'>{n(T['T40']['split']['hud_properties_matched'])}</td></tr>"
                f"</table><p class='note'>From totals T24, T30 and T40. {cite(*(code('D', d) for d in sorted(set(T['T24']['doc_ids']) | set(T['T30']['doc_ids']) | set(T['T40']['doc_ids']))))}</p>"
                if COUNTY and 'T40' in T and 'T30' in T else
                f"</table><p class='note'>From totals T24 and T30. {cite(*(code('D', d) for d in sorted(set(T['T24']['doc_ids']) | set(T['T30']['doc_ids']))))}</p>" if 'T30' in T else
                f"</table><p class='note'>From total T24. {cite(*(code('D', d) for d in T['T24']['doc_ids']))}</p>"))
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
        if COUNTY and not (ADMIN_F & SINGLE_F):
            H.append(f"<p class='nocopy'>{plural(len(held_pairs), 'box is', 'boxes are')} left out of this public edition: the pairs with a finding held back above, each resting on address or name text alone.</p>")
        else:
            H.append(f"<p class='nocopy'>{plural(len(held_pairs), 'box is', 'boxes are')} left out of this public edition: the pairs with the finding held back above, {_why}.</p>")
    if ns.get('findings_touching_no_property'):
        # with a county layer some findings outside the grid are admin only; the public edition names them once, in its held-back note above
        _adm_def = {f['definition_id'] for f in F if f['finding_id'] in ADMIN_F}
        _out = [d for d in ns['findings_touching_no_property'] if not (COUNTY and PUB and d in _adm_def)]
        H.append(f"<p class='note'>Not in the grid: {e('; '.join(tinfo(d)[1] for d in _out))}. Their records carry no HUD property ID.</p>")
    rows = [x for x in CV if x['view'] == 'property']
    sd_cols = [] if (PUB or not rows) else [c['field'] for c in rows[0]['cells'] if c['visibility'] == 'admin']
    EXC = bool(rows) and any(c['vector'] == 'exclusions' for c in rows[0]['cells'])
    NAMEC = bool(rows) and any(c['vector'] == 'shared detail (name, not identity)' for c in rows[0]['cells'])
    H.append("<h3 class='newpage'>Property by property</h3><p class='note'>One row per property, in property ID order, never by score. A dash means the source holds nothing for that property; "
             "the reason is in data/cross_vector.json inside the sealed bundle, with the source rows for every cell. Award amounts are obligations, not money paid out."
             + ((" The address and name columns are shared detail, not identity: an address or a name two files share is not proof they describe the same property or owner." if NAMEC else
                 " The address columns are shared detail, not identity: an address two files share is not proof they describe the same property.") if sd_cols else
                (" The address and name columns are left out of this public edition." if NAMEC else " The address-only columns are left out of this public edition."))
             + (" The exclusions column gives, of the recipient UEIs on the property's award records, how many are on SAM.gov's current exclusion list." if EXC else '') + "</p>")
    SDH = {"tax-credit projects at the same address text (LIHTC hud_id)": 'Tax-credit projects, same address text',
           'Seattle LandLord/Tenant code records at the same address text (count of recordnum)': 'Seattle code records, same address text',
           "excluded firms or special entities whose name equals the owner's or agent's organization name (SAM Number)": 'Excluded firms, same name',
           "nature-of-suit 443 court records whose first defendant's name equals the owner's or agent's organization name (FJC row IDs)": '443 records, same defendant name'}
    for c_ in sd_cols:
        if ' parcels at the same street text and ZIP' in c_:
            SDH[c_] = c_.split(' parcels at ')[0] + f' parcels (county {CFIPS}), same address text'
    if HISTL:
        _on = {x['property_id'] for x in rows}
        _off = {r['fields']['property_id'] for r in R.values() if r['stream'] == HISTL['stream']} - _on
        H.append("<p class='note history'>HUD's December 1, 2026 file: the date beside each score is HUD's Release Date, and some are many years old. A letter is HUD's own: a, no health and safety deficiency; "
                 "b, none that is life-threatening; c, at least one life-threatening; an asterisk, a smoke detector not working or missing. A score with no letter does not say whether hazards were found."
                 + (f" {plural(len(_off), 'more property', 'more properties')} on that file {'is' if len(_off) == 1 else 'are'} not in this table, which lists the properties on HUD's Section 8 property file; "
                    f"{'its' if len(_off) == 1 else 'their'} inspections are in data/records.json inside the sealed bundle." if _off else '') + '</p>')
    _wts = [8.5, 10, 10.5, 8] + ([12] if HISTL else []) + [10, 10, 9.5] + ([5] if EXC else []) + [5.5] * len(sd_cols) + [10]   # column widths of the wide table, as shares of the page
    _cg = ('<colgroup>' + ''.join(f"<col style='width:{100 * w / sum(_wts):.2f}%'>" for w in _wts) + '</colgroup>') if (EXC or NAMEC) else ''
    H.append(f"<table class='props{' wide' if (EXC or NAMEC) else ''}'>{_cg}<tr><th>Property ID</th><th>Property, as HUD lists it</th><th>Contracts (assisted units)</th><th>HUD's published score{' in its April 8, 2026 file' if HISTL else ''} (protocol, date)</th>"
             + ("<th>HUD's published scores in its December 1, 2026 file: up to three inspections, newest first (HUD's Release Date)</th>" if HISTL else '')
             + "<th>Owner, as HUD lists it</th><th>Management agent, as HUD lists it</th><th>Award records (obligated)</th>"
             + ("<th>UEIs on the exclusion list</th>" if EXC else '')
             + ''.join(f'<th>{e(SDH.get(c, c))}</th>' for c in sd_cols) + '<th>In findings</th></tr>')
    if PUB and rows:
        HELD_PLACES['address cells'] += sum(1 for x in rows for c in x['cells'] if c['visibility'] == 'admin' and c['record_ids'])

    def cv(x, start):
        return next((c for c in x['cells'] if c['field'].startswith(start)), None)

    dash = '–'

    def hist_td(x):
        # the sealed cell, one inspection a line; where HUD's two editions differ, each edition's list starts on its own line
        c = cv(x, "HUD's published scores for up to three inspections")
        return e(c['value']).replace(' | ', '<br>').replace('other inspections): ', 'other inspections):<br>').replace('; ', '<br>') if c['record_ids'] else dash

    for x in rows:
        con, un, sc, ow, ag, aw, am = (cv(x, k) for k in ("Section 8 contracts", 'assisted units', "HUD's published score,", 'owner participant', 'management agent participant',
                                                          'USAspending award records', 'award amounts'))
        tds = [e(x['property_id']), e(f"{x['name_as_listed']} ({x['city']})"),
               (e(', '.join(con['value'])) + f" ({n(un['value'])})") if con['record_ids'] else dash,
               e(sc['value']) if sc['record_ids'] else dash, *([hist_td(x)] if HISTL else []), e(ow['value']) if ow['record_ids'] else dash, e(ag['value']) if ag['record_ids'] else dash,
               (f"{len(aw['value'])} ({money(am['value'])})") if aw['record_ids'] else dash]
        if EXC:
            ex_ = cv(x, 'recipient UEIs on its award records')
            tds.append(e(ex_['value']) if ex_['record_ids'] else dash)
        for c in sd_cols:
            cc = cv(x, c)
            if cc['field'].startswith('nature-of-suit 443'):
                tds.append(plural(len(cc['value']), 'record', 'records') if cc['record_ids'] else dash)
                continue
            if COUNTY and ' parcels at the same street text and ZIP' in cc['field']:
                # the header names the county; the cell prints the parcel numbers (sealed as county FIPS + parcel number)
                tds.append(e(', '.join(str(v).split(':', 1)[-1] for v in cc['value'])) if cc['record_ids'] else dash)
                continue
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
if COUNTY:
    # with the county layer the long list of sources would run past the cover's word limit (60 to 140 words), so each source gets a few words
    _sb = []
    if 'usaspending_award' in streams: _sb.append('federal award records')
    if 'lihtc_project' in streams: _sb.append('tax-credit housing')
    if 'seattle_rental_registration' in streams or 'seattle_code_landlord_tenant' in streams: _sb.append("Seattle's rental and code records")
    if 'wa_ag_complaint' in streams: _sb.append("the Attorney General's complaints")
    if 'cfpb_mortgage_complaint' in streams or 'hmda_action_count' in streams: _sb.append('federal mortgage counts')
    if HAS_SAM or HAS_FJC: _sb.append('federal exclusions and court cases' if HAS_SAM and HAS_FJC else ('federal exclusions' if HAS_SAM else 'federal court cases'))
    syn = (f"This is a collection of public records about the {n(TV.get('T01', ''))} rental properties in {STNAME} that hold a HUD rent assistance contract, "
           f"and about {CNAME}'s apartment complexes and mobile home parks as its assessor lists them. "
           + (('Beside them: ' + ', '.join(_sb[:-1]) + (' and ' if len(_sb) > 1 else '') + _sb[-1] + '. ') if _sb else '') +
           "This record names HUD's owners by HUD's own ID, follows the federal money by contract number, and ties county land records by parcel number. "
           + NW("A buyer or seller on a deed is named only when it is an organization. ",
                "People a government record names on the owning and managing side are named as the record writes them. ") +
           "Every fact comes from a government file and points back to it. Nothing here is an opinion, a score or a ranking. "
           "Tenants and people who complained are never named.")
short = []
if 'T01' in TV and 'T04' in TV:
    o = TV['T04']
    short.append(f"{n(TV['T01'])} {STNAME} properties hold a HUD rent assistance contract. HUD's own owner ID names {n(o[0])} owners; "
                 f"{n(o[1])} of them own two or more of these properties, {n(o[2])} in all (T01, T04).")
if 'T07' in TV and 'T08' in TV:
    short.append(f"HUD's published inspection file{' of April 8, 2026' if HISTL else ''} holds {n(TV['T07'])} inspections of {STNAME} multifamily properties, with HUD's score printed as HUD lists it. "
                 f"{n(TV['T08'])} {'property is' if TV['T08'] == 1 else 'properties are'} at or below 30, where HUD's rule sends a property for enforcement review (T07, T08).")
if HISTL and 'T101' in TV:
    _two, _un = TV['T103'], T['T103']['split'].get('not_known_unscored_inspection_between')
    short.append(f"HUD's newer file, dated December 1, 2026, lists up to three inspections for each of {n(TV['T101'])} {STNAME} multifamily properties. "
                 + (f"On {n(_two)} of them HUD's published score is under 60 on the two latest inspections; HUD's rule says such a property may be referred for enforcement, and whether HUD referred "
                    f"{'it' if _two == 1 else 'any of them'} is not in the file" if _two else "On none of them is HUD's published score shown under 60 on the two latest inspections") + ' (T101, T103).')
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


def city_limit(t):
    """What each of the cities added by key v0.8 needs said beside its count."""
    c, sp = t['what'].split(', HUD-assisted')[0], t.get('split') or {}
    kinds = sp.get('what_each_record_is', {})
    if c == 'Cleveland':
        return f"; {n(sp['by_type'].get('Elevator', 0))} of the records and {n(sp['open_by_type'].get('Elevator', 0))} of the open ones are about elevators"
    if c == 'Columbus':
        return f", {n(sp['open_cases'])} of them cases still open; the file does not say which cases found a violation"
    if c == 'Detroit':
        return f", {n(t['value'][3])} of them tickets with a finding of responsible and {n(kinds.get('blight ticket dismissed or found not responsible', 0))} dismissed or found not responsible"
    return {'Louisville': '. The file holds only the last 30 days', 'St. Louis': '. The file holds only the past 90 days'}.get(c, '')


for _t in man['totals'] if CITYL else ():
    if int(_t['id'][1:]) >= 60 and 'HUD-assisted properties: addresses looked up' in _t['what'] and _t['value'][1] and _t['value'][1] != 'not known':
        _op = (_t.get('split') or {}).get('open_violations')
        short.append(f"{n(_t['value'][1])} of these properties in {_t['what'].split(', HUD-assisted')[0]} have city code records at the same address and map location: {n(_t['value'][2])} records"
                     + (f", {n(_op)} of them violations still open by the city's own word" if _op is not None else '')
                     + city_limit(_t) + f" ({_t['id']}).")
    elif int(_t['id'][1:]) >= 60 and _t['what'].startswith('Indianapolis, HUD-assisted properties: addresses looked up'):
        short.append(f"{n(_t['value'][0])} of these addresses were looked up in Indianapolis's code file. It prints no map point, so no match can be checked a second way, and the matches are kept to the admin edition ({_t['id']}).")
_exc = []
if 'T25' in TV and 'T26' in T:
    _s25 = T['T25']['split']
    _exc.append(f"SAM.gov's current exclusion list holds {n(TV['T25'])} HUD exclusions with a {STNAME} address "
                f"({plural(_s25['firms'] + _s25['special_entities'], 'firm', 'firms')}, and {plural(_s25['individuals'], 'individual', 'individuals')} "
                + NW('counted but not named', 'named as SAM.gov lists them' if not (T.get('T47', {}).get('split') or {}).get('held_back_by_the_marker_screen')
                     else 'named as SAM.gov lists them or held back and counted') + "); "
                + (f"none of the {n(T['T26']['of'])} award recipient UEIs is on it" if TV['T26'] == 0 else f"{n(TV['T26'])} of the {n(T['T26']['of'])} award recipient UEIs are on it"))
if 'T27' in TV:
    _exc.append(f"the federal courts' file lists {n(TV['T27'])} housing and public accommodation cases in {STNAME}'s federal courts, "
                f"{n(T['T27']['split']['us_plaintiff'])} brought by the United States")
if _exc:
    _ref = ', '.join(x for x in ('T25', 'T26', 'T27') if x in TV)
    # corrected 2026-12-21: joining with '. The ' printed 'The the federal courts' file' (the second sentence already starts with 'the')
    short.append('. '.join(x[0].upper() + x[1:] for x in _exc) + f' ({_ref}).')
if COUNTY and all(k in T for k in ('T31', 'T32', 'T34')):
    short.append(f"The {CNAME} assessor lists {n(TV['T31'])} apartment complexes with {n(T['T31']['split']['units'])} units and {n(TV['T32'])} mobile home park parcels. "
                 f"The county's sale file holds {n(TV['T34'])} sale records for them, {n(T['T34']['split']['distinct_sales'])} sales. "
                 + (f"Parties not read as organizations on those deed records are named under the deed rule: {n(TV['T43'])} entries named, "
                    f"{n(T['T43']['split']['counted_not_named'])} counted and not named (T31, T32, T34, T43)." if NAMES and 'T43' in T else
                    "People on deeds are counted, never named (T31, T32, T34)."))
l01 = open(os.path.join(B, 'report', '01-record.md'), encoding='utf-8').read().split('\n')
src = next((l.strip('_ ') for l in l01 if l.startswith('_')), '')
src = src.split('. Each count', 1)[0] + '.' if src else ''
src = re.sub(r'^Housing in [^,]+, [^.]*?\. ', '', src)
if COUNTY:
    # the county files have their own read date, stated in the sealed record report under the county's heading
    _ci = next((i for i, l in enumerate(l01) if l.startswith('## ') and CNAME in l), None)
    _cl = next((l.strip('_ ') for l in l01[_ci + 1:_ci + 6] if l.startswith('_')), '') if _ci is not None else ''
    if _cl: src += ' ' + _cl.split('. ', 1)[0].rstrip('.') + '.'
edname = 'Public edition' if PUB else 'Admin and agency edition'
_ONE = ('an address or a name that two government files share or that repeats inside one county file' if COUNTY else 'an address or a name two government files share')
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
    edp = (f"<p class='edition'><b>Public edition.</b> This edition leaves out anything that rests on one piece of evidence: {_ONE}, "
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
           f"{plural(nar, 'record', 'records')} that rest on {_ONE}, with no official ID tying them: each a lead to check, "
           "not proof of the same owner or place. The public edition leaves them out and marks their places. Everything else is the same in both editions.</p>")
cover = ("<div class='cover'>"
         "<p class='kicker'>Luminari export · readable view of a sealed bundle</p>"
         f"<div class='ctitle'>{e(TITLE)}</div>"
         f"<p class='sub'>{edname}</p>"
         "<table class='covermeta'>"
         f"<tr><th>Scope</th><td>{e(STNAME)}: the {n(TV.get('T01', ''))} properties on HUD's Section 8 property file, with national counts beside them, "
         "and the state and city records that could be reached"
         + (f"; and {e(CNAME)}'s apartment complexes and mobile home parks (county {e(CFIPS)}), with their tax accounts and sale records" if COUNTY else '') + "</td></tr>"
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
if WIDE:
    css += ("table.props.wide { font-size: 5.6pt; table-layout: fixed; } table.props.wide td, table.props.wide th { overflow-wrap: break-word; }\n"
            ".cover li { font-size: 8.4pt; } .covermeta td, .covermeta th { font-size: 8.4pt; }\n")
if COUNTY:
    # one more cover paragraph and bullet: keep the cover on one page
    css += (".cover li { font-size: 8pt; margin: 0 0 1pt; } .covermeta td, .covermeta th { font-size: 8pt; padding: 1.5pt 5pt; } p.synopsis { font-size: 9.1pt; line-height: 1.33; }\n"
            ".ctitle { font-size: 15.5pt; } .cover .note { font-size: 8pt; }\n")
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
