"""Washington profile for build_housing_bundle.py: the state and city pieces of the housing lane.

Alexander's standing rule (2026-12-20 03:23 UTC): Washington is the proof set, and the same lane goes to every state.
The builder holds everything that comes from national files (HUD, LIHTC, USAspending, CFPB, HMDA, the CFR and the HUD
Inspector General) and runs for any state. A state's own pieces (its attorney general's complaints, its cities' rental
and code records, its statutes, and the gaps that are specific to it) live in a profile like this one, named
housing_state_<state code>.py. A state with no profile still builds from the national files, and its state and city
pieces are listed as gaps, never as zero.

This file was moved out of build_housing_bundle.py on 2026-12-20 without changing what it builds: the Washington bundle
built after the move has the same data and reports, file for file, as the one built before it (only the builder's own
fingerprint in manifest.json differs). Everything here is Washington-specific by nature; nothing here is used for
another state.

From the fifth version (builder 0.7.0, 2026-12-21) the profile also holds the state's first county: when the inputs
manifest carries King County's assessor files, configure() switches the edition and calls housing_county_wa_king.py
for the county's records, totals T31 to T42, findings f14 to f22, gaps and report sections. With those files absent,
nothing here changes: the bundle is the fourth version's, data file for data file and report for report.
"""
import collections, csv, re

from bundle_core import BuildError, S, markup_text
import housing_county_wa_king as KC

NAME = 'Washington'
TITLE = 'Housing, Washington: HUD overlay, Seattle and state records, mortgages, federal exclusions and court cases (fourth version)'
EDITION = 'fourth version'
SUPERSEDES = 'wa-housing-2026-12-v3 (seal 13e080e8912ec9801cb28473d59f62fb8e0e26d6d3688bd38ad67b3e3177df94)'
HELD = ['Seattle rental registrations and the landlord/tenant code records', 'WA Attorney General complaints in three landlord and lending categories']
SOURCES = ['Seattle rental registrations and code records', "the Attorney General's complaint file"]
PARTY = {'sea': 'City of Seattle open data (data.seattle.gov)', 'ag': 'Washington State Office of the Attorney General, via data.wa.gov',
         'leg': 'Washington State Legislature (app.leg.wa.gov)'}
DOCS_A = [('rrio', 'seattle_rrio.csv', 'socrata_export', 'sea'),
          ('code', 'seattle_code.csv', 'socrata_export', 'sea'),
          ('ag', 'wa_ag_all.csv', 'socrata_export', 'ag')]
DOCS_B = [('rcw36', 'law/rcw_36.22.179_dispositions.html', 'state_statute_html', 'leg'),
          ('rcw59.30', 'law/rcw_59.30_chapter.html', 'state_statute_html', 'leg')]
for _c in ('59.18.060', '59.18.070', '59.18.115', '59.18.367', '59.18.640', '59.20.060', '59.30.050', '84.14.020', '84.14.100'):
    DOCS_B.append(('rcw' + _c, f'law/rcw_{_c}.html', 'state_statute_html', 'leg'))
SLIM_EXCLUDE = ('wa_ag_complaint:', 'seattle_registration:', 'seattle_code_record:')
ADDRESS_STREAMS = ('seattle_lt_hud_address_match',)
# Where HUD's inspection details stand for this state: the HUD FOIA for the Washington reports is drafted, not sent
ANSWER_KEY = 'export.key.wa-housing-2026-12 v0.1 (atlas docs/keys/housing, merged 948fe7f before this builder was written); v0.2 restates T18 by recordnum and names T13\'s score field hud_published_points; v0.3 (written before the second version) adds the plain-language synopsis and seal check S04; v0.4 (atlas 6396342, written before the third version) adds the v24 packet format, T24 and the cross-vector values; v0.5 (atlas 0ef54a0, written before the fourth version) adds federal exclusions and federal court cases, T25 to T30 and findings f9 to f13'
HUD_REQUEST = {'gap_item': 'records request drafted, not sent', 'gap_where': "HUD FOIA request (drafted, needs Alexander's word)", 'dec_where': 'HUD FOIA request (drafted)',
               'unit_where': 'HUD inspection reports (records request drafted)',
               'not_shown': 'The deficiencies behind the score are not published (a records request is drafted, not sent)'}
AG_CATS = ['Residential Landlord', 'MHU Use Only - MH landlord', 'Mortgage Lending']
KC_ON = False   # set by configure(): True when the inputs manifest holds King County's files


