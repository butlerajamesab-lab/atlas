"""Altered copies of the placed exclusions edition. Each copy changes one thing; the grader must fail it on a named check.
Usage: python3 -I tamper_us_exclusion_npi.py <edition_dir> <work_dir> <out.json>   (TAMPER_ONLY=<text> runs only matching cases)"""
import gzip, hashlib, json, os, shutil, subprocess, sys, csv, io
ED, WK, OUT = sys.argv[1:4]; ED = ED.rstrip('/'); name = os.path.basename(ED)
P = '/mnt/project-files'; X = P + '/us-exclusion-npi'; LE = P + '/cross-sections/cross-state-people-check-2026-12-21/inputs/oig-leie-UPDATED-fetched-2026-12-21.csv.gz'
rj = lambda p: json.load(open(p)); wj = lambda p, o: json.dump(o, open(p, 'w'), sort_keys=True)
def rg(p): return [json.loads(l) for l in gzip.open(p, 'rt', encoding='utf-8')]
def wg(p, rows):
    with gzip.open(p, 'wt', encoding='utf-8') as g:
        for r in rows: g.write(json.dumps(r, sort_keys=True) + '\n')
def resum(c):
    B = f'{c}/bundle'; L = []
    for root, _, fs in os.walk(B):
        for f in sorted(fs):
            if f != 'SHA256SUMS': p = os.path.join(root, f); L.append(f"{hashlib.sha256(open(p, 'rb').read()).hexdigest()}  {os.path.relpath(p, B)}")
    open(f'{B}/SHA256SUMS', 'w').write('\n'.join(sorted(L, key=lambda l: l.split('  ', 1)[1])) + '\n')
RP = lambda c: f'{c}/bundle/data/rows.jsonl.gz'
def c_drop_row(c): r = rg(RP(c)); wg(RP(c), r[1:])
def c_wrong_name(c): r = rg(RP(c)); r[3]['exclusion_records'][0]['name'] += 'X'; wg(RP(c), r)
def c_wrong_date(c): r = rg(RP(c)); r[7]['exclusion_records'][0]['excldate'] = '20200101'; wg(RP(c), r)
def c_flip_second(c): r = rg(RP(c)); r[0]['second_state'] = not r[0]['second_state']; wg(RP(c), r)
def c_wrong_state(c): r = rg(RP(c)); r[5]['held_in'][0]['state'] = 'ZZ'; wg(RP(c), r)
def c_zero_npi(c): r = rg(RP(c)); n = json.loads(json.dumps(r[0])); n['npi'] = '0000000000'; r.append(n); wg(RP(c), r)
def c_dup_npi_row(c): r = rg(RP(c)); r.append(json.loads(json.dumps(r[2]))); wg(RP(c), r)
def c_admin_vis(c): r = rg(RP(c)); r[1]['visibility'] = 'admin'; wg(RP(c), r)
def c_totals(c): p = f'{c}/bundle/data/totals.json'; t = rj(p); t['npis_matched'] += 1; wj(p, t)
def c_law(c): p = f'{c}/bundle/data/law.json'; o = rj(p); o[0]['quote'] += ' and more'; wj(p, o)
def c_csv_line(c):
    p = f'{c}/{name}-public.csv'; L = open(p, newline='', encoding='utf-8').read().splitlines(True); open(p, 'w', newline='', encoding='utf-8').write(''.join(L[:40] + L[41:]))
def c_readme_seal(c):
    p = f'{c}/README.md'; s = open(p).read(); i = s.index('`', s.index('prints the seal')) + 1; open(p, 'w').write(s[:i] + ('0' if s[i] != '0' else '1') + s[i + 1:])
def c_byte_flip(c):
    p = f'{c}/bundle/data/slices.json'; b = bytearray(open(p, 'rb').read()); b[10] = (b[10] + 1) % 256; open(p, 'wb').write(bytes(b))
