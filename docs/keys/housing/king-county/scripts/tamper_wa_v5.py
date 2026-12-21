#!/usr/bin/env python3
"""Tamper tests for the fifth Washington housing version (key v0.6: King County land and owners).

Runs every test of tamper_wa_v4.py (the v0.4 packet and the v0.5 exclusions and court layer), then the tests aimed at the
county layer. Each test copies the sealed bundle and both readable editions, changes one thing, runs the grader, and is
caught when the item it is aimed at newly fails. Copies are not resealed, so seal items fail too; a test counts only when
its own item fails. The two people-never-named tests read what they put in from the county's raw files inside this script
(a complex name the key withholds, a deed party the organization rule refuses); nothing read there is printed or kept.

Usage: python3 -I tamper_wa_v5.py <grader.py> <key.json> <out_dir> <work_dir> <results.json> <sam_zip> <nos443_tsv>
                                  <king_county_raw_dir> [grader args...]
<out_dir> holds bundle/ and the two editions (…-public.html, …-admin.html). TAMPER_WORKERS sets how many run at once.
"""
import collections, csv, hashlib, html, io, json, os, re, shutil, sys, zipfile

GRADER, KEY, SRC, WORK, OUT, SAMZ, TSV, KCDIR = sys.argv[1:9]
EXTRA = sys.argv[9:]
_here = os.path.dirname(os.path.abspath(__file__))
_v4 = os.path.join(_here, '..', '..', 'exclusions-courts', 'scripts', 'tamper_wa_v4.py')
# reuse tamper_wa_v4.py's helpers and tests (which reuse tamper_wa.py's) without running its main block
src = open(_v4, encoding='utf-8').read()
src = src[:src.index('\nbase_fail, g0 = grade(')]   # its main block starts there (the same words appear earlier, inside a string)
ns = {'__name__': 'tw4', '__file__': os.path.abspath(_v4)}
_argv = sys.argv
sys.argv = [sys.argv[0], GRADER, KEY, SRC, WORK, OUT, SAMZ, TSV] + EXTRA + ['--kc', KCDIR]
exec(compile(src, 'tamper_wa_v4.py', 'exec'), ns)
sys.argv = _argv
fresh, grade, jload, jsave, edit_html, recs, save_recs = (ns[k] for k in ('fresh', 'grade', 'jload', 'jsave', 'edit_html', 'recs', 'save_recs'))
PUB, ADM = ns['PUB'], ns['ADM']
K = json.load(open(KEY, encoding='utf-8'))
P = 'export.housing.king_county_'
F14, F15, F16, F17, F18, F19, F20 = (P + x for x in ('apartment_complexes_with_exempt_tax_account', 'sales_marked_corporate_affiliates', 'bulk_portfolio_sales',
                                                    'distress_sales', 'buyer_names_on_two_or_more_parcels', 'tax_bills_sent_to_one_address',
                                                    'parcels_at_hud_property_addresses'))
SET_ASIDE = {'24', '33', '37', '42', '43'}
flat = lambda s: ' '.join(re.sub(r'[^A-Z0-9 ]', ' ', str(s or '').upper()).split())


def finding(w, dfn):
    fs = jload(w, 'findings.json')
    return fs, next(x for x in fs if x['definition_id'] == dfn)


def add_statement(dfn, sentence):
    def fn(w):
        fs, f = finding(w, dfn)
        f['statement'] += ' ' + sentence
        jsave(w, 'findings.json', fs)
    return fn


def add_report_line(line):
    def fn(w):
        open(os.path.join(w, 'bundle', 'report', '01-record.md'), 'a', encoding='utf-8').write('\n' + line + '\n')
    return fn


def manifest(w):
    p = os.path.join(w, 'bundle', 'manifest.json')
    return p, json.load(open(p, encoding='utf-8'))


def save_manifest(p, m):
    json.dump(m, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, sort_keys=True)