def configure(M):
    """0.7.0: switch to the fifth version when the inputs hold King County's assessor files. A build without them is the fourth version, unchanged."""
    global KC_ON, TITLE, EDITION, SUPERSEDES, HELD, PARTY, DOCS_A, DOCS_B, SLIM_EXCLUDE, ANSWER_KEY
    if not KC.present(M):
        return
    KC_ON = True
    TITLE = ('Housing, Washington: HUD overlay, King County land and owners, Seattle and state records, mortgages, federal exclusions and court cases '
             '(fifth version)')
    EDITION = 'fifth version'
    SUPERSEDES = 'wa-housing-2026-12-v4 (seal 298293e379823001baea1b848149652580e0b3be044fd8f6f73139bc29273387)'
    HELD = HELD + ["King County assessor files: apartment complexes and mobile home park parcels, their tax accounts and sale records (organizations among the "
                   "buyers and sellers named as recorded; people counted, never named)"]
    PARTY = {**PARTY, **KC.PARTY}
    _a, _b = KC.docs()
    DOCS_A, DOCS_B = DOCS_A + _a, DOCS_B + _b
    SLIM_EXCLUDE = SLIM_EXCLUDE + KC.SLIM_EXCLUDE
    ANSWER_KEY += ('; v0.6 (atlas e7eba5c, written before the fifth version) adds King County land and owners, T31 to T42 and findings f14 to f22, and '
                   'restates the county-parcel and excise-tax gaps')
    globals().update(WORDING=KC.WORDING, ADDRESS_STREAMS_MORE=KC.ADDRESS_STREAMS_MORE, NOPROP_MORE=KC.NOPROP_MORE, DATA_TYPES_MORE=(KC.DATA_TYPE,),
                     OTHER_DOC_TYPES=(KC.TERMS_TYPE,), ENTITIES_NOTE_MORE=KC.ENTITIES_NOTE_MORE, totals_after=KC.totals, findings_after=KC.findings,
                     r01_more=KC.r01_more, cv_cells_more=KC.cv_cells_more, manifest_more=KC.manifest_more)


def load(C):
    """Seattle rental registrations and landlord/tenant code records; the Attorney General's complaint file."""
    b, P, keep, rows_csv = C.b, C.P, C.keep, C.rows_csv
    W = C.st
    REL_RR = 'Seattle Rental Property Registration (j2xh-c7vt), all rows read 2026-12-20'
    REL_CD = 'Seattle Code Complaints and Violations (ez4a-iug7), all rows read 2026-12-20'
    RR_COLS = ['permitnum', 'permittypemapped', 'permittypedesc', 'rentalhousingunits', 'propertyname', 'registereddate', 'expiresdate', 'statuscurrent',
               'originaladdress1', 'originalcity', 'originalstate', 'originalzip', 'link']
    W.rr_rows = sorted(rows_csv(P('seattle_rrio.csv')), key=lambda r: r['permitnum'])
    for r in W.rr_rows:
        b.record('seattle_rental_registration', REL_RR, 'seattle_registration:' + r['permitnum'], 'seattle_permitnum', r['propertyname'], keep(r, RR_COLS), 'rrio')
    b.columns_kept['seattle_rental_registration'] = 'columns kept: ' + ', '.join(RR_COLS) + '. Left out: propertycontactname (a person), latitude, longitude, location1.'
    CD_COLS = ['recordnum', 'recordtype', 'recordtypemapped', 'recordtypedesc', 'opendate', 'lastinspdate', 'lastinspresult', 'statuscurrent',
               'originaladdress1', 'originalcity', 'originalstate', 'originalzip', 'link']
    W.code_total, W.lt_rec, W.code_ids, W.lt_rows = 0, {}, set(), []
    with open(P('seattle_code.csv'), newline='', encoding='utf-8') as fh:
        for r in csv.DictReader(fh):
            W.code_total += 1
            W.code_ids.add(r['recordnum'])
            if 'landlord/tenant' in r['recordtypedesc'].lower():
                W.lt_rows.append(keep(r, CD_COLS))
    W.lt_rows.sort(key=lambda r: r['recordnum'])
    for r in W.lt_rows:
        W.lt_rec[r['recordnum']] = b.record('seattle_code_landlord_tenant', REL_CD, 'seattle_code_record:' + r['recordnum'], 'seattle_recordnum', '', r, 'code')
    b.columns_kept['seattle_code_landlord_tenant'] = ('rows whose recordtypedesc includes LandLord/Tenant; columns kept: ' + ', '.join(CD_COLS)
                                                      + '. Left out: description (free text that can name people), latitude, longitude, location1.')
    REL_AG = 'WA Attorney General Consumer Complaints (gpri-47xz), all rows read 2026-12-20'
    AG_COLS = ['id', 'openeddate', 'openedyear', 'status', 'estimatedsavings', 'actualsavings', 'businesscategory', 'naics', 'business', 'businesscity',
               'businessstate', 'business_id']
    W.ag_total, W.ag_ids_all, ag_rows = 0, set(), []
    with open(P('wa_ag_all.csv'), newline='', encoding='utf-8') as fh:
        for r in csv.DictReader(fh):
            W.ag_total += 1
            W.ag_ids_all.add(r['id'])
            if r['businesscategory'].strip() in AG_CATS:
                ag_rows.append(keep(r, AG_COLS))
    ag_rows.sort(key=lambda r: int(r['id']))
    W.ag_rec = collections.defaultdict(list)
    for r in ag_rows:
        W.ag_rec[r['businesscategory'].strip()].append(b.record('wa_ag_complaint', REL_AG, 'wa_ag_complaint:' + r['id'], 'wa_ag_complaint_id', r['business'], r, 'ag'))
    b.columns_kept['wa_ag_complaint'] = ('rows in the categories ' + '; '.join(AG_CATS) + '. Columns kept: ' + ', '.join(AG_COLS)
                                         + ". Left out: business street lines, ZIP and geocode, and every row of the category for complaints against tenants (those name tenants).")
    W.agi = {c: {b.rec_by_id[r]['fields']['id'] for r in W.ag_rec[c]} for c in AG_CATS}
    W.agb = {c: {b.rec_by_id[r]['fields']['business_id'] for r in W.ag_rec[c]} - {''} for c in AG_CATS}
    if KC_ON:
        KC.load(C)