def c_admin_edition(c): shutil.copy(f'{c}/{name}-public.pdf', f'{c}/{name}-admin.pdf')
def c_prescriber_total(c): p = f'{c}/bundle/data/totals.json'; t = rj(p); t['prescriber_npis_nationally'] += 1; wj(p, t)
def c_swap_records(c): r = rg(RP(c)); r[0]['held_in'][0]['part_d_record_ids'], r[1]['held_in'][0]['part_d_record_ids'] = r[1]['held_in'][0]['part_d_record_ids'], r[0]['held_in'][0]['part_d_record_ids']; wg(RP(c), r)
def c_pdf_swap(c):
    import re as _re
    h = open(f'{c}/render/public.html', encoding='utf-8').read()
    ents = list(_re.finditer(r"<div class='en'><b>NPI (\d{10})</b> &middot; (.*?)</div>", h, _re.S))
    a, b = ents[3], ents[40]
    ba, bb = a.group(2), b.group(2)
    h2 = h[:a.start(2)] + bb + h[a.end(2):b.start(2)] + ba + h[b.end(2):]
    open(f'{c}/render/public.html', 'w', encoding='utf-8').write(h2)
    env = dict(os.environ, NODE_PATH=subprocess.run(['npm', 'root', '-g'], capture_output=True, text=True).stdout.strip())
    subprocess.run(['node', f'{X}/tools/pdf_owner_join.js', f'{c}/bundle', f'{c}/render/public.html', f'{c}/{name}-public.pdf', 'public edition'], check=True, env=env)
CASES = [('drop one row', c_drop_row, True, ['EX-02', 'EX-05']), ('wrong name on one record', c_wrong_name, True, ['EX-05', 'EX-06']), ('wrong exclusion date', c_wrong_date, True, ['EX-05']),
         ('second-state flag flipped', c_flip_second, True, ['EX-04']), ('wrong slice state', c_wrong_state, True, ['EX-03', 'EX-05']), ('row for NPI 0000000000', c_zero_npi, True, ['EX-02', 'EXT-08']),
         ('one NPI printed twice', c_dup_npi_row, True, ['EX-05', 'EX-02', 'EXT-07']), ('a row made admin', c_admin_vis, True, ['EX-10']), ('totals npis +1', c_totals, True, ['EX-02']),
         ('law quote changed', c_law, True, ['EX-12']), ('remove a spreadsheet line', c_csv_line, False, ['EX-13']), ('README seal changed', c_readme_seal, False, ['EX-14']),
         ('data file byte flipped, sums not updated', c_byte_flip, False, ['EX-14']), ('admin edition added', c_admin_edition, False, ['EX-10']), ('prescriber denominator +1', c_prescriber_total, True, ['EX-07']),
         ('part d record ids swapped between rows', c_swap_records, True, ['EX-05']), ('details of two NPIs swapped in the PDF only', c_pdf_swap, False, ['EX-13'])]
ONLY = os.environ.get('TAMPER_ONLY'); res = []; shutil.rmtree(WK, ignore_errors=True); os.makedirs(WK)
for nm, fn, rs, want in CASES:
    if ONLY and ONLY not in nm: continue
    c = f'{WK}/{name}'; shutil.rmtree(c, ignore_errors=True); shutil.copytree(ED, c); fn(c)
    if rs: resum(c)
    out = f'{WK}/g.json'
    r = subprocess.run(['python3', '-I', f'{X}/tools/grade_us_exclusion_npi.py', f'{X}/US_EXCLUSION_NPI_KEY_v0.1.json', c, f'{P}/cross-sections/law/law-quotes-v0.2.json', f'{P}/cross-sections/law/ecfr-2026-12-01', f'{P}/us-owner-join/slices-us-owner-join-v1.json', LE, f'{P}/us-owner-join/results/leie-npi-scan-v1.json', out, '--cache', '/tmp/uxcache.json.gz'], capture_output=True, text=True)
    crashed = not os.path.exists(out) or 'Traceback' in r.stderr
    failed = sorted(k for k, v in rj(out)['checks'].items() if not v) if os.path.exists(out) else []
    if os.path.exists(out): os.remove(out)
    res.append({'case': nm, 'failed_checks': failed, 'expected_among': want, 'caught_by_named_check': bool(set(failed) & set(want)) and not crashed, 'crashed': crashed})
    print(nm, failed, 'CRASH' if crashed else '', flush=True)
shutil.rmtree(f'{WK}/{name}', ignore_errors=True)
json.dump({'edition': name, 'cases': res, 'caught': sum(r['caught_by_named_check'] for r in res), 'total': len(res)}, open(OUT, 'w'), indent=1)
print(sum(r['caught_by_named_check'] for r in res), 'of', len(res), 'caught by a named check')