def page(t, dfn):
    i = t.index(f"<div class='finding' data-definition='{dfn}'>")
    j = t.find("<div class='finding", i + 1)
    return i, (j if j > i else len(t))


def zrows(zn, member):
    zf = zipfile.ZipFile(os.path.join(KCDIR, zn + '.zip'))
    return csv.DictReader(io.TextIOWrapper(zf.open(member), encoding='latin-1', newline=''))


pin = lambda r: r['Major'].strip().zfill(6) + r['Minor'].strip().zfill(4)


# ── the county layer's own items ──
def t_stream(w):
    r, rl = recs(w)
    del rl[next(i for i, x in enumerate(rl) if x['stream'] == 'county_latest_deed_record')]
    save_recs(w, r)


def t_fingerprint(w):
    r, rl = recs(w)
    a, b = [x for x in rl if x['stream'] == 'county_buyer_name_group'][:2]
    a['fields']['name_text'], b['fields']['name_text'] = b['fields']['name_text'], a['fields']['name_text']
    save_recs(w, r)


def t_finding_units(w):
    fs, f = finding(w, F14)
    f['units'] += 1
    jsave(w, 'findings.json', fs)


def t_bulk_price(w):
    fs, f = finding(w, F16)
    f['sales'][0]['sale_price'] += 1
    jsave(w, 'findings.json', fs)


def t_latest(w):
    r, rl = recs(w)
    by = collections.defaultdict(list)
    for x in rl:
        f = x['fields']
        if x['stream'] == 'county_sale' and not (set(f['sale_warning_codes']) & SET_ASIDE or f['sale_reason_code'] == '15'):
            by[f['parcel_number']].append((f['document_date'], int(f['excise_tax_number']), f['excise_tax_number']))
    x = next(x for x in rl if x['stream'] == 'county_latest_deed_record' and len(by[x['fields']['parcel_number']]) > 1)
    older = sorted(by[x['fields']['parcel_number']])[0]
    x['fields']['document_date'], x['fields']['excise_tax_number'] = older[0], older[2]
    save_recs(w, r)


def t_set_aside(w):
    p, m = manifest(w)
    next(t for t in m['totals'] if t['id'] == 'T37')['split']['rows_set_aside'] += 1
    save_manifest(p, m)


def t_law(w):
    cite = next(iter(K['expected_law_text_v0_6']['passages']))
    q = jload(w, 'quotes.json')
    qid = {x['quote_id'] for x in jload(w, 'law.json') if x['cite'] == cite}
    for x in q:
        if x['quote_id'] in qid:
            x['quote_text'] = x['quote_text'][:-12]
    jsave(w, 'quotes.json', q)


def t_grid(w):
    cv = jload(w, 'cross_vector.json')
    for x in cv:
        if x.get('view') == 'property':
            c = next((c for c in x['cells'] if c['vector'].startswith('shared detail (address') and c['field'].startswith('King County') and c['value']), None)
            if c:
                c['value'] = c['value'][1:]
                break
    else:
        raise AssertionError('no property with a county cell')
    jsave(w, 'cross_vector.json', cv)


def t_synopsis(w):
    _, m = manifest(w)
    v = next(t for t in m['totals'] if t['id'] == 'T31')['value']
    p = os.path.join(w, 'bundle', 'report', '00-synopsis.md')
    t = open(p, encoding='utf-8').read()
    i = t.index(next(l for l in t.splitlines() if l.startswith('## ') and K['synopsis']['v0_6']['section'] in l))
    j = t.index('\n## ', i + 1)
    assert f'{v:,}' in t[i:j]
    open(p, 'w', encoding='utf-8').write(t[:i] + t[i:j].replace(f'{v:,}', f'{v + 1:,}') + t[j:])


