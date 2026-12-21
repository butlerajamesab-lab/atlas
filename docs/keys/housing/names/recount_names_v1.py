"""Independent recount for the housing names layer (v1): people a government record names on the system side.
Reads only raw files; shares no code with the builder. No name is ever written to the output: counts, and sha256 fingerprints of name sets.

Why: Alexander, 2026-12-21: system-side people a government record names are named (owners, agents, contacts, deed parties of rental
housing, excluded people, defendants the United States sued). Tenants, residents, complainants and applicants stay counts.

Usage: python3 -I recount_names_v1.py <king_county_raw_dir> <mf_props_xlsx> <seattle_rrio_csv> <sam_exclusions_zip> <fjc_443_tsv> <out_json>

Rules counted here (each becomes a key item; each rests on the record's own fields):
 DEED   A buyer or seller that is a person, a trust or an estate on a King County sale row of a roster parcel (apartment complex or mobile
        home park) is NAMED when the county's own record puts it on title while the parcel was rental housing:
          (a) the parcel is a mobile home park parcel (the parcel file gives a park no year built); or
          (b) the sale is dated in or after the year the county says the complex was built; or
          (c) the sale's own principal use is APT(4+ UNITS); or
          (d) it is a buyer on the last deed record dated before the year built (rows the county flags as an easement, lease, securing
              of debt or development rights are set aside, as in key v0.6).
        Any other such party is COUNTED, not named: the record is dated before the complex existed and does not show the party on title
        while the parcel was rental housing. Organizations are kept as in key v0.6.
 ATTN   The attention line of a roster parcel's tax account is carried as the county publishes it. It is never called the owner.
 RRIO   Seattle's registered property contact name is carried as the city publishes it.
 HUD    The individual HUD lists as or beside an owner or a management agent is carried, scoped to the HUD participant ID.
 SAM    An individual HUD excluded is carried as SAM.gov lists the row, by SAM Number, unless the row's own text marks the person as a
        tenant or assistance recipient: such a row is held back and counted.
 COURT  The first-listed defendant that is not an organization is NAMED only where the record's own fields agree that the United States
        sued under the Fair Housing Act: JURIS is 1, the first plaintiff reads United States, and the cited section is 3601 to 3631.
        In every other record such a defendant is COUNTED: a private case's individual defendant can be a tenant.

Corrected 2026-12-21, before any build (code review of atlas PR 185): the HUD participant-and-name fingerprint was taken over every
property occurrence, while the count beside it and the bundle's records are distinct pairs. It is now taken over the distinct pairs.
Only the fingerprint of a state where one pair sits on two or more properties changes; no count changes; Washington has no such pair."""
import collections, csv, hashlib, io, json, re, sys, zipfile
from python_calamine import CalamineWorkbook

KC, PROPS, RRIO, SAMZ, FJC, OUT = sys.argv[1:7]
FIPS = '53033'
h16 = lambda xs: hashlib.sha256('\n'.join(sorted(xs)).encode('utf-8')).hexdigest()[:16]
srt = lambda c: dict(sorted(c.items()))


def name_key(s):
    """The bundle's exact-name rule: upper case; initials like A.B. joined; periods and commas to spaces; spaces collapsed."""
    s = (s or '').strip().upper()
    s = re.sub(r'\b([A-Z])\.(?=[A-Z]\.)', r'\1', s)
    s = s.replace('.', ' ').replace(',', ' ')
    return ' '.join(s.split())


# ══ King County deeds ══════════════════════════════════════════════════════════════════════════════════════════════════════
def zrows(zip_name, member):
    zf = zipfile.ZipFile(f'{KC}/{zip_name}.zip')
    return csv.DictReader(io.TextIOWrapper(zf.open(member), encoding='latin-1', newline=''))


