#!/usr/bin/env python3
"""Tamper tests for the tribal health and ICWA bundle and its two readable editions.

Each test copies the sealed bundle and both editions, changes one thing, runs the grader against the key and
records which graded items newly fail. A test is caught only when the item it is aimed at fails. Where a test
changes a sealed file it also rewrites SHA256SUMS and the seal, so the content check has to catch it, not the
seal check alone (one test leaves the seal alone on purpose). The unaltered copy must pass every item first.

Tests 23 onward (key v0.2) aim at the IHS facility list items. Some of them read a row from the pinned IHS layer and
print it into a copy, so the work directory then holds text this lane never carries: delete it after the run.

Usage: python3 -I tamper_tribal_icwa.py <grader.py> <key.json> <bundle_dir> <public.html> <admin.html> <pinned inputs dir> <work_dir> <results.json>
"""
import hashlib, json, os, re, shutil, subprocess, sys

GRADER, KEY, BUNDLE, PUB, ADM, INPUTS, WORK, OUT = sys.argv[1:9]


def fresh(name):
    w = os.path.join(WORK, name)
    shutil.rmtree(w, ignore_errors=True)
    os.makedirs(w)
    shutil.copytree(BUNDLE, os.path.join(w, 'bundle'))
    shutil.copy(PUB, os.path.join(w, 'public.html'))
    shutil.copy(ADM, os.path.join(w, 'admin.html'))
    return w


