#!/usr/bin/env python3
"""Independent recount for the King County land-and-owners layer of the Washington housing bundle (v1).

Written 2026-12-21, before any builder code for this layer, to give WA_HOUSING_BUNDLE_KEY v0.6 its expected values.
It reads only raw files: King County Assessor's bulk extracts as downloaded (the zip files, never an unzipped copy),
and, for the address-only and name-only checks, the HUD, tax-credit, Seattle and Attorney General files the
Washington bundle already pins. It imports nothing from the builder and the builder imports nothing from it.

Why this layer (Alexander, 2026-12-20 00:15 UTC): the spine of the housing lane is land and owners, county + parcel
number + address, with HUD as an overlay. King County is the first county reached; the other 38 stay a named gap.

Official IDs, as the county defines them (its own record descriptions):
  parcel = Major (6) + Minor (4), unique only inside King County, so every ID here is county 53033 + parcel number
  sale   = Excise Tax Number + Major + Minor (one row per parcel in a sale; the sale's price repeats on each row)

People: the county's sale file names every buyer and seller. This recount, like the bundle, keeps a party's name only
when the deed-party organization rule below accepts it; every other party is counted and never kept. The tax account
file's attention line is never read. Its mailing address is read only to see which roster parcels send their tax bill
to the same address; no address text is kept or printed. Printed output of this script holds counts, parcel numbers,
excise numbers and hashes only.

Usage: python3 -I recount_king_county_v1.py <kc_raw_dir> <hud_props.xlsx> <LIHTCPUB.xlsx> <seattle_rrio.csv>
                                           <seattle_code.csv> <wa_ag_all.csv> <out.json>
"""
import collections, csv, hashlib, io, json, re, sys, zipfile
from python_calamine import CalamineWorkbook

csv.field_size_limit(1 << 30)
RAW, HUD, LIHTC, RRIO, CODE, AG, OUT = sys.argv[1:8]
FIPS = '53033'


def zrows(zip_name, member):
    zf = zipfile.ZipFile(f'{RAW}/{zip_name}.zip')
    return csv.DictReader(io.TextIOWrapper(zf.open(member), encoding='latin-1', newline=''))


def sheet(path):
    rs = CalamineWorkbook.from_path(path).get_sheet_by_index(0).to_python()
    head = [str(h).strip() for h in rs[0]]
    return [dict(zip(head, r)) for r in rs[1:]]


def h16(ids):
    return hashlib.sha256('\n'.join(sorted(ids)).encode('utf-8')).hexdigest()[:16]


pin = lambda r: r['Major'].strip().zfill(6) + r['Minor'].strip().zfill(4)
flat = lambda s: ' '.join(re.sub(r'[^A-Z0-9 ]', ' ', str(s or '').upper()).split())
zip5 = lambda z: re.sub(r'\D', '', str(z).split('.')[0])[:5]
srt = lambda d: dict(sorted(d.items()))


def name_key(s):
    """The bundle's exact-name rule: upper case; initials like A.B. joined; periods and commas to spaces; spaces collapsed."""
    s = (s or '').strip().upper()
    s = re.sub(r'\b([A-Z])\.(?=[A-Z]\.)', r'\1', s)
    s = s.replace('.', ' ').replace(',', ' ')
    return ' '.join(s.split())


# ── the deed-party organization rule (stated in the key; a party failing it is counted, never kept) ──────────────────
FORMS = set('LLC LLP LLLP LP INC INCORPORATED CORP CORPORATION LTD LIMITED PLLC PARTNERSHIP COMPANY'.split())
BUSINESS = set('''ASSOCIATES ASSOCIATION ASSN ASSOC PROPERTIES APARTMENTS APTS INVESTMENTS INVESTORS HOLDINGS ENTERPRISES VENTURES PARTNERS
HOUSING DEVELOPMENT MANAGEMENT REALTY AUTHORITY FOUNDATION UNIVERSITY COLLEGE HOSPITAL INSTITUTE COOPERATIVE BANCORP MORTGAGE SAVINGS
FEDERAL GROUP CAPITAL FUND SERVICES'''.split())
PHRASES = ['UNITED STATES', 'CITY OF', 'STATE OF', 'COUNTY OF', 'KING COUNTY', 'PORT OF', 'TOWN OF', 'SCHOOL DISTRICT', 'BANK OF', 'NATIONAL BANK',
           'SAVINGS BANK', 'STATE BANK', 'MUTUAL BANK', 'CREDIT UNION']


def is_org(party):
    t = re.sub(r'[^A-Z0-9&]', ' ', party.upper()).split()
    j = ' ' + ' '.join(t) + ' '
    return bool(set(t) & (FORMS | BUSINESS)) or any(f' {p} ' in j for p in PHRASES)


