#!/usr/bin/env python3
"""Sealed national roll-up of the EPA water lane: 57 places side by side, in alphabetical order.

It counts nothing afresh from EPA's files that a place's packet already counts. It reads the 56 sealed every-state packets and Washington's own sealed
packet (which is richer and has another shape, so it has an adapter here), checks each seal, and adds. What no packet holds is read from the small national
cut (extract_us_inputs_v1.py, folder US): the EPA-run systems no place could be given, the permits numbered outside the 57 places, and the violations at
systems shown in more than one place, so that none is counted twice.

Key: the `national` part and every place's part of US_EPA_WATER_KEY_v0.2.json. Does not read the key. Never reads the clock.

Usage: python3 -I build_epa_water_rollup.py <dir with XX/ sealed packets> <Washington sealed bundle dir> <cuts dir> <pinned documents dir> <export-format tools dir> <out_dir>
"""
import collections, csv, datetime, hashlib, html, json, os, re, sys

PACKETS, WA, CUTS, PINNED, TOOLS, OUT = sys.argv[1:7]
sys.path.insert(0, TOOLS)
import bundle_core as bc  # noqa: E402
import slice_parts as sp  # noqa: E402

VERSION, NAME = '0.1.0', 'us-epa-water-2026-12-v1'
AS_OF, QUARTER, QW, CASES, REPORTED, READ = '2026-12-20', '2026Q3', '2026 third quarter', '2026-12-19', '2025-10-01', '2026-12-22'
S, n = bc.S, (lambda x: f'{x:,}')
GROUPS, STATUSES = ('own_program', 'epa_listed', 'epa_tied'), ('Resolved', 'Archived', 'Addressed', 'Unaddressed')
b = bc.Bundle(NAME, os.path.abspath(__file__), 'epa.water_rollup_bundle', VERSION,
              {'state': 'US', 'domain': 'environment_water', 'what': "57 places side by side: the 50 states, the District of Columbia, five territories and the Navajo Nation. Individual discharge permits by permit number; public drinking water systems by the "
               "primacy agency EPA's file names; and, shown apart, the systems directly under an EPA region. Every figure is the sum of the places' own sealed packets", 'as_of': {'permits': AS_OF, 'drinking_water': QUARTER, 'federal_cases': CASES}})
load = lambda *p: json.load(open(os.path.join(*p), encoding='utf-8'))


def sealed(d):
    """The packet's seal, after every file in it has been checked against the sealed list."""
    raw = open(os.path.join(d, 'SHA256SUMS'), 'rb').read()
    for l in raw.decode().splitlines():
        h, f = l.split('  ', 1)
        if hashlib.sha256(open(os.path.join(d, f), 'rb').read()).hexdigest() != h:
            raise bc.BuildError(f'{d}: {f} is not the sealed file')
    seal = hashlib.sha256(raw).hexdigest()
    if seal != load(d, 'export_meta.json')['seal']:
        raise bc.BuildError(d + ': the seal does not match')
    return seal


def whole_years(us):
    m, d, y = map(int, us.split('/')); a = datetime.date.fromisoformat(AS_OF)
    return a.year - y - ((m, d) > (a.month, a.day))


def every_state(d):
    m = load(d, 'manifest.json'); T = {t['id']: t['value'] for t in m['totals']}
    p, e, recs = T['permits'], T['permits']['marked_expired'], load(d, 'data/records.json')
    ten = lambda v: v['over_10']
    return {'name': m['cover']['subject_place'], 'bundle': m['bundle'], 'by_status': p['by_status'], 'individual': p['individual'],
            'continued': [p['continued'], p['five_years_or_more'], ten(p['continued_by_years_past_end_date']), p['continued_majors'], p['continued_by_issuer_code']],
            'expired': [e['permits'], e['five_years_or_more'], ten(e['by_years_past_end_date']), e['majors'], e['by_issuer_code']],
            'groups': {g: {'systems': T[g]['systems'], 'active': T[g]['active'], 'status': T[g]['active_health_based_by_status'], 'unaddressed_systems': T[g]['unaddressed']['systems'], 'addressed_systems': T[g]['addressed']['systems']} for g in GROUPS},
            'addressed_by_earlier_orders': T['own_program']['addressed']['every_formal_action_dated_before_period_began'],
            'orders': [[r['fields']['PWSID'], r['fields']['CASE_NUMBER'], r['fields']['Order Is Dated Before Every Listed Violation Began']] for r in recs if r['stream'] == 'epa_federal_drinking_water_order'],
            'looked_up': sum(T[g]['federal_orders']['systems_checked'] for g in GROUPS), 'report': T['epa_report'], 'apart': m['program']['state_issued_records_differ_from_epa_report'], 'in_report_terms': p['effective_continued_and_expired_by_issuer_code'],
            'epa_run': {r['fields']['PWSID']: [r['fields']['Tied By'], r['fields']['STATE_SERVED']] for r in recs if r['stream'] == 'epa_sdwis_areas_served'},
            'active': {r['fields']['PWSID'] for r in recs if r['stream'] == 'epa_sdwis_public_water_system' and r['fields']['PWS_ACTIVITY_CODE'] == 'A'}, 'names': {r['fields']['PWSID']: r['fields']['PWS_NAME'] for r in recs if r['stream'] == 'epa_sdwis_public_water_system'},
            'open_at': collections.Counter((r['fields']['PWSID'], r['fields']['VIOLATION_STATUS']) for r in recs if r['stream'] == 'epa_sdwis_health_based_violation_open_status')}


