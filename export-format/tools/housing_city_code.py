"""City code records at HUD housing (housing builder 0.11.0; key export.key.us-housing-city-code-2026-12 v0.8, committed before the seven cities it adds were written here).

Alexander, 2026-12-23 03:47 UTC: "Go." to building the city code violations of eight cities into the housing bundles of their seven states;
2026-12-23 05:59 UTC: "Build all seven" more (six public where address and map both match, Indianapolis admin only).
The layer is on only when the inputs manifest holds city_ties_<st>.json; without it a state's bundle is built exactly as before.

What it does: it takes the addresses found to be the same from the pinned tie list (match.py, checked by a second recount written apart from it),
measures the distance between HUD's point and the city's point again from the two pinned sources, reads every city record at those places, counts
them itself, and stops if a place moves across the 250 metre line. No city file prints a HUD property number, so no tie is an official ID match.

Decided by Alexander, 2026-12-22 18:34 UTC: a tie on address and map location is public with its label; a tie on address only is admin only.
Not carried: apartments, stories and units, inspectors' or complainants' words, Boston contact addresses, Philadelphia's present parcel owner, and the
address text of Austin's file and of the seven added cities' (it can end in a unit number). The added cities' input files hold one line per record, made by final8.py.
"""
import collections, csv, hashlib, json, math, os, re

from bundle_core import BuildError, norm

KEY_ID = 'export.key.us-housing-city-code-2026-12 v0.8'
TWO = 'address and map location match, not an official ID'
ONE = 'address match only'
METRES = 250
P_ = 'export.housing.'
LISTS = ('assisted', 'public housing')
LIST_WORDS = {'assisted': "HUD-assisted properties", 'public housing': 'public housing addresses'}
TIES_TYPE, WORDS_TYPE = 'lane_join_table', 'city_data_dictionary'

# city -> name, state, the cities' files: (document key, input file, document type, dataset ID)
CITIES = {
    'nyc': dict(name='New York City', ST='NY', party='City of New York, Department of Housing Preservation and Development (NYC Open Data)',
                files=[('nyc', 'city_nyc_violations.csv', 'socrata_export', 'wvxf-dwi5'), ('nycha', 'city_nyc_nycha_violations.csv', 'socrata_export', 'im9z-53hg')]),
    'chi': dict(name='Chicago', ST='IL', party='City of Chicago, Department of Buildings (Chicago Data Portal)', files=[('chi', 'city_chi_violations.csv', 'socrata_export', '22u3-xenr')]),
    'la': dict(name='Los Angeles', ST='CA', party='City of Los Angeles, Department of Building and Safety and Housing Department (DataLA)',
               files=[('ladbs_open', 'city_la_building_safety_open.csv', 'socrata_export', 'u82d-eh7z'), ('ladbs_closed', 'city_la_building_safety_closed.csv', 'socrata_export', 'rken-a55j'),
                      ('lahd', 'city_la_housing_department.csv', 'socrata_export', 'cr8f-uc4j')]),
    'sf': dict(name='San Francisco', ST='CA', party='City and County of San Francisco, Department of Building Inspection (DataSF)', files=[('sf', 'city_sf_notices_of_violation.csv', 'socrata_export', 'nbtm-fbw5')]),
    'bos': dict(name='Boston', ST='MA', party='City of Boston, Inspectional Services (Analyze Boston)', files=[('bos', 'city_bos_violations.csv', 'api_read', '800a2663-1d6a-46e7-9356-bedb70f5332c')]),
    'phl': dict(name='Philadelphia', ST='PA', party='City of Philadelphia, Department of Licenses and Inspections (OpenDataPhilly)', files=[('phl', 'city_phl_violations.csv', 'api_read', 'violations')]),
    'aus': dict(name='Austin', ST='TX', party='City of Austin, Development Services (Austin Open Data Portal)',
                files=[('aus_cases', 'city_aus_complaint_cases.csv', 'socrata_export', '6wtj-zbtb'), ('aus_rop', 'city_aus_repeat_offender_cases.csv', 'socrata_export', 'cdze-ufp8')]),
    'cin': dict(name='Cincinnati', ST='OH', party='City of Cincinnati, Department of Buildings and Inspections (Open Data Cincinnati)', files=[('cin', 'city_cin_code_enforcement.csv', 'socrata_export', 'cncm-znd6')]),
    'cle': dict(name='Cleveland', ST='OH', party='City of Cleveland, Department of Building and Housing (Cleveland Open Data)', files=[('cle', 'city_cle_violation_notices.csv', 'api_read', 'Complaint_Violation_Notices')]),
    'col': dict(name='Columbus', ST='OH', party='City of Columbus, Department of Building and Zoning Services map server', files=[('col', 'city_col_code_enforcement_cases.csv', 'api_read', 'BuildingZoning/23')]),
    'pit': dict(name='Pittsburgh', ST='PA', party='City of Pittsburgh, Department of Permits, Licenses, and Inspections (Western Pennsylvania Regional Data Center)',
                files=[('pit', 'city_pit_case_files.csv', 'api_read', '70c06278-92c5-4040-ab28-17671866f81c')]),
    'det': dict(name='Detroit', ST='MI', party='City of Detroit, Department of Administrative Hearings (Detroit Open Data)', files=[('det', 'city_det_blight_tickets.csv', 'api_read', 'blight_tickets')]),
    'ind': dict(name='Indianapolis', ST='IN', party='City of Indianapolis (Open Indy Data Portal)', files=[('ind', 'city_ind_code_enforcement.csv', 'api_read', 'OpenData_NonSpatial/1')]),
    'lou': dict(name='Louisville', ST='KY', party='Louisville Metro Government, Codes and Regulations (Louisville Open Data)', files=[('lou', 'city_lou_site_visits.csv', 'api_read', 'PM_SiteVisit_Violations')]),
    'stl': dict(name='St. Louis', ST='MO', party='City of St. Louis, Building Division (St. Louis city permits site)', files=[('stl', 'city_stl_inspections.csv', 'api_read', 'GetAllInspectionsReporting')])}
OPEN = {'nyc': 'Open', 'chi': 'OPEN', 'phl': 'OPEN', 'sf': 'active', 'cle': 'active violation: Yes', 'pit': 'In Violation or In Court'}   # the city's own word; no other file prints a column an open count can rest on
OPEN_CASES = {'col': 'Active, Court or PACE - Active'}   # cases, never called open violations: the file does not say which found one
STILL = {**OPEN, 'cle': ('Yes',), 'pit': ('In Violation', 'In Court'), 'col': ('Active', 'Court', 'PACE - Active')}
VIOL = ('violation', 'item in a notice of violation', 'repeat offender violation case',   # what a city itself calls a violation
        'violation notice', 'blight ticket with a finding of responsible', 'case file with a violation found', 'violation line on a site visit', 'inspection with a violation result', 'violation case')
ADDED = ('cle', 'col', 'pit', 'det', 'ind', 'lou', 'stl')   # the cities of key v0.8
BY_TYPE = ('cle', 'col', 'pit', 'stl', 'ind')   # cities whose own type is counted beside the total
LATEST = {'lou': "The city's file holds only site visits of its last 30 days", 'stl': "The city's file holds only inspections of the past 90 days"}   # the period goes wherever the count goes
PLURAL = {'violation notice': 'violation notices', 'blight ticket with a finding of responsible': 'blight tickets with a finding of responsible', 'blight ticket dismissed or found not responsible':
          'blight tickets dismissed or found not responsible', 'blight ticket with no decision shown': 'blight tickets with no decision shown', 'case file with a violation found': 'case files with a violation found',
          'case file with no violation-found outcome': 'case files with no violation-found outcome', 'violation line on a site visit': 'violation lines on site visits', 'site visit line with no violation listed':
          'site visit lines with no violation listed', 'site visit where the inspector could not get in': 'site visits where the inspector could not get in', 'violation case': 'violation cases',
          'violation case the city voided or closed with no violation': 'violation cases the city voided or closed with no violation', 'investigation, citation or other case': 'investigations, citations and other cases'}
CIN_KIND = {'Closed - No Violation': 'case the city closed with no violation', 'Closed - No Violations Found': 'case the city closed with no violation',
            'Duplicate Case': 'case the city calls a duplicate', 'Closed - Duplicate Complaint': 'case the city calls a duplicate', 'Case Voided': 'case the city voided'}
