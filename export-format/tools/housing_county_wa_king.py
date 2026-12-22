"""King County, Washington (county FIPS 53033): land and owners for the housing lane.

Called by housing_state_wa.py when the inputs manifest holds King County's assessor files. Written 2026-12-21, after
WA_HOUSING_BUNDLE_KEY_v0.6.json was committed (atlas e7eba5c): the key and its independent recount came first, and this
module imports nothing from either.

Why (Alexander, 2026-12-20 00:15 UTC): the spine of the housing lane is land and owners, county + parcel number + address,
with HUD as an overlay. King County is the first county read; the other 38 Washington counties stay a named gap, never 0.

Official IDs, as the county defines them in its own record descriptions:
  parcel = Major (6 digits) + Minor (4 digits). A parcel number is unique only inside its county, so it is always
           written with the county's FIPS code: county_parcel:53033:<parcel number>.
  sale   = Excise Tax Number + Major + Minor, one row per parcel in a sale: county_sale:53033:<excise tax number>.
No county file carries a HUD property ID, a tax-credit project ID, a Seattle record number or an Attorney General
business ID, and none of those files carries a parcel number. Every tie between them is street text + ZIP or a name,
labeled shared_detail_not_identity and kept to the admin edition.

People. The county's sale file names every buyer and seller. A party is carried only when the deed-party organization
rule below accepts it; every other party is counted and never kept, and its text leaves this module's memory as soon as
the row is parsed. The tax account file's attention line is never read. Its mailing address is read only to group
parcels whose tax bills go to one address; the address text is dropped once the groups are named. A complex's name is
carried only for complexes of 5 or more units. These are choices made to follow Alexander's rules (people subjected to
the system are counts only) and the county's download terms; each is his to reverse.

A second county gets its own module in this shape: the stream names, ID forms and rules are written for "a county".
"""
import collections, csv, hashlib, io, os, re, types, zipfile

from bundle_core import BuildError, S, markup_text

FIPS = '53033'
COUNTY = 'King County'
DIR = 'county/53033/'
ZIPS = {'kcapt': ('Apartment Complex.zip', 'EXTR_AptComplex.csv'), 'kcpar': ('Parcel.zip', 'EXTR_Parcel.csv'),
        'kcacct': ('Real Property Account.zip', 'EXTR_RPAcct_NoName.csv'), 'kcsale': ('Real Property Sales.zip', 'EXTR_RPSale.csv'),
        'kclook': ('Lookup.zip', 'EXTR_LookUp.csv')}
PAGE = 'kc_assessor_data_download_page.html'
DEFS = {'kcdapt': 'Apartment Complex.doc', 'kcdlook': 'Lookup.doc', 'kcdpar': 'Parcel.doc', 'kcdacct': 'Real Property Account.doc',
        'kcdsale': 'Real Property Sales.doc'}
LAWS = [('RCW 84.36.560', 'rcw84.36.560', 'law/rcw_84.36.560.html', 'state_statute_html'),
        ('RCW 35.82.210', 'rcw35.82.210', 'law/rcw_35.82.210.html', 'state_statute_html'),
        ('RCW 82.45.010', 'rcw82.45.010', 'law/rcw_82.45.010.html', 'state_statute_html'),
        ('RCW 82.45.060', 'rcw82.45.060', 'law/rcw_82.45.060.html', 'state_statute_html'),
        ('RCW 82.45.150', 'rcw82.45.150', 'law/rcw_82.45.150.html', 'state_statute_html'),
        ('RCW 84.40.020', 'rcw84.40.020', 'law/rcw_84.40.020.html', 'state_statute_html'),
        ('RCW 42.56.070', 'rcw42.56.070', 'law/rcw_42.56.070.html', 'state_statute_html'),
        ('WAC 458-61A-211', 'wac458-61A-211', 'law/wac_458-61A-211.html', 'state_rule_html')]
PARTY = {'kc': 'King County Department of Assessments'}
DATA_TYPE = 'county_assessor_release_file'
TERMS_TYPE = 'county_download_terms_page'
P_ = 'export.housing.'
# 0.8.0, the names layer (housing_names.py): set by the state profile's configure() when the inputs hold the names rule document. Off, this module
# builds the fifth version's county records, totals and lines unchanged.
NAMES_ON = False
NW = lambda before, after: after if NAMES_ON else before
CLAUSES = ['a_mobile_home_park_parcel', 'b_sale_in_or_after_year_built', 'c_sale_principal_use_apartments', 'd_buyer_on_last_deed_record_before_year_built']
APT_USE = '4'           # lookup 2 (principal use): APT(4+ UNITS)
RESIDENTIAL_USE = '6'   # lookup 2 (principal use): RESIDENTIAL
NAMES_SLIM_EXCLUDE = ('county_deed_party:', 'shared_name_deed_buyer_person:')
SLIM_EXCLUDE = ('county_parcel:', 'county_sale:', 'shared_name_deed_buyer:', 'shared_tax_mail_group:', 'shared_address_zip:', 'shared_name_mobile_home_park:')
ADDRESS_STREAMS_MORE = ('county_hud_address_match',)
NOPROP_MORE = {P_ + 'king_county_apartment_complexes_with_exempt_tax_account': 'King County tax accounts (county records carry no HUD property ID)',
               P_ + 'king_county_sales_marked_corporate_affiliates': 'King County sale records (no HUD property ID)',
               P_ + 'king_county_bulk_portfolio_sales': 'King County sale records (no HUD property ID)',
               P_ + 'king_county_distress_sales': 'King County sale records (no HUD property ID)',
               P_ + 'king_county_buyer_names_on_two_or_more_parcels': 'King County buyer-name groups (no HUD property ID)',
               P_ + 'king_county_tax_bills_sent_to_one_address': 'King County tax-mail groups (no HUD property ID)',
               P_ + 'seattle_landlord_tenant_records_at_king_county_complex_addresses': 'Seattle code records at complex addresses (no HUD property ID)',
               P_ + 'king_county_park_names_equal_ag_mh_landlord_business_names': 'mobile home park name matches (no HUD property ID)'}
ENTITIES_NOTE_MORE = (' County parcels and sales (one entity per parcel and per sale) and the county shared-detail groups and matches are left out of '
                      'this list too; their records are in data/records.json (0.7.0).')
WORDING = {
    'f2_outside_hud': "Owners outside HUD programs: King County's parcel and sale records are held from this version, but no official ID ties a HUD owner to a "
                      "county parcel, and the other 38 counties' land records were not reached, so what these owners hold outside HUD programs is not shown",
    'f8_foreclosure': "Foreclosure filings by servicer: court records were not reached; King County's sale file marks sales with a foreclosure reason (T35) but is "
                      "not a list of filings by servicer, and the other 38 counties' land records are not held",
    'offices': 'Washington state, county and city offices',
    'syn_land_records': "County land records would show that. King County's are now read (see 'King County land and owners'); the other 38 counties' were not "
                        "reached. No official ID ties a HUD owner to a county parcel, so holdings of the same owners outside HUD programs are still not shown."}

# ── rules (each is stated in the manifest and beside the totals that use it) ───────────────────────────────────────────────
MHP_CODE = '38'   # lookup 102 (present use): Mobile Home Park
STAT = {'T': 'Taxable', 'X': 'Exempt', 'O': 'Operating'}
SET_ASIDE_WARNINGS, SET_ASIDE_REASON = {'24', '33', '37', '42', '43'}, '15'
AFFILIATES, BULK = '11', '59'
DISTRESS = {'13': 'bankruptcy_receiver_or_trustee', '14': 'sheriff_or_tax_sale', '23': 'forced_sale', '60': 'short_sale'}
FORECLOSURE_REASON = '4'
FORMS = set('LLC LLP LLLP LP INC INCORPORATED CORP CORPORATION LTD LIMITED PLLC PARTNERSHIP COMPANY'.split())
BUSINESS = set('ASSOCIATES ASSOCIATION ASSN ASSOC PROPERTIES APARTMENTS APTS INVESTMENTS INVESTORS HOLDINGS ENTERPRISES VENTURES PARTNERS HOUSING '
               'DEVELOPMENT MANAGEMENT REALTY AUTHORITY FOUNDATION UNIVERSITY COLLEGE HOSPITAL INSTITUTE COOPERATIVE BANCORP MORTGAGE SAVINGS FEDERAL GROUP '
               'CAPITAL FUND SERVICES'.split())
PHRASES = ['UNITED STATES', 'CITY OF', 'STATE OF', 'COUNTY OF', 'KING COUNTY', 'PORT OF', 'TOWN OF', 'SCHOOL DISTRICT', 'BANK OF', 'NATIONAL BANK',
           'SAVINGS BANK', 'STATE BANK', 'MUTUAL BANK', 'CREDIT UNION']
RULES = {
    'roster': 'every parcel on the apartment complex file, plus every parcel whose present use is Mobile Home Park (lookup 102, code 38)',
    'parcel': f'Major zero-filled to 6 + Minor zero-filled to 4; unique inside {COUNTY} only, so always written with county FIPS {FIPS}',
    'sale': 'Excise Tax Number + Major + Minor, as the county defines it; one sale = one excise number; a sale\'s price and date repeat on each of its rows, '
            'so a price is counted once per sale and no price total is taken over rows',
    'latest_deed_record': 'per parcel, the sale row with the latest document date (ties: the higher excise number) after setting aside rows the assessor marks 24 '
                          'easement or right-of-way, 33 lease or lease-hold, 37 securing of debt, 42 or 43 development rights, and rows whose sale reason is 15 '
                          'Easement; the party on it is the latest recorded buyer, never called the owner',
    'buyer_name_group': 'kept buyer parties on the latest deed record, grouped by the exact-name rule; a group is a name on 2 or more roster parcels',
    'tax_mail_group': 'tax accounts grouped by address line + city/state + first 5 ZIP digits (upper case, other characters to spaces, spaces collapsed; a blank '
                      'address line is never grouped); a group is 2 or more roster parcels; groups are ordered by lowest parcel number, then their sorted parcel '
                      'numbers, then the address key, and a group is named by its lowest parcel number, with #1, #2, ... added in that order when more than one '
                      'group has the same lowest parcel; the address is never kept',
    'address_zip': 'street text and 5-digit ZIP both required; upper case, every character other than A-Z, 0-9 and space made a space, spaces collapsed; no '
                   'street suffix is rewritten; the county side is the apartment file\'s address with its trailing ZIP split off',
    'deed_party_organization_rule': "A buyer or seller field is split into parties at each '+'. A party is kept, as recorded with outer spaces trimmed, only if, in "
                                    "upper case with every character other than A-Z, 0-9 and & made a space, it has a token in the legal-form list or the "
                                    "business-word list, or contains one of the phrases as whole words. Parties it refuses are counted, never kept. Legal forms: "
                                    + ' '.join(sorted(FORMS)) + '. Business words: ' + ' '.join(sorted(BUSINESS)) + '. Phrases: ' + '; '.join(PHRASES)
                                    + ". Left out on purpose: TRUST, TRUSTEE, ESTATE, CHURCH, BANK alone, PARK, HOMES, CO, PS, PC, NA: each is also a surname, "
                                      "initials, or marks a person's own holding. Initials are not joined before the test, so a person's initials never read as a legal form.",
    'money': "appraised and taxable values and sale prices are the county's whole-dollar figures, carried as recorded; no tax amount, rate or per-unit figure is computed"}
RULE_ADDR = 'street text + 5-digit ZIP (county_layer.rules.address_zip in manifest.json)'
RULE_NAME = 'exact-name rule (exact_name_rule in manifest.json)'

pin = lambda r: r['Major'].strip().zfill(6) + r['Minor'].strip().zfill(4)
flat = lambda s: ' '.join(re.sub(r'[^A-Z0-9 ]', ' ', str(s or '').upper()).split())
zip5 = lambda z: re.sub(r'\D', '', str(z).split('.')[0])[:5]
srt = lambda d: dict(sorted(d.items()))
band = lambda n: '2 to 4' if n <= 4 else '5 to 9' if n <= 9 else '10 to 24' if n <= 24 else '25 or more'
iso = lambda d: d[6:10] + '-' + d[0:2] + '-' + d[3:5]
n_ = lambda v: f'{v:,}'
andj = lambda xs: xs[0] if len(xs) == 1 else ', '.join(xs[:-1]) + ' and ' + xs[-1]
cellsafe = lambda s: str(s).replace('|', '/')


def addr_parts(a):
    """The apartment file's address is one text, street then ZIP: (street, ZIP), or (street, '') where no ZIP ends it, or ('', '')."""
    a = flat(a)
    m = re.fullmatch(r'(.+) (\d{5})', a)
    return (m.group(1), m.group(2)) if m else (a, '')


def is_org(party):
    t = re.sub(r'[^A-Z0-9&]', ' ', party.upper()).split()
    j = ' ' + ' '.join(t) + ' '
    return bool(set(t) & (FORMS | BUSINESS)) or any(f' {p} ' in j for p in PHRASES)


def parties(field):
    """(organization parties kept, as recorded; number of parties not kept; whether the field is blank) for one buyer or seller field."""
    raw = field.strip()
    if not raw:
        return [], 0, True
    ps = [p.strip() for p in raw.split('+') if p.strip()]
    kept = [p for p in ps if is_org(p)]
    return kept, len(ps) - len(kept), False


def files():
    """Every input this module needs, as paths in the inputs manifest."""
    return ([DIR + z for z, _ in ZIPS.values()] + [DIR + PAGE] + [DIR + 'desc/' + f for f in DEFS.values()] + [f for _, _, f, _ in LAWS])


def present(M):
    """True when the inputs hold King County's files; False when they hold none of the county's own; stops on a partial set."""
    own = [DIR + z for z, _ in ZIPS.values()] + [DIR + PAGE] + [DIR + 'desc/' + f for f in DEFS.values()]
    have = [f for f in own if f in M]
    if not have:
        return False
    miss = [f for f in files() if f not in M]
    if miss:
        raise SystemExit("King County's files are only partly in the inputs manifest; missing: " + ', '.join(miss))
    return True


def docs():
    """(documents after the state's data files, documents after the state's law files): key, file, doc_type, party."""
    a = [(k, DIR + z, DATA_TYPE, 'kc') for k, (z, _) in ZIPS.items()] + [('kcpage', DIR + PAGE, TERMS_TYPE, 'kc')] \
        + [(k, DIR + 'desc/' + f, 'county_data_dictionary', 'kc') for k, f in DEFS.items()]
    return a, [(k, f, dt, 'leg') for _, k, f, dt in LAWS]


def _zrows(C, key):
    z, member = ZIPS[key]
    zf = zipfile.ZipFile(C.P(DIR + z))
    if member not in zf.namelist():
        raise BuildError(f'{z} does not hold {member}')
    return csv.DictReader(io.TextIOWrapper(zf.open(member), encoding='latin-1', newline=''))


