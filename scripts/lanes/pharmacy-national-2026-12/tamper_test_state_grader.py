#!/usr/bin/env python3
"""Tamper test for grade_us_pharmacy_state_bundle.py: each case changes one thing in a copy of a built bundle and the
grader must exit 1 with the named check failing. The clean copy must exit 0. A grader that passes a tampered copy is
not a grader (the flaw PR 175 fixed: graders that didn't signal a failed check).

Usage: python3 -I tamper_test_state_grader.py <key json> <st> <built bundle dir> <superseded bundle dir> <scratch dir> <out json>
Exit status: 0 when every case is caught by its check and the clean copy passes; 1 otherwise.
"""
import gzip, io, json, os, shutil, subprocess, sys

KEY, ST, B, PREV, SCR, OUTJ = sys.argv[1:7]
HERE = os.path.dirname(os.path.abspath(__file__))
J = lambda d, f: json.load(open(f'{d}/{f}', encoding='utf-8'))
W = lambda d, f, o: open(f'{d}/{f}', 'w', encoding='utf-8').write(json.dumps(o, sort_keys=True, ensure_ascii=False, indent=1) + '\n')


def gz_write(d, f, obj):
    bio = io.BytesIO()
    with gzip.GzipFile(filename='', mode='wb', compresslevel=9, fileobj=bio, mtime=0) as g:
        g.write((json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=1) + '\n').encode('utf-8'))
    open(f'{d}/{f}', 'wb').write(bio.getvalue())


def t_drop_spine_row(d):
    x = J(d, 'data/spine.json'); W(d, 'data/spine.json', x[1:])


def t_change_part_d_state(d):
    x = J(d, 'data/records.json')
    r = next(r for r in x if r['stream'] == 'prescriber_owner_role_by_facility_state')
    r['fields']['prescriber_part_d_state_2024'] = 'ZZ' if r['fields']['prescriber_part_d_state_2024'] != 'ZZ' else 'AP'
    W(d, 'data/records.json', x)


def t_citation_in_compact_records(d):
    x = json.loads(gzip.open(f'{d}/data/records_spine.json.gz', 'rt', encoding='utf-8').read())
    c = next(r for r in J(d, 'data/records_spine.json') if r['stream'] != 'prescriber_owner_role_by_facility_state')
    gz_write(d, 'data/records_spine.json.gz', sorted(x + [c], key=lambda r: r['record_id']))


def t_drop_report_line(d):
    p = f'{d}/report/00-synopsis.md'
    ls = open(p, encoding='utf-8').read().split('\n')
    i = next(i for i, l in enumerate(ls) if l.startswith('- ') and 'Part D prescriptions in 2024' in l)
    open(p, 'w', encoding='utf-8').write('\n'.join(ls[:i] + ls[i + 1:]))


def t_change_earlier_record(d):
    x = J(d, 'data/records.json')
    r = next(r for r in x if r['stream'] == 'partd_prescriber_2024')
    r['fields']['Prscrbr_City'] = r['fields']['Prscrbr_City'] + ' X'
    W(d, 'data/records.json', x)


def t_works_at_wording(d):
    p = f'{d}/report/00-synopsis.md'
    open(p, 'a', encoding='utf-8').write('\n- One prescriber works at a facility in another state. [D:000000000000]\n')


def t_move_wording(d):
    p = f'{d}/report/01-record.md'
    open(p, 'a', encoding='utf-8').write('\n- This prescriber moved from one state to another.\n')


def t_two_filings_added(d):
    tv = {t['id']: t['value'] for t in J(d, 'manifest.json')['totals']}
    p = f'{d}/report/01-record.md'
    open(p, 'a', encoding='utf-8').write(f"\n- In all, {tv['T04'][0] + tv['T20'][0]:,} owner or control roles are in this record. [D:000000000000]\n")


def t_rename_population_entity(d):
    x = J(d, 'data/slim_index.json'); x['entities'][0]['name_as_listed'] += ' X'; W(d, 'data/slim_index.json', x)


