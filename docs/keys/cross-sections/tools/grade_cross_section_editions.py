"""Grades cross-section editions against US_CROSS_SECTION_EDITIONS_KEY (v0.2 restates the -04 wording of v0.1; numbers unchanged;
v0.3 adds -09 readings, -10 carry-forward, -11 supersedes, T08 roll-up on the cover, T12 words) and its recount.
Independent of the builder: re-reads every source slice and, for -10, the sealed earlier editions.
Key v0.4 adds -12 to -15 and T13 to T18 (the name index): the index is recomputed here from the slices' own
spine rows and records, compared line by line with the sealed index, then looked for in the PDFs and the spreadsheets.
Usage:
python3 -I grade_cross_section_editions.py <key.json> <recount.json> <slices.json> <editions_parent_dir> <out.json> [<earlier editions parent dir> [<name-index-fields.json> [<spine> ...]]]"""
import collections, csv, glob, gzip, hashlib, io, json, os, re, subprocess, sys, zipfile
csv.field_size_limit(10 ** 9)
B = '/mnt/project-files/export-format/bundles'
sha = lambda b: hashlib.sha256(b).hexdigest()
BAN = re.compile(r'\b(score|scores|confidence|grade|rank|ranked|ranking|risk|likelihood|probability)\b', re.I)
key, rc, SL, root, outp = json.load(open(sys.argv[1])), json.load(open(sys.argv[2])), json.load(open(sys.argv[3])), sys.argv[4], sys.argv[5]
prev_root = sys.argv[6] if len(sys.argv) > 6 else None
V3 = 'supersedes_editions' in key  # key v0.3 and later
V4 = 'name_index_fields' in key    # key v0.4 and later
V5 = 'related_parties' in key.get('still_pending', {})   # key v0.5 and later: -10 counts rows a slice re-issued
ONLY = set(sys.argv[8:])
if V4:
    FM = json.load(open(sys.argv[7])); OWN = set(FM['own_record_key_systems'])
    assert sha(open(sys.argv[7], 'rb').read()) == key['name_index_fields']['sha256'], 'field list is not the one the key pins'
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
def slice_records(s):
    d = f"{B}/{s['folder']}"
    if os.path.isdir(d + '/bundle/data'):
        sums = open(d + '/bundle/SHA256SUMS', 'rb').read(); b = open(d + '/bundle/data/records_spine.json', 'rb').read()
    else:
        z = zipfile.ZipFile(d + '/bundle.zip'); sums = z.read('SHA256SUMS'); b = z.read('data/records_spine.json')
    assert sha(sums) == s['seal'] and dict((l.split('  ', 1)[1], l.split('  ', 1)[0]) for l in sums.decode().splitlines())['data/records_spine.json'] == sha(b), s['folder']
    rs = json.loads(b); it = rs if isinstance(rs, list) else rs.get('records', list(rs.values()))
    return {r['record_id']: r for r in it}
EXP = collections.defaultdict(dict); NONP = collections.Counter()   # the name index as this grader derives it
if V4:
    for s in SL['slices']:
        rec = None
        for rid, r in SRC[s['folder']].items():
            if ONLY and r['spine_id'] not in ONLY: continue
            if r['visibility'] != 'public' or r['label'] != 'official_id': continue
            if r['key_system'] in OWN and not r.get('name_as_listed'): NONP[r['spine_id']] += 1; continue
            if rec is None: rec = slice_records(s)
            x = rec[r['record_id']]; m = FM['streams'][x['stream']]; f = x['fields']
            det = [[l, fd, kd, f[fd] if isinstance(f[fd], str) else json.dumps(f[fd])] for l, fd, kd in m['print'] if f.get(fd) not in (None, '')] + [['CMS flag', fd, 'pdf', 'Y'] for fd in m['flags'] if f.get(fd) == 'Y']
            EXP[r['spine_id']][(s['folder'], rid)] = {'row': r, 'details': det, 'src': {nf: f[nf] for nf in m['name_fields'] if f.get(nf)}, 'stream': x['stream'], 'lane': s['lane'], 'jurisdiction': s['jurisdiction']}