def parties(field):
    """(kept organization parties as recorded, number of parties not kept, blank?) for one buyer or seller field."""
    raw = field.strip()
    if not raw:
        return [], 0, True
    ps = [p.strip() for p in raw.split('+') if p.strip()]
    kept = [p for p in ps if is_org(p)]
    return kept, len(ps) - len(kept), False


# ── lookups ─────────────────────────────────────────────────────────────────────────────────────────────────────────
LU = collections.defaultdict(dict)
for r in zrows('Lookup', 'EXTR_LookUp.csv'):
    LU[r['LUType'].strip()][r['LUItem'].strip()] = r['LUDescription'].strip()


def words(lutype, code):
    code = code.strip()
    if not code:
        return '(blank)'
    w = LU[lutype].get(code)
    return w if w else f'code {code} (not in the county lookup)'


MHP_CODE = '38'
if LU['102'].get(MHP_CODE) != 'Mobile Home Park':
    raise SystemExit('present-use code 38 is not Mobile Home Park in the county lookup: ' + repr(LU['102'].get(MHP_CODE)))

# ── roster ──────────────────────────────────────────────────────────────────────────────────────────────────────────
apt_rows = list(zrows('Apartment Complex', 'EXTR_AptComplex.csv'))
apt = {}
for r in apt_rows:
    apt.setdefault(pin(r), r)
par, par_rows_total = {}, 0
for r in zrows('Parcel', 'EXTR_Parcel.csv'):
    par_rows_total += 1
    p = pin(r)
    if p in apt or r['PresentUse'].strip() == MHP_CODE:
        if p in par:
            raise SystemExit('a roster parcel is on the parcel file twice: ' + p)
        par[p] = r
mhp = {p for p, r in par.items() if r['PresentUse'].strip() == MHP_CODE}
roster = set(apt) | mhp
units = {p: int(r['NbrUnits'] or 0) for p, r in apt.items()}


def addr_parts(a):
    """The apartment file's address is one text, street then ZIP: ('809 S WASHINGTON ST', '98104') or (street, '') or ('', '')."""
    a = flat(a)
    m = re.fullmatch(r'(.+) (\d{5})', a)
    return (m.group(1), m.group(2)) if m else (a, '')


ap = {p: addr_parts(r['Address']) for p, r in apt.items()}
T31 = {'value': len(apt), 'rows': len(apt_rows), 'units': sum(units.values()),
       'complexes_under_5_units': sum(1 for u in units.values() if u < 5), 'complexes_5_or_more_units': sum(1 for u in units.values() if u >= 5),
       'on_parcel_file': len(set(apt) & set(par)), 'address_blank': sum(1 for a in ap.values() if not a[0]),
       'address_with_zip': sum(1 for a in ap.values() if a[1]), 'address_without_zip': sum(1 for a in ap.values() if a[0] and not a[1]),
       'complex_name_blank': sum(1 for r in apt.values() if not r['ComplexDescr'].strip()),
       'complex_name_withheld_under_5_units': sum(1 for p, r in apt.items() if units[p] < 5 and r['ComplexDescr'].strip()),
       'by_present_use': srt(collections.Counter(words('102', par[p]['PresentUse']) for p in apt if p in par)),
       'by_district': srt(collections.Counter(par[p]['DistrictName'].strip() or '(blank)' for p in apt if p in par)),
       'parcel_ids_sha256_16': h16(apt)}
T32 = {'value': len(mhp), 'also_on_apartment_file': len(mhp & set(apt)), 'with_property_name': sum(1 for p in mhp if par[p]['PropName'].strip()),
       'by_district': srt(collections.Counter(par[p]['DistrictName'].strip() or '(blank)' for p in mhp)),
       'by_prop_type': srt(collections.Counter(par[p]['PropType'].strip() or '(blank)' for p in mhp)), 'parcel_ids_sha256_16': h16(mhp),
       'parcel_file_rows': par_rows_total}

# ── tax accounts ────────────────────────────────────────────────────────────────────────────────────────────────────
STAT = {'T': 'Taxable', 'X': 'Exempt', 'O': 'Operating'}
acc = collections.defaultdict(list)
acct_rows_total = 0
for r in zrows('Real Property Account', 'EXTR_RPAcct_NoName.csv'):
    acct_rows_total += 1
    p = pin(r)
    if p in roster:
        acc[p].append(r)
arows = [(p, r) for p, v in acc.items() for r in v]
money = lambda r, a, b_: int(r[a] or 0) + int(r[b_] or 0)


