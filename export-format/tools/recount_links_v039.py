#!/usr/bin/env python3
"""Recount for WA key v0.39 (link visibility with standardized streets: Alexander 2026-12-21 09:19 UTC and his 12:15 UTC
"Yes, standardize streets"; Prism key explorer-link-visibility v0.4, rules V02 and V02b).

Shares no code with the builder. Reads the Atlas deliveries and the raw CMS files and says, for every name-matched
money / 990 / personal-donation record, whether the address the source lists equals an address CMS lists for the
CMS node the record is tied to.

usage: recount_links_v039.py CMS_DIR PROJECT_FILES OUT_JSON PREVIOUS_BUNDLE_DIR
Address equal (Prism key V02): street line and 5-digit ZIP both equal after normalizing (uppercase, punctuation to
spaces, runs of spaces to one; suffix and unit words left as written), OR a PO box number and 5-digit ZIP both equal.
City and state, or ZIP alone, is not an address.
Standardized (V02b), tried only where the streets are not equal as written: ZIP5 equal, the leading street number equal
as written, and the rest equal after: dropping a secondary unit and its value after the street (SUITE, STE, APT, UNIT,
BLDG, FL, FLOOR, RM, ROOM, DEPT, #), the suffix to its USPS Pub 28 C1 abbreviation (tools/usps_pub28_c1_suffixes.json),
directional words to letters, FIRST..TENTH to 1ST..10TH. Nothing else. The name is never standardized.
"""
import csv, json, re, sys, collections, gzip, os
CMS, PF, OUT, PREV = sys.argv[1:5]
csv.field_size_limit(10**9)
def nstreet(s): return re.sub(r'\s+', ' ', re.sub(r'[^A-Z0-9]+', ' ', (s or '').upper())).strip()
def zip5(z):
    z = re.sub(r'\D', '', z or ''); return z[:5] if len(z) >= 5 else ''
def pobox(s):
    m = re.search(r'\bP\s*O\s*BOX\s*(\d+)\b|\bPOST OFFICE BOX\s*(\d+)\b|^BOX\s*(\d+)\b', nstreet(s)); return next((g for g in m.groups() if g), '') if m else ''
C1 = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'usps_pub28_c1_suffixes.json')))['suffixes']
UNITS = {'SUITE', 'STE', 'APT', 'UNIT', 'BLDG', 'FL', 'FLOOR', 'RM', 'ROOM', 'DEPT', '#'}
DIRS = {'NORTH': 'N', 'SOUTH': 'S', 'EAST': 'E', 'WEST': 'W', 'NORTHEAST': 'NE', 'NORTHWEST': 'NW', 'SOUTHEAST': 'SE', 'SOUTHWEST': 'SW'}
ORDS = dict(zip('FIRST SECOND THIRD FOURTH FIFTH SIXTH SEVENTH EIGHTH NINTH TENTH'.split(), '1ST 2ND 3RD 4TH 5TH 6TH 7TH 8TH 9TH 10TH'.split()))
steps_used = collections.Counter()
def std_street(s, note=None):
    """(street number as written, standardized remainder) or None when the line has no leading number."""
    t = re.sub(r'[^A-Z0-9#]+', ' ', (s or '').upper()).replace('#', ' # ').split()
    if not t or not re.match(r'\d', t[0]): return None
    rest, i = [], 1
    while i < len(t):
        if t[i] in UNITS and len(rest) >= 1:
            if note is not None: note.append('unit dropped: ' + ' '.join(t[i:i + (3 if t[i] != '#' and i + 1 < len(t) and t[i + 1] == '#' else 2)]))
            i += 1
            if i < len(t) and t[i] == '#' and t[i - 1] != '#': i += 1
            i += 1; continue
        if t[i] != '#': rest.append(t[i])
        i += 1
    for j, w in enumerate(rest):
        if w in DIRS:
            if note is not None: note.append(f'directional {w} -> {DIRS[w]}')
            rest[j] = DIRS[w]
        elif w in ORDS:
            if note is not None: note.append(f'ordinal {w} -> {ORDS[w]}')
            rest[j] = ORDS[w]
    k = len(rest) - 1
    if k >= 1 and rest[k] in DIRS.values(): k -= 1
    if k >= 1 and rest[k] in C1 and C1[rest[k]] != rest[k]:
        if note is not None: note.append(f'suffix {rest[k]} -> {C1[rest[k]]}')
        rest[k] = C1[rest[k]]
    return t[0], ' '.join(rest)