def _doc_text(path):
    """A .doc record description read without a converter: its bytes as Latin-1, every character outside printable ASCII made a space, spaces collapsed."""
    return ' '.join(re.sub(r'[^\x20-\x7e]', ' ', open(path, 'rb').read().decode('latin-1')).split())


# ── records ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def load(C):
    """Complexes, mobile home park parcels, tax accounts, sale records and the latest deed record per parcel."""
    b = C.b
    K = C.st.kc = types.SimpleNamespace()
    REL = lambda what: f"{COUNTY} Department of Assessments data download, {what} (server date 2026-12-19, read 2026-12-21)"
    PE = lambda p: f'county_parcel:{FIPS}:{p}'
    K.PE = PE

    def new(stream, release, ent, idsys, name, fields, doc, extra=None):
        """A record that must be new: two rows alike in every kept field would stop the build here, never pass as one."""
        n0 = len(b.records)
        rid = b.record(stream, release, ent, idsys, name, fields, doc, extra=extra)
        if len(b.records) == n0:
            raise BuildError(f'two {stream} rows are alike in every kept field: {ent}')
        return rid

    LU = collections.defaultdict(dict)
    for r in _zrows(C, 'kclook'):
        LU[r['LUType'].strip()][r['LUItem'].strip()] = r['LUDescription'].strip()
    if LU['102'].get(MHP_CODE) != 'Mobile Home Park':
        raise BuildError('present-use code 38 is not Mobile Home Park in the county lookup')

    def words(lutype, code):
        code = code.strip()
        if not code:
            return '(blank)'
        w = LU[lutype].get(code)
        return w if w else f'code {code} (not in the county lookup)'
    K.words = words

    # roster: every complex, plus every parcel whose present use is Mobile Home Park
    apt, K.apt_rows = {}, 0
    for r in _zrows(C, 'kcapt'):
        K.apt_rows += 1
        p = pin(r)
        if p in apt:
            raise BuildError(f'a parcel is on the apartment complex file twice: county {FIPS} parcel {p}')
        apt[p] = {'name': r['ComplexDescr'].strip(), 'buildings': r['NbrBldgs'].strip(), 'stories': r['NbrStories'].strip(), 'units': int(r['NbrUnits'] or 0),
                  'year_built': r['YrBuilt'].strip(), 'address': r['Address'].strip()}
    par, K.par_rows = {}, 0
    for r in _zrows(C, 'kcpar'):
        K.par_rows += 1
        p = pin(r)
        if p in apt or r['PresentUse'].strip() == MHP_CODE:
            if p in par:
                raise BuildError(f'a roster parcel is on the parcel file twice: county {FIPS} parcel {p}')
            par[p] = {'use_code': r['PresentUse'].strip(), 'use': words('102', r['PresentUse']), 'district': r['DistrictName'].strip(),
                      'prop_type': r['PropType'].strip(), 'prop_name': r['PropName'].strip()}
    if set(apt) - set(par):
        raise BuildError(f'{len(set(apt) - set(par))} complexes are not on the parcel file; T31 says every complex is')
    mhp = {p for p, r in par.items() if r['use_code'] == MHP_CODE}
    roster = set(apt) | mhp
    K.apt, K.par, K.mhp, K.roster = apt, par, mhp, roster
    K.units = {p: a['units'] for p, a in apt.items()}
    K.ap = {p: addr_parts(a['address']) for p, a in apt.items()}
    K.dist = lambda p: par[p]['district'] or '(blank)'
    K.kind = lambda p: 'apartment_complex' if p in apt else 'mobile_home_park'
    K.cx_rec, K.park_rec = {}, {}
    for p in sorted(apt):
        a, q = apt[p], par[p]
        f = {'county_fips': FIPS, 'parcel_number': p, 'complex_name': a['name'] if (a['units'] >= 5 or NAMES_ON) else '',
             'complex_name_withheld_under_5_units': bool(a['units'] < 5 and a['name'] and not NAMES_ON), 'buildings': a['buildings'], 'stories': a['stories'], 'units': a['units'],
             'year_built': a['year_built'], 'address_as_listed': a['address'], 'present_use': q['use'], 'district_name': q['district'], 'property_type': q['prop_type']}
        K.cx_rec[p] = new('county_apartment_complex', REL('Apartment Complex.zip with Parcel.zip'), PE(p), 'county_fips_parcel_number', f['complex_name'], f, 'kcapt',
                          extra={'second_doc_id': b.doc_by_key['kcpar']})
    for p in sorted(mhp):
        q = par[p]
        f = {'county_fips': FIPS, 'parcel_number': p, 'property_name': q['prop_name'], 'present_use': q['use'], 'district_name': q['district'], 'property_type': q['prop_type']}
        K.park_rec[p] = new('county_mobile_home_park_parcel', REL('Parcel.zip'), PE(p), 'county_fips_parcel_number', q['prop_name'], f, 'kcpar')
    b.columns_kept['county_apartment_complex'] = (
        "one record per row of the apartment complex file. Kept: county FIPS, parcel number, complex name (" + NW("5 or more units only; a name of a smaller complex is "
        "withheld and only marked", "every complex that has one, as the county writes it; the withheld mark reads false on every record") + "), number of buildings, stories and units, year built, the address as the county writes it, and from the parcel file the present "
        "use in the lookup's words, district name and property type. Left out: the assessor's quality, condition, appeal, location and view fields, and every "
        "other column.")
    b.columns_kept['county_mobile_home_park_parcel'] = ("one record per parcel whose present use is Mobile Home Park. Kept: county FIPS, parcel number, property name as "
                                                        "the assessor lists it, present use, district name, property type. A park can lie on more than one parcel.")

    # tax accounts (the attention line is never read; the mailing address is read only to group and is dropped below)
    acc = collections.defaultdict(list)
    mg, K.acct_rows, K.blank_mail = collections.defaultdict(set), 0, 0
    money = lambda r, c: int(r[c] or 0)
    K.acct_rec = collections.defaultdict(list)
    K.attn, K.roster_acct_rows = [], 0   # 0.8.0: attention lines of roster rows, read only when the names layer is on
    for r in _zrows(C, 'kcacct'):
        K.acct_rows += 1
        p = pin(r)
        if p not in roster:
            continue
        K.roster_acct_rows += 1
        if NAMES_ON:
            _line = ' '.join(r['AttnLine'].split())
            if _line:
                K.attn.append((p, r['AcctNbr'].strip(), r['BillYr'].strip(), _line))
        st = r['TaxStat'].strip()
        a = {'county_fips': FIPS, 'parcel_number': p, 'account_number': r['AcctNbr'].strip(), 'levy_code': r['LevyCode'].strip(), 'tax_status': st,
             'tax_status_words': STAT.get(st, 'code ' + st), 'bill_year': r['BillYr'].strip(), 'new_construction_flag': r['NewConstructionFlag'].strip(),
             'taxable_value_reason': r['TaxValReason'].strip(), 'appraised_land_value': money(r, 'ApprLandVal'), 'appraised_improvements_value': money(r, 'ApprImpsVal'),
             'taxable_land_value': money(r, 'TaxableLandVal'), 'taxable_improvements_value': money(r, 'TaxableImpsVal')}
        acc[p].append(a)
        K.acct_rec[p].append(new('county_tax_account', REL('Real Property Account.zip'), PE(p), 'county_fips_parcel_number', '', a, 'kcacct'))
        mk = (flat(r['AddrLine']), flat(r['CityState']), zip5(r['ZipCode']))
        if mk[0]:
            mg[mk].add(p)
        else:
            K.blank_mail += 1
    K.acc = acc
    mgs = sorted((min(v), tuple(sorted(v)), k) for k, v in mg.items() if len(v) >= 2)
    K.mail_addresses_with_one_parcel = len(mg) - len(mgs)
    first_n, seen = collections.Counter(g[0] for g in mgs), collections.Counter()
    K.mail_groups = []   # (group name, parcels): the address key is used only to order groups and is not kept
    for lo, ps, _k in mgs:
        seen[lo] += 1
        K.mail_groups.append((lo if first_n[lo] == 1 else f'{lo}#{seen[lo]}', list(ps)))
    K.mail_groups_sharing_lowest = sum(1 for lo, _p, _k in mgs if first_n[lo] > 1)
    del mg, mgs
    if len({g for g, _ in K.mail_groups}) != len(K.mail_groups):
        raise BuildError('two tax-mail groups have the same name')
    b.columns_kept['county_tax_account'] = (
        "one record per roster row of the account file. Kept: county FIPS, parcel number, account number, levy code, tax status (T Taxable, X Exempt, O Operating, "
        "as the county defines them), bill year, new construction flag, taxable value reason, appraised land and improvement values, taxable land and improvement "
        "values. Left out: " + NW("the attention line (never read) and every mailing address field (read only to group parcels; never kept).",
                                  "every mailing address field (read only to group parcels; never kept). The attention line is its own stream, "
                                  "county_tax_account_attention_line."))

    # sale records: only the roster's rows are parsed; a party the organization rule refuses is counted and its text is not kept past this loop
    whole, srows = collections.Counter(), []
    for r in _zrows(C, 'kcsale'):
        e = r['ExciseTaxNbr'].strip()
        whole[e] += 1
        p = pin(r)
        if p not in roster:
            continue
        d, price = r['DocumentDate'].strip(), r['SalePrice'].strip()
        if not re.fullmatch(r'\d\d/\d\d/\d{4}', d) or not re.fullmatch(r'\d+', e) or not re.fullmatch(r'-?\d+', price):
            raise BuildError('a roster sale row has an unexpected date, excise number or price format')
        kb, nb, bb = parties(r['BuyerName'])
        ks, ns, sb = parties(r['SellerName'])
        srows.append({'e': e, 'p': p, 'date': iso(d), 'price': int(price), 'recording': r['RecordingNbr'].strip(), 'ptype': words('1', r['PropertyType']),
                      'puse': words('2', r['PrincipalUse']), 'instr': words('6', r['SaleInstrument']), 'reason': words('5', r['SaleReason']),
                      'reason_code': r['SaleReason'].strip(), 'pclass': words('4', r['PropertyClass']), 'flags': r['SaleWarning'].split(),
                      'af': [r['AFForestLand'].strip(), r['AFCurrentUseLand'].strip(), r['AFNonProfitUse'].strip(), r['AFHistoricProperty'].strip()],
                      'kb': kb, 'nb': nb, 'bb': bb, 'ks': ks, 'ns': ns, 'sb': sb,
                      'b50': len(r['BuyerName'].strip()) == 50, 's50': len(r['SellerName'].strip()) == 50})
        if NAMES_ON:   # 0.8.0: every party's text in field order, for the deed rule; without the layer a refused party's text is not kept past this loop
            srows[-1].update({'all_b': [x.strip() for x in r['BuyerName'].strip().split('+') if x.strip()],
                              'all_s': [x.strip() for x in r['SellerName'].strip().split('+') if x.strip()], 'puse_code': r['PrincipalUse'].strip()})
    K.sale_file_rows, K.sale_file_sales = sum(whole.values()), len(whole)
    if len({(s['e'], s['p']) for s in srows}) != len(srows):
        raise BuildError('excise number + parcel is not unique among the roster sale rows')
    by_ex = collections.defaultdict(list)
    for s in srows:
        by_ex[s['e']].append(s)
    for e, v in by_ex.items():
        if len({x['price'] for x in v}) > 1 or len({x['date'] for x in v}) > 1:
            raise BuildError('a sale has different prices or dates on its rows: excise ' + e)
    K.whole = {e: whole[e] for e in by_ex}
    del whole
    K.srows, K.by_ex = srows, by_ex
    K.sale_rec = {}
    for s in srows:
        f = {'county_fips': FIPS, 'excise_tax_number': s['e'], 'parcel_number': s['p'], 'document_date': s['date'], 'sale_price': s['price'],
             'recording_number': s['recording'], 'property_type': s['ptype'], 'principal_use': s['puse'], 'sale_instrument': s['instr'], 'sale_reason': s['reason'],
             'sale_reason_code': s['reason_code'], 'property_class': s['pclass'], 'sale_warning_codes': s['flags'], 'sale_warnings': [words('7', c) for c in s['flags']],
             'affidavit_forest_land': s['af'][0], 'affidavit_current_use_land': s['af'][1], 'affidavit_nonprofit_use': s['af'][2], 'affidavit_historic_property': s['af'][3],
             'buyer_organizations_as_recorded': s['kb'], 'seller_organizations_as_recorded': s['ks'], 'buyer_parties_not_carried': s['nb'],
             'seller_parties_not_carried': s['ns'], 'buyer_field_blank': s['bb'], 'seller_field_blank': s['sb'], 'parcels_on_the_sale_in_the_whole_file': K.whole[s['e']]}
        K.sale_rec[(s['e'], s['p'])] = new('county_sale', REL('Real Property Sales.zip'), f"county_sale:{FIPS}:{s['e']}", 'county_fips_excise_tax_number', '', f, 'kcsale')
    b.columns_kept['county_sale'] = (
        "one record per roster row of the sale file (excise tax number + parcel). Kept: county FIPS, excise tax number, parcel number, document date, sale price, "
        "recording number, and in the lookup's words property type, principal use, sale instrument, sale reason, property class and each sale warning (with the "
        "warning and reason codes beside the words); the affidavit's forest land, current use, nonprofit use and historic property marks; buyer and seller "
        "organizations the deed-party organization rule keeps, as recorded; the number of buyer and seller parties not carried; and how many parcels the sale covers "
        "in the whole file. Left out: " + NW("every party the organization rule refuses (counted, never kept), and the plat fields.",
                                           "the plat fields. A party the organization rule refuses is counted here and is not in this record; where the deed rule "
                                           "reaches it, it is its own record in county_deed_party_named."))

    # latest deed record per parcel
    aside = lambda s: bool(set(s['flags']) & SET_ASIDE_WARNINGS) or s['reason_code'] == SET_ASIDE_REASON
    K.aside = aside
    latest, n_aside = {}, collections.Counter()
    for s in srows:
        if aside(s):
            n_aside[s['p']] += 1
            continue
        k = (s['date'], int(s['e']))
        if s['p'] not in latest or k > latest[s['p']][0]:
            latest[s['p']] = (k, s)
    K.latest = {p: s for p, (_, s) in latest.items()}
    K.rows_set_aside = sum(n_aside.values())
    K.lat_names = {p: sorted({C.name_key(x) for x in s['kb']}) for p, s in K.latest.items()}
    K.latest_rec = {}
    for p in sorted(K.latest):
        s = K.latest[p]
        f = {'county_fips': FIPS, 'parcel_number': p, 'kind': K.kind(p), 'excise_tax_number': s['e'], 'document_date': s['date'], 'sale_price': s['price'],
             'buyer_organizations_as_recorded': s['kb'], 'buyer_parties_not_carried': s['nb'], 'buyer_field_blank': s['bb'],
             'marked_corporate_affiliates': AFFILIATES in s['flags'], 'sale_rows_of_this_parcel_set_aside': n_aside[p]}
        K.latest_rec[p] = new('county_latest_deed_record', 'made in this bundle from the King County sale file (latest deed record rule)', PE(p),
                              'county_fips_parcel_number', '', f, 'kcsale')
    b.columns_kept['county_latest_deed_record'] = ("made in this bundle, one record per roster parcel with a deed record left after the set-aside rule: "
                                                   + RULES['latest_deed_record'] + ". The bulk account file carries no taxpayer name, so the latest recorded buyer "
                                                   "is not shown to be the current owner.")