def washington(d):
    """Washington's packet has its own totals (P01 to P09, D01 to D12); the same facts are read from them and from its records."""
    m = load(d, 'manifest.json'); T = {t['id']: t['value'] for t in m['totals']}; recs = load(d, 'data/records.json')
    per = [r['fields'] for r in recs if r['stream'] == 'epa_icis_npdes_individual_permit']; tally = lambda it: dict(sorted(collections.Counter(it).items()))

    def past(code):
        ps = [f for f in per if f['PERMIT_STATUS_CODE'] == code]; ys = [whole_years(f['EXPIRATION_DATE']) for f in ps]
        return [len(ps), sum(y >= 5 for y in ys), sum(y >= 10 for y in ys), sum(f['MAJOR_MINOR_STATUS_FLAG'] == 'M' for f in ps), tally(f['AGENCY_TYPE_CODE'] for f in ps)]
    D9, D12, sys_ = T['D09'], T['D12'], {r['fields']['PWSID']: r['fields'] for r in recs if r['stream'] == 'epa_sdwis_public_water_system'}
    if past('ADC')[0] != T['P03']['continued'] or past('ADC')[1] != T['P04']['five_years_or_more'] or len(per) != T['P02']['count']:
        raise bc.BuildError("Washington's records and totals do not agree")
    rep = {(r['fields']['Report'].split('NPDES ')[1].split('-Issued')[0]): [int(r['fields'][c].replace(',', '')) for c in ('Universe', 'Backlogged')] for r in recs if r['stream'] == 'epa_npdes_backlog_report_fy2025' and r['fields']['State'] == 'WA' and 'Individual' in r['fields']['Report']}
    open_at = collections.Counter((r['fields']['PWSID'], r['fields']['VIOLATION_STATUS']) for r in recs if r['stream'] == 'epa_sdwis_health_based_violation_open_status')
    listed, tied = {x[0]: ['state served', ['WA']] for x in D9['listed_systems']}, {x[0]: [x[7], D12['another_state_listed'].get(x[0], [])] for x in D12['listed_systems']}
    at = lambda ids, s: len({p for (p, st) in open_at if st == s and p in ids})
    return {'name': 'Washington', 'bundle': m['bundle'], 'by_status': T['P02']['by_status'], 'individual': T['P02']['count'], 'continued': past('ADC'), 'expired': past('EXP'),
            'groups': {'own_program': {'systems': T['D01']['state_primacy'], 'active': T['D02']['active'], 'status': T['D04']['health_based_on_active_systems_by_status'], 'unaddressed_systems': T['D05']['systems'], 'addressed_systems': T['D06']['systems']},
                       'epa_listed': {'systems': D9['systems'], 'active': D9['active'], 'status': D9['active_health_based_by_status'], 'unaddressed_systems': at(listed, 'Unaddressed'), 'addressed_systems': at(listed, 'Addressed')},
                       'epa_tied': {'systems': D12['systems'], 'active': D12['by_activity']['A'], 'status': D12['active_health_based_by_status'], 'unaddressed_systems': at(tied, 'Unaddressed'), 'addressed_systems': at(tied, 'Addressed')}},
            'addressed_by_earlier_orders': T['D06']['every_formal_action_dated_before_period_began'],
            'orders': [[r['fields']['PWSID'], r['fields']['CASE_NUMBER'], 'yes'] for r in recs if r['stream'] == 'epa_federal_formal_order_at_water_system'] if T['D11']['pairs_dated_before_every_listed_violation_began'] == T['D11']['system_and_order_pairs'] else None,
            'looked_up': len({p for p, s in open_at if s == 'Unaddressed'}), 'report': {'state_issued': rep.get('State'), 'epa_issued': rep.get('EPA')}, 'apart': False,
            'in_report_terms': tally(f['AGENCY_TYPE_CODE'] for f in per if f['PERMIT_STATUS_CODE'] in ('EFF', 'ADC', 'EXP')),
            'epa_run': {**listed, **tied}, 'active': {p for p, f in sys_.items() if f['PWS_ACTIVITY_CODE'] == 'A'}, 'names': {p: f['PWS_NAME'] for p, f in sys_.items()}, 'open_at': open_at}


P = {}
codes = sorted({x for x in os.listdir(PACKETS) if len(x) == 2 and x.isupper()} | {'WA'})
if len(codes) != 57:
    raise bc.BuildError(f'{len(codes)} places, not 57')
for c in codes:
    d = WA if c == 'WA' else os.path.join(PACKETS, c)
    P[c] = {**(washington if c == 'WA' else every_state)(d), 'seal': sealed(d)}
ORDER = sorted(P, key=lambda c: P[c]['name'])
LANE = 'Luminari (EPA water lane)'
for c in ORDER:
    b.doc('m_' + c, os.path.join(WA if c == 'WA' else os.path.join(PACKETS, c), 'manifest.json'), f"Sealed packet {P[c]['bundle']} ({P[c]['name']}): its manifest, with the totals and every source", LANE, f"export-format/bundles/{P[c]['bundle']}", f"seal {P[c]['seal']}", READ)
man_in = load(CUTS, 'US', 'EXTRACT_MANIFEST.json')
ECHO = 'U.S. Environmental Protection Agency, Enforcement and Compliance History Online (ECHO)'
for key, base, z, rel in (('permits', 'ICIS_PERMITS', 'npdes_downloads', f'ICIS-NPDES download, dated {AS_OF}'), ('facilities', 'ICIS_FACILITIES', 'npdes_downloads', f'ICIS-NPDES download, dated {AS_OF}'), ('systems', 'SDWA_PUB_WATER_SYSTEMS', 'SDWA_latest_downloads', f'SDWIS download for {QUARTER}'),
                          ('geo', 'SDWA_GEOGRAPHIC_AREAS', 'SDWA_latest_downloads', f'SDWIS download for {QUARTER}'), ('violations', 'SDWA_VIOLATIONS_ENFORCEMENT', 'SDWA_latest_downloads', f'SDWIS download for {QUARTER}')):
    fn = f'{base}_US.csv'; m = man_in['files'][fn]
    b.doc(key, os.path.join(CUTS, 'US', fn), f"{m['from']}, the rows only this roll-up uses ({m['rows_kept']:,} of {m['rows_read']:,}): {m['rule']}", ECHO, f'https://echo.epa.gov/files/echodownloads/{z}.zip', rel, READ, expect_sha=m['sha256'])