def same_addr(a_street, a_zip, b_street, b_zip, std=False):
    za, zb = zip5(a_zip), zip5(b_zip)
    if not za or za != zb: return ''
    pa, pb = pobox(a_street), pobox(b_street)
    if pa and pa == pb: return 'po_box_and_zip'
    sa, sb = nstreet(a_street), nstreet(b_street)
    if sa and sa == sb and not pa and not pb: return 'street_and_zip'
    if std and not pa and not pb:
        na, nb = [], []; x, y = std_street(a_street, na), std_street(b_street, nb)
        if x and y and x == y and x[1]:
            for n_ in na + nb: steps_used[n_.split(':')[0] if n_.startswith('unit') else n_] += 1
            return 'street_and_zip_standardized'
    return ''
# CMS-listed addresses per node
addr = collections.defaultdict(set)     # node -> {(street, zip, where)}
enr_ccn = {}
for r in csv.DictReader(open(f'{CMS}/SNF_Enrollments_2026.11.12.csv', encoding='latin-1')):
    a = (r['ADDRESS LINE 1'], r['ZIP CODE'])
    addr['cms_enrollment:' + r['ENROLLMENT ID']].add(a + ('SNF enrollment file, ADDRESS LINE 1 / ZIP CODE',))
    addr['cms_associate:' + r['ASSOCIATE ID']].add(a + ('SNF enrollment file, ADDRESS LINE 1 / ZIP CODE (the enrollment of this associate ID)',))
    enr_ccn[r['ENROLLMENT ID']] = r['CCN']
for r in csv.DictReader(open(f'{CMS}/SNF_All_Owners_2026.11.12.csv', encoding='latin-1')):
    if r['ADDRESS LINE 1 - OWNER'].strip():
        addr['cms_associate:' + r['ASSOCIATE ID - OWNER']].add((r['ADDRESS LINE 1 - OWNER'], r['ZIP CODE - OWNER'], 'SNF all-owners file, ADDRESS LINE 1 - OWNER / ZIP CODE - OWNER'))
prov = {}
for r in csv.DictReader(open(f'{CMS}/NH_ProviderInfo_Nov2026.csv', encoding='utf-8-sig')):
    prov[r['CMS Certification Number (CCN)']] = (r['Provider Address'], r['ZIP Code'])
for e, c in enr_ccn.items():
    if c[:6] in prov: addr['cms_enrollment:' + e].add(prov[c[:6]] + ('provider information file, Provider Address / ZIP Code (the home on this enrollment)',))
def weigh(street, zp, nodes):
    # as written first, across every address CMS lists for these nodes; the standardized comparison only if none is equal as written
    for std in (False, True):
        for n in nodes:
            for (s, z, w) in sorted(addr.get(n, ())):
                k = same_addr(street, zp, s, z, std)
                if k: return k, n, s, z, w
    return '', '', '', '', ''
nodes_of = lambda s: [x for x in re.split(r'[;|, ]+', s or '') if x]
out = {}
# 1. organization money records (WA PDC contributions, lobbying, 9 FEC rows)
M = list(csv.DictReader(open(f'{PF}/atlas-money-influence/v4/wa-stack-org-pdc-and-variant-matches-with-address.csv', encoding='utf-8')))
c = collections.Counter(); ids = []
for r in M:
    if r['dataset'] == 'lobby_agent_employers' or not r['source_address_street'].strip():
        c['no_source_address' if r['dataset'] != 'lobby_agent_employers' else 'firm_address_not_the_organization'] += 1; continue
    k = weigh(r['source_address_street'], r['source_address_zip'], nodes_of(r['cms_nodes']))
    ne = nstreet(r['name_as_source_lists']) == nstreet(r['name_as_cms_lists'])
    if not ne: c['name_differs_after_normalizing'] += 1
    c[(k[0] if ne else 'address_only') if k[0] else 'name_only'] += 1
    if k[0] and ne: ids.append([r['dataset'], r['record_id'], k[0]])
