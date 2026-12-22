#!/usr/bin/env python3
"""County land-and-owners checks for the Washington housing grader (key v0.6 on: King County, county FIPS 53033).

Written 2026-12-21, after WA_HOUSING_BUNDLE_KEY_v0.6.json was committed (atlas e7eba5c) and after the first fifth-version build,
which matched all 42 key totals and all 12 county stream counts before any line of this file existed. grade_housing_key.py calls
run() when the key holds 'decided_king_county'. Every expected value is read from the key given; nothing here is typed in from a build.

What it grades
  KC_STREAMS       records and distinct entities of each county stream equal the key's streams_v0_6.expected_counts
  KC_FINGERPRINTS  every *_sha256_16 the key puts on totals T31 to T42, recomputed from the sealed records
                   (sha256 of the sorted items joined by a newline, first 16 hex: the recount's rule)
  KC_FINDINGS      findings f14 to f22: units, rows, parcels and the other counts beside the value, each also recounted from the finding's own
                   records; count unit; visibility reason; every fingerprint; the not-shown items the key's notes require
  KC_BULK_ROWS     the bulk-sale table rows (one per sale, the price once) rebuilt from the sealed sale records: first row and fingerprint
  KC_LATEST        each latest deed record is the latest sale record of its parcel left after the set-aside rule (also trap X34)
  KC_LAW           the eight law passages and the county's own definitions, quoted as the key gives them and checked against their files
  KC_GRID          the property grid's King County cell: 56 properties, values = county FIPS + parcel number from the match records,
                   a blank reason everywhere else
  KC_SYN           the synopsis section 'King County land and owners' and the two glance numbers
  KC_ENT           the nine entity tables of tables_v0_6, in the editions that print them (needs both editions)
  KC_TITLES        the nine page titles and their order after the earlier pages (needs both editions)
  X32 to X45       the fourteen traps

Readings, fixed here before any fifth-version bundle was graded with this file
  * 'A King County line' (X33, X37, X38, X40) is a line of the county layer: the text of totals T31 to T42, the statements, not-shown
    items and label rules of f14 to f22, the county gaps, the county sections of reports 00, 01 and 02, any report line citing a
    county finding, record or gap, and in an edition the nine finding pages, the T31 to T42 rows, the synopsis section and the
    county gaps. It is not every line that mentions King County: the key's own restated owner-portfolio sentence says holdings of
    'the same owners' outside HUD programs are not shown, and that sentence is about HUD owner IDs.
  * X45: a line that says county parcel, deed, sale or land records were not reached, not held, not pulled or not in this source
    passes when it says 'other 38' (which names King County as the exception) or names King County and 38. The key's own first
    gap item reads 'Parcels, tax accounts and sales of the other 38 Washington counties: not held'.
  * X39 has a sealed part and a raw part. Sealed: a complex of fewer than 5 units carries no name. Raw (option --kc <folder with the
    county's zip files>): (A) the kept buyer and seller parties of every sealed sale row equal what the key's organization rule
    keeps from the county's row, and the not-carried counts equal what it refuses; (B) every text value in a county record and
    every county entity name is a number, date or code, a county lookup word, or one of the values the key lets through (kept
    parties, complex names of 5 or more units, park names, complex addresses, district names); (C) refused parties, attention
    lines, mailing addresses (address line + city/state) and withheld complex names, each of 2 or more words, are looked for as whole
    upper-case word runs in every report, every edition and every sealed data file other than records.json. A run found is not
    counted when the same words are part of a value the key lets through, or part of a record of another government file in the
    bundle (HUD, SAM, the courts, Seattle, the Attorney General, CFPB), which is where that text comes from, or when they are the
    end of one value and the start of another value of one such record (the editions print "property name (city)" side by side).
    One-word parties are covered by (A) and (B) only. Without --kc, X39 is not graded.
  * X42: the distress page prints no entity table and none of its sales' excise numbers, in both editions and in report 02.
  * Counts tables in an edition are read by their data-part and data-k attributes, entity tables by data-finding and data-rows.
Nothing found is ever printed by name: details give counts and places only.

Key v0.7 (people a government record names, 2026-12-21). Where the key given holds 'decided_names', five readings follow the key's own
restated items (restated_from_v0_6); with key v0.6 every line reads as before. They were written after the first sixth-version build,
which the v0.6 readings could not grade:
  * KC_FINDINGS: the corporate-affiliate finding's not-shown item on people no longer says 'counted, never named'; it must say those the
    deed rule reaches are named and the others counted (words 'deed rule' and 'counted').
  * KC_SYN: the v0.6 phrase 'never named' is met by the names section's line on tenants, residents, complainants and applicants
    (key item SYNOPSIS_AND_REPORT_WORDING), so it is looked for in the county section or in that section.
  * KC_TITLES: the two name-group pages the key adds (packet_format.v0_7) follow the county pages, so they are not 'earlier pages'.
  * X41: a named deed party's entity is county_deed_party:<FIPS>:<excise tax number>:<parcel>:<B or S><position> (ids_v0_7).
  * X39, as restated: (B) complex names are let through for every complex, the entity of a person-name group is read by the names checks
    (its text is a named deed party), and the number of complexes under 5 units that carry a name must equal T50's count instead of 0;
    (C) the refused parties looked for are those no county_deed_party_named record carries (the entries the deed rule does not reach),
    attention lines and small-complex names are no longer looked for (they are carried), and mailing addresses still are.
"""
import collections, hashlib, html as _html, json, os, re

def _rd(p):   # a sealed file's text; a compact .gz file is opened, so no screen passes it unread
    import gzip
    return (gzip.open(p, 'rt', encoding='utf-8', errors='replace') if p.endswith('.gz') else open(p, encoding='utf-8', errors='replace')).read()

def h16(ids):
    return hashlib.sha256('\n'.join(sorted(set(ids))).encode('utf-8')).hexdigest()[:16]


def name_key(s):
    s = (s or '').strip().upper()
    s = re.sub(r'\b([A-Z])\.(?=[A-Z]\.)', r'\1', s)
    s = s.replace('.', ' ').replace(',', ' ')
    return ' '.join(s.split())


flat = lambda s: ' '.join(re.sub(r'[^A-Z0-9 ]', ' ', str(s or '').upper()).split())
SET_ASIDE = {'24', '33', '37', '42', '43'}


def _sentences(t):
    return [x for x in re.split(r'(?<=[.!?])\s+|\n+', t) if x.strip()]


def _block_text(h):
    h = re.sub(r'</(li|p|td|th|tr|h\d|div|table|ul|ol)>|<br\s*/?>', '\n', h)
    return '\n'.join(' '.join(_html.unescape(re.sub(r'<[^>]+>', ' ', l)).split()) for l in h.split('\n'))


def _upper_runs(text):
    """Runs of consecutive words without a lower-case letter, one text line at a time."""
    for line in text.split('\n'):
        run = []
        for tok in re.split(r'[^A-Za-z0-9]+', line):
            if not tok:
                continue
            if re.search(r'[a-z]', tok):
                if len(run) > 1:
                    yield run
                run = []
            else:
                run.append(tok)
        if len(run) > 1:
            yield run


def _scan(texts, pats, first, maxn=10):
    """Which patterns (space-joined upper-case words) occur as whole word runs in any of the texts."""
    hit = set()
    for t in texts:
        for run in _upper_runs(t):
            L = len(run)
            for i in range(L - 1):
                ns = first.get(run[i])
                if not ns:
                    continue
                for n_ in ns:
                    if i + n_ <= L:
                        k = ' '.join(run[i:i + n_])
                        if k in pats:
                            hit.add(k)
    return hit