def shared_detail(C):
    """Buyer-name groups, tax-mail groups, and the address and name matches with HUD, tax-credit, Seattle and Attorney General records.
    All of it is shared detail, never identity: labeled, and admin-only wherever it is listed."""
    b, K, W = C.b, C.st.kc, C.st
    lab = lambda second=None: {'label': C.NAMEONLY, **({'second_doc_id': b.doc_by_key[second]} if second else {})}

    def held(ps):
        cx = [p for p in ps if p in K.apt]
        return {'parcel_numbers': sorted(ps), 'parcels': len(ps), 'complex_parcels': len(cx), 'complex_units': sum(K.units[p] for p in cx),
                'mobile_home_park_parcels': len(ps) - len(cx)}

    # buyer-name groups
    grp, asrec = collections.defaultdict(set), collections.defaultdict(set)
    for p, s in K.latest.items():
        for x in s['kb']:
            grp[C.name_key(x)].add(p)
            asrec[C.name_key(x)].add(x)
    K.names_on_one_parcel = sum(1 for v in grp.values() if len(v) < 2)
    K.bg = {nm: sorted(v) for nm, v in grp.items() if len(v) >= 2}
    K.bg_rec = {}
    for nm in sorted(K.bg):
        f = {'county_fips': FIPS, 'name_text': nm, 'names_as_recorded': sorted(asrec[nm]), 'rule': RULE_NAME + '; ' + RULES['buyer_name_group'], **held(K.bg[nm])}
        K.bg_rec[nm] = b.record('county_buyer_name_group', 'made in this bundle from the King County sale file (latest deed records)',
                                f'shared_name_deed_buyer:{FIPS}:{nm}', 'exact_name_text', nm, f, 'kcsale', extra=lab())
    # tax-mail groups (named by parcel number; the address is not in the record)
    K.mg_rec = {}
    for name, ps in K.mail_groups:
        nms = sorted({x for p in ps for x in K.lat_names.get(p, [])})
        f = {'county_fips': FIPS, 'group_name': name, 'rule': 'tax-mail group rule (county_layer.rules.tax_mail_group in manifest.json); the address is never kept',
             **held(ps), 'latest_buyer_organization_names': nms, 'different_latest_buyer_organization_names': len(nms)}
        K.mg_rec[name] = b.record('county_tax_mail_group', 'made in this bundle from the King County account file (mailing address read only to group)',
                                  f'shared_tax_mail_group:{FIPS}:{name}', 'county_tax_mail_group_name', name, f, 'kcacct', extra=lab())
    # street text + ZIP: the county side
    ka = collections.defaultdict(set)
    for p, (s_, z) in K.ap.items():
        if s_ and z:
            ka[(s_, z)].add(p)
    K.ka = ka
    ent = lambda k: f'shared_address_zip:{FIPS}:{k[0]}|{k[1]}'

    def key2(street, z):
        k = (flat(street), zip5(z))
        return k if k[0] and len(k[1]) == 5 else None

    # HUD Section 8 properties in the county
    K.king = [p for p in C.st_props if p['county_name_text'].strip().upper() == 'KING']
    kh = collections.defaultdict(set)
    for p in K.king:
        k = key2(p['address_line1_text'], p['zip_code'])
        if k:
            kh[k].add(p['property_id'])
    K.kh = kh
    K.king_ids, K.king_keyed = {p['property_id'] for p in K.king}, {x for v in kh.values() for x in v}
    K.hud_rec, K.p_hud = {}, collections.defaultdict(list)
    for k in sorted(set(kh) & set(ka)):
        ps = sorted(ka[k])
        f = {'county_fips': FIPS, 'address_text': k[0], 'zip_text': k[1], 'rule': RULE_ADDR, 'hud_property_ids': sorted(kh[k], key=int), 'parcel_numbers': ps,
             'latest_recorded_buyer_organizations_by_parcel': {p: K.latest[p]['kb'] for p in ps if p in K.latest and K.latest[p]['kb']}}
        K.hud_rec[k] = b.record('county_hud_address_match', 'made in this bundle from the HUD property file and the King County apartment complex file', ent(k),
                                'exact_address_text', f'{k[0]}, {k[1]}', f, 'mfprops', extra=lab('kcapt'))
        for x in kh[k]:
            K.p_hud[x].append(K.hud_rec[k])
    # tax-credit projects
    kl = collections.defaultdict(set)
    for r in C.li_rows:
        k = key2(r['proj_add'], r.get('proj_zip', ''))
        if k:
            kl[k].add(r['hud_id'].strip())
    K.kl, K.li_rec = kl, {}
    for k in sorted(set(kl) & set(ka)):
        f = {'county_fips': FIPS, 'address_text': k[0], 'zip_text': k[1], 'rule': RULE_ADDR, 'lihtc_hud_ids': sorted(kl[k]), 'parcel_numbers': sorted(ka[k])}
        K.li_rec[k] = b.record('county_lihtc_address_match', 'made in this bundle from the LIHTC database and the King County apartment complex file', ent(k),
                               'exact_address_text', f'{k[0]}, {k[1]}', f, 'lihtc', extra=lab('kcapt'))
    # Seattle rental registrations
    kr = collections.defaultdict(set)
    for r in W.rr_rows:
        k = key2(r['originaladdress1'], r['originalzip'])
        if k:
            kr[k].add(r['permitnum'])
    K.kr, K.rr_rec = kr, {}
    for k in sorted(set(kr) & set(ka)):
        f = {'county_fips': FIPS, 'address_text': k[0], 'zip_text': k[1], 'rule': RULE_ADDR, 'seattle_permitnums': sorted(kr[k]), 'parcel_numbers': sorted(ka[k])}
        K.rr_rec[k] = b.record('county_seattle_registration_address_match', 'made in this bundle from the Seattle rental registrations and the King County apartment complex file',
                               ent(k), 'exact_address_text', f'{k[0]}, {k[1]}', f, 'rrio', extra=lab('kcapt'))
    # Seattle LandLord/Tenant code records
    kc, K.lt_year = collections.defaultdict(set), {}
    for r in W.lt_rows:
        K.lt_year[r['recordnum']] = r['opendate'][:4] or '(blank)'
        k = key2(r['originaladdress1'], r['originalzip'])
        if k:
            kc[k].add(r['recordnum'])
    K.kc, K.cd_rec = kc, {}
    for k in sorted(set(kc) & set(ka)):
        f = {'county_fips': FIPS, 'address_text': k[0], 'zip_text': k[1], 'rule': RULE_ADDR, 'seattle_code_recordnums': sorted(kc[k]), 'parcel_numbers': sorted(ka[k])}
        K.cd_rec[k] = b.record('county_seattle_code_address_match', 'made in this bundle from the Seattle code records and the King County apartment complex file',
                               ent(k), 'exact_address_text', f'{k[0]}, {k[1]}', f, 'code', extra=lab('kcapt'))
    # mobile home park property names and Attorney General manufactured-home landlord business names
    mn = collections.defaultdict(set)
    for p in K.mhp:
        if K.par[p]['prop_name']:
            mn[C.name_key(K.par[p]['prop_name'])].add(p)
    agn, agb = collections.defaultdict(set), collections.defaultdict(set)
    for rid in W.ag_rec['MHU Use Only - MH landlord']:
        fl = b.rec_by_id[rid]['fields']
        agn[C.name_key(fl['business'])].add(fl['id'])
        if fl['business_id']:
            agb[C.name_key(fl['business'])].add(fl['business_id'])
    K.mn, K.agn, K.mh_rec = mn, agn, {}
    for nm in sorted((set(mn) & set(agn)) - {''}):
        f = {'county_fips': FIPS, 'name_text': nm, 'rule': RULE_NAME, 'parcel_numbers': sorted(mn[nm]), 'ag_complaint_ids': sorted(agn[nm], key=int),
             'ag_business_ids': sorted(agb[nm]), 'complaints': len(agn[nm])}
        K.mh_rec[nm] = b.record('county_mhp_ag_name_match', "made in this bundle from the King County parcel file and the Attorney General's complaint file",
                                f'shared_name_mobile_home_park:{FIPS}:{nm}', 'exact_name_text', nm, f, 'kcpar', extra=lab('ag'))
    for s_, what in (('county_buyer_name_group', 'one record per kept buyer name that is the latest recorded buyer of 2 or more roster parcels; the name on two deeds is one spelling, not a shown company'),
                     ('county_tax_mail_group', 'one record per group of 2 or more roster parcels whose tax accounts share a mailing address; the address is not in the record, and a shared mailing address can be a tax agent, a lender or a manager'),
                     ('county_hud_address_match', 'one record per street text + ZIP shared by a HUD Section 8 property in the county and an apartment complex'),
                     ('county_lihtc_address_match', 'one record per street text + ZIP shared by a tax-credit project and an apartment complex'),
                     ('county_seattle_registration_address_match', 'one record per street text + ZIP shared by a Seattle rental registration and an apartment complex'),
                     ('county_seattle_code_address_match', 'one record per street text + ZIP shared by a Seattle LandLord/Tenant code record and an apartment complex'),
                     ('county_mhp_ag_name_match', "one record per mobile home park property name equal to an Attorney General manufactured-home landlord business name; a park's name is not a company")):
        b.columns_kept[s_] = f'made in this bundle, admin only; label shared_detail_not_identity (shared text is never identity): {what}'
    return []   # the county streams carry their own column notes above


# ── law, and the county's own definitions ─────────────────────────────────────────────────────────────────────────────
PASSAGES = {
    'RCW 84.36.560': ('RCW 84.36.560(1)', "The real and personal property owned or used by a nonprofit entity in providing rental housing for qualifying households or used to provide "
                                           "space for the placement of a mobile home for a qualifying household within a mobile home park is exempt from taxation if:"),
    'RCW 35.82.210': ('RCW 35.82.210(1)', "The property of an authority is declared to be public property used for essential public and governmental purposes and such property and an "
                                           "authority shall be exempt from all taxes and special assessments of the city, the county, the state or any political subdivision thereof"),
    'RCW 82.45.010': ('RCW 82.45.010(2)(a)', "The term \"sale\" also includes the transfer or acquisition within any 36 month period of a controlling interest in any entity with an "
                                              "interest in real property located in this state for a valuable consideration."),
    'RCW 82.45.060': ('RCW 82.45.060(1)', "There is imposed an excise tax upon each sale of real property."),
    'RCW 82.45.150': ('RCW 82.45.150', "The rules must prescribe and furnish a real estate excise tax affidavit form verified by both the seller and the buyer, or agents of each"),
    'WAC 458-61A-211': ('WAC 458-61A-211(1)', "A transfer of real property is exempt from the real estate excise tax if it consists of a mere change in identity or form of ownership of an entity."),
    'RCW 84.40.020': ('RCW 84.40.020', "Such listing and all supporting documents and records shall be open to public inspection during the regular office hours of the assessor's office"),
    'RCW 42.56.070': ("RCW 42.56.070(8) as served on 2026-12-21 (the county's download page cites subsection (9) for this rule)",
                      "This chapter shall not be construed as giving authority to any agency")}


def law(C, LQ, GQ, R_):
    b = C.b
    C.st.kc.GQ = GQ   # report 01's county section quotes the county's own definitions
    for cite, key, _f, dt in LAWS:
        loc, text = PASSAGES[cite]
        on = ('WAC' if dt == 'state_rule_html' else 'RCW') + ' as served by app.leg.wa.gov, read 2026-12-21'
        LQ[cite] = b.law_row(cite, key, loc, text, markup_text(b.doc_paths[key]), on, R_)
    RD = "the quoted words appear in the file's bytes read as Latin-1, with every character outside printable ASCII made a space and spaces collapsed"
    for gk, dk, loc, text in (
            ('kc_sale_id', 'kcdsale', 'record description, Real Property Sales', 'The unique identifier is Excise Tax Number + Major + Minor.'),
            ('kc_sale_rows', 'kcdsale', 'record description, Real Property Sales', 'The number of records per sale depends upon the number of properties involved in the sale.'),
            ('kc_acct_n', 'kcdacct', 'record description, Real Property Account', 'There is usually one account per Major/Minor; however there may be up to three.'),
            ('kc_acct_stat', 'kcdacct', 'record description, Real Property Account, TaxStat', 'T = Taxable; X = Exempt; O = Operating'),
            ('kc_ex', 'kcdacct', 'record description, Real Property Account, TaxValReason', 'EX = exempt'),
            ('kc_np', 'kcdacct', 'record description, Real Property Account, TaxValReason', 'NP = non profit exemption'),
            ('kc_mx', 'kcdacct', 'record description, Real Property Account, TaxValReason', 'MX = more than one reason applies'),
            ('kc_apt', 'kcdapt', 'record description, Apartment Complex', 'This file contains one record for each apartment complex.')):
        GQ[gk] = b.quote(dk, loc, text, 'county_record_description', _doc_text(b.doc_paths[dk]), RD)
    GQ['kc_terms'] = b.quote('kcpage', 'Disclaimer', 'I understand that Washington State law, RCW 42.56.070(9), prohibits the use of lists of individuals for "commercial purposes."',
                             'county_download_terms', markup_text(b.doc_paths['kcpage']), R_)