def acct_block(kind):
    rs = [r for p, r in arows if (p in apt) == (kind == 'apartment')]
    st = collections.Counter(STAT.get(r['TaxStat'].strip(), 'code ' + r['TaxStat'].strip()) for r in rs)
    rb = collections.defaultdict(collections.Counter)
    for r in rs:
        rb[STAT.get(r['TaxStat'].strip(), 'code ' + r['TaxStat'].strip())][r['TaxValReason'].strip() or '(blank)'] += 1
    return {'rows': len(rs), 'by_status': srt(st), 'reason_by_status': {k: srt(v) for k, v in sorted(rb.items())},
            'appraised_value_sum': sum(money(r, 'ApprLandVal', 'ApprImpsVal') for r in rs),
            'taxable_value_sum': sum(money(r, 'TaxableLandVal', 'TaxableImpsVal') for r in rs),
            'exempt_rows_appraised_value_sum': sum(money(r, 'ApprLandVal', 'ApprImpsVal') for r in rs if r['TaxStat'].strip() == 'X')}


acct_nbrs = collections.Counter(r['AcctNbr'].strip() for _, r in arows)
dup_accts = sorted(a for a, c in acct_nbrs.items() if c > 1)
dup_detail = []
for a in dup_accts:
    rs = [(p, r) for p, r in arows if r['AcctNbr'].strip() == a]
    dup_detail.append({'parcels': sorted({p for p, _ in rs}), 'rows': len(rs),
                       'rows_identical_in_kept_fields': len({json.dumps([p] + [r[c].strip() for c in ('AcctNbr', 'LevyCode', 'TaxStat', 'BillYr', 'NewConstructionFlag', 'TaxValReason', 'ApprLandVal', 'ApprImpsVal', 'TaxableLandVal', 'TaxableImpsVal')]) for p, r in rs}) == 1})
T33 = {'value': len(arows), 'distinct_account_numbers': len(acct_nbrs), 'account_numbers_on_more_than_one_row': len(dup_accts), 'duplicate_account_detail': dup_detail,
       'parcels_with_account': len(acc), 'parcels_without_account': len(roster - set(acc)),
       'parcels_without_account_ids': sorted(roster - set(acc)), 'parcels_with_more_than_one_account': sum(1 for v in acc.values() if len(v) > 1),
       'bill_years': srt(collections.Counter(r['BillYr'].strip() for _, r in arows)), 'apartments': acct_block('apartment'), 'mobile_home_parks': acct_block('mhp'),
       'account_file_rows': acct_rows_total}
ex_par = {p for p, v in acc.items() if p in apt and any(r['TaxStat'].strip() == 'X' for r in v)}
ex_all = {p for p in ex_par if all(r['TaxStat'].strip() == 'X' for r in acc[p])}
ex_reason = collections.Counter('+'.join(sorted({r['TaxValReason'].strip() or '(blank)' for r in acc[p] if r['TaxStat'].strip() == 'X'})) for p in ex_par)
F14 = {'value': len(ex_par), 'every_account_exempt': len(ex_all), 'some_accounts_exempt': len(ex_par - ex_all), 'units': sum(units[p] for p in ex_par),
       'exempt_account_rows': sum(1 for p in ex_par for r in acc[p] if r['TaxStat'].strip() == 'X'),
       'by_reason_on_exempt_rows': srt(ex_reason), 'by_present_use': srt(collections.Counter(words('102', par[p]['PresentUse']) for p in ex_par)),
       'by_district': srt(collections.Counter(par[p]['DistrictName'].strip() or '(blank)' for p in ex_par)),
       'district_table': {d_: {'complexes': sum(1 for p in ex_par if (par[p]['DistrictName'].strip() or '(blank)') == d_),
                               'units': sum(units[p] for p in ex_par if (par[p]['DistrictName'].strip() or '(blank)') == d_),
                               'exempt_account_rows': sum(1 for p in ex_par if (par[p]['DistrictName'].strip() or '(blank)') == d_ for r in acc[p] if r['TaxStat'].strip() == 'X')}
                          for d_ in sorted({par[p]['DistrictName'].strip() or '(blank)' for p in ex_par})},
       'appraised_value_sum_exempt_rows': sum(money(r, 'ApprLandVal', 'ApprImpsVal') for p in ex_par for r in acc[p] if r['TaxStat'].strip() == 'X'),
       'assessor_class_apartment_subsidized': {'complexes': sum(1 for p in apt if words('102', par[p]['PresentUse']) == 'Apartment(Subsidized)'),
                                               'of_them_with_an_exempt_account': sum(1 for p in ex_par if words('102', par[p]['PresentUse']) == 'Apartment(Subsidized)'),
                                               'of_them_without_any_account_row': sum(1 for p in apt if words('102', par[p]['PresentUse']) == 'Apartment(Subsidized)' and p not in acc)},
       'parcel_ids_sha256_16': h16(ex_par)}