out['money_org'] = {'records': len(M), 'by_result': dict(sorted(c.items())), 'public_under_V02': sum(1 for i in ids if i[2] != 'street_and_zip_standardized'), 'public_under_V02b': sum(1 for i in ids if i[2] == 'street_and_zip_standardized'), 'distinct_names_public': len({r['name_as_cms_lists'] for r in M if any(i[1] == r['record_id'] and i[0] == r['dataset'] for i in ids)}), 'public_ids': sorted(ids)}
# 2. nonprofit 990 filings (IRS master-file mailing address by EIN)
N = list(csv.DictReader(open(f'{PF}/atlas-nonprofit-990/v2/wa-stack-nonprofit-990-filings-with-address.csv', encoding='utf-8')))
c = collections.Counter(); eins = {}
for r in N:
    k = weigh(r['irs_bmf_street'], r['irs_bmf_zip'], nodes_of(r['cms_nodes']))
    ne = nstreet(r['irs_name']) == nstreet(r['cms_name'])
    if not ne: c['name_differs_after_normalizing'] += 1
    res = (k[0] if ne else 'address_only') if k[0] else 'name_only'
    c[res] += 1
    eins.setdefault(r['ein'] + '|' + r['cms_name'], res)
    if eins[r['ein'] + '|' + r['cms_name']] != res: c['same_ein_and_name_judged_two_ways'] += 1
out['nonprofit_990'] = {'filings': len(N), 'by_result': dict(sorted(c.items())), 'public_under_V02': sum(v for a, v in c.items() if a in ('street_and_zip', 'po_box_and_zip')), 'public_under_V02b': c['street_and_zip_standardized'], 'eins': len({e.split('|')[0] for e in eins}), 'eins_public': len({e.split('|')[0] for e, v in eins.items() if v in ('street_and_zip', 'po_box_and_zip', 'street_and_zip_standardized')}), 'ein_and_cms_name_by_result': dict(sorted(eins.items()))}
# 3. personal donations by people CMS lists (rows with a tie are carried; name-only rows are counted, not carried)
def tie_class(t):
    if 'street_and_zip_equal' in t: return 'street_and_zip'
    if 'employer_equals' in t: return 'employer_equals'
    if 'employer_contains' in t: return 'employer_contains'
    if 'zip_equals' in t: return 'zip_only'
    return 'name_only'
P = list(csv.DictReader(open(f'{PF}/atlas-owner-individual-donations/wa-v1/wa-pdc-all-name-matches.csv', encoding='utf-8')))
F = list(csv.DictReader(open(f'{PF}/atlas-owner-individual-donations/wa-v1/fec-matches-with-employer-or-zip-tie.csv', encoding='utf-8')))
fall = sum(1 for _ in csv.DictReader(gzip.open(f'{PF}/atlas-owner-individual-donations/wa-v1/fec-all-name-matches.csv.gz', 'rt', encoding='utf-8')))
pc = collections.Counter(tie_class(r['tie']) for r in P); fc = collections.Counter(tie_class(r['tie']) for r in F)
pt = [r for r in P if tie_class(r['tie']) != 'name_only']
out['personal_donations'] = {
    'pdc_rows_all': len(P), 'pdc_by_tie': dict(sorted(pc.items())), 'pdc_rows_carried': len(pt), 'pdc_people_carried': len({r['cms_associate_id_owner'] for r in pt}),
    'pdc_public_under_V02': pc['street_and_zip'], 'pdc_public_people': len({r['cms_associate_id_owner'] for r in P if tie_class(r['tie']) == 'street_and_zip'}),
    'fec_rows_all': fall, 'fec_by_tie': dict(sorted(fc.items())), 'fec_rows_carried': len(F), 'fec_people_carried': len({r['cms_associate_id_owner'] for r in F}),
    'fec_public_under_V02': 0, 'fec_name_only_not_carried': fall - len(F), 'pdc_name_only_not_carried': pc['name_only'],
    'pdc_same_name_more_than_one_cms_person_rows_carried': sum(1 for r in pt if r['cms_same_name_person_count'] not in ('', '1')),
    'fec_same_name_more_than_one_cms_person_rows_carried': sum(1 for r in F if r['cms_same_name_person_count'] not in ('', '1'))}