# ── totals T31 to T42 ─────────────────────────────────────────────────────────────────────────────────────────────────
def totals(C, total):
    b, K = C.b, C.st.kc
    apt, par, mhp, roster, units, ap, acc, srows, by_ex = K.apt, K.par, K.mhp, K.roster, K.units, K.ap, K.acc, K.srows, K.by_ex
    PAR = f'parcels (county {FIPS} + parcel number)'
    total('T31', f"{COUNTY} apartment complexes on the assessor's apartment complex file: complexes; units; under 5 units and 5 or more; complexes whose address is "
                 "blank, has a ZIP, or has no ZIP; complexes with no name; names withheld (under 5 units)" + NW('', ": none from the sixth version, T50"), len(apt), PAR,
          "one row per complex and per parcel (the count of rows and of distinct parcel numbers is the same); units = the file's number of units; every complex is "
          "on the parcel file; present use and district come from the parcel file", ['kcapt', 'kcpar'], rows=K.apt_rows,
          split={'units': sum(units.values()), 'complexes_under_5_units': sum(1 for u in units.values() if u < 5),
                 'complexes_5_or_more_units': sum(1 for u in units.values() if u >= 5), 'address_blank': sum(1 for a in ap.values() if not a[0]),
                 'address_with_zip': sum(1 for a in ap.values() if a[1]), 'address_without_zip': sum(1 for a in ap.values() if a[0] and not a[1]),
                 'complex_name_blank': sum(1 for a in apt.values() if not a['name']),
                 'complex_name_withheld_under_5_units': sum(1 for a in apt.values() if a['units'] < 5 and a['name'] and not NAMES_ON)},
          detail={'by_present_use': srt(collections.Counter(par[p]['use'] for p in apt)), 'by_district': srt(collections.Counter(K.dist(p) for p in apt))})
    total('T32', f"{COUNTY} parcels whose present use is Mobile Home Park: parcels; with a property name; also on the apartment complex file", len(mhp), PAR,
          "parcel file rows whose present use is lookup 102 code 38 (Mobile Home Park); a park can lie on more than one parcel, so parcels are not parks", ['kcpar', 'kclook'],
          split={'with_property_name': sum(1 for p in mhp if par[p]['prop_name']), 'also_on_apartment_file': len(mhp & set(apt))},
          detail={'by_district': srt(collections.Counter(K.dist(p) for p in mhp)), 'by_property_type': srt(collections.Counter(par[p]['prop_type'] or '(blank)' for p in mhp)),
                  'parcel_file_rows': K.par_rows})
    arows = [(p, a) for p, v in acc.items() for a in v]
    val = lambda a, w: a[w + '_land_value'] + a[w + '_improvements_value']

    def block(apartments):
        rs = [a for p, a in arows if (p in apt) == apartments]
        rb = collections.defaultdict(collections.Counter)
        for a in rs:
            rb[a['tax_status_words']][a['taxable_value_reason'] or '(blank)'] += 1
        return {'rows': len(rs), 'by_status': srt(collections.Counter(a['tax_status_words'] for a in rs)), 'reason_by_status': {k: srt(v) for k, v in sorted(rb.items())},
                'appraised_value_sum': sum(val(a, 'appraised') for a in rs), 'taxable_value_sum': sum(val(a, 'taxable') for a in rs),
                'exempt_rows_appraised_value_sum': sum(val(a, 'appraised') for a in rs if a['tax_status'] == 'X')}
    nbrs = collections.Counter(a['account_number'] for _, a in arows)
    dups = {k for k, c in nbrs.items() if c > 1}
    years = sorted({a['bill_year'] for _, a in arows})
    if len(years) != 1 or not years[0].isdigit():
        raise BuildError('the roster account rows carry more than one bill year; T33 states one')
    total('T33', f"Tax account rows of the roster parcels (bill year {years[0]}): rows; distinct account numbers; account numbers on two rows; parcels with an "
                 "account, without one, and with more than one; by tax status and taxable value reason, for complexes and for parks", len(arows), 'tax account rows',
          "rows of the account file whose parcel is on the roster; T = Taxable, X = Exempt as the county defines them; values are the county's appraised and "
          "taxable values for the most recently certified roll; no tax amount is computed (levy rates are not read)", ['kcacct'],
          split={'distinct_account_numbers': len(nbrs), 'account_numbers_on_more_than_one_row': len(dups), 'parcels_with_account': len(acc),
                 'parcels_without_account': len(roster - set(acc)), 'parcels_with_more_than_one_account': sum(1 for v in acc.values() if len(v) > 1),
                 'bill_year': int(years[0])},
          detail={'apartment_complexes': block(True), 'mobile_home_parks': block(False), 'parcels_without_account_ids': sorted(roster - set(acc)),
                  'parcels_of_account_numbers_on_two_rows': sorted({p for p, a in arows if a['account_number'] in dups}), 'account_file_rows': K.acct_rows})
    sold = {s['p'] for s in srows}
    total('T34', "Sale records of the roster parcels: rows; distinct sales; parcels with a sale record and without; rows and sales with a price above 0; sales "
                 "covering more than one roster parcel; sales that also cover parcels outside the roster", len(srows), 'sale records (excise tax number + parcel)',
          "rows of the sale file whose parcel is on the roster; a sale = one excise tax number; a sale's price and date repeat on each of its rows, so a price is "
          "counted once per sale and no price total is taken over rows; a sale that also covers parcels outside the roster carries one price for all of them", ['kcsale'],
          split={'distinct_sales': len(by_ex), 'parcels_with_a_sale_record': len(sold), 'parcels_without_a_sale_record': len(roster - sold),
                 'rows_price_above_0': sum(1 for s in srows if s['price'] > 0), 'sales_price_above_0': sum(1 for v in by_ex.values() if v[0]['price'] > 0),
                 'sales_with_more_than_one_roster_parcel': sum(1 for v in by_ex.values() if len(v) > 1),
                 'sales_that_also_include_parcels_outside_the_roster': sum(1 for e, v in by_ex.items() if K.whole[e] > len(v))},
          dates=[min(s['date'] for s in srows), max(s['date'] for s in srows)],
          detail={'rows_by_kind': {'apartment_complex': sum(1 for s in srows if s['p'] in apt), 'mobile_home_park': sum(1 for s in srows if s['p'] in mhp)},
                  'by_instrument': srt(collections.Counter(s['instr'] for s in srows)), 'by_reason': srt(collections.Counter(s['reason'] for s in srows)),
                  'sale_file_rows': K.sale_file_rows, 'sale_file_distinct_excise_numbers': K.sale_file_sales})
    fr, fs = collections.Counter(), collections.defaultdict(set)
    for s in srows:
        for c in set(s['flags']):
            fr[c] += 1
            fs[c].add(s['e'])
    total('T35', "The assessor's sale warnings on those rows: rows with at least one warning; sales with one; rows with none; rows and sales by warning code",
          sum(1 for s in srows if s['flags']), 'sale records (excise tax number + parcel)',
          "the sale warning field is a list of codes read against lookup type 7; a warning is the assessor's own mark on a sale, made for valuing property, and is "
          "printed in the lookup's words", ['kcsale', 'kclook'],
          split={'sales_with_a_warning': len({s['e'] for s in srows if s['flags']}), 'rows_without_a_warning': sum(1 for s in srows if not s['flags'])},
          detail={'by_code': {c: {'words': K.words('7', c), 'rows': fr[c], 'sales': len(fs[c])} for c in sorted(fr, key=int)}})

    def side(k, nn, bl, c50):
        return {'rows_with_a_kept_organization': sum(1 for s in srows if s[k]), 'rows_with_no_party_kept': sum(1 for s in srows if not s[k] and not s[bl]),
                'rows_blank': sum(1 for s in srows if s[bl]), 'parties_kept': sum(len(s[k]) for s in srows), 'parties_not_kept': sum(s[nn] for s in srows),
                'rows_mixing_kept_and_not_kept_parties': sum(1 for s in srows if s[k] and s[nn]),
                'distinct_kept_names': len({C.name_key(x) for s in srows for x in s[k]}), 'names_at_the_50_character_cut': sum(1 for s in srows if s[c50])}
    bu, se = side('kb', 'nb', 'bb', 'b50'), side('ks', 'ns', 'sb', 's50')
    total('T36', "Buyer and seller parties on those rows: distinct organization names kept, buyers / sellers; rows with a kept organization, with no party kept, "
                 "and blank; parties kept and not kept; rows mixing kept and not-kept parties; names at the file's 50-character cut",
          [bu['distinct_kept_names'], se['distinct_kept_names']], 'organization names (exact-name rule)',
          "the deed-party organization rule; distinct names by the exact-name rule; a party the rule refuses is counted in parties_not_kept and "
          + NW("appears nowhere", "is in no organization field; where the deed rule reaches it, it is named in its own record (T43)"), ['kcsale'],
          split={'buyer_rows_with_a_kept_organization': bu['rows_with_a_kept_organization'], 'buyer_rows_with_no_party_kept': bu['rows_with_no_party_kept'],
                 'buyer_rows_blank': bu['rows_blank'], 'seller_rows_with_a_kept_organization': se['rows_with_a_kept_organization'],
                 'seller_rows_with_no_party_kept': se['rows_with_no_party_kept'], 'seller_rows_blank': se['rows_blank']},
          detail={'buyer': bu, 'seller': se})
    lat = K.latest
    total('T37', "Roster parcels with a latest deed record: parcels; complexes and parks; sale rows set aside; parcels whose only records are set aside; parcels "
                 "with no deed record; latest recorded buyer is a kept organization, no party kept, or blank; price above 0; marked corporate affiliates", len(lat), PAR,
          RULES['latest_deed_record'], ['kcsale'],
          split={'apartment_complexes': len(set(lat) & set(apt)), 'mobile_home_parks': len(set(lat) & mhp), 'rows_set_aside': K.rows_set_aside,
                 'parcels_whose_only_records_are_set_aside': len(sold - set(lat)), 'parcels_without_a_deed_record': len(roster - set(lat)),
                 'buyer_has_a_kept_organization': sum(1 for s in lat.values() if s['kb']), 'buyer_no_party_kept': sum(1 for s in lat.values() if not s['kb'] and not s['bb']),
                 'buyer_blank': sum(1 for s in lat.values() if s['bb']), 'with_price_above_0': sum(1 for s in lat.values() if s['price'] > 0),
                 'flagged_corporate_affiliates': sum(1 for s in lat.values() if AFFILIATES in s['flags'])},
          detail={'by_decade': srt(collections.Counter(s['date'][:3] + '0s' for s in lat.values()))})
    total('T38', "Kept buyer names that are the latest recorded buyer of 2 or more roster parcels (shared detail, not identity): names; parcels; names on one "
                 "parcel only; groups by size", len(K.bg), 'organization names (exact-name rule)',
          "kept buyer parties on the latest deed record, grouped by the exact-name rule; one name on two deeds is not shown to be one company", ['kcsale'],
          split={'parcels': len({p for v in K.bg.values() for p in v}), 'names_on_one_parcel_only': K.names_on_one_parcel,
                 'by_group_size': dict(collections.Counter(band(len(v)) for v in K.bg.values()))}, label=C.NAMEONLY)
    gm = [ps for _, ps in K.mail_groups]
    nn = lambda ps: len({x for p in ps for x in K.lat_names.get(p, [])})
    total('T39', "Groups of 2 or more roster parcels whose tax accounts share a mailing address (shared detail, not identity): groups; parcels; addresses with "
                 "one roster parcel; groups by size; groups whose parcels' latest recorded buyers are 2 or more, and 5 or more, different organization names",
          len(gm), 'address groups (named by lowest parcel number)', RULES['tax_mail_group'] + '; a shared mailing address can be a tax agent, a lender or a manager '
          'and is never proof of a shared owner', ['kcacct'],
          split={'parcels': len({p for ps in gm for p in ps}), 'addresses_with_one_roster_parcel': K.mail_addresses_with_one_parcel,
                 'account_rows_with_blank_address_line': K.blank_mail, 'by_group_size': dict(collections.Counter(band(len(ps)) for ps in gm)),
                 'groups_sharing_their_lowest_parcel_with_another': K.mail_groups_sharing_lowest,
                 'parcels_in_more_than_one_group': sum(1 for c in collections.Counter(p for ps in gm for p in ps).values() if c > 1),
                 'groups_with_the_same_parcels_as_another': len(gm) - len({tuple(ps) for ps in gm}),
                 'groups_whose_parcels_have_2_or_more_latest_buyer_names': sum(1 for ps in gm if nn(ps) >= 2),
                 'groups_whose_parcels_have_5_or_more_latest_buyer_names': sum(1 for ps in gm if nn(ps) >= 5)}, label=C.NAMEONLY)
    ka, kh = K.ka, K.kh
    hm, lm = sorted(K.hud_rec), sorted(K.li_rec)
    hp = sorted({x for k in hm for x in kh[k]}, key=int)
    total('T40', f"Street text + ZIP shared by a {COUNTY} apartment complex and a HUD Section 8 property in {COUNTY} (shared detail, not identity): addresses; "
                 "of the HUD address keys in the county; HUD properties and parcels matched; the same for tax-credit projects", len(hm), 'addresses (street text + ZIP)',
          RULES['address_zip'] + "; HUD side: address_line1_text + zip_code of properties whose county_name_text is King; tax credits: proj_add + proj_zip of "
          "Washington projects; an address that does not match is not shown to be unassisted", ['kcapt', 'mfprops', 'lihtc'], of=len(kh),
          split={'hud_king_county_properties': len(K.king), 'hud_properties_matched': len(hp), 'parcels_matched_hud': len({q for k in hm for q in ka[k]}),
                 'tax_credit': {'wa_projects': len(C.li_rows), 'address_keys': len(K.kl), 'addresses_matched': len(lm),
                                'projects_matched': len({x for k in lm for x in K.kl[k]}), 'parcels_matched': len({q for k in lm for q in ka[k]})},
                 'county_side': {'complexes_with_street_and_zip': sum(len(v) for v in ka.values()), 'address_keys': len(ka),
                                 'keys_with_more_than_one_parcel': sum(1 for v in ka.values() if len(v) > 1)}},
          detail={'parcels_by_hud_property': {x: sorted({q for k in hm if x in kh[k] for q in ka[k]}) for x in hp}}, label=C.NAMEONLY)
    cm, rm = sorted(K.cd_rec), sorted(K.rr_rec)
    crecs = {x for k in cm for x in K.kc[k]}
    sea = {p for p in apt if par[p]['district'] == 'SEATTLE'}
    K.code_by_year = srt(collections.Counter(K.lt_year[x] for x in crecs))
    total('T41', f"Street text + ZIP shared by a {COUNTY} apartment complex and a Seattle LandLord/Tenant code record (shared detail, not identity): addresses; "
                 "code records and parcels matched; the same for Seattle rental registrations; complexes in the Seattle district", len(cm), 'addresses (street text + ZIP)',
          "the same street text + ZIP rule; Seattle side: originaladdress1 + originalzip; code records are counted by recordnum; an address that does not match is "
          "not shown to be without a code record", ['kcapt', 'code', 'rrio'], of=len(K.kc),
          split={'code_records_matched': len(crecs), 'parcels_matched_code': len({q for k in cm for q in ka[k]}),
                 'registrations': {'address_keys': len(K.kr), 'addresses_matched': len(rm), 'registrations_matched': len({x for k in rm for x in K.kr[k]}),
                                   'parcels_matched': len({q for k in rm for q in ka[k]})},
                 'seattle_district_complexes': len(sea), 'seattle_district_complexes_with_street_and_zip': sum(1 for p in sea if ap[p][0] and ap[p][1])},
          detail={'code_records_by_year_opened': K.code_by_year}, label=C.NAMEONLY)
    nm = sorted(K.mh_rec)
    total('T42', "Mobile home park property names equal to an Attorney General manufactured-home landlord business name (shared detail, not identity): names; of "
                 "the park names and the AG business names compared; parcels; complaints", len(nm), 'names (exact-name rule)',
          "the parcel file's property name of Mobile Home Park parcels and the business field of AG complaints in the manufactured-home landlord category, equal by "
          "the exact-name rule; a park name is not a company, so a match says only that the two texts are spelled alike", ['kcpar', 'ag'],
          split={'park_names': len(K.mn), 'ag_business_names': len(K.agn), 'parcels': len({p for x in nm for p in K.mn[x]}),
                 'complaints': len({c for x in nm for c in K.agn[x]})}, label=C.NAMEONLY)