res = {}
FOOT = re.compile(r'^Draft, not a notice\..*page \d+ of \d+\s*$', re.M)
def pdftext(p): return FOOT.sub('', subprocess.run(['pdftotext', '-raw', p, '-'], capture_output=True, text=True).stdout)
for sp, ed in sorted(key['editions'].items()):
    if ONLY and sp not in ONLY: continue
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
    pub_main, adm_main = pub, adm
    vol_files = sorted(glob.glob(f'{root}/{ed}/{ed}-names-*-of-*.pdf')) if V4 else []
    vol_text = ''.join(pdftext(v) for v in vol_files)
    pub, adm = pub + vol_text, adm + vol_text     # the name volumes hold public rows only and belong to both editions
    IDX = [json.loads(l) for l in gzip.open(d + '/data/name_index.jsonl.gz', 'rt', encoding='utf-8')] if V4 else []
    src_text = {dd[3] for x in IDX for dd in x['details']} | {v for x in IDX for v in x['source_name_fields'].values()}
    RD = json.load(open(d + '/data/readings.json')) if os.path.exists(d + '/data/readings.json') else []
    RDN = [''.join(x['text'].split()) for x in RD]
    names = sorted({x['row'].get('name_as_listed') or '' for x in rows} | {x['entity_name_as_listed'] or '' for x in rows} | {x['row']['key_value'] for x in rows} | src_text, key=len, reverse=True)
    def strip_names(txt):
        f = ' '.join(txt.split())
        for nm in names:
            if nm and (BAN.search(nm) or BAN12.search(nm)): f = f.replace(' '.join(nm.split()), ' ')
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
    pub_names = {(x['row'].get('name_as_listed') or '') for x in rows if x['row']['visibility'] == 'public'} | {(x['entity_name_as_listed'] or '') for x in rows} | src_text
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
            if V5:
                # re-issued rows, recomputed here: same place, equal in every field but the four a re-issue changes; one new row per earlier row
                RE = ('name_as_listed', 'spine_row_id', 'record_id', 'doc_id')
                sg = lambda k, v: json.dumps([k[0], k[1], k[2], {f: x for f, x in v.items() if f not in RE}], sort_keys=True)
                gone_ = sorted(k for k in old if k not in new); pool_ = collections.defaultdict(list)
                for k in sorted(k for k in new if k not in old): pool_[sg(k, new[k])].append(k)
                ri_ = {}
                for same_record in (True, False):
                    for k in gone_:
                        if k in ri_: continue
                        c_ = pool_.get(sg(k, old[k]), [])
                        j_ = next((i for i, a_ in enumerate(c_) if new[a_]['record_id'] == old[k]['record_id'] or not same_record), None)
                        if j_ is not None: ri_[k] = c_.pop(j_)
                m5 = {'gone_reissued_by_slice': len(ri_), 'gone_reissued_same_record': sum(1 for k, a_ in ri_.items() if new[a_]['record_id'] == old[k]['record_id']),
                      'gone_reissued_new_record': sum(1 for k, a_ in ri_.items() if new[a_]['record_id'] != old[k]['record_id']),
                      'gone_reissued_name_filled': sum(1 for k, a_ in ri_.items() if not (old[k].get('name_as_listed') or '') and (new[a_].get('name_as_listed') or '')),
                      'gone_reissued_name_changed': sum(1 for k, a_ in ri_.items() if (old[k].get('name_as_listed') or '') and (new[a_].get('name_as_listed') or '') != old[k]['name_as_listed']),
                      'gone_reissued_sha256': sha('\n'.join('|'.join(k) + '>' + ri_[k][3] for k in sorted(ri_)).encode()),
                      'gone_unexplained': len(gone_) - len(ri_) - cf['gone_re_keyed_by_slice'], 'added_new': mine['added'] - len(ri_) - cf['gone_re_keyed_by_slice']}
                R['10_carry_forward'] = R['10_carry_forward'] and all(m5[k] == want_c[k] == cf[k] for k in m5) \
                    and {(x['lane'], x['jurisdiction'], x['role'], x['row']['spine_row_id']): x['reissued_as'] for x in cf['gone_rows']} == {k: (ri_[k][3] if k in ri_ else None) for k in gone_} \
                    and all(not x['now_under_entities'] for x in cf['gone_rows'] if x['reissued_as']) \
                    and (not ri_ or all(ns(f"{len(ri_):,} are here as their slice re-issued them") in t_ for t_ in (NP, NA)))   # compared without spaces: the PDF can wrap inside "re-issued"
                R['T11_no_row_dropped_unexplained'] = m5['gone_unexplained'] == 0 and cf['gone_unexplained'] == 0
                # T14: every earlier row is here, identical or re-issued, with the same visibility; nothing new is public unless the key says so
                R['T14_visibility_as_previous'] = all(new[k]['visibility'] == v['visibility'] for k, v in old.items() if k in new) and all(new[a_]['visibility'] == old[k]['visibility'] and new[a_]['label'] == old[k]['label'] for k, a_ in ri_.items())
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
    if V4:
        item = lambda n_: next(i for i in key['items'] if i['edition'] == ed and i['id'].endswith(n_))
        exp = EXP[sp]; want_n = item('-12')['names']; want_s = item('-13')['sections']; nsum = json.load(open(d + '/data/name_index_summary.json'))
        # -12, T14, T15: the sealed index is exactly the public party rows, each once, values equal to the slice's record
        got = collections.Counter((x['folder'], x['spine_row_id']) for x in IDX)
        same = lambda x, e: all(x[k] == e['row'][k] for k in ('key_system', 'key_value', 'entity_id')) and x['name_as_listed'] == (e['row'].get('name_as_listed') or '') \
            and x['details'] == e['details'] and x['source_name_fields'] == e['src'] and x['stream'] == e['stream'] and x['lane'] == e['lane'] and x['jurisdiction'] == e['jurisdiction']
        R['12_index_is_the_public_party_rows'] = got == collections.Counter(exp.keys()) and all(same(x, exp[(x['folder'], x['spine_row_id'])]) for x in IDX if (x['folder'], x['spine_row_id']) in exp)
        line = lambda f, rid: f'{f}|{rid}'
        mine = {'party_rows': len(exp), 'non_party_rows': NONP[sp], 'detail_values': sum(len(e['details']) for e in exp.values()),
                'party_rows_sha256': sha('\n'.join(sorted(line(*k) for k in exp)).encode()),
                'details_sha256': sha('\n'.join(sorted(line(*k) + '|' + '|'.join(f'{dd[1]}={dd[3]}' for dd in e['details']) for k, e in exp.items())).encode())}
        R['12_counts_equal_key'] = all((want_n.get(k) or 0) == v for k, v in mine.items() if not k.endswith('sha256')) and (not exp or all(want_n[k] == v for k, v in mine.items() if k.endswith('sha256'))) \
            and nsum['party_rows'] == mine['party_rows'] and nsum['non_party_rows'] == mine['non_party_rows'] and nsum['detail_values'] == mine['detail_values']
        R['T14_no_admin_row_in_index'] = all(SRC[x['folder']][x['spine_row_id']]['visibility'] == 'public' and SRC[x['folder']][x['spine_row_id']]['label'] == 'official_id' for x in IDX)
        # -13, T13: sections and order, recomputed
        byid = collections.defaultdict(set)
        for e in exp.values():
            if e['row']['key_system'] not in OWN: byid[(e['row']['key_system'], e['row']['key_value'])].add(e['row'].get('name_as_listed') or '')
        secof = lambda x: 'B' if x['key_system'] in OWN else ('A' if any(byid.get((x['key_system'], x['key_value']), ())) else 'C')
        R['13_sections'] = all(x['section'] == secof(x) for x in IDX)
        ents = []
        for x in IDX:
            k = (x['section'], x['key_system'], x['key_value']) if x['section'] != 'B' else ('B', x['folder'], x['spine_row_id'])
            if ents and ents[-1][0] == k: ents[-1][1].append(x)
            else: ents.append((k, [x]))
        A = [e for e in ents if e[0][0] == 'A']; Bs = [e for e in ents if e[0][0] == 'B']; C = [e for e in ents if e[0][0] == 'C']
        first = lambda k: min(((nm_.casefold(), nm_) for nm_ in byid.get((k[1], k[2]), ()) if nm_), default=('', ''))   # an entry the slices do not support must fail the checks, not stop the grader
        okA = [(first(k), (k[1], k[2])) for k, _ in A]; okB = [(v[0]['lane'], v[0]['jurisdiction'], v[0]['entity_id'], v[0]['folder'], v[0]['spine_row_id']) for _, v in Bs]; okC = [(k[1], k[2]) for k, _ in C]
        R['13_order'] = okA == sorted(okA) and okB == sorted(okB) and okC == sorted(okC) and [e[0][0] for e in ents] == ['A'] * len(A) + ['B'] * len(Bs) + ['C'] * len(C) \
            and len({k for k, _ in ents}) == len(ents)
        idl = lambda E_: sha('\n'.join(sorted(f'{k[1]}:{k[2]}' for k, _ in E_)).encode())
        R['13_counts_equal_key'] = (len(A), sum(len(v) for _, v in A), len(Bs), len(C), sum(len(v) for _, v in C)) == tuple((want_s.get(k) or 0) for k in ('section_A_ids', 'section_A_rows', 'section_B_rows', 'section_C_ids', 'section_C_rows')) \
            and (not exp or (idl(A), idl(C)) == (want_s['section_A_ids_sha256'], want_s['section_C_ids_sha256']))
        R['T13_section_B_one_line_per_row'] = all(len(v) == 1 for _, v in Bs)
        # -14, T15, T16: every entry is printed, in order, with its names before its ID and its values after it.
        # Each check reads that entry's own text only: the heading is the text that ends at the entry's ID, exactly as long as
        # the entry's own names, and the values are read from the ID to the start of the next entry's heading (review of PR 187).
        def walk(text):
            N_ = ns(text); pos = []; toks = []; cur = 0; missing = 0
            for k, v in ents:
                tok = ns(f"[{v[0]['key_system']}:{v[0]['key_value']}]"); i = N_.find(tok, cur); toks.append(tok)
                if i < 0: missing += 1; pos.append(None); continue
                pos.append(i); cur = i + len(tok)
            heads = []
            for k, v in ents:
                nm_ = sorted({x['name_as_listed'] for x in v if x['name_as_listed']})
                if k[0] == 'B': hb = [ns(v[0]['name_as_listed']), ns('named in the record of'), ns(v[0]['entity_name_as_listed'] or '(no name in slice)')]; hl = sum(map(len, hb))
                elif nm_: hb = [ns(t) for t in nm_]; hl = sum(map(len, hb)) + len(hb) - 1     # the names of one ID are printed with one mark between them
                else: hb = [ns('the rows list no name for this ID')]; hl = len(hb[0])
                heads.append((hb, hl, bool(nm_)))
            nxt = [None] * len(ents); j = None
            for n_ in range(len(ents) - 1, -1, -1):
                nxt[n_] = j
                if pos[n_] is not None: j = n_
            bad = 0
            for n_, (k, v) in enumerate(ents):
                if pos[n_] is None: continue
                hb, hl, named = heads[n_]; a0 = pos[n_] + len(toks[n_])
                want_a = {ns(dd[1] if dd[0] == 'CMS flag' else dd[3]) for x in v for dd in x['details'] if dd[2] == 'pdf'}
                if k[0] != 'B': want_a |= {ns(x['entity_name_as_listed'] or '') for x in v}     # Sections A and C list each facility under the ID
                if not named: want_a |= {ns(val) for x in v for val in x['source_name_fields'].values()}
                if nxt[n_] is not None: end = pos[nxt[n_]] - heads[nxt[n_]][1]
                else:   # the last entry: no later heading bounds it, so read no further than its own text can run
                    end = a0 + 2 * sum(len(ns(' '.join(str(c) for dd in x['details'] for c in dd))) + len(ns(x['entity_name_as_listed'] or '')) + len(ns(' '.join(x['source_name_fields'].values()))) + 80 for x in v)
                before = N_[max(0, pos[n_] - hl):pos[n_]]; after = N_[a0:max(a0, end)]
                if not all(t in before for t in hb) or not all(t in after for t in want_a): bad += 1
            return missing, bad
        if IDX:
            wp = walk(pub); wa = walk(adm) if not vol_files else wp
            R['14_every_entry_printed'] = wp == (0, 0) and wa == (0, 0)
            leg_ok = all(ns(fd) in ns(t_) for t_ in (pub_main, adm_main) for st, m in nsum['legend'].items() for l, fd, kd in m['labels']) \
                and all(ns(v_) in ns(t_) for t_ in (pub_main, adm_main) for m in nsum['legend'].values() for vals in m['printed_once'].values() for v_ in vals)
            R['14_legend_and_words'] = leg_ok and all('not a finding against anyone' in ' '.join(t_.split()) for t_ in (pub_main, adm_main)) \
                and all(ns(os.path.basename(v_)) in ns(t_) for v_ in vol_files for t_ in (pub_main, adm_main))
            # -15: the spreadsheets
            def read_csv(kind):
                p_ = f'{root}/{ed}/{ed}-names-{kind}.csv'
                raw = open(p_, 'rb').read() if os.path.exists(p_) else zipfile.ZipFile(p_ + '.zip').read(f'{ed}-names-{kind}.csv')
                return list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'), newline='')))
            cp, ca = read_csv('public'), read_csv('admin')
            def row_ok(c, x):
                dd = {a[0]: a[3] for a in x['details'] if a[0] != 'CMS flag'}
                return c['section'] == x['section'] and c['name_as_listed'] == x['name_as_listed'] and c['key_system'] == x['key_system'] and c['key_value'] == x['key_value'] and c['facility_id'] == x['entity_id'] \
                    and c['jurisdiction'] == x['jurisdiction'] and c['visibility'] == 'public' and all(c.get(l) == v_ for l, v_ in dd.items()) and sum(1 for l in c if l in dd or (c[l] and l not in FIXED)) == len(dd) \
                    and c['cms_flags_y'] == '; '.join(a[1] for a in x['details'] if a[0] == 'CMS flag')
            FIXED = {'section', 'name_as_listed', 'key_system', 'key_value', 'lane', 'jurisdiction', 'facility_id', 'facility_name_as_listed', 'record_stream', 'cms_flags_y', 'source_name_fields', 'visibility', 'visibility_reason', 'slice_folder', 'spine_row_id'}
            by = {(x['folder'], x['spine_row_id']): x for x in IDX}
            R['15_public_spreadsheet'] = len(cp) == len(IDX) and collections.Counter((c['slice_folder'], c['spine_row_id']) for c in cp) == got and all(row_ok(c, by[(c['slice_folder'], c['spine_row_id'])]) for c in cp)
            adm_rows = {(x['folder'], x['row']['spine_row_id']): x['row'] for x in rows if x['row']['visibility'] == 'admin'}
            ca_pub = [c for c in ca if c['visibility'] == 'public']; ca_adm = [c for c in ca if c['visibility'] == 'admin']
            R['15_admin_spreadsheet'] = len(ca_pub) == len(IDX) and collections.Counter((c['slice_folder'], c['spine_row_id']) for c in ca_pub) == got \
                and all(row_ok(c, by[(c['slice_folder'], c['spine_row_id'])]) for c in ca_pub) \
                and collections.Counter((c['slice_folder'], c['spine_row_id']) for c in ca_adm) == collections.Counter(adm_rows.keys()) \
                and all(c['name_as_listed'] == (adm_rows[(c['slice_folder'], c['spine_row_id'])].get('name_as_listed') or '') and c['section'] == 'admin' for c in ca_adm)
            R['T14_public_spreadsheet_has_no_admin_row'] = not any((c['slice_folder'], c['spine_row_id']) in adm_rows for c in cp)
        else:
            R['14_empty_index_says_why'] = all('names a party' in ' '.join(t_.split()) and 'does not mean no one is involved' in ' '.join(t_.split()).lower() for t_ in (pub_main, adm_main)) and not vol_files
            R['15_no_spreadsheet_for_an_empty_index'] = not glob.glob(f'{root}/{ed}/{ed}-names-*')
        if sp == 'ownership': R['T17_board_gap_named'] = all('Form 990' in ' '.join(t_.split()) and 'not a finding that there are none' in ' '.join(t_.split()) for t_ in (pub_main, adm_main))
        if V5 and sp in ('ownership', 'real_estate'): R['T17_related_parties_gap_named'] = all('A-8-1' in ' '.join(t_.split()) and 'related parties each home filed' in ' '.join(t_.split()) and ' '.join(t_.split()).count('not a finding that there are none') >= (2 if sp == 'ownership' else 1) for t_ in (pub_main, adm_main))
        R['T18_streams_are_listed_ones'] = all(x['stream'] in FM['streams'] for x in IDX)
    res[ed] = {'seal': seal, 'checks': R, 'pass': all(R.values()), 'leaks_first': leaks[:5], 'admin_missing_first': miss[:5] if 'miss' in dir() else [], 'score_hits': hits[:5]}
    print(ed, 'PASS' if all(R.values()) else 'FAIL', [k for k, v in R.items() if not v])
json.dump(res, open(outp, 'w'), indent=1, sort_keys=True)