def shared_detail(C):
    """Seattle code records and HUD property addresses: exact address text, labeled shared_detail_not_identity."""
    b, W = C.b, C.st
    lt_addr = collections.defaultdict(set)
    for r in W.lt_rows:
        k = C.addr_key(r['originaladdress1'], r['originalcity'])
        if k:
            lt_addr[k].add(r['recordnum'])
    W.sea_hud = sorted(k for k in C.hud_addr if k[1] == 'SEATTLE')
    W.sl_rec = {}
    for k in sorted(set(W.sea_hud) & set(lt_addr)):
        f = {'address_text': k[0], 'city_text': k[1], 'rule': C.ADDR_RULE, 'hud_property_ids': sorted(C.hud_addr[k], key=int),
             'seattle_code_recordnums': sorted(lt_addr[k])}
        W.sl_rec[k] = b.record('seattle_lt_hud_address_match', 'made in this bundle from the HUD property file and the Seattle code records',
                               'shared_address:' + '|'.join(k), 'exact_address_text', ', '.join(k), f, 'mfprops',
                               extra={'label': C.NAMEONLY, 'second_doc_id': b.doc_by_key['code']})
    return ['seattle_lt_hud_address_match'] + (KC.shared_detail(C) if KC_ON else [])


def law(C, LQ, GQ, R_):
    """Washington statutes as served by app.leg.wa.gov, and the disposition row that shows RCW 36.22.179 repealed."""
    b = C.b
    rcw_text = lambda key: markup_text(b.doc_paths[key])
    RCW_ON = 'RCW as served by app.leg.wa.gov, read 2026-12-19 and 2026-12-20'
    for cite, key, text in [
            ('RCW 59.18.060', 'rcw59.18.060', 'The landlord will at all times during the tenancy keep the premises fit for human habitation'),
            ('RCW 59.18.070', 'rcw59.18.070', 'If at any time during the tenancy the landlord fails to carry out the duties required by RCW 59.18.060 or by the rental agreement, the tenant may, in addition to pursuit of remedies otherwise provided him or her by law, deliver written notice'),
            ('RCW 59.18.115', 'rcw59.18.115', 'If a landlord fails to fulfill any substantial obligation imposed by RCW 59.18.060 that substantially endangers or impairs the health or safety of a tenant'),
            ('RCW 59.18.367', 'rcw59.18.367', 'A court may order an unlawful detainer action to be of limited dissemination for one or more persons if:'),
            ('RCW 59.18.640', 'rcw59.18.640', 'Subject to the availability of amounts appropriated for this specific purpose, the court must appoint an attorney for an indigent tenant in an unlawful detainer proceeding under this chapter and chapters 59.12 and 59.20 RCW.'),
            ('RCW 59.20.060', 'rcw59.20.060', 'Any mobile home space tenancy regardless of the term, shall be based upon a written rental agreement, signed by the parties'),
            ('RCW 59.30.030', 'rcw59.30', 'The attorney general shall administer a manufactured/mobile home dispute resolution program.'),
            ('RCW 59.30.050', 'rcw59.30.050', 'The department must register all manufactured/mobile home communities, which registration must be renewed annually.'),
            ('RCW 59.30.060', 'rcw59.30', 'The department must have the capability to compile, update, and maintain the most accurate database possible of all the manufactured/mobile home communities in the state'),
            ('RCW 84.14.020', 'rcw84.14.020', 'The value of new housing construction, conversion, and rehabilitation improvements qualifying under this chapter is exempt from ad valorem property taxation'),
            ('RCW 84.14.100', 'rcw84.14.100', 'must file with a designated authorized representative of the city or county an annual report indicating the following:')]:
        LQ[cite] = b.law_row(cite, key, cite, text, rcw_text(key), RCW_ON, R_)
    rcw36_t = rcw_text('rcw36')
    _i = rcw36_t.find('36.22.179 ', rcw36_t.find('Sections'))
    _rep = re.search(r'Repealed by 2023 c 277 § 13', rcw36_t[_i:_i + 400]) if _i >= 0 else None
    if not _rep:
        raise BuildError('RCW 36.22.179 disposition text not found as expected')
    GQ['rcw36'] = b.quote('rcw36', 'disposition row for 36.22.179', rcw36_t[_i:_i + _rep.end()], 'statute_disposition', rcw36_t, R_)
    if KC_ON:
        KC.law(C, LQ, GQ, R_)


