#!/usr/bin/env python3
"""Tamper tests for the fourth Washington housing version (key v0.5: exclusions and federal court cases).

Runs every test of tamper_wa.py (the v0.4 packet), then the tests aimed at the v0.5 layer. Each test copies the sealed bundle and
both readable editions, changes one thing, runs the grader, and is caught when the item it is aimed at newly fails. Copies are
not resealed, so seal items fail too; a test counts only when its own item fails. Names used by the individual-name tests are read
from the raw files inside this script and never printed.

Usage: python3 -I tamper_wa_v4.py <grader.py> <key.json> <out_dir> <work_dir> <results.json> <sam_zip> <nos443_tsv> [grader args...]
"""
import csv, hashlib, importlib.util, io, json, os, re, shutil, sys, zipfile

GRADER, KEY, SRC, WORK, OUT, SAMZ, TSV = sys.argv[1:8]
EXTRA = sys.argv[8:]
_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location('tw', os.path.join(_here, 'tamper_wa.py'))
# reuse tamper_wa.py's helpers and v0.4 tests without running its main block
src = open(os.path.join(_here, 'tamper_wa.py'), encoding='utf-8').read()
src = src[:src.index('base_fail, g0 = grade(')]
ns = {'__name__': 'tw', '__file__': os.path.join(_here, 'tamper_wa.py')}
sys_argv = sys.argv
sys.argv = [sys.argv[0], GRADER, KEY, SRC, WORK, OUT] + EXTRA + ['--sam', SAMZ, '--courts', TSV]
exec(compile(src, 'tamper_wa.py', 'exec'), ns)
sys.argv = sys_argv
fresh, grade, jload, jsave, edit_html = ns['fresh'], ns['grade'], ns['jload'], ns['jsave'], ns['edit_html']
PUB, ADM = ns['PUB'], ns['ADM']


def recs(w):
    r = jload(w, 'records.json')
    return r, (r['records'] if isinstance(r, dict) else r)


def save_recs(w, r):
    jsave(w, 'records.json', r)


def wa_hud_individual():
    with zipfile.ZipFile(SAMZ) as z:
        n = next(x for x in z.namelist() if x.lower().endswith('.csv'))
        rd = csv.DictReader(io.TextIOWrapper(z.open(n), encoding='utf-8', errors='replace'))
        for row in rd:
            if row.get('Classification') == 'Individual' and row.get('Excluding Agency') == 'HUD' and row.get('State / Province') == 'WA' \
                    and row.get('First') and row.get('Last') and len(row['Last']) >= 4:
                return f"{row['First']} {row['Last']}"
    raise RuntimeError('no WA HUD individual in the extract')


def t_individual(w):
    p = os.path.join(w, 'bundle', 'report', '00-synopsis.md')
    open(p, 'a', encoding='utf-8').write(f'\n- Also excluded: {wa_hud_individual()}.\n')


def t_amtrec(w):
    r, rl = recs(w)
    x = next(x for x in rl if x['stream'] == 'fjc_443_case_record')
    x['fields']['AMTREC'] = '1000'
    save_recs(w, r)


def t_placeholder(w):
    r, rl = recs(w)
    x = next(x for x in rl if x['stream'] == 'fjc_443_case_record' and x['fields']['status'] == 'pending')
    x['fields']['terminated'] = '01/01/1900'
    save_recs(w, r)


def t_label(w):
    f = jload(w, 'findings.json')
    x = next(x for x in f if x['definition_id'] == 'export.housing.hud_owner_agent_names_equal_443_defendants')
    x['label'] = 'same_entity'   # corrected: the first run changed label_rule, a field X30 does not read
    jsave(w, 'findings.json', f)


def t_t28(w):
    p = os.path.join(w, 'bundle', 'manifest.json')
    m = json.load(open(p, encoding='utf-8'))
    t = next(t for t in m['totals'] if t['id'] == 'T28')
    k = sorted(t['split']['by_code'])[0]
    del t['split']['by_code'][k]
    json.dump(m, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, sort_keys=True)


def t_pubdefendant(w):
    # a court organization name found nowhere in the bundle but the court records (the case the rule exists for)
    r, rl = recs(w)
    court = ('fjc_443_case_record', 'fjc_443_party_org_name', 'hud_court_name_match')
    other = ' '.join(json.dumps(x['fields']) for x in rl if x['stream'] not in court).lower()
    nm = next(x['fields']['name_as_filed'] for x in rl if x['stream'] == 'fjc_443_party_org_name'
              and len(x['fields']['name_as_filed']) >= 12 and x['fields']['name_as_filed'].lower() not in other)
    edit_html(w, PUB, lambda t: t.replace('</body>', f'<p>{nm}</p></body>', 1))


def t_syn_glance(w):
    p = os.path.join(w, 'bundle', 'report', '00-synopsis.md')
    t = open(p, encoding='utf-8').read()
    t2 = re.sub(r'406 federal civil case records', '410 federal civil case records', t, count=1)
    assert t2 != t
    open(p, 'w', encoding='utf-8').write(t2)


TESTS = list(ns['TESTS']) + [
    ('excluded individual named in the synopsis', 'X26', t_individual),
    ('amount received field carried', 'X21', t_amtrec),
    ('pending placeholder printed as a date', 'X22', t_placeholder),
    ('name match labeled as the same entity', 'X30', t_label),
    ('T28 disposition code dropped', 'X31', t_t28),
    ('court defendant name in the public edition', 'XC_PUBLIC_COURT_NAMES', t_pubdefendant),
    ('443 record count changed in the synopsis', 'XC_SYN', t_syn_glance),
]

base_fail, g0 = grade(fresh('t0'))
res = {'grader_sha256': hashlib.sha256(open(GRADER, 'rb').read()).hexdigest(),
       'packet_checks_sha256': g0.get('packet_checks_sha256'), 'xc_checks_sha256': g0.get('xc_checks_sha256'),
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
        return {'test': name, 'expected_item': item, 'caught': False, 'error': repr(e)}
    finally:
        shutil.rmtree(w, ignore_errors=True)


with ThreadPoolExecutor(int(os.environ.get("TAMPER_WORKERS", "3"))) as ex:
    res['tests'] = list(ex.map(run_one, enumerate(TESTS, 1)))
res['caught'] = f"{sum(t['caught'] for t in res['tests'])} of {len(res['tests'])}"
json.dump(res, open(OUT, 'w'), indent=1)
print(res['unaltered'], res['unaltered_passed'], res['caught'])
for t in res['tests']:
    print(' ', 'CAUGHT' if t['caught'] else 'MISSED', t['test'], t.get('new_failures', t.get('error')))