pin = lambda r: r['Major'].strip().zfill(6) + r['Minor'].strip().zfill(4)
LU = collections.defaultdict(dict)
for r in zrows('Lookup', 'EXTR_LookUp.csv'):
    LU[r['LUType'].strip()][r['LUItem'].strip()] = r['LUDescription'].strip()
if LU['102'].get('38') != 'Mobile Home Park' or LU['2'].get('4') != 'APT(4+ UNITS)':
    raise SystemExit('the county lookup no longer reads present use 38 as Mobile Home Park or principal use 4 as APT(4+ UNITS)')

# key v0.6's organization rule, restated (the recount of v0.6 holds the same lists)
FORMS = set('LLC LLP LLLP LP INC INCORPORATED CORP CORPORATION LTD LIMITED PLLC PARTNERSHIP COMPANY'.split())
BUSINESS = set('''ASSOCIATES ASSOCIATION ASSN ASSOC PROPERTIES APARTMENTS APTS INVESTMENTS INVESTORS HOLDINGS ENTERPRISES VENTURES PARTNERS
HOUSING DEVELOPMENT MANAGEMENT REALTY AUTHORITY FOUNDATION UNIVERSITY COLLEGE HOSPITAL INSTITUTE COOPERATIVE BANCORP MORTGAGE SAVINGS
FEDERAL GROUP CAPITAL FUND SERVICES'''.split())
PHRASES = ['UNITED STATES', 'CITY OF', 'STATE OF', 'COUNTY OF', 'KING COUNTY', 'PORT OF', 'TOWN OF', 'SCHOOL DISTRICT', 'BANK OF', 'NATIONAL BANK',
           'SAVINGS BANK', 'STATE BANK', 'MUTUAL BANK', 'CREDIT UNION']
TRUST_WORDS, ESTATE_WORDS = {'TRUST', 'TRUSTEE', 'TRUSTEES', 'TTEE', 'TTEES'}, {'ESTATE'}


def kind(party):
    """organization (key v0.6's rule), else trust (a token TRUST, TRUSTEE, TRUSTEES, TTEE or TTEES), else estate (a token ESTATE), else person."""
    t = re.sub(r'[^A-Z0-9&]', ' ', party.upper()).split()
    j = ' ' + ' '.join(t) + ' '
    if set(t) & (FORMS | BUSINESS) or any(f' {p} ' in j for p in PHRASES):
        return 'organization'
    if set(t) & TRUST_WORDS:
        return 'trust'
    if set(t) & ESTATE_WORDS:
        return 'estate'
    return 'person'


split = lambda field: [p.strip() for p in field.strip().split('+') if p.strip()]
apt = {}
for r in zrows('Apartment Complex', 'EXTR_AptComplex.csv'):
    apt.setdefault(pin(r), r)
mhp = {pin(r) for r in zrows('Parcel', 'EXTR_Parcel.csv') if r['PresentUse'].strip() == '38'}
roster = set(apt) | mhp
yb = {p: int((a['YrBuilt'] or '0').strip() or 0) for p, a in apt.items()}
srows = [r for r in zrows('Real Property Sales', 'EXTR_RPSale.csv') if pin(r) in roster]
ex = lambda r: r['ExciseTaxNbr'].strip()
flags = lambda r: r['SaleWarning'].split()


def dkey(r):
    m, d, y = r['DocumentDate'].strip().split('/')
    return (int(y), int(m), int(d), int(ex(r)))


SET_ASIDE_FLAGS, SET_ASIDE_REASON = {'24', '33', '37', '42', '43'}, '15'
aside = lambda r: bool(set(flags(r)) & SET_ASIDE_FLAGS) or r['SaleReason'].strip() == SET_ASIDE_REASON
last_before = {}
for r in srows:
    p = pin(r)
    if p in apt and yb[p] and dkey(r)[0] < yb[p] and not aside(r):
        if p not in last_before or dkey(r) > dkey(last_before[p]):
            last_before[p] = r