def totals(C, total):
    """T17 to T21: Seattle registrations and code records, HUD addresses with code records, the AG categories."""
    b, W = C.b, C.st
    rst = collections.Counter(r['statuscurrent'] for r in W.rr_rows)
    if set(rst) != {'Active Registration'}:
        raise BuildError('a Seattle registration status other than Active Registration appeared; T17 wording would be wrong')
    total('T17', 'Seattle rental registrations; all are listed as Active Registration; registered units', len({r['permitnum'] for r in W.rr_rows}), 'registrations (permitnum)',
          'distinct permitnum; units = sum of rentalhousingunits where given', ['rrio'],
          split={'units': sum(int(float(r['rentalhousingunits'])) for r in W.rr_rows if r['rentalhousingunits'].strip())})
    ltk = collections.defaultdict(set)
    for r in W.lt_rows:
        ltk[r['recordtypemapped']].add(r['recordnum'])
    # One recordnum sits on two rows that differ only in address (a Case opened 2019-06-13): records are counted by recordnum, rows beside them
    total('T18', 'Seattle code records whose type includes LandLord/Tenant: requests / cases; of all code records', len(W.lt_rec), 'code records (recordnum)',
          'recordtypedesc contains LandLord/Tenant (case ignored); distinct recordnum, split by recordtypemapped; rows = rows in the file (one recordnum is on two rows that differ in address); '
          'of = distinct recordnum among all code rows; dates = earliest and latest opendate', ['code'],
          split=[len(ltk['Request']), len(ltk['Case'])], rows=len(W.lt_rows), of=len(W.code_ids), of_rows=W.code_total,
          dates=[min(r['opendate'][:10] for r in W.lt_rows if r['opendate']), max(r['opendate'][:10] for r in W.lt_rows if r['opendate'])])
    total('T19', 'HUD Section 8 properties in Seattle whose exact address text matches at least one LandLord/Tenant code record (shared detail, not identity)', len(W.sl_rec), 'addresses',
          'HUD addresses whose city is SEATTLE, matched to originaladdress1 + originalcity by the exact-address rule; labeled shared_detail_not_identity', ['mfprops', 'code'],
          of=len(W.sea_hud), label=C.NAMEONLY)
    agd = [b.rec_by_id[r]['fields']['openeddate'][:10] for c in AG_CATS for r in W.ag_rec[c]]
    total('T20', 'WA Attorney General complaints in the full file: Residential Landlord / manufactured-home landlord / Mortgage Lending; distinct AG business IDs for each',
          [len(W.agi[c]) for c in AG_CATS], 'complaints (AG id)', 'distinct id per businesscategory; each complaint once', ['ag'],
          business_ids=[len(W.agb[c]) for c in AG_CATS], of=len(W.ag_ids_all), dates=[min(agd), max(agd)])
    total('T21', 'Same three AG categories opened 2026-06-01 to 2026-12-18 (the window Atlas holds)',
          [len({b.rec_by_id[r]['fields']['id'] for r in W.ag_rec[c] if '2026-06-01' <= b.rec_by_id[r]['fields']['openeddate'][:10] <= '2026-12-18'}) for c in AG_CATS],
          'complaints (AG id)', 'openeddate from 2026-06-01 to 2026-12-18; counted from the raw file, never from Atlas rows', ['ag'])