# ── sales ───────────────────────────────────────────────────────────────────────────────────────────────────────────
whole = collections.Counter()
srows = []
for r in zrows('Real Property Sales', 'EXTR_RPSale.csv'):
    whole[r['ExciseTaxNbr'].strip()] += 1
    if pin(r) in roster:
        srows.append(r)
if len({(r['ExciseTaxNbr'].strip(), pin(r)) for r in srows}) != len(srows):
    raise SystemExit('excise number + parcel is not unique among the roster sale rows')
iso = lambda d: d[6:10] + '-' + d[0:2] + '-' + d[3:5]
for r in srows:
    if not re.fullmatch(r'\d\d/\d\d/\d{4}', r['DocumentDate'].strip()) or not re.fullmatch(r'\d+', r['ExciseTaxNbr'].strip()) or not re.fullmatch(r'-?\d+', r['SalePrice'].strip()):
        raise SystemExit('a roster sale row has an unexpected date, excise number or price format')
ex = lambda r: r['ExciseTaxNbr'].strip()
by_ex = collections.defaultdict(list)
for r in srows:
    by_ex[ex(r)].append(r)
for e_, v in by_ex.items():
    if len({x['SalePrice'].strip() for x in v}) > 1 or len({x['DocumentDate'].strip() for x in v}) > 1:
        raise SystemExit('a sale has different prices or dates on its rows: ' + e_)
T34 = {'value': len(srows), 'distinct_sales': len(by_ex), 'parcels_with_a_sale_record': len({pin(r) for r in srows}),
       'parcels_without_a_sale_record': len(roster - {pin(r) for r in srows}),
       'rows_price_above_0': sum(1 for r in srows if int(r['SalePrice']) > 0), 'sales_price_above_0': sum(1 for v in by_ex.values() if int(v[0]['SalePrice']) > 0),
       'sales_with_more_than_one_roster_parcel': sum(1 for v in by_ex.values() if len(v) > 1),
       'sales_that_also_include_parcels_outside_the_roster': sum(1 for e_, v in by_ex.items() if whole[e_] > len(v)),
       'dates': [min(iso(r['DocumentDate'].strip()) for r in srows), max(iso(r['DocumentDate'].strip()) for r in srows)],
       'rows_by_kind': {'apartment_complex': sum(1 for r in srows if pin(r) in apt), 'mobile_home_park': sum(1 for r in srows if pin(r) in mhp)},
       'by_instrument': srt(collections.Counter(words('6', r['SaleInstrument']) for r in srows)),
       'by_reason': srt(collections.Counter(words('5', r['SaleReason']) for r in srows)),
       'sale_file_rows': sum(whole.values()), 'sale_file_distinct_excise_numbers': len(whole),
       'naive_price_sum_over_rows': sum(int(r['SalePrice']) for r in srows), 'price_sum_once_per_sale': sum(int(v[0]['SalePrice']) for v in by_ex.values())}
flags = lambda r: r['SaleWarning'].split()
fl_rows, fl_sales = collections.Counter(), collections.defaultdict(set)
for r in srows:
    for c in set(flags(r)):
        fl_rows[c] += 1
        fl_sales[c].add(ex(r))
T35 = {'value': sum(1 for r in srows if flags(r)), 'sales_with_a_flag': len({ex(r) for r in srows if flags(r)}), 'rows_without_a_flag': sum(1 for r in srows if not flags(r)),
       'by_code': {c: {'words': words('7', c), 'rows': fl_rows[c], 'sales': len(fl_sales[c])} for c in sorted(fl_rows, key=int)},
       'codes_not_in_lookup': sorted(c for c in fl_rows if c not in LU['7'])}
bp, sp = [parties(r['BuyerName']) for r in srows], [parties(r['SellerName']) for r in srows]


def party_block(ps, field):
    return {'rows_with_a_kept_organization': sum(1 for k, _, bl in ps if k), 'rows_with_no_party_kept': sum(1 for k, _, bl in ps if not k and not bl),
            'rows_blank': sum(1 for _, _, bl in ps if bl), 'parties_kept': sum(len(k) for k, _, _ in ps), 'parties_not_kept': sum(n for _, n, _ in ps),
            'rows_mixing_kept_and_not_kept_parties': sum(1 for k, n, _ in ps if k and n),
            'distinct_kept_names': len({name_key(x) for k, _, _ in ps for x in k}),
            'names_at_the_50_character_cut': sum(1 for r in srows if len(r[field].strip()) == 50),
            'kept_names_sha256_16': h16({name_key(x) for k, _, _ in ps for x in k})}