LB = {(p, ex(r)) for p, r in last_before.items()}
CLAUSES = ['a_mobile_home_park_parcel', 'b_sale_in_or_after_year_built', 'c_sale_principal_use_apartments', 'd_buyer_on_last_deed_record_before_year_built']


def clause(r, side):
    p = pin(r)
    if p not in apt:
        return CLAUSES[0]
    if not yb[p]:
        return 'complex_without_a_year_built'
    if dkey(r)[0] >= yb[p]:
        return CLAUSES[1]
    if r['PrincipalUse'].strip() == '4':
        return CLAUSES[2]
    if side == 'BuyerName' and (p, ex(r)) in LB:
        return CLAUSES[3]
    return 'counted_not_named'


ent = collections.Counter()            # (side, kind, clause) -> party entries
named, counted_only = set(), 0
row_state = collections.Counter()
named_by_side = {'BuyerName': set(), 'SellerName': set()}
for r in srows:
    shown_all = True
    for side in ('BuyerName', 'SellerName'):
        for x in split(r[side]):
            k = kind(x)
            if k == 'organization':
                ent[(side, k, 'kept_as_in_key_v0_6')] += 1
                continue
            c = clause(r, side)
            ent[(side, k, c)] += 1
            if c in CLAUSES:
                named.add(name_key(x)); named_by_side[side].add(name_key(x))
            else:
                counted_only += 1; shown_all = False
    row_state['rows_with_every_party_shown' if shown_all else 'rows_with_a_party_counted_not_named'] += 1
if any(c == 'complex_without_a_year_built' for (_, _, c) in ent):
    raise SystemExit('a complex has no year built: the rule needs a stated reading for it')
non_org = {k: v for k, v in ent.items() if k[1] != 'organization'}
tot = lambda pred: sum(v for k, v in non_org.items() if pred(k))
# latest deed record per roster parcel, as in key v0.6 (T37): is a buyer now shown?
latest = {}
for r in srows:
    if aside(r):
        continue
    p = pin(r)
    if p not in latest or dkey(r) > dkey(latest[p]):
        latest[p] = r
lat = collections.Counter()
grp = collections.defaultdict(set)
for p, r in latest.items():
    ps = split(r['BuyerName'])
    if not ps:
        lat['buyer_blank'] += 1
        continue
    shown = [x for x in ps if kind(x) == 'organization' or clause(r, 'BuyerName') in CLAUSES]
    lat['buyer_shown' if shown else 'buyer_counted_not_named'] += 1
    lat['buyer_shown_in_full' if len(shown) == len(ps) else 'buyer_not_shown_in_full'] += 1
    for x in shown:
        grp[name_key(x)].add(p)
multi = {n: v for n, v in grp.items() if len(v) >= 2}
# the same grouping over named people, trusts and estates alone (organization names are key v0.6's f18 and stay as they are)
pgrp = collections.defaultdict(set)
for p, r in latest.items():
    for x in split(r['BuyerName']):
        if kind(x) != 'organization' and clause(r, 'BuyerName') in CLAUSES:
            pgrp[name_key(x)].add(p)
pmulti = {n: v for n, v in pgrp.items() if len(v) >= 2}
band = lambda n: '2 to 4' if n <= 4 else '5 to 9' if n <= 9 else '10 to 24' if n <= 24 else '25 or more'
named_rows = {(ex(r), pin(r)) for r in srows for side in ('BuyerName', 'SellerName') for x in split(r[side])
              if kind(x) != 'organization' and clause(r, side) in CLAUSES}
by_decade = collections.Counter()
for r in srows:
    for side in ('BuyerName', 'SellerName'):
        for x in split(r[side]):
            if kind(x) != 'organization' and clause(r, side) in CLAUSES:
                by_decade[str(dkey(r)[0])[:3] + '0s'] += 1