def findings(C, F, LQ):
    """f6 (manufactured-home landlord complaints without a public community registry) and f7 (Seattle code records at HUD addresses)."""
    b, W = C.b, C.st
    mh = 'MHU Use Only - MH landlord'
    F['f6'] = b.finding(
        'export.housing.mh_landlord_complaints_without_community_registry', '1', 'candidate', ['documented_anomaly'], ['law', 'record'],
        f"The Attorney General's complaint file holds {len(W.agi[mh]):,} complaints against manufactured-home community landlords, naming {len(W.agb[mh]):,} AG business IDs. "
        "The Attorney General runs the dispute program (RCW 59.30.030) and the Department of Revenue registers every community (RCW 59.30.050), but no public list of "
        "registered communities was found, so no complaint can be tied to a registered community by an official ID.",
        [LQ['RCW 59.30.030'], LQ['RCW 59.30.050'], LQ['RCW 59.30.060']], W.ag_rec[mh], len(W.agi[mh]), 'complaints (AG id)',
        ['RCW 59.30.060 has the Department of Revenue keep a database of every community and make it available to the Attorney General and the Department of Commerce; it does not say the list is public, and none was found',
         "Whether a complaint's business is a community owner, a manager or another party: the AG business ID is the AG's own key, not a community ID"],
        extra={'business_ids': len(W.agb[mh])})
    F['f7'] = b.finding(
        'export.housing.seattle_landlord_tenant_records_at_hud_addresses', '1', 'candidate', ['documented_anomaly'], ['record'],
        f"{len(W.sl_rec)} of the {len(W.sea_hud)} Seattle addresses of HUD Section 8 properties have the same address text as at least one Seattle code record of a LandLord/Tenant type. "
        "This is shared address text, not identity: Seattle publishes no parcel or property ID with these records.",
        [], list(W.sl_rec.values()), len(W.sl_rec), 'addresses',
        ['Whether a code record concerns the HUD property itself or another building at the same address text',
         'What each record found: complaint descriptions are left out because they can name people'],
        extra={'of': len(W.sea_hud), 'label': C.NAMEONLY})


def mortgage(C):
    """The state's own mortgage complaints, beside CFPB and HMDA in finding f8."""
    W = C.st
    n = len(W.agi['Mortgage Lending'])
    return {'key': 'ag_mortgage_lending_complaints', 'count': n, 'phrase': f"{n:,} Attorney General Mortgage Lending complaints",
            'records': W.ag_rec['Mortgage Lending'], 'count_unit': 'complaints (CFPB Complaint ID or AG id)',
            'not_shown_first': ['DFI enforcement actions: the DFI site refuses scripted reads']}