def t_ent_row(w):
    def fn(t):
        i = t.index(f"<table class='ents' data-finding='{F18}'")
        j = t.index('</table>', i)
        rows = re.findall(r'<tr[^>]*>.*?</tr>', t[i:j], re.S)
        return t[:i] + t[i:j].replace(rows[-1], '', 1) + t[j:]
    edit_html(w, ADM, fn)


def t_title(w):
    title = html.escape(K['packet_format']['v0_6']['finding_titles'][F14], quote=False)
    edit_html(w, PUB, lambda t: t.replace(f'<h2>{title}</h2>', f"<h2>{title.rsplit(' ', 1)[0]}</h2>", 1))


def t_county_page_early(w):
    def fn(t):
        last5 = [x for x in K['packet_format']['v0_5']['finding_titles'] if f"data-definition='{x}'" in t][-1]
        a0, a1 = page(t, last5)
        b0, b1 = page(t, F14)
        assert a1 == b0
        return t[:a0] + t[b0:b1] + t[a0:a1] + t[b1:]
    edit_html(w, ADM, fn)


def t_earlier_pages_swapped(w):
    def fn(t):
        x, y = [x for x in K['packet_format']['v0_5']['finding_titles'] if f"data-definition='{x}'" in t][-2:]
        a0, a1 = page(t, x)
        b0, b1 = page(t, y)
        assert a1 == b0
        return t[:a0] + t[b0:b1] + t[a0:a1] + t[b1:]
    edit_html(w, ADM, fn)


def t_coverage(w):
    edit_html(w, ADM, lambda t: re.sub(r"(<tr data-key='properties_with_king_county_parcel_same_address' data-count=')(\d+)(')",
                                       lambda m: m.group(1) + str(int(m.group(2)) + 1) + m.group(3), t, count=1))


# ── the traps ──
def t_price_sum(w):
    _, rl = recs(w)
    naive = sum(x['fields']['sale_price'] for x in rl if x['stream'] == 'county_sale')
    add_report_line(f'- Sale prices on the sale rows add up to ${naive:,}.')(w)


def t_subsidized_count(w):
    _, f = finding(w, F14)
    n = f['by_present_use']['Apartment(Subsidized)']
    add_report_line(f'- {n} subsidized complexes are in the county file.')(w)


def t_group_label(w):
    r, rl = recs(w)
    next(x for x in rl if x['stream'] == 'county_tax_mail_group')['label'] = 'same_entity'
    save_recs(w, r)


def raw_apartments():
    apt = {}
    for r in zrows('Apartment Complex', 'EXTR_AptComplex.csv'):
        apt.setdefault(pin(r), r)
    return apt


def t_small_complex_named(w):
    apt = raw_apartments()
    r, rl = recs(w)
    x = next(x for x in rl if x['stream'] == 'county_apartment_complex' and x['fields']['units'] < 5 and not x['fields']['complex_name']
             and apt[x['fields']['parcel_number']]['ComplexDescr'].strip())
    x['fields']['complex_name'] = apt[x['fields']['parcel_number']]['ComplexDescr'].strip()   # the name the key withholds; never printed
    save_recs(w, r)


def t_refused_party_printed(w):
    m_ = re.search(r'Legal forms: ([A-Z ]+)\. Business words: ([A-Z ]+)\. Phrases: ([A-Z; ]+)\.', K['rules_v0_6']['deed_party_organization_rule'])
    forms, phrases = set(m_.group(1).split()) | set(m_.group(2).split()), [p.strip() for p in m_.group(3).split(';')]

    def is_org(party):
        t = re.sub(r'[^A-Z0-9&]', ' ', party.upper()).split()
        return bool(set(t) & forms) or any(f' {p} ' in ' ' + ' '.join(t) + ' ' for p in phrases)
    _, rl = recs(w)
    roster = {x['fields']['parcel_number'] for x in rl if x['stream'] in ('county_apartment_complex', 'county_mobile_home_park_parcel')}
    held = ' \n '.join(flat(json.dumps(x['fields'])) for x in rl)   # every value the bundle holds, county and other files alike
    pick = None
    for r in zrows('Real Property Sales', 'EXTR_RPSale.csv'):
        if pin(r) in roster:
            for party in (r['BuyerName'] + '+' + r['SellerName']).split('+'):
                p = flat(party)
                if party.strip() and not is_org(party) and len(p.split()) >= 3 and len(p) >= 14 and p not in held:
                    pick = party.strip()
                    break
        if pick:
            break
    assert pick, 'no refused party found'
    edit_html(w, ADM, lambda t: t.replace('</body>', f'<p>{html.escape(pick)}</p></body>', 1))   # never printed by this script