small = [p for p, a in apt.items() if int((a['NbrUnits'] or '0').strip() or 0) < 5]
small_named = [p for p in small if ' '.join(apt[p]['ComplexDescr'].split())]
deeds = {
    'roster_sale_rows': len(srows), 'roster_sales': len({ex(r) for r in srows}),
    'party_entries': {'organization': sum(v for k, v in ent.items() if k[1] == 'organization'),
                      'person': tot(lambda k: k[1] == 'person'), 'trust': tot(lambda k: k[1] == 'trust'), 'estate': tot(lambda k: k[1] == 'estate')},
    'non_organization_entries': sum(non_org.values()),
    'named': {'value': tot(lambda k: k[2] in CLAUSES), 'by_clause': {c: tot(lambda k, c=c: k[2] == c) for c in CLAUSES},
              'by_kind': {x: tot(lambda k, x=x: k[1] == x and k[2] in CLAUSES) for x in ('person', 'trust', 'estate')},
              'buyers': tot(lambda k: k[0] == 'BuyerName' and k[2] in CLAUSES), 'sellers': tot(lambda k: k[0] == 'SellerName' and k[2] in CLAUSES),
              'distinct_name_keys': len(named), 'distinct_buyer_name_keys': len(named_by_side['BuyerName']),
              'distinct_seller_name_keys': len(named_by_side['SellerName']), 'name_keys_sha256_16': h16(named)},
    'counted_not_named': {'value': tot(lambda k: k[2] == 'counted_not_named'),
                          'by_kind': {x: tot(lambda k, x=x: k[1] == x and k[2] == 'counted_not_named') for x in ('person', 'trust', 'estate')},
                          'buyers': tot(lambda k: k[0] == 'BuyerName' and k[2] == 'counted_not_named'),
                          'sellers': tot(lambda k: k[0] == 'SellerName' and k[2] == 'counted_not_named'),
                          'of_which_the_sale_principal_use_reads_residential': sum(
                              1 for r in srows for side in ('BuyerName', 'SellerName') for x in split(r[side])
                              if kind(x) != 'organization' and clause(r, side) == 'counted_not_named' and r['PrincipalUse'].strip() == '6')},
    'rows': dict(row_state),
    'sale_rows_with_a_named_party': len(named_rows), 'named_by_decade_of_document_date': srt(by_decade),
    'named_cut_at_50_characters_rows': sum(1 for r in srows for side in ('BuyerName', 'SellerName') if len(r[side].strip()) == 50),
    'last_deed_records_before_year_built': len(LB),
    'latest_buyer_people_on_two_or_more_parcels': {'value': len(pmulti), 'parcels': len({p for v in pmulti.values() for p in v}),
                                                   'names_on_one_parcel_only': len(pgrp) - len(pmulti),
                                                   'by_group_size': dict(collections.Counter(band(len(v)) for v in pmulti.values())),
                                                   'names_sha256_16': h16(pmulti),
                                                   'group_members_sha256_16': h16(f'{n}:{",".join(sorted(v))}' for n, v in pmulti.items())},
    'complexes_under_5_units': {'value': len(small), 'with_a_name': len(small_named), 'blank': len(small) - len(small_named),
                                'parcels_with_a_name_sha256_16': h16(small_named)},
    'latest_deed_record': {'parcels': len(latest), **dict(lat), 'names_on_two_or_more_parcels': len(multi),
                           'parcels_in_those_groups': len({p for v in multi.values() for p in v}), 'group_names_sha256_16': h16(multi)},
}
if deeds['named']['value'] + deeds['counted_not_named']['value'] != deeds['non_organization_entries'] or counted_only != deeds['counted_not_named']['value']:
    raise SystemExit('deed entries do not add up')

