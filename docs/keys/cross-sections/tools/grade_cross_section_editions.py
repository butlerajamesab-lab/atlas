"""Grades cross-section editions against US_CROSS_SECTION_EDITIONS_KEY (v0.2 restates the -04 wording of v0.1; numbers unchanged;
v0.3 adds -09 readings, -10 carry-forward, -11 supersedes, T08 roll-up on the cover, T12 words) and its recount.
Independent of the builder: re-reads every source slice and, for -10, the sealed earlier editions. Usage:
python3 -I grade_cross_section_editions.py <key.json> <recount.json> <slices.json> <editions_parent_dir> <out.json> [<earlier editions parent dir>]"""
import collections, gzip, hashlib, json, os, re, subprocess, sys, zipfile
B = '/mnt/project-files/export-format/bundles'
sha = lambda b: hashlib.sha256(b).hexdigest()
BAN = re.compile(r'\b(score|scores|confidence|grade|rank|ranked|ranking|risk|likelihood|probability)\b', re.I)
key, rc, SL, root, outp = json.load(open(sys.argv[1])), json.load(open(sys.argv[2])), json.load(open(sys.argv[3])), sys.argv[4], sys.argv[5]
prev_root = sys.argv[6] if len(sys.argv) > 6 else None
V3 = 'supersedes_editions' in key  # key v0.3 and later
BAN12 = re.compile(r'\b(overdue|breach\w*|violat\w*|wrongdoing|illegal\w*|corrupt\w*|brib\w*)\b', re.I)
def slice_rows(s):
    d = f"{B}/{s['folder']}"
    if os.path.isdir(d + '/bundle/data'):
        sums = open(d + '/bundle/SHA256SUMS', 'rb').read(); b = open(d + '/bundle/data/spine.json', 'rb').read()
    else:
        z = zipfile.ZipFile(d + '/bundle.zip'); sums = z.read('SHA256SUMS'); b = z.read('data/spine.json')
    assert sha(sums) == s['seal'], s['folder']
    assert dict((l.split('  ', 1)[1], l.split('  ', 1)[0]) for l in sums.decode().splitlines())['data/spine.json'] == sha(b), s['folder']
    return {r['spine_row_id']: r for r in json.loads(b)}