b.doc('extract', os.path.join(CUTS, 'US', 'EXTRACT_MANIFEST.json'), "Record of the cut: each EPA file's sha256, the rule for choosing rows, rows read and rows kept", LANE, 'scripts/lanes/epa-water-us-2026-12/extract_us_inputs_v1.py in the Atlas repository', f'cut made {READ}', READ)
b.doc('faqs', os.path.join(PINNED, 'us', 'sdwa-faqs.html'), "Page: SDWA FAQs, with EPA's answer on who enforces where", ECHO, 'https://echo.epa.gov/help/sdwa-faqs', 'read 2026-12-22', READ)
D = lambda k: f'[D:{S(b.doc_by_key[k])}]'
FAQ = bc.norm(html.unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'(?s)<script.*?</script>|<style.*?</style>', ' ', open(b.doc_paths['faqs'], encoding='utf-8', errors='replace').read()))))
PRIMACY = 'EPA has primacy in Wyoming, the District of Columbia, and in Indian country, except for the Navajo Nation.'
QP = b.quote('faqs', 'answer on enforcement actions', PRIMACY, 'definition_text', FAQ, "the quote is found word for word in the page's text (tags, scripts and styles removed, entities unescaped, whitespace collapsed)")


def rows(key):
    with open(b.doc_paths[key], newline='', encoding='utf-8', errors='replace') as fh:
        yield from csv.DictReader(fh)


# EPA-run systems: which are shown where --------------------------------------------------------------------------------
at = collections.defaultdict(list)
for c in ORDER:
    for p in P[c]['epa_run']:
        at[p].append(c)
DOUBLE = {p: cs for p, cs in sorted(at.items()) if len(cs) > 1}
SYS = {r['PWSID']: r for r in rows('systems')}
SERVES, TRIBE = collections.defaultdict(set), collections.defaultdict(set)
for r in rows('geo'):
    if r['STATE_SERVED']: SERVES[r['PWSID']].add(r['STATE_SERVED'])
    if r['TRIBAL_CODE']: TRIBE[r['PWSID']].add(r['TRIBAL_CODE'])
NOWHERE = sorted(p for p in SYS if p not in at)
if any(SYS[p]['PWS_ACTIVITY_CODE'] == 'A' for p in NOWHERE) or not set(DOUBLE) <= set(SYS):
    raise bc.BuildError('an unplaced system is active, or a system shown twice is not in the national cut')
act_run = {p for c in P for p in P[c]['epa_run'] if p in P[c]['active']}
no_state = {p for c in P for p, (tie, served) in P[c]['epa_run'].items() if p in act_run and not served}
seen, twice = set(), collections.Counter()                                      # health-based violations at systems shown in more than one place
for r in rows('violations'):
    k = (r['PWSID'], r['VIOLATION_ID'])
    if r['PWSID'] in DOUBLE and k not in seen and SYS[r['PWSID']]['PWS_ACTIVITY_CODE'] == 'A':
        seen.add(k); twice[r['VIOLATION_STATUS']] += len(DOUBLE[r['PWSID']]) - 1
OUTSIDE = {r['EXTERNAL_PERMIT_NMBR']: r for r in rows('permits')}
OFAC = {r['NPDES_ID']: r for r in rows('facilities')}

add = lambda f: sum(f(P[c]) for c in ORDER)
own, run = (lambda f: sum(f(P[c]['groups']['own_program']) for c in ORDER)), (lambda f: sum(f(P[c]['groups'][g]) for c in ORDER for g in ('epa_listed', 'epa_tied')))
merge = lambda ds: dict(sorted(sum((collections.Counter(d) for d in ds), collections.Counter()).items()))
opened = {(p, s): k for c in P for (p, s), k in P[c]['open_at'].items()}
out_status = collections.Counter(r['PERMIT_STATUS_CODE'] for r in OUTSIDE.values())
out_exp = [r for r in OUTSIDE.values() if r['PERMIT_STATUS_CODE'] == 'EXP']
if out_status['ADC']:
    raise bc.BuildError('a continued permit numbered outside the 57 places: the wording here has no room for it')
pairs = [(c, *x) for c in ORDER for x in P[c]['orders']]
N = {'permits': {'individual': add(lambda x: x['individual']) + len(OUTSIDE), 'by_status': merge([P[c]['by_status'] for c in ORDER] + [out_status]), 'continued': add(lambda x: x['continued'][0]), 'five_years_or_more': add(lambda x: x['continued'][1]), 'continued_majors': add(lambda x: x['continued'][3]),
                 'continued_by_issuer_code': merge(P[c]['continued'][4] for c in ORDER),
                 'marked_expired': {'permits': add(lambda x: x['expired'][0]) + len(out_exp), 'five_years_or_more': add(lambda x: x['expired'][1]) + sum(whole_years(r['EXPIRATION_DATE']) >= 5 for r in out_exp), 'majors': add(lambda x: x['expired'][3]) + sum(r['MAJOR_MINOR_STATUS_FLAG'] == 'M' for r in out_exp),
                                    'by_issuer_code': merge([P[c]['expired'][4] for c in ORDER] + [collections.Counter(r['AGENCY_TYPE_CODE'] for r in out_exp)])}},
     'systems': own(lambda g: g['systems']) + len(at) + len(NOWHERE), 'active_systems': own(lambda g: g['active']) + len(act_run), 'epa_run_systems': len(at) + len(NOWHERE), 'epa_run_active': len(act_run), 'epa_run_active_no_state_listed': len(no_state),
     'epa_run_shown_in_more_than_one_jurisdiction': sorted(DOUBLE), 'epa_run_not_placed': NOWHERE,
     'health_based_by_status_active_systems': {s: sum(P[c]['groups'][g]['status'].get(s, 0) for c in ORDER for g in GROUPS) - twice[s] for s in sorted(STATUSES)},
     'unaddressed_active': {'systems': len({p for p, s in opened if s == 'Unaddressed'}), 'violations': sum(k for (p, s), k in opened.items() if s == 'Unaddressed')},
     'federal_orders': {'system_and_order_pairs': len({(p, k) for _, p, k, _ in pairs}), 'distinct_orders': len({k for _, _, k, _ in pairs}), 'pairs_dated_before_every_listed_violation_began': sum(x[3] == 'yes' for x in {(p, k): (0, p, k, y) for _, p, k, y in pairs}.values()), 'pairs_as_shown_in_the_packets': len(pairs)}}
