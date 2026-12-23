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

From the sixth version (builder 0.8.0, 2026-12-21, after Alexander's word of 2026-12-21 09:13 UTC: "We're not hiding the
people's names who are already called out in the government documentation") the profile also holds Washington's part of
the names layer: when the inputs manifest carries the names rule document, configure() switches the edition, the county
module names deed parties under the deed rule and carries the attention line, and this file carries Seattle's registered
property contact names (T45), the admin groups of a contact name on two or more registrations (T50, f24) and the names
of complexes of fewer than 5 units. With the rule document absent, nothing here changes: the bundle is the fifth
version's. No name of a person is written in this file: names come from the city's file into the sealed records.
"""
import collections, csv, re, types

from bundle_core import BuildError, S, markup_text
import housing_county_wa_king as KC
import housing_names as HN
import housing_inspection_history as HIST3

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
NAMES_ON = False   # set by configure(): True when the inputs manifest also holds the names rule document (0.8.0, the sixth version)
NW = lambda before, after: after if NAMES_ON else before
P_ = 'export.housing.'
NAMES_RULES = {
    'seattle_contact': ("the propertycontactname field of a Seattle rental registration, with runs of spaces made one space; a blank name makes no record. It is the "
                        "registered property contact, as the city publishes it: the file does not say whether a contact is the owner, a manager or an agent."),
    'seattle_contact_name_group': ("contact names grouped by the exact-name rule; a group is a name on 2 or more registrations. The same name on two registrations is "
                                   "shared text, never a shown person or company: the city publishes no ID for a contact."),
    'complex_names_under_5_units': ("the name the county writes for an apartment complex of fewer than 5 units is carried from this version, as it is for every "
                                    "larger complex"),
}
NAMES_STREAMS = ['seattle_registration_contact_name', 'seattle_contact_name_group']
NAMES_NOPROP = {P_ + 'seattle_contact_names_on_two_or_more_registrations': 'Seattle rental registrations (no HUD property ID)'}
NAMES_SLIM_EXCLUDE = ('shared_name_seattle_contact:',)
GAP_OFFICERS_WA = ("Board members, officers and governors of owner organizations: in no file held (the Secretary of State's business search answers only a browser; "
                   "IRS Form 990 Part VII and SAM.gov's entity registrations are reachable and not yet pulled)")
n_ = lambda v: f'{v:,}'


def configure(M):
    """0.7.0: switch to the fifth version when the inputs hold King County's assessor files. A build without them is the fourth version, unchanged."""
    global KC_ON, NAMES_ON, TITLE, EDITION, SUPERSEDES, HELD, PARTY, DOCS_A, DOCS_B, SLIM_EXCLUDE, ANSWER_KEY
    if not KC.present(M):
        if HN.on(M):
            raise BuildError("Washington's names layer is built on the fifth version: the inputs hold the names rule document but not King County's files")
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
    if not HN.on(M):
        return
    # 0.8.0: the sixth version. The names layer is on: the county module names deed parties and carries the attention line; this file adds Seattle's contacts.
    NAMES_ON = KC.NAMES_ON = True
    TITLE = ('Housing, Washington: HUD overlay, King County land and owners, Seattle and state records, mortgages, federal exclusions and court cases, '
             'with the people the records name (seventh version)')
    # 0.9.0: the seventh version corrects the sixth (participant ID 0 is HUD's "none listed", not an agent); nothing else about the edition moves
    EDITION = 'seventh version'
    SUPERSEDES = 'wa-housing-2026-12-v6 (seal a79a0cf7e2144237f719d7d766a6d4ad0e54524dabb272fe1d9a1ac3ed9e3693)'
    _kc_held = ("King County assessor files: apartment complexes and mobile home park parcels, their tax accounts and sale records (organizations among the "
                "buyers and sellers named as recorded; people counted, never named)")
    if HELD[-1] != _kc_held:
        raise BuildError('the fifth version\'s King County line of the held list is not where the sixth version restates it')
    HELD = HELD[:-1] + ["King County assessor files: apartment complexes and mobile home park parcels, their tax accounts and sale records (buyers and sellers "
                        "named as recorded: organizations, and the parties the organization rule does not read as organizations, under the deed rule; the attention line on the tax account as published)",
                        "Seattle's registered property contact names, as the city publishes them",
                        "The names rule document (Alexander's words of 2026-12-21 and the rules that follow from them); no new data file: the names come from "
                        "files the fifth version already pins"]
    SLIM_EXCLUDE = SLIM_EXCLUDE + KC.NAMES_SLIM_EXCLUDE + NAMES_SLIM_EXCLUDE
    ANSWER_KEY += ('; v0.7 (atlas 5ae3d1e, amended before any build in 3dd9c9d and 625ee47, written before the sixth version) adds the names layer: system-side '
                   'people a government record names, T43 to T50 and findings f23 and f24, and restates the lines that said a name is held back; v0.9 (atlas 9b4963c, amended in 34bc4b1, written before the seventh version) corrects v0.8: participant ID 0 is not a management agent')
    globals().update(NOPROP_MORE={**KC.NOPROP_MORE, **KC.NAMES_NOPROP, **NAMES_NOPROP},
                     ENTITIES_NOTE_MORE=KC.ENTITIES_NOTE_MORE + (' Named deed parties (one entity per entry on a sale row) and the name groups are left out too; '
                                                                 'their records are in data/records.json (0.8.0).'))
    if HIST3.on(M):
        # 0.12.0: the eighth version adds HUD's file of December 1, 2026 (up to three inspections per property); every record of the seventh is carried
        TITLE = TITLE.replace('(seventh version)', '(eighth version)')
        EDITION = 'eighth version'
        SUPERSEDES = 'wa-housing-2026-12-v7 (seal a704789081346b3e9a14275d5c17126a9a38a9c496cc8b0f518efa5b9cd60a9e)'
        ANSWER_KEY += ("; v0.10 (atlas 988249f, written before the eighth version) adds HUD's last three multifamily inspections per property, T101 to T106 and findings h1 to h3, and restates "
                       'the line that said two successive scores can\'t be tested')
    # the builder calls this file's names_records, names_totals, names_findings, names_gaps, names_r01, names_synopsis and names_manifest only when the layer is on


def load(C):
    """Seattle rental registrations and landlord/tenant code records; the Attorney General's complaint file."""
    b, P, keep, rows_csv = C.b, C.P, C.keep, C.rows_csv
    W = C.st
    REL_RR = 'Seattle Rental Property Registration (j2xh-c7vt), all rows read 2026-12-20'
    REL_CD = 'Seattle Code Complaints and Violations (ez4a-iug7), all rows read 2026-12-20'
    RR_COLS = ['permitnum', 'permittypemapped', 'permittypedesc', 'rentalhousingunits', 'propertyname', 'registereddate', 'expiresdate', 'statuscurrent',
               'originaladdress1', 'originalcity', 'originalstate', 'originalzip', 'link']
    W.rr_rows = sorted(rows_csv(P('seattle_rrio.csv')), key=lambda r: r['permitnum'])
    W.REL_RR = REL_RR
    for r in W.rr_rows:
        b.record('seattle_rental_registration', REL_RR, 'seattle_registration:' + r['permitnum'], 'seattle_permitnum', r['propertyname'], keep(r, RR_COLS), 'rrio')
    b.columns_kept['seattle_rental_registration'] = 'columns kept: ' + ', '.join(RR_COLS) + NW(
        '. Left out: propertycontactname (a person), latitude, longitude, location1.',
        '. The registered property contact name is carried in its own record (seattle_registration_contact_name). Left out: latitude, longitude, location1.')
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


# ══ 0.8.0: Washington's part of the names layer (key v0.7): the county module's deed parties and attention lines, and Seattle's registered contacts ══
def names_records(C):
    """After the federal names records: King County's (deed parties, attention lines, the admin buyer groups), then Seattle's registered property contact
    names (one record per registration with a name) and the admin groups of a contact name on 2 or more registrations."""
    KC.names_records(C)
    b, W = C.b, C.st
    N = W.nm = types.SimpleNamespace(contact_rec={}, blank=0, keys=set(), grp={}, grp_rec={})
    grp, asp = collections.defaultdict(list), collections.defaultdict(set)
    for r in W.rr_rows:
        pn = r['permitnum']
        if pn in N.contact_rec or not pn.strip():
            raise BuildError('a Seattle registration number is blank or on two rows: the contact stream is keyed by the registration number')
        t = ' '.join((r['propertycontactname'] or '').split())
        if not t:
            N.blank += 1
            continue
        nk = C.name_key(t)
        if not nk:
            raise BuildError('a Seattle contact name has no letters or digits under the exact-name rule: it needs a stated reading. Registration ' + pn)
        N.keys.add(nk)
        grp[nk].append(pn); asp[nk].add(t)
        f = {'permitnum': pn, 'property_contact_name_as_published': t, 'statuscurrent': r['statuscurrent']}
        N.contact_rec[pn] = b.record('seattle_registration_contact_name', W.REL_RR, 'seattle_registration:' + pn, 'seattle_permitnum', r['propertyname'], f, 'rrio')
    if len(N.contact_rec) + N.blank != len(W.rr_rows):
        raise BuildError('Seattle contact records and blank names do not add to the registrations')
    b.columns_kept['seattle_registration_contact_name'] = (
        "one record per Seattle rental registration whose property contact name is not blank. Kept: the registration number (permitnum), the registered property "
        "contact name as the city publishes it (runs of spaces made one space) and the registration's status. Nothing else about the contact: the file gives no "
        "role, and no address of a contact is carried.")
    N.grp = {nk: sorted(v) for nk, v in grp.items() if len(v) >= 2}
    for nk in sorted(N.grp):
        f = {'name_text': nk, 'names_as_published': sorted(asp[nk]), 'rule': C.NAME_RULE + ' ' + NAMES_RULES['seattle_contact_name_group'],
             'registration_numbers': N.grp[nk], 'registrations': len(N.grp[nk])}
        N.grp_rec[nk] = b.record('seattle_contact_name_group', 'made in this bundle from the Seattle rental registration file', 'shared_name_seattle_contact:' + nk,
                                 'exact_name_text', nk, f, 'rrio', extra={'label': C.NAMEONLY})
    if N.grp_rec:
        b.columns_kept['seattle_contact_name_group'] = (
            "admin, made in this bundle: one record per registered property contact name on 2 or more Seattle registrations. Kept: the name by the exact-name rule "
            "and as published, and its registration numbers. Label shared_detail_not_identity: the same name on two registrations is not shown to be one person "
            "or one company.")


def names_totals(C, total):
    """T43 and T44 (county), T45 (Seattle), T46 to T48 (federal), T49 (county groups), T50 (Seattle groups and the small complexes now named)."""
    W = C.st
    N, K = W.nm, W.kc
    KC.names_totals_deeds(C, total)
    total('T45', "Seattle rental registrations whose registered property contact name is carried: registrations; blank; distinct names", len(N.contact_rec),
          'registrations (permitnum)', NAMES_RULES['seattle_contact'], ['rrio'],
          split={'blank': N.blank, 'registrations': len(W.rr_rows), 'distinct_names': len(N.keys)})
    HN.totals(C, total)
    KC.names_totals_groups(C, total)
    small = [a for a in K.apt.values() if a['units'] < 5]
    named = sum(1 for a in small if a['name'])
    total('T50', "Seattle property contact names on 2 or more registrations (shared detail, not identity): names; registrations under them; and King County "
                 "complexes of fewer than 5 units whose name is now carried / that have none", len(N.grp), 'names (exact-name rule)',
          NAMES_RULES['seattle_contact_name_group'] + ' Complexes: ' + NAMES_RULES['complex_names_under_5_units'] + '.', ['rrio', 'kcapt'],
          split={'registrations_under_those_names': sum(len(v) for v in N.grp.values()), 'complexes_under_5_units': len(small),
                 'complexes_under_5_units_with_a_name': named, 'complexes_under_5_units_blank': len(small) - named}, label=C.NAMEONLY, visibility='admin')


def names_findings(C, F, LQ, GQ):
    """f23 (county: named people on the latest deed record of 2 or more parcels) and f24 (Seattle: a contact name on 2 or more registrations). Both are
    candidates, admin, name only."""
    KC.names_findings(C, F, LQ, GQ)
    b, N = C.b, C.st.nm
    if not N.grp:
        return
    regs = sum(len(v) for v in N.grp.values())
    F['f24'] = b.finding(
        P_ + 'seattle_contact_names_on_two_or_more_registrations', '1', 'candidate', ['documented_anomaly'], ['record'],
        f"{n_(len(N.grp))} registered property contact names are each on 2 or more Seattle rental registrations, {n_(regs)} registrations in all. This is one "
        "spelling on two or more registrations: Seattle publishes no ID for a contact, so one name can be one company, one manager, or two parties with the "
        "same name.",
        [], list(N.grp_rec.values()), len(N.grp), 'names (exact-name rule)',
        ["What a contact is to the property: the registration file gives the registered property contact's name only, with no role",
         "Whether two registrations with one contact name share one person or company: the city publishes no ID for a contact",
         f"Contacts of the {n_(N.blank)} registrations whose contact name is blank"],
        extra={'label': C.NAMEONLY, 'registrations': regs})


def names_gaps(C, gap, F):
    """The federal names gaps, with Washington's wording of the first (its business registry answers only a browser)."""
    HN.gaps(C, gap, F, officers_item=GAP_OFFICERS_WA)


def _seattle_r01_line(C):
    t = {x['id']: x for x in C.b.totals}['T45']
    return (f"- Seattle rental registrations: {n_(t['value'])} of {n_(t['split']['registrations'])} carry a registered property contact name, as the city "
            f"publishes it ({n_(t['split']['distinct_names'])} distinct names; {n_(t['split']['blank'])} registrations have none) (T45). The file gives the "
            f"contact's name only: it does not say what the contact is to the property. {C.DI('rrio')}")


def _seattle_r01_table(C):
    t = {x['id']: x for x in C.b.totals}['T45']
    d = C.DI('rrio')
    return [f"### Registered property contact names on Seattle rental registrations: summary counts (the names are sealed records, not printed)", '',
            f"| Group | Count | Source ({d}) |", '|---|---|---|',
            f"| Registrations with a registered property contact name | {n_(t['value'])} | {d} |", f"| Registrations with a blank contact name | {n_(t['split']['blank'])} | {d} |",
            f"| All registrations | {n_(t['split']['registrations'])} | {d} |", f"| Distinct contact names | {n_(t['split']['distinct_names'])} | {d} |"]


def _group_tables(C):
    """Admin only (every row cites an admin record): f23's names with their parcels, and f24's names on 10 or more registrations."""
    b, W, RI = C.b, C.st, C.RI
    N, KN = W.nm, W.kc.nm
    out = []
    if KN.pg_rec:
        t = [f"### Names not read as organizations that are the latest recorded buyer of two or more {KC.COUNTY} parcels, in name order (admin edition only; name only)", '',
             f"| Name as recorded | Parcels | Complex units | County FIPS + parcel numbers (first 10) | Record ({C.DI('kcsale')}) |", '|---|---|---|---|---|']
        for nm in sorted(KN.pg_rec):
            f = b.rec_by_id[KN.pg_rec[nm]]['fields']
            ps = f['parcel_numbers']
            t.append(f"| {HN.cellsafe('; '.join(f['names_as_recorded']))} | {f['parcels']} | {n_(f['complex_units'])} | "
                     f"{', '.join(KC.FIPS + ':' + p for p in ps[:10])}{f' and {len(ps) - 10} more in the sealed record' if len(ps) > 10 else ''} | {RI(KN.pg_rec[nm])} |")
        out.append(t)
    big = [nk for nk in sorted(N.grp) if len(N.grp[nk]) >= 10]
    if N.grp_rec:
        t = [f"### Registered property contact names on 10 or more Seattle registrations, in name order (admin edition only; name only)", '',
             f"- {n_(len(big))} of the {n_(len(N.grp))} names on 2 or more registrations are printed here; every group is a sealed record. {C.DI('rrio')}", '',
             f"| Contact name as the city publishes it | Registrations | Record ({C.DI('rrio')}) |", '|---|---|---|']
        for nk in big:
            f = b.rec_by_id[N.grp_rec[nk]]['fields']
            t.append(f"| {HN.cellsafe('; '.join(f['names_as_published']))} | {n_(f['registrations'])} | {RI(N.grp_rec[nk])} |")
        out.append(t)
    return out


def names_r01(C, G):
    """Report 01's section 'People the records name': the federal lines and tables, with the county's and Seattle's lines after the first line and their
    tables at the end (summary counts for the public streams; the two name-group tables cite admin records)."""
    return HN.r01_section(C, G, more_lines=KC.names_r01_lines(C, G) + [_seattle_r01_line(C)],
                          more_tables=[KC.names_r01_tables(C, G), _seattle_r01_table(C)] + _group_tables(C))


def names_synopsis(C, TV, DI, FI, GI):
    """The synopsis section 'People the records name': public in both editions, so it names no person and states no number of T48, T49, T50, f23 or f24."""
    t = TV['T45']
    more = KC.names_synopsis_lines(C, TV, DI, GI) + [
        f"- {n_(t['value'])} Seattle rental registrations carry a registered property contact name, as the city publishes it. The file does not say what the "
        f"contact is to the property. {DI('rrio')}"]
    return HN.synopsis_section(C, TV, DI, GI, more_lines=more)


def names_manifest(C):
    return HN.manifest_block(C, more_rules={**KC.NAMES_RULES, **NAMES_RULES}, more_streams=KC.NAMES_STREAMS + NAMES_STREAMS)