SRC = {s['folder']: slice_rows(s) for s in SL['slices']}
res = {}
def pdftext(p): return subprocess.run(['pdftotext', '-raw', p, '-'], capture_output=True, text=True).stdout
for sp, ed in sorted(key['editions'].items()):
    d = f'{root}/{ed}/bundle'; R = {}; r = rc['spines'][sp]
    sums = open(d + '/SHA256SUMS', 'rb').read(); seal = sha(sums)
    R['sha256sum_c'] = all(sha(open(f'{d}/{l.split("  ",1)[1]}', 'rb').read()) == l.split('  ', 1)[0] for l in sums.decode().splitlines())
    t = json.load(open(d + '/data/totals.json'))
    rows = [json.loads(l) for l in gzip.open(d + '/data/rows.jsonl.gz', 'rt', encoding='utf-8')]
    R['01_slices_read'] = t['slices_read'] == len(SL['slices'])
    R['02_declaring'] = (t['slices_declaring'], len(t['jurisdictions_declaring']), t['lanes_declaring'], t['lanes_not_declaring']) == (r['slices_declaring'], len(r['jurisdictions']), r['lanes'], r['lanes_not_declaring'])
    R['03_rows'] = (t['rows'], t['official_id_rows'], t['name_only_rows']) == (r['totals']['counted_rows'], r['totals']['official_id_rows'], r['totals']['name_only_rows'])
    R['04_visibility_counts'] = (t['public_rows'], t['admin_rows']) == (r['totals']['public_rows'], r['totals']['admin_rows'])
    R['05_distinct_ids'] = t['distinct_official_ids'] == r['distinct_official_ids']
    cl = json.load(open(d + '/data/cross_lane.json')); cs = json.load(open(d + '/data/cross_state.json'))
    lst = lambda g: sha('\n'.join(f"{x['key_system']}:{x['key_value']}" for x in g).encode())
    R['06_cross_lane'] = (len(cl), lst(cl)) == (r['cross_lane_ids'], r['cross_lane_sha256']) and str(r['cross_lane_ids']) in next(i['expect'] for i in key['items'] if i['edition'] == ed and i['id'].endswith('-06'))
    R['07_cross_state'] = (len(cs), lst(cs)) == (r['cross_state_ids'], r['cross_state_sha256'])
    # T07: every row identical to its slice row, every pointer intact
    SEAL = {s['folder']: s['seal'] for s in SL['slices']}
    bad = sum(1 for x in rows if SRC[x['folder']].get(x['row']['spine_row_id']) != x['row'] or x['seal'] != SEAL[x['folder']])
    want = sum(1 for f, m in SRC.items() for v in m.values() if v['spine_id'] == sp)
    R['T07_rows_identical'] = bad == 0 and want == len(rows)
    got_ids = collections.Counter((x['folder'], x['row']['spine_row_id']) for x in rows)
    want_ids = collections.Counter((f, k) for f, m in SRC.items() for k, v in m.items() if v['spine_id'] == sp)
    R['T10_each_source_row_once'] = got_ids == want_ids
    vis = collections.Counter(x['row']['visibility'] for x in rows); lab = collections.Counter(x['row']['label'] for x in rows)
    R['03_rows_recomputed'] = (len(rows), lab['official_id'], lab['shared_detail_not_identity']) == (r['totals']['counted_rows'], r['totals']['official_id_rows'], r['totals']['name_only_rows'])
    R['04_visibility_recomputed'] = (vis['public'], vis['admin']) == (r['totals']['public_rows'], r['totals']['admin_rows'])
    joined = {(g['key_system'], g['key_value']) for g in cl + cs}
    name_only_keys = {(x['row']['key_system'], x['row']['key_value']) for x in rows if x['row']['label'] != 'official_id'}
    R['T01_name_only_never_joined'] = not (joined & name_only_keys) and all(x['row']['label'] == 'official_id' for x in rows if (x['row']['key_system'], x['row']['key_value']) in joined)
    R['T03_no_same_lane_cross'] = all(len(g['lanes']) > 1 for g in cl)
    R['T04_ordered_by_key'] = [(g['key_system'], g['key_value']) for g in cs] == sorted((g['key_system'], g['key_value']) for g in cs)
    pub = pdftext(f'{root}/{ed}/{ed}-public.pdf'); adm = pdftext(f'{root}/{ed}/{ed}-admin.pdf')
    RD = json.load(open(d + '/data/readings.json')) if os.path.exists(d + '/data/readings.json') else []
    RDN = [''.join(x['text'].split()) for x in RD]
    names = sorted({x['row'].get('name_as_listed') or '' for x in rows} | {x['entity_name_as_listed'] or '' for x in rows} | {x['row']['key_value'] for x in rows}, key=len, reverse=True)
    def strip_names(txt):
        f = ' '.join(txt.split())
        for nm in names:
            if nm and BAN.search(nm): f = f.replace(' '.join(nm.split()), ' ')
        for x in RD: f = f.replace(' '.join(x['text'].split()), ' ')  # key v0.3.1 T04: a sealed slice reading (-09) is not scanned
        return f
    hits = BAN.findall(strip_names(pub)) + BAN.findall(strip_names(adm))
    R['T04_no_score_words'] = not hits
    R['cover_seal'] = seal in ' '.join(pub.split()) and seal in ' '.join(adm.split())
    law = json.load(open(d + '/data/law.json'))
    flat = lambda s: ' '.join(s.split())
    FP, FA = flat(pub), flat(adm)
    ns = lambda s: ''.join(s.split())  # pdftotext can drop or add a space inside a cell; compare without spaces
    NP, NA = ns(pub), ns(adm)
    R['08_law_in_pdfs'] = all(flat(l['quote'])[:60] in FP and flat(l['quote'])[:60] in FA for l in law) if law else ('No rule is claimed' in FP)
    pub_names = {(x['row'].get('name_as_listed') or '') for x in rows if x['row']['visibility'] == 'public'} | {(x['entity_name_as_listed'] or '') for x in rows}
    admin_only = {(x['row'].get('name_as_listed') or x['row']['key_value']) for x in rows if x['row']['visibility'] == 'admin'} - pub_names
    pub_blob = '\n'.join(' '.join(p.split()) for p in pub_names if p)
    found = [s for s in admin_only if len(s) >= 8 and ns(s) in NP]
    pub_ns = ns(pub_blob)
    leaks = [s for s in found if ns(s) not in pub_ns]  # a part of a longer public name is not a leak
    R['04_public_has_no_admin_text'] = not leaks
    miss = [s for s in sorted({(x['row'].get('name_as_listed') or x['row']['key_value']) for x in rows if x['row']['visibility'] == 'admin'}) if ns(s) not in NA]
    R['04_admin_lists_admin_rows'] = not miss
    if sp == 'residential_support': R['T05_population_shown'] = '3,206' in FP and t['rows'] == 0
    if V3:
        man = json.load(open(d + '/manifest.json')); item = lambda n_: next(i for i in key['items'] if i['edition'] == ed and i['id'].endswith(n_))
        rd = json.load(open(d + '/data/readings.json'))
        # -09: the readings are the ones the slices declare (recount), word for word in both PDFs, hashes right
        R['09_readings'] = {x['sha256']: x['declared_by_slices'] for x in rd} == item('-09')['readings_sha256'] == r['readings_declared'] \
            and all(sha(x['text'].encode()) == x['sha256'] and ns(x['text']) in NP and ns(x['text']) in NA for x in rd)
        # -10: carry-forward recomputed here from the sealed earlier edition and this edition's rows
        sup = key['supersedes_editions'].get(sp); want_c = item('-10').get('carry', {})
        cf = json.load(open(d + '/data/carry_forward.json'))
        if sup:
            pd = f"{prev_root}/{sup['edition']}/bundle"
            psums = open(pd + '/SHA256SUMS', 'rb').read()
            assert sha(psums) == sup['seal'], sup['edition']
            # the rows read below must be the sealed ones: check the file against its line in the sealed list
            assert dict((l.split('  ', 1)[1], l.split('  ', 1)[0]) for l in psums.decode().splitlines())['data/rows.jsonl.gz'] == sha(open(pd + '/data/rows.jsonl.gz', 'rb').read()), sup['edition'] + ': rows file does not match its SHA256SUMS line'
            old = {}
            for l in gzip.open(pd + '/data/rows.jsonl.gz', 'rt', encoding='utf-8'):
                x = json.loads(l); old[(x['lane'], x['jurisdiction'], x['role'], x['row']['spine_row_id'])] = x['row']
            new = {(x['lane'], x['jurisdiction'], x['role'], x['row']['spine_row_id']): x['row'] for x in rows}
            mine = {'previous_rows': len(old), 'new_rows': len(new), 'kept_identical': sum(1 for k, v in old.items() if new.get(k) == v),
                    'kept_changed': sum(1 for k, v in old.items() if k in new and new[k] != v), 'gone': sum(1 for k in old if k not in new), 'added': sum(1 for k in new if k not in old)}
            R['10_carry_forward'] = all(mine[k] == want_c[k] == cf[k] for k in mine) and cf['gone_re_keyed_by_slice'] == want_c['gone_re_keyed_by_slice'] \
                and cf['gone_re_keyed_entities'] == want_c['gone_re_keyed_entities'] and len(cf['gone_rows']) == mine['gone'] \
                and f"{mine['kept_identical']:,}" in FP and f"{mine['kept_identical']:,}" in FA
            R['11_supersedes'] = man['supersedes'] == sup and sup['seal'] in FP and sup['seal'] in FA and ns(sup['edition']) in NP
        else:
            R['10_carry_forward'] = cf is None and want_c.get('previous_edition') is None and 'First edition' in FP
            R['11_supersedes'] = man['supersedes'] is None and 'First edition of this cross-section' in FP and 'First edition of this cross-section' in FA
        ru = next(x for x in SL['rollups_not_read_for_rows'] if 'elder-care' in x['folder'])
        R['T08_rollup_on_cover'] = ns(ru['folder']) in NP and ru['seal'] in FP and ns(ru['folder']) in NA
        def strip12(txt):
            f = strip_names(txt)
            for x in rd: f = f.replace(' '.join(x['text'].split()), ' ')
            return f
        hits12 = BAN12.findall(strip12(pub)) + BAN12.findall(strip12(adm))
        R['T12_no_blame_words'] = not hits12
        if hits12: hits = hits + hits12
    res[ed] = {'seal': seal, 'checks': R, 'pass': all(R.values()), 'leaks_first': leaks[:5], 'admin_missing_first': miss[:5] if 'miss' in dir() else [], 'score_hits': hits[:5]}
    print(ed, 'PASS' if all(R.values()) else 'FAIL', [k for k, v in R.items() if not v])
json.dump(res, open(outp, 'w'), indent=1, sort_keys=True)