def gaps(C, gap, F):
    """Washington's own gaps: land and owners, sales, the business registry, the community registry, DFI, other cities, subsidies, evictions."""
    if KC_ON:   # the fifth version: King County is held, so both gaps are restated for the other 38 counties (key v0.6, restated_from_v0_5)
        gap('parcels', 'source_not_reached', KC.GAP_PARCELS,
            "the spine is land and owners: outside King County, owner portfolios need each county assessor's parcels and sales, by county + parcel number + address",
            ['area A: market-rate owners and sales outside King County', F['f2']], 'county assessor and treasurer download pages, or a hand download',
            'source_not_reached:county_assessor_parcels')
        gap('reet', 'source_not_published', KC.GAP_REET, 'sales tie a parcel to its buyer and seller on a date', ['area A: sales outside King County'],
            'county treasurers and assessors; the Department of Revenue publishes no statewide sale file')
    else:
        gap('parcels', 'source_not_reached', 'County assessor parcels and sales for every county (King County\'s files are on a site not allowed by choice; Pierce and Snohomish are browser-only; Spokane and Clark bulk files not found)',
            'the spine is land and owners: owner portfolios outside HUD programs need county + parcel number + address', ['area A: market-rate owners and sales', F['f2']],
            'county assessor and treasurer download pages, or a hand download', 'source_not_reached:county_assessor_parcels')
        gap('reet', 'source_not_published', 'No statewide real estate excise tax sale file (deeded sales affidavits go to county treasurers)', 'sales tie a parcel to its buyer and seller on a date',
            ['area A: sales'], 'county treasurers; the Department of Revenue publishes no statewide sale file')
    gap('sos', 'source_discontinued', 'Secretary of State bulk corporation extract discontinued (Advanced Search export only, in a browser)',
        'owner entities resolve to registered agents and governors by UBI', ['area A: owner entities', F['f2']], 'Secretary of State Advanced Search, by hand')
    gap('mhreg', 'source_not_published', 'Manufactured-home community registry (Department of Revenue, RCW 59.30.050): no public list found',
        'ties AG complaints to a registered community by an official ID', [F['f6']], 'a public records request to the Department of Revenue for the RCW 59.30.060 database (lot addresses excluded by law)')
    gap('dfi', 'source_refuses_scripted_read', 'DFI enforcement actions (site refuses scripted reads)', 'the mortgage sub-lane needs state enforcement beside complaints',
        [F['f8']], 'dfi.wa.gov enforcement pages, by hand', 'source_refuses_scripted_read')
    gap('cities', 'source_refuses_scripted_read', 'Bellingham and Spokane rental registries (sites refuse scripted reads); Tacoma, Burien, Tukwila, Auburn, Kenmore not held',
        'code and registry records outside Seattle; their counts are not in this source, never 0', ['area C: city registries and code records'],
        'city open-data portals or records requests', 'source_refuses_scripted_read')
    gap('htf', 'source_not_published_as_data', 'Housing Trust Fund awards (press-release lists only) and MFTE project lists (annual PDF reports only)',
        'state subsidies and tax breaks (RCW 84.14.020, 84.14.100) beside owners and code records', ['area C: subsidies and tax breaks'],
        'Department of Commerce award lists; city MFTE annual reports')
    gap('evict', 'records_request_not_sent', 'Eviction filings by plaintiff and plaintiff law firm (records request drafted, not sent); limited-dissemination cases under RCW 59.18.367 stay out',
        'area D: who files evictions, through which law firm', ['area D: evictions'], 'Administrative Office of the Courts data dissemination request (drafted, needs Alexander\'s word)')
    gap('rtc', 'privacy_limit', 'Right-to-counsel appointments (RCW 59.18.640): only aggregate counts can be public', 'how many tenants had a lawyer appointed, by county',
        ['area D: evictions'], 'Office of Civil Legal Aid aggregate reports')
    if KC_ON:
        KC.gaps(C, gap, F)


def r01_areas(C, G, DI):
    """Where each area of the housing system stands: spine, then (after the builder's Overlay 1 line) areas A to D."""
    _spine, _a = KC.r01_areas(C, G, DI) if KC_ON else (
        [f"- Spine, land and owners: HUD owner participant IDs only. County parcels, sales and the business registry are not in this source. [G:{S(G['parcels'])}] [G:{S(G['sos'])}]"],
        f"- Area A, market-rate owners and sales: not in this source. [G:{S(G['parcels'])}] [G:{S(G['reet'])}]")
    return (_spine,
            [_a,
             f"- Area B, manufactured-home communities: Attorney General complaints held (T20); the community registry is not in this source. [G:{S(G['mhreg'])}]",
             f"- Area C, city registries, code records, subsidies and tax breaks: Seattle held (T17 to T19); other cities, Housing Trust Fund awards and MFTE lists are not in this source. [G:{S(G['cities'])}] [G:{S(G['htf'])}]",
             f"- Area D, evictions and the mortgage sub-lane: mortgage counts held (T20 to T23); eviction filings are not in this source. [G:{S(G['evict'])}] [G:{S(G['dfi'])}]"])