# ══ King County tax account attention lines ═══════════════════════════════════════════════════════════════════════════════
acct_member = zipfile.ZipFile(f'{KC}/Real Property Account.zip').namelist()[0]
a_rows = a_with = 0
a_parcels, a_keys, a_lead = set(), set(), collections.Counter()
for r in zrows('Real Property Account', acct_member):
    if pin(r) not in roster:
        continue
    a_rows += 1
    t = ' '.join(r['AttnLine'].split())
    if t:
        a_with += 1
        a_parcels.add(pin(r)); a_keys.add(name_key(t))
        u = t.upper()
        a_lead['begins_care_of' if re.match(r'^(C/O|C/0|%)', u) else 'begins_attn' if re.match(r'^(ATTN|ATT:|ATTENTION)', u) else 'other'] += 1
attn = {'file_member': acct_member, 'roster_account_rows': a_rows, 'rows_with_an_attention_line': a_with, 'rows_blank': a_rows - a_with,
        'parcels_with_an_attention_line': len(a_parcels), 'distinct_line_keys': len(a_keys), 'line_keys_sha256_16': h16(a_keys), 'by_lead': dict(a_lead)}

# ══ Seattle registered property contacts ═══════════════════════════════════════════════════════════════════════════════════
rr = rr_with = 0
rr_keys, rr_status = collections.Counter(), collections.Counter()
with open(RRIO, newline='', encoding='utf-8') as fh:
    for r in csv.DictReader(fh):
        rr += 1
        t = ' '.join((r['propertycontactname'] or '').split())
        if t:
            rr_with += 1
            rr_keys[name_key(t)] += 1; rr_status[(r['statuscurrent'] or '').strip() or '(blank)'] += 1
rrio = {'registrations': rr, 'with_a_contact_name': rr_with, 'blank': rr - rr_with, 'distinct_name_keys': len(rr_keys), 'name_keys_sha256_16': h16(rr_keys),
        'names_on_two_or_more_registrations': sum(1 for v in rr_keys.values() if v >= 2),
        'registrations_under_those_names': sum(v for v in rr_keys.values() if v >= 2), 'with_a_contact_name_by_status': srt(rr_status)}

# ══ HUD: the individual listed as or beside an owner or a management agent ══════════════════════════════════════════════════
rows = CalamineWorkbook.from_path(PROPS).get_sheet_by_index(0).to_python()
hdr = [str(x).strip() for x in rows[0]]
props = [dict(zip(hdr, r)) for r in rows[1:]]
txt = lambda v: ' '.join(str(v).split()) if v is not None and str(v).strip() else ''
ident = lambda v: str(int(v)) if isinstance(v, float) and v.is_integer() else txt(v)
SIDES = {'owner': ('owner_participant_id', 'owner_individual_full_name', 'owner_individual_title_text', 'owner_organization_name'),
         'management_agent': ('mgmt_agent_participant_id', 'mgmt_agent_full_name', 'mgmt_agent_indv_title_text', 'mgmt_agent_org_name')}
hud_people = {}
for st in sorted({txt(p.get('state_code')) for p in props if re.fullmatch(r'[A-Z]{2}', txt(p.get('state_code')))}):
    sp = [p for p in props if txt(p.get('state_code')) == st]
    blk = {'properties': len(sp)}
    for side, (pid, full, title, org) in SIDES.items():
        w = [p for p in sp if txt(p.get(full))]
        blk[side] = {'properties_with_an_individual': len(w), 'of_which_beside_an_organization': sum(1 for p in w if txt(p.get(org))),
                     'of_which_individual_only': sum(1 for p in w if not txt(p.get(org))), 'with_a_title': sum(1 for p in w if txt(p.get(title))),
                     'without_a_participant_id': sum(1 for p in w if not ident(p.get(pid))),
                     'distinct_participant_and_name': len({(ident(p.get(pid)), name_key(txt(p.get(full)))) for p in w}),
                     'participant_and_name_sha256_16': h16({f'{ident(p.get(pid))}|{name_key(txt(p.get(full)))}' for p in w})}
    hud_people[st] = blk