def _pat(strings, maxn=10):
    """Patterns of 2 or more words (5 or more letters and digits in all) from raw strings; longer ones are cut to their first maxn words."""
    pats = set()
    for s in strings:
        t = flat(s).split()[:maxn]
        if len(t) >= 2 and sum(len(x) for x in t) >= 5:
            pats.add(' '.join(t))
    first = collections.defaultdict(set)
    for p in pats:
        w = p.split()
        first[w[0]].add(len(w))
    return pats, first


def _ngrams(strings, maxn=10):
    out = set()
    for s in strings:
        t = flat(s).split()
        for i in range(len(t)):
            for n_ in range(2, min(maxn, len(t) - i) + 1):
                out.add(' '.join(t[i:i + n_]))
    return out


def _leaves(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, dict):
        for v in o.values():
            yield from _leaves(v)
    elif isinstance(o, list):
        for v in o:
            yield from _leaves(v)


def run(B, d, rep, man, totals, readable, put, K, src):
    FIPS = re.search(r'county_parcel:(\d{5}):', K['ids_v0_6']['parcel']).group(1)
    ET = {t['id']: t for t in K['expected_totals']}
    KT = [t for t in ET if 'T31' <= t <= 'T42']
    T6 = K['expected_entity_tables']['tables_v0_6']
    KF = {x['definition_id']: x for x in K['expected_findings'] if x['definition_id'] in T6}
    FD = {f['definition_id']: f for f in d['findings']}
    rec = {r['record_id']: r for r in d['records']}
    by = collections.defaultdict(list)
    for r in d['records']:
        by[r['stream']].append(r)
    SC = K['streams_v0_6']['expected_counts']
    CREC = [r for s in SC for r in by.get(s, [])]
    fl = lambda r: r['fields']
    pn = lambda r: r['fields']['parcel_number']

    # ---------------------------------------------------------------- stream counts
    bad = [f"{s} {len(by.get(s, []))}/{len({r['entity_id'] for r in by.get(s, [])})} vs {v['records']}/{v['entities']}" for s, v in SC.items()
           if len(by.get(s, [])) != v['records'] or len({r['entity_id'] for r in by.get(s, [])}) != v['entities']]
    put('KC_STREAMS', not bad, '; '.join(bad[:4]) or f"{len(SC)} county streams hold the key's records and entities")

    # ---------------------------------------------------------------- fingerprints on totals
    cx, mh, sl, ld = by['county_apartment_complex'], by['county_mobile_home_park_parcel'], by['county_sale'], by['county_latest_deed_record']
    bn, tm, hm, lm = by['county_buyer_name_group'], by['county_tax_mail_group'], by['county_hud_address_match'], by['county_lihtc_address_match']
    cm, ma = by['county_seattle_code_address_match'], by['county_mhp_ag_name_match']
    grp = lambda rs, nm: {f"{fl(r)[nm]}:{','.join(sorted(fl(r)['parcel_numbers']))}" for r in rs}
    hrow = lambda r: f"{fl(r)['address_text']}|{fl(r)['zip_text']}|{','.join(sorted(fl(r)['hud_property_ids'], key=int))}|{','.join(sorted(fl(r)['parcel_numbers']))}"
    crow = lambda r: f"{fl(r)['address_text']}|{fl(r)['zip_text']}|{','.join(sorted(fl(r)['seattle_code_recordnums']))}|{','.join(sorted(fl(r)['parcel_numbers']))}"
    FP = {('T31', 'parcel_ids_sha256_16'): h16(pn(r) for r in cx), ('T32', 'parcel_ids_sha256_16'): h16(pn(r) for r in mh),
          ('T36', 'buyer_names_sha256_16'): h16(name_key(x) for r in sl for x in fl(r)['buyer_organizations_as_recorded']),
          ('T36', 'seller_names_sha256_16'): h16(name_key(x) for r in sl for x in fl(r)['seller_organizations_as_recorded']),
          ('T37', 'excise_by_parcel_sha256_16'): h16(f"{pn(r)}:{int(fl(r)['excise_tax_number'])}" for r in ld),
          ('T38', 'names_sha256_16'): h16(fl(r)['name_text'] for r in bn), ('T38', 'group_members_sha256_16'): h16(grp(bn, 'name_text')),
          ('T39', 'group_keys_sha256_16'): h16(fl(r)['group_name'] for r in tm), ('T39', 'group_members_sha256_16'): h16(grp(tm, 'group_name')),
          ('T40', 'hud_property_ids_sha256_16'): h16(x for r in hm for x in fl(r)['hud_property_ids']), ('T40', 'hud_rows_sha256_16'): h16(hrow(r) for r in hm),
          ('T40', 'tax_credit_hud_ids_sha256_16'): h16(x for r in lm for x in fl(r)['lihtc_hud_ids']),
          ('T41', 'parcels_sha256_16'): h16(x for r in cm for x in fl(r)['parcel_numbers']), ('T41', 'code_rows_sha256_16'): h16(crow(r) for r in cm),
          ('T42', 'names_sha256_16'): h16(fl(r)['name_text'] for r in ma)}
    bad, nfp = [], 0
    for tid in KT:
        for k, v in ET[tid].items():
            if k.endswith('_sha256_16'):
                nfp += 1
                if FP.get((tid, k)) != v:
                    bad.append(f'{tid}.{k}' + ('' if (tid, k) in FP else ' (no reading)'))
    put('KC_FINGERPRINTS', not bad and nfp > 0, f'differ: {bad}' if bad else f'{nfp} fingerprints on T31 to T42 recomputed from the sealed records equal the key')

    # ---------------------------------------------------------------- findings f14 to f22
    def sale_rows(excises):
        want = set(excises)
        g = collections.defaultdict(list)
        for r in sl:
            if fl(r)['excise_tax_number'] in want:
                g[fl(r)['excise_tax_number']].append(fl(r))
        out, mixed = [], 0
        for e_ in sorted(g, key=int):
            v = g[e_]
            if len({x['sale_price'] for x in v}) > 1 or len({x['document_date'] for x in v}) > 1:
                mixed += 1
            out.append({'excise_tax_number': e_, 'document_date': v[0]['document_date'], 'sale_price': v[0]['sale_price'], 'roster_parcels': sorted(x['parcel_number'] for x in v),
                        'parcels_on_the_sale_in_the_whole_file': v[0]['parcels_on_the_sale_in_the_whole_file'],
                        'buyer_organizations_as_recorded': sorted({y for x in v for y in x['buyer_organizations_as_recorded']}),
                        'seller_organizations_as_recorded': sorted({y for x in v for y in x['seller_organizations_as_recorded']}),
                        'buyer_parties_not_carried': max(x['buyer_parties_not_carried'] for x in v), 'seller_parties_not_carried': max(x['seller_parties_not_carried'] for x in v)})
        return out, mixed

    NS_KW = {'king_county_apartment_complexes_with_exempt_tax_account': [['which law', '84.14'], ['conditions'], ['taxpayer'], ['no tax amount']],
             'king_county_sales_marked_corporate_affiliates': [['controls'], ['controlling interest', '82.45.010'], ['counted', 'never named']],
             'king_county_bulk_portfolio_sales': [['outside the roster'], ["assessor's"]],
             'king_county_distress_sales': [['who lost'], ['why']],
             'king_county_tax_bills_sent_to_one_address': [['tax agent', 'lender', 'manager']]}
    V07 = 'decided_names' in K
    if V07:
        NS_KW['king_county_sales_marked_corporate_affiliates'] = [['controls'], ['controlling interest', '82.45.010'], ['deed rule', 'counted']]
    fbad = []
    for dfn, kf in KF.items():
        f = FD.get(dfn)
        s_ = dfn.split('.')[-1]
        if not f:
            fbad.append(s_ + ' missing'); continue
        rs = [rec[i] for i in f['record_ids']]
        st = collections.Counter(r['stream'] for r in rs)
        got = {}
        if 'county_apartment_complex' in st:      # f14
            c_ = [r for r in rs if r['stream'] == 'county_apartment_complex']
            got = {'value': len({pn(r) for r in c_}), 'units': sum(fl(r)['units'] for r in c_), 'parcel_ids_sha256_16': h16(pn(r) for r in c_)}
            # every complex named has an exempt account row among the finding's records, and no exempt row is left out
            acc = [r for r in rs if r['stream'] == 'county_tax_account']
            allx = [r for r in by['county_tax_account'] if fl(r)['tax_status_words'] == 'Exempt' and pn(r) in {pn(x) for x in cx}]
            if {pn(r) for r in acc} != {pn(r) for r in c_} or {r['record_id'] for r in acc} != {r['record_id'] for r in allx}:
                fbad.append(s_ + ' exempt account rows do not match the complexes named')
        elif st.get('county_sale'):                # f15 to f17
            got = {'value': len({fl(r)['excise_tax_number'] for r in rs}), 'rows': len(rs), 'parcels': len({pn(r) for r in rs}),
                   'excise_numbers_sha256_16': h16(fl(r)['excise_tax_number'] for r in rs)}
        elif st.get('county_buyer_name_group'):
            got = {'value': len(rs), 'parcels': len({x for r in rs for x in fl(r)['parcel_numbers']}), 'names_sha256_16': h16(fl(r)['name_text'] for r in rs),
                   'group_members_sha256_16': h16(grp(rs, 'name_text'))}
        elif st.get('county_tax_mail_group'):
            got = {'value': len(rs), 'parcels': len({x for r in rs for x in fl(r)['parcel_numbers']}), 'group_keys_sha256_16': h16(fl(r)['group_name'] for r in rs),
                   'group_members_sha256_16': h16(grp(rs, 'group_name'))}
        elif st.get('county_hud_address_match'):
            got = {'value': len(rs), 'hud_properties': len({x for r in rs for x in fl(r)['hud_property_ids']}), 'parcels': len({x for r in rs for x in fl(r)['parcel_numbers']}),
                   'hud_property_ids_sha256_16': h16(x for r in rs for x in fl(r)['hud_property_ids']), 'rows_sha256_16': h16(hrow(r) for r in rs)}
        elif st.get('county_seattle_code_address_match'):
            got = {'value': len(rs), 'code_records': len({x for r in rs for x in fl(r)['seattle_code_recordnums']}), 'parcels': len({x for r in rs for x in fl(r)['parcel_numbers']}),
                   'parcels_sha256_16': h16(x for r in rs for x in fl(r)['parcel_numbers']), 'rows_sha256_16': h16(crow(r) for r in rs)}
        elif st.get('county_mhp_ag_name_match'):
            got = {'value': len(rs), 'parcels': len({x for r in rs for x in fl(r)['parcel_numbers']}), 'complaints': len({x for r in rs for x in fl(r)['ag_complaint_ids']}),
                   'names_sha256_16': h16(fl(r)['name_text'] for r in rs)}
        for k, v in kf.items():
            if k in ('definition_id', 'required_status', 'required_domains', 'required_law', 'statement_must_contain', 'note', 'visibility', 'label', 'count_unit', 'visibility_reason', 'of'):
                continue
            if k not in got:
                fbad.append(f'{s_}.{k} has no reading')
            elif got[k] != v:
                fbad.append(f'{s_}.{k} recounted {got[k]!r} vs key {v!r}')
            if k not in ('value',) and not k.endswith('_sha256_16') and f.get(k) != v:
                fbad.append(f'{s_}.{k} sealed {f.get(k)!r} vs key {v!r}')
        if f['count_unit'] != kf['count_unit']: fbad.append(s_ + ' count unit')
        if 'of' in kf and f.get('of') != kf['of']: fbad.append(s_ + ' of')
        if kf.get('visibility_reason') and f.get('visibility_reason') != kf['visibility_reason']: fbad.append(s_ + ' visibility reason')
        if set(f['domains']) != set(kf['required_domains']): fbad.append(s_ + ' domains')
        ns = ' | '.join(f['not_shown']).lower()
        for kws in NS_KW.get(s_, []):
            if not all(k in ns for k in kws): fbad.append(f'{s_} not-shown lacks {kws}')
    put('KC_FINDINGS', not fbad and len(KF) == 9, '; '.join(fbad[:4]) or '9 county findings: counts, fingerprints and not-shown items equal the key, each recounted from its own records')

    # bulk-sale rows
    f16 = FD.get('export.housing.king_county_bulk_portfolio_sales')
    k16 = T6['export.housing.king_county_bulk_portfolio_sales']
    if f16:
        rows16, mixed = sale_rows(fl(rec[i])['excise_tax_number'] for i in f16['record_ids'])
        ok16 = (len(rows16) == k16['rows'] and rows16 and rows16[0] == k16['first_row'] and not mixed
                and h16(json.dumps(x, sort_keys=True) for x in rows16) == k16['rows_sha256_16'] and f16.get('sales') == rows16)
        put('KC_BULK_ROWS', ok16, f"{len(rows16)} bulk-sale rows rebuilt from the sealed sale records: first row, fingerprint and the finding's own list "
                                  f"{'equal' if ok16 else 'differ from'} the key; sales with two prices or dates on their rows: {mixed}")
    else:
        rows16 = []
        put('KC_BULK_ROWS', False, 'no bulk-sale finding')

    # latest deed record = the latest sale record of the parcel left after the set-aside rule (X34)
    aside = lambda x: bool(set(x['sale_warning_codes']) & SET_ASIDE) or x['sale_reason_code'] == '15'
    best, n_aside = {}, 0
    for r in sl:
        x = fl(r)
        if aside(x):
            n_aside += 1; continue
        k = (x['document_date'], int(x['excise_tax_number']))
        if pn(r) not in best or k > best[pn(r)]:
            best[pn(r)] = k
    lat = {pn(r): (fl(r)['document_date'], int(fl(r)['excise_tax_number'])) for r in ld}
    put('KC_LATEST', lat == best and len(ld) == len(lat), f"{len(lat)} latest deed records; {sum(1 for p in lat if best.get(p) != lat[p]) + len(set(best) - set(lat))} differ from the latest sale record left after the set-aside rule")
    t37 = totals.get('T37', {})
    r01 = rep.get('01-record.md', '')
    t37line = next((l for l in r01.splitlines() if l.startswith('- T37.')), '')
    put('X34', lat == best and n_aside == ET['T37']['split']['rows_set_aside'] == t37.get('split', {}).get('rows_set_aside') and f"{n_aside:,}" in t37line,
        f"{n_aside} sale rows set aside (marks 24, 33, 37, 42, 43 or sale reason Easement); no latest deed record rests on one; T37's line states the number")

    # ---------------------------------------------------------------- law
    qt = {q['quote_id']: q for q in d['quotes']}
    docn = {x['doc_id']: x['file_name'] for x in d['documents']}
    sp = lambda s: ' '.join(s.split())
    lbad = []
    for cite, passage in K['expected_law_text_v0_6']['passages'].items():
        rows = [x for x in d['law'] if x['cite'] == cite]
        if not any(sp(qt[x['quote_id']]['quote_text']) == sp(passage) and qt[x['quote_id']]['checked_against_source'] for x in rows):
            lbad.append(cite)
    for fn, ps in K['expected_law_text_v0_6']['county_definitions_quoted'].items():
        for p in ps:
            if not any(sp(q['quote_text']) == sp(p) and q['checked_against_source'] and docn.get(q['doc_id']) == fn for q in d['quotes']):
                lbad.append(f'{fn}: {p[:30]}')
    l70 = [qt[x['quote_id']]['location'] for x in d['law'] if x['cite'] == 'RCW 42.56.070']
    if not any('(8)' in x and '(9)' in x for x in l70): lbad.append('RCW 42.56.070 subsection note')
    put('KC_LAW', not lbad, f'not quoted as the key gives them: {lbad}' if lbad else '8 law passages and 8 county definitions quoted as the key gives them, each found in its file')

    # ---------------------------------------------------------------- the property grid's county cell
    cvp = os.path.join(B, K['expected_cross_vector']['file'])
    CVR = json.load(open(cvp, encoding='utf-8')) if os.path.exists(cvp) else []
    prows = [x for x in CVR if x['view'] == 'property']
    hp = collections.defaultdict(set)
    hr = collections.defaultdict(set)
    for r in hm:
        for p in fl(r)['hud_property_ids']:
            hp[p] |= {f'{FIPS}:{x}' for x in fl(r)['parcel_numbers']}
            hr[p].add(r['record_id'])
    gbad, nval = [], 0
    for x in prows:
        c = next((c for c in x['cells'] if c['vector'].startswith('shared detail (address') and c['field'].startswith('King County')), None)
        if not c:
            gbad.append(x['property_id'] + ' no cell'); continue
        want = sorted(hp.get(x['property_id'], []))
        if want:
            nval += 1
            if c['value'] != want or set(c['record_ids']) != hr[x['property_id']] or c['visibility'] != 'admin' or any(not re.fullmatch(FIPS + r':\d{10}', v) for v in c['value']):
                gbad.append(x['property_id'] + ' value')
        elif c['value'] is not None or c['record_ids'] or not c.get('blank_reason') or c['blank_reason'].strip().lower() in ('0', 'none'):
            gbad.append(x['property_id'] + ' blank')
    kx = K['expected_cross_vector']['v0_6']
    put('KC_GRID', not gbad and nval == kx['properties_with_king_county_parcel_same_address'] and bool(prows),
        '; '.join(gbad[:4]) or f"{nval} properties carry county FIPS + parcel numbers from their match records; every other row carries a blank reason")

    # ---------------------------------------------------------------- texts: every line, and the county lines
    f12 = {FD[x]['finding_id'][:12] for x in KF if x in FD}
    r12 = {r['record_id'][:12] for r in CREC}
    gk = K['gap_keywords_v0_6']['keywords']
    gtxt = lambda g: (g['required_item'] + ' ' + g['why_required'] + ' ' + ' '.join(g['blocks'] if isinstance(g['blocks'], list) else [g['blocks']])).lower()
    cgaps = [g for g in d['gaps'] if any(all(k in gtxt(g) for k in kws) for kws in gk) or 'excise tax sale file' in g['required_item'].lower()]
    g12 = {g['gap_id'][:12] for g in cgaps}
    ALL, KCL = [], []      # (place, line)
    for tid in KT:
        t = totals.get(tid, {})
        for s in (t.get('what', ''), t.get('rule', '')):
            KCL.append((tid, s))
    for dfn in KF:
        f = FD.get(dfn)
        if f:
            for s in [f['statement']] + list(f['not_shown']) + list(_leaves(f.get('label_rule', {}))):
                KCL.append((dfn.split('.')[-1], s))
    for g in cgaps:
        KCL.append(('gap', g['required_item'] + '. ' + g['why_required']))
    for f in d['findings']:
        for s in [f['statement']] + list(f['not_shown']):
            ALL.append(('findings.json', s))
    for g in d['gaps']:
        ALL.append(('gaps.json', g['required_item'] + '. ' + g['why_required']))
    for t in man['totals']:
        ALL.append(('manifest totals', t.get('what', '') + '. ' + t.get('rule', '')))
    cite_re = re.compile(r'\[(F|R|G):([0-9a-f]{12})\]')
    for fn, text in rep.items():
        inside = False
        for l in text.splitlines():
            if l.startswith('## '):
                h = l[3:]
                inside = ('King County land and owners' in h) or any(h.startswith(x + ' (v') for x in KF)
            ALL.append((fn, l))
            cited = any((k == 'F' and v in f12) or (k == 'R' and v in r12) or (k == 'G' and v in g12) for k, v in cite_re.findall(l))
            if inside or cited or re.match(r'- T(3[1-9]|4[0-2])\. ', l):
                KCL.append((fn, l))
    ED = {}
    for h in readable or []:
        t = open(h, encoding='utf-8').read()
        ED['public' if '<b>Public edition.</b>' in t else 'admin'] = (os.path.basename(h), t)

    def sect(t, start, end):
        i = t.find(start)
        j = t.find(end, i + 1) if end else len(t)
        return t[i:j if j > i else len(t)] if i >= 0 else ''
    PAGE = {}
    for ed, (nm, t) in ED.items():
        for l in _block_text(t).split('\n'):
            if l.strip(): ALL.append((nm, l))
        for dfn in KF:
            pg = sect(t, f"<div class='finding' data-definition='{dfn}'>", "<div class='finding")
            PAGE[(ed, dfn)] = pg
            for l in _block_text(pg).split('\n'):
                if l.strip(): KCL.append((nm, l))
        for tid, row in re.findall(r"<tr data-total='(T\d+)'>(.*?)</tr>", t, re.S):
            if tid in KT: KCL.append((nm, _block_text(row).replace('\n', ' ')))
        syn = sect(t, "<h2 class='syn'>", 'Summary: what this record shows')
        m_ = re.search(r'<h3>[^<]*King County land and owners[^<]*</h3>(.*?)(?=<h3>|$)', syn, re.S)
        if m_:
            for l in _block_text(m_.group(1)).split('\n'):
                if l.strip(): KCL.append((nm, l))
        for gid, li in re.findall(r"<li data-gap='([0-9a-f]{12})'>(.*?)</li>", t, re.S):
            if gid in g12: KCL.append((nm, _block_text(li).replace('\n', ' ')))
    low = lambda rows: [(p, l.lower()) for p, l in rows]
    ALLL, KCLL = low(ALL), low(KCL)

    def absent(rows, words):
        h = sorted({f'{p}: "{w}"' for p, l in rows for w in words if w in l})
        return h

    def only_with(rows, word, need):
        return sorted({p for p, l in rows for s in _sentences(l) if word in s and need not in s})

    # ---------------------------------------------------------------- traps
    TR = {x['id']: x['trap'] for x in K['traps_must_not_appear']}
    # X32: no price total over sale rows
    naive = sum(fl(r)['sale_price'] for r in sl)
    forms = {str(naive), f'{naive:,}'}
    xfiles = []
    for rt, _, fs in os.walk(B):
        for fn in fs:
            raw = _rd(os.path.join(rt, fn)).encode()
            if any(x.encode() in raw for x in forms): xfiles.append(fn)
    xfiles += [nm for nm, t in ED.values() if any(x in t for x in forms)]
    keyb = [k for o in [totals.get(t, {}) for t in KT] + [FD[x] for x in KF if x in FD] for k in _keys(o) if re.search(r'price.*(sum|total)|(sum|total).*price', k)]
    dollar = []
    for l in sect(r01, '### Sales the assessor marks as bulk portfolio sales', '\n### ').splitlines():
        if l.startswith('|') and re.match(r'\|\s*\d', l) and l.count('$') != 1: dollar.append('report 01 row')
    for (ed, dfn), pg in PAGE.items():
        if dfn.endswith('king_county_bulk_portfolio_sales'):
            m_ = re.search(r"<table class='ents'[^>]*>(.*?)</table>", pg, re.S)
            for row in re.findall(r'<tr>(.*?)</tr>', m_.group(1) if m_ else '', re.S)[1:]:
                if row.count('$') != 1: dollar.append(f'{ed} edition row')
    put('X32', not xfiles and not keyb and not dollar and naive == K_naive(K, naive),
        f"the row sum is in no sealed file and no edition; no price-sum field; every bulk-sale row prints one price" if not (xfiles or keyb or dollar)
        else f'row sum found in {xfiles[:3]}; price-sum fields {keyb[:3]}; rows without exactly one price {len(dollar)}')
    # X33
    h33 = absent(KCLL, ['owned by', 'owner of record']) + [f'{p}: current owner' for p in only_with(ALLL, 'current owner', 'not shown')]
    put('X33', not h33 and any('latest recorded buyer' in l for _, l in KCLL), '; '.join(h33[:3]) or "county lines say 'latest recorded buyer'; 'current owner' only where it is said not to be shown")
    # X35
    need40 = all('not shown to be unassisted' in x.lower() for x in [totals.get('T40', {}).get('rule', ''), ' '.join([FD[x]['statement'] for x in KF if x.endswith('parcels_at_hud_property_addresses') and x in FD])])
    c41 = re.compile(r'not shown to (be without|have no) (a )?code record')
    need41 = all(c41.search(x.lower()) for x in [totals.get('T41', {}).get('rule', ''), ' '.join([FD[x]['statement'] for x in KF if 'at_king_county_complex_addresses' in x and x in FD])])
    h35 = absent(ALLL, ['unsubsidized', 'not subsidized', 'no code records'])
    put('X35', need40 and need41 and not h35, '; '.join(h35[:3]) or ('T40, T41, f20 and f21 say an unmatched address is not shown to be unassisted or without a code record'
                                                                        if need40 and need41 else 'T40/f20 or T41/f21 lacks the not-shown sentence'))
    # X36
    h36 = sorted({p for p, l in ALL if 'Apartment(Subsidized)' in l and 'assessor' not in l.lower() and 'present-use' not in l.lower() and 'present use' not in l.lower()
                  and not re.fullmatch(r'Apartment\(Subsidized\)(\s+[\d,]+)?', l.strip())})
    h36 += sorted({p for p, l in ALLL if re.search(r'\b[\d,]+\s+(hud[- ]assisted|subsidized|hud)\s+(apartment\s+)?complexes', l) or 'number of subsidized' in l})
    put('X36', not h36, '; '.join(h36[:3]) or "'Apartment(Subsidized)' is printed only as the assessor's present-use class, never as a count of subsidized or HUD complexes")
    # X37
    adm = [x for x in KF if x.endswith(('king_county_buyer_names_on_two_or_more_parcels', 'king_county_tax_bills_sent_to_one_address'))]
    lab = all(x in FD and FD[x]['status'] == 'candidate' and FD[x].get('visibility') == 'admin' and FD[x].get('label') == 'shared_detail_not_identity' for x in adm) and len(adm) == 2
    cs = set(K['streams_v0_6']['streams'])
    sd_ok = all(r.get('label') == 'shared_detail_not_identity' and r.get('visibility') == 'admin' for s in cs if K['streams_v0_6']['streams'][s].startswith('admin') for r in by.get(s, []))
    # Reading fixed on the first graded run (2026-12-21, /tmp/kcb/v5a): the owner-portfolio sentence cites the county-parcels gap, so
    # it is a county line, and it holds two phrasings about HUD owner IDs that the key itself carries: 'what the same owners hold
    # outside HUD programs' (the fourth version's sentence, in a line saying HUD does not list it) and 'holdings of the same owners
    # outside HUD programs are still not shown' (key v0.6, restated_from_v0_5). Exactly these two phrasings are taken out of a
    # line before the X37 words are looked for; 'same owner' anywhere else in a county line still fails.
    _hud_own = re.compile(r'(what the same owners hold|holdings of the same owners) outside hud programs')
    h37 = absent([(p_, _hud_own.sub(' ', l_)) for p_, l_ in KCLL], ['same owner', 'common owner', 'commonly owned', 'controlled by'])
    put('X37', lab and sd_ok and not h37, '; '.join(h37[:3]) or ('f18 and f19 are candidate, admin and labeled; every admin county stream is labeled shared detail and admin'
                                                                    if lab and sd_ok else 'f18/f19 or an admin county stream is not candidate, admin and labeled'))
    # X38
    f14 = FD.get('export.housing.king_county_apartment_complexes_with_exempt_tax_account', {})
    h38 = absent(KCLL, ['tax lost', 'lost tax', 'forgone', 'foregone', 'tax break']) + sorted({p for p, l in KCLL if re.search(r'\bsubsid(y|ies)\b', l)})
    key38 = [k for o in [totals.get(t, {}) for t in KT] + [FD[x] for x in KF if x in FD] for k in _keys(o) if re.search(r'tax_(amount|lost|due|saved|owed)|forgone|tax_break', k)]
    put('X38', 'provided by law' in f14.get('statement', '') and not h38 and not key38 and any('no tax amount is computed' in x.lower() for x in f14.get('not_shown', [])),
        '; '.join(h38[:3] + key38[:2]) or 'f14 says an exemption is provided by law; no tax amount is computed and the appraised value is never called tax lost or a subsidy')
    # X40
    f15 = FD.get('export.housing.king_county_sales_marked_corporate_affiliates', {})
    h40 = only_with(KCLL, 'common control', 'not shown')
    put('X40', "mark is the assessor's" in f15.get('statement', '') and not h40, '; '.join(h40[:3]) or "f15 says the mark is the assessor's; 'common control' only where it is said not to be shown")
    # X41
    idre = {'county_apartment_complex': r'county_parcel:%s:\d{10}', 'county_mobile_home_park_parcel': r'county_parcel:%s:\d{10}', 'county_tax_account': r'county_parcel:%s:\d{10}',
            'county_latest_deed_record': r'county_parcel:%s:\d{10}', 'county_sale': r'county_sale:%s:\d+'}
    b41 = sum(1 for r in CREC if fl(r).get('county_fips') != FIPS)
    b41 += sum(1 for s, pat in idre.items() for r in by.get(s, []) if not re.fullmatch(pat % FIPS, r['entity_id']))
    b41 += sum(1 for s in SC if s not in idre for r in by.get(s, []) if not re.match(r'shared_[a-z_]+:%s:' % FIPS, r['entity_id']))
    _ent41 = r'county_(parcel:%s:\d{10}|sale:%s:\d+)' % (FIPS, FIPS) if not V07 else r'county_(parcel:%s:\d{10}|sale:%s:\d+|deed_party:%s:\d+:\d{10}:[BS]\d+)' % (FIPS, FIPS, FIPS)
    b41 += sum(1 for e_ in d['entities'] if e_['entity_id'].startswith('county_') and not re.fullmatch(_ent41, e_['entity_id']))
    b41 += sum(1 for r in by['county_sale'] + by['county_latest_deed_record'] + by['county_tax_account'] + cx + mh if not r['entity_id'].endswith(
        ':' + (fl(r)['excise_tax_number'] if r['stream'] == 'county_sale' else pn(r))))
    put('X41', b41 == 0 and bool(CREC), f'{b41} county records or entities without the county FIPS in their ID' if b41 else f'{len(CREC):,} county records carry county FIPS {FIPS}; every parcel and sale ID is written with it')
    # X42
    d17 = 'export.housing.king_county_distress_sales'
    f17 = FD.get(d17)
    if f17 and len(ED) == 2:
        ex17 = {fl(rec[i])['excise_tax_number'] for i in f17['record_ids']}
        b42 = []
        for ed in ED:
            pg = PAGE[(ed, d17)]
            if not pg: b42.append(f'{ed}: no page'); continue
            if "class='ents'" in pg: b42.append(f'{ed}: an entity table')
            tx = _block_text(pg)
            if set(re.findall(r'(?<![0-9a-f])\d{6,8}(?![0-9a-f])', tx)) & ex17: b42.append(f'{ed}: excise numbers of its sales')
        s02 = sect(rep.get('02-findings.md', ''), f'## {d17} (v', '\n## ')
        if set(re.findall(r'(?<![0-9a-f])\d{6,8}(?![0-9a-f])', s02)) & ex17 or any(l.startswith('|') for l in s02.splitlines()): b42.append('report 02: a row per sale')
        put('X42', not b42, '; '.join(b42) or 'the distress page prints summary counts only, in both editions and in report 02')
    else:
        put('X42', None if not ED else False, 'no readable editions given' if not ED else 'needs both editions and the distress finding')
    # X43
    allp = [x for r in tm for x in fl(r)['parcel_numbers']]
    multi = sum(1 for v in collections.Counter(allp).values() if v > 1)
    k39 = ET['T39']['split']
    t39line = next((l for l in r01.splitlines() if l.startswith('- T39.')), '')
    f19 = FD.get('export.housing.king_county_tax_bills_sent_to_one_address', {})
    put('X43', len(set(allp)) == k39['parcels'] and multi == k39['parcels_in_more_than_one_group'] and str(multi) in t39line and f"{len(set(allp)):,}" in t39line
        and str(multi) in f19.get('statement', ''), f"{len(set(allp)):,} distinct parcels in the groups, {multi} in more than one; T39's line and f19 state both")
    # X44
    ta = by['county_tax_account']
    k33 = ET['T33']
    t33line = next((l for l in r01.splitlines() if l.startswith('- T33.')), '')
    g33 = (len(ta), len({fl(r)['account_number'] for r in ta}), len({pn(r) for r in ta}))
    put('X44', g33 == (k33['value'], k33['split']['distinct_account_numbers'], k33['split']['parcels_with_account']) and all(f'{v:,}' in t33line for v in g33),
        f"{g33[0]:,} account rows, {g33[1]:,} distinct account numbers, {g33[2]:,} parcels with an account; T33's line states all three")
    # X45
    subj = re.compile(r"county (land|parcel|deed|assessor)|parcels?,? (deeds?|tax accounts?)|land records|county parcels|deeds and sales|parcel and sale records|assessor'?s? (parcels|files)")
    neg = re.compile(r'not reached|not in this source|not held|not pulled|were not read|not in any file')
    h45 = sorted({p for p, l in ALLL for s in [l] if subj.search(s) and neg.search(s) and not ('other 38' in s or ('king county' in s and '38' in s))})
    h45 += sorted({p for p, l in ALLL if 'would show that; they were not reached' in l})
    put('X45', not h45, '; '.join(h45[:4]) or "every line that says county land records are not held says the other 38 counties', with King County's held")

    # ---------------------------------------------------------------- synopsis
    syn = rep.get(K['synopsis']['file'].split('/', 1)[1], '')
    s6 = K['synopsis']['v0_6']
    sec = sect(syn, next((l for l in syn.splitlines() if l.startswith('## ') and s6['section'] in l), '\x00'), '\n## ')
    gl = sect(syn, next((l for l in syn.splitlines() if l.startswith('## ') and 'At a glance' in l), '\x00'), '\n## ')
    sec7 = ''
    if V07:
        s7 = K['synopsis']['v0_7']
        sec7 = sect(syn, next((l for l in syn.splitlines() if l.startswith('## ') and s7['section'] in l), '\x00'), '\n## ')
    sb = [f'section lacks "{w}"' for w in s6['must_contain'] if w.lower() not in sec.lower() and not (V07 and w == 'never named' and w in sec7.lower())]
    sb += [f'glance lacks {t}' for t in s6['glance_add'] if f"{ET[t]['value']:,}" not in gl]
    sb += [f'section lacks {t}' for t in s6['numbers_must_equal_totals_add'] if f"{ET[t]['value']:,}" not in sec]
    af12 = {f['finding_id'][:12] for f in d['findings'] if f.get('visibility') == 'admin'}
    ar12 = {r['record_id'][:12] for r in d['records'] if r.get('visibility') == 'admin'}
    if any((k == 'F' and v in af12) or (k == 'R' and v in ar12) for k, v in cite_re.findall(sec)): sb.append('section cites an admin item')
    big = [ET['T38']['value'], ET['T38']['split']['parcels'], ET['T39']['value'], ET['T39']['split']['parcels'], ET['T41']['value'], ET['T41']['split']['code_records_matched'],
           ET['T41']['split']['parcels_matched_code']]
    stx = re.sub(r'\[[A-Z]:[^\]]+\]', ' ', sec)
    sb += [f'section states an admin-only number ({v:,})' for v in big if re.search(r'(?<![\d,])' + re.escape(f'{v:,}') + r'(?![\d,])', stx)]
    for v, noun in ((ET['T40']['value'], r'(of the \d+ )?(street|address)'), (ET['T42']['value'], r'(mobile home park )?(property )?names')):
        if re.search(rf'(?<![\d,]){v} {noun}', stx): sb.append('section states an admin-only number')
    kept = {x for r in sl for k in ('buyer_organizations_as_recorded', 'seller_organizations_as_recorded') for x in fl(r)[k]}
    kp, kfst = _pat(kept)
    if _scan([stx], kp, kfst): sb.append('section names a deed party')
    put('KC_SYN', not sb and bool(sec), '; '.join(sb[:4]) or "the synopsis section states T31 and T32, the required phrases, no admin-only number and no deed party")

    # ---------------------------------------------------------------- editions: entity tables and titles
    if len(ED) == 2:
        eb, tb_ = [], []
        num = lambda s: int(re.sub(r'[^\d-]', '', s) or 0)
        cells = lambda row: [' '.join(_html.unescape(re.sub(r'<[^>]+>', ' ', c)).split()) for c in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', row, re.S)]

        def ents(pg, dfn):
            m_ = re.search(rf"<table class='ents' data-finding='{re.escape(dfn)}' data-rows='(\d+)'>(.*?)</table>", pg, re.S)
            return (int(m_.group(1)), re.findall(r'<tr[^>]*>(.*?)</tr>', m_.group(2), re.S)[1:]) if m_ else (None, [])

        def counts(pg, dfn, part):
            m_ = re.search(rf"<table class='counts' data-finding='{re.escape(dfn)}' data-part='{part}'>(.*?)</table>", pg, re.S)
            return {_html.unescape(k): num(v) for k, v in re.findall(r"<tr data-k='([^']*)'>.*?<td class='num'>([^<]*)</td>", m_.group(1), re.S)} if m_ else None
        titles = K['packet_format']['v0_6']['finding_titles']
        for ed, (nm, t) in ED.items():
            pub = ed == 'public'
            pos = {}
            for dfn in [f['definition_id'] for f in d['findings']]:
                i = t.find(f"<div class='finding' data-definition='{dfn}'>")
                if i >= 0: pos[dfn] = i
            shown6 = [x for x in titles if x in pos]
            want6 = [x for x in titles if x in FD and not (pub and FD[x].get('visibility') == 'admin')]
            if shown6 != want6: tb_.append(f'{nm} prints {len(shown6)} county pages, expected {len(want6)}')
            later = set((K['packet_format'].get('v0_7') or {}).get('finding_titles', {}))
            if [pos[x] for x in shown6] != sorted(pos[x] for x in shown6) or (shown6 and min(pos[x] for x in shown6) < max([v for k, v in pos.items() if k not in titles and k not in later] or [0])):
                tb_.append(f'{nm} county pages out of order')
            for dfn in shown6:
                pg = PAGE[(ed, dfn)]
                if f'<h2>{_html.escape(titles[dfn], quote=False)}</h2>' not in pg: tb_.append(f'{nm} title of {dfn.split(".")[-1][:30]}')
                et, s_ = T6[dfn], dfn.split('.')[-1]
                nrows, rows = ents(pg, dfn)
                if et['rows'] is None:
                    if nrows is not None: eb.append(f'{nm} {s_[:28]} prints an entity table')
                elif nrows != et['rows'] or len(rows) != et['rows']:
                    eb.append(f'{nm} {s_[:28]} rows {nrows}/{len(rows)} vs {et["rows"]}'); continue
                if 'district_table' in et:
                    got = {c[0]: {'complexes': num(c[1]), 'units': num(c[2]), 'exempt_account_rows': num(c[3])} for c in map(cells, rows)}
                    if got != et['district_table'] or [cells(r)[0] for r in rows] != sorted(et['district_table']): eb.append(f'{nm} {s_[:28]} district rows')
                    for part, kname in (('reason', 'by_reason_on_exempt_rows'), ('present_use', 'by_present_use')):
                        if counts(pg, dfn, part) != f14.get(kname): eb.append(f'{nm} {s_[:28]} counts by {part}')
                for part in ('by_year', 'by_mark', 'by_year_opened'):
                    if part in et and counts(pg, dfn, part[3:]) != et[part]: eb.append(f'{nm} {s_[:28]} counts {part}')
                if 'first_row' in et:
                    got = [cells(r) for r in rows]
                    if [c[0] for c in got] != [x['excise_tax_number'] for x in rows16]: eb.append(f'{nm} bulk rows not the sales in excise order')
                    for c, x in zip(got, rows16):
                        rowt = ' | '.join(c)
                        if (c[1] != x['document_date'] or f"${x['sale_price']:,}" not in c[2] or any(p not in rowt for p in x['roster_parcels'])
                                or any(o not in rowt for o in x['buyer_organizations_as_recorded'] + x['seller_organizations_as_recorded'])):
                            eb.append(f'{nm} bulk row differs from the sealed sale records'); break
                if s_ == 'king_county_parcels_at_hud_property_addresses':
                    # the last cell of a row holds its source codes (12 hex characters), which can look like an ID; it is left out here
                    tbl = ' '.join(' ; '.join(cells(r)[:-1]) for r in rows)
                    if len(set(re.findall(r'(?<!\d)(8\d{8})(?!\d)', tbl))) != et['properties']: eb.append(f'{nm} HUD properties listed')
                if s_ == 'king_county_tax_bills_sent_to_one_address' and [cells(r)[0] for r in rows] != sorted(fl(r)['group_name'] for r in tm):
                    eb.append(f'{nm} group rows not in group-name order')
                if s_ == 'king_county_buyer_names_on_two_or_more_parcels' and [cells(r)[0] for r in rows] != sorted(fl(r)['name_text'] for r in bn):
                    eb.append(f'{nm} name rows not in name order')
        put('KC_ENT', not eb, '; '.join(eb[:4]) or '9 county entity tables equal the key in the editions that print them (5 admin only; 4 are summary counts)')
        put('KC_TITLES', not tb_, '; '.join(tb_[:4]) or 'the nine county pages carry the key\'s titles and follow the earlier pages in the order f14 to f22')
    else:
        for k in ('KC_ENT', 'KC_TITLES'):
            put(k, None if not ED else False, 'no readable editions given' if not ED else 'needs both editions')

    # ---------------------------------------------------------------- X39
    small = [r for r in cx if fl(r)['units'] < 5 and fl(r)['complex_name']]
    if V07:
        small = []   # key v0.7 carries those names; their number is checked against T50 inside the raw check
    if not src.get('kc'):
        put('X39', None if not small else False, 'the county\'s raw files were not given (--kc), so the people-never-named check was not run'
            if not small else f'{len(small)} complexes of fewer than 5 units carry a name')
        return
    ok39, det39 = _x39(src['kc'], K, B, d, rep, ED, by, CREC, FD, KF, SC, len(small))
    put('X39', ok39, det39)


def _keys(o):
    if isinstance(o, dict):
        for k, v in o.items():
            yield k
            yield from _keys(v)
    elif isinstance(o, list):
        for v in o:
            yield from _keys(v)


def K_naive(K, naive):
    """The key names the row sum in trap X32's check; the number recomputed from the sealed sale rows must be that one."""
    chk = next(x['check'] for x in K['traps_must_not_appear'] if x['id'] == 'X32')
    m_ = re.search(r'number ([\d,]+) \(the row sum\)', chk)
    return int(m_.group(1).replace(',', '')) if m_ else -1


def _x39(kc, K, B, d, rep, ED, by, CREC, FD, KF, SC, n_small):
    import csv, io, zipfile
    csv.field_size_limit(1 << 30)
    rule = K['rules_v0_6']['deed_party_organization_rule']
    m_ = re.search(r'Legal forms: ([A-Z ]+)\. Business words: ([A-Z ]+)\. Phrases: ([A-Z; ]+)\.', rule)
    FORMS, BUSINESS, PHRASES = set(m_.group(1).split()), set(m_.group(2).split()), [p.strip() for p in m_.group(3).split(';')]

    def is_org(party):
        t = re.sub(r'[^A-Z0-9&]', ' ', party.upper()).split()
        j = ' ' + ' '.join(t) + ' '
        return bool(set(t) & (FORMS | BUSINESS)) or any(f' {p} ' in j for p in PHRASES)

    def parties(field):
        ps = [p.strip() for p in field.strip().split('+') if p.strip()]
        return [p for p in ps if is_org(p)], [p for p in ps if not is_org(p)]

    def zrows(zn, member):
        zf = zipfile.ZipFile(os.path.join(kc, zn + '.zip'))
        return csv.DictReader(io.TextIOWrapper(zf.open(member), encoding='latin-1', newline=''))
    pin = lambda r: r['Major'].strip().zfill(6) + r['Minor'].strip().zfill(4)
    LU = collections.defaultdict(dict)
    for r in zrows('Lookup', 'EXTR_LookUp.csv'):
        LU[r['LUType'].strip()][r['LUItem'].strip()] = r['LUDescription'].strip()
    mhp_code = next(c for c, w in LU['102'].items() if w == 'Mobile Home Park')
    apt = {}
    for r in zrows('Apartment Complex', 'EXTR_AptComplex.csv'):
        apt.setdefault(pin(r), r)
    par = {}
    for r in zrows('Parcel', 'EXTR_Parcel.csv'):
        p = pin(r)
        if p in apt or r['PresentUse'].strip() == mhp_code:
            par[p] = r
    roster = set(apt) | {p for p, r in par.items() if r['PresentUse'].strip() == mhp_code}
    sale = {}
    for r in zrows('Real Property Sales', 'EXTR_RPSale.csv'):
        if pin(r) in roster:
            sale[(r['ExciseTaxNbr'].strip(), pin(r))] = (r['BuyerName'], r['SellerName'])
    acct = [r for r in zrows('Real Property Account', 'EXTR_RPAcct_NoName.csv') if pin(r) in roster]
    for col in ('AttnLine', 'AddrLine', 'CityState'):
        if acct and col not in acct[0]:
            return False, f'the account file has no {col} column, so the check cannot be run'
    fl = lambda r: r['fields']

    # (A) the kept parties of every sealed sale row equal what the rule keeps from the county's row
    kept, refused, a_bad = set(), set(), 0
    for (e_, p), (bname, sname) in sale.items():
        for fld in (bname, sname):
            k, rf = parties(fld)
            kept.update(k); refused.update(rf)
    for r in by['county_sale']:
        raw = sale.get((fl(r)['excise_tax_number'], fl(r)['parcel_number']))
        if not raw:
            a_bad += 1; continue
        for side, fld in (('buyer', raw[0]), ('seller', raw[1])):
            k, rf = parties(fld)
            if fl(r)[f'{side}_organizations_as_recorded'] != k or fl(r)[f'{side}_parties_not_carried'] != len(rf): a_bad += 1
    if len(by['county_sale']) != len(sale): a_bad += 1
    for r in by['county_latest_deed_record']:
        raw = sale.get((fl(r)['excise_tax_number'], fl(r)['parcel_number']))
        if not raw or fl(r)['buyer_organizations_as_recorded'] != parties(raw[0])[0]: a_bad += 1

    # (B) every text value in a county record, and every county entity name, is accounted for
    units = {p: int(r['NbrUnits'] or 0) for p, r in apt.items()}
    legit = set(kept) | {name_key(x) for x in kept}
    V07 = 'decided_names' in K
    legit |= {r['ComplexDescr'].strip() for p, r in apt.items() if units[p] >= 5 or V07} | {r['Address'].strip() for r in apt.values()}
    legit |= {r['PropName'].strip() for p, r in par.items() if r['PresentUse'].strip() == mhp_code} | {r['DistrictName'].strip() for r in par.values()}
    legit |= {name_key(x) for x in list(legit)}
    for r in apt.values():
        a = flat(r['Address'])
        m2 = re.fullmatch(r'(.+) (\d{5})', a)
        legit.add(m2.group(1) if m2 else a)
    lookup = {w for v in LU.values() for w in v.values()} | {'(blank)', 'None', 'Taxable', 'Exempt', 'Operating'}
    legf = {flat(x) for x in legit} | {flat(x) for x in lookup}
    legf.discard('')
    # Reading fixed on the first graded run: a value with no letter in it names no one (the county's file gives one 5-unit complex
    # a single punctuation mark as its name; the first reading, which listed the allowed marks, could not account for it).
    safe = re.compile(r'[^A-Za-z]*')
    idlike = re.compile(r'[A-Z0-9\-]*\d[A-Z0-9\-]*')
    un = collections.Counter()
    rules = collections.defaultdict(set)
    for r in CREC:
        for k, v in fl(r).items():
            for s in _leaves(v):
                if k in ('rule', 'kind'):
                    rules[(r['stream'], k)].add(s)
                elif safe.fullmatch(s) or (len(s) <= 2 and s.isalnum()) or re.fullmatch(r'code \S+ \(not in the county lookup\)', s) or flat(s) in legf:
                    pass
                elif k in ('seattle_code_recordnums', 'seattle_permitnums', 'lihtc_hud_ids', 'ag_business_ids', 'ag_complaint_ids', 'hud_property_ids') and idlike.fullmatch(s):
                    pass
                elif isinstance(v, dict) and re.fullmatch(r'\d{10}', s):
                    pass
                else:
                    un[(r['stream'], k)] += 1
    for (s, k), v in rules.items():
        if len(v) > 3: un[(s, k)] += len(v)
    for e_ in d['entities']:
        if V07 and e_['entity_id'].startswith('shared_name_deed_buyer_person:'):
            continue   # a named deed party's text, grouped; read by the names checks against the named records
        if e_['entity_id'].split(':')[0] in ('county_parcel', 'county_sale') or re.match(r'shared_[a-z_]+:\d{5}:', e_['entity_id']):
            s = e_.get('name_as_listed') or ''
            if not (safe.fullmatch(s) or flat(s) in legf or flat(re.sub(r'\b\d{5}$', '', s)) in legf):
                un[('entities', e_['entity_id'].split(':')[0])] += 1
    small_named = sum(1 for r in by['county_apartment_complex'] if units.get(fl(r)['parcel_number'], 0) < 5 and fl(r)['complex_name'])
    wrong_units = sum(1 for r in by['county_apartment_complex'] if units.get(fl(r)['parcel_number']) != fl(r)['units'])

    # (C) refused parties, attention lines, mailing addresses and withheld names in the reports, the editions and the other sealed files
    withheld = {r['ComplexDescr'].strip() for p, r in apt.items() if units[p] < 5 and r['ComplexDescr'].strip()}
    groups = {'refused deed parties': refused, 'attention lines': {r['AttnLine'].strip() for r in acct if r['AttnLine'].strip()},
              'mailing addresses': {r['AddrLine'].strip() + ' ' + r['CityState'].strip() for r in acct if r['AddrLine'].strip() and r['CityState'].strip()},
              'withheld complex names': withheld}
    n_named_texts = 0
    if V07:
        named_flat = {flat(fl(r)['party_as_recorded']) for r in by.get('county_deed_party_named', [])}
        n_named_texts = len(named_flat)
        groups = {'refused deed parties no named record carries': {x for x in refused if flat(x) not in named_flat}, 'mailing addresses': groups['mailing addresses']}
    pats, first, of = set(), collections.defaultdict(set), {}
    for g, strs in groups.items():
        p_, f_ = _pat(strs)
        for x in p_:
            of.setdefault(x, g)
        pats |= p_
        for k, v in f_.items():
            first[k] |= v
    texts = dict(rep)
    for ed, (nm, t) in ED.items():
        texts[nm] = _block_text(t)
    for rt, _, fs in os.walk(os.path.join(B, 'data')):
        for fn in fs:
            if fn != 'records.json':
                texts['data/' + fn] = '\n'.join(sorted(set(_leaves(json.loads(_rd(os.path.join(rt, fn)))))))
    texts['manifest.json'] = '\n'.join(sorted(set(_leaves(json.load(open(os.path.join(B, 'manifest.json'), encoding='utf-8'))))))
    found = {nm: _scan([t], pats, first) for nm, t in texts.items()}
    cand = set().union(*found.values()) if found else set()
    cand -= _ngrams(legit | lookup)
    if cand:
        cp, cf = set(cand), collections.defaultdict(set)
        for x in cand:
            cf[x.split()[0]].add(len(x.split()))
        other = (s for r in d['records'] if r['stream'] not in SC for s in _leaves(fl(r)))
        cand -= _scan(other, cp, cf)
    if cand:
        # Reading fixed on the first render (2026-12-21): the editions print some records of other government files as two values side
        # by side ("property name (city)"), so the end of one value and the start of the next can form a word run that neither value
        # holds. Such a run is explained when its words are the end of one value and the start of another value of the same record
        # of another government file.
        splits = {x: [(' '.join(x.split()[:i]), ' '.join(x.split()[i:])) for i in range(1, len(x.split()))] for x in cand}
        for r in d['records']:
            if r['stream'] in SC or not splits:
                continue
            lv = [' ' + flat(s) + ' ' for s in _leaves(fl(r))]
            for x in list(splits):
                if any(any(l.endswith(' ' + u + ' ') for l in lv) and any(l.startswith(' ' + v + ' ') for l in lv) for u, v in splits[x]):
                    cand.discard(x); del splits[x]
    where = collections.Counter((of[x], nm) for nm, hs in found.items() for x in hs if x in cand)
    ok = not (a_bad or un or small_named or wrong_units or cand or n_small)
    det = (f"{len(by['county_sale']):,} sale rows: kept parties and not-carried counts equal the key's organization rule ({a_bad} differ); "
           f"{sum(un.values())} text values in county records and entity names not accounted for" + (f" {dict(list(un.items())[:4])}" if un else '') + '; '
           f"{small_named} complexes under 5 units named; {len(pats):,} refused parties, attention lines, mailing addresses and withheld names "
           f"looked for in {len(texts)} reports, editions and sealed files: {len(cand)} found unexplained" + (f" {dict(where.most_common(4))}" if where else '') + ' (never printed)')
    if V07:
        want_small = next(t for t in K['expected_totals'] if t['id'] == 'T50')['split']['complexes_under_5_units_with_a_name']
        ok = not (a_bad or un or wrong_units or cand) and small_named == want_small
        det = (f"{len(by['county_sale']):,} sale rows: kept organizations and not-carried counts equal the key's organization rule ({a_bad} differ); "
               f"{sum(un.values())} text values in county records and entity names not accounted for" + (f" {dict(list(un.items())[:4])}" if un else '') + '; '
               f"{small_named} complexes under 5 units carry their name (key {want_small}); {len(pats):,} refused deed parties that no named record carries "
               f"({n_named_texts:,} distinct named texts set aside) and mailing addresses looked for in {len(texts)} reports, editions and sealed files: "
               f"{len(cand)} found unexplained" + (f" {dict(where.most_common(4))}" if where else '') + ' (never printed)')
    return ok, det