if N['unaddressed_active']['violations'] != N['health_based_by_status_active_systems']['Unaddressed']:
    raise bc.BuildError('two ways of counting the Unaddressed violations differ')

# records: two per place, one for each subject, both read from the place's sealed manifest ----------------------------------------------------
ST_P, ST_W, ST_S, ST_G, ST_O, ST_F = 'luminari_place_permit_counts', 'luminari_place_drinking_water_counts', 'epa_sdwis_public_water_system', 'epa_sdwis_areas_served', 'epa_icis_npdes_individual_permit', 'epa_icis_npdes_permit_facility'
RP, RW, RS, RG, RO = {}, {}, {}, {}, {}
fig = lambda v: '' if v is None else ' of '.join(n(x) for x in reversed(v))
for c in ORDER:
    x = P[c]; g = x['groups']; other = lambda d: sum(k for i, k in d.items() if i not in ('ST6', 'EP6'))
    f = {'Place': x['name'], 'As Of': AS_OF, 'Individual Permits, Every Status': str(x['individual']), 'Effective (EFF)': str(x['by_status'].get('EFF', 0))}
    for w, v in (('Administratively Continued (ADC)', x['continued']), ('Expired (EXP)', x['expired'])):
        f.update({w: str(v[0]), w + ', Five Whole Years Or More Past End Date': str(v[1]), w + ', Ten Or More': str(v[2]), w + ', At Major Facilities': str(v[3]), w + ', State-Issued (ST6)': str(v[4].get('ST6', 0)), w + ', EPA-Issued (EP6)': str(v[4].get('EP6', 0)), w + ', Other Issuer Codes': str(other(v[4]))})
    f.update({'EPA Report, State-Issued, Backlogged Of Universe': fig(x['report']['state_issued']), 'EPA Report, EPA-Issued, Backlogged Of Universe': fig(x['report']['epa_issued']), 'State-Issued Effective, Continued Or Expired In The File': str(x['in_report_terms'].get('ST6', 0)),
              'State-Issued Counts Far Apart': 'yes' if x['apart'] else 'no'})
    RP[c] = b.record(ST_P, f"seal {x['seal']}", 'place:' + c, 'luminari_place_code', x['name'], f, 'm_' + c)
    f = {'Place': x['name'], 'Quarter': QUARTER}
    for k, w in zip(GROUPS, ('Own Program', 'Under An EPA Region, Listed Here', 'Under An EPA Region, Not Listed Here')):
        f.update({f'{w}: Systems': str(g[k]['systems']), f'{w}: Active': str(g[k]['active']), f'{w}: Unaddressed At Systems': str(g[k]['unaddressed_systems']), f'{w}: Addressed At Systems': str(g[k]['addressed_systems']), **{f'{w}: {s}': str(g[k]['status'].get(s, 0)) for s in STATUSES}})
    f.update({'Addressed, Every Formal Action Dated Before The Period Began': str(x['addressed_by_earlier_orders']), 'Systems Looked Up For Federal Orders': str(x['looked_up']), 'Systems With A Federal Order': str(len({o[0] for o in x['orders']})), 'System And Order Pairs': str(len(x['orders'])),
              'Pairs Dated Before Every Listed Violation Began': str(sum(o[2] == 'yes' for o in x['orders'])), 'Pairs Dated On Or After The First Began': str(sum(o[2] != 'yes' for o in x['orders']))})
    RW[c] = b.record(ST_W, f"seal {x['seal']}", 'place:' + c, 'luminari_place_code', x['name'], f, 'm_' + c)
SC = ['PWSID', 'PWS_NAME', 'PRIMACY_AGENCY_CODE', 'PRIMACY_TYPE', 'EPA_REGION', 'PWS_ACTIVITY_CODE', 'PWS_TYPE_CODE', 'OWNER_TYPE_CODE']
PC, FC = ['EXTERNAL_PERMIT_NMBR', 'PERMIT_NAME', 'PERMIT_STATUS_CODE', 'MAJOR_MINOR_STATUS_FLAG', 'AGENCY_TYPE_CODE', 'EXPIRATION_DATE'], ['NPDES_ID', 'FACILITY_NAME', 'CITY', 'STATE_CODE', 'FACILITY_UIN']
b.columns_kept.update({ST_P: {'manifest.json': ['totals']}, ST_W: {'manifest.json': ['totals']}, ST_S: {'SDWA_PUB_WATER_SYSTEMS.csv': SC}, ST_G: {'SDWA_GEOGRAPHIC_AREAS.csv': ['STATE_SERVED', 'TRIBAL_CODE']}, ST_O: {'ICIS_PERMITS.csv': PC}, ST_F: {'ICIS_FACILITIES.csv': FC}})
for p in sorted(set(DOUBLE) | set(NOWHERE)):
    RS[p] = b.record(ST_S, f'SDWIS download for {QUARTER}', 'pws:' + p, 'epa_sdwis_pwsid', SYS[p]['PWS_NAME'], {k: SYS[p][k] for k in SC}, 'systems')
    RG[p] = b.record(ST_G, f'SDWIS download for {QUARTER}', 'pws:' + p, 'epa_sdwis_pwsid', SYS[p]['PWS_NAME'], {'PWSID': p, 'STATE_SERVED': sorted(SERVES[p]), 'TRIBAL_CODE': sorted(TRIBE[p]), 'Shown In The Packets Of': [P[c]['name'] for c in at.get(p, [])]}, 'geo')
for p in sorted(OUTSIDE):
    RO[p] = [b.record(ST_O, f'ICIS-NPDES download, dated {AS_OF}', 'npdes:' + p, 'epa_npdes_permit_number', OUTSIDE[p]['PERMIT_NAME'], {k: OUTSIDE[p][k] for k in PC}, 'permits'),
             b.record(ST_F, f'ICIS-NPDES download, dated {AS_OF}', 'npdes:' + p, 'epa_npdes_permit_number', OUTSIDE[p]['PERMIT_NAME'], {k: OFAC[p][k] for k in FC}, 'facilities')]