# ── findings f14 to f22 ───────────────────────────────────────────────────────────────────────────────────────────────
def sale_row(K, e):
    """One table row for a sale: the price once, the roster parcels on it, and the kept organization parties over its rows, as recorded."""
    v = K.by_ex[e]
    return {'excise_tax_number': e, 'document_date': v[0]['date'], 'sale_price': v[0]['price'], 'roster_parcels': sorted(s['p'] for s in v),
            'parcels_on_the_sale_in_the_whole_file': K.whole[e], 'buyer_organizations_as_recorded': sorted({x for s in v for x in s['kb']}),
            'seller_organizations_as_recorded': sorted({x for s in v for x in s['ks']}), 'buyer_parties_not_carried': max(s['nb'] for s in v),
            'seller_parties_not_carried': max(s['ns'] for s in v)}


def findings(C, F, LQ, GQ):
    b, K = C.b, C.st.kc
    apt, par, acc, srows, by_ex, units = K.apt, K.par, K.acc, K.srows, K.by_ex, K.units
    fin = lambda *a, **k: b.finding(*a[:3], ['documented_anomaly'], *a[3:], **k)
    PAR = f'parcels (county {FIPS} + parcel number)'
    SALES = 'sales (excise tax number)'
    # f14: complexes with at least one exempt account
    exp = sorted(p for p, v in acc.items() if p in apt and any(a['tax_status'] == 'X' for a in v))
    exall = [p for p in exp if all(a['tax_status'] == 'X' for a in acc[p])]
    exrows = sum(1 for p in exp for a in acc[p] if a['tax_status'] == 'X')
    reason = srt(collections.Counter('+'.join(sorted({a['taxable_value_reason'] or '(blank)' for a in acc[p] if a['tax_status'] == 'X'})) for p in exp))
    RW = {'EX': 'EX (exempt)', 'NP': 'NP (non profit exemption)', 'MX': 'MX (more than one reason applies)'}
    dt = {d: {'complexes': sum(1 for p in exp if K.dist(p) == d), 'units': sum(units[p] for p in exp if K.dist(p) == d),
              'exempt_account_rows': sum(1 for p in exp if K.dist(p) == d for a in acc[p] if a['tax_status'] == 'X')} for d in sorted({K.dist(p) for p in exp})}
    yr = acc[exp[0]][0]['bill_year']
    F['f14'] = fin(
        P_ + 'king_county_apartment_complexes_with_exempt_tax_account', '1', 'found', ['law', 'record'],
        f"{n_(len(exp))} {COUNTY} apartment complexes, with {n_(sum(units[p] for p in exp))} units, have at least one tax account the county lists as exempt for bill "
        f"year {yr}: every account is exempt at {n_(len(exall))} of them and some accounts at {n_(len(exp) - len(exall))}, {n_(exrows)} exempt account rows in all. "
        "The county's reason on the exempt rows is " + andj([f"{RW.get(k, k)} at {n_(v)} complexes" for k, v in reason.items()]) + ". An exemption is provided by law, "
        "for example for nonprofit rental housing (RCW 84.36.560) and for housing authorities (RCW 35.82.210), and is not a finding against any owner.",
        [LQ['RCW 84.36.560'], LQ['RCW 35.82.210']], [r for p in exp for r in [K.cx_rec[p]] + [rid for rid, a in zip(K.acct_rec[p], acc[p]) if a['tax_status'] == 'X']],
        len(exp), PAR,
        ["Which law each exemption rests on is not in the file: the reason on most exempt rows is EX (exempt), and no code stands for the RCW 84.14 multifamily exemption",
         "Whether an exemption's conditions are met",
         "Who the taxpayer is: the county's bulk account file carries no taxpayer name",
         "No tax amount is computed: levy rates are not read, and the appraised value on exempt rows is the county's value, not an amount of tax"],
        extra={'units': sum(units[p] for p in exp), 'exempt_account_rows': exrows, 'every_account_exempt': len(exall), 'some_accounts_exempt': len(exp) - len(exall),
               'by_reason_on_exempt_rows': reason, 'by_present_use': srt(collections.Counter(par[p]['use'] for p in exp)), 'district_table': dt,
               'guidance_quote_ids': [GQ['kc_acct_stat'], GQ['kc_ex'], GQ['kc_np'], GQ['kc_mx']]})

    def marked(pick):
        rs = [s for s in srows if pick(s)]
        sales = sorted({s['e'] for s in rs}, key=int)
        return rs, sales, {'rows': len(rs), 'parcels': len({s['p'] for s in rs}), 'sales_price_above_0': len({s['e'] for s in rs if s['price'] > 0}),
                           'dates': [min(s['date'] for s in rs), max(s['date'] for s in rs)],
                           'by_year': srt(collections.Counter(by_ex[e][0]['date'][:4] for e in sales)),
                           'sales_with_a_kept_organization_buyer': len({s['e'] for s in rs if s['kb']})}
    recs = lambda rs: [K.sale_rec[(s['e'], s['p'])] for s in rs]
    PEOPLE = NW('People among the buyers and sellers are counted, never named',
                'Buyers and sellers the organization rule does not read as organizations are not in these sale records: those the deed rule reaches are named in their own '
                'records (T43), the others are counted')
    rs, sales, x = marked(lambda s: AFFILIATES in s['flags'])
    F['f15'] = fin(
        P_ + 'king_county_sales_marked_corporate_affiliates', '1', 'found', ['law', 'record'],
        f"The assessor marks {n_(len(sales))} sales of {COUNTY} rental housing parcels as between corporate affiliates (sale warning 11): {n_(x['rows'])} sale records on "
        f"{n_(x['parcels'])} parcels, dated {x['dates'][0]} to {x['dates'][1]}. {n_(x['sales_price_above_0'])} of the sales carry a price above 0. The mark is the "
        "assessor's, made for valuing property. A transfer that is a mere change in identity or form of ownership of an entity is exempt from the excise tax "
        "(WAC 458-61A-211).",
        [LQ['WAC 458-61A-211'], LQ['RCW 82.45.010']], recs(rs), len(sales), SALES,
        ["Who controls either company: common control is not shown by the mark or by any field of the file",
         "A transfer of a controlling interest in a company leaves no deed and is not on this file (RCW 82.45.010)", PEOPLE],
        extra=x)
    rs, sales, x = marked(lambda s: BULK in s['flags'])
    K.bulk = [sale_row(K, e) for e in sales]
    outside = sum(1 for e in sales if K.whole[e] > len(by_ex[e]))
    F['f16'] = fin(
        P_ + 'king_county_bulk_portfolio_sales', '1', 'found', ['record'],
        f"The assessor marks {n_(len(sales))} sales of {COUNTY} rental housing parcels as bulk portfolio sales (sale warning 59): {n_(x['rows'])} sale records on "
        f"{n_(x['parcels'])} parcels, dated {x['dates'][0]} to {x['dates'][1]}. {n_(x['sales_price_above_0'])} of the sales carry a price above 0, and each sale's price "
        f"is counted once. {n_(outside)} of the sales also cover parcels outside this roster, so their price is for every parcel on the sale.",
        [], recs(rs), len(sales), SALES,
        ["A sale's price can cover parcels outside the roster: the file gives one price per sale, not per parcel",
         "The mark is the assessor's, made for valuing property; who arranged a sale and why is not in the file", PEOPLE],
        extra={**x, 'sales_that_also_include_parcels_outside_the_roster': outside, 'sales': K.bulk,
               'guidance_quote_ids': [GQ['kc_sale_id'], GQ['kc_sale_rows']]})
    dis = lambda s: bool(set(s['flags']) & set(DISTRESS)) or s['reason_code'] == FORECLOSURE_REASON
    rs, sales, x = marked(dis)
    bm = {**{v: len({s['e'] for s in srows if c in s['flags']}) for c, v in DISTRESS.items()},
          'sale_reason_foreclosure': len({s['e'] for s in srows if s['reason_code'] == FORECLOSURE_REASON})}
    F['f17'] = fin(
        P_ + 'king_county_distress_sales', '1', 'found', ['record'],
        f"{n_(len(sales))} sales of {COUNTY} rental housing parcels carry one of the assessor's distress marks or a foreclosure sale reason: {n_(x['rows'])} sale records "
        f"on {n_(x['parcels'])} parcels, dated {x['dates'][0]} to {x['dates'][1]}. By mark: bankruptcy (receiver or trustee) {n_(bm['bankruptcy_receiver_or_trustee'])}, "
        f"sheriff or tax sale {n_(bm['sheriff_or_tax_sale'])}, forced sale {n_(bm['forced_sale'])}, short sale {n_(bm['short_sale'])}; sale reason Foreclosure "
        f"{n_(bm['sale_reason_foreclosure'])}. A sale can carry more than one mark.",
        [], recs(rs), len(sales), SALES,
        [NW("Who lost the property is not carried: sellers who are people are counted, never named",
            "Who lost the property is not in these sale records: a seller the organization rule does not read as an organization is named only under the deed "
            "rule, in its own record (T43)"),
         "A mark says nothing about why a sale happened or whether anyone had to leave",
         "Foreclosure filings that did not end in a recorded sale are not on this file"],
        extra={**x, 'by_mark': bm})
    adm = {'label': C.NAMEONLY}
    bgp = len({p for v in K.bg.values() for p in v})
    F['f18'] = fin(
        P_ + 'king_county_buyer_names_on_two_or_more_parcels', '1', 'candidate', ['record'],
        f"{n_(len(K.bg))} organization names are each the latest recorded buyer of 2 or more {COUNTY} rental housing parcels, {n_(bgp)} parcels in all. This is one "
        "spelling on two or more deeds, not a shown company: the county file carries no business registry ID.",
        [], list(K.bg_rec.values()), len(K.bg), 'organization names (exact-name rule)',
        ["Whether two deeds with one name are one company: no business registry ID is on the county file",
         NW("Buyers who are people, trusts or estates are counted, never carried, so holdings in a person's own name are not in these groups",
            "Buyers the organization rule does not read as organizations are not in these groups: their names on two or more parcels are a finding of their own "
            "(admin, name only)"),
         "Whether the latest recorded buyer still holds the parcel: the bulk account file carries no taxpayer name"],
        extra={**adm, 'parcels': bgp})
    gm = [ps for _, ps in K.mail_groups]
    mgp = collections.Counter(p for ps in gm for p in ps)
    two = sum(1 for ps in gm if len({x for p in ps for x in K.lat_names.get(p, [])}) >= 2)
    F['f19'] = fin(
        P_ + 'king_county_tax_bills_sent_to_one_address', '1', 'candidate', ['record'],
        f"{n_(len(gm))} groups of 2 or more {COUNTY} rental housing parcels have tax accounts whose bills go to one mailing address: {n_(len(mgp))} different parcels, "
        f"{n_(sum(1 for c in mgp.values() if c > 1))} of them in more than one group. In {n_(two)} of the groups the parcels' latest recorded buyers are 2 or more "
        "different organization names. A shared mailing address can be a tax agent, a lender or a manager; it is not proof of a shared owner. The address itself is in "
        "no file of this bundle.",
        [], list(K.mg_rec.values()), len(gm), 'address groups (named by lowest parcel number)',
        ["A shared mailing address can be a tax agent, a lender or a manager, so a group is not shown to have one owner",
         "Who the taxpayer is: the bulk account file carries no taxpayer name",
         "The address itself: it is read only to group and is never kept"],
        extra={**adm, 'parcels': len(mgp)})
    hm = sorted(K.hud_rec)
    hprops, hpar = {x for k in hm for x in K.kh[k]}, {q for k in hm for q in K.ka[k]}
    F['f20'] = fin(
        P_ + 'king_county_parcels_at_hud_property_addresses', '1', 'candidate', ['record'],
        f"{n_(len(hm))} of the {n_(len(K.kh))} street-and-ZIP addresses of HUD Section 8 properties in {COUNTY} are also the address of a {COUNTY} apartment complex: "
        f"{n_(len(hprops))} HUD properties and {n_(len(hpar))} parcels. This is shared address text, not identity: HUD's file carries no parcel number and the county's "
        "carries no HUD property ID. A complex whose address does not match is not shown to be unassisted.",
        [], list(K.hud_rec.values()), len(hm), 'addresses (street text + ZIP)',
        ["Whether the parcel and the HUD property are one building: a street address can hold more than one",
         "A complex whose address does not match is not shown to be unassisted: addresses written differently, or without a ZIP, do not match",
         "Who holds the parcel now: the latest recorded buyer is not shown to be the current owner"],
        extra={**adm, 'of': len(K.kh), 'hud_properties': len(hprops), 'parcels': len(hpar)})
    cm = sorted(K.cd_rec)
    crecs, cpar = {x for k in cm for x in K.kc[k]}, {q for k in cm for q in K.ka[k]}
    F['f21'] = fin(
        P_ + 'seattle_landlord_tenant_records_at_king_county_complex_addresses', '1', 'candidate', ['record'],
        f"{n_(len(cm))} street-and-ZIP addresses are shared by a {COUNTY} apartment complex and at least one Seattle code record of a LandLord/Tenant type: "
        f"{n_(len(crecs))} code records and {n_(len(cpar))} parcels. This is shared address text, not identity: Seattle publishes no parcel number with these records. "
        "A complex whose address does not match is not shown to be without a code record.",
        [], list(K.cd_rec.values()), len(cm), 'addresses (street text + ZIP)',
        ["Whether a code record concerns the complex itself or another building at that address text",
         "What each record found: complaint descriptions are left out because they can name people",
         "A complex whose address does not match is not shown to be without a code record"],
        extra={**adm, 'code_records': len(crecs), 'parcels': len(cpar), 'by_year_opened': K.code_by_year})
    nm = sorted(K.mh_rec)
    mpar, mcom = {p for x in nm for p in K.mn[x]}, {c for x in nm for c in K.agn[x]}
    F['f22'] = fin(
        P_ + 'king_county_park_names_equal_ag_mh_landlord_business_names', '1', 'candidate', ['record'],
        f"{n_(len(nm))} mobile home park property names on {COUNTY}'s parcel file are spelled like a business named in an Attorney General manufactured-home landlord "
        f"complaint: {n_(len(mpar))} parcels and {n_(len(mcom))} complaints. A park's name is not a company, so this says only that the two texts are spelled alike.",
        [], list(K.mh_rec.values()), len(nm), 'names (exact-name rule)',
        ["Whether the business in a complaint runs the park of that name",
         "A park whose name is spelled differently in the two files does not match and is not shown to be without complaints"],
        extra={**adm, 'parcels': len(mpar), 'complaints': len(mcom)})
    K.F = F