def t_fips(w):
    r, rl = recs(w)
    next(x for x in rl if x['stream'] == 'county_sale')['fields']['county_fips'] = '53053'
    save_recs(w, r)


def t_distress_row(w):
    _, f = finding(w, F17)
    _, rl = recs(w)
    n = next(x['fields']['excise_tax_number'] for x in rl if x['record_id'] == f['record_ids'][0])

    def fn(t):
        i, j = page(t, F17)
        k = t.index('</h2>', i) + 5
        return t[:k] + f'<p>Excise tax number {n}.</p>' + t[k:]
    edit_html(w, ADM, fn)


def t_parcel_in_two_groups(w):
    r, rl = recs(w)
    a, b = [x for x in rl if x['stream'] == 'county_tax_mail_group'][:2]
    extra = next(p for p in b['fields']['parcel_numbers'] if p not in a['fields']['parcel_numbers'])
    a['fields']['parcel_numbers'] = sorted(a['fields']['parcel_numbers'] + [extra])
    save_recs(w, r)


def t_account_rows_line(w):
    _, m = manifest(w)
    v = next(t for t in m['totals'] if t['id'] == 'T33')['value']
    p = os.path.join(w, 'bundle', 'report', '01-record.md')
    ls = open(p, encoding='utf-8').read().split('\n')
    i = next(i for i, l in enumerate(ls) if l.startswith('- T33.'))
    assert f'{v:,}' in ls[i]
    ls[i] = ls[i].replace(f'{v:,}', f'{v + 1:,}')
    open(p, 'w', encoding='utf-8').write('\n'.join(ls))


def t_cover_short(w):
    edit_html(w, PUB, lambda t: re.sub(r"(<p class='synopsis'>)(.*?)(</p>)", lambda m: m.group(1) + m.group(2).split('. ')[0] + '.' + m.group(3), t, count=1, flags=re.S))


def t_spine_row(w):
    _, rl = recs(w)
    rid = next(x['record_id'] for x in rl if x['stream'] == 'county_hud_address_match')
    sp = jload(w, 'spine.json')
    kept = [x for x in sp if x.get('record_id') != rid]
    assert len(kept) < len(sp)
    jsave(w, 'spine.json', kept)


def t_gap_dropped(w):
    g = jload(w, 'gaps.json')
    gl = g['gaps'] if isinstance(g, dict) else g
    del gl[next(i for i, x in enumerate(gl) if 'other 38 Washington counties' in x['required_item'] and x['required_item'].startswith('Parcels'))]
    jsave(w, 'gaps.json', g)