def r01_not_in_source(C, G):
    return [KC.r01_not_in_source(C, G) if KC_ON else f"- County parcels, deeds and sales for all 39 counties: not in this source. [G:{S(G['parcels'])}]",
            f"- Rental registries and code records outside Seattle (Tacoma, Spokane, Bellingham, Burien, Tukwila, Auburn, Kenmore): not in this source. [G:{S(G['cities'])}]",
            f"- Manufactured-home communities as registered with the Department of Revenue: not in this source; the number of communities is unknown here, not 0. [G:{S(G['mhreg'])}]",
            f"- Eviction filings: not in this source. [G:{S(G['evict'])}]"]


def r03_corrections(C, qtext, GQ, LQ):
    """Corrections to figures that circulated before this bundle: before and after the builder's national line on scores of 59."""
    return ([f"- RCW 36.22.179 (a recording surcharge) is not current law: the Legislature's disposition list shows it repealed. \"{qtext[GQ['rcw36']]['quote_text']}\" [Q:{S(GQ['rcw36'])}]"],
            [f"- The manufactured-home community registration is the Department of Revenue's, not another agency's: \"{qtext[LQ['RCW 59.30.050']]['quote_text']}\" [Q:{S(LQ['RCW 59.30.050'])}] [L:RCW 59.30.050]"])


def r04_shared_summary(C, DI):
    W = C.st
    return [f"- {len(W.sl_rec)} of {len(W.sea_hud)} Seattle HUD addresses share address text with a LandLord/Tenant code record (T19). {DI('mfprops')} {DI('code')}"] \
        + (KC.r04_shared_summary(C, DI) if KC_ON else [])


def r04_shared_rows(C, RI):
    W, b = C.st, C.b
    out = []
    for k in sorted(W.sl_rec):
        f = b.rec_by_id[W.sl_rec[k]]['fields']
        out.append(f"- Address \"{k[0]}, SEATTLE\": HUD properties {', '.join(f['hud_property_ids'])}; {len(f['seattle_code_recordnums'])} LandLord/Tenant code records. Label: {C.NAMEONLY}. {RI(W.sl_rec[k])}")
    return out + (KC.r04_shared_rows(C, RI) if KC_ON else [])


def synopsis(C, TV, DI, FI, GI):
    """Washington's lines in report 00 (the plain-language synopsis): Seattle's records, the Attorney General's complaints, the gaps to name."""
    t17, t18, t20 = TV['T17'], TV['T18'], TV['T20']
    SY = {
        'scope': ["Seattle's rental registrations and landlord and tenant code records", "the Attorney General's complaints against landlords and mortgage lenders"],
        'glance': [f"- {t17['value']:,} Seattle rental registrations and {t18['value']:,} Seattle housing code records about landlord and tenant matters. {DI('rrio')} {DI('code')}",
                   f"- {t20['value'][0]:,} Attorney General complaints against residential landlords, {t20['value'][1]:,} against manufactured-home community landlords "
                   f"and {t20['value'][2]:,} about mortgage lending. {DI('ag')}"],
        'section': ('Complaints and city records', [
            f"- Seattle's {t17['value']:,} rental registrations cover {t17['split']['units']:,} homes. Its {t18['value']:,} landlord and tenant code records are "
            f"{t18['split'][0]:,} requests and {t18['split'][1]:,} cases, opened {t18['dates'][0]} to {t18['dates'][1]}. {DI('rrio')} {DI('code')}",
            f"- The Attorney General's complaints in these three groups were opened {t20['dates'][0]} to {t20['dates'][1]}; each is counted once. {DI('ag')}",
            f"- Washington's Department of Revenue must register every manufactured-home community, but no public list of those communities was found, so none of "
            f"the {t20['value'][1]:,} complaints against community landlords can be tied to a registered community by an official ID. {FI('f6')}",
            f"- Seattle code records that share only an address with a HUD property are kept to the admin edition: Seattle publishes no property ID with them. {DI('code')}"]),
        'missing': [],
        'gaps': ['parcels', 'reet', 'sos', 'mhreg', 'evict', 'cities', 'dfi']}
    if KC_ON:   # the county's own lines: its scope, its method line, its glance line, its section, its gaps
        _k = KC.synopsis(C, TV, DI, FI, GI)
        SY['scope'] = SY['scope'] + _k['scope']
        SY['method'] = _k['method']
        SY['glance'] = SY['glance'] + _k['glance']
        SY['more_sections'] = [_k['section']]
        SY['gaps'] = SY['gaps'] + _k['gaps']
    return SY
