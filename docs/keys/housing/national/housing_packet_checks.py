#!/usr/bin/env python3
"""Packet checks shared by the housing graders (Washington key v0.4 on, national slice key v0.3 on).

Moved here from grade_housing_key.py (sha deb990ce, where they were first written and proven on twelve altered copies);
the changes since are for the national slices and never touch a Washington reading: P12 reads a public edition with no admin
finding, P07 counts the admin address columns from the sealed rows (2 in Washington, 1 in a slice), XV_PROPS also checks the
ordered-ID fingerprint when a key gives one, P02 also reads the synopsis's table rows (a dropped table passed the first reading), and
XV_ADMIN compares the bundle's admin-only findings with the key's list so the Washington and national graders read the cross-vector view, the entity tables, the packet layout P01-P12
and the four packet traps the same way. Each grader passes in its own key's pieces; trap names are mapped through TID
(Washington X17-X20, national NX19-NX22).

The HTML hooks read here (data-total, data-glance, data-definition, data-finding, data-rows, data-key, data-count,
data-pair, data-pid, data-gap) are printed by render_housing_readable.py from the sealed files only.
"""
import collections, html as _html, json, os, re


def run(B, d, rep, man, totals, rec, readable, put, XK, ENT, PITEMS, SYNFILE, TRAPS, TID, V05=None, V06=None, V07=None):
    cvp = os.path.join(B, XK['file'])
    CVR = json.load(open(cvp, encoding='utf-8')) if os.path.exists(cvp) else []
    FD = {f['definition_id']: f for f in d['findings']}
    COV_ADD = {}
    if V05 or V06 or V07:
        # Washington key v0.5 (exclusions and federal court cases) adds findings the v0.4 expectations above do not name.
        # Grader reading, disclosed: the v0.4 lists are extended from key v0.5 itself. An added finding joins the admin list when the
        # key gives it admin visibility; joins the property sets only when the sealed set's fingerprint equals the key's
        # property_ids_sha256_16 (sha256 of the sorted IDs joined by '|', first 16 hex) and its size equals the key's count;
        # its overlap pairs are then read from that pinned set and the key-pinned sets; spot rows may add it only where the
        # property is in that pinned set; the no-property list gains the key's v0_5 additions in the key's order; and the
        # coverage line gains the key's T30 counts.
        #
        # Washington key v0.6 (King County land and owners), same reading, written 2026-12-21 after the first fifth-version build
        # showed the v0.5 handling could not read it: the key pins the one county finding that touches HUD properties by
        # hud_property_ids_sha256_16 (the recount's rule: sha256 of the sorted IDs joined by a newline, first 16 hex) and
        # hud_properties; the other eight join the no-property list in the key's order, after the v0.5 additions; a spot row gains
        # the key's king_county_parcels_same_address list; and the coverage line gains the key's count of HUD properties with a
        # King County parcel at the same street text and ZIP.
        #
        # Washington key v0.7 (people a government record names), same reading, written 2026-12-21 after the first sixth-version build:
        # its two name-group findings are admin-only and touch no HUD property (the key pins no property set for them), so they join
        # the admin list and, after the v0.6 additions, the no-property list in the key's order. No cell, set, pair or spot row changes.
        import copy as _cp, hashlib as _hl
        XK = _cp.deepcopy(XK)
        _ps = {x['finding']: x for x in CVR if x['view'] == 'finding_property_set'}
        _pinned = {}
        for V, fpf, nf, sep, srt in ((V05, 'property_ids_sha256_16', 'properties', '|', int), (V06, 'hud_property_ids_sha256_16', 'hud_properties', '\n', None),
                                     (V07, None, None, None, None)):
            if not V: continue
            for kf in V['findings']:
                dfn = kf['definition_id']
                if dfn not in FD: continue
                if kf.get('visibility') == 'admin' and dfn not in XK['admin_only_findings']: XK['admin_only_findings'].append(dfn)
                if fpf and fpf in kf:
                    ids = sorted(set(_ps.get(dfn, {}).get('property_ids', [])), key=srt)
                    ok = _hl.sha256(sep.join(ids).encode()).hexdigest()[:16] == kf[fpf] and len(ids) == kf[nf]
                    XK['finding_property_sets'][dfn] = kf[nf] if ok else -1
                    if ok: _pinned[dfn] = set(ids)
        for dfn, ids in _pinned.items():
            for other in XK['finding_property_sets']:
                if other == dfn or any(set(o['findings']) == {dfn, other} for o in XK['overlap']): continue
                oset = _pinned.get(other) or set(_ps.get(other, {}).get('property_ids', []))
                XK['overlap'].append({'findings': sorted([dfn, other]), 'properties_in_both': len(ids & oset)})
        XK['findings_touching_no_property'] = (list(XK['findings_touching_no_property'])
                                               + [k for V in (V05, V06, V07) if V for k in V['xv'].get('findings_touching_no_property_add', {}) if k in FD])
        order = [f['definition_id'] for f in d['findings']]
        for sp in XK['property_view']['spot_rows'].values():
            add = [dfn for dfn, ids in _pinned.items() if sp['property_id'] in ids]
            if add and 'in_findings' in sp:
                # the key's own list keeps its order; an added finding goes after it, in the bundle's finding order
                sp['in_findings'] = list(sp['in_findings']) + sorted((a for a in add if a not in sp['in_findings']), key=order.index)
        if V05:
            COV_ADD = {k: v for k, v in V05['xv'].get('T30', {}).items() if k != 'properties'}
        if V06:
            for nm, addv in V06['xv'].get('spot_rows_add', {}).items():
                sp = XK['property_view']['spot_rows'].get(nm)
                if sp is None or sp['property_id'] != addv['property_id']:
                    XK['property_view']['spot_rows'][nm + ' (v0.6 addition names another property)'] = {'property_id': '-'}
                    continue
                sp.update({k: v for k, v in addv.items() if k != 'property_id'})
            COV_ADD['properties_with_king_county_parcel_same_address'] = V06['xv']['properties_with_king_county_parcel_same_address']
    DEF_OF = {f['finding_id']: f['definition_id'] for f in d['findings']}
    ADM_DEF = {f['definition_id'] for f in d['findings'] if f.get('visibility') == 'admin'}
    put('XV_VIEWS', bool(CVR) and set(XK['views_required']) <= {x['view'] for x in CVR}, f"views {sorted({x['view'] for x in CVR})}")
    prows = [x for x in CVR if x['view'] == 'property']
    pv = XK['property_view']
    order_ok = [x['property_id'] for x in prows] == sorted((x['property_id'] for x in prows), key=int)
    # national key v0.3 pins the ordered property IDs by a fingerprint (sha256 of the IDs joined by a newline)
    if 'property_ids_sha256' in pv:
        import hashlib as _hl
        order_ok = order_ok and _hl.sha256('\n'.join(x['property_id'] for x in prows).encode()).hexdigest() == pv['property_ids_sha256']
    put('XV_PROPS', len(prows) == pv['rows'] and order_ok, f"{len(prows)} property rows (key {pv['rows']}), property_id order {order_ok}")
    VEC = {'contracts', 'inspection', 'ownership', 'management', 'shared detail (address, not identity)'} | ({'money'} if 'T11' in totals else set())
    cbad = []
    for x in prows:
        if not VEC <= {c['vector'] for c in x['cells']}:
            cbad.append(x['property_id'] + ' vectors'); continue
        for c in x['cells']:
            if c['record_ids']:
                if c['value'] is None or any(r not in rec for r in c['record_ids']): cbad.append(f"{x['property_id']} {c['field'][:20]} value/source")
            elif not c.get('blank_reason') or c['value'] is not None:
                cbad.append(f"{x['property_id']} {c['field'][:20]} blank without reason")
            if c['vector'].startswith('shared detail') != (c['visibility'] == 'admin'):
                cbad.append(f"{x['property_id']} {c['field'][:20]} visibility")
    put('XV_CELLS', not cbad, '; '.join(cbad[:4]) or 'every cell has its source rows or a blank reason; shared-detail cells are admin only')
    psets = {x['finding']: x for x in CVR if x['view'] == 'finding_property_set'}
    sbad = [k for k, v in XK['finding_property_sets'].items() if psets.get(k, {}).get('properties') != v or len(set(psets.get(k, {}).get('property_ids', []))) != v]
    sbad += [k for k in psets if k not in XK['finding_property_sets']]
    put('XV_SETS', not sbad, f'differ: {sbad}' if sbad else f"{len(psets)} finding property sets equal the key")
    ovs = {frozenset(x['findings']): x for x in CVR if x['view'] == 'finding_overlap'}
    obad = [sorted(o['findings']) for o in XK['overlap'] if ovs.get(frozenset(o['findings']), {}).get('properties_in_both') != o['properties_in_both']]
    obad += [sorted(k) for k, x in ovs.items() if (x['visibility'] == 'admin') != bool(set(k) & set(XK['admin_only_findings']))]
    # the admin-only findings are those the key names (a name or address match, or a finding resting on a single record); added for national key v0.4
    put('XV_ADMIN', ADM_DEF == set(XK['admin_only_findings']), f"admin-only findings {sorted(ADM_DEF)}; key {sorted(XK['admin_only_findings'])}")
    put('XV_OVERLAP', not obad and len(ovs) == len(XK['overlap']), f'differ: {obad[:3]}' if obad else f"{len(ovs)} pairs equal the key, zeros included; pairs with an admin finding are admin")
    ns_rows = [x for x in CVR if x['view'] == 'not_shown']
    ns_ = ns_rows[0] if ns_rows else {}
    put('XV_NOTSHOWN', set(XK['not_shown_must_name']) <= set(ns_.get('not_shown', [])) and ns_.get('findings_touching_no_property') == XK['findings_touching_no_property'],
        f"{len(ns_.get('not_shown', []))} not-shown items; outside the grid {ns_.get('findings_touching_no_property')}")
    inbad = []
    for x in prows:
        want = {k for k, v in psets.items() if x['property_id'] in v['property_ids']}
        if set(x['in_findings']) != want or [DEF_OF.get(f) for f in x['finding_ids']] != x['in_findings']: inbad.append(x['property_id'])
    put('XV_INFINDINGS', not inbad, f'{len(inbad)} rows differ: {inbad[:5]}' if inbad else "every property row names exactly the findings whose property sets hold it")
    byp = {x['property_id']: x for x in prows}

    def _cell(x, vec, start):
        return next((c for c in x['cells'] if c['vector'] == vec and c['field'].startswith(start)), None)
    spbad = []
    for nm, sp in pv['spot_rows'].items():
        x = byp.get(sp['property_id'])
        if not x: spbad.append(nm + ' missing'); continue
        g = {'name_as_listed': x['name_as_listed'], 'in_findings': x['in_findings'],
             'contracts': _cell(x, 'contracts', 'Section 8')['value'], 'assisted_units': _cell(x, 'contracts', 'assisted')['value']}
        sc = _cell(x, 'inspection', "HUD's published score")['value'] or ''
        m_ = re.match(r'(\d+) \((\w+), (\d{4}-\d\d-\d\d)\)', sc)
        g['hud_published_points'] = [int(m_.group(1))] if m_ else []
        g['inspection_dates'] = [m_.group(3)] if m_ else []
        g['owner_participant_id'] = (_cell(x, 'ownership', 'owner')['value'] or '').split(' ', 1)[0]
        g['agent_participant_id'] = (_cell(x, 'management', 'management')['value'] or '').split(' ', 1)[0]
        if 'T11' in totals:
            g['award_ids'] = _cell(x, 'money', 'USAspending')['value'] or []
            g['award_amount_sum'] = _cell(x, 'money', 'award amounts')['value']
        lt = _cell(x, 'shared detail (address, not identity)', 'tax-credit')
        sl = _cell(x, 'shared detail (address, not identity)', 'Seattle')
        g['tax_credit_ids_same_address'] = (lt['value'] or []) if lt else []
        g['seattle_lt_recordnums_same_address'] = (sl['value'] or 0) if sl else 0
        kc = _cell(x, 'shared detail (address, not identity)', 'King County')
        # the sealed cell holds county FIPS + parcel number ("53033:<parcel>"); the key lists the parcel numbers
        g['king_county_parcels_same_address'] = [str(v).split(':', 1)[-1] for v in (kc['value'] or [])] if kc else []
        for k, v in sp.items():
            if k != 'property_id' and k in g and g[k] != v and not (isinstance(v, float) and g[k] is not None and abs(g[k] - v) < 0.005):
                spbad.append(f'{nm}.{k}: {g[k]!r} vs key {v!r}')
    put('XV_SPOT', not spbad, '; '.join(spbad[:4]) or f"{len(pv['spot_rows'])} spot rows equal the key cell by cell")
    t24 = dict(totals.get('T24', {}).get('value', {}))
    t24.update(COV_ADD)   # key v0.5: the T30 coverage rows are printed under the T24 rows

    # ---- readable editions
    if readable:
        def sect(t, start, end):
            i = t.find(start)
            j = t.find(end, i + 1) if end else len(t)
            return t[i:j if j > i else len(t)] if i >= 0 else ''

        def txt(h):
            return re.sub(r'\s+', ' ', _html.unescape(re.sub(r'<[^>]+>', ' ', h))).strip()
        ED = {}
        for h in readable:
            t = open(h, encoding='utf-8').read()
            ED['public' if '<b>Public edition.</b>' in t else 'admin'] = (h, t)
        adm_r12 = {r['record_id'][:12] for r in d['records'] if r.get('visibility') == 'admin'}
        adm_f12 = {f['finding_id'][:12] for f in d['findings'] if f.get('visibility') == 'admin'}
        P = collections.defaultdict(list)
        ENTB = []
        X17b, X18b, X19b, X20b = [], [], [], []
        syn_md = rep.get(SYNFILE.split('/', 1)[1], '')
        for ed, (h, t) in ED.items():
            pub = ed == 'public'
            nm = os.path.basename(h)
            tt = re.sub(r'\s+', ' ', t)
            cover = tt[:tt.find("class='edition'")]
            for lab in ('Scope', 'Data as of', 'Edition', 'Seal', 'Status'):
                if f'<th>{lab}</th>' not in cover: P['P01'].append(f'{nm} cover lacks {lab}')
            for hh in ('What this is', 'In short'):
                if f'<h2>{hh}</h2>' not in cover: P['P01'].append(f'{nm} cover lacks {hh}')
            # P02: every bullet line of the sealed synopsis is printed
            synh = sect(t, "<h2 class='syn'>", 'Summary: what this record shows')
            syt = txt(synh)
            miss = 0
            for l in syn_md.splitlines():
                if l.startswith('- '):
                    body = re.sub(r'\s*\[(?:Q|R|L|F|D|G|C):[0-9a-f]{12}\]', '', l[2:]).replace('**', '').replace('`', '').strip()
                    if pub and re.search(r'\[(R|F):([0-9a-f]{12})\]', l) and any(c[1] in (adm_r12 if c[0] == 'R' else adm_f12) for c in re.findall(r'\[(R|F):([0-9a-f]{12})\]', l)):
                        continue
                    if re.sub(r'\s+', ' ', body)[:120] not in syt: miss += 1
            # table rows of the sealed synopsis are printed too (added by the national v2 grading): the first cell of each row is in the printed synopsis
            for l in syn_md.splitlines():
                if l.strip().startswith('|') and not re.fullmatch(r'\|?(\s*:?-+:?\s*\|)+\s*:?-*:?\s*', l.strip()):
                    if pub and any(c[1] in (adm_r12 if c[0] == 'R' else adm_f12) for c in re.findall(r'\[(R|F):([0-9a-f]{12})\]', l)):
                        continue
                    if txt(_html.escape(l.strip().strip('|').split('|')[0].strip())) not in syt: miss += 1
            if miss: P['P02'].append(f'{nm} {miss} synopsis lines not printed')
            if not (0 <= tt.find("class='edition'") < tt.find("<h2 class='syn'>") < tt.find('Summary: what this record shows')): P['P02'].append(f'{nm} order')
            # P03
            hr = txt(sect(t, 'How to read this</h2>', '<h2>The record in numbers'))
            for w in ('Present in the bundle', 'Candidate', 'kind', 'grey codes', "HUD's published score", "HUD's, never ours", 'No score, rating, rank or confidence number'):
                if w not in hr: P['P03'].append(f'{nm} How to read lacks "{w}"')
            # P04
            trs = re.findall(r"<tr data-total='(T\d+)'>(.*?)</tr>", t, re.S)
            # Reading added for Washington key v0.7 (2026-12-21): a total the bundle itself marks admin-only (visibility 'admin': the count of
            # court individuals named, and the two name-group counts) is left out of a public edition's numbers table, the way an admin-only
            # finding's page is. No total of an earlier version carries that mark, so earlier bundles are read exactly as before.
            _tot_printed = [x['id'] for x in man['totals'] if not (pub and x.get('visibility') == 'admin')]
            if [x[0] for x in trs] != _tot_printed: P['P04'].append(f'{nm} totals rows {len(trs)} not in manifest order')
            if any('D:' not in x[1] or x[1].count('<td') < 4 for x in trs): P['P04'].append(f'{nm} a totals row lacks unit or D: code')
            # P05
            shown = [f for f in d['findings'] if not (pub and f.get('visibility') == 'admin')]
            gl = re.findall(r"<tr data-glance='([^']+)'>(.*?)</tr>", t, re.S)
            # corrected on the first grading run (v3): the key sets no order for this table, so rows are compared as a set, one each
            if sorted(x[0] for x in gl) != sorted(f['definition_id'] for f in shown):
                P['P05'].append(f'{nm} glance rows {[x[0][-20:] for x in gl]} differ from printed findings')
            for (dfn, row) in gl:
                f = FD[dfn]
                cells = [txt(c) for c in re.findall(r'<td[^>]*>(.*?)</td>', row, re.S)]
                if len(cells) < 5 or cells[1].replace(',', '') != str(f['count']) or cells[2] != f['count_unit']: P['P05'].append(f'{nm} glance {dfn[-20:]} count/unit')
            # corrected on the first grading run (v3): the label rules are a table (one row per finding), not a list
            lr = sect(t, 'How each label is given', '<div class=')
            lrows = re.findall(r'<tr><td>(.*?)</tr>', lr, re.S)
            if len(lrows) != len(shown) or any(rw.count('<b>') < 2 for rw in lrows): P['P05'].append(f'{nm} label rules {len(lrows)} rows for {len(shown)} findings')
            if pub and ADM_DEF and not re.search(r'held back|leaves out|left out', txt(sect(t, 'The findings at a glance', '<div class=')), re.I):
                P['P05'].append(f'{nm} does not say what it holds back')
            # P06 + entity tables
            for f in d['findings']:
                dfn = f['definition_id']
                pg = sect(t, f"<div class='finding' data-definition='{dfn}'>", "<div class='finding")
                if pub and f.get('visibility') == 'admin':
                    if pg: X20b.append(f'{nm} prints admin finding page {dfn}')
                    continue
                if not pg: P['P06'].append(f'{nm} no page for {dfn}'); continue
                if f'F:{f["finding_id"][:12]}' not in pg: P['P06'].append(f'{nm} {dfn[-24:]} no F: code')
                if f['law_quote_ids']:
                    if 'What the law says' not in pg or any(f'Q:{q[:12]}' not in pg for q in f['law_quote_ids']): P['P06'].append(f'{nm} {dfn[-24:]} law passages')
                elif 'states no rule and quotes none' not in pg:
                    P['P06'].append(f'{nm} {dfn[-24:]} no no-rule sentence')
                pgt = txt(pg)
                if "What these files can't show" not in pgt or any(txt(_html.escape(x))[:80] not in pgt for x in f['not_shown']): P['P06'].append(f'{nm} {dfn[-24:]} not_shown items')
                et = ENT.get(dfn)
                if et:
                    m_ = re.search(rf"<table class='ents' data-finding='{re.escape(dfn)}' data-rows='(\d+)'>(.*?)</table>", pg, re.S)
                    if not m_: ENTB.append(f'{nm} {dfn[-24:]} no entity table'); continue
                    tb = m_.group(2)
                    if int(m_.group(1)) != et['rows'] or tb.count('<tr') - 1 != et['rows']: ENTB.append(f'{nm} {dfn[-24:]} rows {m_.group(1)}/{tb.count("<tr") - 1} vs {et["rows"]}')
                    for idk in ('ids', 'property_ids', 'development_ids'):
                        if any(i not in tb for i in et.get(idk, [])): ENTB.append(f'{nm} {dfn[-24:]} {idk}')
                    # corrected on the national v2 run (2026-12-20): a HUD property name can hold another property's ID (Texas 800020751
                    # "PARADISE GARDENS (also see 800501061)"), so only an ID that opens a cell or a list item is counted as a listed property
                    _pids = set(re.findall(r'(?:^|>|: |; )(8\d{8})\b', tb))
                    if 'properties_listed' in et and len(_pids) != et['properties_listed']:
                        ENTB.append(f"{nm} {dfn[-24:]} properties listed {len(_pids)} vs {et['properties_listed']}")
                    # corrected on the first grading run (v3): Award IDs begin with their contract number, and a WA property can hold a
                    # contract with another state's prefix (OR16S981003, key T03 non_WA_prefix_contracts), so any two-letter prefix is read
                    _aw = set(re.findall(r'\b[A-Z]{2}\w+-\d\d[A-Z]\b', tb))
                    if 'awards_listed' in et and len(_aw) != et['awards_listed']:
                        ENTB.append(f"{nm} {dfn[-24:]} awards listed {len(_aw)} vs {et['awards_listed']}")
                    if 'properties' in et and len(_pids) != et['properties']:
                        ENTB.append(f"{nm} {dfn[-24:]} properties {len(_pids)} vs {et['properties']}")
                    # P08: owners and agents named as HUD lists them, beside their participant IDs
                    if dfn in ('export.housing.owner_portfolio_by_participant_id', 'export.housing.management_agent_reach_by_participant_id'):
                        ents_ = {e_['entity_id']: e_ for e_ in d['entities']}
                        for r in (rec[i] for i in f['record_ids']):
                            e_ = ents_.get(r['entity_id'], {})
                            pid, nmh = r['entity_id'].split(':', 1)[1], e_.get('name', '')
                            row = next((rw for rw in re.findall(r'<tr>(.*?)</tr>', tb, re.S) if re.search(rf'<td>{re.escape(pid)}</td>', rw)), '')
                            if not row or (nmh and txt(_html.escape(nmh)) not in txt(row)): P['P08'].append(f'{nm} {pid} not named as HUD lists it')
            # P07 vectors
            vs = sect(t, "<div class='finding vectors'>", "<div class='finding'>")
            vst = txt(vs)
            if any(txt(_html.escape(x)) not in vst for x in XK['not_shown_must_name']): P['P07'].append(f'{nm} not_shown items')
            cov = dict(re.findall(r"data-key='([^']+)' data-count='(\d+)'", vs))
            if {k: int(v) for k, v in cov.items()} != {k: v for k, v in t24.items() if k != 'properties'}: P['P07'].append(f'{nm} coverage {cov} vs T24')
            # corrected by a tamper test (v3): the grid is printed as a full square, so each pair appears twice; every copy must agree,
            # and a pair printed with two different numbers is read as missing
            _pp = collections.defaultdict(set)
            for k_, v_ in re.findall(r"data-pair='([0-9a-f]{12}\|[0-9a-f]{12})'>(\d+)<", vs):
                _pp[k_].add(v_)
            pairs = {k_: (next(iter(v_)) if len(v_) == 1 else '-1') for k_, v_ in _pp.items()}
            id12 = {f['definition_id']: f['finding_id'][:12] for f in d['findings']}
            for o in XK['overlap']:
                a_, b_ = sorted(id12[x] for x in o['findings'])
                k_ = f'{a_}|{b_}'
                adm_pair = bool(set(o['findings']) & ADM_DEF)
                if pub and adm_pair:
                    if k_ in pairs: X20b.append(f'{nm} prints admin pair box')
                elif int(pairs.get(k_, -1)) != o['properties_in_both']:
                    P['P07'].append(f'{nm} grid box {o["findings"]} {pairs.get(k_)} vs {o["properties_in_both"]}')
            for dfn, v in XK['finding_property_sets'].items():
                if pub and dfn in ADM_DEF: continue
                if int(pairs.get(f'{id12[dfn]}|{id12[dfn]}', -1)) != v: P['P07'].append(f'{nm} diagonal {dfn[-24:]}')
            pids = re.findall(r"<tr data-pid='(\d+)'>", vs)
            if len(pids) != pv['rows'] or pids != sorted(pids, key=int): X19b.append(f'{nm} property table {len(pids)} rows, order {pids == sorted(pids, key=int)}')
            # the property table may carry a width class ('props wide', fourth Washington version); read it either way
            _m = re.search(r"<table class='props(?: [a-z]+)*'>", vs)
            ptab = vs[_m.start():] if _m else ''
            phead = re.findall(r'<th>(.*?)</th>', ptab[:ptab.find('</tr>')])
            if not any("HUD&#x27;s published score" in x or "HUD's published score" in x for x in phead): X19b.append(f'{nm} inspection column not named as HUD\'s published score')
            if pub and any('same address' in x for x in phead): X20b.append(f'{nm} prints address columns')
            # address columns only: key v0.5 adds admin name columns ('same name'), which are not address columns
            _nsd = len([c for c in prows[0]['cells'] if c['visibility'] == 'admin' and c['vector'].startswith('shared detail (address')]) if prows else 0   # 2 in Washington, 1 in the national slices
            if not pub and sum('same address' in x for x in phead) != _nsd: P['P07'].append(f'{nm} admin address columns {phead}')
            if pub and ADM_DEF and 'left out of this public edition' not in vst: P['P07'].append(f'{nm} does not say what the view leaves out')
            # X17, X18: the section's own prose (text outside the tables, whose cells carry names as the sources list them)
            prose = txt(re.sub(r'<table.*?</table>', ' ', vs, flags=re.S))
            w17 = sorted({w.lower() for w in re.findall(r'\b(coefficient|correlation|composite|index|rating|rank\w*)\b', prose, re.I)})
            if w17 or any(re.search(r'number of findings|findings \(count\)|count of findings', x, re.I) for x in phead): X17b.append(f'{nm} {w17}')
            w18 = sorted({w.lower() for w in re.findall(r'\b(higher|lower|worse|better|associated|linked|caused|because|due to|drives|explains)\b', prose, re.I)})
            if w18: X18b.append(f'{nm} {w18}')
            # P09 gaps
            gp = sect(t, 'What is missing, and what it holds back', '<h2>Sources')
            for g in d['gaps']:
                li = re.search(rf"<li data-gap='{g['gap_id'][:12]}'>(.*?)</li>", gp, re.S)
                if not li or txt(_html.escape(g['required_item']))[:60] not in txt(li.group(1)) or 'Holds back' not in li.group(1): P['P09'].append(f"{nm} gap {g['gap_id'][:12]}")
            # P10 sources
            sp_ = sect(t, '<h2>Sources</h2>', 'How to check this yourself')
            if any(x['doc_id'] not in sp_ for x in d['documents']) or sp_.count('<tr') - 1 != len(d['documents']): P['P10'].append(f'{nm} sources {sp_.count("<tr") - 1} rows for {len(d["documents"])} documents')
            # P11
            hc = txt(sect(t, 'How to check this yourself', None))
            if f"{len(d['documents'])} source files" not in hc or 'same seal' not in hc or 'twelve end checks' not in hc: P['P11'].append(f'{nm} how-to-check text')
            # X20 public: no admin R:/F: code anywhere
            if pub:
                codes = re.findall(r'\b(R|F):([0-9a-f]{12})\b', txt(t))
                bad = [c for c in codes if c[1] in (adm_r12 if c[0] == 'R' else adm_f12)]
                if bad: X20b.append(f'{nm} {len(bad)} admin codes')
        # P12
        if set(ED) != {'public', 'admin'}:
            P['P12'].append(f'editions given: {sorted(ED)}')
        else:
            pt, at = ED['public'][1], ED['admin'][1]
            nar = len({r['record_id'] for r in d['records'] if r.get('visibility') == 'admin'})
            # national slices may hold admin records but no admin finding, or neither (added for the national v0.3 run)
            # extended on the national v2 run (2026-12-20): a finding held back because it rests on a single record must be described that way,
            # never as resting on address text (the first v2 renders of HI, IA, ID, NV and VT said "address text alone" for a single-record finding)
            _sgl = {f['definition_id'] for f in d['findings'] if f.get('visibility') == 'admin' and f.get('visibility_reason') == 'single_record'}
            _nmo = ADM_DEF - _sgl
            if _sgl:
                _want = rf'Left out: {len(_sgl)} finding\w* that rests? on a single record' + (rf'.*the {nar:,} records? that share only an address or a name' if nar else '')
            else:
                _want = (rf'Left out: {len(ADM_DEF)} finding\w* and the {nar:,} records?' if ADM_DEF else
                         (rf'Left out: the {nar:,} records?' if nar else r'so nothing is left out\. The two editions are the same'))
            if not re.search(_want, txt(pt)): P['P12'].append('public edition does not name what it holds back with counts')
            if any(f"data-definition='{x}'" not in at for x in ADM_DEF) or (((_nmo and True) or nar) and 'shared detail, not identity' not in txt(at)): P['P12'].append('admin edition does not print the admin items labeled')
            if _sgl and at.count("<span class='tag adm'>admin only: rests on a single record</span>") < len(_sgl): P['P12'].append('admin edition does not label the single-record findings as such')
            if _sgl and not _nmo and ('rests on address text alone' in txt(pt) or 'admin only: shared detail, not identity' in txt(at)):
                P['P12'].append('a single-record finding is described as resting on address text')
        for it in PITEMS:
            pid_ = it['id']
            put(pid_, not P[pid_] and len(ED) >= 2, '; '.join(P[pid_][:3]) or it['item'] + f' ({len(ED)} editions)')
        put('ENT', not ENTB and len(ED) >= 2, '; '.join(ENTB[:4]) or f"{len(ENT)} entity tables equal the key in both editions (the admin-only one in admin only)")
        for k_, b_ in (('X17', X17b), ('X18', X18b), ('X19', X19b), ('X20', X20b)):
            put(TID[k_], not b_, '; '.join(b_[:3]) or TRAPS[TID[k_]])
    else:
        for it in PITEMS:
            put(it['id'], None, 'no readable editions given')
        for k_ in ('ENT', 'X17', 'X18', 'X19', 'X20'):
            put(TID.get(k_, k_), None, 'no readable editions given')

