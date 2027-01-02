#!/usr/bin/env python3
"""Check a finished labor build against US_LABOR_KEY_v0.2, reading the output files and the agency's own rows. Shares no code with the builder.
  python3 check_labor_us.py BUILD_DIR RAW_DIR [--tamper]
--tamper changes copies of the tables one way at a time and passes only if every change is caught."""
import collections, csv, gzip, hashlib, io, json, os, sys

KEY = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../docs/keys/labor-us/US_LABOR_KEY_v0.2.json')))
csv.field_size_limit(10 ** 8)


RAW = {}


def load_raw(d):
    t = lambda v: ' '.join(str(v or '').split())
    for r in json.load(open(os.path.join(d, 'whd_all.json'))): RAW[f"whd_case:{r['case_id']}"] = (t(r['legal_name']) or t(r['trade_nm']), t(r['street_addr_1_txt']))
    for r in json.load(open(os.path.join(d, 'insp_all.json'))): RAW[f"osha_inspection:{r['activity_nr']}"] = (t(r['estab_name']), t(r['site_address']))


def read(d):
    man = json.load(open(os.path.join(d, 'manifest.json'))); T = {}; bad = []
    for name, m in man['tables'].items():
        b = open(os.path.join(d, m['file']), 'rb').read()
        if hashlib.sha256(b).hexdigest() != m['sha256']: bad.append(f'{name} fingerprint')
        T[name] = list(csv.DictReader(io.StringIO(gzip.decompress(b).decode())))
        if len(T[name]) != m['rows']: bad.append(f'{name} rows')
    return T, bad


def check(T):
    bad = []
    def same(what, a, b):
        if a != b: bad.append(f'{what}: {a} is not {b}')
    ids = {r['record_id'] for r in T['records']}
    same('record ids unique', len(ids), len(T['records']))
    same('every linked number has its record', {r['record_id'] for r in T['record_numbers']}, ids)
    same('only these two number types', {r['number_type'] for r in T['numbers']}, {'whd_case_id', 'osha_activity_nr'})
    for r in T['records']:
        if (r['name_as_printed'], json.loads(r['fields'])['street']) != RAW.get(r['record_id']): bad.append(f"name or street is not the agency's: {r['record_id']}")
    lines = collections.defaultdict(list)
    for l in T['finding_records']:
        if l['record_id'] not in ids: bad.append(f"link to no record: {l['record_id']}")
        lines[l['finding_id']].append(l)
    F = {f['finding_id']: f for f in T['findings']}
    same('links only to findings that exist', set(lines), set(F))
    want = {}
    for p, c in [('US', KEY['counts']['nation'])] + list(KEY['counts']['places'].items()):
        if p in ('not stated', 'UK'): continue
        q = p.lower()
        want[f'labor.F01.{q}'] = (c['F01']['cases'], {'overtime_back_wages_agreed': c['F01']['overtime_back_wages_agreed']})
        want[f'labor.F02.{q}'] = (c['F02']['cases'], {k: v for k, v in c['F02'].items() if k != 'cases'})
        want[f'labor.F03.{q}'] = (c['F03']['no_penalty_shown'], {k: v for k, v in c['F03'].items() if k != 'no_penalty_shown'})
        a = c['F04']; g = 'inspections_with_final_serious_repeat_or_willful'
        want[f'labor.F04.{q}'] = (a['all'][g], {**{k: v for k, v in a['all'].items() if k != g}, 'federal_run': a['federal_run'][g], 'state_run': a['state_run'][g]})
        a = c['F05']
        want[f'labor.F05.{q}'] = (a['all']['lowered'], {**{k: v for k, v in a['all'].items() if k != 'lowered'}, 'federal_run': a['federal_run']['lowered'], 'state_run': a['state_run']['lowered']})
        for run, suffix in (('federal_run', ''), ('state_run', '.state-run')):
            a = c['F06'][run]
            want[f'labor.F06.{q}{suffix}'] = (a['citations'], {**{k: v for k, v in a.items() if k != 'citations'}, 'run_by': run})
    want = {k: v for k, v in want.items() if v[0]}
    same('exactly the findings in the key', sorted(F), sorted(want))
    money = collections.defaultdict(dict)
    for m in T['money']: money[m['record_id']][m['kind']] = float(m['amount'])
    for i in set(F) & set(want):
        f = F[i]
        same(f'{i} count', int(f['count']), want[i][0]); same(f'{i} measures', json.loads(f['measures']), want[i][1])
        if f"{int(f['count']):,}" not in f['sentence']: bad.append(f'{i}: sentence does not print its count')
        kind = f['kind_id'][-3:]; L = lines[i]
        n = sum(len(json.loads(l['as_printed'])['citations']) for l in L) if kind == 'F06' else len(L)
        same(f'{i} lines behind it', n, int(f['count'])); same(f'{i} status', f['status'], 'draft')
        if kind == 'F01':
            same(f'{i} dollars from its records', round(sum(money[l['record_id']].get('overtime_back_wages_agreed', 0) for l in L)), want[i][1]['overtime_back_wages_agreed'])
            same(f'{i} dollars as printed', round(sum(float(json.loads(l['as_printed'])['flsa_ot_bw_atp_amt']) for l in L)), want[i][1]['overtime_back_wages_agreed'])
        k = next(x for x in KEY['kinds'] if x['id'] == kind)
        same(f'{i} group', f['group'], k['state_run_group'] if i.endswith('.state-run') else k['group'])
    same('law, word for word', [(l['kind_id'], l['cite'], l['quote']) for l in T['finding_laws']], [(k['kind_id'], l['cite'], l['quote']) for k in KEY['kinds'] for l in k['law']])
    same('agency words, word for word', [(a['kind_id'], a['field'], a['description'], a['codes']) for a in T['finding_agency_text']], [(k['kind_id'], a['field'], a['description'], a['codes']) for k in KEY['kinds'] for a in k['agency_text']])
    return bad


def main():
    load_raw(sys.argv[2]); T, bad = read(sys.argv[1]); bad += check(T)
    print('\n'.join(bad[:20]) or f"build matches the key: {len(T['findings'])} findings, {len(T['finding_records'])} record lines")
    if bad: sys.exit(1)
    if '--tamper' not in sys.argv: return
    def edit(name, i, **x):
        def f(t): t[name][i] = {**t[name][i], **x}
        return f
    tampers = {
        'a count changed': edit('findings', 0, count='1'), 'a measure changed': edit('findings', 3, measures='{}'),
        'a law word changed': edit('finding_laws', 0, quote=T['finding_laws'][0]['quote'].replace('not less', 'less')),
        'an agency word changed': edit('finding_agency_text', 0, description='x'), 'a name left out': edit('records', 7, name_as_printed=''),
        'a record dropped': lambda t: t['records'].pop(0), 'a record line dropped': lambda t: t['finding_records'].pop(0),
        'a finding dropped': lambda t: t['findings'].pop(5), 'a finding marked final': edit('findings', 2, status='published'),
        'a group changed': edit('findings', 1, group='gap'), 'a dollar amount changed': edit('money', 0, amount='1.00'),
        'a link to no record': edit('finding_records', 9, record_id='whd_case:0'),
    }
    missed = []
    for what, f in tampers.items():
        t = {k: list(v) for k, v in T.items()}; f(t)
        if not check(t): missed.append(what)
    print(f'{len(tampers) - len(missed)} of {len(tampers)} changes caught', missed or ''); sys.exit(bool(missed))


if __name__ == '__main__': main()