hud_tot = {side: {k: sum(b[side][k] for b in hud_people.values()) for k in ('properties_with_an_individual', 'of_which_beside_an_organization',
                                                                             'of_which_individual_only', 'with_a_title', 'without_a_participant_id')}
           for side in SIDES}

# ══ SAM.gov: individuals HUD excluded ══════════════════════════════════════════════════════════════════════════════════════
zf = zipfile.ZipFile(SAMZ)
sam = list(csv.DictReader(io.TextIOWrapper(zf.open(zf.namelist()[0]), encoding='utf-8', errors='replace', newline='')))
hud_ind = [r for r in sam if r['Excluding Agency'] == 'HUD' and r['Classification'] == 'Individual']
MARK = re.compile(r'\b(tenants?|residents?|section\s*8|vouchers?|public housing|assisted household|program participants?|applicants?|assistance recipients?|'
                  r'recipients? of (housing )?assistance|beneficiar(y|ies))\b', re.I)
own_text = lambda r: ' '.join((r.get(c) or '') for c in ('Additional Comments', 'Cross-Reference', 'Exclusion Type', 'Exclusion Program'))
marked = [r for r in hud_ind if MARK.search(own_text(r))]
sam_by_state = {}
for st in sorted({r['State / Province'] for r in hud_ind if re.fullmatch(r'[A-Z]{2}', r['State / Province'])}):
    h = [r for r in hud_ind if r['State / Province'] == st]
    sam_by_state[st] = {'rows': len(h), 'held_back_by_the_marker_screen': sum(1 for r in h if MARK.search(own_text(r))),
                        'named': sum(1 for r in h if not MARK.search(own_text(r))), 'without_a_sam_number': sum(1 for r in h if not r['SAM Number'].strip()),
                        'with_a_cross_reference': sum(1 for r in h if r['Cross-Reference'].strip()),
                        'with_a_comment': sum(1 for r in h if r['Additional Comments'].strip()),
                        'with_a_unique_entity_id': sum(1 for r in h if r['Unique Entity ID'].strip()),
                        'sam_numbers_sha256_16': h16(r['SAM Number'].strip() for r in h if not MARK.search(own_text(r)))}
hud_other = [r for r in sam if r['Excluding Agency'] == 'HUD' and r['Classification'] != 'Individual']
notes_by_state = {}
for st in sorted({r['State / Province'] for r in hud_other if re.fullmatch(r'[A-Z]{2}', r['State / Province'])}):
    h = [r for r in hud_other if r['State / Province'] == st]
    notes_by_state[st] = {'firm_and_special_entity_rows': len(h), 'with_a_cross_reference': sum(1 for r in h if r['Cross-Reference'].strip()),
                          'with_a_comment': sum(1 for r in h if r['Additional Comments'].strip()),
                          'with_either': sum(1 for r in h if r['Cross-Reference'].strip() or r['Additional Comments'].strip()),
                          'marked_by_the_screen': sum(1 for r in h if MARK.search(own_text(r))),
                          'sam_numbers_with_either_sha256_16': h16(r['SAM Number'].strip() for r in h if r['Cross-Reference'].strip() or r['Additional Comments'].strip())}
sam_people = {'firm_and_special_entity_notes_by_state': notes_by_state, 'hud_individual_rows': len(hud_ind), 'rows_with_a_two_letter_state': sum(b['rows'] for b in sam_by_state.values()),
              'rows_without_one': len(hud_ind) - sum(b['rows'] for b in sam_by_state.values()),
              'held_back_by_the_marker_screen': len(marked), 'marker_screen': MARK.pattern,
              'marker_screen_reads': 'Additional Comments, Cross-Reference, Exclusion Type, Exclusion Program',
              'rows_with_a_blank_name': sum(1 for r in hud_ind if not (r['Name'].strip() or r['Last'].strip())),
              'distinct_sam_numbers': len({r['SAM Number'].strip() for r in hud_ind}), 'by_state': sam_by_state}