# 3b. the personal-donation street-and-ZIP ties, rechecked here from the raw CMS files (not taken from Atlas's tie column)
pe = collections.defaultdict(set)   # person associate id -> enrollment ids
oe = collections.defaultdict(set)   # enrollment id -> organization owner associate ids
for r in csv.DictReader(open(f'{CMS}/SNF_All_Owners_2026.11.12.csv', encoding='latin-1')):
    if r['TYPE - OWNER'] == 'I': pe[r['ASSOCIATE ID - OWNER']].add(r['ENROLLMENT ID'])
    else: oe[r['ENROLLMENT ID']].add(r['ASSOCIATE ID - OWNER'])
def person_nodes(aid):
    n = []
    for e in sorted(pe.get(aid, ())):
        n.append('cms_enrollment:' + e); n += ['cms_associate:' + o for o in sorted(oe.get(e, ()))]
    return n
def pname(s): return nstreet(s)
v02 = []
for r in P:
    k = weigh(r['contributor_address'], r['contributor_zip'], person_nodes(r['cms_associate_id_owner']))
    if k[0] and pname(r['contributor_name']).startswith(pname(r['cms_last'] + ' ' + r['cms_first'])): v02.append([r['record_id'], r['cms_associate_id_owner'], k[0], k[1]])
out['personal_donations']['pdc_public_under_V02_rechecked_from_cms_files'] = sum(1 for x in v02 if x[2] != 'street_and_zip_standardized')
out['personal_donations']['pdc_public_under_V02b'] = sorted([x[0], x[1], next(tie_class(r['tie']) for r in P if r['record_id'] == x[0] and r['cms_associate_id_owner'] == x[1])] for x in v02 if x[2] == 'street_and_zip_standardized')
out['personal_donations']['pdc_public_record_ids'] = sorted(x[0] for x in v02 if x[2] != 'street_and_zip_standardized')
_asw = {x[0] for x in v02 if x[2] != 'street_and_zip_standardized'}
out['personal_donations']['pdc_atlas_street_tie_rows_not_confirmed_here'] = sorted(set(r['record_id'] for r in P if tie_class(r['tie']) == 'street_and_zip') - _asw)
out['personal_donations']['pdc_rows_confirmed_here_without_atlas_street_tie'] = sorted(_asw - set(r['record_id'] for r in P if tie_class(r['tie']) == 'street_and_zip'))
# 4. spine rows expected in the new bundle, from the previous bundle's spine and the results above
R = json.load(open(os.path.join(PREV, 'data', 'records.json'), encoding='utf-8')); rx = {r['record_id']: r for r in R}
S = json.load(open(os.path.join(PREV, 'data', 'spine.json'), encoding='utf-8'))
roster = {r['entity_id'] for r in R if r['stream'] == 'cms_provider_info'}
pub = {(d, i) for d, i, k in out['money_org']['public_ids']}
einpub = {e for e, v in out['nonprofit_990']['ein_and_cms_name_by_result'].items() if v in ('street_and_zip', 'po_box_and_zip', 'street_and_zip_standardized')}
cc = collections.Counter(); kinds = collections.Counter(); homes_pub = set()
m4 = {(r['dataset'], r['record_id'], r['name_as_cms_lists']): r for r in M}
KSN = {'cms_pecos_associate_id': 'cms_associate', 'cms_pecos_enrollment_id': 'cms_enrollment', 'cms_affiliation_entity_id': 'cms_affiliation'}
for s_ in S:
    r = rx[s_['record_id']]; f = r['fields']; st = r['stream']
    if st == 'atlas_money_v3':
        # judged per row: the address must equal one CMS lists for the node this row is keyed on (a record can name two nodes with the same name)
        a_ = m4[(f['dataset'], f['record_id'], f['name_as_cms_lists'])]
        kk = weigh(a_['source_address_street'], a_['source_address_zip'], [KSN[s_['key_system']] + ':' + s_['key_value']])[0] if (a_['dataset'] != 'lobby_agent_employers' and a_['source_address_street'].strip()) else ''
        v = 'public' if kk else 'admin'; kinds[(s_['spine_id'], st, kk or 'name_only')] += 1
    elif st == 'atlas_990':
        v = 'public' if (f['ein'] + '|' + f['cms_name']) in einpub else 'admin'; kinds[(s_['spine_id'], st, out['nonprofit_990']['ein_and_cms_name_by_result'][f['ein'] + '|' + f['cms_name']])] += 1
    elif st == 'atlas_org_name_match': v = s_['visibility']
    else: continue
    cc[(s_['spine_id'], st, v)] += 1
    if v == 'public' and s_['spine_id'] == 'money_influence': homes_pub.add(s_['entity_id'])