# ── gaps ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
GAP_PARCELS = "Parcels, tax accounts and sales of the other 38 Washington counties: not held (Pierce refuses scripted reads; Snohomish, Spokane and Clark not pulled)"
GAP_REET = ("No statewide real estate excise tax sale file (deeded sales affidavits go to county treasurers); King County's sale file is held, the other 38 "
            "counties' are not")
SYN_GAPS = ['kc_taxpayer', 'kc_exlaw', 'kc_control', 'kc_people']
GAP_BEFORE = ("Deed parties on records dated before a complex existed are counted, not named: the record does not show them on title while the parcel was "
              "rental housing")


def gaps(C, gap, F):
    """The county layer's own gaps (the restated parcels and excise-tax gaps are written by the state profile with the texts above)."""
    gap('kc_taxpayer', 'source_limit', "The current taxpayer of a parcel: King County's bulk account file carries no taxpayer name, so the latest recorded buyer is "
        "not shown to be the current owner", 'who holds a parcel today', ['T37', F['f14'], F['f18']],
        "the county's taxpayer records by request, or the recorder's deed images")
    gap('kc_exlaw', 'source_limit', "Which law an exemption rests on: the account file's reason is EX (exempt) on most exempt rows and has no code for the "
        "RCW 84.14 multifamily exemption", 'which exemption a complex holds, and whether it is the multifamily exemption of RCW 84.14.020', [F['f14']],
        "the Department of Revenue's exemption records and each city's multifamily exemption reports")
    gap('kc_control', 'source_limit', "Transfers of a controlling interest in a company that holds land (RCW 82.45.010): they leave no deed and are not on the "
        "county sale file", 'a building can change hands by the sale of the company that holds it', [F['f15']],
        "the Department of Revenue's controlling-interest transfer filings")
    gap('kc_nozip', 'source_limit', "Complex addresses the county writes without a ZIP, or leaves blank, cannot be matched to any other file by address",
        'the address checks of T40 and T41 reach only complexes with a street and a ZIP', ['T40', 'T41'], "the county's address points by parcel (not pulled)")
    gap('kc_noid', 'no_official_id', "No official ID ties a county parcel to a HUD property, a tax-credit project, a Seattle record or an Attorney General "
        "complaint: those ties are address or name text only", 'joining the HUD overlay and city records to land by an official ID', [F['f20'], F['f21'], F['f22']],
        "an agency's own records by parcel number, where an office holds them")
    if NAMES_ON:   # key v0.7 restates this gap: people on deeds are named under the deed rule; what stays counted is the set on records before the complex existed
        gap('kc_people', 'privacy_limit', GAP_BEFORE,
            'who held the land before it became rental housing; the record does not put those parties on the system side', ['T43', 'T36'],
            "the county sale file itself, which names every party; one word from Alexander names these too")
    else:
        gap('kc_people', 'privacy_limit', "Buyers and sellers who are people, trusts or estates are counted, never carried, so holdings in a person's own name are "
            "not shown", 'rental housing held in an individual\'s own name, and the people behind a company', ['T36', F['f18']],
            "the county sale file itself, which names every party (individuals' names are not carried here)")


# ── reports ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def r01_areas(C, G, DI):
    return ([f"- Spine, land and owners: HUD owner participant IDs, and {COUNTY}'s parcels, tax accounts and sale records by county + parcel number (T31 to T37). The "
             f"other 38 counties' parcels and sales, and the business registry, are not in this source. [G:{S(G['parcels'])}] [G:{S(G['sos'])}]"],
            f"- Area A, market-rate owners and sales: {COUNTY}'s apartment complexes and mobile home park parcels are held (T31 to T42); the other 38 counties are "
            f"not in this source. [G:{S(G['parcels'])}] [G:{S(G['reet'])}]")


def r01_not_in_source(C, G):
    return (f"- County parcels, deeds and sales: {COUNTY}'s are held (T31 to T42); the other 38 counties' are not in this source, and their counts are unknown "
            f"here, not 0. [G:{S(G['parcels'])}]")


def r01_more(C, G, tot):
    b, K, DI, RI = C.b, C.st.kc, C.DI, C.RI
    F = K.F
    FI = lambda k: f"[F:{S(F[k])}]"
    GI = lambda k: f"[G:{S(G[k])}]"
    q = {x['quote_id']: x for x in b.quotes}
    QT = lambda qid: f"\"{q[qid]['quote_text']}\" [Q:{S(qid)}]"
    f14, f15, f17 = (next(f for f in b.findings if f['finding_id'] == F[k]) for k in ('f14', 'f15', 'f17'))
    LQ = {x['cite']: x['quote_id'] for x in b.law}
    out = ['', f'## {COUNTY} land and owners (county FIPS {FIPS})', '',
           f"_{COUNTY} Department of Assessments files as downloaded on 2026-12-21 (the county's server date is 2026-12-19). A parcel is always written as county "
           f"{FIPS} + parcel number. The totals are T31 to T42 above._", '',
           f"- The roster is every parcel on the county's apartment complex file plus every parcel whose present use is Mobile Home Park. {QT(K.GQ['kc_apt'])} {DI('kcapt')} {DI('kcpar')}",
           f"- How the county identifies a sale record: {QT(K.GQ['kc_sale_id'])}",
           f"- Why a sale's price is counted once per sale, never summed over rows: {QT(K.GQ['kc_sale_rows'])}",
           f"- Tax accounts per parcel: {QT(K.GQ['kc_acct_n'])}",
           f"- Tax status as the county defines it: {QT(K.GQ['kc_acct_stat'])}",
           f"- The county's reasons on an exempt row: {QT(K.GQ['kc_ex'])} {QT(K.GQ['kc_np'])} {QT(K.GQ['kc_mx'])}",
           f"- The county's download terms: {QT(K.GQ['kc_terms'])} The section as served carries that rule in subsection (8): \"{q[LQ['RCW 42.56.070']]['quote_text']}\" "
           f"[Q:{S(LQ['RCW 42.56.070'])}] [L:RCW 42.56.070]",
           NW(f"- For that reason, and by Alexander's rule that people subjected to the system are counts only, a buyer or seller is carried only when the deed-party "
              f"organization rule accepts it; every other party is counted, never named. {DI('kcsale')} {GI('kc_people')}",
              f"- This use is not commercial. By Alexander's rule of 2026-12-21, a buyer or seller the county's own record puts on title of rental housing is named "
              f"as recorded: an organization in the sale record, any other party in its own record under the deed rule (the section People the records "
              f"name). A party on a record dated before the complex existed is counted, not named. {DI('kcsale')} {GI('kc_people')}"),
           f"- The assessor's records are public: \"{q[LQ['RCW 84.40.020']]['quote_text']}\" [Q:{S(LQ['RCW 84.40.020'])}] [L:RCW 84.40.020]",
           f"- The excise tax and its affidavit: \"{q[LQ['RCW 82.45.060']]['quote_text']}\" [Q:{S(LQ['RCW 82.45.060'])}] [L:RCW 82.45.060] "
           f"\"{q[LQ['RCW 82.45.150']]['quote_text']}\" [Q:{S(LQ['RCW 82.45.150'])}] [L:RCW 82.45.150]",
           '', f"### Complexes with a tax account listed as exempt, by city district in name order ({FI('f14')})", '',
           f"| City district as the county lists it ({DI('kcpar')}) | Complexes with an exempt account | Their units | Exempt account rows ({DI('kcacct')}) | Finding |", '|---|---|---|---|---|']
    for d, v in f14['district_table'].items():
        out.append(f"| {cellsafe(d)} | {n_(v['complexes'])} | {n_(v['units'])} | {n_(v['exempt_account_rows'])} | {FI('f14')} |")
    out += ['', "- By the assessor's present-use class, printed as the county writes it (the class names are the assessor's own labels, not HUD's): "
            + '; '.join(f"{k} {n_(v)}" for k, v in f14['by_present_use'].items()) + f". {FI('f14')}",
            f"- Sales the assessor marks as between corporate affiliates, by year of the document date: " + '; '.join(f"{k} {n_(v)}" for k, v in f15['by_year'].items()) + f". {FI('f15')}",
            f"- Sales with a distress mark or a foreclosure reason, by year of the document date: " + '; '.join(f"{k} {n_(v)}" for k, v in f17['by_year'].items()) + f". {FI('f17')}",
            '', f"### Sales the assessor marks as bulk portfolio sales, in excise tax number order ({FI('f16')})", '',
            f"| Excise tax number | Document date | Price, once per sale | Roster parcels (county {FIPS}) | Parcels on the sale in the whole file | Buyer organizations as recorded | "
            f"Seller organizations as recorded | " + NW("Parties not carried, buyer / seller", "Parties the rule does not read as organizations, buyer / seller") + f" | Records ({DI('kcsale')}) |", '|---|---|---|---|---|---|---|---|---|']
    for r in K.bulk:
        out.append(f"| {r['excise_tax_number']} | {r['document_date']} | ${r['sale_price']:,} | {', '.join(r['roster_parcels'])} | {r['parcels_on_the_sale_in_the_whole_file']} | "
                   f"{cellsafe('; '.join(r['buyer_organizations_as_recorded']) or NW('no party carried', 'no organization'))} | "
                   f"{cellsafe('; '.join(r['seller_organizations_as_recorded']) or NW('no party carried', 'no organization'))} | "
                   f"{r['buyer_parties_not_carried']} / {r['seller_parties_not_carried']} | " + ' '.join(RI(K.sale_rec[(r['excise_tax_number'], p)]) for p in r['roster_parcels']) + ' |')
    out += ['', f'### What the {COUNTY} files do not show', '',
            f"- Who holds a parcel today: the latest recorded buyer is the party on the latest deed record, and the current owner is not shown. {GI('kc_taxpayer')}",
            f"- Which law an exemption rests on, and whether its conditions are met. {GI('kc_exlaw')}",
            f"- A building that changed hands by the sale of the company holding it. {GI('kc_control')}",
            f"- Complexes whose address has no ZIP or is blank take no part in the address checks. {GI('kc_nozip')}",
            f"- Any tie to a HUD property, a tax-credit project, a Seattle record or an Attorney General complaint by an official ID. Those ties are address or name "
            f"text, labeled {C.NAMEONLY} and kept to the admin edition. {GI('kc_noid')}"]
    return out


def r04_shared_summary(C, DI):
    K = C.st.kc
    t = {x['id']: x for x in C.b.totals}
    return [f"- {n_(t['T38']['value'])} organization names are each the latest recorded buyer of 2 or more {COUNTY} roster parcels (T38). Rule: {RULES['buyer_name_group']}. {DI('kcsale')}",
            f"- {n_(t['T39']['value'])} groups of 2 or more {COUNTY} roster parcels have tax accounts with one mailing address (T39); the address is in no file of this bundle. {DI('kcacct')}",
            f"- {n_(t['T40']['value'])} of {n_(t['T40']['of'])} street-and-ZIP addresses of HUD Section 8 properties in {COUNTY} are also a complex address, and "
            f"{n_(t['T40']['split']['tax_credit']['addresses_matched'])} tax-credit project addresses are (T40). Rule: {RULES['address_zip']}. {DI('kcapt')} {DI('mfprops')} {DI('lihtc')}",
            f"- {n_(t['T41']['value'])} complex addresses are also the address of a Seattle LandLord/Tenant code record, and "
            f"{n_(t['T41']['split']['registrations']['addresses_matched'])} of a Seattle rental registration (T41). {DI('kcapt')} {DI('code')} {DI('rrio')}",
            f"- {n_(t['T42']['value'])} mobile home park property names are spelled like an Attorney General manufactured-home landlord business name (T42). {DI('kcpar')} {DI('ag')}"]


def r04_shared_rows(C, RI):
    b, K = C.b, C.st.kc
    out = []
    for k in sorted(K.hud_rec):
        f = b.rec_by_id[K.hud_rec[k]]['fields']
        lb = f['latest_recorded_buyer_organizations_by_parcel']
        out.append(f"- Address \"{k[0]}, {k[1]}\": HUD properties {', '.join(f['hud_property_ids'])}; {COUNTY} parcels "
                   + '; '.join(f"{FIPS}:{p}" + (f" (latest recorded buyer {' + '.join(lb[p])})" if p in lb else ' (no latest recorded buyer organization carried)') for p in f['parcel_numbers'])
                   + f". Label: {C.NAMEONLY}. {RI(K.hud_rec[k])}")
    for nm in sorted(K.mh_rec):
        f = b.rec_by_id[K.mh_rec[nm]]['fields']
        out.append(f"- Name \"{nm}\": {COUNTY} parcels {', '.join(FIPS + ':' + p for p in f['parcel_numbers'])}; Attorney General business IDs "
                   f"{', '.join(f['ag_business_ids']) or 'not given'}; {n_(f['complaints'])} {C.plural(f['complaints'], 'complaint', 'complaints')}. Label: {C.NAMEONLY}. {RI(K.mh_rec[nm])}")
    return out