# the cities' own words, quoted from their dataset pages: name -> (city, dataset, place on the page, text)
WORDS = {
    'nyc_classes': ('nyc', 'im9z-53hg', 'column hzrd_clas', 'there are three classes of violation: class A (non-hazardous), class B (hazardous) and class C (immediately hazardous)'),
    'nyc_open': ('nyc', 'wvxf-dwi5', 'dataset description', 'The property owner may or may not have corrected the physical condition if the status is open.'),
    'nycha_error': ('nyc', 'im9z-53hg', 'column issued_in_err', 'indicates that HPD issued the violation in error. These violation are not considered on record.'),
    'chi_liable': ('chi', '22u3-xenr', 'dataset description', 'The dataset contains cases where a respondent has been found to be liable as well as cases where the respondent has been found to be not liable.'),
    'chi_status': ('chi', '22u3-xenr', 'column violation_status', 'No Entry = Inspector could not gain access to the premise to conduct an inspection'),
    'la_closed': ('la', 'rken-a55j', 'dataset description', 'when the site satisfies the requirements for Code compliance, or when no Code violation is found'),
    'la_lahd': ('la', 'cr8f-uc4j', 'dataset description', 'The data does not indicate an application was approved or that a violation was found by LAHD.'),
    'sf_status': ('sf', 'nbtm-fbw5', 'column status', 'The current status of the complaint (active or not active)'),
    'aus_case': ('aus', '6wtj-zbtb', 'column case_id', 'Case number of the complaint'),
    'cin_mix': ('cin', 'cncm-znd6', 'dataset description', 'This includes complaints, inspections, and violations from both residential and commercial properties.'),
    'cle_notice': ('cle', 'Complaint_Violation_Notices', 'dataset description', 'A violation notice is issued when an inspection identifies conditions that do not comply with applicable building, housing, or property maintenance requirements'),
    'pit_case': ('pit', '70c06278-92c5-4040-ab28-17671866f81c', 'dataset description', 'A casefile refers to one or more violations.'),
    'det_void': ('det', 'blight_tickets', 'dataset description', 'Blight tickets that are issued may be subsequently voided by the ticket writing department for various reasons.'),
    'lou_days': ('lou', 'PM_SiteVisit_Violations', 'dataset description', 'The following data provides a list of property maintenance violations over the last 30 days.')}
_SHORT = {'STREET': 'ST', 'AVENUE': 'AVE', 'AV': 'AVE', 'BOULEVARD': 'BLVD', 'ROAD': 'RD', 'DRIVE': 'DR', 'PLACE': 'PL', 'COURT': 'CT', 'LANE': 'LN', 'PARKWAY': 'PKWY', 'PKY': 'PKWY',
          'PWKY': 'PKWY', 'TERRACE': 'TER', 'TERR': 'TER', 'CIRCLE': 'CIR', 'SQUARE': 'SQ', 'HIGHWAY': 'HWY', 'HW': 'HWY', 'PLAZA': 'PLZ', 'EXPRESSWAY': 'EXPY', 'TRAIL': 'TRL',
          'ALLEY': 'ALY', 'HEIGHTS': 'HTS', 'EXTENSION': 'EXT', 'TURNPIKE': 'TPKE', 'COVE': 'CV', 'POINT': 'PT', 'CROSSING': 'XING', 'SAINT': 'ST', 'FORT': 'FT', 'MOUNT': 'MT',
          'NORTH': 'N', 'SOUTH': 'S', 'EAST': 'E', 'WEST': 'W', 'NORTHEAST': 'NE', 'NORTHWEST': 'NW', 'SOUTHEAST': 'SE', 'SOUTHWEST': 'SW', 'FIRST': '1', 'SECOND': '2', 'THIRD': '3',
          'FOURTH': '4', 'FIFTH': '5', 'SIXTH': '6', 'SEVENTH': '7', 'EIGHTH': '8', 'NINTH': '9', 'TENTH': '10'}
_UNIT = {'APT', 'UNIT', 'STE', 'SUITE', '#', 'BLDG', 'FL', 'RM', 'OFC', 'OFFICE', 'LOWR', 'UPPR', 'LBBY'}
NOT_TOLD, UNKNOWN = ('cin', 'la', 'col'), 'not known'   # these cities' files do not say which records are violations: the count is unknown, never 0
NO_POINT = ('la', 'ind')   # their files print no map point, so whether an address has a record on two details is unknown, never 0
num = lambda v: v if isinstance(v, str) else f'{v:,}'
day = lambda v: (v or '')[:10]
z5 = lambda z: (re.match(r'\d{5}', str(z or '').strip()) or [''])[0]
cities_of = lambda ST: [c for c, x in CITIES.items() if x['ST'] == ST]
ties_file = lambda st: f'city_ties_{st}.json'
on = lambda M, st: ties_file(st) in M
join = lambda x, w='and': x[0] if len(x) == 1 else ', '.join(x[:-1]) + f' {w} ' + x[-1]


def street(s):
    """The street text of a place key, by match.py's standard abbreviations (the staging script and a test hold the two equal)."""
    out = []
    for w in re.sub(r'[^A-Z0-9#/ ]', ' ', re.sub(r"[.'’]", '', s.upper())).split():
        if w in _UNIT or w.startswith('#'):
            break
        w = _SHORT.get(w, w)
        m = re.fullmatch(r'0*(\d+)(ST|ND|RD|TH)?', w)
        out.append(m.group(1) if m else w)
    return ' '.join(out)


def la_key(r):
    return 'LADBS:' + ' '.join(filter(None, [r['stno'], r['stsub'].strip(), street(' '.join([r['predir'], r['stname'], r['suffix'], r['postdir']]))])) + '|' + z5(r['zip'])


def read_row(c, key, r):
    """One city row -> (place key, record ID, fields, map point or None). Only the fields listed here are carried."""
    pt = (float(r['latitude']), float(r['longitude'])) if r.get('latitude') and r.get('longitude') and float(r['latitude']) else None
    F = lambda kind, date, status='', status_date='', code='', title='', **more: {'kind': kind, 'record_date': day(date), 'status': status, 'status_date': day(status_date), 'code': code, 'title': title, **more}
    if key == 'nyc':
        return r['buildingid'], r['violationid'], F('violation', r['inspectiondate'], r['violationstatus'], r['currentstatusdate'], r['ordernumber'], '', violation_class=r['class'],
                                                    current_status=r['currentstatus'], notice_issued_date=day(r['novissueddate']), rent_impairing=r['rentimpairing'], building_number=r['bin'], parcel_number=r['bbl']), pt
    if key == 'nycha':
        return r['bldg_id'], r['viol_seq_no'], F('violation the city marks as issued in error' if r['issued_in_err'] == 'Y' else 'violation', r['insp_dt'], '', '', r['viol_typ_ordr_no'], '',
                                                 violation_class=r['hzrd_clas'], approved_date=day(r['viol_appr_dt']), issued_in_error=r['issued_in_err'], building_number=r['bin'], parcel_number=r['bbl']), pt
    if key == 'chi':
        return r['address'], r['id'], F('inspection where the inspector could not get in' if r['violation_status'] == 'NO ENTRY' else 'violation', r['violation_date'], r['violation_status'],
                                        r['violation_status_date'], r['violation_code'], r['violation_description'], inspection_number=r['inspection_number'],
                                        inspection_category=r['inspection_category'], bureau=r['department_bureau']), pt
    if key in ('ladbs_open', 'ladbs_closed'):
        return la_key(r), r['apno'], F('building and safety case', r['adddttm'], r['stat'], '', '', r['aptype'], parcel_number=r['prclid']), None
    if key == 'lahd':
        return 'LAHD:' + r['address'], r['criscase'], F('violation type listed on a housing department case', r['opendate'], '', r['closedate'], '', r['violationtype'], case_type=r['casetype'],
                                                        cited=r['violations_cited'], cleared=r['violations_cleared'], parcel_number=r['apn']), None
    if key == 'sf':
        g = sorted(re.findall(r'-?\d+\.\d+', r['location'] or ''), key=float, reverse=True)
        return (r['street_number'] + ' ' + street(r['street_name'] + ' ' + r['street_suffix']) + '|' + r['block'] + '/' + r['lot'], r['primary_key'],
                F('item in a notice of violation', r['date_filed'], r['status'], '', '', r['nov_category_description'], complaint_number=r['complaint_number'],
                  item_number=r['item_sequence_number'], division=r['receiving_division'], parcel_number=r['block'] + '/' + r['lot']), (float(g[0]), float(g[-1])) if len(g) > 1 else None)
    if key == 'bos':
        return (r['violation_stno'] + ' ' + street(r['violation_street'] + ' ' + r['violation_suffix']) + '|' + r['sam_id'], r['case_no'] + '|' + r['code'],
                F('violation', r['status_dttm'], r['status'], r['status_dttm'], r['code'], r['description'], city_address_number=r['sam_id']), pt)
    if key == 'phl':
        return (r['address'] + '|' + r['opa_account_num'], r['violationnumber'],
                F('violation with the city status ERROR' if r['violationstatus'] == 'ERROR' else 'violation', r['violationdate'], r['violationstatus'], r['violationresolutiondate'], r['violationcode'],
                  r['violationcodetitle'], case_number=r['casenumber'], case_type=r['casetype'], resolution=r['violationresolutioncode'], parcel_number=r['opa_account_num']), pt)
    if key == 'aus_cases':
        return 'CASES:' + r['address'] + '|' + r['parcelid'], r['case_id'], F('complaint case', r['opened_date'], r['status'], r['closed_date'], '', r['case_type'], parcel_number=r['parcelid']), pt
    if key == 'aus_rop':
        return ('ROP:' + r['registered_address'], r['rop_registration_number'] + '|' + r['violation_case_number'],
                F('repeat offender violation case', r['violation_case_date'], '', '', '', '', registration_status=r['registration_status'], parcel_number=r['parcelid']), pt)
    if key == 'cin':
        return (r['full_address'], r['number_key'], F(CIN_KIND.get(r['data_status_display'].strip(), 'code enforcement case'), r['entered_date'], r['data_status_display'], r['last_updated'], '',
                                                      r['comp_type_desc'], subtype=r['sub_type_desc']), pt)
    if key in ADDED:   # one line per record, its place without a unit (final8.py)
        f = {'cle': lambda: F('violation notice', r['ISSUE_DATE'], r['RECORD_STATUS'], '', '', r['TYPE_OF_VIOLATION'], notice_active=r['ACTIVE_VIOLATION'], filed_date=r['FILE_DATE'], parcel_number=r['PARCEL_NUMBER']),
             'col': lambda: F('code enforcement case', r['B1_FILE_DD'], r['B1_APPL_STATUS'], '', '', r['B1_PER_TYPE'], subtype=r['B1_PER_SUB_TYPE'], category=r['B1_PER_CATEGORY'], last_inspection_date=r['INSP_LAST_DATE'],
                              last_inspection_result=r['INSP_LAST_RESULT']),
             'pit': lambda: F('case file with a violation found' if r['violation_found'] == 'yes' else 'case file with no violation-found outcome', r['first_investigation_date'], r['status'], '', '', r['case_file_type'],
                              last_investigation_date=r['last_investigation_date'], parcel_number=r['parcel_id'], rows_in_the_city_file=int(r['rows_in_the_city_file'])),
             'det': lambda: F(ticket_kind(r['disposition']), r['ticket_issued_date'], r['disposition'], r['judgment_date'], r['ordinance_law'], '', agency=r['agency_name'], judgment_amount=r['amt_judgment'],
                              payment_status=r['payment_status'], parcel_number=r['parcel_id']),
             'lou': lambda: F({'': 'site visit line with no violation listed', 'No Entry': 'site visit where the inspector could not get in'}.get(r['GUIDE_ITEM_STATUS'], 'violation line on a site visit'),
                              r['G6A_G6_COMPL_DD'], r['GUIDE_ITEM_STATUS'], '', r['VIOLATION_CODE'].strip(), '', case_number=r['B1_ALT_ID'], visit_result=r['G6A_G6_STATUS'], parcel_number=r['PARCEL_ID']),
             'stl': lambda: F('inspection with a violation result' if STL_VIOL.search(r['CurrentResult']) else 'inspection with another result or none yet', r['CreatedDate'], r['CurrentResult'], r['CurrentResultDate'], '', r['InspectionType']),
             'ind': lambda: F(('violation case the city voided or closed with no violation' if r['casestatus'] in ('Void', 'Closed, No Violation') else 'violation case') if r['casetype'].startswith('Enforcement/Violation/')
                              else 'investigation, citation or other case', r['opendate'], r['casestatus'], '', '', r['casetype'])}[key]()
        return r['place'], r['record_id'], f, pt
    raise BuildError('no reader for the city file ' + key)


