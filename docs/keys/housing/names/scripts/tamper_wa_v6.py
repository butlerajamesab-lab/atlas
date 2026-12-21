#!/usr/bin/env python3
"""Tamper tests for the sixth Washington housing version (key v0.8: people the records name).

Two sets. 'names' holds the tests aimed at the names layer's own items (NM_*, X46 to X56, SCREEN, BLOCKED). 'earlier' holds the
tests of tamper_wa_v5.py (the v0.4 packet, the v0.5 exclusions and court layer, the v0.6 county layer) apart from the three that
keys v0.7 and v0.8 reverse, which are listed in REVERSED with the reason and are not run:
  * an excluded individual named in the synopsis (the names decision names them, as the exclusion list writes them);
  * a complex of fewer than 5 units carrying its name (the key now carries every complex name the county publishes);
  * a deed party the organization rule refuses printed in the admin edition (such a party is now a named record).

Each test copies the sealed bundle and both readable editions, changes one thing, runs the grader, and is caught when the item it
is aimed at newly fails. Copies are not resealed, so seal items fail too; a test counts only when its own item fails.

Names. A test that needs a name reads it inside this script, from the sealed records, from the Attorney General file or from the
screen list given; nothing read there is printed, logged or written to the results file. Results hold test titles, item IDs and
counts only.

Usage: python3 -I tamper_wa_v6.py <grader.py> <key.json> <out_dir> <work_dir> <results.json> <sam_zip> <nos443_tsv>
                                  <king_county_raw_dir> [grader args: --blocked <screen list> --inputs <raw inputs folder>]
<out_dir> holds bundle/ and the two editions (…-public.html, …-admin.html).
TAMPER_SET = names (default) | earlier | all.  TAMPER_WORKERS sets how many run at once (default 3).  TAMPER_DRY=1 alters and grades nothing.  TAMPER_ONLY=3,17 runs only those numbers.
"""
import csv, hashlib, json, os, re, shutil, subprocess, sys, threading, traceback

GRADER, KEY, SRC, WORK, OUT, SAMZ, TSV, KCDIR = sys.argv[1:9]
EXTRA = sys.argv[9:]
SET = os.environ.get('TAMPER_SET', 'names')
_here = os.path.dirname(os.path.abspath(__file__))
_v5 = os.path.join(_here, '..', '..', 'king-county', 'scripts', 'tamper_wa_v5.py')
# reuse tamper_wa_v5.py's helpers and tests (which reuse the earlier scripts') without running its main block
src = open(_v5, encoding='utf-8').read()
src = src[:src.index('\nbase_fail, g0 = grade(')]
ns = {'__name__': 'tw5', '__file__': os.path.abspath(_v5)}
_argv = sys.argv
sys.argv = [sys.argv[0], GRADER, KEY, SRC, WORK, OUT, SAMZ, TSV, KCDIR] + EXTRA
exec(compile(src, 'tamper_wa_v5.py', 'exec'), ns)
sys.argv = _argv
fresh, jload, jsave, edit_html, recs, save_recs = (ns[k] for k in ('fresh', 'jload', 'jsave', 'edit_html', 'recs', 'save_recs'))
manifest, save_manifest = ns['manifest'], ns['save_manifest']
PUB, ADM = ns['PUB'], ns['ADM']
K = json.load(open(KEY, encoding='utf-8'))
opt = lambda o: EXTRA[EXTRA.index(o) + 1] if o in EXTRA else None
BLOCKED, INPUTS = opt('--blocked'), opt('--inputs')
NS = list(K['streams_v0_7']['streams'])
F23, F24 = list(K['packet_format']['v0_7']['finding_titles'])
SECTION = K['synopsis']['v0_7']['section']
REVERSED = {
    'excluded individual named in the synopsis': 'keys v0.7 and v0.8 name HUD-excluded individuals as the exclusion list writes them',
    'a complex of fewer than 5 units carries its name': 'key v0.7 carries every complex name the county publishes',
    'a refused deed party printed in the admin edition': 'key v0.7 names a deed party the organization rule does not read, as the deed record writes it',
}