def synopsis(C, TV, DI, FI, GI):
    """The county's pieces of report 00: public in both editions, so they rest on no admin-only item, state no number of T38 to T42 and name no deed party."""
    K = C.st.kc
    t31, t32, t34 = TV['T31'], TV['T32'], TV['T34']
    fx = {k: next(f for f in C.b.findings if f['finding_id'] == K.F[k]) for k in ('f14', 'f15', 'f16', 'f17')}
    return {
        'scope': [f"{COUNTY}'s apartment complexes and mobile home park parcels with their tax accounts and sale records"],
        'method': [f"- {COUNTY}'s land records are set side by side only on the county's own IDs: the parcel number, always written with the county's code {FIPS}, and "
                   f"the excise tax number of each sale. The county's files carry no HUD property ID, so a county parcel is tied to a HUD property only by address, as "
                   f"shared detail shown in the admin edition. {DI('kcapt')} {GI('kc_noid')}"],
        'glance': [f"- {n_(t31['value'])} {COUNTY} apartment complexes with {n_(t31['split']['units'])} units, and {n_(t32['value'])} parcels whose use is a mobile "
                   f"home park, are on the county assessor's files. {DI('kcapt')} {DI('kcpar')}"],
        'section': (f'{COUNTY} land and owners', [
            f"- The county assessor's files list {n_(t31['value'])} apartment complexes with {n_(t31['split']['units'])} units, and {n_(t32['value'])} parcels whose use "
            f"is a mobile home park. Each parcel is written with the county's code and its parcel number, because a parcel number is unique only inside its county. "
            f"{DI('kcapt')} {DI('kcpar')}",
            f"- {n_(fx['f14']['count'])} of the complexes, with {n_(fx['f14']['units'])} units, have at least one tax account the county lists as exempt. An exemption is "
            f"provided by law, for example for nonprofit rental housing and for housing authorities, and is not a finding against any owner. The file does not say "
            f"which law each exemption rests on. {FI('f14')} {GI('kc_exlaw')}",
            f"- The county's sale file holds {n_(t34['value'])} sale records for these parcels: {n_(t34['split']['distinct_sales'])} sales, dated {t34['dates'][0]} to "
            f"{t34['dates'][1]}. A sale that covers several parcels repeats its price on each record, so each sale's price is counted once. {DI('kcsale')}",
            f"- The assessor marks {n_(fx['f15']['count'])} of the sales as between corporate affiliates and {n_(fx['f16']['count'])} as bulk portfolio sales, and "
            f"{n_(fx['f17']['count'])} carry a bankruptcy, forced, sheriff, short-sale or foreclosure mark. The marks are the assessor's, made for valuing property. "
            f"{FI('f15')} {FI('f16')} {FI('f17')}",
            NW(f"- Organizations named as buyer or seller are carried as the county recorded them. People, trusts and estates among the parties are counted and never "
               f"named. {DI('kcsale')} {GI('kc_people')}",
               f"- Organizations named as buyer or seller are carried as the county recorded them. The other parties (people, trusts, estates, and organizations the rule does not "
               f"recognize) are named where the county's record puts them on title of rental housing; the section People the records name says how. {DI('kcsale')} {GI('kc_people')}"),
            f"- The latest recorded buyer of a parcel is not called its owner: the county's bulk tax file carries no taxpayer name. {GI('kc_taxpayer')}",
            f"- A match that rests on an address or a name alone, such as a county parcel at the address of a HUD property, is kept to the admin edition. No official "
            f"ID ties a county parcel to a HUD property. {GI('kc_noid')}",
            f"- Only {COUNTY} is held. The parcels, tax accounts and sales of the other 38 counties are not in this bundle; their counts are unknown here, not zero. "
            f"{GI('parcels')}"]),
        'gaps': SYN_GAPS}


def cv_cells_more(C, pid, cv_cell):
    """One admin cell per HUD property: King County parcels at the same street text and ZIP. A property with none carries a blank reason, never 0."""
    b, K = C.b, C.st.kc
    rids = K.p_hud.get(pid, [])
    blank = ('no King County apartment complex at the same street text and ZIP' if pid in K.king_keyed else
             'its HUD address has no street text or no 5-digit ZIP to compare' if pid in K.king_ids else
             "not a King County property: only King County's parcels are held")
    return [cv_cell('shared detail (address, not identity)', 'King County parcels at the same street text and ZIP (county FIPS + parcel number)',
                    sorted({f'{FIPS}:{q}' for r in rids for q in b.rec_by_id[r]['fields']['parcel_numbers']}), rids, blank, admin=True)]


def manifest_more(C):
    me = os.path.abspath(__file__)
    return {'county_layer': {'county': f'{COUNTY}, Washington', 'county_fips': FIPS,
                             'module': {'file': os.path.basename(me), 'sha256': hashlib.sha256(open(me, 'rb').read()).hexdigest()},
                             'ids': {'parcel': f'county_parcel:{FIPS}:<10-digit parcel number> (Major zero-filled to 6 + Minor zero-filled to 4); a parcel number is '
                                               "unique only inside its county, so it is never written without the county's FIPS code",
                                     'sale': f"county_sale:{FIPS}:<excise tax number>; the county's own identifier of a sale row is Excise Tax Number + Major + Minor",
                                     'no_official_id_to': 'HUD property IDs, tax-credit project IDs, Seattle registration or code record numbers, Attorney General '
                                                          'business IDs: none of these files carries a parcel number, and the county files carry none of theirs'},
                             'rules': NW(RULES, {**RULES, 'deed_party_organization_rule': RULES['deed_party_organization_rule'].replace(
                                 'Parties it refuses are counted, never kept.', 'Parties it refuses are counted and are in no organization field; the names layer '
                                 'names those the deed rule reaches (names_layer.rules.deed_naming_clauses).')}),
                             'decided': "Alexander, 2026-12-20 00:15 UTC: the spine of the housing lane is land and owners, county + parcel number + address. "
                                        "Choices made to follow his rules, each his to reverse: " + NW("deed parties kept only when the organization rule accepts them; the "
                                        "attention line never read; the mailing address read only to group; complex names only for 5 or more units; the assessor's "
                                        "rating fields not carried; the latest recorded buyer never called the owner; distress sales as summary counts only.",
                                        "the mailing address read only to group; the assessor's rating fields not carried; the latest recorded buyer never called the "
                                        "owner; distress sales as summary counts only. Reversed by his word of 2026-12-21 (names_layer in this manifest): deed parties "
                                        "the organization rule does not read as organizations, the attention line, and complex names under 5 units are now carried."),
                             'not_read': 'Commercial Building.zip, Condo Complex and Units.zip and Unit Breakdown.zip are on the same download page and are not read '
                                         'by this layer; single-family, condominium-unit and single mobile-home parcels are not on the roster.',
                             'other_counties': 'The other 38 Washington counties are a named gap, never 0.'}}


# ══ 0.8.0: the county's part of the names layer (key v0.7; housing_names.py holds the federal part) ══════════════════════════════════════════════════════
# Alexander, 2026-12-21 09:13 UTC: "We're not hiding the people's names who are already called out in the government documentation." Until 0.7.0 this
# module kept deed parties only when the organization rule accepted them and never read the attention line. With the layer on, a party the
# organization rule does not read as an organization, which the county's own record puts on title of rental housing, is named in its own record, and the attention line is carried as the county publishes it.
# No name is written in this file: names come from the county's files into the sealed records.
NAMES_RULES = {
    'deed_party_kind': ("organization: the deed-party organization rule (county_layer.rules), unchanged. Otherwise trust: a token TRUST, TRUSTEE, TRUSTEES, TTEE or "
                        "TTEES. Otherwise estate: a token ESTATE. Otherwise person_or_unrecognized_organization: the rule reads words, so an organization whose name "
                        "has none of its words is in this kind with the people. Tokens are the party text upper-cased with every character other than A-Z, 0-9 "
                        "and & made a space."),
    'deed_naming_clauses': ("A buyer or seller the organization rule does not read as an organization, on a sale record of a roster parcel, is named when the county's own record puts "
                            "it on title while the parcel was rental housing. Read in this order, first that holds: (a) the parcel is a mobile home park parcel (the "
                            "parcel file gives a park no year built); (b) the document date's year is the complex's year built or later; (c) the sale's principal "
                            "use code is 4, APT(4+ UNITS) in the county lookup; (d) the party is in the buyer field of the last deed record dated before the year "
                            "built (latest by document date, then excise tax number, among the parcel's rows not set aside by the latest-deed-record rule). "
                            "Otherwise the entry is counted, not named: the record is dated before the complex existed and does not show the party on title while "
                            "the parcel was rental housing. Every complex on the county file has a year built; a build that meets one without it stops."),
    'deed_party_position': "the position of a party in its field counts every party between '+' signs, organizations included, from 1",
    'attention_line': ("the AttnLine field of a roster parcel's tax account row, with runs of spaces made one space; a blank line makes no record. It is the "
                       "attention line on the tax account, never called the owner or the taxpayer. No mailing address field is carried."),
    'buyer_person_name_group': ("named buyer parties the organization rule does not read as organizations, on the latest deed record, grouped by the exact-name rule; a "
                                "group is a name on 2 or more roster parcels. The same name on two deeds is shared text, never a shown person or a shown organization: "
                                "the county file carries no ID for a party."),
}
KIND_OTHER = 'person_or_unrecognized_organization'   # housing_names.KIND_OTHER; kind() there returns it
KINDS = (KIND_OTHER, 'trust', 'estate')
NAMES_STREAMS = ['county_deed_party_named', 'county_tax_account_attention_line', 'county_buyer_person_name_group']
NAMES_NOPROP = {P_ + 'king_county_people_named_as_latest_buyer_of_two_or_more_parcels': 'King County deed records (no HUD property ID)'}
_REL = lambda what: f"{COUNTY} Department of Assessments data download, {what} (server date 2026-12-19, read 2026-12-21)"


def _new(b, stream, release, ent, idsys, name, fields, doc, extra=None):
    """A record that must be new: two rows alike in every kept field stop the build, never pass as one."""
    n0 = len(b.records)
    rid = b.record(stream, release, ent, idsys, name, fields, doc, extra=extra)
    if len(b.records) == n0:
        raise BuildError(f'two {stream} rows are alike in every kept field: {ent}')
    return rid


def names_records(C):
    """Deed parties the deed rule names, attention lines, and the admin groups of named people on latest deed records. Called after load() and shared_detail()."""
    import housing_names as HN
    b, K = C.b, C.st.kc
    apt, units = K.apt, K.units
    if K.words('2', APT_USE) != 'APT(4+ UNITS)':
        raise BuildError('principal-use code 4 is not APT(4+ UNITS) in the county lookup: clause (c) of the deed rule needs a stated reading')
    if set(apt) & K.mhp:
        raise BuildError('a parcel is both an apartment complex and a mobile home park parcel: the deed rule needs a stated reading for it')
    yb = {}
    for p, a in apt.items():
        y = int(a['year_built'] or 0)
        if not y:
            raise BuildError(f'a complex has no year built: the deed rule needs a stated reading for it (county {FIPS} parcel {p})')
        yb[p] = y
    last_before = {}
    for s in K.srows:
        p = s['p']
        if p in apt and int(s['date'][:4]) < yb[p] and not K.aside(s):
            k = (s['date'], int(s['e']))
            if p not in last_before or k > last_before[p][0]:
                last_before[p] = (k, s['e'])
    LB = {(p, e) for p, (_, e) in last_before.items()}

    def clause(s, side):
        p = s['p']
        if p not in apt:
            return CLAUSES[0]
        if int(s['date'][:4]) >= yb[p]:
            return CLAUSES[1]
        if s['puse_code'] == APT_USE:
            return CLAUSES[2]
        if side == 'buyer' and (p, s['e']) in LB:
            return CLAUSES[3]
        return None   # counted, not named

    N = K.nm = types.SimpleNamespace(ent=collections.Counter(), keys=set(), rows_named=set(), row_state=collections.Counter(), by_decade=collections.Counter(),
                                     residential=0, deed_rec={}, attn_rec=[], last_before=len(LB), clause=clause)
    REL = _REL('Real Property Sales.zip')
    for s in sorted(K.srows, key=lambda s: (int(s['e']), s['p'])):
        shown_all = True
        for side, field, letter, n_not_org in (('buyer', 'all_b', 'B', s['nb']), ('seller', 'all_s', 'S', s['ns'])):
            seen = 0
            for i, x in enumerate(s[field], 1):
                if is_org(x):
                    continue
                seen += 1
                k = HN.kind(x, is_org)
                c = clause(s, side)
                N.ent[(side, k, c or 'counted')] += 1
                if c is None:
                    shown_all = False
                    N.residential += s['puse_code'] == RESIDENTIAL_USE
                    continue
                N.keys.add(C.name_key(x))
                N.rows_named.add((s['e'], s['p']))
                N.by_decade[s['date'][:3] + '0s'] += 1
                f = {'county_fips': FIPS, 'excise_tax_number': s['e'], 'parcel_number': s['p'], 'document_date': s['date'], 'side': side, 'position_in_field': i,
                     'party_as_recorded': x, 'kind': k, 'clause': c}
                N.deed_rec[(s['e'], s['p'], letter, i)] = _new(b, 'county_deed_party_named', REL, f"county_deed_party:{FIPS}:{s['e']}:{s['p']}:{letter}{i}",
                                                              'county_fips_excise_parcel_side_position', x, f, 'kcsale')
            if seen != n_not_org:
                raise BuildError('the parties the organization rule refuses do not add up on a sale row: excise ' + s['e'])
        N.row_state['rows_with_every_party_shown' if shown_all else 'rows_with_a_party_counted_not_named'] += 1
    b.columns_kept['county_deed_party_named'] = (
        "one record per party the organization rule does not read as an organization, named in a buyer or seller field of a roster sale row under the deed rule (names_layer.rules.deed_naming_clauses in "
        "manifest.json). Kept: county FIPS, excise tax number, parcel number, document date, side (buyer or seller), position in the field, the party as recorded "
        "(the file cuts a name field at 50 characters), kind (trust, estate, or person_or_unrecognized_organization, by the stated word rule) and the clause that names it. Nothing else about the "
        "party. A party on a record the deed rule does not reach is counted in T43 and is in no file.")
    for p, acct, yr, line in sorted(K.attn):
        f = {'county_fips': FIPS, 'parcel_number': p, 'account_number': acct, 'bill_year': yr, 'attention_line_as_published': line}
        N.attn_rec.append(_new(b, 'county_tax_account_attention_line', _REL('Real Property Account.zip'), K.PE(p), 'county_fips_parcel_number', '', f, 'kcacct'))
    b.columns_kept['county_tax_account_attention_line'] = (
        "one record per roster row of the account file whose attention line is not blank. Kept: county FIPS, parcel number, account number, bill year and the "
        "attention line as the county publishes it (runs of spaces made one space). Left out: every mailing address field. The line is never called the owner or "
        "the taxpayer: the county's bulk account file carries no taxpayer name.")
    # named parties the organization rule does not read as organizations, on the latest deed record: the same name on 2 or more parcels (admin, shared detail)
    grp, asrec, recs = collections.defaultdict(set), collections.defaultdict(set), collections.defaultdict(list)
    for p, s in K.latest.items():
        for i, x in enumerate(s['all_b'], 1):
            if not is_org(x) and clause(s, 'buyer') is not None:
                nk = C.name_key(x)
                grp[nk].add(p); asrec[nk].add(x); recs[nk].append(N.deed_rec[(s['e'], p, 'B', i)])
    N.one_parcel = sum(1 for v in grp.values() if len(v) < 2)
    N.pg = {nm: sorted(v) for nm, v in grp.items() if len(v) >= 2}
    N.pg_rec = {}
    for nm in sorted(N.pg):
        ps = N.pg[nm]
        cx = [p for p in ps if p in apt]
        f = {'county_fips': FIPS, 'name_text': nm, 'names_as_recorded': sorted(asrec[nm]),
             'rule': RULE_NAME + '; ' + NAMES_RULES['buyer_person_name_group'], 'parcel_numbers': ps, 'parcels': len(ps), 'complex_parcels': len(cx),
             'complex_units': sum(units[p] for p in cx), 'mobile_home_park_parcels': len(ps) - len(cx), 'deed_party_record_ids': sorted(recs[nm])}
        N.pg_rec[nm] = b.record('county_buyer_person_name_group', 'made in this bundle from the King County sale file (latest deed records, deed rule)',
                                f'shared_name_deed_buyer_person:{FIPS}:{nm}', 'exact_name_text', nm, f, 'kcsale', extra={'label': C.NAMEONLY})
    if N.pg_rec:
        b.columns_kept['county_buyer_person_name_group'] = (
            "admin, made in this bundle: one record per name, not read as an organization, that the deed rule names as buyer on the latest deed record of 2 or more "
            "roster parcels. Kept: the name by the exact-name rule and as recorded, its parcels (county FIPS + parcel number), their units, and the IDs of the "
            "deed party records it groups. Label shared_detail_not_identity: the same name on two deeds is not shown to be one person or one organization.")
    return N