T36 = {'value': len(srows), 'buyer': party_block(bp, 'BuyerName'), 'seller': party_block(sp, 'SellerName')}

# latest deed record per roster parcel: rows the county flags as an easement or right-of-way (24), a lease or lease-hold (33), securing of
# debt (37) or development rights (42, 43), and rows whose sale reason is Easement (15), are set aside: the party receiving one is not a buyer
SET_ASIDE_FLAGS, SET_ASIDE_REASON = {'24', '33', '37', '42', '43'}, '15'
aside = lambda r: bool(set(flags(r)) & SET_ASIDE_FLAGS) or r['SaleReason'].strip() == SET_ASIDE_REASON
latest = {}
for r in srows:
    if aside(r):
        continue
    p = pin(r)
    k = (iso(r['DocumentDate'].strip()), int(ex(r)))
    if p not in latest or k > latest[p][0]:
        latest[p] = (k, r)
lat_p = {p: parties(r['BuyerName']) for p, (_, r) in latest.items()}
T37 = {'value': len(latest), 'apartment_complexes': len(set(latest) & set(apt)), 'mobile_home_parks': len(set(latest) & mhp),
       'rows_set_aside': sum(1 for r in srows if aside(r)), 'parcels_whose_only_records_are_set_aside': len({pin(r) for r in srows} - set(latest)),
       'parcels_without_a_deed_record': len(roster - set(latest)),
       'buyer_has_a_kept_organization': sum(1 for k, _, _ in lat_p.values() if k), 'buyer_no_party_kept': sum(1 for k, _, bl in lat_p.values() if not k and not bl),
       'buyer_blank': sum(1 for _, _, bl in lat_p.values() if bl),
       'with_price_above_0': sum(1 for _, r in latest.values() if int(r['SalePrice']) > 0),
       'flagged_corporate_affiliates': sum(1 for _, r in latest.values() if '11' in flags(r)),
       'by_decade': srt(collections.Counter(k[0][:3] + '0s' for k, _ in latest.values())),
       'excise_by_parcel_sha256_16': h16(f'{p}:{k[1]}' for p, (k, _) in latest.items())}
grp = collections.defaultdict(set)
for p, (k, _, _) in lat_p.items():
    for x in k:
        grp[name_key(x)].add(p)
multi = {n: v for n, v in grp.items() if len(v) >= 2}
band = lambda n: '2 to 4' if n <= 4 else '5 to 9' if n <= 9 else '10 to 24' if n <= 24 else '25 or more'
T38 = {'value': len(multi), 'parcels': len({p for v in multi.values() for p in v}), 'names_on_one_parcel_only': len(grp) - len(multi),
       'by_group_size': dict(collections.Counter(band(len(v)) for v in multi.values())), 'names_sha256_16': h16(multi),
       'group_members_sha256_16': h16(f'{n}:{",".join(sorted(v))}' for n, v in multi.items())}

# tax-bill mailing address: read only to group; never kept
mkey = lambda r: (flat(r['AddrLine']), flat(r['CityState']), zip5(r['ZipCode']))
mg = collections.defaultdict(set)
blank_mail = 0
for p, r in arows:
    k = mkey(r)
    if k[0]:
        mg[k].add(p)
    else:
        blank_mail += 1
# a parcel with accounts at different addresses sits in more than one group, so the lowest parcel number alone does not name a group:
# groups are ordered by (lowest parcel, sorted parcels, address key) and one sharing its lowest parcel with another gets '#1', '#2', ...
mgs = sorted(((min(v), tuple(sorted(v)), k) for k, v in mg.items() if len(v) >= 2))
first_n = collections.Counter(g[0] for g in mgs)
seen_first = collections.Counter()
mgm, mnames = [], []
for lo, ps, _k in mgs:
    seen_first[lo] += 1
    mnames.append(lo if first_n[lo] == 1 else f'{lo}#{seen_first[lo]}')
    mgm.append(set(ps))