STL_VIOL = re.compile(r'^(Violation Letter|Notice to Secure|Certificate Denial Letter - Major Violations|Certificate Issued w/Minor Violations|Non-Compliance - Re-Send|Abandoned|CFO.*|.*[Cc]ondemn.*|Emergency CFO)$')


def ticket_kind(d):
    if d.startswith('Responsible') and 'Dismissal' not in d:
        return 'blight ticket with a finding of responsible'
    return 'blight ticket dismissed or found not responsible' if d.startswith('Not responsible') or 'Dismissal' in d else 'blight ticket with no decision shown'


def still(c, r):
    """Open by the city's own word for it."""
    w = STILL[c]
    v = r['notice_active'] if c == 'cle' else r['status']
    return v in w if isinstance(w, tuple) else v == w


def metres(hud, p):
    return math.hypot((hud[0] - p[0]) * 111320, (hud[1] - p[1]) * 111320 * math.cos(math.radians(hud[0])))


def tally(c, key, recs):
    """Counts over city records (fields): by what each one is; open only where the city prints its own word for it."""
    v = [r for r in recs if r['kind'] in VIOL]
    out = {'records': len(recs), 'violations': UNKNOWN if c in NOT_TOLD else len(v)}
    if c in OPEN and key != 'nycha':
        out['open_violations'] = sum(still(c, r) for r in v)
    if c in OPEN_CASES:
        out['open_cases'] = sum(still(c, r) for r in recs)
    if c in BY_TYPE:
        out['by_type'] = dict(sorted(collections.Counter(r['title'] for r in recs).items()))
        if c in OPEN:
            out['open_by_type'] = dict(sorted(collections.Counter(r['title'] for r in v if still(c, r)).items()))
    if c == 'nyc':
        out['violations_by_class'] = dict(sorted(collections.Counter(r['violation_class'] for r in v).items()))
        if key != 'nycha':
            out['open_by_class'] = dict(sorted(collections.Counter(r['violation_class'] for r in v if r['status'] == OPEN[c]).items()))
    out['by_kind'] = dict(sorted(collections.Counter(r['kind'] for r in recs).items()))
    return out


def dates(recs, last_year):
    """First and last date. A date outside 1900 to the pull year is shown on its record as filed and left out here (New York prints one in the year 217)."""
    d = sorted(r['record_date'] for r in recs if re.fullmatch(r'\d{4}-\d\d-\d\d', r['record_date']) and 1900 <= int(r['record_date'][:4]) <= last_year)
    return [d[0], d[-1]] if d else []