_v02k = {(x[0], x[1]) for x in v02}
extra = [r for r in P if tie_class(r['tie']) == 'name_only' and (r['record_id'], r['cms_associate_id_owner']) in _v02k]
out['personal_donations']['pdc_rows_public_here_that_atlas_marked_name_only'] = len(extra)
pt = pt + extra
lead_rows = [r for r in pt + F if r['tie_ccn'][:6] in roster or (r in extra)]
lead_pub = sum(1 for r in pt if (r['record_id'], r['cms_associate_id_owner']) in _v02k)
out['personal_donations']['pdc_rows_carried_with_public'] = len(pt)
prev = collections.Counter(s_['spine_id'] for s_ in S)
src_mi = sum(v for k, v in cc.items() if k[0] == 'money_influence'); src_ow = sum(v for k, v in cc.items() if k[0] == 'ownership')
out['spine_rows_expected'] = {
    'source_rows_by_spine_stream_visibility': {'|'.join(k): v for k, v in sorted(cc.items())},
    'source_rows_by_spine_stream_result': {'|'.join(k): v for k, v in sorted(kinds.items())},
    'standardizing_steps_that_decided_a_match': dict(sorted(steps_used.items())),
    'rows_moving_admin_to_public': sum(v for k, v in cc.items() if k[2] == 'public' and k[1] != 'atlas_org_name_match'),
    'rows_staying_admin_name_only': sum(v for k, v in cc.items() if k[2] == 'admin'),
    'match_records': src_mi + src_ow, 'match_rows_added': src_mi + src_ow,
    'donation_lead_records': len(pt) + len(F), 'donation_lead_rows': len(lead_rows), 'donation_lead_rows_public': lead_pub, 'donation_leads_tied_to_a_ccn_outside_the_roster': len(pt) + len(F) - len(lead_rows),
    'money_influence_rows': [prev['money_influence'], prev['money_influence'] + src_mi + len(lead_rows)],
    'ownership_rows': [prev['ownership'], prev['ownership'] + src_ow],
    'spine_rows_total': [len(S), len(S) + src_mi + src_ow + len(lead_rows)],
    'homes_reached_by_public_money_influence_source_rows': len(homes_pub)}
json.dump(out, open(OUT, 'w'), indent=1)
print(json.dumps({k: {a: b for a, b in v.items() if a not in ('public_ids',)} for k, v in out.items()}, indent=1))
