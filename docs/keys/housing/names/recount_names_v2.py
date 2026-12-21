"""Independent recount for the housing names layer (v2): people a government record names on the system side.
Reads only raw files; shares no code with the builder. No name is ever written to the output: counts, and sha256 fingerprints of name sets.

Why: Alexander, 2026-12-21: system-side people a government record names are named (owners, agents, contacts, deed parties of rental
housing, excluded people, defendants the United States sued). Tenants, residents, complainants and applicants stay counts.

Usage: python3 -I recount_names_v2.py <king_county_raw_dir> <mf_props_xlsx> <seattle_rrio_csv> <sam_exclusions_zip> <fjc_443_tsv> <wa_ag_csv> <out_json>

Rules counted here (each becomes a key item; each rests on the record's own fields):
 DEED   A buyer or seller the deed organization rule does not read as an organization, on a King County sale row of a roster parcel (apartment
        complex or mobile home park), is NAMED when the county's own record puts it on title while the parcel was rental housing:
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
 COURT  The first-listed defendant the court organization rule does not read as an organization is NAMED only where the record's own fields agree that the United States
        sued under the Fair Housing Act: JURIS is 1, the first plaintiff reads United States, and the cited section is 3601 to 3631.
        In every other record such a defendant is COUNTED: a defendant in a private case can be a tenant.

Corrected 2026-12-21, before any build (code review of atlas PR 185): the HUD participant-and-name fingerprint was taken over every
property occurrence, while the count beside it and the bundle's records are distinct pairs. It is now taken over the distinct pairs.
Only the fingerprint of a state where one pair sits on two or more properties changes; no count changes; Washington has no such pair.

v2 (2026-12-21, after the first build against key v0.7): every count of v1 is computed by the same lines and is unchanged. Counts are added,
each for a point the first build brought up:
 KIND      the organization rule reads the words of a name and nothing else, so a name it does not read as an organization, a trust or an estate is
           not shown to be a person (an agency or a nonprofit written with none of the rule's words is refused too). v1 labeled that kind 'person';
           v2 labels it person_or_unrecognized_organization, with the same counts, and counts the shapes of those names: one word, with a digit,
           with an ampersand.
 HUD       distinct participant IDs listed with an individual on either side: a record is per side, the entity is the participant ID.
 DISTRESS  how many NAMED seller entries sit on a sale the assessor marks as a distress sale (sale warnings 13, 14, 23, 60 or sale reason 4, the
           marks of key v0.6's finding on distress sales). They are owners of rental housing by the county's record and stay named; the count is
           stated so the choice can be seen and reversed.
 SCREEN    the Attorney General's file has a category of complaints against manufactured-home tenants; its rows are never carried, and the
           names found only there are the screen list for the shared name check. v2 counts, per names source, how many of those name strings
           also occur (whole words, case ignored) inside a name that source publishes. Such a string is text two different government files
           share; the names record comes from its own source and says nothing about any complaint.
           The screen list has a second half: first-listed court party names the organization rule refuses (2 or more tokens, 8 or more
           characters) other than the defendants the court rule names. For both halves v2 also counts the strings that occur anywhere inside
           a name a names source publishes, whole words or only as part of a longer word, because the shared name check reads text that way:
           each such occurrence has to be set aside by the field it sits in, and the count says how many to expect."""
import collections, csv, hashlib, io, json, re, sys, zipfile
from python_calamine import CalamineWorkbook

KC, PROPS, RRIO, SAMZ, FJC, AG, OUT = sys.argv[1:8]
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