# ══ federal court: first-listed individual defendants ══════════════════════════════════════════════════════════════════════
DIST = {'00':'ME','01':'MA','02':'NH','03':'RI','04':'PR','05':'CT','06':'NY','07':'NY','08':'NY','09':'NY','10':'VT','11':'DE','12':'NJ',
 '13':'PA','14':'PA','15':'PA','16':'MD','17':'NC','18':'NC','19':'NC','20':'SC','22':'VA','23':'VA','24':'WV','25':'WV','26':'AL','27':'AL',
 '28':'AL','29':'FL','3A':'FL','3C':'FL','3E':'GA','3G':'GA','3J':'GA','3L':'LA','3N':'LA','36':'LA','37':'MS','38':'MS','39':'TX','40':'TX',
 '41':'TX','42':'TX','43':'KY','44':'KY','45':'MI','46':'MI','47':'OH','48':'OH','49':'TN','50':'TN','51':'TN','52':'IL','53':'IL','54':'IL',
 '55':'IN','56':'IN','57':'WI','58':'WI','60':'AR','61':'AR','62':'IA','63':'IA','64':'MN','65':'MO','66':'MO','67':'NE','68':'ND','69':'SD',
 '7-':'AK','70':'AZ','71':'CA','72':'CA','73':'CA','74':'CA','75':'HI','76':'ID','77':'MT','78':'NV','79':'OR','80':'WA','81':'WA','82':'CO',
 '83':'KS','84':'NM','85':'OK','86':'OK','87':'OK','88':'UT','89':'WY','90':'DC','91':'VI','93':'GU','94':'MP'}
ORG_WORDS = set('''LLC INC INCORPORATED CORP CORPORATION COMPANY COMPANIES LP LLP LLLP LTD LIMITED PLLC ASSN ASSOC ASSOCIATES ASSOCIATION AUTH AUTHORITY
TRUST PARTNERS PARTNERSHIP APARTMENTS APARTMENT APTS PROPERTIES PROPERTY MANAGEMENT MGMT MGT HOUSING REALTY REALTORS HOMES CONDOMINIUM CONDOMINIUMS
CONDO CONDOS HOA HOMEOWNERS HOMEOWNER COUNCIL CENTER CENTERS SERVICES SERVICE SERV GROUP HOLDINGS INVESTMENTS INVESTMENT INVESTORS ENTERPRISES
ENTERPRISE DEVELOPMENT DEVELOPERS BUILDERS CONSTRUCTION COMMUNITIES COMMUNITY RESIDENTIAL BANCORP MORTGAGE FINANCIAL INSURANCE MUTUAL UNIVERSITY
COLLEGE SCHOOL SCHOOLS DISTRICT HOSPITAL MOTEL HOTEL RESORT CASINO CLUB RESTAURANT STORES FOUNDATION SOCIETY AGENCY DEPARTMENT DEPT COMMISSION BOARD
OFFICE CITY COUNTY STATE TOWN TOWNSHIP BOROUGH COMMONWEALTH GOVERNMENT USA HUD TOWERS GARDENS'''.split())
court_key = lambda s: re.sub(r'(^| )(ET AL|ETAL)( .*)?$', '', name_key(s)).strip()


def court_org(s):
    """Key v0.5's court organization rule, restated."""
    t = re.sub(r'[^A-Z0-9&]', ' ', court_key(s)).split()
    if not t:
        return False
    j = ' '.join(t)
    if j in {'US', 'U S', 'U S A', 'USA'} or 'UNITED STATES' in j or 'REAL ESTATE' in j or any(w in ORG_WORDS for w in t):
        return True
    return len(t[-1]) >= 5 and any(w.startswith(t[-1]) and w != t[-1] for w in ORG_WORDS)