assert len(set(mnames)) == len(mnames) == len(mgm)
T39 = {'value': len(mgm), 'parcels': len({p for v in mgm for p in v}), 'account_rows_with_blank_address_line': blank_mail,
       'addresses_with_one_roster_parcel': len(mg) - len(mgm), 'by_group_size': dict(collections.Counter(band(len(v)) for v in mgm)),
       'groups_sharing_their_lowest_parcel_with_another': sum(1 for lo, _p, _k in mgs if first_n[lo] > 1),
       'parcels_in_more_than_one_group': sum(1 for n in collections.Counter(p for v in mgm for p in v).values() if n > 1),
       'groups_with_the_same_parcels_as_another': len(mgm) - len({tuple(sorted(v)) for v in mgm}),
       'groups_whose_parcels_have_2_or_more_latest_buyer_names': sum(1 for v in mgm if len({name_key(x) for p in v if p in lat_p for x in lat_p[p][0]}) >= 2),
       'groups_whose_parcels_have_5_or_more_latest_buyer_names': sum(1 for v in mgm if len({name_key(x) for p in v if p in lat_p for x in lat_p[p][0]}) >= 5),
       'group_keys_sha256_16': h16(mnames),
       'group_members_sha256_16': h16(f'{n}:{",".join(sorted(v))}' for n, v in zip(mnames, mgm))}

# ── address + ZIP and name checks against files the bundle already holds (shared detail, never identity) ─────────────
ka = collections.defaultdict(set)
for p, (s_, z) in ap.items():
    if s_ and z:
        ka[(s_, z)].add(p)
props = [p for p in sheet(HUD) if str(p['state_code']).strip() == 'WA']
king = [p for p in props if str(p['county_name_text']).strip().upper() == 'KING']
pid = lambda p: str(p['property_id']).split('.')[0]
kh = collections.defaultdict(set)
for p in king:
    k = (flat(p['address_line1_text']), zip5(p['zip_code']))
    if k[0] and len(k[1]) == 5:
        kh[k].add(pid(p))
hm = sorted(set(kh) & set(ka))
li = [r for r in sheet(LIHTC) if str(r.get('proj_st', '')).strip() == 'WA']
kl = collections.defaultdict(set)
for r in li:
    k = (flat(r['proj_add']), zip5(r.get('proj_zip', '')))
    if k[0] and len(k[1]) == 5:
        kl[k].add(str(r['hud_id']).strip())
lm = sorted(set(kl) & set(ka))
T40 = {'hud': {'king_county_properties': len(king), 'address_keys': len(kh), 'addresses_matched': len(hm), 'hud_properties_matched': len({x for k in hm for x in kh[k]}),
               'parcels_matched': len({x for k in hm for x in ka[k]}), 'hud_property_ids_sha256_16': h16({x for k in hm for x in kh[k]}),
               'hud_property_ids': sorted({x for k in hm for x in kh[k]}, key=int),
               'parcels_by_hud_property': {x: sorted({q for k in hm if x in kh[k] for q in ka[k]}) for x in sorted({x for k in hm for x in kh[k]}, key=int)},
               'rows_sha256_16': h16(f'{k[0]}|{k[1]}|{",".join(sorted(kh[k], key=int))}|{",".join(sorted(ka[k]))}' for k in hm)},
       'lihtc': {'wa_projects': len(li), 'address_keys': len(kl), 'addresses_matched': len(lm), 'projects_matched': len({x for k in lm for x in kl[k]}),
                 'parcels_matched': len({x for k in lm for x in ka[k]}), 'hud_ids_sha256_16': h16({x for k in lm for x in kl[k]})},
       'county_side': {'complexes_with_street_and_zip': sum(len(v) for v in ka.values()), 'address_keys': len(ka), 'keys_with_more_than_one_parcel': sum(1 for v in ka.values() if len(v) > 1)}}
kr = collections.defaultdict(set)
rr_rows = 0
with open(RRIO, newline='', encoding='utf-8') as fh:
    for r in csv.DictReader(fh):
        rr_rows += 1
        k = (flat(r['originaladdress1']), zip5(r['originalzip']))
        if k[0] and len(k[1]) == 5:
            kr[k].add(r['permitnum'])
rm = sorted(set(kr) & set(ka))
kc_, lt_rows, lt_year = collections.defaultdict(set), 0, {}
with open(CODE, newline='', encoding='utf-8') as fh:
    for r in csv.DictReader(fh):
        if 'landlord/tenant' in r['recordtypedesc'].lower():
            lt_rows += 1
            lt_year[r['recordnum']] = r['opendate'][:4] or '(blank)'
            k = (flat(r['originaladdress1']), zip5(r['originalzip']))
            if k[0] and len(k[1]) == 5:
                kc_[k].add(r['recordnum'])
