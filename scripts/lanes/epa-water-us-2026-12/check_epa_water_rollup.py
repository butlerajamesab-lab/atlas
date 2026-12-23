#!/usr/bin/env python3
"""Check the sealed national roll-up, and its readable page, against the answer key, EPA's national files and the 57 packets' own seals.

Imports the place checker's reading tools and nothing from the builder. The key's `national` part and each place's part are the reference; the rows the
roll-up reads for itself are compared with EPA's whole files, after their sha256 is checked.

Usage: python3 -I check_epa_water_rollup.py <national csv dir> <key dir> <pinned documents dir> <roll-up bundle> <dir with XX/ packets> <Washington bundle dir>
                                            [--page <html>] [--replay <second build>] [--json <out.json>]
Exit 0 only when every item passes.
"""
import collections, csv, hashlib, importlib.util, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('checker', os.path.join(HERE, 'check_epa_water_places.py'))
C = importlib.util.module_from_spec(spec); spec.loader.exec_module(C)
n, flat, same_words = C.n, C.flat, lambda s: C.flat(s).replace('|', '/')
GROUPS, STATUSES = ('own_program', 'epa_listed', 'epa_tied'), ('Resolved', 'Archived', 'Addressed', 'Unaddressed')
TYPES = ('CWS', 'NTNCWS', 'TNCWS')
NOT_CARRIED = re.compile(r'sha256$|industrial_user|^community_if|^survey_rows|^permits_outside')          # fingerprints, and the wrong counts the key holds so that they can be caught
PRIMACY = 'EPA has primacy in Wyoming, the District of Columbia, and in Indian country, except for the Navajo Nation.'


def truth(src, kd):
    """The key, and EPA's rows for the systems and permits the roll-up names itself."""
    S = {'key': json.load(open(os.path.join(kd, C.KEYFILE), encoding='utf-8')), 'national': dict(reversed(l.split()) for l in open(os.path.join(kd, 'national_csv_sha256.txt')))}
    S['runs'], S['orders'], S['vios'] = C.annexes(kd)
    N, codes = S['key']['national'], set(S['key']['jurisdictions'])
    ids = set(N['epa_run_not_placed']) | set(N['epa_run_shown_in_more_than_one_jurisdiction'])

    def rows(name, keep):
        p = os.path.join(src, name)
        if C.sha_file(p) != S['national'][name]:
            raise SystemExit('not the pinned EPA file: ' + name)
        with open(p, newline='', encoding='utf-8', errors='replace') as fh:
            return [r for r in csv.DictReader(fh) if keep(r)]
    S['systems'] = {r['PWSID']: r for r in rows('SDWA_PUB_WATER_SYSTEMS.csv', lambda r: r['PWSID'] in ids)}
    S['geo'] = collections.defaultdict(lambda: [set(), set()])
    for r in rows('SDWA_GEOGRAPHIC_AREAS.csv', lambda r: r['PWSID'] in ids):
        S['geo'][r['PWSID']][0].update({r['STATE_SERVED']} - {''}); S['geo'][r['PWSID']][1].update({r['TRIBAL_CODE']} - {''})
    S['permits'] = {r['EXTERNAL_PERMIT_NMBR']: r for r in rows('ICIS_PERMITS.csv', lambda r: r['PERMIT_TYPE_CODE'] == 'NPD' and r['VERSION_NMBR'] == '0' and r['EXTERNAL_PERMIT_NMBR'][:2] not in codes)}
    S['facilities'] = {r['NPDES_ID']: r for r in rows('ICIS_FACILITIES.csv', lambda r: r['NPDES_ID'] in S['permits'])}
    S['rule_names'] = []
    return S