def names_totals_deeds(C, total):
    """T43 and T44."""
    K = C.st.kc
    N = K.nm
    tot = lambda pred: sum(v for k, v in N.ent.items() if pred(k))
    named = tot(lambda k: k[2] != 'counted')
    counted = tot(lambda k: k[2] == 'counted')
    t36 = next(t for t in C.b.totals if t['id'] == 'T36')['detail']
    if named != len(N.deed_rec) or named + counted != t36['buyer']['parties_not_kept'] + t36['seller']['parties_not_kept']:
        raise BuildError("T43's named and counted entries do not add to T36's parties not kept")
    if sum(N.row_state.values()) != len(K.srows):
        raise BuildError("T43's row counts do not add to the roster sale rows")
    # key v0.8: how many named seller entries sit on a sale the assessor marks as a distress sale (f17's marks). They stay named, as owners of
    # rental housing on the county's own record; the count is stated so the choice can be seen and reversed.
    dis = lambda s_: bool(set(s_['flags']) & set(DISTRESS)) or s_['reason_code'] == FORECLOSURE_REASON
    dx = {s_['e'] for s_ in K.srows if dis(s_)}
    dsel = [(k, C.b.rec_by_id[r]['fields']) for k, r in N.deed_rec.items() if k[2] == 'S' and k[0] in dx]
    dbuy = sum(1 for k in N.deed_rec if k[2] == 'B' and k[0] in dx)
    ptype = lambda p_: 'mobile_home_park_parcel' if p_ not in K.apt else ('complex_under_5_units' if K.units[p_] < 5 else 'complex_of_5_or_more_units')
    distress_named = {'value': len(dsel), 'by_kind': {x: sum(1 for _, f_ in dsel if f_['kind'] == x) for x in KINDS},
                      'sales': len({k[0] for k, _ in dsel}), 'by_parcel': srt(collections.Counter(ptype(k[1]) for k, _ in dsel)),
                      'named_buyers_on_those_marks': dbuy}
    # the shapes of the names the rule cannot read further (kind KIND_OTHER): measured, so the limit of the rule is a number and not only a sentence
    _oth = [C.b.rec_by_id[r]['fields']['party_as_recorded'] for r in N.deed_rec.values() if C.b.rec_by_id[r]['fields']['kind'] == KIND_OTHER]
    _tok = lambda x: re.sub(r'[^A-Z0-9&]', ' ', x.upper()).split()
    shapes = {'entries': len(_oth), 'one_word': sum(1 for x in _oth if len(_tok(x)) == 1), 'with_a_digit': sum(1 for x in _oth if re.search(r'\d', x)),
              'with_an_ampersand': sum(1 for x in _oth if '&' in x)}
    total('T43', f"Parties the organization rule does not read as organizations (people, trusts, estates, and organizations it does not recognize), named as buyer "
                 f"or seller on {COUNTY} sale records of roster parcels, under the deed rule: party entries named; by "
                 "clause; by kind; buyers and sellers; distinct names; entries counted and not named; sale rows with a named party; rows with every party shown and "
                 "rows with a party counted", named, 'party entries (a name in a buyer or seller field of one sale row)',
          NAMES_RULES['deed_party_kind'] + ' ' + NAMES_RULES['deed_naming_clauses'], ['kcsale', 'kcapt', 'kcpar', 'kclook'],
          split={'by_clause': {c: tot(lambda k, c=c: k[2] == c) for c in CLAUSES},
                 'by_kind': {x: tot(lambda k, x=x: k[1] == x and k[2] != 'counted') for x in KINDS},
                 'shapes_of_' + KIND_OTHER: shapes,
                 'buyers': tot(lambda k: k[0] == 'buyer' and k[2] != 'counted'), 'sellers': tot(lambda k: k[0] == 'seller' and k[2] != 'counted'),
                 'distinct_names': len(N.keys), 'counted_not_named': counted,
                 'counted_not_named_by_kind': {x: tot(lambda k, x=x: k[1] == x and k[2] == 'counted') for x in KINDS},
                 'counted_not_named_on_sales_whose_principal_use_reads_residential': N.residential,
                 'non_organization_entries': named + counted, 'sale_rows_with_a_named_party': len(N.rows_named),
                 'rows_with_every_party_shown': N.row_state['rows_with_every_party_shown'],
                 'rows_with_a_party_counted_not_named': N.row_state['rows_with_a_party_counted_not_named'],
                 'by_decade_of_document_date': srt(N.by_decade),
                 'named_sellers_on_distress_marked_sales': distress_named})
    lines = {C.name_key(x[3]) for x in K.attn}
    total('T44', "Attention lines carried from the tax accounts of roster parcels: rows with a line; parcels; distinct lines; rows blank", len(K.attn),
          'tax account rows', NAMES_RULES['attention_line'], ['kcacct'],
          split={'parcels': len({x[0] for x in K.attn}), 'distinct_lines': len(lines), 'rows_blank': K.roster_acct_rows - len(K.attn),
                 'roster_account_rows': K.roster_acct_rows})
    if len(N.attn_rec) != len(K.attn) or K.roster_acct_rows != next(t for t in C.b.totals if t['id'] == 'T33')['value']:
        raise BuildError("T44's rows do not equal the attention line records, or its roster rows do not equal T33")


def names_totals_groups(C, total):
    """T49."""
    N = C.st.kc.nm
    total('T49', "Names not read as organizations that are the latest recorded buyer of 2 or more roster parcels (shared detail, not identity): names; parcels; "
                 "names on one parcel only; groups by size", len(N.pg), 'names (exact-name rule)', NAMES_RULES['buyer_person_name_group'], ['kcsale'],
          split={'parcels': len({p for v in N.pg.values() for p in v}), 'names_on_one_parcel_only': N.one_parcel,
                 'by_group_size': dict(collections.Counter(band(len(v)) for v in N.pg.values()))}, label=C.NAMEONLY, visibility='admin')


def names_findings(C, F, LQ, GQ):
    """f23: named parties the organization rule does not read as organizations, on the latest deed record of 2 or more parcels (candidate, admin, name only)."""
    b, N = C.b, C.st.kc.nm
    if not N.pg:
        return
    pp = len({p for v in N.pg.values() for p in v})
    F['f23'] = b.finding(
        P_ + 'king_county_people_named_as_latest_buyer_of_two_or_more_parcels', '1', 'candidate', ['documented_anomaly'], ['record'],
        f"{n_(len(N.pg))} names the organization rule does not read as organizations are each on the latest deed record, as buyer, of 2 or more {COUNTY} rental "
        f"housing parcels, {n_(pp)} parcels in all. This is one spelling on two or more deeds: the county file carries no ID for a party, so the same name is "
        "not shown to be one person or one organization.",
        [], list(N.pg_rec.values()), len(N.pg), 'names (exact-name rule)',
        ["Whether two deeds with one name are one person: no person ID is on the county file, and common names repeat",
         "Whether a name is a person, a trust, an estate or an organization the rule does not recognize: the rule reads the name's words only",
         "Whether the latest recorded buyer still holds the parcel: the bulk account file carries no taxpayer name",
         "Buyers on records dated before the complex existed are not in these groups: they are counted, not named"],
        extra={'label': C.NAMEONLY, 'parcels': pp})


def _shape_line(d, doc, gap_):
    """One line, the same in report 01 and the synopsis: what the deed rule cannot tell, with the measured shapes of those names."""
    sh, k = d['split']['shapes_of_' + KIND_OTHER], d['split']['by_kind'][KIND_OTHER]
    return (f"- The deed rule reads the words of a name and cannot tell a person from an organization whose name has none of its words. {n_(k)} named entries are "
            f"of the kind {KIND_OTHER}; of those, {n_(sh['one_word'])} are one word, {n_(sh['with_a_digit'])} hold a digit and {n_(sh['with_an_ampersand'])} hold an "
            f"ampersand, and an entry can be in more than one of the three (T43). {doc} {gap_}")


def names_r01_lines(C, G):
    """Report 01's county lines under 'People the records name'."""
    K, DI = C.st.kc, C.DI
    t = {x['id']: x for x in C.b.totals}
    d, a = t['T43'], t['T44']
    bc = d['split']['by_clause']
    return [f"- {COUNTY} deed records: {n_(d['value'])} entries of parties the organization rule does not read as organizations are named as buyer or seller on sale records of rental housing "
            f"parcels, under the deed rule: {n_(bc[CLAUSES[0]])} on mobile home park parcels, {n_(bc[CLAUSES[1]])} on sales dated in or after the year the complex "
            f"was built, {n_(bc[CLAUSES[2]])} on earlier sales whose principal use the county writes as apartments, and {n_(bc[CLAUSES[3]])} as buyer on the last "
            f"deed record before the year built (T43). {n_(d['split']['counted_not_named'])} entries on records dated before the complex existed are counted, not "
            f"named: the record does not show them on title while the parcel was rental housing. {DI('kcsale')} [G:{S(G['kc_people'])}]",
            _shape_line(d, DI('kcsale'), f"[G:{S(G['kindread'])}]"),
            f"- {n_(a['value'])} tax account rows of {n_(a['split']['parcels'])} {COUNTY} roster parcels carry an attention line, as the county publishes it "
            f"(T44). It is the attention line on the tax account and is not shown to be the parcel's owner; no mailing address is carried. {DI('kcacct')} "
            f"[G:{S(G['kc_taxpayer'])}]"]


def names_r01_tables(C, G):
    """Summary counts only: the rows are sealed records, never a printed row per entry."""
    K, DI = C.st.kc, C.DI
    t = {x['id']: x for x in C.b.totals}
    d, a = t['T43'], t['T44']
    sp = d['split']
    CW = {CLAUSES[0]: 'the parcel is a mobile home park parcel', CLAUSES[1]: 'the sale is dated in or after the year the complex was built',
          CLAUSES[2]: "the sale's principal use is APT(4+ UNITS)", CLAUSES[3]: 'buyer on the last deed record before the year built'}
    out = [f"### Parties not read as organizations, named on {COUNTY} deed records: summary counts (the entries are sealed records, not printed)", '',
           f"| Group | Party entries | Source ({DI('kcsale')}) |", '|---|---|---|']
    ds, da = DI('kcsale'), DI('kcacct')
    out += [f"| Named under clause ({c[0]}): {CW[c]} | {n_(sp['by_clause'][c])} | {ds} |" for c in CLAUSES]
    out += [f"| Named, kind {k} | {n_(v)} | {ds} |" for k, v in sp['by_kind'].items()]
    sh = sp['shapes_of_' + KIND_OTHER]
    out += [f"| Kind {KIND_OTHER}: the name is one word | {n_(sh['one_word'])} | {ds} |", f"| Kind {KIND_OTHER}: the name holds a digit | {n_(sh['with_a_digit'])} | {ds} |",
            f"| Kind {KIND_OTHER}: the name holds an ampersand | {n_(sh['with_an_ampersand'])} | {ds} |"]
    out += [f"| Named as buyer | {n_(sp['buyers'])} | {ds} |", f"| Named as seller | {n_(sp['sellers'])} | {ds} |"]
    out += [f"| Named, document dated in the {k} | {n_(v)} | {ds} |" for k, v in sp['by_decade_of_document_date'].items()]
    dn = sp['named_sellers_on_distress_marked_sales']
    out += [f"| Named sellers on a sale the assessor marks as a distress sale (bankruptcy, forced, sheriff or tax, short sale, or sale reason Foreclosure) | {n_(dn['value'])} | {ds} |",
            f"| Counted, not named (record dated before the complex existed) | {n_(sp['counted_not_named'])} | {ds} |",
            f"| All entries the organization rule does not read as organizations | {n_(sp['non_organization_entries'])} | {ds} |",
            '', f"### Attention lines on {COUNTY} tax accounts: summary counts (the lines are sealed records, not printed)", '',
            f"| Group | Count | Source ({da}) |", '|---|---|---|',
            f"| Tax account rows with an attention line | {n_(a['value'])} | {da} |", f"| Parcels with one | {n_(a['split']['parcels'])} | {da} |",
            f"| Distinct lines | {n_(a['split']['distinct_lines'])} | {da} |", f"| Roster account rows with a blank line | {n_(a['split']['rows_blank'])} | {da} |"]
    return out


def names_synopsis_lines(C, TV, DI, GI):
    """The county's lines of the synopsis section 'People the records name': public in both editions, so no number of T49 or f23 and no name."""
    d, a = TV['T43'], TV['T44']
    return [f"- {COUNTY} deed records name {n_(d['value'])} entries of parties the organization rule does not read as organizations, as buyer or seller of rental housing parcels; they are carried "
            f"as the county recorded them. {n_(d['split']['counted_not_named'])} more entries are on records dated before the apartment complex existed. Those "
            f"are counted, not named, because the record does not show them on title while the parcel was rental housing. {DI('kcsale')} {GI('kc_people')}",
            _shape_line(d, DI('kcsale'), GI('kindread')),
            f"- {n_(a['value'])} tax account rows carry an attention line, as the county publishes it. An attention line is not shown to be the owner. "
            f"{DI('kcacct')} {GI('kc_taxpayer')}"]