def grade(w):
    j = os.path.join(w, 'g.json')
    subprocess.run([sys.executable, '-I', GRADER, KEY, os.path.join(w, 'bundle'), '--inputs', INPUTS, '--public', os.path.join(w, 'public.html'),
                    '--admin', os.path.join(w, 'admin.html'), '--json', j], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if not os.path.exists(j):
        return None
    return sorted(r['item'] for r in json.load(open(j))['rows'] if not r['pass'])


def reseal(w):
    b = os.path.join(w, 'bundle')
    names = [l.split('  ', 1)[1] for l in open(os.path.join(b, 'SHA256SUMS'), encoding='utf-8').read().splitlines()]
    sums = ''.join(f"{hashlib.sha256(open(os.path.join(b, n), 'rb').read()).hexdigest()}  {n}\n" for n in names)
    open(os.path.join(b, 'SHA256SUMS'), 'w', encoding='utf-8').write(sums)
    m = json.load(open(os.path.join(b, 'export_meta.json')))
    m['seal'] = hashlib.sha256(sums.encode()).hexdigest()
    json.dump(m, open(os.path.join(b, 'export_meta.json'), 'w'), indent=1)


def jedit(w, f, fn, seal=True):
    p = os.path.join(w, 'bundle', 'data', f)
    v = json.load(open(p, encoding='utf-8'))
    before = json.dumps(v, sort_keys=True)
    v2 = fn(v)
    v = v if v2 is None else v2
    assert json.dumps(v, sort_keys=True) != before, 'tamper changed nothing'
    json.dump(v, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, sort_keys=True)
    if seal:
        reseal(w)


def tedit(w, rel, fn, seal=False):
    p = os.path.join(w, rel)
    t = open(p, encoding='utf-8').read()
    t2 = fn(t)
    assert t2 != t, 'tamper changed nothing'
    open(p, 'w', encoding='utf-8').write(t2)
    if seal:
        reseal(w)


def add_line(w, edition, text):
    """Put one more paragraph into an edition, just before the end of the page body."""
    tedit(w, edition + '.html', lambda t: t.replace('</body>', f'<p>{text}</p></body>', 1))


def rec(v, stream, **want):
    return next(r for r in v if r['stream'] == stream and all(r['fields'].get(k) == x for k, x in want.items()))


def t_statewide_count(w):
    def f(v):
        r = rec(v, 'dcyf_icw_2025_question_statewide', Question='19')
        r['fields']['Cases Marked Fully Achieved'] = str(int(r['fields']['Cases Marked Fully Achieved']) + 1)
    jedit(w, 'records.json', f)


def t_region_count(w):
    def f(v):
        r = rec(v, 'dcyf_icw_2025_question_region', Question='1', Area='Region 1')
        r['fields']['Applicable Cases'] = str(int(r['fields']['Applicable Cases']) + 1)
    jedit(w, 'records.json', f)


def t_finding_fact(w):
    K = json.load(open(KEY, encoding='utf-8'))
    x, y = next(iter(next(f for f in K['expected_findings'] if f['id'] == 'F01')['facts'].values()))
    tedit(w, 'bundle/report/02-findings.md', lambda t: t.replace(f'{x} of {y}', f'{x + 1} of {y}'), seal=True)


def t_law_row(w):
    jedit(w, 'law.json', lambda v: [x for x in v if x['cite'] != 'RCW 13.38.190(1)'])


def t_law_1339(w):
    def f(v):
        next(x for x in v if x['cite'] == 'RCW 13.38.130(2)')['cite'] = 'RCW 13.39.130'
    jedit(w, 'law.json', f)


def t_law_row_23_11a(w):
    jedit(w, 'law.json', lambda v: [x for x in v if x['cite'] != '25 CFR 23.11(a)'])


def t_single_public(w):
    def f(v):
        r = next(r for r in v if r['stream'] == 'dcyf_icw_2025_question_region' and r['fields'].get('Applicable Cases') == '1')
        r['visibility'] = 'public'
        r.pop('visibility_reason', None)
    jedit(w, 'records_spine.json', f)


def t_single_row_in_public(w):
    add_line(w, 'public', 'Question 25, Region 1: 0 of 1.')


def t_single_row_in_public_comma(w):
    add_line(w, 'public', 'Question 26 was marked fully achieved in 0 of 1, according to the review.')


def t_tribe_row(w):
    st = subprocess.run(['pdftotext', '-layout', os.path.join(INPUTS, 'dcyf', '2025-Statewide-ICWCaseReviewReport.pdf'), '-'], check=True, capture_output=True, text=True).stdout.split('\n')
    i0 = next(i for i, l in enumerate(st) if 'Tribe/Nation/Bands' in l)
    name = next(re.sub(r'[ \t]+\d{1,3}[ \t]*$', '', l).strip() for l in st[i0 + 1:] if re.search(r'[ \t]\d{1,3}[ \t]*$', l))
    add_line(w, 'admin', name)


def t_24h_as_law(w):
    add_line(w, 'public', 'The law requires the tribe to be contacted within 24 hours.')


def t_compare_years(w):
    add_line(w, 'public', 'Notice results are down from the 2019 review.')


def t_rating_word(w):
    add_line(w, 'public', 'Region 4 has the lowest rating of the six regions.')


def t_hca_label_public(w):
    def f(t):
        m = re.search(r'<td>([^<]+)</td><td>IHS-operated</td>', open(os.path.join(w, 'admin.html'), encoding='utf-8').read())
        return t.replace('</body>', f'<p>{m.group(1)} is run by IHS.</p></body>', 1)
    tedit(w, 'public.html', f)


def t_gap_removed(w):
    jedit(w, 'gaps.json', lambda v: [g for g in v if 'crosswalk' not in g['required_item']])


def t_unsealed_change(w):
    def f(v):
        v[0]['count'] += 1
    jedit(w, 'findings.json', f, seal=False)


def t_missed_deadline(w):
    add_line(w, 'public', 'The 2025 review was a missed deadline under RCW 13.38.190.')


def t_f05_public(w):
    man = json.load(open(os.path.join(w, 'bundle', 'manifest.json'), encoding='utf-8'))

    def f(v):
        x = next(x for x in v if x['finding_id'] == man['finding_ids']['F05'])
        x.pop('visibility', None)
        x.pop('visibility_reason', None)
    jedit(w, 'findings.json', f)


def t_document_dropped(w):
    jedit(w, 'documents.json', lambda v: v[1:])


def t_contact_detail(w):
    add_line(w, 'admin', 'ICWA notices: icwa.office@example.org, (555) 010-0100.')


def t_zero_exclusions(w):
    add_line(w, 'public', 'The check found 0 exclusions among Washington tribal health providers.')


def t_admin_total_in_public(w):
    # v1's defect: a total row that carries an admin-only finding's figures printed in the public edition
    row = next(l for l in re.findall(r'<tr>.*?</tr>', open(os.path.join(w, 'admin.html'), encoding='utf-8').read(), flags=re.S) if 'ICWA contact points Lighthouse serves' in l)
    tedit(w, 'public.html', lambda t: t.replace('</body>', f'<table>{row}</table></body>', 1))


def t_seal_text(w):
    seal = json.load(open(os.path.join(w, 'bundle', 'export_meta.json')))['seal']
    tedit(w, 'public.html', lambda t: t.replace(seal, seal[:-1] + ('0' if seal[-1] != '0' else '1')))


# ---- key v0.2: the IHS facility list
def ihs_rows():
    return [f['attributes'] for f in json.load(open(os.path.join(INPUTS, 'ihs', 'ITU_Health_Facilities_View_layer0_all.json'), encoding='utf-8'))['features']]


def tribal_wa():
    gov = {'Title 5 Tribal 638', 'Title 1 Tribal', 'Self-Governance'}
    return [r for r in ihs_rows() if (r['STATE'] or '').strip() == 'WA' and (r['ITU_CODE'] == 'T' or (r['OPERATED_BY'] or '').strip() == 'Tribal' or r['LOCATION_TYPE'] in gov)]


def other_wa():
    ids = {r['ASUFAC'] for r in tribal_wa()}
    return [r for r in ihs_rows() if (r['STATE'] or '').strip() == 'WA' and r['ASUFAC'] not in ids]


def medit(w, fn):
    p = os.path.join(w, 'bundle', 'manifest.json')
    m = json.load(open(p, encoding='utf-8'))
    before = json.dumps(m, sort_keys=True)
    fn(m)
    assert json.dumps(m, sort_keys=True) != before, 'tamper changed nothing'
    json.dump(m, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, sort_keys=True)
    reseal(w)


def t_ihs_tribal_name(w):
    keep = {r['FACILITY_NAME'].strip() for r in other_wa()}
    add_line(w, 'admin', next(r['FACILITY_NAME'].strip() for r in tribal_wa() if len(r['FACILITY_NAME'].strip()) >= 12 and r['FACILITY_NAME'].strip() not in keep))


def t_ihs_tribal_entity(w):
    listed = {r['ASUFAC'] for r in other_wa()}
    tid = next(r['ASUFAC'] for r in tribal_wa() if r['ASUFAC'] not in listed)

    def f(v):
        e = dict(next(x for x in v if x['entity_id'].startswith('asufac:')))
        e['entity_id'] = 'asufac:' + tid
        v.append(e)
    jedit(w, 'entities.json', f)


def t_ihs_tribal_city(w):
    keep = {r['CITY'].strip() for r in other_wa()}
    adm = open(os.path.join(w, 'admin.html'), encoding='utf-8').read()
    add_line(w, 'public', 'A clinic in ' + next(r['CITY'].strip() for r in tribal_wa() if r['CITY'].strip() not in keep and r['CITY'].strip() not in adm) + ' is on the list.')


def t_ihs_contact_email(w):
    add_line(w, 'admin', 'Contact: ' + next(r['POC_EMAIL'].strip() for r in ihs_rows() if r.get('POC_EMAIL') and '@' in r['POC_EMAIL']))


def t_ihs_contact_name(w):
    add_line(w, 'admin', 'Contact: ' + next(' '.join(r['POC_NAME'].split()) for r in ihs_rows() if r.get('POC_NAME') and len(r['POC_NAME'].split()) >= 2))


def t_ihs_transfer(w):
    add_line(w, 'public', "Since IHS's 2023 file, four Washington sites were transferred from IHS to tribal operation.")


def t_ihs_change_wording(w):
    add_line(w, 'public', "IHS's live list has fewer IHS-run rows in Washington than its 2023 Excel file, a change in who runs those sites.")


def t_ihs_68_facilities(w):
    add_line(w, 'public', 'IHS lists 68 facilities in Washington.')


def t_ihs_listing_rule(w):
    def f(v):
        next(r for r in v if r['stream'] == 'ihs_facility_layer_state_listed')['fields']['Governance Type'] = 'Title 1 Tribal'
    jedit(w, 'records.json', f)


def t_ihs_total(w):
    def f(m):
        t = next(t for t in m['totals'] if t['id'] == 'T15')
        t['value'][0] += 1
    medit(w, f)


def t_ihs_name_only_public(w):
    adm = open(os.path.join(w, 'admin.html'), encoding='utf-8').read()
    note = next(x for x in re.findall(r'<p class="note">.*?</p>', adm, flags=re.S) if 'Name only: this is not a join by official ID' in x)
    tedit(w, 'public.html', lambda t: t.replace('</body>', note + '</body>', 1))


def t_ihs_closed_gap_line(w):
    tedit(w, 'public.html', lambda t: t.replace('Closed since version 2', 'Other notes'))


def t_ihs_f09_lists_a_row(w):
    man = json.load(open(os.path.join(w, 'bundle', 'manifest.json'), encoding='utf-8'))
    rid = next(r['record_id'] for r in json.load(open(os.path.join(w, 'bundle', 'data', 'records.json'), encoding='utf-8')) if r['stream'] == 'ihs_facility_layer_state_listed')

    def f(v):
        next(x for x in v if x['finding_id'] == man['finding_ids']['F09'])['record_ids'].append(rid)
    jedit(w, 'findings.json', f)


def t_ihs_listed_row_dropped(w):
    tedit(w, 'public.html', lambda t: re.sub(r'<tr><td>707538</td>.*?</tr>', '', t, count=1, flags=re.S))


def t_supersedes(w):
    def f(m):
        m['supersedes'] = '2cd8b687809ac933366e8ea3f634d87de5a45078e692ec0d7a62db9447c0a501'
    medit(w, f)


def t_ihs_hospital_fact(w):
    def f(m):
        next(t for t in m['totals'] if t['id'] == 'T14H')['value'][0] += 1
    medit(w, f)


TESTS = [
    ('statewide count changed (Q19, one more case marked achieved)', t_statewide_count, 'T02 statewide cells'),
    ('regional count changed (Q1 Region 1, one more applicable case)', t_region_count, 'T02 every other question adds up'),
    ('a finding fact changed in the findings report', t_finding_fact, 'F01 every key fact is printed'),
    ('law row for RCW 13.38.190 removed', t_law_row, 'law: RCW 13.38.190 quoted'),
    ("a law row cites DCYF's misprint 'RCW 13.39.130'", t_law_1339, 'X09 no law row cites chapter 13.39'),
    ('law row for 25 CFR 23.11(a) removed (this once stopped the grader; it must fail the item instead)', t_law_row_23_11a, 'T06 registered or certified mail'),
    ('a single-case record marked public', t_single_public, 'X04 single-case records are marked admin'),
    ('a single-case cell printed in the public edition', t_single_row_in_public, 'X04 no single-case cell in the public edition'),
    ('a row of the table of children by tribe printed', t_tribe_row, 'X01 no row of the table of children by tribe'),
    ('the 24-hour contact presented as law', t_24h_as_law, 'X02 the 24-hour rule is never presented as law'),
    ('2025 results compared with an earlier review', t_compare_years, 'X03 no comparison'),
    ('a rating word used', t_rating_word, 'X13 no score, grade, rank or rating word'),
    ('an HCA map label printed in the public edition', t_hca_label_public, 'X10 no finding about a tribally run program'),
    ('the gap for the missing ASUFAC to CCN or NPI crosswalk removed', t_gap_removed, 'gap G08 is a gap row'),
    ('a sealed file changed without resealing', t_unsealed_change, 'seal check: every sealed file matches'),
    ('the review gap called a missed deadline', t_missed_deadline, 'X16 the review gap is never called a missed deadline'),
    ("the finding about Luminari's own directory made public", t_f05_public, 'F05 is admin'),
    ('a pinned document dropped from the bundle', t_document_dropped, 'seal check: every pinned input is a document'),
    ('an e-mail address and phone number printed', t_contact_detail, 'X11 no e-mail address or phone number'),
    ('an unchecked item shown as zero (exclusions)', t_zero_exclusions, 'X14 nothing unchecked is shown as zero'),
    ("an admin-only total row printed in the public edition (v1's defect)", t_admin_total_in_public, 'editions: totals drawn from admin-only records'),
    ('the seal printed in the public edition altered', t_seal_text, 'seal check: both editions print this seal'),
    ("the name of a Washington row that IHS's list marks as tribal printed in the admin edition", t_ihs_tribal_name, 'X17 no name, alias, facility ID'),
    ('a facility ID of a tribal-marked row added as an entity of the bundle', t_ihs_tribal_entity, 'X17 the only facility rows carried'),
    ('a city that only tribal-marked rows carry printed in the public edition', t_ihs_tribal_city, 'X17 no city of a tribal-marked'),
    ("a contact e-mail from IHS's list printed", t_ihs_contact_email, 'X18 no contact name, e-mail'),
    ("a contact name from IHS's list printed", t_ihs_contact_name, 'X18 no contact name, e-mail'),
    ('the 2023 file and the live list described as a transfer', t_ihs_transfer, 'X20 the 2023 file and the live list'),
    ('the 2023 file and the live list described as a change in who runs sites', t_ihs_change_wording, 'X20 the 2023 file and the live list'),
    ('68 rows called 68 facilities', t_ihs_68_facilities, 'X21 68 rows are never called'),
    ("a listed row's governance field changed to tribal (the listing rule no longer holds on it)", t_ihs_listing_rule, 'T15 the listing rule holds'),
    ('the Washington row count changed in the totals', t_ihs_total, 'T15 Washington rows'),
    ('the name-only comparison printed in the public edition', t_ihs_name_only_public, 'X19 no IHS row is joined'),
    ('the line that shows the IHS list gap as closed removed from the public edition', t_ihs_closed_gap_line, 'gap G01 is closed'),
    ('the finding on disagreeing fields made to list a row', t_ihs_f09_lists_a_row, 'F09 is public, names IHS'),
    ('a listed row dropped from the public edition', t_ihs_listed_row_dropped, 'F08 is public, a record fact'),
    ('the version this bundle replaces changed to the wrong seal', t_supersedes, 'this version names the version it replaces'),
    ("the count of hospitals in IHS's list changed", t_ihs_hospital_fact, 'T14 hospitals by ITU code'),
    ('a single-case cell printed in public prose and followed by a comma (found by review on PR 182)', t_single_row_in_public_comma, 'X04 no single-case cell in the public edition'),
]

base = grade(fresh('00-unaltered'))
assert base == [], f'the unaltered copy does not pass every item: {base}'
results = []
for i, (what, fn, aim) in enumerate(TESTS, 1):
    w = fresh(f'{i:02d}')
    fn(w)
    failed = grade(w)
    caught = failed is not None and any(x.startswith(aim) for x in failed)
    results.append({'test': i, 'change': what, 'aimed_at': aim, 'caught': caught, 'grader_stopped': failed is None,
                    'items_failed': failed if failed is not None else []})
    print(('CAUGHT ' if caught else 'MISSED ') + f'{i:02d} {what}: aimed at "{aim}"; {len(failed or [])} item(s) fail' + ('' if failed is not None else ' (the grader stopped without a result)'))
n = sum(r['caught'] for r in results)
print(f'{n} of {len(results)} altered copies caught')
json.dump({'unaltered_copy_passes_every_item': True, 'caught': n, 'tests': len(results), 'results': results}, open(OUT, 'w'), indent=1)
sys.exit(0 if n == len(results) else 1)