def reads_united_states(s):
    """The first plaintiff reads United States: after the court name key, with every character other than A-Z, 0-9 and & made a space, it is
    US, U S, U S A or USA, begins with USA or U S A followed by a space, or contains UNITED STATES."""
    j = ' '.join(re.sub(r'[^A-Z0-9&]', ' ', court_key(s)).split())
    return j in {'US', 'U S', 'U S A', 'USA'} or j.startswith('USA ') or j.startswith('U S A ') or 'UNITED STATES' in j


court = collections.defaultdict(collections.Counter)
court_named = collections.defaultdict(set)
lines = open(FJC, encoding='utf-8', newline='').read().split('\n')
H = lines[0].rstrip('\r').split('\t')
n_rows = 0
for ln in lines[1:]:
    if not ln:
        continue
    raw = ln.rstrip('\r')
    p = raw.split('\t')
    if len(p) != len(H):
        p = next(csv.reader([raw], delimiter='\t', quotechar='"'))
    r = dict(zip(H, p))
    n_rows += 1
    st = DIST[r['DISTRICT']]
    c = court[st]
    c['records'] += 1
    d = r['DEF']
    if not d.strip():
        c['first_defendant_blank'] += 1
        continue
    if court_org(d):
        c['first_defendant_organization'] += 1
        continue
    c['first_defendant_not_an_organization'] += 1
    fha = r['SECTION'].strip().isdigit() and 3601 <= int(r['SECTION']) <= 3631
    if r['JURIS'] == '1' and reads_united_states(r['PLT']) and fha:
        c['named'] += 1
        court_named[st].add(hashlib.sha256(raw.encode('utf-8')).hexdigest()[:16])
    elif r['JURIS'] == '1':
        c['counted_juris_1_but_plaintiff_does_not_read_united_states' if not reads_united_states(r['PLT']) else 'counted_united_states_plaintiff_other_or_no_statute_cited'] += 1
    else:
        c['counted_private_or_other_case'] += 1
court_out = {st: {**dict(c), 'named_row_ids_sha256_16': h16(court_named[st])} for st, c in sorted(court.items())}
ck = ('records', 'first_defendant_organization', 'first_defendant_not_an_organization', 'first_defendant_blank', 'named',
      'counted_juris_1_but_plaintiff_does_not_read_united_states', 'counted_united_states_plaintiff_other_or_no_statute_cited', 'counted_private_or_other_case')
court_tot = {k: sum(c.get(k, 0) for c in court.values()) for k in ck}
if court_tot['records'] != n_rows:
    raise SystemExit('court rows do not add up')

sha = lambda path: hashlib.sha256(open(path, 'rb').read()).hexdigest()
out = {'recount': 'housing names layer v1', 'county_fips': FIPS,
       'sources': {'king_county': {n: sha(f'{KC}/{n}.zip') for n in ('Apartment Complex', 'Parcel', 'Real Property Account', 'Real Property Sales', 'Lookup')},
                   'hud_mf_properties': sha(PROPS), 'seattle_rrio': sha(RRIO), 'sam_exclusions_zip': sha(SAMZ), 'fjc_443': sha(FJC)},
       'king_county_deeds': deeds, 'king_county_attention_lines': attn, 'seattle_property_contacts': rrio,
       'hud_individuals': {'all_states': hud_tot, 'by_state': hud_people},
       'sam_hud_excluded_individuals': sam_people,
       'federal_court_individual_defendants': {'all_states': court_tot, 'by_state': court_out}}
open(OUT, 'w', encoding='utf-8').write(json.dumps(out, indent=1, ensure_ascii=False) + '\n')
print(json.dumps({'deeds_named': deeds['named']['value'], 'deeds_counted': deeds['counted_not_named']['value'], 'attn': a_with, 'rrio': rr_with,
                  'hud': hud_tot, 'sam': {k: v for k, v in sam_people.items() if k != 'by_state'}, 'court': court_tot}, indent=1))