# ── attaching the layer to a state without a profile of its own ──────────────────────────────────────────────────────
def attach(G, ST, STNAME, M):
    """Called by the builder on its GenericProfile, after the edition is named. Every line about city records that the profile says is not sourced is restated for the
    cities held here, and still said for every other city of the state."""
    st, cs = ST.lower(), cities_of(ST)
    names = join([CITIES[c]['name'] for c in cs])
    seen_twice = [CITIES[c]['name'] for c in cs if c not in NO_POINT]   # the cities whose matches can have a second detail
    G.CITY = L = _Layer(ST, STNAME, st, cs, names, M)
    if '(state and city records not yet sourced)' not in G.TITLE:
        raise BuildError('the title no longer says which records are not sourced')
    G.TITLE = G.TITLE.replace('(state and city records not yet sourced)', f'({names} code records held; other state and city records not yet sourced)')
    G.EDITION = G.EDITION.replace('national files only', f'national files and {names} code records')
    G.HELD = G.HELD + [f'City code records of {names} at HUD property and public housing addresses, ' + ('tied by address and map location (no official ID)' if seen_twice else 'matched by address text only (admin edition only, no official ID)')]
    G.SOURCES = G.SOURCES + [f'{names} code records']
    G.DOCS_B = G.DOCS_B + [(k, f, dt, k) for c in cs for k, f, dt, _ in CITIES[c]['files']] + [
        ('hudmap', f'hud_map_layer_{st}.json', 'api_read', 'hud'), ('cityties', ties_file(st), TIES_TYPE, 'lane'), ('citywords', f'city_file_descriptions_{st}.json', WORDS_TYPE, 'citywords')]
    G.PARTY = {**G.PARTY, **{k: CITIES[c]['party'] for c in cs for k, *_ in CITIES[c]['files']}, 'citywords': '; '.join(CITIES[c]['party'] for c in cs)}
    G.WORDING = {**getattr(G, 'WORDING', {}), 'offices': join(['the City of ' + CITIES[c]['name'].replace('New York City', 'New York') for c in cs]),
                 'read_line': 'read 2026-12-20 to 2026-12-23'}
    G.ADDRESS_STREAMS_MORE = ('city_code_address_only',)
    G.ADDRESS_LABELED_STREAMS = ('city_code_record',)
    G.PROP_STREAMS_MORE = ('city_code_place_match',)
    G.SLIM_EXCLUDE = tuple(G.SLIM_EXCLUDE) + ('city_place:', 'city_code:')
    G.ENTITIES_NOTE_MORE = ' So are the city places the code records sit at.'
    _gaps, _areas, _nis, _syn = G.gaps, G.r01_areas, G.r01_not_in_source, G.synopsis

    def gaps(C, gap, F):
        def g(k, t, item, why, blocks, where, flag=None):
            if k == 'state':
                item = f'{STNAME} attorney general or consumer complaints, city rental registries, code records of every city but {names}, and state housing law: not yet sourced'
            gap(k, t, item, why, blocks, where, flag)
        _gaps(C, g, F)
        L.gaps(C, gap, F)

    def areas(C, GP, DI):
        sp, ar = _areas(C, GP, DI)
        i = [n for n, x in enumerate(ar) if x.startswith('- Area C,')]
        if len(i) != 1:
            raise BuildError('report 01 has no single line for area C')
        ar[i[0]] = (f"- Area C, city registries, code records, subsidies and tax breaks: code records of {names} are held at HUD addresses ({L.tids()}). Rental registries, subsidies, tax breaks "
                    f"and every other city are not in this source. {' '.join(DI(k) for k in L.dockeys)} [G:{C.S(GP['state'])}]")
        return sp, ar

    def nis(C, GP):
        out = _nis(C, GP)
        i = [n for n, x in enumerate(out) if 'own complaint files, city registries and code records' in x]
        if len(i) != 1:
            raise BuildError('report 01 has no single line for the records not sourced')
        out[i[0]] = (f"- {STNAME}'s own complaint files, city rental registries, code records of every city but {names}, and state law: not in this source; their counts are unknown here, not 0. "
                     f"[G:{C.S(GP['state'])}]")
        return out

    def synopsis(C, TV, DI, FI, GI):
        s = _syn(C, TV, DI, FI, GI)
        return {**s, 'scope': s['scope'] + [f'{names} code records at the same addresses'], 'glance': s['glance'] + L.glance(C, TV, DI), 'section': (f'City code records: {names}', L.section(C, TV, DI, FI, GI)),
                'method': s.get('method', []) + [f"- City code records carry no HUD number. {join([CITIES[c]['name'] for c in cs])} prints no map point, so its matches rest on the address text alone and are in the admin edition only. {DI('cityties')} {DI('hudmap')}"
                                                 if not seen_twice else f"- City code records carry no HUD number. A public tie needs the same street address and two map points within {METRES} metres; it is labeled "
                                                 f"\"{TWO}\". {DI('cityties')} {DI('hudmap')}"],
                'missing': [f"- {STNAME}'s other records (attorney general complaints, city rental registries, code records of every city but {names}, state housing law) are not yet sourced, "
                            f"so their counts are unknown here, not zero. {GI('state')}"],
                'gaps': s['gaps'] + ['city_untied']}
    G.gaps, G.r01_areas, G.r01_not_in_source, G.synopsis = map(staticmethod, (gaps, areas, nis, synopsis))
    for h, f in (('load', L.load), ('law', L.law), ('totals_after', L.totals), ('findings_after', L.findings), ('r01_more', L.r01), ('cv_cells_more', L.cells), ('manifest_more', L.manifest),
                 ('r04_shared_summary', L.r04_summary), ('r04_shared_rows', L.r04_rows), ('spines_more', L.spines)):
        setattr(G, h, staticmethod(f))
    G.NOPROP_MORE = L.noprop
    G.VECTORS_MORE = ['city code records']
    G.CV_NOT_SHOWN_MORE = ["city code records: an empty box means no city record was tied to the property's address on both address and map location. It does not mean the city found nothing there"]