b.total('national', 'The 57 places together, no system or violation counted twice', N, 'permits; water systems; distinct (PWSID, VIOLATION_ID) violations; federal orders', "the sum of the places' sealed packets; permits include the ones numbered outside the 57 places; a system shown in two packets is counted once", ['m_' + c for c in ORDER] + ['permits', 'systems', 'geo', 'violations'])
b.total('places', 'Each packet and its seal', {c: {'name': P[c]['name'], 'bundle': P[c]['bundle'], 'seal': P[c]['seal']} for c in ORDER}, 'packets', 'every file of each packet was checked against its sealed list before it was read', ['m_' + c for c in ORDER])

GID = {}
for k, typ, item, why, blocks, where in (
    ('state', 'not_read', "The states' own permit and drinking water systems were not read. EPA's files are the national copy and can lag, and each state enters its records its own way.", 'the same word can be used differently from one place to the next', 'any comparison of one place with another', "each place's own agencies"),
    ('law', 'not_read', "Whether a state's law continues a permit past its end date was read for Washington only.", '40 CFR 122.6(d) lets a state continue a permit only if state law allows', 'any statement that a state-issued permit past its end date is, or is not, still in force', "each state's own code"),
    ('expired', 'not_in_files', 'What the status word Expired means for a given permit is not stated in the file: replaced, closed, or still discharging is not known.', 'two agencies can use the word for different things', 'any statement about what a facility with an Expired permit is doing', 'the permitting agency'),
    ('orders', 'not_read', "The federal orders themselves were not read, only EPA's date, status and summary. A case EPA lists without a facility ID would not be found.", 'an order says what it requires', 'any statement of what an order covers, or that its terms were or were not met', "EPA's enforcement docket"),
    ('nowhere', 'not_placed', f'{len(NOWHERE)} systems directly under an EPA region, none active, list no state and have no usable tribe code or ID number. They are named here and in no place\'s packet.', 'they belong somewhere, and the file does not say where', 'any statement that every one of them is shown under its place', "EPA's regional drinking water programs"),
    ('later', 'later_version', 'Discharge monitoring, effluent violations, inspections and permit enforcement are later versions.', 'they say what a permit holder released and what was done about it', 'any statement about discharges or about enforcement under a permit', "EPA's ICIS-NPDES and discharge monitoring files")):
    GID[k] = b.gap(typ, item, why, blocks, where)
G = lambda k: f'[G:{S(GID[k])}]'

FND = []


def finding(k, title, definition, duty, domain, statement, places, recs, notes, not_shown, qs=()):
    fid = b.finding('epa.' + definition, '1', 'found', ['documented_anomaly'], [domain], statement, list(qs), [recs[c] for c in places], len(places), 'places', not_shown, extra={'title': title, 'duty_holder': duty, 'reading_notes': notes, 'key_item': k})
    FND.append({'k': k, 'id': fid, 'title': title, 'duty': duty, 'statement': statement, 'notes': notes, 'not_shown': not_shown, 'count': len(places)})


F = lambda x: f"[F:{S(x['id'])}]"
having = lambda f: [c for c in ORDER if f(P[c])]
E, U, H, O = N['permits']['marked_expired'], N['unaddressed_active'], N['health_based_by_status_active_systems'], N['federal_orders']
LAG = "EPA's files are the national copy, and each state enters its records its own way, so a larger count is not a worse record"
finding('N01', f"{n(N['permits']['continued'])} individual discharge permits are past their end date and marked Administratively Continued", 'npdes_continued_by_place', 'the permitting authority named in each packet', 'clean_water',
        f"In EPA's file of {AS_OF}, {n(N['permits']['continued'])} individual permits carry the status Administratively Continued. {n(N['permits']['five_years_or_more'])} are five whole years or more past the end date printed on them. {n(N['permits']['continued_by_issuer_code'].get('EP6', 0))} were issued by EPA.",
        having(lambda x: x['continued'][0]), RP, ["Administratively Continued is EPA's status word; these rows are a record of how long the old terms have stood, not breaches", LAG], ['whether each renewal application was on time', "whether each state's own law continues these permits", 'why any of them has not been reissued'])
finding('N02', f"{n(E['permits'])} more are past their end date and marked Expired", 'npdes_expired_by_place', 'the permitting authority named in each packet', 'clean_water',
        f"In the same file, {n(E['permits'])} individual permits carry the status Expired. {n(E['five_years_or_more'])} are five whole years or more past the end date. {n(len(out_exp))} of the {n(E['permits'])} have numbers outside the 57 places and are listed apart.",
        having(lambda x: x['expired'][0]), RP, ["Expired is EPA's status word; the file does not say what it means for any one permit", 'Continued and Expired are kept as two counts because the file uses two words; nothing here says either one means a permit is, or is not, still in force', LAG], ['what the status means for each permit', 'whether any facility is still discharging'])
finding('N03', f"{n(U['violations'])} health-based drinking water violations are marked Unaddressed at {n(U['systems'])} active systems", 'sdwis_unaddressed_by_place', 'the primacy agency named in each packet', 'drinking_water',
        f"In EPA's file for {QW}, {n(U['violations'])} health-based violations at {n(U['systems'])} active water systems carry EPA's status Unaddressed. {n(sum(k for (p, s), k in opened.items() if s == 'Unaddressed' and p in at))} of them are at {n(len({p for p, s in opened if s == 'Unaddressed' and p in at}))} systems the file puts directly under an EPA region. No system is counted twice.",
        having(lambda x: any(x['groups'][g]['status'].get('Unaddressed') for g in GROUPS)), RW, ["Unaddressed is EPA's status word: not Resolved or Archived, and not addressed by formal enforcement", "it does not say that nothing was done, only that EPA's drinking water file links no formal action to these violations", LAG],
        ['why any of them stands Unaddressed, or any plan or date for it', 'any sampling result'])