cm = sorted(set(kc_) & set(ka))
sea_apt = {p for p in apt if par[p]['DistrictName'].strip() == 'SEATTLE'}
T41 = {'rrio': {'rows': rr_rows, 'address_keys': len(kr), 'addresses_matched': len(rm), 'registrations_matched': len({x for k in rm for x in kr[k]}),
                'parcels_matched': len({x for k in rm for x in ka[k]})},
       'code_landlord_tenant': {'rows': lt_rows, 'address_keys': len(kc_), 'addresses_matched': len(cm), 'code_records_matched': len({x for k in cm for x in kc_[k]}),
                                'parcels_matched': len({x for k in cm for x in ka[k]}), 'parcels_sha256_16': h16({x for k in cm for x in ka[k]}),
                                'code_records_by_year_opened': srt(collections.Counter(lt_year[x] for x in {x for k in cm for x in kc_[k]})),
                                'rows_sha256_16': h16(f'{k[0]}|{k[1]}|{",".join(sorted(kc_[k]))}|{",".join(sorted(ka[k]))}' for k in cm)},
       'seattle_district_complexes': len(sea_apt), 'seattle_district_complexes_with_street_and_zip': sum(1 for p in sea_apt if ap[p][0] and ap[p][1])}
mn = collections.defaultdict(set)
for p in mhp:
    if par[p]['PropName'].strip():
        mn[name_key(par[p]['PropName'])].add(p)
agn = collections.defaultdict(set)
with open(AG, newline='', encoding='utf-8') as fh:
    for r in csv.DictReader(fh):
        if r['businesscategory'].strip() == 'MHU Use Only - MH landlord':
            agn[name_key(r['business'])].add(r['id'])
nm = sorted((set(mn) & set(agn)) - {''})
T42 = {'value': len(nm), 'park_names': len(mn), 'ag_business_names': len(agn), 'parcels': len({p for n in nm for p in mn[n]}),
       'complaints': len({c for n in nm for c in agn[n]}), 'names_sha256_16': h16(nm)}

# ── findings ────────────────────────────────────────────────────────────────────────────────────────────────────────
def sale_finding(pick):
    rs = [r for r in srows if pick(r)]
    sales = {ex(r) for r in rs}
    return {'value': len(sales), 'rows': len(rs), 'parcels': len({pin(r) for r in rs}), 'apartment_complex_rows': sum(1 for r in rs if pin(r) in apt),
            'mobile_home_park_rows': sum(1 for r in rs if pin(r) in mhp), 'sales_price_above_0': len({ex(r) for r in rs if int(r['SalePrice']) > 0}),
            'dates': [min(iso(r['DocumentDate'].strip()) for r in rs), max(iso(r['DocumentDate'].strip()) for r in rs)] if rs else [],
            'by_year': srt(collections.Counter(iso(by_ex[e_][0]['DocumentDate'].strip())[:4] for e_ in sales)), 'excise_numbers_sha256_16': h16(sales)}


F15 = sale_finding(lambda r: '11' in flags(r))
_a = [r for r in srows if '11' in flags(r)]
F15['sales_with_kept_organization_on_both_sides'] = len({ex(r) for r in _a if parties(r['BuyerName'])[0] and parties(r['SellerName'])[0]})
F16 = sale_finding(lambda r: '59' in flags(r))
# one table row per bulk portfolio sale: the price once, the roster parcels on it, and the kept organization parties over its rows, as recorded
def sale_row(e_):
    v = by_ex[e_]
    kb = sorted({x for r in v for x in parties(r['BuyerName'])[0]})
    ks = sorted({x for r in v for x in parties(r['SellerName'])[0]})
    return {'excise_tax_number': e_, 'document_date': iso(v[0]['DocumentDate'].strip()), 'sale_price': int(v[0]['SalePrice']), 'roster_parcels': sorted(pin(r) for r in v),
            'parcels_on_the_sale_in_the_whole_file': whole[e_], 'buyer_organizations_as_recorded': kb, 'seller_organizations_as_recorded': ks,
            'buyer_parties_not_carried': max(parties(r['BuyerName'])[1] for r in v), 'seller_parties_not_carried': max(parties(r['SellerName'])[1] for r in v)}
_b = sorted({ex(r) for r in srows if '59' in flags(r)}, key=int)
F16['first_row'] = sale_row(_b[0])
F16['rows_sha256_16'] = h16(json.dumps(sale_row(e_), sort_keys=True) for e_ in _b)
F16['sales_with_a_kept_organization_buyer'] = sum(1 for e_ in _b if sale_row(e_)['buyer_organizations_as_recorded'])
F16['sales_that_also_include_parcels_outside_the_roster'] = sum(1 for e_ in _b if whole[e_] > len(by_ex[e_]))
DISTRESS = {'13': 'bankruptcy_receiver_or_trustee', '14': 'sheriff_or_tax_sale', '23': 'forced_sale', '60': 'short_sale'}
F17 = sale_finding(lambda r: bool(set(flags(r)) & set(DISTRESS)) or r['SaleReason'].strip() == '4')
F17['sales_with_a_kept_organization_buyer'] = len({ex(r) for r in srows if (bool(set(flags(r)) & set(DISTRESS)) or r['SaleReason'].strip() == '4') and parties(r['BuyerName'])[0]})
F17['by_mark'] = {**{v: len({ex(r) for r in srows if c in flags(r)}) for c, v in DISTRESS.items()},
                  'sale_reason_foreclosure': len({ex(r) for r in srows if r['SaleReason'].strip() == '4'})}

