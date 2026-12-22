"""Altered copies of the placed national owner join. Each copy changes one thing; the grader must fail it on a named check.
Usage: python3 -I tamper_us_owner_join.py <edition_dir> <work_dir> <out.json>  (grader paths below are fixed to this lane)"""
import gzip, json, os, shutil, subprocess, sys, zipfile, csv, io
ED, WK, OUT = sys.argv[1:4]; ED = ED.rstrip('/'); name = os.path.basename(ED)
P = '/mnt/project-files'; U = P + '/us-owner-join'
def rj(p): return json.load(open(p))
def wj(p, o): json.dump(o, open(p, 'w'), sort_keys=True)
def rg(p): return [json.loads(l) for l in gzip.open(p, 'rt', encoding='utf-8')]
def wg(p, rows):
    with gzip.open(p, 'wt', encoding='utf-8') as g:
        for r in rows: g.write(json.dumps(r, sort_keys=True) + '\n')
def rewrite_sums(c):  # keep SHA256SUMS honest so only the named check can catch the change
    import hashlib
    B = f'{c}/bundle'; lines = []
    for root, _, fs in os.walk(B):
        for f in sorted(fs):
            if f == 'SHA256SUMS': continue
            p = os.path.join(root, f); lines.append(f"{hashlib.sha256(open(p, 'rb').read()).hexdigest()}  {os.path.relpath(p, B)}")
    open(f'{B}/SHA256SUMS', 'w').write('\n'.join(sorted(lines, key=lambda l: l.split('  ', 1)[1])) + '\n')
def c_drop_link(c):
    p = f'{c}/bundle/data/links.jsonl.gz'; r = rg(p); wg(p, r[1:])
def c_rename_party(c):
    p = f'{c}/bundle/data/parties.jsonl.gz'; r = rg(p); r[5]['name_as_listed'] = r[5]['name_as_listed'] + 'X'; wg(p, r)
def c_id_zero(c):
    p = f'{c}/bundle/data/links.jsonl.gz'; r = rg(p); n = dict(r[0]); n['id_value'] = '0'; n['key'] = n['id_system'] + ':0'; r.append(n); wg(p, r)
def c_flip_kind(c):
    p = f'{c}/bundle/data/links.jsonl.gz'; r = rg(p)
    for x in r:
        if x['kind'] == 'individual': x['kind'] = 'organization'; break
    wg(p, r)
def c_total_rows(c):
    p = f'{c}/bundle/data/totals.json'; t = rj(p); t['rows'] += 1; wj(p, t)
def c_csv_line(c):
    z = f'{c}/{name}-public.csv.zip'; zi = zipfile.ZipFile(z); n = zi.namelist()[0]; lines = zi.read(n).decode('utf-8').splitlines(True); zi.close()
    with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as o: o.writestr(n, ''.join(lines[:50] + lines[51:]))
def c_readme_seal(c):
    p = f'{c}/README.md'; s = open(p).read(); i = s.index('`', s.index('prints the seal')) + 1; s = s[:i] + ('0' if s[i] != '0' else '1') + s[i + 1:]; open(p, 'w').write(s)
def c_law_quote(c):
    p = f'{c}/bundle/data/law.json'; o = rj(p); o[0]['quote'] = o[0]['quote'] + ' and more'; wj(p, o)
def c_slice_seal(c):
    p = f'{c}/bundle/data/slices.json'; o = rj(p); o[0]['seal'] = '0' * 64; wj(p, o)
def c_flip_byte_no_sums(c):
    p = f'{c}/bundle/data/facilities.json'; b = bytearray(open(p, 'rb').read()); b[10] = (b[10] + 1) % 256; open(p, 'wb').write(bytes(b))
def c_admin_edition(c):
    shutil.copy(f'{c}/{name}-public.pdf', f'{c}/{name}-admin.pdf')