finding('N04', f"{n(H['Archived'])} health-based violations on active systems are marked Archived", 'sdwis_archived_by_place', 'the primacy agency named in each packet', 'drinking_water',
        f"In the same file, {n(H['Archived'])} health-based violations at active water systems carry the status Archived, beside {n(H['Resolved'])} Resolved, {n(H['Addressed'])} Addressed and {n(H['Unaddressed'])} Unaddressed.",
        having(lambda x: any(x['groups'][g]['status'].get('Archived') for g in GROUPS)), RW, ["Archived is EPA's status word: not Resolved, and more than five years past the end of the noncompliance period", 'it does not show whether the water came back into compliance, only that the record holds no resolving action', LAG], ['whether the water came back into compliance in any of these cases'])
finding('N05', f"{n(N['epa_run_active'])} active water systems are directly under an EPA region, and EPA's file lists no state for {n(N['epa_run_active_no_state_listed'])} of them", 'sdwis_epa_run_by_place', 'EPA, by region', 'drinking_water',
        f"An EPA region is the primacy agency for {n(N['epa_run_systems'])} water systems, {n(N['epa_run_active'])} of them active. The file lists no state for {n(N['epa_run_active_no_state_listed'])} of the active ones. {n(len(at))} are shown in a place's packet, {n(len(DOUBLE))} of those in more than one, and {n(len(NOWHERE))} could be given no place.",
        having(lambda x: x['epa_run']), RW, ["EPA is the primacy agency for these systems, so the record shown is EPA's own", "by EPA's own page it also has primacy in Wyoming and the District of Columbia; the file puts those systems under the codes WY and DC, so they are counted in the first drinking water table and not here", "a system EPA lists as serving a place is shown apart from one tied to it only by a tribe code or an ID number, which is a pattern and not proof"], ["why EPA's file leaves the state blank", 'where any of them is: no address was used to place one'], [QP])
finding('N06', f"Federal orders at systems with an Unaddressed violation, in {len(having(lambda x: x['orders']))} places", 'federal_drinking_water_orders_by_place', 'EPA (issuer of the orders)', 'drinking_water',
        f"EPA's case file of {CASES} holds {n(O['distinct_orders'])} final drinking water orders at systems with an Unaddressed violation, {n(O['system_and_order_pairs'])} system and order pairs: {n(O['pairs_dated_before_every_listed_violation_began'])} dated before every violation listed at that system began, and "
        f"{n(O['system_and_order_pairs'] - O['pairs_dated_before_every_listed_violation_began'])} dated on or after the first one began.",
        having(lambda x: x['orders']), RW, ["an order is tied to a system by EPA's facility ID, never by name", 'the date alone is compared; nothing here says that an order covers, or does not cover, a violation listed, or that its terms were or were not met'], ['the text of any order', 'whether its terms were met'])
APART = having(lambda x: x['apart'])
finding('N07', f"In {len(APART)} places EPA's file and EPA's own report count very different numbers of state-issued permits", 'npdes_report_and_file_far_apart', 'EPA Office of Water (publisher of the report)', 'clean_water',
        f"EPA's report for the end of fiscal year 2025 rests on data as of {REPORTED}. In {len(APART)} places the number of state-issued individual permits it counts and the number EPA's file of {AS_OF} marks Effective, Continued or Expired are more than 10 percent and at least 10 permits apart. No percentage is given for those places, and no reason for the difference.",
        APART, RP, ['the report and the file are 14 months apart; they are set side by side and no change is computed', "EPA's report does not print which permits it counted"], ['which permits EPA counted in its report', 'why the two counts differ'])

# reports ----------------------------------------------------------------------------------------------------------------------------------
TITLE = "United States: water permits and drinking water in 57 places, from EPA's own records"
nm = lambda c: P[c]['name']
syn = [f'# {TITLE}', '', f"Scope: the 50 states, the District of Columbia, five territories and the Navajo Nation, in alphabetical order. Permits are as of {AS_OF}; drinking water is for {QW}; federal cases are as of {CASES}. {D('extract')}",
       f"Method: every figure is the sum of the places' own sealed packets, and no system or violation is counted twice. The places are not compared or put in order of size. {G('state')}", '', '## At a glance', ''] + [f"- {x['title']}. {F(x)}" for x in FND]
syn += ['', '## How to read the words', '', f"- Continued and Expired are two of EPA's status words for a permit past its end date. They are counted side by side and never merged. {G('law')} {G('expired')}",
        f"- Unaddressed does not say that nothing was done, only that EPA's drinking water file links no formal action to the violation. {G('state')}", '', "## What public files can't show", ''] + [f"- {g['required_item']} [G:{S(g['gap_id'])}]" for g in sorted(b.gaps, key=lambda g: list(GID.values()).index(g['gap_id']))]
syn += ['', '_This synopsis is sealed inside the bundle, ahead of the reports._']
d0 = D('extract')
rec = ['# Report 01: the 57 places', '', f"## Discharge permits (EPA's file of {AS_OF})", '', f"_Individual permits, current version. Continued and Expired are EPA's two status words, each with the number five whole years or more past the end date. The issuer is the one in the permit record; other codes are Pennsylvania's conservation districts, as EPA's file names them. {d0}_", '',
       f"| Place | Individual permits, every status | Effective | Continued | Five years or more | Expired | Five years or more | Continued or Expired: state-issued | EPA-issued | Other codes | Record {d0} |", '|---|---|---|---|---|---|---|---|---|---|---|']
for c in ORDER:
    x = P[c]; both = merge([x['continued'][4], x['expired'][4]])
    rec.append(f"| {nm(c)} | {n(x['individual'])} | {n(x['by_status'].get('EFF', 0))} | {n(x['continued'][0])} | {n(x['continued'][1])} | {n(x['expired'][0])} | {n(x['expired'][1])} | {n(both.get('ST6', 0))} | {n(both.get('EP6', 0))} | {n(sum(both.values()) - both.get('ST6', 0) - both.get('EP6', 0))} | [R:{S(RP[c])}] |")
rec += ['', f"## Drinking water: each place's own program (EPA's file for {QW})", '', f"_Systems whose primacy agency in EPA's file is the place itself. EPA's page says: \"{PRIMACY}\" [Q:{S(QP)}] The file puts Wyoming's and the District's systems under WY and DC, so they are here. Health-based violations at active systems, by EPA's status. {d0}_", '',
        f"| Place | Systems | Active | Unaddressed | At systems | Addressed | At systems | Archived | Resolved | Record {d0} |", '|---|---|---|---|---|---|---|---|---|---|']