def t_drop_population_facility(d):
    x = J(d, 'data/slim_index.json'); x['facility_entity_ids'] = x['facility_entity_ids'][1:]; W(d, 'data/slim_index.json', x)


def t_compact_index_row_differs(d):
    x = json.loads(gzip.open(f'{d}/data/explorer_index.json.gz', 'rt', encoding='utf-8').read())
    x['rows'][0][6] += ' X'
    gz_write(d, 'data/explorer_index.json.gz', x)


def t_spine_row_admin(d):
    x = J(d, 'data/spine.json'); x[0]['visibility'] = 'admin'; W(d, 'data/spine.json', x)


def t_wrong_supersedes(d):
    x = J(d, 'manifest.json'); x['supersedes'] = '0' * 64; W(d, 'manifest.json', x)


def t_total_changed(d):
    x = J(d, 'manifest.json')
    for t in x['totals']:
        if t['id'] == 'T20':
            t['value'][0] += 1
    W(d, 'manifest.json', x)


def t_finding_on_the_spine(d):
    x = J(d, 'data/findings.json')
    rid = next(r['record_id'] for r in J(d, 'data/records.json') if r['stream'] == 'prescriber_owner_role_by_facility_state')
    x[0]['record_ids'] = sorted(x[0]['record_ids'] + [rid]); W(d, 'data/findings.json', x)


CASES = [('drop_spine_row', t_drop_spine_row, 'P06'), ('change_part_d_state_on_a_role', t_change_part_d_state, 'P03'), ('citation_in_compact_records', t_citation_in_compact_records, 'P13'),
         ('drop_an_earlier_report_line', t_drop_report_line, 'C_every_report_line_carried'), ('change_an_earlier_record', t_change_earlier_record, 'C_records_carried'),
         ('works_at_wording', t_works_at_wording, 'X01'), ('move_wording', t_move_wording, 'X02'), ('rename_a_population_facility_in_the_index', t_rename_population_entity, 'P09'),
         ('drop_a_population_facility_from_the_index', t_drop_population_facility, 'P08'), ('compact_index_row_differs_from_spine', t_compact_index_row_differs, 'P12'),
         ('spine_row_marked_admin', t_spine_row_admin, 'P06'), ('wrong_supersedes_seal', t_wrong_supersedes, 'M02'), ('T20_changed', t_total_changed, 'P01'),
         ('finding_rests_on_a_spine_record', t_finding_on_the_spine, 'P15'), ('the_two_filings_added_in_a_line', t_two_filings_added, 'X04')]


def grade(d, name):
    out = f'{SCR}/{name}.json'
    r = subprocess.run([sys.executable, '-I', f'{HERE}/grade_us_pharmacy_state_bundle.py', KEY, ST, d, out, PREV], capture_output=True, text=True)
    return r.returncode, (json.load(open(out)) if os.path.exists(out) else {'failed': {'no result file': r.stderr[-300:]}})


os.makedirs(SCR, exist_ok=True)
rc, g = grade(B, 'clean')
res = {'state': ST, 'bundle': os.path.basename(os.path.dirname(B.rstrip('/'))) or B, 'clean': {'exit': rc, 'passed': g.get('passed'), 'of': g.get('of')}, 'cases': {}}
ok = rc == 0 and g.get('passed') == g.get('of')
for name, fn, want in CASES:
    d = f'{SCR}/t'
    shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(B, d)
    fn(d)
    rc, g = grade(d, name)
    failed = sorted(g.get('failed', {}))
    caught = rc == 1 and any(k.startswith(want) for k in failed)
    res['cases'][name] = {'exit': rc, 'want_check': want, 'caught': caught, 'failed_checks': failed[:8]}
    ok = ok and caught
shutil.rmtree(f'{SCR}/t', ignore_errors=True)
res['all_caught'] = ok
json.dump(res, open(OUTJ, 'w'), indent=1, sort_keys=True)
print(json.dumps({'clean': res['clean'], 'caught': sum(c['caught'] for c in res['cases'].values()), 'of': len(CASES), 'missed': [k for k, c in res['cases'].items() if not c['caught']]}))
sys.exit(0 if ok else 1)