out = {'recount': 'king_county_recount_v1', 'written': '2026-12-21', 'county_fips': FIPS,
       'inputs_read': ['Apartment Complex.zip', 'Parcel.zip', 'Real Property Account.zip', 'Real Property Sales.zip', 'Lookup.zip',
                       'MF-Properties-with-Assistance-Sec8-Contracts1.xlsx', 'LIHTCPUB.xlsx', 'seattle_rrio.csv', 'seattle_code.csv', 'wa_ag_all.csv'],
       'rules': {'parcel': 'Major zero-filled to 6 + Minor zero-filled to 4; unique inside King County only (county FIPS 53033)',
                 'sale': 'Excise Tax Number + Major + Minor, as the county defines it; one sale = one excise number',
                 'roster': 'every parcel on the apartment complex file, plus every parcel whose present use is Mobile Home Park (lookup 102, code 38)',
                 'organization_rule': {'split': "a buyer or seller field is split into parties at each '+'",
                                       'kept': 'a party is kept, as recorded with outer spaces trimmed, only if, in upper case with every character other than A-Z, 0-9 and & made a space, '
                                               'it has a token in the legal-form or business-word list, or contains one of the phrases as whole words',
                                       'legal_forms': sorted(FORMS), 'business_words': sorted(BUSINESS), 'phrases': PHRASES,
                                       'left_out_on_purpose': 'TRUST, TRUSTEE, ESTATE, CHURCH, BANK alone, PARK, HOMES, CO, PS, PC, NA: each is also a surname, initials, or marks a person\'s own holding'},
                 'latest_deed_record': 'per parcel, the row with the latest document date (ties: the higher excise number) after setting aside rows the county flags 24 easement or right-of-way, '
                                       '33 lease or lease-hold, 37 securing of debt, 42 or 43 development rights, and rows whose sale reason is 15 Easement',
                 'buyer_name_group': 'kept buyer parties on the latest deed record, grouped by the exact-name rule; a group is a name on 2 or more roster parcels',
                 'tax_mail_group': 'tax accounts grouped by address line + city/state + first 5 ZIP digits (upper case, other characters to spaces, spaces collapsed; a blank address line is never grouped); '
                                   'a group is 2 or more roster parcels; groups are ordered by lowest parcel number, then their sorted parcel numbers, then the address key, and a group is named by its lowest parcel number, '
                                   'with #1, #2, ... added in that order when more than one group has the same lowest parcel; the address is never kept',
                 'address_zip': 'street text and 5-digit ZIP both required; upper case, every character other than A-Z, 0-9 and space to a space, spaces collapsed; no suffix rewritten; '
                                'the county side is the apartment file address with its trailing ZIP split off',
                 'exact_name': 'upper case; initials like A.B. joined; periods and commas to spaces; spaces collapsed'},
       'T31': T31, 'T32': T32, 'T33': T33, 'T34': T34, 'T35': T35, 'T36': T36, 'T37': T37, 'T38': T38, 'T39': T39, 'T40': T40, 'T41': T41, 'T42': T42,
       'f14': F14, 'f15': F15, 'f16': F16, 'f17': F17,
       'f18': {'value': T38['value'], 'parcels': T38['parcels']}, 'f19': {'value': T39['value'], 'parcels': T39['parcels']},
       'f20': {'value': T40['hud']['addresses_matched'], 'hud_properties': T40['hud']['hud_properties_matched'], 'parcels': T40['hud']['parcels_matched']},
       'f21': {'value': T41['code_landlord_tenant']['addresses_matched'], 'code_records': T41['code_landlord_tenant']['code_records_matched'],
               'parcels': T41['code_landlord_tenant']['parcels_matched']},
       'f22': {'value': T42['value'], 'parcels': T42['parcels'], 'complaints': T42['complaints']}}
open(OUT, 'w', encoding='utf-8').write(json.dumps(out, indent=1, ensure_ascii=False) + '\n')
print(json.dumps({k: (v if not isinstance(v, dict) else {a: b_ for a, b_ in v.items() if not isinstance(b_, (dict, list)) or a in ('dates', 'by_group_size', 'by_mark')})
                  for k, v in out.items() if k[0] in 'Tf'}, indent=1))