for c in ORDER:
    g = P[c]['groups']['own_program']; s = lambda k: n(g['status'].get(k, 0))
    rec.append(f"| {nm(c)} | {n(g['systems'])} | {n(g['active'])} | {s('Unaddressed')} | {n(g['unaddressed_systems'])} | {s('Addressed')} | {n(g['addressed_systems'])} | {s('Archived')} | {s('Resolved')} | [R:{S(RW[c])}] |")
rec += ['', '## Drinking water: systems directly under an EPA region', '', f"_Listed: EPA's file lists the place as served. Tied: it does not, and only a tribe code or an ID number ties the system to the place. The two are never added to each other or to the table above. {d0}_", '',
        f"| Place | Listed: systems | Active | Unaddressed | Addressed | Archived | Tied: systems | Active | Unaddressed | Addressed | Archived | Record {d0} |", '|---|---|---|---|---|---|---|---|---|---|---|---|']
for c in ORDER:
    if P[c]['epa_run']:
        a, t = (P[c]['groups'][k] for k in ('epa_listed', 'epa_tied'))
        rec.append(f"| {nm(c)} | " + ' | '.join(f"{n(g['systems'])} | {n(g['active'])} | {n(g['status'].get('Unaddressed', 0))} | {n(g['status'].get('Addressed', 0))} | {n(g['status'].get('Archived', 0))}" for g in (a, t)) + f" | [R:{S(RW[c])}] |")
none = [nm(c) for c in ORDER if not P[c]['epa_run']]
rec += ['', f"- No system directly under an EPA region is shown for: {', '.join(none)}. {d0}", '', f"## Federal drinking water orders (EPA's case file of {CASES})", '', f"_Looked up for every active system with an Unaddressed health-based violation, by EPA facility ID. Two dated groups; the date alone is compared. {G('orders')}_", '',
        f"| Place | Systems looked up | With an order | System and order pairs | Dated before every listed violation began | Dated on or after the first began | Record {d0} |", '|---|---|---|---|---|---|---|']
for c in ORDER:
    o = P[c]['orders']
    if P[c]['looked_up']:
        rec.append(f"| {nm(c)} | {n(P[c]['looked_up'])} | {n(len({x[0] for x in o}))} | {n(len(o))} | {n(sum(x[2] == 'yes' for x in o))} | {n(sum(x[2] != 'yes' for x in o))} | [R:{S(RW[c])}] |")
rec += ['', f"## EPA's own backlog report beside the file (the report's data are as of {REPORTED})", '', f"_Backlogged of universe, as EPA prints them, for permits the state issues and permits EPA issues. No change is computed between the two dates. {d0}_", '',
        f"| Place | State-issued: report | State-issued: the file's Effective, Continued and Expired | EPA-issued: report | Far apart | Record {d0} |", '|---|---|---|---|---|---|']
for c in ORDER:
    r = P[c]['report']
    rec.append(f"| {nm(c)} | {fig(r['state_issued']) or 'none listed'} | {n(P[c]['in_report_terms'].get('ST6', 0))} | {fig(r['epa_issued']) or 'none listed'} | {'yes' if P[c]['apart'] else 'no'} | [R:{S(RP[c])}] |")
rec += ['', f"## Systems directly under an EPA region, shown in more than one place", '', f"_Each is counted once in the national figures. {D('systems')} {D('geo')}_", '', f"| System ID | Name as EPA prints it | Shown in the packets of | State served, as EPA lists it | Record {D('systems')} |", '|---|---|---|---|---|']
cell = lambda s: bc.norm(s).replace('|', '/')
rec += [f"| {p} | {cell(SYS[p]['PWS_NAME'])} | {', '.join(nm(c) for c in cs)} | {', '.join(sorted(SERVES[p])) or '(blank)'} | [R:{S(RS[p])}] [R:{S(RG[p])}] |" for p, cs in DOUBLE.items()]
rec += ['', '## Systems directly under an EPA region that could be given no place', '', f"_None is active. EPA's file lists no state for them, and neither a tribe code nor the ID number names one place. {D('systems')} {G('nowhere')}_", '', f"| System ID | Name as EPA prints it | EPA region | Record {D('systems')} |", '|---|---|---|---|']
rec += [f"| {p} | {cell(SYS[p]['PWS_NAME'])} | {int(SYS[p]['PRIMACY_AGENCY_CODE'])} | [R:{S(RS[p])}] [R:{S(RG[p])}] |" for p in NOWHERE]
rec += ['', '## Individual permits numbered outside the 57 places', '', f"_Their numbers begin with other letters. They are in the national permit counts and in no place's packet. {D('permits')}_", '', f"| Permit | Name as EPA prints it | Facility, city, state | EPA status | Issuer code | End date | Record {D('permits')} |", '|---|---|---|---|---|---|---|']
us = lambda s: f'{s[6:]}-{s[:2]}-{s[3:5]}' if s else '(blank)'
rec += [f"| {p} | {cell(r['PERMIT_NAME'])} | {cell(', '.join(x for x in (OFAC[p]['FACILITY_NAME'], OFAC[p]['CITY'], OFAC[p]['STATE_CODE']) if x))} | {r['PERMIT_STATUS_CODE']} | {r['AGENCY_TYPE_CODE'] or '(blank)'} | {us(r['EXPIRATION_DATE'])} | [R:{S(RO[p][0])}] [R:{S(RO[p][1])}] |" for p, r in sorted(OUTSIDE.items())]
rec += ['', '## Each packet and its seal', '', f"_Every permit, system, violation and order is named in the place's own packet. Washington's packet is in its own, longer form. {d0}_", '', f"| Place | Packet | Seal | Source {d0} |", '|---|---|---|---|'] + [f"| {nm(c)} | {P[c]['bundle']} | {P[c]['seal']} | {D('m_' + c)} |" for c in ORDER]
rec += ['', '## Sources read here directly', ''] + [f"- {x['file_name']}: {x['doc_type']}; {x['source_party']}; {x['release']}; sha256 {x['doc_id']} [D:{S(x['doc_id'])}]" for x in sorted(b.documents, key=lambda x: x['file_name']) if x['file_name'] != 'manifest.json']
cap = lambda s: s[0].upper() + s[1:] + '.'
fin = ['# Report 02: findings', '', '## The findings at a glance', '', f"| Finding | How many | Status | Kind | Duty-holder | Source {d0} |", '|---|---|---|---|---|---|'] + [f"| {x['title']} | {x['count']} places | found | Documented anomaly | {x['duty']} | {F(x)} |" for x in FND]
fin += ['', '## How each label is given', '', f"- Found: {bc.STATUS_RULE['found']}. {d0}", f"- Documented anomaly: {bc.KIND_RULE['documented_anomaly']}. {d0}"]
OWN_T, RUN_T = f"Drinking water: each place's own program (EPA's file for {QW})", 'Drinking water: systems directly under an EPA region'
TABLE = {'N01': f"Discharge permits (EPA's file of {AS_OF})", 'N02': f"Discharge permits (EPA's file of {AS_OF})", 'N03': f'{OWN_T}" and "{RUN_T}', 'N04': f'{OWN_T}" and "{RUN_T}', 'N05': RUN_T, 'N06': f"Federal drinking water orders (EPA's case file of {CASES})", 'N07': f"EPA's own backlog report beside the file (the report's data are as of {REPORTED})"}
for x in FND:
    fin += ['', f"## {x['title']}", '', f"Duty-holder: {x['duty']}. {F(x)}", '', f"{x['statement']} {F(x)}", '', f"- The places are listed in report 01, under \"{TABLE[x['k']]}\". {F(x)}"] + ([f"- The places are: {', '.join(nm(c) for c in APART)}. {F(x)}"] if x['k'] == 'N07' else [])
    fin += ['', '### How to read this', ''] + [f'- {cap(s)} {F(x)}' for s in x['notes']] + ['', "### What these files can't show", ''] + [f'- {cap(s)} {F(x)}' for s in x['not_shown']]