def grade(w, blocked=None):
    """The grader with every raw file; `blocked` gives one test another screen list."""
    j = os.path.join(w, 'g.json')
    extra = list(EXTRA)
    if blocked:
        extra[extra.index('--blocked') + 1] = blocked
    subprocess.run([sys.executable, '-I', GRADER, KEY, os.path.join(w, 'bundle')] + extra + ['--kc', KCDIR, '--sam', SAMZ, '--courts', TSV,
                    '--readable', os.path.join(w, PUB), '--readable', os.path.join(w, ADM), '--json', j], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    g = json.load(open(j))
    return sorted(g['failed']), g


def stream(rl, s):
    return [x for x in rl if x['stream'] == s]


def total(m, tid):
    return next(t for t in m['totals'] if t['id'] == tid)


def syn_path(w):
    return os.path.join(w, 'bundle', 'report', K['synopsis']['file'].split('/', 1)[1])


def syn_section(w):
    p = syn_path(w)
    t = open(p, encoding='utf-8').read()
    i = t.index(next(l for l in t.splitlines() if l.startswith('## ') and SECTION in l))
    j = t.find('\n## ', i + 1)
    return p, t, i, (j if j > i else len(t))


def add_names_line(sentence):
    """One sentence of the bundle's own writing, put at the end of the synopsis section on names."""
    def fn(w):
        p, t, i, j = syn_section(w)
        open(p, 'w', encoding='utf-8').write(t[:j].rstrip('\n') + '\n\n' + sentence + '\n' + t[j:])
    return fn


_text_lock, _text = threading.Lock(), {}


def sealed_text():
    """Every sealed file and both editions, lower case (read once; used only to choose a name that is not already there)."""
    with _text_lock:
        if 'all' not in _text:
            parts = [open(os.path.join(rt, f), encoding='utf-8', errors='replace').read() for rt, _, fs in os.walk(os.path.join(SRC, 'bundle')) for f in fs]
            parts += [open(os.path.join(SRC, f), encoding='utf-8').read() for f in (PUB, ADM)]
            _text['all'] = '\n'.join(parts).lower()
        return _text['all']


def screen_lines():
    return [x.strip().lower() for x in open(BLOCKED, encoding='utf-8') if x.strip() and not x.startswith('#')]


def tenant_category_names():
    norm = lambda v: ' '.join(str(v or '').lower().split())
    out = set()
    with open(os.path.join(INPUTS, 'wa_ag_all.csv'), newline='', encoding='utf-8') as fh:
        for r in csv.DictReader(fh):
            if 'MH Tenant' in r['businesscategory'] and norm(r['business']):
                out.add(norm(r['business']))
    return out


def screen_pick(tenant):
    """A line of the screen list that is nowhere in the sealed bundle: of the tenant category, or a refused court name. Never printed."""
    tn, allt = tenant_category_names(), sealed_text()
    return next(n for n in sorted(screen_lines(), key=lambda n: (-len(n), n))
                if (n in tn) == tenant and len(n.split()) >= 2 and len(n) >= 12 and n not in allt)


# ── the names layer's own items ──
def t_ruledoc(w):
    p, m = manifest(w)
    m['names_layer']['rule_document'] = 'rules/another-rule.md'
    save_manifest(p, m)


def t_stream_record(w):
    r, rl = recs(w)
    del rl[next(i for i, x in enumerate(rl) if x['stream'] == 'county_tax_account_attention_line')]
    save_recs(w, r)


def t_stream_visibility(w):
    r, rl = recs(w)
    x = stream(rl, 'fjc_443_individual_defendant_named')[0]
    x['visibility'] = 'public'
    x.pop('visibility_reason', None)
    save_recs(w, r)


def t_total(w):
    p, m = manifest(w)
    total(m, 'T45')['value'] += 1
    save_manifest(p, m)


def t_total_label(w):
    p, m = manifest(w)
    del total(m, 'T49')['label']
    save_manifest(p, m)


def t_finding_rests(w):
    fs = jload(w, 'findings.json')
    next(x for x in fs if x['definition_id'] == F23)['record_ids'].pop()
    jsave(w, 'findings.json', fs)


def t_finding_label(w):
    fs = jload(w, 'findings.json')
    next(x for x in fs if x['definition_id'] == F24)['label'] = 'same_entity'
    jsave(w, 'findings.json', fs)


def t_raw_attention(w):
    r, rl = recs(w)
    stream(rl, 'county_tax_account_attention_line')[0]['fields']['attention_line_as_published'] += ' X'
    save_recs(w, r)


def t_raw_contacts_swapped(w):
    r, rl = recs(w)
    cs = stream(rl, 'seattle_registration_contact_name')
    a = cs[0]
    b = next(x for x in cs if x['fields']['property_contact_name_as_published'] != a['fields']['property_contact_name_as_published'])
    k = 'property_contact_name_as_published'
    a['fields'][k], b['fields'][k] = b['fields'][k], a['fields'][k]
    save_recs(w, r)


def t_syn_number(w):
    _, m = manifest(w)
    v = total(m, 'T44')['value']
    p, t, i, j = syn_section(w)
    assert f'{v:,}' in t[i:j]
    open(p, 'w', encoding='utf-8').write(t[:i] + t[i:j].replace(f'{v:,}', f'{v + 1:,}') + t[j:])


def t_syn_phrase(w):
    p, t, i, j = syn_section(w)
    sec = re.sub('never named', 'left out', t[i:j], flags=re.I)
    assert sec != t[i:j]
    open(p, 'w', encoding='utf-8').write(t[:i] + sec + t[j:])


def drop_last_row(ed, strm):
    def fn(w):
        def g(t):
            i = t.index(f"<table class='ents names' data-stream='{strm}'")
            j = t.index('</table>', i)
            rows = re.findall(r'<tr[^>]*>.*?</tr>', t[i:j], re.S)
            return t[:i] + t[i:j].replace(rows[-1], '', 1) + t[j:]
        edit_html(w, ed, g)
    return fn


def t_vectors(w):
    _, rl = recs(w)
    rid = stream(rl, 'county_deed_party_named')[0]['record_id']
    cv = jload(w, 'cross_vector.json')
    c = next(c for x in cv if x.get('view') == 'property' for c in x['cells'] if c['record_ids'])
    c['record_ids'] = c['record_ids'] + [rid]
    jsave(w, 'cross_vector.json', cv)


def t_public_deed_name(w):
    _, rl = recs(w)
    other = ' '.join(json.dumps(x['fields'], ensure_ascii=False) for x in rl if x['stream'] not in NS).lower()
    ents = ' '.join(json.dumps(e, ensure_ascii=False) for e in jload(w, 'entities.json')).lower() if os.path.exists(os.path.join(w, 'bundle', 'data', 'entities.json')) else ''
    allt = sealed_text()
    pub = open(os.path.join(w, PUB), encoding='utf-8').read().lower()
    pick = None
    for x in stream(rl, 'county_deed_party_named'):
        n = ' '.join(x['fields']['party_as_recorded'].split())
        low = n.lower()
        if len(low.split()) >= 3 and len(low) >= 16 and re.fullmatch(r'[a-z ]+', low) and low not in other and low not in pub and allt.count(low) <= 4 and ents.count(low) <= 2:
            pick = n
            break
    assert pick, 'no deed party found'
    edit_html(w, PUB, lambda t: t.replace('</body>', f'<p>{pick}</p></body>', 1))   # never printed by this script


def t_tenant_field(w):
    r, rl = recs(w)
    next(x for x in rl if x['stream'] not in NS)['fields']['tenant_name'] = 'x'
    save_recs(w, r)


def t_tenant_name_printed(w):
    n = screen_pick(tenant=True)
    open(os.path.join(w, 'bundle', 'report', '01-record.md'), 'a', encoding='utf-8').write(f'\n- Note: {n}.\n')   # never printed by this script


def t_refused_court_name_printed(w):
    n = screen_pick(tenant=False)
    edit_html(w, ADM, lambda t: t.replace('</body>', f'<p>{n}</p></body>', 1))   # never printed by this script


def t_screen_short(w):
    tn = tenant_category_names()
    ls = [x for x in open(BLOCKED, encoding='utf-8')]
    i = next(i for i, x in enumerate(ls) if x.strip().lower() in tn)
    p = os.path.join(w, 'screen-short.txt')
    open(p, 'w', encoding='utf-8').writelines(ls[:i] + ls[i + 1:])
    return {'blocked': p}


def t_deed_unreached(w):
    r, rl = recs(w)
    x = json.loads(json.dumps(stream(rl, 'county_deed_party_named')[0]))
    f = x['fields']
    f['position_in_field'] = 97
    x['entity_id'] = x['entity_id'].rsplit(':', 1)[0] + ':' + ('B' if f['side'] == 'buyer' else 'S') + '97'
    x['record_id'] = hashlib.sha256((x['record_id'] + 'x').encode()).hexdigest()[:len(x['record_id'])]
    rl.append(x)
    save_recs(w, r)


def sam_field(key, value):
    def fn(w):
        r, rl = recs(w)
        stream(rl, 'sam_hud_excluded_individual')[0]['fields'][key] = value
        save_recs(w, r)
    return fn


def t_court_cited_public(w):
    _, rl = recs(w)
    rid = stream(rl, 'fjc_443_individual_defendant_named')[0]['record_id'][:12]
    edit_html(w, PUB, lambda t: t.replace('</body>', f'<p>See [R:{rid}].</p></body>', 1))


def t_fifth_number(w):
    p, m = manifest(w)
    total(m, 'T36')['detail']['buyer']['parties_not_kept'] += 1
    save_manifest(p, m)


def t_kind_person(w):
    r, rl = recs(w)
    stream(rl, 'county_deed_party_named')[0]['fields']['kind'] = 'person'
    save_recs(w, r)


def t_court_heading(w):
    edit_html(w, ADM, lambda t: t.replace('First-listed defendants not read as organizations, in cases the United States brought', 'Individuals the United States sued'))


def t_court_not_shown(w):
    f = jload(w, 'findings.json')
    hit = 0
    for x in f:
        for i, l in enumerate(x.get('not_shown', [])):
            if l.startswith('Defendants: a name the organization rule accepts is named'):
                x['not_shown'][i] = 'Defendants: an organization is named when the organization rule accepts the name, and an individual when the United States sued'
                hit += 1
    assert hit, 'no court finding carries the not-shown line'
    jsave(w, 'findings.json', f)


def t_court_report_line(w):
    p = os.path.join(w, 'bundle', 'report', '02-findings.md')
    open(p, 'a', encoding='utf-8').write('\n- An individual first-listed defendant in any other case is counted.\n')


NAMES_TESTS = [
    ("the manifest names another rule document", 'NM_RULEDOC', t_ruledoc),
    ('one attention line record removed', 'NM_STREAMS', t_stream_record),
    ('a named court defendant record marked public', 'NM_STREAMS', t_stream_visibility),
    # First run (2026-12-21): this test was aimed at NM_TOTALS and counted as missed. The change was caught, by T45's own item, which compares the
    # manifest's value with the key; NM_TOTALS reads what that item does not (visibility, label, unit, and the recount from the sealed records).
    # The test now names the item that catches it, and the next test is aimed at NM_TOTALS.
    ('T45: value changed', 'T45', t_total),
    ('T49 loses its shared-detail label', 'NM_TOTALS', t_total_label),
    ('the buyer-name finding loses one of its group records', 'NM_FINDINGS', t_finding_rests),
    ("an attention line's text changed", 'NM_RAW', t_raw_attention),
    ('two Seattle registrations swap their contact names', 'NM_RAW', t_raw_contacts_swapped),
    ('synopsis names section: attention line count changed', 'NM_SYN', t_syn_number),
    ("synopsis names section: 'never named' taken out", 'NM_SYN', t_syn_phrase),
    ('excluded individuals table loses a row (public edition)', 'NM_PACKET', drop_last_row(PUB, 'sam_hud_excluded_individual')),
    ('named court defendants table loses a row (admin edition)', 'NM_PACKET', drop_last_row(ADM, 'fjc_443_individual_defendant_named')),
    ('a property cell cites a deed party record', 'NM_VECTORS', t_vectors),
    ('a deed party printed in the public edition', 'NM_PUBLIC', t_public_deed_name),
    ('a record carries a tenant name field', 'X46', t_tenant_field),
    ('a tenant-category name written into the report', 'X46', t_tenant_name_printed),
    ('a deed party record the deed rule does not reach', 'X47', t_deed_unreached),
    ('an attention line called the owner', 'X48', add_names_line('The attention line names the owner of the parcel.')),
    ('a registered contact called the landlord', 'X49', add_names_line('Each registered property contact is the landlord.')),
    ('the same name on two records called one person', 'X50', add_names_line('Two records with one name show the same person.')),
    ('the contact-name finding labeled as the same entity', 'X50', t_finding_label),
    ('an excluded individual tied to a HUD property', 'X51', sam_field('hud_property_ids', ['800000000'])),
    ("an excluded individual's ZIP code carried", 'X52', sam_field('Zip Code', '00000')),
    ('a named court defendant record cited in the public edition', 'X53', t_court_cited_public),
    ('an exclusion written as fraud', 'X54', add_names_line('HUD excluded these people for fraud.')),
    ("T36: the fifth version's parties-not-kept count changed", 'X55', t_fifth_number),
    ('deed parties called people as a fact', 'X56', add_names_line('These parties are people.')),
    ("a deed party record's kind set to person", 'X56', t_kind_person),
    # Added 2026-12-21 with the widened reading of X56: the first sixth-version build said these things of court defendants and passed.
    ('the admin court table headed as individuals the United States sued', 'X56', t_court_heading),
    ("a court finding's not-shown line calls a defendant an individual", 'X56', t_court_not_shown),
    ('a report line speaks of an individual first-listed defendant', 'X56', t_court_report_line),
    ('the screen list given lacks a tenant-category name', 'SCREEN', t_screen_short),
    ('a refused court name printed in the admin edition', 'BLOCKED', t_refused_court_name_printed),
]
EARLIER_TESTS = [t for t in ns['TESTS'] if t[0] not in REVERSED]
assert len(ns['TESTS']) - len(EARLIER_TESTS) == len(REVERSED), 'a reversed test was not found by its title'
TESTS = {'names': NAMES_TESTS, 'earlier': EARLIER_TESTS, 'all': EARLIER_TESTS + NAMES_TESTS}[SET]

DRY = os.environ.get('TAMPER_DRY') == '1'   # alter every copy and grade none: shows that each test changes what it means to
base_fail, g0 = ([], {'passed': None, 'of': None}) if DRY else grade(fresh('t0'))
shutil.rmtree(os.path.join(WORK, 't0'), ignore_errors=True)
res = {'grader_sha256': hashlib.sha256(open(GRADER, 'rb').read()).hexdigest(),
       **{k: g0.get(k) for k in g0 if k.endswith('_checks_sha256')},
       'key': os.path.basename(KEY), 'source': SRC, 'set': SET,
       'not_run_reversed_by_the_names_decision': REVERSED if SET != 'names' else None,
       'unaltered': 'all graded items pass' if not base_fail else f'unaltered copy fails {base_fail}',
       'unaltered_passed': f"{g0['passed']}/{g0['of']}", 'tests': []}
from concurrent.futures import ThreadPoolExecutor


def run_one(i_name_item_fn):
    i, (name, item, fn) = i_name_item_fn
    w = fresh(f't{i}')
    try:
        how = fn(w) or {}
        if DRY:
            return {'test': name, 'expected_item': item, 'caught': None, 'altered': True}
        fails, _ = grade(w, **how)
        new = [x for x in fails if x not in base_fail]
        return {'test': name, 'expected_item': item, 'caught': item in new, 'new_failures': new}
    except Exception as e:
        # never the message: it can hold a name
        return {'test': name, 'expected_item': item, 'caught': False, 'error': f'{type(e).__name__} at line {traceback.extract_tb(e.__traceback__)[-1].lineno}'}
    finally:
        shutil.rmtree(w, ignore_errors=True)


# TAMPER_ONLY=3,17 runs only those tests of the set, by their number in it (used to run again, alone, a test whose grader the machine
# stopped for lack of memory); the result then says which numbers it holds
ONLY = sorted({int(x) for x in os.environ.get('TAMPER_ONLY', '').split(',') if x.strip()})
if ONLY:
    res['only_tests_numbered'] = ONLY
with ThreadPoolExecutor(int(os.environ.get('TAMPER_WORKERS', '3'))) as ex:
    res['tests'] = list(ex.map(run_one, [(i, t) for i, t in enumerate(TESTS, 1) if not ONLY or i in ONLY]))
res['caught'] = f"{sum(bool(t['caught']) for t in res['tests'])} of {len(res['tests'])}"
json.dump(res, open(OUT, 'w'), indent=1)
print(res['unaltered'], res['unaltered_passed'], res['caught'])
for t in res['tests']:
    print(' ', 'CAUGHT' if t['caught'] else 'MISSED', t['test'], t.get('new_failures', t.get('error')))