def c_npi_link(c):
    p = f'{c}/bundle/data/links.jsonl.gz'; r = rg(p); n = dict(r[0]); n['id_system'] = 'npi'; n['id_value'] = '1234567893'; n['key'] = 'npi:1234567893'; r.append(n); wg(p, r)
def c_dup_member(c):
    p = f'{c}/bundle/data/links.jsonl.gz'; r = rg(p); r[0]['members'] = r[0]['members'] + [r[0]['members'][0]]; wg(p, r)
def c_state_dup(c):
    p = f'{c}/bundle/data/links.jsonl.gz'; r = rg(p); r[0]['states'] = r[0]['states'] + [r[0]['states'][0]]; wg(p, r)
def c_swap_members(c):
    p = f'{c}/bundle/data/links.jsonl.gz'; r = rg(p); a, b = r[0], r[1]
    n = min(len(a['members']), len(b['members']), 1); a['members'][:n], b['members'][:n] = b['members'][:n], a['members'][:n]; wg(p, r)
CASES = [('drop one link', c_drop_link, True, ['UJ-05', 'UJ-07']), ('rename one member row', c_rename_party, True, ['UJT-11']), ('add an ID 0 link', c_id_zero, True, ['UJT-04']),
         ('flip one kind', c_flip_kind, True, ['UJ-06']), ('totals rows +1', c_total_rows, True, ['UJ-02']), ('remove a spreadsheet line', c_csv_line, False, ['UJ-09']),
         ('README seal changed', c_readme_seal, False, ['UJ-14']), ('law quote changed', c_law_quote, True, ['UJ-11']), ('slice seal zeroed', c_slice_seal, True, ['UJ-01']),
         ('data file byte flipped, sums not updated', c_flip_byte_no_sums, False, ['UJ-13']), ('admin edition added', c_admin_edition, False, ['UJ-10']),
         ('NPI link added', c_npi_link, True, ['UJ-08']), ('member listed twice', c_dup_member, True, ['UJ-05']), ('state listed twice', c_state_dup, True, ['UJT-05']), ('members swapped between two links', c_swap_members, True, ['UJ-05'])]
res = []; shutil.rmtree(WK, ignore_errors=True); os.makedirs(WK)
ONLY = os.environ.get('TAMPER_ONLY')
for nm, fn, resum, want in CASES:
    if ONLY and ONLY not in nm: continue
    c = f'{WK}/{name}'; shutil.rmtree(c, ignore_errors=True); shutil.copytree(ED, c, symlinks=False)
    fn(c)
    if resum: rewrite_sums(c)
    out = f'{WK}/g.json'
    r = subprocess.run(['python3', '-I', f'{U}/tools/grade_us_owner_join.py', f'{U}/US_OWNER_JOIN_KEY_v0.2.json', f'{U}/us-owner-join-fields-v0.1.json', c, f'{P}/cross-sections/law/law-quotes-v0.2.json', f'{P}/cross-sections/law/ecfr-2026-12-01', out, '--cache', '/tmp/ujwork/expected-cache.json.gz'], capture_output=True, text=True)
    crashed = not os.path.exists(out) or 'Traceback' in r.stderr
    failed = sorted(k for k, v in rj(out)['checks'].items() if not v) if os.path.exists(out) else []
    if os.path.exists(out): os.remove(out)
    res.append({'case': nm, 'failed_checks': failed, 'expected_among': want, 'caught_by_named_check': bool(set(failed) & set(want)) and not crashed, 'crashed': crashed})
    print(nm, failed, 'CRASH' if crashed else '', flush=True)
shutil.rmtree(f'{WK}/{name}', ignore_errors=True)
json.dump({'edition': name, 'cases': res, 'caught': sum(r['caught_by_named_check'] for r in res), 'total': len(res)}, open(OUT, 'w'), indent=1)
print(sum(r['caught_by_named_check'] for r in res), 'of', len(res), 'caught by a named check')