# v2: a name the organization rule does not read as an organization, a trust or an estate is not thereby shown to be a person (an agency or
# a nonprofit written with none of the rule's words is refused too). The kind is named for what the rule can say.
KIND_OTHER = 'person_or_unrecognized_organization'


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
    return KIND_OTHER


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
named_raw = set()                      # v2: the named entries' text as recorded, read only for the screen count below; never written out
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
                named.add(name_key(x)); named_by_side[side].add(name_key(x)); named_raw.add(' '.join(x.split()))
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
                      KIND_OTHER: tot(lambda k: k[1] == KIND_OTHER), 'trust': tot(lambda k: k[1] == 'trust'), 'estate': tot(lambda k: k[1] == 'estate')},
    'non_organization_entries': sum(non_org.values()),
    'named': {'value': tot(lambda k: k[2] in CLAUSES), 'by_clause': {c: tot(lambda k, c=c: k[2] == c) for c in CLAUSES},
              'by_kind': {x: tot(lambda k, x=x: k[1] == x and k[2] in CLAUSES) for x in (KIND_OTHER, 'trust', 'estate')},
              'buyers': tot(lambda k: k[0] == 'BuyerName' and k[2] in CLAUSES), 'sellers': tot(lambda k: k[0] == 'SellerName' and k[2] in CLAUSES),
              'distinct_name_keys': len(named), 'distinct_buyer_name_keys': len(named_by_side['BuyerName']),
              'distinct_seller_name_keys': len(named_by_side['SellerName']), 'name_keys_sha256_16': h16(named)},
    'counted_not_named': {'value': tot(lambda k: k[2] == 'counted_not_named'),
                          'by_kind': {x: tot(lambda k, x=x: k[1] == x and k[2] == 'counted_not_named') for x in (KIND_OTHER, 'trust', 'estate')},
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
# v2: named seller entries on a sale the assessor marks as a distress sale (the marks of key v0.6's f17)
DISTRESS_FLAGS, DISTRESS_REASON = {'13', '14', '23', '60'}, '4'
distress = lambda r: bool(set(flags(r)) & DISTRESS_FLAGS) or r['SaleReason'].strip() == DISTRESS_REASON
dsel = [(r, x) for r in srows if distress(r) for x in split(r['SellerName']) if kind(x) != 'organization' and clause(r, 'SellerName') in CLAUSES]
ptype = lambda p: 'mobile_home_park_parcel' if p not in apt else ('complex_under_5_units' if int((apt[p]['NbrUnits'] or '0').strip() or 0) < 5 else 'complex_of_5_or_more_units')
deeds['named_sellers_on_distress_marked_sales'] = {
    'value': len(dsel), 'by_kind': {k: sum(1 for _, x in dsel if kind(x) == k) for k in (KIND_OTHER, 'trust', 'estate')},
    'sales': len({ex(r) for r, _ in dsel}), 'by_parcel': srt(collections.Counter(ptype(pin(r)) for r, _ in dsel)),
    'named_buyers_on_those_marks': sum(1 for r in srows if distress(r) for x in split(r['BuyerName']) if kind(x) != 'organization' and clause(r, 'BuyerName') in CLAUSES),
    'marks': 'sale warnings 13, 14, 23, 60 or sale reason 4 (key v0.6, finding on distress sales)'}
# v2: the shapes of the named entries of the kind the rule cannot read further. Tokens as the kind rule reads them.
_oth = [x for r in srows for side in ('BuyerName', 'SellerName') for x in split(r[side]) if kind(x) == KIND_OTHER and clause(r, side) in CLAUSES]
_tok = lambda x: re.sub(r'[^A-Z0-9&]', ' ', x.upper()).split()
deeds['named']['shapes_of_' + KIND_OTHER] = {
    'entries': len(_oth), 'one_word': sum(1 for x in _oth if len(_tok(x)) == 1), 'with_a_digit': sum(1 for x in _oth if re.search(r'\d', x)),
    'with_an_ampersand': sum(1 for x in _oth if '&' in x),
    'reading': 'one_word: the name is one token; with_a_digit: any digit in the name; with_an_ampersand: an & in the name. Counts of entries; an entry can be in more than one'}
if deeds['named']['shapes_of_' + KIND_OTHER]['entries'] != deeds['named']['by_kind'][KIND_OTHER]:
    raise SystemExit('the shape count does not cover every named entry of that kind')

# ══ King County tax account attention lines ═══════════════════════════════════════════════════════════════════════════════
acct_member = zipfile.ZipFile(f'{KC}/Real Property Account.zip').namelist()[0]
a_rows = a_with = 0
a_parcels, a_keys, a_lead = set(), set(), collections.Counter()
a_raw = set()                          # v2: read only for the screen count; never written out
for r in zrows('Real Property Account', acct_member):
    if pin(r) not in roster:
        continue
    a_rows += 1
    t = ' '.join(r['AttnLine'].split())
    if t:
        a_with += 1
        a_parcels.add(pin(r)); a_keys.add(name_key(t)); a_raw.add(t)
        u = t.upper()
        a_lead['begins_care_of' if re.match(r'^(C/O|C/0|%)', u) else 'begins_attn' if re.match(r'^(ATTN|ATT:|ATTENTION)', u) else 'other'] += 1
attn = {'file_member': acct_member, 'roster_account_rows': a_rows, 'rows_with_an_attention_line': a_with, 'rows_blank': a_rows - a_with,
        'parcels_with_an_attention_line': len(a_parcels), 'distinct_line_keys': len(a_keys), 'line_keys_sha256_16': h16(a_keys), 'by_lead': dict(a_lead)}

# ══ Seattle registered property contacts ═══════════════════════════════════════════════════════════════════════════════════
rr = rr_with = 0
rr_keys, rr_status = collections.Counter(), collections.Counter()
rr_raw = set()                         # v2: read only for the screen count; never written out
with open(RRIO, newline='', encoding='utf-8') as fh:
    for r in csv.DictReader(fh):
        rr += 1
        t = ' '.join((r['propertycontactname'] or '').split())
        if t:
            rr_with += 1
            rr_keys[name_key(t)] += 1; rr_status[(r['statuscurrent'] or '').strip() or '(blank)'] += 1; rr_raw.add(t)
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
    # v2: one participant ID can be listed with an individual on both sides; the records are per side, the entity is the participant ID
    blk['distinct_participant_ids_both_sides'] = len({ident(p.get(pid)) for side, (pid, full, _t, _o) in SIDES.items() for p in sp if txt(p.get(full))})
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

# ══ v2: the screen list, and the name strings two files share ══════════════════════════════════════════════════════════════════
TENANT_CAT, CARRIED_CATS = 'MHU Use Only - MH Tenant', ('Residential Landlord', 'MHU Use Only - MH landlord', 'Mortgage Lending')
norm = lambda v: ' '.join((v or '').lower().split())
t_rows, t_names, c_names = 0, set(), set()
with open(AG, newline='', encoding='utf-8') as fh:
    for r in csv.DictReader(fh):
        c = r['businesscategory'].strip()
        if c == TENANT_CAT:
            t_rows += 1
            if norm(r['business']):
                t_names.add(norm(r['business']))
        elif c in CARRIED_CATS and norm(r['business']):
            c_names.add(norm(r['business']))
screen = sorted(t_names - c_names)
ST = 'WA'
wa_props = [p for p in props if txt(p.get('state_code')) == ST]
wa_sam = [r for r in hud_ind if r['State / Province'] == ST and not MARK.search(own_text(r))]
wa_named_def = set()
for ln in lines[1:]:
    raw = ln.rstrip('\r')
    if raw and hashlib.sha256(raw.encode('utf-8')).hexdigest()[:16] in court_named[ST]:
        p = raw.split('\t')
        if len(p) != len(H):
            p = next(csv.reader([raw], delimiter='\t', quotechar='"'))
        wa_named_def.add(dict(zip(H, p))['DEF'])
sources = {
    'king_county_deed_parties_named': named_raw, 'king_county_attention_lines': a_raw, 'seattle_registered_property_contacts': rr_raw,
    'hud_individuals': {txt(p.get(full)) for p in wa_props for (_, full, _, _) in SIDES.values() if txt(p.get(full))},
    'sam_hud_excluded_individuals': {' '.join(v for v in (r['Name'], r['Prefix'], r['First'], r['Middle'], r['Last'], r['Suffix']) if v.strip()) for r in wa_sam}
                                    | {f"{r['First']} {r['Last']}" for r in wa_sam} | {f"{r['Last']} {r['First']}" for r in wa_sam},
    'federal_court_named_defendants': wa_named_def}
wb = lambda n, t: n in t and re.search(r'(?<![a-z])' + re.escape(n) + r'(?![a-z])', t) is not None
shared = {src: sorted(n for n in screen if any(wb(n, norm(v)) for v in vals)) for src, vals in sources.items()}
shared_any = sorted({n for v in shared.values() for n in v})

# Every string of the screen list, read the way the shared name check reads (anywhere inside the text, not only as whole words), against the
# names each source publishes: case ignored, runs of spaces read as one. A string inside a longer word is another name; it is counted apart.
src_norm = {src: {norm(v) for v in vals if norm(v)} for src, vals in sources.items()}


def inside(strings):
    whole, part, by_src = set(), set(), {}
    for src, vals in src_norm.items():
        w = {n for n in strings if any(wb(n, v) for v in vals)}
        a = {n for n in strings if any(n in v for v in vals)}
        whole |= w; part |= a - w
        by_src[src] = {'as_whole_words': len(w), 'only_inside_a_longer_word': len(a - w)}
    part -= whole
    return whole, part, by_src


ag_whole, ag_part, ag_by = inside(screen)
# the court half of the screen: first-listed party names on Washington's rows that the organization rule refuses, of 2 or more tokens and
# 8 or more characters, less the first-listed defendants the court rule names
c_fields, c_keys = collections.Counter(), collections.defaultdict(set)
for ln in lines[1:]:
    raw = ln.rstrip('\r')
    if not raw:
        continue
    p_ = raw.split('\t')
    if len(p_) != len(H):
        p_ = next(csv.reader([raw], delimiter='\t', quotechar='"'))
    r = dict(zip(H, p_))
    if DIST[r['DISTRICT']] != ST:
        continue
    for side, v in (('plaintiff', r['PLT']), ('defendant', r['DEF'])):
        k = court_key(v)
        if k and not court_org(v):
            long_ = len(k.split()) >= 2 and len(k) >= 8
            c_fields[f"{side}_{'of_2_or_more_tokens_and_8_or_more_characters' if long_ else 'shorter'}"] += 1
            if long_:
                c_keys[k.lower()].add(side)
named_keys = {court_key(v).lower() for v in wa_named_def}
c_screen = sorted(set(c_keys) - named_keys)
c_whole, c_part, c_by = inside(c_screen)
side_of = lambda ns_: {sd: sum(1 for n in ns_ if sd in c_keys[n]) for sd in ('plaintiff', 'defendant')}
inside_out = {
    'rule': ('case ignored and runs of spaces read as one, the string occurs anywhere inside a name the source publishes: as whole words, or only as part of '
             'a longer word (another name). The shared name check reads the same way, so each of these is an occurrence it must set aside by the field it is in.'),
    'sources_read': sorted(src_norm),
    'attorney_general_tenant_category': {'strings': len(screen), 'inside_a_name': len(ag_whole | ag_part), 'as_whole_words': len(ag_whole),
                                         'only_inside_a_longer_word': len(ag_part), 'by_source': ag_by},
    'federal_court_refused_first_listed_names': {
        'state': ST, 'refused_first_listed_fields': srt(c_fields), 'distinct_names_of_2_or_more_tokens_and_8_or_more_characters': len(c_keys),
        'of_which_first_listed_defendants_the_court_rule_names': len(set(c_keys) & named_keys), 'named_defendant_name_keys': len(named_keys),
        'strings': len(c_screen), 'strings_sha256_16': None, 'inside_a_name': len(c_whole | c_part), 'as_whole_words': len(c_whole),
        'only_inside_a_longer_word': len(c_part), 'inside_a_name_by_side': side_of(c_whole | c_part), 'as_whole_words_by_side': side_of(c_whole),
        'by_source': c_by}}
del inside_out['federal_court_refused_first_listed_names']['strings_sha256_16']   # no fingerprint of a short list of names is written
screen_out = {'attorney_general_tenant_category': TENANT_CAT, 'rows_in_that_category': t_rows, 'distinct_names_in_it': len(t_names),
              'of_which_also_the_business_in_a_carried_category': len(t_names & c_names), 'names_found_only_there': len(screen),
              'names_found_only_there_sha256_16': h16(screen),
              'strings_a_names_source_also_publishes': {'value': len(shared_any), 'by_source': {k: len(v) for k, v in shared.items()},
                                                        'seattle_registrations_with_such_a_contact_name': sum(
                                                            1 for t in [' '.join((r['propertycontactname'] or '').split()) for r in csv.DictReader(open(RRIO, newline='', encoding='utf-8'))]
                                                            if t and any(wb(n, norm(t)) for n in screen))},
              'screen_strings_inside_a_name_a_names_source_publishes': inside_out,
              'rule': 'for strings_a_names_source_also_publishes, a name string counts where it occurs as whole words, case ignored, inside a name the source publishes'}

sha = lambda path: hashlib.sha256(open(path, 'rb').read()).hexdigest()
out = {'recount': 'housing names layer v2', 'county_fips': FIPS, 'attorney_general_file': sha(AG), 'screen_list_and_shared_name_strings': screen_out,
       'sources': {'king_county': {n: sha(f'{KC}/{n}.zip') for n in ('Apartment Complex', 'Parcel', 'Real Property Account', 'Real Property Sales', 'Lookup')},
                   'hud_mf_properties': sha(PROPS), 'seattle_rrio': sha(RRIO), 'sam_exclusions_zip': sha(SAMZ), 'fjc_443': sha(FJC)},
       'king_county_deeds': deeds, 'king_county_attention_lines': attn, 'seattle_property_contacts': rrio,
       'hud_individuals': {'all_states': hud_tot, 'by_state': hud_people},
       'sam_hud_excluded_individuals': sam_people,
       'federal_court_individual_defendants': {'all_states': court_tot, 'by_state': court_out}}
open(OUT, 'w', encoding='utf-8').write(json.dumps(out, indent=1, ensure_ascii=False) + '\n')
print(json.dumps({'deeds_named': deeds['named']['value'], 'deeds_counted': deeds['counted_not_named']['value'], 'attn': a_with, 'rrio': rr_with,
                  'hud': hud_tot, 'sam': {k: v for k, v in sam_people.items() if k != 'by_state'}, 'court': court_tot}, indent=1))