class RollUp(C.Place):
    def __init__(self, S, B, packets, wa, page=None, replay=None):
        self.pl, self.S, self.rows, self.B, self.packets, self.wa, self.pages, self.replay = 'US', S, [], B, packets, wa, page, replay
        self.J, self.N = S['key']['jurisdictions'], S['key']['national']
        self.order = sorted(self.J, key=lambda c: self.J[c]['name'])

    def run(self):
        try:
            self.load(); self.sealed(); self.totals(); self.records(); self.printed(); self.findings(); self.prose(); self.page()
        except Exception as e:                                          # a stop is a failure with its own name, never a silent pass
            self.put('the checker finished', False, f'{type(e).__name__}: {e}')
        else:
            self.put('the checker finished', True)
        return self.rows

    def load(self):
        J = lambda p: json.load(open(os.path.join(self.B, p), encoding='utf-8'))
        self.man, self.R, self.F, self.G, self.Q, self.docs, self.meta = J('manifest.json'), J('data/records.json'), J('data/findings.json'), J('data/gaps.json'), J('data/quotes.json'), J('data/documents.json'), J('export_meta.json')
        self.rep = {x: open(os.path.join(self.B, 'report', x), encoding='utf-8').read() for x in sorted(os.listdir(os.path.join(self.B, 'report')))}
        self.by = collections.defaultdict(list)
        for r in self.R:
            self.by[r['stream']].append(r)

    def sealed(self):
        sums = open(os.path.join(self.B, 'SHA256SUMS'), 'rb').read()
        listed = dict(reversed(l.split('  ', 1)) for l in sums.decode().splitlines())
        held = {os.path.relpath(os.path.join(d, f), self.B) for d, _, fs in os.walk(self.B) for f in fs} - {'SHA256SUMS', 'export_meta.json'}
        self.put('seal: every file is listed and matches', set(listed) == held and all(C.sha_file(os.path.join(self.B, f)) == h for f, h in listed.items()))
        self.same('seal: the seal is the sha256 of the list', self.meta['seal'], hashlib.sha256(sums).hexdigest())
        self.same('manifest names this key', self.man['key'], C.KEYFILE)
        if self.replay:
            self.put('replay: a second build is byte-identical', open(os.path.join(self.replay, 'SHA256SUMS'), 'rb').read() == sums)
        fs = self.man['extract']['files']
        self.put("sources: every cut names EPA's pinned file by sha256 and is the one carried", fs and all(v['from_sha256'] == self.S['national'][v['from']] and v['sha256'] in {d['doc_id'] for d in self.docs} for v in fs.values()))
        self.packs = {}
        for c in self.order:                                             # each packet as it stands on disk, file by file
            d = self.wa if c == 'WA' else os.path.join(self.packets, c)
            raw = open(os.path.join(d, 'SHA256SUMS'), 'rb').read()
            good = all(C.sha_file(os.path.join(d, l.split('  ', 1)[1])) == l.split('  ', 1)[0] for l in raw.decode().splitlines())
            self.packs[c] = {'name': self.J[c]['name'], 'bundle': json.load(open(os.path.join(d, 'manifest.json')))['bundle'], 'seal': hashlib.sha256(raw).hexdigest() if good else 'broken', 'manifest': C.sha_file(os.path.join(d, 'manifest.json'))}
        self.put('packets: the manifest of each of the 57 packets is a document here', {p['manifest'] for p in self.packs.values()} <= {d['doc_id'] for d in self.docs} and len(self.packs) == 57)

    def totals(self):
        T, N = {t['id']: t['value'] for t in self.man['totals']}, self.N
        self.same('totals: only the two there are', sorted(T), ['national', 'places'])
        self.same('totals: each packet with its seal, as it stands on disk', T.get('places'), {c: {k: p[k] for k in ('name', 'bundle', 'seal')} for c, p in self.packs.items()})
        t, E = T.get('national', {}), N['permits']['marked_expired']
        O = {(r['PWSID'], r['case_number']): r['dated_against_first_listed_violation'] for r in self.S['orders']}
        self.orders = {'system_and_order_pairs': len(O), 'distinct_orders': len({k[1] for k in O}), 'pairs_dated_before_every_listed_violation_began': sum(v == 'before' for v in O.values()), 'pairs_as_shown_in_the_packets': len(self.S['orders'])}
        want = {'permits': {**{k: N['permits'][k] for k in ('individual', 'by_status', 'continued', 'five_years_or_more', 'continued_majors', 'continued_by_issuer_code')}, 'marked_expired': {k: E[k] for k in ('permits', 'five_years_or_more', 'majors', 'by_issuer_code')}},
                **{k: N[k] for k in ('systems', 'active_systems', 'epa_run_systems', 'epa_run_active', 'epa_run_active_no_state_listed', 'epa_run_shown_in_more_than_one_jurisdiction', 'epa_run_not_placed', 'health_based_by_status_active_systems')},
                'unaddressed_active': {k: N['unaddressed_active'][k] for k in ('systems', 'violations')}, 'federal_orders': self.orders}
        pick = lambda d: {k: pick(v) if isinstance(v, dict) else v for k, v in d.items() if not NOT_CARRIED.search(k)}
        self.O = pick(N['oversight'])
        for k, v in self.O.items():
            self.same(f'totals: national oversight, {k}, equals the key', t.get('oversight', {}).get(k), v)
        self.same('totals: no oversight figure the key does not give', sorted(t.get('oversight', {})), sorted(self.O))
        t = {k: v for k, v in t.items() if k != 'oversight'}
        for k, v in want.items():
            self.same(f"totals: national {k} equals the key", t.get(k), v)
        self.same('totals: nothing national the key does not give', sorted(t), sorted(want))

    def place(self, c):
        """What the key gives for one place, in the roll-up's words."""
        X, K = self.J[c]['expected'], self.J[c]; P, E = X['permits'], X['permits']['marked_expired']
        rest = lambda d: sum(v for k, v in d.items() if k not in ('ST6', 'EP6'))
        rep = lambda v: f'{n(v[1])} of {n(v[0])}' if v else ''
        w = {'Place': K['name'], 'As Of': C.AS_OF, 'Individual Permits, Every Status': P['individual'], 'Effective (EFF)': P['by_status'].get('EFF', 0)}
        for t, v in (('Administratively Continued (ADC)', [P['continued'], P['five_years_or_more'], P['continued_by_years_past_end_date']['over_10'], P['continued_majors'], P['continued_by_issuer_code']]),
                     ('Expired (EXP)', [E['permits'], E['five_years_or_more'], E['by_years_past_end_date']['over_10'], E['majors'], E['by_issuer_code']])):
            w.update({t: v[0], t + ', Five Whole Years Or More Past End Date': v[1], t + ', Ten Or More': v[2], t + ', At Major Facilities': v[3], t + ', State-Issued (ST6)': v[4].get('ST6', 0), t + ', EPA-Issued (EP6)': v[4].get('EP6', 0), t + ', Other Issuer Codes': rest(v[4])})
        R = K['epa_report_2025_10_01']
        w.update({'EPA Report, State-Issued, Backlogged Of Universe': rep(R['state_issued']), 'EPA Report, EPA-Issued, Backlogged Of Universe': rep(R['epa_issued']), 'State-Issued Effective, Continued Or Expired In The File': P['effective_continued_and_expired_by_issuer_code'].get('ST6', 0),
                  'State-Issued Counts Far Apart': 'yes' if K['state_issued_records_differ_from_epa_report'] else 'no'})
        d = {'Place': K['name'], 'Quarter': '2026Q3'}
        for g, t in zip(GROUPS, ('Own Program', 'Under An EPA Region, Listed Here', 'Under An EPA Region, Not Listed Here')):
            x = X[g]
            d.update({f'{t}: Systems': x['systems'], f'{t}: Active': x['active'], f'{t}: Unaddressed At Systems': x['unaddressed']['systems'], f'{t}: Addressed At Systems': x['addressed']['systems'], **{f'{t}: {s}': x['active_health_based_by_status'].get(s, 0) for s in STATUSES}})
        fo = [X[g]['federal_orders'] for g in GROUPS]; add = lambda k: sum(f[k] for f in fo)
        d.update({'Addressed, Every Formal Action Dated Before The Period Began': X['own_program']['addressed']['every_formal_action_dated_before_period_began'], 'Systems Looked Up For Federal Orders': add('systems_checked'), 'Systems With A Federal Order': add('systems_with_an_order'),
                  'System And Order Pairs': add('system_and_order_pairs'), 'Pairs Dated Before Every Listed Violation Began': add('pairs_dated_before_every_listed_violation_began'), 'Pairs Dated On Or After The First Began': add('pairs_dated_on_or_after_the_first_listed_violation_began')})
        o = {'Place': K['name'], 'As Of': C.AS_OF, "EPA's Page Of Known Data Problems Is Quoted On This Place's Permit Data": C.yn(K['epa_known_data_problems']['quotes'])}
        for k, t in (('majors', 'Major Permits In Force'), ('not_majors', 'Other Permits In Force'), ('majors_marked_expired', 'Major Permits Marked Expired')):
            v = X['visits'][k]
            o.update({t: v['permits'], t + ', Visited In The Last Year': v['visited_in_last_year'], t + ', In Two Years': v['visited_in_last_2_years'], t + ', In Five Years': v['visited_in_last_5_years'], t + ', No Visit Recorded': v['no_visit_recorded'], t + ', Only Visits Without A Usable Date': v['only_visits_without_a_usable_date']})
        for k, t in (('continued', 'Administratively Continued (ADC)'), ('marked_expired', 'Expired (EXP)')):
            v = X['after_the_end_date'][k]
            o.update({t: v['permits'], t + ', Visited Since The End Date': v['visited_since_end_date'], t + ', Formal Action Since': v['with_a_formal_action_since_end_date'], t + ', Both': v['of_those_also_visited_since'], t + ', Neither': v['with_neither']})
        v = X['formal_actions']
        o.update({'Formal Actions At The Permits In Force': v['distinct_actions'], 'Formal Actions Without A Date': v['actions_without_a_date'], 'Permits In Force With A Formal Action': v['permits_with_an_action'], 'Permits In Force With One In The Last Five Years': v['permits_with_an_action_in_last_5_years'],
                  'Federal Penalties, Each Action Once': f"{v['federal_penalties_each_action_once']:.2f}", 'State Or Local Penalties, Each Action Once': f"{v['state_local_penalties_each_action_once']:.2f}"})
        y = {'Place': K['name'], 'Quarter': '2026Q3'}
        for g, t in zip(GROUPS, ('Own Program', 'Under An EPA Region, Listed Here', 'Under An EPA Region, Not Listed Here')):
            for ty in TYPES:
                v = X['sanitary_surveys'][g][ty]
                y.update({f'{t}: {ty}, Active Systems': v['systems'], f'{t}: {ty}, Complete Survey In Three Years': v['in_three_years'], f'{t}: {ty}, In Five Years': v['in_five_years'], f'{t}: {ty}, Latest Is Older': v['latest_is_older_than_five_years'], f'{t}: {ty}, None Recorded': v['none_recorded']})
        return [{k: str(v) for k, v in x.items()} for x in (w, d, o, y)]

    def records(self):
        S, by, N = self.S, self.by, self.N
        kinds = ['luminari_place_permit_counts', 'luminari_place_drinking_water_counts', 'epa_sdwis_public_water_system', 'epa_sdwis_areas_served', 'epa_icis_npdes_individual_permit', 'epa_icis_npdes_permit_facility', 'luminari_place_visit_and_formal_action_counts', 'luminari_place_sanitary_survey_counts']
        self.same('records: the eight kinds there are', sorted(by), sorted(kinds))
        for i, st in enumerate(kinds[:2] + kinds[6:]):
            got = {r['entity_id'][-2:]: r['fields'] for r in by[st]}
            want = {c: self.place(c)[i] for c in self.order}
            bad = [f"{c}: {', '.join(k for k in w if got.get(c, {}).get(k) != w[k])[:80]}" for c, w in want.items() if got.get(c) != w]
            self.put(f"records: {st}: one for each place, every figure the key's", len(by[st]) == 57 and not bad, bad[:3])
        ids = sorted(set(N['epa_run_not_placed']) | set(N['epa_run_shown_in_more_than_one_jurisdiction']))
        for st, k, true in ((kinds[2], 'PWSID', {p: S['systems'][p] for p in ids}), (kinds[4], 'EXTERNAL_PERMIT_NMBR', S['permits']), (kinds[5], 'NPDES_ID', S['facilities'])):
            self.same(f'records: {st}: each one the key calls for, once', sorted(r['fields'][k] for r in by[st]), sorted(true))
            bad = [r['fields'][k] for r in by[st] if not set(r['fields']) <= C.ALLOWED[st] or any(true.get(r['fields'][k], {}).get(f) != v for f, v in r['fields'].items())]
            self.put(f"records: {st}: each repeats EPA's row and holds only allowed columns", not bad, bad[:3])
        self.where = collections.defaultdict(set)
        for r in S['runs']:
            self.where[r['PWSID']].add(self.J[r['jurisdiction']]['name'])
        bad = [p for r in by[kinds[3]] for p in [r['fields']['PWSID']] if r['fields'] != {'PWSID': p, 'STATE_SERVED': sorted(S['geo'][p][0]), 'TRIBAL_CODE': sorted(S['geo'][p][1]), 'Shown In The Packets Of': sorted(self.where[p])}]
        self.put('records: where each of those systems is shown', sorted(r['fields']['PWSID'] for r in by[kinds[3]]) == ids and not bad, bad[:3])
        self.same('permits outside the 57 places: their counts equal the key', {p: k for p, k in sorted(collections.Counter(x[:2] for x in S['permits']).items())}, {p: v['individual'] for p, v in sorted(N['permits_outside_the_57'].items())})

    def printed(self):
        T, Q = self.tables(self.rep['01-record.md']), [self.place(c) for c in self.order]
        num = lambda v: n(int(v)); A, X = 'Administratively Continued (ADC)', 'Expired (EXP)'
        heads = ["Discharge permits (EPA's file of 2026-12-20)", f"Drinking water: each place's own program (EPA's file for {C.QW})", 'Drinking water: systems directly under an EPA region', "Federal drinking water orders (EPA's case file of 2026-12-19)",
                 'Visits at the major permits in force', 'After the end date: visits and formal actions', 'Formal enforcement actions at the permits in force', f"Complete sanitary surveys: each place's own program (EPA's file for {C.QW})", 'Complete sanitary surveys: systems directly under an EPA region',
                 "EPA's own backlog report beside the file (the report's data are as of 2025-10-01)", 'Systems directly under an EPA region, shown in more than one place', 'Systems directly under an EPA region that could be given no place', 'Individual permits numbered outside the 57 places', 'Each packet and its seal']
        self.same('report 01: only the tables there are', sorted(T), sorted(heads))
        got = [[r[:-1] for r in T.get(h, [])] for h in heads]
        issued = lambda p, k: num(int(p[A + k]) + int(p[X + k]))
        want = [[[p['Place'], num(p['Individual Permits, Every Status']), num(p['Effective (EFF)']), num(p[A]), num(p[A + ', Five Whole Years Or More Past End Date']), num(p[X]), num(p[X + ', Five Whole Years Or More Past End Date']), issued(p, ', State-Issued (ST6)'), issued(p, ', EPA-Issued (EP6)'), issued(p, ', Other Issuer Codes')] for p, *_ in Q],
                [[w['Place']] + [num(w['Own Program: ' + k]) for k in ('Systems', 'Active', 'Unaddressed', 'Unaddressed At Systems', 'Addressed', 'Addressed At Systems', 'Archived', 'Resolved')] for _, w, *_ in Q],
                [[w['Place']] + [num(w[f'Under An EPA Region, {g}: {k}']) for g in ('Listed Here', 'Not Listed Here') for k in ('Systems', 'Active', 'Unaddressed', 'Addressed', 'Archived')] for _, w, *_ in Q if w['Under An EPA Region, Listed Here: Systems'] + w['Under An EPA Region, Not Listed Here: Systems'] != '00'],
                [[w['Place']] + [num(w[k]) for k in ('Systems Looked Up For Federal Orders', 'Systems With A Federal Order', 'System And Order Pairs', 'Pairs Dated Before Every Listed Violation Began', 'Pairs Dated On Or After The First Began')] for _, w, *_ in Q if w['Systems Looked Up For Federal Orders'] != '0'],
                [[o['Place']] + [num(o['Major Permits In Force' + k]) for k in ('', ', Visited In The Last Year', ', In Two Years', ', In Five Years', ', No Visit Recorded')] + [num(o['Major Permits Marked Expired' + k]) for k in ('', ', Visited In The Last Year')] for *_, o, _y in Q],
                [[o['Place']] + [num(o[w_ + k]) for w_ in (A, X) for k in ('', ', Visited Since The End Date', ', Formal Action Since', ', Neither')] for *_, o, _y in Q],
                [[o['Place']] + [num(o[k]) for k in ('Formal Actions At The Permits In Force', 'Formal Actions Without A Date', 'Permits In Force With A Formal Action', 'Permits In Force With One In The Last Five Years')] + [C.usd(o[k]) for k in ('Federal Penalties, Each Action Once', 'State Or Local Penalties, Each Action Once')] for *_, o, _y in Q],
                [[y['Place']] + [num(y['Own Program: CWS, ' + k]) for k in ('Active Systems', 'Complete Survey In Three Years', 'In Five Years', 'Latest Is Older', 'None Recorded')] + [n(sum(int(y[f'Own Program: {t}, {k}']) for t in TYPES[1:])) for k in ('Active Systems', 'In Five Years')] for *_, y in Q],
                [[y['Place']] + [n(sum(int(y[f'Under An EPA Region, {g}: {t}, {k}']) for t in TYPES)) for g in ('Listed Here', 'Not Listed Here') for k in ('Active Systems', 'In Five Years', 'None Recorded')] for _, w, _o, y in Q if w['Under An EPA Region, Listed Here: Systems'] + w['Under An EPA Region, Not Listed Here: Systems'] != '00'],
                [[p['Place'], p['EPA Report, State-Issued, Backlogged Of Universe'] or 'none listed', num(p['State-Issued Effective, Continued Or Expired In The File']), p['EPA Report, EPA-Issued, Backlogged Of Universe'] or 'none listed', p['State-Issued Counts Far Apart']] for p, *_ in Q],
                [[p, same_words(self.S['systems'][p]['PWS_NAME']), ', '.join(sorted(self.where[p])), ', '.join(sorted(self.S['geo'][p][0])) or '(blank)'] for p in self.N['epa_run_shown_in_more_than_one_jurisdiction']],
                [[p, same_words(self.S['systems'][p]['PWS_NAME']), str(int(p[:2]))] for p in self.N['epa_run_not_placed']],
                [[p, same_words(r['PERMIT_NAME']), same_words(', '.join(x for x in (f['FACILITY_NAME'], f['CITY'], f['STATE_CODE']) if x)), r['PERMIT_STATUS_CODE'], r['AGENCY_TYPE_CODE'] or '(blank)', C.iso(r['EXPIRATION_DATE']) or '(blank)'] for p, r in sorted(self.S['permits'].items()) for f in [self.S['facilities'][p]]],
                [[self.packs[c]['name'], self.packs[c]['bundle'], self.packs[c]['seal']] for c in self.order]]
        for h, g, w in zip(heads, got, want):
            self.put(f'table: {h}: every row is the key\'s or EPA\'s, in order', g == w, next((f'got {a} | want {b}' for a, b in zip(g, w) if a != b), f'{len(g)} rows, {len(w)} expected') if g != w else '')
        none = [self.J[c]['name'] for c, (_, w, *_) in zip(self.order, Q) if w['Under An EPA Region, Listed Here: Systems'] + w['Under An EPA Region, Not Listed Here: Systems'] == '00']
        self.put('report 01: the places with no system under an EPA region are named', f"- No system directly under an EPA region is shown for: {', '.join(none)}. [" in self.rep['01-record.md'])
        O, r1 = self.O, self.rep['01-record.md']; V, A_ = O['visits'], O['formal_actions']; m, ids = V['not_majors'], O['actions_shown_in_more_than_one_place']
        noted = [self.J[c]['name'] for c in self.order if self.J[c]['epa_known_data_problems']['quotes']]
        for what, line in (('the other permits in force', f"- Permits in force that are not at major facilities, all places together: {n(m['permits'])}, with a visit in the last two years at {n(m['visited_in_last_2_years'])}, in five years at {n(m['visited_in_last_5_years'])}, and none recorded at {n(m['no_visit_recorded'])}. ["),
                           ('the visits by who led them, and the unusable dates', f"distinct visits: {n(V['by_lead']['E'])} led by EPA and {n(V['by_lead']['S'])} led by a state. {n(V['visits_without_a_usable_date'])} have a date that is blank or earlier than 1972-10-18; the date is kept as EPA prints it, never corrected"),
                           ("the places EPA's page has a note on", f"has a note on this kind of data for {', '.join(noted)}. "),
                           ('trap X24: the national count of actions is not called the sum of the places', f"- All places together: {n(A_['distinct_actions'])} distinct actions, {n(A_['by_agency']['EPA'])} by EPA and {n(A_['by_agency']['State'])} by states; federal penalties {C.usd(A_['federal_penalties_each_action_once'])}; state or local penalties {C.usd(A_['state_local_penalties_each_action_once'])}. "
                            f"{len(ids)} actions name permits in more than one place ({', '.join(ids)}). They are on the line of each place and counted once here, so the lines above add up to more. ["),
                           ("Washington's Expired permits are said to be read here", "its Expired permits are read from EPA's file here.")):
            self.put('report 01: ' + what, line in r1)

    def findings(self):
        N, J, O = self.N, {c: v['expected'] for c, v in self.J.items()}, self.orders
        P, E, U, H = N['permits'], N['permits']['marked_expired'], N['unaddressed_active'], N['health_based_by_status_active_systems']
        has = lambda x, s: any(x[g]['active_health_based_by_status'].get(s) for g in GROUPS)
        apart = [c for c in self.order if self.J[c]['state_issued_records_differ_from_epa_report']]
        run_u = {(r['PWSID'], r['VIOLATION_ID']) for r in self.S['vios'] if r['group'] != 'own_program' and r['status'] == 'Unaddressed'}
        placed = len({r['PWSID'] for r in self.S['runs']}); out = [r for r in self.S['permits'].values() if r['PERMIT_STATUS_CODE'] == 'EXP']
        orders_in = [c for c in self.order if sum(J[c][g]['federal_orders']['system_and_order_pairs'] for g in GROUPS)]
        M, L, own = self.O['visits']['majors'], self.O['after_the_end_date'], [x['sanitary_surveys']['own_program']['CWS'] for x in J.values()]
        c5 = {k: sum(x[k] for x in own) for k in own[0]}; every = self.O['sanitary_surveys']['all_active_systems']['CWS']; run5 = {k: every[k] - c5[k] for k in ('systems', 'in_five_years')}
        side = lambda x: [x[k] for k in ('permits', 'visited_since_end_date', 'with_a_formal_action_since_end_date', 'of_those_also_visited_since', 'with_neither', 'not_visited_since_end_date', 'not_visited_and_under_one_year_past', 'not_visited_and_five_years_or_more_past')]
        self.derived = {c5['systems'] - c5['in_five_years'], *c5.values(), *run5.values(), P['marked_expired']['permits'] - L['marked_expired']['permits']}
        want = {   # places counted, numbers in the title, numbers in the statement, words the title must hold
            'N01': (sum(x['permits']['continued'] > 0 for x in J.values()), [P['continued']], [P['continued'], P['five_years_or_more'], P['continued_by_issuer_code']['EP6']], 'marked Administratively Continued'),
            'N02': (sum(x['permits']['marked_expired']['permits'] > 0 for x in J.values()), [E['permits']], [E['permits'], E['five_years_or_more'], len(out), E['permits'], 57], 'marked Expired'),
            'N03': (sum(has(x, 'Unaddressed') for x in J.values()), [U['violations'], U['systems']], [U['violations'], U['systems'], len(run_u), len({k[0] for k in run_u})], 'marked Unaddressed'),
            'N04': (sum(has(x, 'Archived') for x in J.values()), [H['Archived']], [H['Archived'], H['Resolved'], H['Addressed'], H['Unaddressed']], 'marked Archived'),
            'N05': (len({r['jurisdiction'] for r in self.S['runs']}), [N['epa_run_active'], N['epa_run_active_no_state_listed']], [N['epa_run_systems'], N['epa_run_active'], N['epa_run_active_no_state_listed'], placed, len(N['epa_run_shown_in_more_than_one_jurisdiction']), len(N['epa_run_not_placed'])], 'directly under an EPA region'),
            'N06': (len(orders_in), [len(orders_in)], [O['distinct_orders'], O['system_and_order_pairs'], O['pairs_dated_before_every_listed_violation_began'], O['system_and_order_pairs'] - O['pairs_dated_before_every_listed_violation_began']], 'Federal orders'),
            'N07': (len(apart), [len(apart)], [2025, len(apart), 10, 10], "EPA's own report"),
            'N08': (sum(x['visits']['majors']['permits'] > 0 for x in J.values()), [M['visited_in_last_year'], M['permits']], [M['visited_in_last_year'], M['permits'], M['visited_in_last_2_years'], M['visited_in_last_5_years'], M['no_visit_recorded']], 'records a visit in the last year at'),
            'N09': (sum(x['permits']['continued'] + x['permits']['marked_expired']['permits'] > 0 for x in J.values()), [L['continued']['permits'], L['marked_expired']['permits']], side(L['continued']) + side(L['marked_expired']), 'after the end date of the'),
            'N10': (sum(x['systems'] > 0 for x in own), [c5['systems'] - c5['in_five_years'], c5['systems']], [c5['in_five_years'], c5['systems'], c5['in_three_years'], c5['systems'] - c5['in_five_years'], c5['latest_is_older_than_five_years'], c5['none_recorded'], run5['systems'], run5['in_five_years']], 'records no complete sanitary survey in the last five years at')}
        FK = {f['key_item']: f for f in self.F}
        self.same('findings: the ten there are, once each', sorted(f['key_item'] for f in self.F), sorted(want))
        rid = {r['record_id']: r for r in self.R}
        for k, (places, title, say, words) in want.items():
            f = FK.get(k)
            if not f: continue
            sec = self.rep['02-findings.md'].split(f"\n## {f['title']}\n", 1)[-1].split('\n## ', 1)[0]
            self.put(f'{k}: the count is the number of places, each with its own record', f['count'] == places == len({rid[r]['entity_id'] for r in f['record_ids'] if r in rid}) and set(f['record_ids']) <= set(rid), f"{f['count']}, expected {places}")
            self.put(f"{k}: the title says it in the key's words and numbers", C.numbers(f['title']) == [float(x) for x in title] and words in f['title'], f['title'])
            self.put(f"{k}: every number in its statement is the key's, in order", C.numbers(f['statement'].replace(C.QW, ' ')) == [float(x) for x in say], f"got {C.numbers(f['statement'].replace(C.QW, ' '))} want {say}")
            self.put(f'{k}: public, found, and its statement is on its page', f['visibility'] == 'public' and f['status'] == 'found' and f['statement'] in sec)
        section = lambda k: self.rep['02-findings.md'].split(f"\n## {FK[k]['title']}\n", 1)[-1].split('\n## ', 1)[0].lower() if k in FK else ''
        blank = "a blank in epa's file does not show that nobody went"
        for k, says in (('N08', [blank, 'whether it was a comprehensive inspection is not tested']), ('N09', [blank, 'it does not show that the renewal moved, or that the action was about the end date']), ('N10', [blank, 'no system is said to be past its own limit', 'it has primacy in wyoming and the district of columbia'])):
            self.put(f'{k}: says what the key requires beside the counts', all(x in section(k) for x in says), [x for x in says if x not in section(k)][:1])
        self.put('N07: the places whose counts are far apart are named', f"- The places are: {', '.join(self.J[c]['name'] for c in apart)}. [" in self.rep['02-findings.md'])
        q = [x['quote_text'] for x in self.Q]
        self.put("quote: EPA's sentence on Wyoming and the District is the only quotation, and is printed", q == [PRIMACY] and f'"{PRIMACY}"' in self.rep['01-record.md'] and PRIMACY in self.S['faq'])
        packet = [l.split(' [F:')[0][2:] for l in self.rep['04-findings-packet.md'].split('## Each finding and its records')[1].split('\n') if l.startswith('- ')]
        self.same('report 04: each finding with its places and records', packet, [f"{f['title']}: {f['count']} places; {len(set(f['record_ids']))} records." for f in sorted(self.F, key=lambda f: f['key_item'])])
        glance = [r[:2] for r in self.tables(self.rep['02-findings.md']).get('The findings at a glance', [])]
        self.same('report 02: the glance table', glance, [[f['title'], f"{f['count']} places"] for f in sorted(self.F, key=lambda f: f['key_item'])])

    def prose(self):
        N = self.N
        self.known = {float(x) for x in C.ints({**N, 'oversight': self.O}) | self.derived | {int(x) for x in self.O['actions_shown_in_more_than_one_place']} | {len(self.O['actions_shown_in_more_than_one_place']), self.J['WA']['expected']['permits']['marked_expired']['permits']} | C.ints(self.orders) | {len(N['epa_run_not_placed']), len(N['epa_run_shown_in_more_than_one_jurisdiction']), len(self.S['permits']), 57, 50, 10, 14, 180, 122, 40, 2025, 2026} | {f['count'] for f in self.F}
                      | {self.orders['system_and_order_pairs'] - self.orders['pairs_dated_before_every_listed_violation_began'], len({r['PWSID'] for r in self.S['runs']})} | {int(x) for f in self.F if f['key_item'] == 'N03' for x in C.numbers(f['statement'])}}
        texts = dict(self.rep); texts['01-record.md'] = texts['01-record.md'].split('\n## Sources')[0]
        self.scan('reports', '\n'.join(texts.values()).split('\n'))
        bad = [l[:80] for t in self.rep.values() for l in t.split('\n') if l.strip() and not l.startswith('#') and not re.fullmatch(r'[|\s-]+', l) and not (l.startswith('_') and '[' not in l) and not re.search(r'\[[QRLFDG]:', l)]
        self.put('reports: every line carries a citation', not bad, bad[:2])
        pct = re.search(r'\d%', ' '.join(self.rep.values()) + json.dumps(self.man['cover']))
        self.put('trap U05: no percentage is given anywhere', not pct, pct)
        self.put('trap X05: the order is alphabetical and says so', self.man['order'] == 'alphabetical by place name')
        self.put('gaps: each is printed in the synopsis and in report 03', len(self.G) == 11 and all(g['required_item'] in self.rep[x] for g in self.G for x in ('00-synopsis.md', '03-gaps-and-conflicts.md')))


def build_truth(src, kd, pin):
    S = truth(src, kd)
    pins = dict(reversed(l.split()) for l in open(os.path.join(kd, 'pinned_documents_sha256.txt')))
    p = os.path.join(pin, 'us', 'sdwa-faqs.html')
    if C.sha_file(p) != pins['us/sdwa-faqs.html']:
        raise SystemExit('pinned document changed: us/sdwa-faqs.html')
    S['faq'] = C.visible(re.sub(r'(?s)<script.*?</script>', ' ', open(p, encoding='utf-8', errors='replace').read()))
    return S


if __name__ == '__main__':
    a = sys.argv[1:]
    opt = lambda o: a[a.index(o) + 1] if o in a else None
    rows = RollUp(build_truth(*a[:3]), *a[3:6], opt('--page'), opt('--replay')).run()
    bad = [r for r in rows if not r['pass']]
    if opt('--json'):
        json.dump({'key': C.KEYFILE, 'items': len(rows), 'passed': len(rows) - len(bad), 'rows': rows}, open(opt('--json'), 'w'), indent=1)
    for r in bad:
        print('FAIL', r['item'], '|', r['detail'])
    print(f'{len(rows) - len(bad)} of {len(rows)} items pass')
    sys.exit(bool(bad))