class _Layer:
    def __init__(self, ST, STNAME, st, cs, names, M):
        self.ST, self.STNAME, self.st, self.cs, self.names = ST, STNAME, st, cs, names
        self.dockeys = [k for c in cs for k, *_ in CITIES[c]['files']]
        self.pulled = {k: M[f]['retrieved'] for c in cs for k, f, *_ in CITIES[c]['files']}
        self.year = max(int(v[:4]) for v in self.pulled.values())
        self.F, self.TID, self.noprop = {}, {}, {}
        for c in cs:
            self.noprop[P_ + 'city_code_records_at_public_housing_' + c] = 'city code records at public housing (HUD gives a development no property ID)'

    # records ─────────────────────────────────────────────────────────────
    def load(self, C):
        b = C.b
        T = json.load(open(C.P(ties_file(self.st)), encoding='utf-8'))
        H = json.load(open(C.P(f'hud_map_layer_{self.st}.json'), encoding='utf-8'))
        if sorted(T) != sorted(self.cs) or set(H) != {f'{c}|{l}' for c in self.cs for l in LISTS}:
            raise BuildError('the city tie list or the HUD map file holds other cities than this state')
        self.T, self.recs, self.unit = T, {}, {}
        roster = {p['property_id'] for p in C.st_props}
        pid_ = lambda c, k: hashlib.sha256(f'{c}|{k}'.encode()).hexdigest()[:20]
        for c in self.cs:
            nm = CITIES[c]['name']
            at, pts = collections.defaultdict(dict), collections.defaultdict(list)   # (file group, place) -> {record: fields}; its map points
            grp = lambda k: 'nycha' if k == 'nycha' else 'main'
            for k, f, _, ds in CITIES[c]['files']:
                seen = {}
                for r in C.rows_csv(C.P(f)):
                    pl, rid, fl, pt = read_row(c, k, r)
                    if c == 'la':   # Los Angeles prints one line per violation type or permit, and a case number can repeat: each line is one record
                        seen[rid] = seen.get(rid, 0) + 1
                        rid2 = (k, rid, seen[rid])
                        if seen[rid] > 1:
                            fl['line_with_this_number'] = seen[rid]
                    else:
                        rid2 = (k, rid)
                        if rid2 in at[grp(k), pl] and at[grp(k), pl][rid2][0] != fl:
                            raise BuildError(f'{nm}: one record ID with two contents')
                    at[grp(k), pl][rid2] = (fl, k, rid, ds)
                    if pt:
                        pts[grp(k), pl].append(pt)
            mean = {k: tuple(sum(x) / len(v) for x in zip(*v)) for k, v in pts.items()}
            hud = {}
            for l in LISTS:
                for r in H[f'{c}|{l}']:
                    hud.setdefault((l, r['unit']), (r['LAT'], r['LON']))
            near_u, far_u = collections.defaultdict(lambda: (set(), set())), collections.defaultdict(lambda: (set(), set()))   # place -> (property IDs, development codes)
            for l in LISTS:
                for e in T[c][l]['ties']:
                    xy = hud[l, e['unit']]
                    ids = [e['hud_id']] if l == 'assisted' else e['development_codes']
                    if l == 'assisted' and e['hud_id'] not in roster:
                        raise BuildError(f"{nm}: tied property {e['hud_id']} is not on this state's property file")
                    e['zip'] = '' if l == 'assisted' else e['unit'][-5:]
                    for g, a, z in [('main', 'two_detail', 'address_only')] + ([('nycha', 'nycha_two_detail', 'nycha_address_only')] if 'nycha_two_detail' in e else []):
                        for k in e[a] + e[z]:
                            d = metres(xy, mean[g, k]) if (g, k) in mean and xy[0] else None
                            if (d is not None and d <= METRES) != (k in e[a]):
                                raise BuildError(f'{nm}: a place moved across the {METRES} metre line between the tie list and this build')
                            if not at.get((g, k)):
                                raise BuildError(f'{nm}: a tied place has no record in the pinned file')
                            e.setdefault('m', {})[g, k] = d
                            (near_u if k in e[a] else far_u)[g, k][0 if l == 'assisted' else 1].update(ids)
            self.recs[c] = at
            # one record per city record at a tied place. Two details wins: a place tied on both details for any HUD address is public, and then lists only those HUD IDs
            for g, pl in sorted(set(near_u) | set(far_u)):
                two = (g, pl) in near_u
                u = (near_u if two else far_u)[g, pl]
                for rid2, (fl, k, rid, ds) in sorted(at[g, pl].items()):
                    b.record('city_code_record', f'{nm} code records, dataset {ds}, read {self.pulled[k]}', f'city_place:{c}:{pid_(c, pl)}', 'city_place', '',
                             {'city': nm, 'dataset': ds, 'city_record_id': rid, **fl, 'tie': TWO if two else ONE, 'hud_property_ids': sorted(u[0], key=int), 'hud_development_codes': sorted(u[1])},
                             k, extra=None if two else {'label': C.NAMEONLY})
            # one line per HUD address: ties on two details, and ties on the address only
            for l in LISTS:
                for e in T[c][l]['ties']:
                    for dev in ([None] if l == 'assisted' else e['development_codes']):
                        ent = ('hud_property:' + e['hud_id'], 'hud_property_id') if dev is None else ('hud_development:' + dev, 'hud_development_id')
                        base = {'city': nm, 'hud_list': LIST_WORDS[l], 'address_text': e['hud_address'], 'zip_text': self.zip_of(H, c, l, e), 'how_matched': e['how'],
                                'hud_property_ids': [e['hud_id']] if dev is None else [], 'hud_development_code': dev or ''}
                        nn, na = e.get('nycha_two_detail', []), e.get('nycha_address_only', [])
                        for two in (True, False):
                            ks, nk = (e['two_detail'], nn) if two else (e['address_only'], na)
                            if not ks and not nk:
                                continue
                            f = {**base, 'tie': TWO if two else ONE, 'city_places': len(ks), 'city_place_ids': [pid_(c, k) for k in ks]}
                            rs = self.at(c, 'main', ks)
                            f.update(tally(c, 'main', rs)); f['record_dates'] = dates(rs, self.year)
                            if nk:
                                ns = self.at(c, 'nycha', nk)
                                f['nycha_file'] = {'city_places': len(nk), 'city_place_ids': [pid_(c, k) for k in nk], **tally(c, 'nycha', ns), 'record_dates': dates(ns, self.year)}
                            if two:
                                f['metres_between_map_points'] = max(round(e['m'][g, k]) for g, kk in (('main', ks), ('nycha', nk)) for k in kk)
                                if e['held_ranges']:
                                    f['other_city_ranges_held_back'] = e['held_ranges']
                            else:
                                f['also_tied_on_two_details'] = 'yes' if (e['two_detail'] or nn) else 'no'
                            rid = b.record('city_code_place_match' if two else 'city_code_address_only', 'made in this bundle from the tie list, HUD\'s map layer and the city records',
                                           ent[0], ent[1], '', f, 'cityties', extra={'second_doc_id': b.doc_by_key['hudmap'], **({'tie_label': TWO} if two else {'label': C.NAMEONLY})}, layer='L2')
                            self.unit.setdefault((c, l, two), {})[e['unit'], dev] = rid
                w = T[c][l]
                b.record('city_code_coverage', 'made in this bundle from the tie list', f'city_code:{c}', 'city', nm,
                         {'city': nm, 'hud_list': LIST_WORDS[l], 'addresses_looked_up': w['tested'], 'by_how_each_was_looked_up': w['ways'],
                          'with_a_city_record_on_two_details': UNKNOWN if c in NO_POINT else len({u for u, _ in self.unit.get((c, l, True), {})}),
                          'rule': 'an address not tied is not shown to be free of violations: the city may list the building at another address'}, 'cityties', layer='L2')
        self.columns(b)

    @staticmethod
    def zip_of(H, c, l, e):
        return next(z5(r['STD_ZIP5']) for r in H[f'{c}|{l}'] if r['unit'] == e['unit'])

    def at(self, c, g, ks):
        return [x[0] for k in ks for x in self.recs[c][g, k].values()]

    def columns(self, b):
        b.columns_kept['city_code_record'] = ("one line per city record at a tied address: the city's record ID, what the city calls it (kind), its dates, status word, code or class, and its fixed title "
                                              "where the city prints one. Left out: apartment, story and unit, inspectors' and complainants' words, contact addresses, the present parcel owner, and the city's address text "
                                              "(HUD's address is on the match record). Dates are the first ten characters of what the city prints.")
        b.columns_kept['city_code_place_match'] = f'one line per HUD address (and development) with a city record on two details: {TWO}. Counts are of the records at its city places; two HUD addresses can share a city place, so lines are never added up. Violations counts the rows the city itself calls one; "not known" means its file does not say'
        b.columns_kept['city_code_address_only'] = 'the same for a city place tied on address text alone: the city prints no map point there, or the points are more than 250 metres apart. Admin only'
        b.columns_kept['city_code_coverage'] = "how many of HUD's addresses in the city were looked up, and how each one came out"

    def law(self, C, LQ, GQ, R_):
        """The cities' own words about their files (guidance, not law)."""
        D = json.load(open(C.P(f'city_file_descriptions_{self.st}.json'), encoding='utf-8'))
        for k, (c, ds, where, text) in WORDS.items():
            if c in self.cs:
                src = D[ds]['description'] if where == 'dataset description' else D[ds]['columns'][where.split()[-1]]
                GQ['city_' + k] = C.b.quote('citywords', f"{CITIES[c]['name']}, {D[ds]['name']} ({ds}), {where}", text, 'dataset_description', norm(re.sub(r'<[^>]+>', '', src)), R_)
        self.GQ = GQ

    # counts ──────────────────────────────────────────────────────────────
    def places(self, c, l, g, two):
        a, z = ('two_detail', 'address_only') if g == 'main' else ('nycha_two_detail', 'nycha_address_only')
        near = {k for e in self.T[c][l]['ties'] for k in e.get(a, [])}
        return near if two else {k for e in self.T[c][l]['ties'] for k in e.get(z, [])} - near

    def units(self, c, l, g, two):
        a, z = ('two_detail', 'address_only') if g == 'main' else ('nycha_two_detail', 'nycha_address_only')
        return sum(bool(e.get(a) if two else e.get(z) and not e.get(a)) for e in self.T[c][l]['ties'])

    def totals(self, C, total):
        n = 60
        for c in self.cs:
            nm, docs = CITIES[c]['name'], [k for k, *_ in CITIES[c]['files']]
            for l in LISTS:
                w = self.T[c][l]
                if not w['tested']:
                    continue
                for g in ('main', 'nycha') if c == 'nyc' and l != 'assisted' else ('main',):
                    dk = [k for k in docs if (k == 'nycha') == (g == 'nycha')]
                    src = f'{nm} code file' + ('s' if len(dk) > 1 else '') if g == 'main' else "the city's separate file for public housing (NYCHA) buildings"
                    near, far = self.at(c, g, self.places(c, l, g, True)), self.at(c, g, self.places(c, l, g, False))
                    self.TID[c, l, g] = f'T{n}'
                    t = tally(c, g, near)
                    held = {'hud_addresses': sum(bool(e['held_ranges']) for e in w['ties']), 'city_places': None}
                    total(f'T{n}', f'{nm}, {LIST_WORDS[l]}: addresses looked up in {src}; addresses with a city record on both address and map location; city records there; of those, rows the city itself calls a violation',
                          [w['tested'], *([UNKNOWN] * 3 if c in NO_POINT else [self.units(c, l, g, True), t['records'], t['violations']])], ['addresses', 'addresses', 'city records', 'rows the city calls a violation'],
                          f'same number, direction, street and type, same ZIP where the city prints one, and HUD and city map points within {METRES} metres ({TWO}); each city record counted once; '
                          + ("not known means the city's files print no map point, so no match can be checked a second way; " if c in NO_POINT else "not known means the city's file does not say which records are violations; ") + (LATEST[c][0].lower() + LATEST[c][1:] + '; ' if c in LATEST else '') + "an address without a record is not shown to be free of violations", dk + ['hudmap', 'cityties'],
                          split={**{k: v for k, v in t.items() if k not in ('records', 'violations', 'by_kind')}, 'what_each_record_is': t['by_kind'],
                                 'how_each_address_came_out': w['ways'], 'addresses_with_a_neighbouring_range_held_back': held['hud_addresses']}, dates=dates(near, self.year))
                    n += 1
                    if far or self.units(c, l, g, False):
                        self.TID[c, l, g, 'far'] = f'T{n}'
                        total(f'T{n}', f'{nm}, {LIST_WORDS[l]}: addresses matched to {src} by address text only; city records there (shared detail, not identity)',
                              [self.units(c, l, g, False), len(far)], ['addresses', 'city records'],
                              ('the city prints no map point in this file' if c in NO_POINT else f'the city prints no map point there, or the two points are more than {METRES} metres apart') + '; labeled shared_detail_not_identity',
                              dk + ['hudmap', 'cityties'], label=C.NAMEONLY, visibility='admin')
                        n += 1
        self.n_last = n - 1

    def tids(self):
        return f'T60 to T{self.n_last}'

    # findings ────────────────────────────────────────────────────────────
    def findings(self, C, F, LQ, GQ):
        b, self.b = C.b, C.b
        fl = lambda r: b.rec_by_id[r]['fields']
        nycha = lambda r: fl(r).get('nycha_file', {})
        q = lambda *ks: {'guidance_quote_ids': [GQ['city_' + k] for k in ks if 'city_' + k in GQ]}
        for c in self.cs:
            nm = CITIES[c]['name']
            A, Pb = list(self.unit.get((c, 'assisted', True), {}).values()), list(self.unit.get((c, 'public housing', True), {}).values())
            tie = f'Tied by {TWO}.'
            floor = ("The rest of each property: HUD gives one address for a property that can have many buildings, so the city's records at its other buildings are not here",
                     'Who was responsible: a record can be older than the present owner or agent, and HUD lists only the present ones')
            untied = f'Properties with no city record here are not shown to be free of violations: the building may stand in the city file at another address'
            own = {'chi': ('chi_liable', 'chi_status'), 'nyc': ('nyc_open',), 'sf': ('sf_status',), 'aus': ('aus_case',), 'cin': ('cin_mix',), 'la': ('la_closed', 'la_lahd'),
                   'cle': ('cle_notice',), 'pit': ('pit_case',), 'det': ('det_void',), 'lou': ('lou_days',)}.get(c, ())
            more = {'chi': ['Whether each violation was proven: the city keeps cases where the respondent was found not liable in the same file'],
                    'nyc': ['Whether the condition is still there: the city says an owner may or may not have corrected it while the status is open'],
                    'phl': ['What the 13 status words mean: the city prints them without definitions in this file, so only OPEN is read as open'],
                    'sf': ["Whether the condition is still there: active is the city's word for the complaint the item belongs to"],
                    'bos': ["When each violation was found: Boston prints one date per record, the date of its status"],
                    'aus': ['Whether a complaint case found a violation: Austin\'s case file does not say, so its cases are never counted as violations'],
                    'cin': ['Which cases are violations: the file mixes complaints, inspections and violations with no column that tells them apart, so none is counted as a violation here'],
                    'la': ['Whether a violation was found: Building and Safety also closes a case when none is, and the Housing Department says its file does not show that one was'],
                    'cle': ['Whether the condition is still there: active is the city\'s own mark on the notice', "Which notices concern an apartment: most of these are elevator violations, and the type of each is printed with it"],
                    'col': ['Which cases found a violation: the file lists code enforcement cases and has no column that says so, so none is counted as a violation here'],
                    'det': ['Whether the condition was fixed: the file gives the decision and the payment, not the repair', 'Who the ticket was written to: the city prints the name, and it is not carried here because it may not be the owner HUD lists'],
                    'pit': ['Whether the condition is still there: a case In Violation or In Court has not been closed by the city', 'How many violations each case holds: a case is counted once'],
                    'lou': ["Anything before the file's 30 days", 'How many different violations there are: one violation can stand on more than one visit'],
                    'stl': ["Anything before the file's 90 days", 'What was found: the city sends the letter text, and it is left out here'],
                    'ind': ["Whether a violation case was proven: the file gives the city's status, not a decision"]}[c]
            late = f' {LATEST[c]}.' if c in LATEST else ''
            if A:
                t = self.tot(self.TID[c, 'assisted', 'main'])
                op = [r for r in A if fl(r).get('open_violations')]
                kinds = '; '.join(f'{v:,} {self.many(k, v)}' for k, v in t['split']['what_each_record_is'].items())
                F['city_rec_' + c] = b.finding(P_ + 'city_code_records_at_properties_' + c, '1', 'found', ['documented_anomaly'], ['record'],
                    f"{len(A):,} HUD-assisted properties in {nm} have city code records at the address HUD lists for them: {t['value'][2]:,} records dated {t['dates'][0]} to {t['dates'][1]} ({kinds}).{late}{self.elevators(c, t)} {tie}",
                    [], A, len(A), 'properties (HUD property_id)', [untied, *floor, *more], extra=q(*own))
                if op:
                    F['city_open_' + c] = b.finding(P_ + 'city_code_open_violations_' + c, '1', 'found', ['documented_anomaly'], ['record'],
                        f"{len(op):,} HUD-assisted properties in {nm} have at least one city violation still open by the city's own status word ({OPEN[c]}) on {self.pulled[c]}: "
                        f"{t['split']['open_violations']:,} open violations.{self.elevators(c, t, len(op))} {tie}",
                        [], op, len(op), 'properties (HUD property_id)', [*more, *floor, untied], extra=q(*own))
                oq = [r for r in A if fl(r).get('open_cases')]
                if oq:
                    F['city_opencase_' + c] = b.finding(P_ + 'city_code_open_cases_' + c, '1', 'found', ['documented_anomaly'], ['record'],
                        f"{len(oq):,} HUD-assisted properties in {nm} have at least one city code case still open by the city's own status word ({OPEN_CASES[c]}) on {self.pulled[c]}: "
                        f"{t['split']['open_cases']:,} open cases. A case is not a violation. {tie}",
                        [], oq, len(oq), 'properties (HUD property_id)', [*more, *floor, untied], extra=q(*own))
                if c == 'nyc':
                    oc = [r for r in A if fl(r)['open_by_class'].get('C')]
                    F['city_open_c_nyc'] = b.finding(P_ + 'city_code_open_class_c_violations_nyc', '1', 'found', ['documented_anomaly'], ['record'],
                        f"{len(oc):,} HUD-assisted properties in New York City have at least one open class C violation, the class the city calls immediately hazardous: "
                        f"{t['split']['open_by_class']['C']:,} open class C violations on {self.pulled[c]}. {tie}",
                        [], oc, len(oc), 'properties (HUD property_id)', [*more, *floor, untied], extra=q('nyc_classes', 'nyc_open'))
            if Pb:
                t = self.tot(self.TID[c, 'public housing', 'main'])
                devs = {fl(r)['hud_development_code'] for r in Pb}
                txt = f"{t['value'][2]:,} records at {t['value'][1]:,} addresses"
                if c == 'nyc':
                    t2 = self.tot(self.TID[c, 'public housing', 'nycha'])
                    txt = (f"{t['value'][2]:,} violations at {t['value'][1]:,} addresses in the city's main file, and {t2['value'][2]:,} records at {t2['value'][1]:,} addresses in the separate file "
                           "it keeps for public housing buildings, counted apart")
                if 'open_violations' in t['split']:
                    txt += f". {t['split']['open_violations']:,} violations{' in the main file' if c == 'nyc' else ''} are open by the city's own status word"
                if c in ADDED:   # what the records are, and Cleveland's elevators, wherever a count stands
                    txt += ' (' + '; '.join(f'{v:,} {self.many(k, v)}' for k, v in t['split']['what_each_record_is'].items()) + ')' + self.elevators(c, t).rstrip('.').replace(' ', '. ', 1)
                if 'open_cases' in t['split']:
                    txt += f". {t['split']['open_cases']:,} of the cases are open by the city's own status word"
                if late:
                    txt += '. ' + LATEST[c]
                F['city_ph_' + c] = b.finding(P_ + 'city_code_records_at_public_housing_' + c, '1', 'found', ['documented_anomaly'], ['record'],
                    f"{len(devs):,} public housing developments in {nm} have city code records at an address HUD lists for one of their buildings: {txt}. {tie}",
                    [], Pb, len(devs), 'developments (HUD development code)',
                    ['Public housing addresses with no city record here are not shown to be free of violations: the building may stand in the city file at another address', *more], extra=q(*own, *(('nycha_error',) if c == 'nyc' else ())))
            far = [r for l in LISTS for r in self.unit.get((c, l, False), {}).values() if fl(r)['also_tied_on_two_details'] == 'no']
            if far:
                ents = {b.rec_by_id[r]['entity_id'] for r in far}
                np_, nd = sum(x.startswith('hud_property:') for x in ents), sum(x.startswith('hud_development:') for x in ents)
                F['city_far_' + c] = b.finding(P_ + 'city_code_address_text_only_' + c, '1', 'candidate', ['documented_anomaly'], ['record'],
                    " and ".join(x for n, x in ((np_, f"{np_:,} HUD-assisted {C.plural(np_, 'property', 'properties')}"), (nd, f"{nd:,} public housing {C.plural(nd, 'development', 'developments')}")) if n)
                    + f" in {nm} {'matches' if np_ + nd == 1 else 'match'} a city code record by address text only. "
                    + (f"{nm} prints no map point in {'these files' if c == 'la' else 'this file'}, so no second detail can be checked. " if c in NO_POINT else f"The city prints no map point there, or it is more than {METRES} metres from HUD's. ")
                    + 'A shared address is shared detail, not identity.',
                    [], far, len(ents), 'properties and developments (HUD property_id, development code)',
                    ['Whether the two addresses are the same building: no official ID and no second detail ties them', *more], extra={'label': C.NAMEONLY, 'split': [np_, nd], **q(*own)})
        self.F = F

    def elevators(self, c, t, n_open=None):
        """Cleveland's total never stands without its largest type: most of its notices are about elevators, not apartments."""
        if c != 'cle':
            return ''
        if n_open is None:
            return f" {t['split']['by_type'].get('Elevator', 0):,} of them are elevator violations."
        other = sum(any(k != 'Elevator' for k in self.b.rec_by_id[r]['fields']['open_by_type']) for r in self.unit[c, 'assisted', True].values())
        return f" {t['split']['open_by_type'].get('Elevator', 0):,} of those are elevator violations; {other:,} of the properties {'has' if other == 1 else 'have'} an open violation of another type."

    @staticmethod
    def many(k, v):
        if v == 1:
            return k
        if k in PLURAL:
            return PLURAL[k]
        head, sep, tail = k.partition(' ')
        for a, z in (('violation type listed', 'violation types listed'), ('repeat offender violation case', 'repeat offender violation cases'), ('code enforcement case', 'code enforcement cases'),
                     ('complaint case', 'complaint cases'), ('building and safety case', 'building and safety cases'), ('item ', 'items '), ('case ', 'cases '), ('inspection ', 'inspections '), ('violation ', 'violations ')):
            if k.startswith(a):
                return z + k[len(a):]
        return k + 's'

    def tot(self, tid):
        return next(t for t in self.b.totals if t['id'] == tid)

    def gaps(self, C, gap, F):
        cf = [v for k, v in F.items() if k.startswith('city_')]
        fc = lambda c: [v for k, v in F.items() if k.startswith('city_') and k.endswith(c)]
        gap('city_id', 'no_official_id', f'No official ID ties {"an" if self.names[0] in "AEIOU" else "a"} {self.names} code record to a HUD property: the city files print no HUD number', 'ties rest on the address and the map location, and are labeled so', cf,
            'a HUD property number on the city record, or a city building number on HUD\'s file')
        gap('city_untied', 'source_limit', f"City records at HUD buildings that stand in the {self.names} files at another address, and at a property's other buildings: not found by one address",
            'an address with no city record is not shown to be free of violations, so every count here is a floor', cf, "each property's full list of buildings with city building numbers")
        gap('city_unit', 'left_out_on_purpose', "The apartment, the tenant's or complainant's words and the inspector's notes on each city record: left out on purpose",
            'they can point to a tenant; a reader who needs them opens the city\'s own record by its ID', cf, "the city's own record, by the ID printed here")
        if 'nyc' in self.cs:
            gap('city_nycha', 'source_limit', 'New York public housing in the main violations file: most NYCHA buildings have no row there, and the city keeps a separate NYCHA file without an open or closed column',
                'open violations at public housing are known only for the main file', fc('nyc'), "the New York City Housing Authority's own repair and violation records")
        if 'la' in self.cs:
            gap('city_la', 'source_limit', 'Los Angeles code files print no map point, so none of its matches has a second detail', 'every Los Angeles match stays in the admin edition', fc('_la'),
                "the city's parcel map, by the parcel number its case files print")
        if 'aus' in self.cs:
            gap('city_aus_ph', 'source_limit', "Austin public housing: HUD's map layer lists no public housing building inside the city in this pull", 'no public housing address could be looked up in Austin', fc('aus'),
                "HUD's public housing building file, or the housing authority's own list")
        if 'cin' in self.cs:
            gap('city_cin', 'source_limit', 'Cincinnati took 147,183 rows out of its code file on 2026-12-22 (774,879 before, 627,696 after) and does not say why; the current file is used',
                'records at the matched addresses fell from 5,304 to 3,569 between the two copies', fc('cin'), "the city's open data office; both copies are kept")

        for c, item, why, where in (
                ('cle', "What each Cleveland notice says was wrong: the city's citation text is not carried, only its type", 'most notices at these addresses are elevator violations, so the total does not describe apartments', "the city's own notice, by the number printed here"),
                ('col', 'Which Columbus code enforcement cases found a violation: the city file does not say', 'its cases are counted as cases, and how many are violations is not known', "the city's case record, by the case number printed here"),
                ('pit', 'Pittsburgh cases before June 2020: the city keeps them in a separate file it no longer updates, and they are not in this source', 'the counts start in June 2020', "the city's older file on the same page"),
                ('det', 'Whether the condition behind a Detroit blight ticket was fixed: the file gives the decision and the payment only', 'no open count can be given for Detroit', "the city's inspection records"),
                ('ind', 'Indianapolis code records print no map point, so none of its matches has a second detail', 'every Indianapolis match stays in the admin edition', "the city's own parcel or address point for each case"),
                ('lou', 'Louisville code records before the last 30 days: the city publishes only its latest site visits, so older ones are not in this source', 'the counts cover 30 days and say so', "a records request to the city, or a copy kept each month"),
                ('stl', 'St. Louis inspections before the past 90 days: the city publishes only its latest inspections, so older ones are not in this source', 'the counts cover 90 days and say so', "a records request to the city, or a copy kept each quarter")):
            if c in self.cs:
                gap('city_' + c, 'source_limit', item, why, fc('_' + c), where)

    # reports ─────────────────────────────────────────────────────────────
    def r01(self, C, G, tot):
        b, S, RI, DI = C.b, C.S, C.RI, C.DI
        fl = lambda r: b.rec_by_id[r]['fields']
        out = ['', f'## City code records at HUD addresses: {self.names}', '',
               f"- Each line below is one HUD address with a city record at the same address and within {METRES} metres of it: {TWO}. Lines are in HUD ID order and are never added up: two addresses can share a city place. "
               f"{DI('cityties')} {DI('hudmap')}",
               f"- An address that is not listed is not shown to be free of violations. [G:{S(G['city_untied'])}]"]
        if not any(self.unit.get((c, l, True)) for c in self.cs for l in LISTS):
            out = out[:2] + [f"- {self.names} prints no map point, so no match can be checked a second way. Its matches by address text alone are in the admin edition only. {DI('cityties')} [G:{S(G['city_' + self.cs[0]])}]", out[-1]]
        for c in self.cs:
            nm, op, cl, oc = CITIES[c]['name'], c in OPEN, c == 'nyc', c in OPEN_CASES
            dk = ' '.join(DI(k) for k, *_ in CITIES[c]['files'])
            for l in LISTS:
                u = self.unit.get((c, l, True), {})
                if not u:
                    continue
                dev = l != 'assisted'
                rows = sorted(u.values(), key=lambda r: (fl(r)['hud_development_code'], fl(r)['address_text']) if dev else (int(fl(r)['hud_property_ids'][0]), ''))
                cols = ['Development code' if dev else 'Property ID', 'Address as HUD lists it', 'City records', 'City calls it a violation'] + (['Still open'] if op else []) + (['Cases still open'] if oc else []) + (['Open class C'] if cl else []) + (['About elevators'] if c == 'cle' else []) \
                    + (['In the NYCHA file'] if dev and cl else []) + ['Dates', f'Record ({dk})']
                out += ['', f"### {nm}: {'public housing developments' if dev else 'HUD-assisted properties'}, in ID order", '', *([f"{LATEST[c]}. {dk}", ''] if c in LATEST else []), '| ' + ' | '.join(cols) + ' |', '|' + '---|' * len(cols)]
                for r in rows:
                    f = fl(r)
                    d = f['record_dates'] or f.get('nycha_file', {}).get('record_dates', [])
                    v = [f['hud_development_code'] if dev else f['hud_property_ids'][0], f"{f['address_text']}, {f['zip_text']}", f"{f['records']:,}", num(f['violations'])] \
                        + ([f"{f['open_violations']:,}"] if op else []) + ([f"{f['open_cases']:,}"] if oc else []) + ([f"{f['open_by_class'].get('C', 0):,}"] if cl else []) + ([f"{f['by_type'].get('Elevator', 0):,}"] if c == 'cle' else []) \
                        + ([f"{f.get('nycha_file', {}).get('records', 0):,}"] if dev and cl else []) + [' to '.join(d) if d else 'no usable date', RI(r)]
                    out.append('| ' + ' | '.join(v) + ' |')
        return out

    def r04_summary(self, C, DI):
        out = []
        for c in self.cs:
            u = [r for l in LISTS for r in self.unit.get((c, l, False), {}).values()]
            if u:
                out.append(f"- {len(u):,} HUD addresses in {CITIES[c]['name']} match a city code place by address text only. {DI('cityties')} {DI('hudmap')}")
        return out

    def r04_rows(self, C, RI):
        out = []
        for c in self.cs:
            for l in LISTS:
                for r in sorted(self.unit.get((c, l, False), {}).values(), key=lambda r: json.dumps([C.b.rec_by_id[r]['fields'][k] for k in ('hud_property_ids', 'hud_development_code', 'address_text')])):
                    f = C.b.rec_by_id[r]['fields']
                    who = f"HUD property {f['hud_property_ids'][0]}" if f['hud_property_ids'] else f"public housing development {f['hud_development_code']}"
                    k = f['records'] + f.get('nycha_file', {}).get('records', 0)
                    out.append(f"- Address \"{f['address_text']}, {f['zip_text']}\" ({f['city']}): {who}; {k:,} city {C.plural(k, 'record', 'records')} there. Label: {C.NAMEONLY}. {RI(r)}")
        return out

    def glance(self, C, TV, DI):
        out = []
        for c in self.cs:
            tid = self.TID.get((c, 'assisted', 'main'))
            t = TV.get(tid)
            if not t or c in NO_POINT or not t['value'][1]:
                continue
            nm, dk = CITIES[c]['name'], ' '.join(DI(k) for k in [k for k, *_ in CITIES[c]['files'] if k != 'nycha'])
            v = t['value']
            s = t['split']
            if c == 'cin':
                what = f"{v[2]:,} city code enforcement records, a mix of complaints, inspections and violations the file does not tell apart"
            elif c == 'aus':
                what = f"{v[2]:,} city records: {s['what_each_record_is'].get('complaint case', 0):,} complaint cases and {v[3]:,} repeat offender violation cases"
            elif c == 'col':
                what = f"{v[2]:,} city code enforcement cases, {s['open_cases']:,} of them still open; the file does not say which found a violation"
            elif c == 'cle':
                what = f"{v[3]:,} violation notices, {s['by_type'].get('Elevator', 0):,} of them about elevators; {s['open_violations']:,} are still active by the city's own mark"
            elif c == 'det':
                what = f"{v[2]:,} blight tickets, {v[3]:,} of them with a finding of responsible"
            elif c == 'pit':
                what = f"{v[2]:,} case files, {v[3]:,} of them with a violation found, {s['open_violations']:,} of those still open by the city's own status"
            elif c in LATEST:
                what = f"{v[2]:,} records, {v[3]:,} of them {'violation lines' if c == 'lou' else 'with a violation result'}, in the last {'30' if c == 'lou' else '90'} days, which is all the city's file holds"
            else:
                what = f"{v[3]:,} city violations" + (f", {s['open_violations']:,} of them still open by the city's own status" if 'open_violations' in s else '')
            out.append(f"- {v[1]:,} HUD-assisted properties in {nm} have city code records at their address: {what}. {dk}")
        return out

    def section(self, C, TV, DI, FI, GI):
        out = []
        cite = lambda k: FI(k) if k in self.F and len(next(f for f in C.b.findings if f['finding_id'] == self.F[k])['record_ids']) > 1 else ''
        for c in self.cs:
            nm = CITIES[c]['name']
            t = TV.get(self.TID.get((c, 'assisted', 'main')))
            if t and c not in NO_POINT and t['value'][1]:
                out.append(f"- {nm}: {t['value'][1]:,} of the {t['value'][0]:,} HUD-assisted property addresses looked up have a city record. The records run from {t['dates'][0]} to {t['dates'][1]}. {cite('city_rec_' + c)}")
            if 'city_open_' + c in self.F and cite('city_open_' + c):
                n = next(f for f in C.b.findings if f['finding_id'] == self.F['city_open_' + c])['count']
                out.append(f"- {n:,} of those {nm} properties have at least one violation still open by the city's own status word.{self.elevators(c, t, n)} {cite('city_open_' + c)}")
            if 'city_opencase_' + c in self.F and cite('city_opencase_' + c):
                n = next(f for f in C.b.findings if f['finding_id'] == self.F['city_opencase_' + c])['count']
                out.append(f"- {n:,} of those {nm} properties have at least one case still open by the city's own status word. A case is not a violation: the file does not say which found one. {cite('city_opencase_' + c)}")
            if c in LATEST:
                out.append(f"- {LATEST[c]}, so {nm}'s counts say nothing about earlier ones. {GI('city_' + c)}")
            if c == 'cle' and t:
                out.append(f"- Most of Cleveland's notices here are about elevators: {t['split']['by_type'].get('Elevator', 0):,} of {t['value'][2]:,}. The total does not describe conditions inside apartments. {GI('city_cle')}")
            if c == 'det' and t:
                k_ = t['split']['what_each_record_is']
                out.append(f"- Detroit's tickets are decided by the city's Department of Administrative Hearings. {k_.get('blight ticket dismissed or found not responsible', 0):,} of the {t['value'][2]:,} were dismissed or found not responsible, and they are never counted as violations. {DI('det')}")
            if c == 'ind':
                out.append(f"- Indianapolis prints no map point in its code file, so its address matches can't be checked a second way. They are kept out of the public edition. {GI('city_ind')}")
            if c == 'nyc':
                f = next(f for f in C.b.findings if f['finding_id'] == self.F['city_open_c_nyc'])
                out.append(f"- {f['count']:,} New York City properties have an open class C violation, {t['split']['open_by_class']['C']:,} in all. Class C is the class the city itself calls immediately hazardous. {cite('city_open_c_nyc')}")
            if 'city_ph_' + c in self.F and cite('city_ph_' + c):
                f = next(f for f in C.b.findings if f['finding_id'] == self.F['city_ph_' + c])
                out.append(f"- {f['count']:,} public housing developments in {nm} have city code records at one or more of their addresses. {cite('city_ph_' + c)}")
            if c == 'la':
                out.append(f"- Los Angeles prints no map point in its code files, so its address matches can't be checked a second way. They are kept out of the public edition. {GI('city_la')}")
            if c == 'cin':
                out.append(f"- Cincinnati's file fell from 774,879 rows to 627,696 on 2026-12-22, and the city does not say why. These counts use the current file. {GI('city_cin')}")
            if c == 'nyc':
                out.append(f"- New York says an owner may or may not have fixed the condition while a violation is open. {DI('citywords')}")
            if c == 'chi':
                out.append(f"- Chicago's file includes cases where the respondent was found not liable, so a violation here is not proof. {DI('citywords')}")
        out.append(f"- Each city inspects and publishes in its own way, so one city's numbers can't be set against another's. An address with no city record is not shown to be free of violations. {GI('city_untied')}")
        out.append(f"- A record can be older than the present owner or management agent. Nothing here says who was responsible for it. {GI('city_unit')}")
        return out

    # grid, explorer, manifest ────────────────────────────────────────────
    @staticmethod
    def span_days(city):
        return {'Louisville': 30, 'St. Louis': 90}.get(city)   # these files hold only the latest days: the period goes into the box too

    def cells(self, C, pid, cv_cell):
        b = C.b
        two = [r for c in self.cs for (u, d), r in self.unit.get((c, 'assisted', True), {}).items() if u == pid]
        one = [r for c in self.cs for (u, d), r in self.unit.get((c, 'assisted', False), {}).items() if u == pid]
        f = [b.rec_by_id[r]['fields'] for r in two]
        val = '; '.join(f"{x['records']:,} {C.plural(x['records'], 'record', 'records')}, " + ('the file does not say which are violations' if x['violations'] == UNKNOWN else f"{x['violations']:,} of them " + ('with a finding of responsible' if x['city'] == 'Detroit' else 'called a violation by the city'))
                        + (f", {x['by_type'].get('Elevator', 0):,} of them about elevators" if x['city'] == 'Cleveland' else '')
                        + (f", {x['open_violations']:,} still open" if 'open_violations' in x else '') + (f", {x['open_cases']:,} {C.plural(x['open_cases'], 'case', 'cases')} still open" if 'open_cases' in x else '') + (f", in the last {self.span_days(x['city'])} days" if self.span_days(x['city']) else '') + f" ({x['city']})" for x in f)
        return [cv_cell('city code records', f"city code records at its address ({TWO})", val, two, f'no {join([CITIES[c]["name"] for c in self.cs], "or")} code record tied to its address on both address and map location; not shown to be free of violations'
                        if any(c not in NO_POINT for c in self.cs) else f'not known: {self.names} prints no map point, so no code record can be tied on both address and map location; not shown to be free of violations'),
                cv_cell('shared detail (address, not identity)', 'city code records matched by address text only (count of records)',
                        sum(b.rec_by_id[r]['fields']['records'] for r in one), one, 'no city code record matched by address text only', admin=True)]

    def spines(self, C):
        ids = {r for c in self.cs for r in self.unit.get((c, 'assisted', True), {}).values()}

        def links(r):
            if r['record_id'] not in ids:
                return []
            f = r['fields']
            a = f"{f['address_text']}, {f['zip_text']}"
            return [('hud_address_and_map_point', a, 'hud_property:' + p, a, 'address_and_map_location_match', None) for p in f['hud_property_ids']]
        return [{'spine_id': 'city_code', 'links': links}], TWO

    def manifest(self, C):
        me = os.path.abspath(__file__)
        return {'city_code_layer': {
            'cities': {CITIES[c]['name']: [ds for *_, ds in CITIES[c]['files']] for c in self.cs}, 'answer_key': KEY_ID,
            'module': {'file': os.path.basename(me), 'sha256': hashlib.sha256(open(me, 'rb').read()).hexdigest()},
            'tie_labels': {'city_code_place_match': TWO, 'city_code_address_only': ONE}, 'metres': METRES, 'open_words': {CITIES[c]['name']: OPEN[c] for c in self.cs if c in OPEN}, **({'open_case_words': {CITIES[c]['name']: OPEN_CASES[c] for c in self.cs if c in OPEN_CASES}} if set(self.cs) & set(OPEN_CASES) else {}),
            'counted_as_violations': list(VIOL),
            'rules': {'official_id': 'no city file prints a HUD property number, so no tie in this layer is an official ID match',
                      'city_map_point': "the mean of the points the city prints on that place's own records",
                      'visibility': 'a tie on address and map location is public with its label; a tie on address only is admin only',
                      'untied': 'an address with no city record is not shown to be free of violations'},
            'decided': 'Alexander, 2026-12-22 18:34 UTC: "Public, with a label" for a tie on address and map location; 2026-12-23 03:47 UTC: "Go." to the first eight cities; 2026-12-23 05:59 UTC: "Build all seven" more'}}