gap = ['# Report 03: gaps and conflicts', '', '## What is missing, and what each gap holds back', ''] + [f"- {g['required_item']} Why it matters: {g['why_required']}. Holds back: {g['blocks']}. Would come from: {g['where_it_usually_comes_from']}. [G:{S(g['gap_id'])}]" for g in sorted(b.gaps, key=lambda g: list(GID.values()).index(g['gap_id']))]
gap += ['', '## Conflicts between documents', '', f"- In {len(APART)} places EPA's report and EPA's file count very different numbers of state-issued permits. Both are printed, neither is corrected, and no reason is given. {F(FND[-1])}", f"- No other conflict between two documents is recorded here; each packet lists its own. {d0}"]
M1 = 'm_' + ORDER[0]
pk = ['# Report 04: findings packet', '', '## How to check this yourself', '',
      f"- Take any place's packet, recompute its seal from its files, and compare it with the seal in report 01. {D(M1)}",
      f"- Add the places' figures, then take out what two packets both show: the {len(DOUBLE)} systems listed in report 01 and their violations. {D('systems')} {D('violations')}",
      f"- Then add what no packet holds: the {len(NOWHERE)} systems that could be given no place, and the {len(OUTSIDE)} permits numbered outside the 57 places. {D('systems')} {D('permits')}",
      f"- The answer key (US_EPA_WATER_KEY) was counted twice with separate code, and its counts were committed before this builder was written. {D('extract')}", '', '## Each finding and its records', '']
pk += [f"- {x['title']}: {x['count']} places; {x['count']} records. {F(x)}" for x in FND]
parts = sp.slice_parts(NAME, 57, 'places', b.records, b.findings, b.quotes, list(b.entities.values()), owner_streams=set(), extra_spines=[], populations={}, domain='environment_water', jurisdiction='US',
                       extra_index={'as_of': {'permits': AS_OF, 'drinking_water': QUARTER}, 'spine_note': "The roll-up has no spine of its own; each place's packet carries epa_registry."})
if any(f['visibility'] != 'public' for f in b.findings):
    raise bc.BuildError('a finding rests on a single record')
cover = {'what': "This is a collection of public records about water in 57 places, drawn from files the U.S. Environmental Protection Agency publishes: its record of discharge permits, its record of public drinking water systems and the health-based violations logged against them, and its file of federal enforcement cases. "
                 "Each place has a sealed packet of its own, where every permit, system, violation and order is named. This roll-up adds them up and sets the places side by side in alphabetical order. EPA's files are the national copy, and each state enters its records its own way, so the places are not compared. Nothing here is an opinion.",
         'short': [x['title'] + '.' for x in FND], 'who': ["The permitting authority and the primacy agency are named in each place's packet, from the record itself.", 'EPA, by region, for the permits it issues and the water systems directly under it.'], 'subject_place': 'United States'}
res = b.write(OUT, {'report/00-synopsis.md': syn, 'report/01-record.md': rec, 'report/02-findings.md': fin, 'report/03-gaps-and-conflicts.md': gap, 'report/04-findings-packet.md': pk}, {
    'key': 'US_EPA_WATER_KEY_v0.2.json', 'form': 'national_roll_up', 'cover': cover, 'as_of': {'permits': AS_OF, 'drinking_water': QUARTER, 'federal_cases': CASES, 'epa_backlog_report': REPORTED, 'note': 'No figure combines two dates.'}, 'order': 'alphabetical by place name',
    'visibility_rule': 'public by default; admin only where an item rests on a single piece of evidence (Alexander, 2026-12-19 09:21 UTC). Every finding here rests on two or more sealed packets.', 'extract': {'script': 'extract_us_inputs_v1.py', 'files': man_in['files']}}, extra_files=parts)
mp = os.path.join(OUT, 'export_meta.json')
meta = json.load(open(mp)); meta['built_by'] = 'Claude (EPA water lane)'
open(mp, 'w').write(bc.canon(meta))
print('US', res['seal'][:16], 'records', res['records'], 'findings', res['findings'])