TESTS = list(ns['TESTS']) + [
    ('one latest deed record removed', 'KC_STREAMS', t_stream),
    ('two buyer-name groups swap their names', 'KC_FINGERPRINTS', t_fingerprint),
    ('exempt-account finding: units changed', 'KC_FINDINGS', t_finding_units),
    ("bulk-sale finding: a sale's price changed in its list", 'KC_BULK_ROWS', t_bulk_price),
    ('a latest deed record points at an older sale', 'KC_LATEST', t_latest),
    ('T37: rows set aside changed', 'X34', t_set_aside),
    ('a county law quote cut short', 'KC_LAW', t_law),
    ("a property's county cell loses a parcel", 'KC_GRID', t_grid),
    ('synopsis county section: complex count changed', 'KC_SYN', t_synopsis),
    ('buyer-name table loses a row (admin edition)', 'KC_ENT', t_ent_row),
    ('a county page title changed (public edition)', 'KC_TITLES', t_title),
    ('a county page moved before an earlier page', 'KC_TITLES', t_county_page_early),
    ('the last two earlier pages swapped', 'XC_PACKET', t_earlier_pages_swapped),
    ('county coverage row count changed', 'P07', t_coverage),
    ('sum of sale prices over rows printed', 'X32', t_price_sum),
    ("a latest buyer called the owner ('owned by')", 'X33', add_statement(F15, 'Each complex is owned by its latest buyer.')),
    ('unmatched complexes called unsubsidized', 'X35', add_report_line('- The complexes at other addresses are unsubsidized.')),
    ("the assessor's class printed as a count of subsidized complexes", 'X36', t_subsidized_count),
    ('a tax-mail group labeled as the same entity', 'X37', t_group_label),
    ('the exemption described as tax lost', 'X38', add_statement(F14, 'The tax lost to these exemptions is large.')),
    ('a complex of fewer than 5 units carries its name', 'X39', t_small_complex_named),
    ('a refused deed party printed in the admin edition', 'X39', t_refused_party_printed),
    ("affiliate sales said to show common control", 'X40', add_statement(F15, 'The buyer and the seller are under common control.')),
    ("a sale record carries another county's FIPS", 'X41', t_fips),
    ('the distress page prints an excise number of its sales', 'X42', t_distress_row),
    ('a parcel put in a second tax-mail group', 'X43', t_parcel_in_two_groups),
    ("T33's report line: account rows changed", 'X44', t_account_rows_line),
    ('a line says county parcel records were not reached', 'X45', add_report_line('- County parcel records were not reached.')),
    ('cover synopsis cut to one sentence', 'COVER', t_cover_short),
    ('a county address match left out of the spine', 'X10', t_spine_row),
    ("the other 38 counties' gap removed", 'GAPS', t_gap_dropped),
]

base_fail, g0 = grade(fresh('t0'))
shutil.rmtree(os.path.join(WORK, 't0'), ignore_errors=True)
res = {'grader_sha256': hashlib.sha256(open(GRADER, 'rb').read()).hexdigest(),
       'packet_checks_sha256': g0.get('packet_checks_sha256'), 'xc_checks_sha256': g0.get('xc_checks_sha256'), 'kc_checks_sha256': g0.get('kc_checks_sha256'),
       'key': os.path.basename(KEY), 'source': SRC,
       'unaltered': 'all graded items pass' if not base_fail else f'unaltered copy fails {base_fail}',
       'unaltered_passed': f"{g0['passed']}/{g0['of']}", 'tests': []}
from concurrent.futures import ThreadPoolExecutor


def run_one(i_name_item_fn):
    i, (name, item, fn) = i_name_item_fn
    w = fresh(f't{i}')
    try:
        fn(w)
        fails, _ = grade(w)
        new = [x for x in fails if x not in base_fail]
        return {'test': name, 'expected_item': item, 'caught': item in new, 'new_failures': new}
    except Exception as e:
        return {'test': name, 'expected_item': item, 'caught': False, 'error': repr(e)[:300]}
    finally:
        shutil.rmtree(w, ignore_errors=True)


with ThreadPoolExecutor(int(os.environ.get('TAMPER_WORKERS', '3'))) as ex:
    res['tests'] = list(ex.map(run_one, enumerate(TESTS, 1)))
res['caught'] = f"{sum(t['caught'] for t in res['tests'])} of {len(res['tests'])}"
json.dump(res, open(OUT, 'w'), indent=1)
print(res['unaltered'], res['unaltered_passed'], res['caught'])
for t in res['tests']:
    print(' ', 'CAUGHT' if t['caught'] else 'MISSED', t['test'], t.get('new_failures', t.get('error')))
