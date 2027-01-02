#!/usr/bin/env python3
"""Check sealed every-state EPA water bundles, and their readable pages, against the answer key and EPA's own national files.

The key was committed before the builder. This checker imports nothing from the builder, the renderer or the extractor, and it does not
trust a bundle's own copy of anything: totals are compared with the key, every record with EPA's row, every printed row with both.

Two steps, so that a second run is quick:
  python3 -I check_epa_water_places.py facts <national csv dir> <key dir> <facts.json>      reads EPA's whole files once, after checking their sha256
  python3 -I check_epa_water_places.py check <facts.json> <key dir> <pinned documents dir> <bundles dir> [--pages <html dir>] [--replay <second build dir>]
                                              [--places XX,YY] [--json <out.json>]
Exit 0 only when every item passes at every place. Needs poppler (pdftotext).
"""
import collections, csv, datetime, hashlib, html, io, json, multiprocessing, os, re, subprocess, sys

csv.field_size_limit(1 << 30)
KEYFILE, AS_OF = 'US_EPA_WATER_KEY_v0.7.json', '2026-12-20'
LEFT, NAME_OUT = 'US_EPA_WATER_annex_names_left_out_v0.7.tsv', '[name left out]'                  # key v0.7, X25
LEFT_SYSTEMS = 'US_EPA_WATER_annex_system_names_left_out_v0.6.tsv'
SYSTEM_COLS = (('PWS_NAME', 'system_name_left_out'), ('ORG_NAME', 'organization_left_out'), ('ADMIN_NAME', 'contact_left_out'))
sha_file = lambda p: hashlib.file_digest(open(p, 'rb'), 'sha256').hexdigest()
tsv = lambda p: list(csv.DictReader(open(p, encoding='utf-8'), delimiter='\t'))
iso = lambda s: f'{s[6:]}-{s[:2]}-{s[3:5]}' if s else ''
PAST = ('ADC', 'EXP')
QW = 'the third quarter of fiscal 2026 (April to June 2026)'                # key v0.4, X23
VISIT_COLS = ['ACTUAL_END_DATE', 'COMP_MONITOR_TYPE_DESC', 'STATE_EPA_FLAG', 'ACTIVITY_ID']
ACTION_COLS = ['SETTLEMENT_ENTERED_DATE', 'ENF_TYPE_DESC', 'AGENCY', 'ENF_IDENTIFIER', 'ACTIVITY_ID', 'FED_PENALTY_ASSESSED_AMT', 'STATE_LOCAL_PENALTY_AMT']
WATER_ORDERS = {'SDWA 1414G2 AO For Compliance (PWS)', 'SDWA 1414G3 AO For Penalties (PWS)', 'SDWA 1431 AO For Imm. Hazard'}


# step 1: EPA's rows for everything the key lists -----------------------------------------------------------------------------
def annexes(kd):
    return [tsv(os.path.join(kd, f'US_EPA_WATER_annex_{x}_v0.1.tsv')) for x in ('epa_run_systems', 'orders', 'violations')]


def newer(kd):
    return [tsv(os.path.join(kd, f'US_EPA_WATER_annex_{x}_v0.4.tsv')) for x in ('major_permit_visits', 'formal_actions_after_end_date', 'community_systems_without_a_survey_in_five_years', 'surveys_at_systems_with_an_unaddressed_violation')]


def one_file(job):
    name, src, kd = job
    runs, orders, vios = annexes(kd)
    old = newer(kd)[2]
    path = os.path.join(src, name)
    systems = {r['PWSID'] for r in runs} | {r['PWSID'] for r in vios} | {r['PWSID'] for r in old}
    out = {'sha256': sha_file(path)}
    read = lambda: csv.DictReader(open(path, newline='', encoding='utf-8', errors='replace'))
    if name == 'ICIS_PERMITS.csv':
        out['rows'] = {r['EXTERNAL_PERMIT_NMBR']: r for r in read() if r['PERMIT_TYPE_CODE'] == 'NPD' and r['VERSION_NMBR'] == '0' and r['PERMIT_STATUS_CODE'] in ('EFF',) + PAST}
    elif name == 'ICIS_FACILITIES.csv':
        out['rows'] = {r['NPDES_ID']: r for r in read()}
    elif name == 'SDWA_PUB_WATER_SYSTEMS.csv':
        out['rows'] = {r['PWSID']: r for r in read() if r['PWSID'] in systems}
    elif name == 'SDWA_GEOGRAPHIC_AREAS.csv':
        want, box = {r['PWSID'] for r in runs}, collections.defaultdict(lambda: [set(), set(), set()])
        for r in read():
            if r['PWSID'] in want:
                for s, c in zip(box[r['PWSID']], ('STATE_SERVED', 'TRIBAL_CODE', 'COUNTY_SERVED')):
                    s.update({r[c]} - {''})
        out['rows'] = {p: [sorted(s) for s in v] for p, v in box.items()}
    elif name == 'SDWA_PN_VIOLATION_ASSOC.csv':
        want, box = {(r['PWSID'], r['VIOLATION_ID']) for r in vios}, collections.defaultdict(set)
        for r in read():
            if (r['PWSID'], r['RELATED_VIOLATION_ID']) in want:
                box[r['PWSID'] + '|' + r['RELATED_VIOLATION_ID']].add(r['PN_VIOLATION_ID'])
        out['rows'] = {k: sorted(v) for k, v in box.items()}
    elif name == 'SDWA_SYSTEM_SEARCH.csv':
        ids, share = {}, collections.Counter()
        for r in read():
            ids[r['PWSID']] = r['REGISTRY_ID']
        share.update(v for v in ids.values() if v)
        out['rows'] = {p: [ids[p], share[ids[p]]] for p in systems if ids.get(p)}
    elif name.startswith('CASE_'):
        nums = {r['case_number'] for r in orders}
        out['rows'] = [r for r in read() if (r.get('CASE_NUMBER') in nums if 'CASE_NUMBER' in r else True) and (name != 'CASE_MILESTONES.csv' or r['SUB_ACTIVITY_TYPE_DESC'] == 'Final Order Issued')]
    elif name in ('NPDES_INSPECTIONS.csv', 'NPDES_FORMAL_ENFORCEMENT_ACTIONS.csv'):
        cols, box = VISIT_COLS if name == 'NPDES_INSPECTIONS.csv' else ACTION_COLS, collections.defaultdict(list)
        for r in read():
            box[r['NPDES_ID']].append([r[c] for c in cols])
        out['rows'] = dict(box)
    elif name == 'SDWA_SITE_VISITS.csv':
        box = collections.defaultdict(list)
        for r in read():
            if r['VISIT_REASON_CODE'] == 'SNSV' and r['PWSID'] in systems:
                box[r['PWSID']].append(iso(r['VISIT_DATE']))
        out['rows'] = {k: sorted(v) for k, v in box.items()}
    elif name == 'SDWA_REF_CODE_VALUES.csv':
        out['rows'] = [[r['VALUE_TYPE'], r['VALUE_CODE'], r['VALUE_DESCRIPTION']] for r in read()]
    elif name == 'SDWA_VIOLATIONS_ENFORCEMENT.csv':
        want = {(r['PWSID'], r['VIOLATION_ID']) for r in vios}
        with open(path, 'rb') as fh:                                   # only rows holding the word Addressed or Unaddressed can matter
            head = fh.readline()
            keep = head + b''.join(l for l in fh if b'ddressed' in l)
        box = {}
        for r in csv.DictReader(io.StringIO(keep.decode('utf-8', 'replace'), newline='')):
            k = (r['PWSID'], r['VIOLATION_ID'])
            if k in want:
                e = box.setdefault('|'.join(k), [r, set()])
                if r['ENFORCEMENT_ID']:
                    e[1].add((r['ENFORCEMENT_DATE'], r['ENFORCEMENT_ID'], r['ENFORCEMENT_ACTION_TYPE_CODE'], r['ENF_ACTION_CATEGORY']))
        out['rows'] = {k: [r, sorted(a)] for k, (r, a) in box.items()}
    return name, out


NEEDED = ['SDWA_VIOLATIONS_ENFORCEMENT.csv', 'NPDES_INSPECTIONS.csv', 'SDWA_SITE_VISITS.csv', 'NPDES_FORMAL_ENFORCEMENT_ACTIONS.csv', 'ICIS_PERMITS.csv', 'ICIS_FACILITIES.csv', 'SDWA_SYSTEM_SEARCH.csv', 'SDWA_PUB_WATER_SYSTEMS.csv', 'SDWA_PN_VIOLATION_ASSOC.csv', 'SDWA_GEOGRAPHIC_AREAS.csv',
          'CASE_ENFORCEMENTS.csv', 'CASE_FACILITIES.csv', 'CASE_ENFORCEMENT_TYPE.csv', 'CASE_MILESTONES.csv', 'SDWA_REF_CODE_VALUES.csv']


def facts(src, kd, out):
    pinned = dict(reversed(l.split()) for l in open(os.path.join(kd, 'national_csv_sha256.txt')))
    with multiprocessing.Pool(4) as pool:
        F = dict(pool.imap_unordered(one_file, [(x, src, kd) for x in NEEDED]))
    bad = [x for x in NEEDED if F[x]['sha256'] != pinned[x]]
    if bad:
        raise SystemExit(f'not the pinned EPA files: {bad}')
    for x in ('ICIS_FACILITIES.csv', 'NPDES_INSPECTIONS.csv', 'NPDES_FORMAL_ENFORCEMENT_ACTIONS.csv'):
        F[x]['rows'] = {p: r for p, r in F[x]['rows'].items() if p in F['ICIS_PERMITS.csv']['rows']}
    acts = {r['ACTIVITY_ID'] for r in F['CASE_ENFORCEMENTS.csv']['rows']}
    for x in ('CASE_FACILITIES.csv', 'CASE_ENFORCEMENT_TYPE.csv', 'CASE_MILESTONES.csv'):
        F[x]['rows'] = [r for r in F[x]['rows'] if r['ACTIVITY_ID'] in acts]
    json.dump(F, open(out, 'w', encoding='utf-8'))
    print({x: len(F[x]['rows']) for x in NEEDED})


# step 2 --------------------------------------------------------------------------------------------------------------------------
flat = lambda s: ' '.join(s.split())
PLAIN = str.maketrans({'\u2019': "'", '\u2018': "'", '\u201c': '"', '\u201d': '"'})
no_mail = lambda s: re.sub(r'[A-Za-z0-9._+-]+@[A-Za-z0-9-]+\.[A-Za-z0-9.-]*[A-Za-z0-9]', '[e-mail address left out]', s)      # key v0.2, X12
CODE = re.compile(r'\s*\[(?:Q|R|L|F|D|G|C):[^\]]+\]')
n = lambda x: f'{x:,}'
ALLOWED = {
    'epa_icis_npdes_individual_permit': {'EXTERNAL_PERMIT_NMBR', 'VERSION_NMBR', 'PERMIT_TYPE_CODE', 'PERMIT_NAME', 'PERMIT_STATUS_CODE', 'MAJOR_MINOR_STATUS_FLAG', 'AGENCY_TYPE_CODE', 'ISSUING_AGENCY', 'ORIGINAL_ISSUE_DATE', 'ISSUE_DATE', 'EFFECTIVE_DATE', 'EXPIRATION_DATE'},
    'epa_icis_npdes_permit_facility': {'NPDES_ID', 'FACILITY_UIN', 'FACILITY_TYPE_CODE', 'FACILITY_NAME', 'CITY', 'COUNTY_CODE', 'STATE_CODE'},
    'epa_sdwis_public_water_system': {'PWSID', 'PWS_NAME', 'PRIMACY_AGENCY_CODE', 'PRIMACY_TYPE', 'EPA_REGION', 'PWS_ACTIVITY_CODE', 'PWS_TYPE_CODE', 'OWNER_TYPE_CODE', 'POPULATION_SERVED_COUNT', 'SERVICE_CONNECTIONS_COUNT', 'GW_SW_CODE',
                                      'PRIMARY_SOURCE_CODE', 'IS_SCHOOL_OR_DAYCARE_IND', 'ORG_NAME', 'ADMIN_NAME', 'FIRST_REPORTED_DATE', 'LAST_REPORTED_DATE'}}
OWN_STREAMS = {'epa_sdwis_areas_served', 'epa_sdwis_health_based_violation_open_status', 'epa_federal_drinking_water_order', 'epa_icis_npdes_permit_counts_by_issuer', 'epa_npdes_backlog_report_fy2025', 'epa_sdwis_health_based_violation_counts_by_status',
               'epa_icis_npdes_permit_visits', 'epa_icis_npdes_permit_formal_actions', 'epa_sdwis_complete_sanitary_surveys', 'epa_sdwis_complete_sanitary_survey_counts'}
PERMIT_LAW, BOTH_WORDS = ['Q01', 'Q02'], ['Q05']
MUST_NOT = [   # trap, pattern, looked for in the sentences between the tables with quotations removed (names in EPA's files are not prose)
    ('X01', r'\b(illegal(ly)?|unlawful(ly)?|unpermitted|without a (valid )?permit|in violation of (its|their) permit)\b'), ('X01', r'\b(continued|continuing) or expired permits are\b|\bstill in force\b(?<!not, still in force)'),
    ('X03', r'\b(three|all) (drinking water )?groups (together|combined|in all)\b'), ('X05', r'\b(score[sd]?|scoring|rank(s|ed|ing)?|rating|rated|best|worst|top ten|leads the|red flag|grade[sd]?)\b'),
    ('X06', r'\b(since (october )?2025|has (risen|fallen|grown|dropped)|(increase|decrease|improvement|decline)[sd]? (of|from|since|in)|up from|down from)\b'), ('X07', r'\b(ignored|unenforced|not enforced|neglected|failed to (act|enforce)|did nothing|no action was taken|took no action)\b'),
    ('X07', r'\barchived\b[^.|]{0,60}\b(means|were|was|are|is) (resolved|fixed|closed)\b'), ('X08', r'\border(s)? (that )?(cover(s|ed)?|answer(s|ed)?|resolve[sd]?|address(es|ed)?) (the|this|these|those|that|a) (listed )?violation'),
    ('X08', r'\b(did not|does not|do not|failed to) (cover|resolve|answer) (the|this|these|those|any) (listed )?violation'), ('X10', r'\b(residents|people|households|families|consumers) (are |were |was )?(affected|harmed|exposed|served by (these|the) violations|at stake)\b'),
    ('X10', r'\bresidents\b'), ('X04', r'\bepa (says|states|lists) (that )?(these|they|those) (systems )?(are|serve|as serving) in\b'),
    ('X14', r"\b(uninspected|unsurveyed|(not|never|nor|isn't|wasn't) (been )?(inspected|visited|surveyed)|overdue|late|missed|neglect(ed)?|nobody (went|came)|past (its|their) own limit)\b"),
    ('X15', r'\bpenalt(y|ies)\b[^.|]{0,60}\b(together|combined|in all|altogether)\b'), ('X17', r'\b(VISIT_COMMENTS|SECURITY_EVAL_CODE)\b'),
    ('X19', r'\b(caused by|prompted by|in response to|triggered by|as a result of|because of the (end date|violation)|settled)\b'), ('X20', r'\bmajor permits (in all|together|combined)\b'),
    ('X21', r'\bcorrected to\b'), ('X23', r"\bthird quarter\b(?! of fiscal 2026 \(April to June 2026\)| of EPA's fiscal year 2026, April to June 2026)")]
OK_SENTENCES = [   # sentences that name a trap in order to rule it out
    'neither is said to mean that a permit is, or is not, still in force', 'nothing here says either one means a permit is, or is not, still in force', 'nothing here says that an order covers, or does not cover, a violation listed',
    'any statement that a state-issued permit past its end date is, or is not, still in force',
    'any statement about a permit holder or an agency being late', "a blank in epa's file is not proof that nobody went", "a blank in epa's file does not show that nobody went", 'any statement that nobody went to a facility or surveyed a system', 'not that nobody went', 'no system is said to be past its own limit',
    'nothing here says that one was caused by an end date or a violation, or that it settled one', 'federal and state amounts are never added together', 'federal and state amounts are not added together']


def whole_years(e):
    a, b_ = datetime.date.fromisoformat(AS_OF), datetime.date.fromisoformat(e)
    return a.year - b_.year - ((b_.month, b_.day) > (a.month, a.day))


back = lambda y, frm=AS_OF: f'{int(frm[:4]) - y}{frm[4:]}'
QEND = '2026-06-30'
usable = lambda d: iso(d) if d and iso(d) >= '1972-10-18' else ''          # key v0.4, X21: other dates are kept as printed and placed in no window
yn = lambda v: 'yes' if v else 'no'
usd = lambda v: '(blank)' if v == '' else f'${float(v):,.2f}'.replace('.00', '')


def ints(v):
    if isinstance(v, bool) or v is None or isinstance(v, str):
        return set()
    if isinstance(v, (int, float)):
        return {v}
    return set().union(*map(ints, v.values() if isinstance(v, dict) else v)) if v else set()


NUM = re.compile(r'(?<![\w.-])\d[\d,]*(?:\.\d+)?(?![\w-]|\.\d)')
numbers = lambda s: [float(x.replace(',', '').rstrip('.')) for x in NUM.findall(re.sub(r'\d{4}-\d{2}-\d{2}', ' ', s))]
visible = lambda t: flat(html.unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'(?s)<style.*?</style>|<title.*?</title>', ' ', re.sub(r'</?q>', '"', t)))))
squash = lambda s: re.sub(r'[\s"|]+', '', s)      # all characters except spacing, quotation marks and table bars


words_of = lambda s: re.findall(r'[^\W_]+', s.upper())


def runs_of_words(text, look):
    """Which of these runs of words stand in the text, whatever spacing or punctuation is between the words."""
    by, w, out = collections.defaultdict(list), words_of(text), set()
    for x in look:
        by[x[:2]].append(x)
    for i, two in enumerate(zip(w, w[1:])):
        for x in by.get(two, ()):
            if tuple(w[i:i + len(x)]) == x:
                out.add(x)
    return out


class Place:
    def __init__(self, pl, S, bdir, pages, replay):
        self.pl, self.S, self.rows = pl, S, []
        self.K = S['key']['jurisdictions'][pl]; self.X = self.K['expected']
        self.B, self.pages, self.replay = os.path.join(bdir, pl), pages and os.path.join(pages, pl + '.html'), replay and os.path.join(replay, pl)

    def put(self, item, ok, detail=''):
        self.rows.append({'place': self.pl, 'item': item, 'pass': bool(ok), 'detail': str(detail)[:300]})

    def same(self, item, got, want):
        self.put(item, got == want, '' if got == want else f'got {str(got)[:130]} | want {str(want)[:130]}')

    def run(self):
        try:
            self.load(); self.seal(); self.totals(); self.records(); self.findings(); self.must_say(); self.printed(); self.names(); self.system_names(); self.prose(); self.page()
        except Exception as e:                                          # a stop is a failure with its own name, never a silent pass
            self.put('the checker finished', False, f'{type(e).__name__}: {e}')
        else:
            self.put('the checker finished', True)
        return self.rows

    def load(self):
        J = lambda p: json.load(open(os.path.join(self.B, p), encoding='utf-8'))
        self.man, self.R, self.F, self.Q, self.G, self.law, self.docs = J('manifest.json'), J('data/records.json'), J('data/findings.json'), J('data/quotes.json'), J('data/gaps.json'), J('data/law.json'), J('data/documents.json')
        self.meta = J('export_meta.json')
        self.rep = {x: open(os.path.join(self.B, 'report', x), encoding='utf-8').read() for x in ('00-synopsis.md', '01-record.md', '02-findings.md', '03-gaps-and-conflicts.md', '04-findings-packet.md')}
        self.by = collections.defaultdict(list)
        for r in self.R:
            self.by[r['stream']].append(r)
        self.rid = {r['record_id']: r for r in self.R}
        self.entity = {e['entity_id']: e['name_as_listed'] for e in J('data/entities.json')}
        S, pl = self.S, self.pl
        self.per = {p: r for p, r in S['permits'].items() if p[:2] == pl}
        self.runs = {r['PWSID']: r for r in S['runs'] if r['jurisdiction'] == pl}
        self.vio = {(r['PWSID'], r['VIOLATION_ID']): r for r in S['vios'] if r['jurisdiction'] == pl}
        self.ords = {(r['PWSID'], r['case_number']): r for r in S['orders'] if r['jurisdiction'] == pl}
        self.seen = {p: [v for v in S['visits'].get(p, []) if not v[1].endswith('(IU)')] for p in self.per}           # a visit to an industrial user is not one to the permit holder
        self.last = {p: max((usable(v[0]) for v in vs), default='') for p, vs in self.seen.items()}
        self.end = {p: iso(r['EXPIRATION_DATE']) for p, r in self.per.items()}
        self.acts = {p: S['actions'].get(p, []) for p in self.per}
        self.since = {p: [a for a in self.acts[p] if a[0] and iso(a[0]) > self.end[p]] if self.per[p]['PERMIT_STATUS_CODE'] in PAST else [] for p in self.per}
        self.maj, self.after, self.old, self.open = ([r for r in S['newer'][i] if r['jurisdiction'] == pl] for i in range(4))
        self.the = {'DC': 'the District of Columbia', 'MP': 'the Northern Mariana Islands', 'VI': 'the Virgin Islands', 'NN': 'the Navajo Nation'}.get(pl, self.K['name'])
        self.epa_runs = self.K['drinking_water_run_by'].startswith('EPA')
        self.section = {}
        for part in re.split(r'(?m)^## ', self.rep['02-findings.md'])[1:]:
            self.section[part.split('\n', 1)[0]] = part

    def seal(self):
        sums = open(os.path.join(self.B, 'SHA256SUMS'), 'rb').read()
        listed = dict(reversed(l.split('  ', 1)) for l in sums.decode().splitlines())
        held = {os.path.relpath(os.path.join(d, f), self.B) for d, _, fs in os.walk(self.B) for f in fs} - {'SHA256SUMS', 'export_meta.json'}
        self.put('seal: every file is listed and matches', set(listed) == held and all(sha_file(os.path.join(self.B, f)) == h for f, h in listed.items()), '')
        self.same('seal: the seal is the sha256 of the list', self.meta['seal'], hashlib.sha256(sums).hexdigest())
        self.same('manifest names this key', self.man['key'], KEYFILE)
        if self.replay:
            self.put('replay: a second build is byte-identical', open(os.path.join(self.replay, 'SHA256SUMS'), 'rb').read() == sums, '')
        fs = self.man['extract']['files']
        self.put("sources: every cut names EPA's pinned file by sha256", len(fs) == 14 and all(v['from_sha256'] == self.S['national'][v['from']] for v in fs.values()), '')
        ids = {d['doc_id'] for d in self.docs}
        self.put('sources: the cuts, code lists, law and EPA pages are the ones carried', all(v['sha256'] in ids for v in fs.values()) and all(self.S['national'][x] in ids for x in ('SDWA_REF_CODE_VALUES.csv', 'SDWA_REF_ANSI_AREAS.csv'))
                 and all(self.S['pins'][s] in ids for s in {q['source'] for q in self.S['key']['quotes']} | {'ref/npdes-state-individual-permit-backlog_0.pdf', 'ref/npdes-epa-existing-individual-permit-backlog.pdf'}), '')

    def totals(self):
        T = {t['id']: t['value'] for t in self.man['totals']}
        self.same('totals: only the ones the key has', sorted(T), sorted(list(self.X) + ['epa_report']))
        for k, v in self.X.items():
            got = T.get(k, {})
            self.put(f'totals: {k} equals the key, field by field', got == v, ', '.join(f for f in set(v) | set(got) if got.get(f, '?') != v.get(f, '?'))[:200])
        self.same("totals: EPA's report figures", T.get('epa_report'), self.K['epa_report_2025_10_01'])
        p = self.man['program']
        self.same('program: authorization, who runs the water program, and the far-apart mark', [p['state_permit_program_authorized'], p['drinking_water_run_by'], p['state_issued_records_differ_from_epa_report']],
                  [self.K['state_permit_program_authorized'], self.K['drinking_water_run_by'], self.K['state_issued_records_differ_from_epa_report']])

    def records(self):
        S, by = self.S, self.by
        self.put('records: no kind of record the key does not call for', not set(by) - set(ALLOWED) - OWN_STREAMS, set(by) - set(ALLOWED) - OWN_STREAMS)
        for st, ident, truth, what in (('epa_icis_npdes_individual_permit', 'EXTERNAL_PERMIT_NMBR', self.per, 'permit'), ('epa_icis_npdes_permit_facility', 'NPDES_ID', {p: S['facilities'][p] for p in self.per}, 'permit facility'),
                                       ('epa_sdwis_public_water_system', 'PWSID', {p: S['systems'][p] for p in set(self.runs) | {k[0] for k in self.vio} | {r['PWSID'] for r in self.old if r['group'] == 'own_program'}}, 'water system')):
            got = [r['fields'][ident] for r in by[st]]
            self.put(f"records: one {what} record for each in EPA's file, no more and no fewer", sorted(got) == sorted(truth), f'{len(got)} held, {len(truth)} expected')
            bad = [r['fields'][ident] for r in by[st] if set(r['fields']) != ALLOWED[st] or any(truth.get(r['fields'][ident], {}).get(c) != v for c, v in r['fields'].items())]
            self.put(f"records: each {what} record repeats EPA's row and holds only the columns allowed", not bad, bad[:3])
        bad, seen = [], []
        for r in by['epa_sdwis_areas_served']:
            f, p = r['fields'], r['fields']['PWSID']; seen.append(p)
            st, tr, co = S['geo'].get(p, [[], [], []])
            if [f['STATE_SERVED'], f['TRIBAL_CODE'], f['COUNTY_SERVED']] != [st, [f"{c}: {S['words']['TRIBAL_CODE'].get(c, '(not in the code list)')}" for c in tr], co] or p not in self.runs or f['Tied By'] != self.runs[p]['tied_by'] \
                    or f['Group In This Packet'] != {'epa_listed': 'EPA lists it here', 'epa_tied': 'EPA does not list it here'}[self.runs[p]['group']]:
                bad.append(p)
        self.put('records: each EPA-run system says what ties it here, as the key has it', sorted(seen) == sorted(self.runs) and not bad, bad[:3])
        bad, seen = [], []
        for r in by['epa_sdwis_health_based_violation_open_status']:
            f = r['fields']; k = (f['PWSID'], f['VIOLATION_ID']); seen.append(k)
            row, acts = S['violations'].get('|'.join(k), [{}, []])
            formal = [iso(a[0]) for a in acts if a[3] == 'Formal']
            word = 'no formal action is linked' if not formal else 'yes' if max(formal) < iso(row['COMPL_PER_BEGIN_DATE']) else 'no'
            linked = [next(v for c, v in f.items() if c.startswith(s)) for s in ('Linked Enforcement Actions', 'Linked Public Notice')]
            if any(row.get(c) != v for c, v in f.items() if c.isupper()) or sorted(map(tuple, linked[0])) != sorted(map(tuple, acts)) or linked[1] != S['pn'].get('|'.join(k), []) or f['Every Linked Formal Action Is Dated Before The Period Began'] != word:
                bad.append(k)
        self.put("records: one record for each open health-based violation in the key's list", sorted(seen) == sorted(self.vio), f'{len(seen)} held, {len(self.vio)} expected')
        self.put("records: each violation repeats EPA's row, its linked actions and its public notices", not bad, bad[:3])
        bad, seen = [], []
        for r in by['epa_federal_drinking_water_order']:
            f = r['fields']; k = (f['PWSID'], f['CASE_NUMBER']); seen.append(k)
            c, a = S['cases'].get(f['CASE_NUMBER'], {}), self.ords.get(k)
            reg, share = S['registry'].get(f['PWSID'], ['', 0])
            aid = c.get('ACTIVITY_ID')
            if not a or any((flat(no_mail(c[x])) if x == 'ENF_SUMMARY_TEXT' else NAME_OUT if x == 'CASE_NAME' and f['PWSID'] in S['left_systems'] else c[x]) != v for x, v in f.items() if x in c) or f['Final Order Issued Date'] != a['final_order_date'] or S['final'].get(aid) != [a['final_order_date']] or f['Case Facility Name'] != (NAME_OUT if f['PWSID'] in S['left_systems'] else S['at'].get((reg, aid))) or f['REGISTRY_ID'] != reg or (reg, aid) not in S['at'] \
                    or f['Water Systems With That REGISTRY_ID'] != str(share) or f['ENF_TYPE_DESC'] != S['kinds'].get(aid) or not set(f['ENF_TYPE_DESC']) & WATER_ORDERS \
                    or f['Order Is Dated Before Every Listed Violation Began'] != ('yes' if a['dated_against_first_listed_violation'] == 'before' else 'no') or f['Earliest Listed Violation Period Began'] != self.first(f['PWSID']):
                bad.append(k)
        self.put("records: one record for each system and order pair in the key's list", sorted(seen) == sorted(self.ords), f'{len(seen)} held, {len(self.ords)} expected')
        self.put("records: each order repeats EPA's case row, its date, its type and the facility ID that ties it", not bad, bad[:3])
        P, want = self.X['permits'], {}
        cnt = lambda ps: collections.Counter(self.per[p]['AGENCY_TYPE_CODE'] for p in ps)
        st = {s: cnt(p for p in self.per if self.per[p]['PERMIT_STATUS_CODE'] == s) for s in ('EFF',) + PAST}
        for c in P['effective_continued_and_expired_by_issuer_code']:
            want[c] = [str(st['EFF'][c]), str(st['ADC'][c]), str(st['EXP'][c]), str(P['continued_or_expired_more_than_180_days_by_issuer_code'].get(c, 0))]
        got = {r['fields']['AGENCY_TYPE_CODE']: [r['fields'][x] for x in ('Effective (EFF)', 'Administratively Continued (ADC)', 'Expired (EXP)', 'Continued Or Expired, More Than 180 Days Past End Date')] for r in by['epa_icis_npdes_permit_counts_by_issuer']}
        self.same('records: the counts by issuer', got, want)
        names = {c: dict(sorted(collections.Counter(r['ISSUING_AGENCY'].strip() or '(blank)' for r in self.per.values() if r['AGENCY_TYPE_CODE'] == c).items())) for c in want}
        self.same("records: the agency names EPA's file holds for each issuer code", {r['fields']['AGENCY_TYPE_CODE']: r['fields']['ISSUING_AGENCY Values On These Rows'] for r in by['epa_icis_npdes_permit_counts_by_issuer']}, names)
        want = {(g, s): str(self.X[g]['active_health_based_by_status'].get(s, 0)) for g in ('own_program', 'epa_listed', 'epa_tied') if self.X[g]['systems'] for s in ('Resolved', 'Archived', 'Addressed', 'Unaddressed')}
        self.same('records: the counts by status', {(r['entity_id'].rsplit(':', 1)[1], r['fields']['VIOLATION_STATUS']): r['fields']['Distinct Violations (PWSID, VIOLATION_ID)'] for r in by['epa_sdwis_health_based_violation_counts_by_status']}, want)
        rep = {k: v for k, v in (('ST6', self.K['epa_report_2025_10_01']['state_issued']), ('EP6', self.K['epa_report_2025_10_01']['epa_issued'])) if v}
        self.same("records: EPA's report lines", {r['entity_id'][-3:]: [int(r['fields'][x].replace(',', '')) for x in ('Universe', 'Backlogged')] for r in by['epa_npdes_backlog_report_fy2025']}, rep)
        self.report_lines = rep
        # visits, actions, surveys: against EPA's rows
        lab = {'v': 'Visits (' + ', '.join(VISIT_COLS) + ')', 'a': 'Formal Enforcement Actions (' + ', '.join(ACTION_COLS) + ')'}
        past = {p for p, r in self.per.items() if r['PERMIT_STATUS_CODE'] in PAST}
        bad, got = [], []
        for r in by['epa_icis_npdes_permit_visits']:
            f = r['fields']; p = f['NPDES_ID']; got.append(p); rows = S['visits'].get(p, [])
            want = {'NPDES_ID': p, 'As Of': AS_OF, 'Latest Visit': self.last.get(p) or ("no usable date in EPA's file" if self.seen.get(p) else "none recorded in EPA's file"), 'Rows For Visits To Industrial Users (Left Out Of Every Count)': str(sum(v[1].endswith('(IU)') for v in rows))}
            if p in past: want['Visit Recorded After The End Date'] = yn(self.last[p] > self.end[p])
            if {k: v for k, v in f.items() if k != lab['v']} != want or sorted(f.get(lab['v'], [])) != sorted(rows): bad.append(p)
        self.put('records: one record of visits for each permit', sorted(got) == sorted(self.per), f'{len(got)} held, {len(self.per)} expected')
        self.put("records: each record of visits holds EPA's rows, every one, and the latest usable date", not bad, bad[:3])
        bad, got = [], []
        for r in by['epa_icis_npdes_permit_formal_actions']:
            f = r['fields']; p = f['NPDES_ID']; got.append(p)
            want = {'NPDES_ID': p, 'As Of': AS_OF, **({'Formal Action Recorded After The End Date': yn(self.since[p])} if p in past else {})}
            if {k: v for k, v in f.items() if k != lab['a']} != want or sorted(f.get(lab['a'], [])) != sorted(S['actions'].get(p, [])): bad.append(p)
        want = past | {p for p in self.per if self.acts[p]}
        self.put('records: one record of formal actions for each permit past its end date or with an action', sorted(got) == sorted(want), f'{len(got)} held, {len(want)} expected')
        self.put("records: each record of formal actions holds EPA's rows, every one", not bad, bad[:3])
        want = {p for p, r in self.runs.items() if S['systems'][p]['PWS_ACTIVITY_CODE'] == 'A'} | {r['PWSID'] for r in self.old if r['group'] == 'own_program'} | {r['PWSID'] for r in self.open if r['group'] == 'own_program'}
        bad, got = [], []
        for r in by['epa_sdwis_complete_sanitary_surveys']:
            f = r['fields']; p = f['PWSID']; got.append(p); ds = S['surveys'].get(p, [])
            if f != {'PWSID': p, 'PWS_TYPE_CODE': S['systems'][p]['PWS_TYPE_CODE'], 'SUBMISSIONYEARQUARTER': '2026Q3', 'Complete Sanitary Surveys (VISIT_DATE)': ds, 'Latest Complete Sanitary Survey': ds[-1] if ds else "none recorded in EPA's file"}: bad.append(p)
        self.put('records: one record of surveys for each system the key lists for one', sorted(got) == sorted(want), f'{len(got)} held, {len(want)} expected')
        self.put("records: each record of surveys holds EPA's dates, every one, and nothing about what was found", not bad, bad[:3])
        want = {(g, t): [str(x[t][k]) for k in ('systems', 'in_three_years', 'in_five_years', 'latest_is_older_than_five_years', 'none_recorded', 'only_surveys_without_a_date')] for g, x in self.X['sanitary_surveys'].items() if self.X[g]['systems'] for t in ('CWS', 'NTNCWS', 'TNCWS')}
        self.same('records: the survey counts by group and type', {(r['entity_id'].rsplit(':', 1)[1], r['fields']['PWS_TYPE_CODE']): [r['fields'].get(k) for k in ('Active Systems', 'Complete Survey Dated 2023-06-30 Or Later', 'Complete Survey Dated 2021-06-30 Or Later', 'Latest Survey Is Older', 'None Recorded', 'Only Surveys Without A Date')]
                                                                 for r in by['epa_sdwis_complete_sanitary_survey_counts']}, want)

    def first(self, p):
        return min(r['period_begin'] for k, r in self.vio.items() if k[0] == p and r['status'] == 'Unaddressed')

    def findings(self):
        X, P, S = self.X, self.X['permits'], self.S
        E, o, l, t = P['marked_expired'], X['own_program'], X['epa_listed'], X['epa_tied']
        arch = o['active_health_based_by_status'].get('Archived', 0)
        fo = {g: X[g]['federal_orders'] for g in ('own_program', 'epa_listed', 'epa_tied')}
        pairs = sum(x['system_and_order_pairs'] for x in fo.values())
        due = {'F01': P['continued'], 'F02': E['permits'], 'F03': len(self.report_lines), 'F04': o['unaddressed']['violations'], 'F05': o['addressed']['violations'], 'F06': arch, 'F07': l['systems'], 'F08': t['systems'], 'F09': pairs,
               'F10': X['visits']['majors']['permits'] + X['visits']['majors_marked_expired']['permits'], 'F11': P['continued'] + E['permits'], 'F12': X['sanitary_surveys']['own_program']['CWS']['systems']}
        FK = {f['key_item']: f for f in self.F}
        self.same('findings: exactly the ones the counts call for', sorted(FK), sorted(k for k, v in due.items() if v))
        if len(FK) != len(self.F):
            self.put('findings: none twice', False)
        self.put('findings: every one is public, found, and cites records the bundle holds', all(f['visibility'] == 'public' and f['status'] == 'found' and len(set(f['record_ids'])) > 1 and set(f['record_ids']) <= set(self.rid) for f in self.F), '')
        bad = [k for k, f in FK.items() if f['count'] != len({self.rid[r]['entity_id'] for r in f['record_ids'] if r in self.rid})]
        self.put('findings: each count is the number of distinct entities in its own records', not bad, bad)
        n_ord = len({k[1] for k in self.ords}); sys_o = len({k[0] for k in self.ords}); checked = sum(x['systems_checked'] for x in fo.values())
        before = sum(x['pairs_dated_before_every_listed_violation_began'] for x in fo.values()); iss = lambda d: list(d.values())
        rule = lambda g, s: [d for c, d in sorted(X[g][s]['by_rule_code'].items())]
        apart = self.K['state_issued_records_differ_from_epa_report']
        u, a = o['unaddressed'], o['addressed']
        M, by_i, AE, Y = X['visits']['majors'], X['visits']['majors_by_issuer_code'], X['after_the_end_date'], X['sanitary_surveys']
        c5 = Y['own_program']['CWS']; not5 = c5['systems'] - c5['in_five_years']; rest = [Y['own_program'][t_] for t_ in ('NTNCWS', 'TNCWS')]; fresh = Y['own_program']['community_none_recorded_first_reported_in_three_years']
        titles = {'F10': [M['visited_in_last_year'], M['permits']], 'F11': [x for x in (P['continued'], E['permits']) if x], 'F12': [not5, c5['systems']] if not5 else [c5['systems']], 'F01': [P['continued']], 'F02': [E['permits']], 'F03': [], 'F04': [u['violations'], u['systems']], 'F05': [a['violations'], a['every_formal_action_dated_before_period_began']], 'F06': [arch], 'F07': [l['systems']], 'F08': [t['systems']], 'F09': [sys_o]}
        must = {'F10': "EPA's file records a visit in the last year at", 'F11': "What EPA's file shows after the end date of the", 'F12': "EPA's file records no complete sanitary survey in the last five years at" if not5 else "EPA's file records a complete sanitary survey in the last five years at every one of the", 'F01': 'marked Administratively Continued', 'F02': 'marked Expired', 'F03': "EPA's own report, dated 2025-10-01, beside the file", 'F04': 'marked Unaddressed at', 'F05': 'by orders dated before the period began', 'F06': 'marked Archived',
                'F07': f'EPA runs directly and lists as serving {self.the}', 'F08': f'the file does not list as serving {self.the}', 'F09': 'Federal orders at'}

        def group(g):
            u, a = X[g]['unaddressed'], X[g]['addressed']
            return ([u['systems'], u['violations'], *rule(g, 'unaddressed'), u['with_any_linked_enforcement'], u['with_formal_enforcement'], u['with_linked_public_notice_violation'], Y[g]['of_those_surveyed_since_the_first_listed_violation_began'], Y[g]['systems_with_an_unaddressed_violation']] if u['violations'] else []) + ([a['violations'], a['systems']] if a['violations'] else [])
        file_all, late = P['effective_continued_and_expired_by_issuer_code'], P['continued_or_expired_more_than_180_days_by_issuer_code']
        f3 = [2025] + [x for c in ('ST6', 'EP6') if c in self.report_lines for x in (self.report_lines[c][1], self.report_lines[c][0], file_all.get(c, 0), late.get(c, 0), 180)] + ([self.report_lines['ST6'][0], file_all.get('ST6', 0)] if apart else [])
        says = {'F01': [P['continued'], P['in_force']] + ([] if apart else [P['continued_share_pct']]) + [P['five_years_or_more'], P['continued_by_years_past_end_date']['over_10'], *iss(P['continued_by_issuer_code']), P['continued_majors']],
                'F02': [E['permits'], E['five_years_or_more'], E['by_years_past_end_date']['over_10'], *iss(E['by_issuer_code']), E['majors']], 'F03': f3,
                'F04': [u['violations'], u['systems'], *rule('own_program', 'unaddressed'), u['with_any_linked_enforcement'], u['with_formal_enforcement'], u['with_linked_public_notice_violation'], Y['own_program']['of_those_surveyed_since_the_first_listed_violation_began'], Y['own_program']['systems_with_an_unaddressed_violation']],
                'F05': [a['violations'], a['systems'], *rule('own_program', 'addressed'), a['every_formal_action_dated_before_period_began'], a['violations']], 'F06': [arch] + [o['active_health_based_by_status'].get(s, 0) for s in ('Resolved', 'Addressed', 'Unaddressed')],
                'F07': [l['systems'], l['active'], *group('epa_listed')], 'F08': [t['systems'], *(t.get('by_basis') or {}).values(), t['active'], *group('epa_tied')],
                'F09': [n_ord, sys_o, checked, pairs, before, pairs - before],
                'F10': [M['visited_in_last_year'], M['permits'], M['visited_in_last_2_years'], M['visited_in_last_5_years'], *(v for x in by_i.values() if x['permits'] for v in (x['visited_in_last_year'], x['permits'], x['visited_in_last_2_years'])), M['no_visit_recorded']]
                       + [M['only_visits_without_a_usable_date']] * bool(M['only_visits_without_a_usable_date']),
                'F11': [v for x in (AE['continued'], AE['marked_expired']) if x['permits'] for v in [x['permits'], x['visited_since_end_date'], x['with_a_formal_action_since_end_date'], x['of_those_also_visited_since'], x['with_neither']]
                        + [x['with_neither_but_an_action_without_a_date']] * bool(x['with_neither_but_an_action_without_a_date']) + ([x['not_visited_since_end_date'], x['not_visited_and_under_one_year_past'], x['not_visited_and_five_years_or_more_past']] if x['not_visited_since_end_date'] else [])],
                'F12': [c5['in_five_years'], c5['systems'], c5['in_three_years']] + ([not5, c5['latest_is_older_than_five_years'], c5['none_recorded']] + [fresh] * bool(fresh) if not5 else []) + [sum(x['systems'] for x in rest), sum(x['in_five_years'] for x in rest)]}
        rules = sorted(S['words']['RULE_CODE'].values(), key=len, reverse=True)

        def nums(s):
            s = s.replace(QW, ' ')
            for w in rules:
                s = s.replace('under the ' + w, 'under it')
            s = re.sub(r'EPA Regions? \d+(?:, \d+)*(?: and \d+)?', 'EPA', s)
            s = re.sub(r'\b[A-Z]{2}\d\b|code [A-Z]{2}\b|fiscal year(?= 2025)', ' ', s)
            return [x for x in numbers(s)]
        for k, f in sorted(FK.items()):
            if k not in must:
                continue
            self.put(f'{k}: the title is the key\'s, with the key\'s numbers', must[k] in f['title'] and nums(f['title']) == [float(x) for x in titles[k]], f['title'])
            got, want = nums(f['statement']), [float(x) for x in says[k]]
            self.put(f'{k}: every number in its statement is the key\'s, in order', got == want, '' if got == want else f'got {got} want {want}')
            self.put(f'{k}: the statement is on its page', f['statement'] in self.section.get(f['title'], ''), '')
        # who holds the duty
        def duty(ps_by):
            out = []
            if 'ST6' in ps_by: out.append(f"{self.the}'s permitting authority for the {n(ps_by['ST6'])} state-issued")
            if 'EP6' in ps_by: out.append(f"EPA Region {self.region()} for the {n(ps_by['EP6'])} EPA-issued")
            return out
        for k, d in (('F01', P['continued_by_issuer_code']), ('F02', E['by_issuer_code']), ('F10', {c: x['permits'] for c, x in by_i.items() if x['permits']}), ('F11', dict(collections.Counter(P['continued_by_issuer_code']) + collections.Counter(E['by_issuer_code'])))):
            if k in FK:
                dh = FK[k]['duty_holder']
                self.put(f'{k}: the duty-holder is the issuer in the permit record', all(x in dh for x in duty(d)) and ('permitting authority' in dh) == ('ST6' in d) and ('EPA Region' in dh) == ('EP6' in d), dh)
        who = f'EPA Region {self.region()}' if self.epa_runs else f"{self.the}'s drinking water program"
        for k in ('F04', 'F05', 'F06', 'F12'):
            if k in FK:
                self.put(f'{k}: the duty-holder is the one EPA names', FK[k]['duty_holder'].split(';')[0] == who, FK[k]['duty_holder'])
        for k, g in (('F07', 'epa_listed'), ('F08', 'epa_tied')):
            if k in FK:
                regs = sorted({int(p[:2]) for p, r in self.runs.items() if r['group'] == g})
                self.same(f'{k}: the duty-holder is EPA, by region', [int(x) for x in re.findall(r'\d+', FK[k]['duty_holder'])] if FK[k]['duty_holder'].startswith('EPA Region') else FK[k]['duty_holder'], regs)
        # which records each rests on
        have = lambda k, st, *cols: sorted(tuple(self.rid[r]['fields'][c] for c in cols) for r in FK[k]['record_ids'] if r in self.rid and self.rid[r]['stream'] == st) if k in FK else []
        for k, s in (('F01', 'ADC'), ('F02', 'EXP')):
            want = sorted((p,) for p, r in self.per.items() if r['PERMIT_STATUS_CODE'] == s)
            self.put(f'{k}: its records are exactly the permits EPA marks {s}, each with its facility row', have(k, 'epa_icis_npdes_individual_permit', 'EXTERNAL_PERMIT_NMBR') == want == have(k, 'epa_icis_npdes_permit_facility', 'NPDES_ID'), len(want))
        for k, g, sts in (('F04', 'own_program', ('Unaddressed',)), ('F05', 'own_program', ('Addressed',)), ('F07', 'epa_listed', ('Unaddressed', 'Addressed')), ('F08', 'epa_tied', ('Unaddressed', 'Addressed'))):
            want = sorted(v for v, r in self.vio.items() if r['group'] == g and r['status'] in sts)
            self.put(f'{k}: its violation records are exactly that group\'s', have(k, 'epa_sdwis_health_based_violation_open_status', 'PWSID', 'VIOLATION_ID') == want, len(want))
        self.put('F09: its records are exactly the orders in the key\'s list', have('F09', 'epa_federal_drinking_water_order', 'PWSID', 'CASE_NUMBER') == sorted(self.ords), len(self.ords))
        maj = sorted((r['permit'],) for r in self.maj if r['status'] != 'EXP'); past = sorted((p,) for p, r in self.per.items() if r['PERMIT_STATUS_CODE'] in PAST)
        visits, actions = 'epa_icis_npdes_permit_visits', 'epa_icis_npdes_permit_formal_actions'
        self.put('F10: its records are exactly the major permits in force, each with its visits', have('F10', visits, 'NPDES_ID') == maj == have('F10', 'epa_icis_npdes_individual_permit', 'EXTERNAL_PERMIT_NMBR'), len(maj))
        self.put('F11: its records are exactly the permits past their end date, each with its visits and its actions', 'F11' not in FK or have('F11', visits, 'NPDES_ID') == past == have('F11', actions, 'NPDES_ID') == have('F11', 'epa_icis_npdes_individual_permit', 'EXTERNAL_PERMIT_NMBR'), len(past))
        want = sorted((r['PWSID'],) for r in self.old if r['group'] == 'own_program')
        self.put("F12: its records are exactly the systems in the key's list", have('F12', 'epa_sdwis_complete_sanitary_surveys', 'PWSID') == want == have('F12', 'epa_sdwis_public_water_system', 'PWSID') and (bool(want) or len(have('F12', 'epa_sdwis_complete_sanitary_survey_counts', 'PWS_TYPE_CODE')) == 3), len(want))
        # quotes
        Q = {q['id']: q for q in S['key']['quotes']}
        text = {q['quote_id']: flat(q['quote_text']).translate(PLAIN) for q in self.Q}
        isin = lambda kid, f: flat(Q[kid]['text']).translate(PLAIN) in {text.get(x) for x in f['law_quote_ids'] + f['definition_quote_ids']}
        cont = P['continued_by_issuer_code']
        need = {'F01': ['Q01', 'Q02', 'Q05'] + ['Q03'] * ('EP6' in cont) + ['Q04'] * bool(set(cont) - {'EP6'}), 'F02': ['Q01', 'Q02', 'Q05', 'Q06'], 'F03': ['Q07', 'Q08'], 'F04': ['Q11', 'Q17' if self.epa_runs else 'Q16'], 'F05': ['Q12', 'Q17' if self.epa_runs else 'Q16'],
                'F06': ['Q13'], 'F07': ['Q14', 'Q17', 'Q10'], 'F08': ['Q14', 'Q15', 'Q17', 'Q10'], 'F09': [],
                'F10': ['Q27', 'Q29', 'Q20', 'Q21'], 'F11': ['Q27', 'Q28'] + ['Q31'] * any(self.since.values()), 'F12': ['Q26', 'Q32']}
        yearly, limits = self.K['yearly_visit_rule_applies_to'] == 'state-issued permits', self.K['survey_interval_rule_applies']
        if yearly: need['F10'] += ['Q18', 'Q19']
        if limits: need['F12'] += ['Q22', 'Q23', 'Q24', 'Q25']
        if self.epa_runs or self.pl == 'NN':
            for k in ('F04', 'F05', 'F06'): need[k].append('Q10')
        if self.K['state_permit_program_authorized'] and 'EP6' in file_all:
            for k in ('F01', 'F02'): need[k].append('Q09')
        never = {'F01': ([] if 'EP6' in cont else ['Q03']) + ([] if set(cont) - {'EP6'} else ['Q04']), 'F04': ['Q16'] if self.epa_runs else ['Q17'], 'F05': ['Q16'] if self.epa_runs else ['Q17']}
        never.update({'F10': [] if yearly else ['Q18', 'Q19'], 'F12': [] if limits else ['Q22', 'Q23', 'Q24', 'Q25']})
        for k, f in sorted(FK.items()):
            sec = flat(self.section.get(f['title'], '')).translate(PLAIN)
            miss = [q for q in need.get(k, []) if not isin(q, f) or f'"{flat(Q[q]["text"]).translate(PLAIN)}"' not in sec or (q in ('Q01', 'Q02', 'Q03', 'Q04', 'Q16', 'Q17', 'Q18', 'Q19', 'Q22', 'Q23', 'Q24', 'Q25') and Q[q]['cite'] not in sec)]
            self.put(f'{k}: the law and EPA words it needs are quoted, cited and printed', not miss, miss)
            extra = [q for q in never.get(k, []) if isin(q, f)]
            self.put(f'{k}: no law is quoted that does not fit its duty-holder', not extra, extra)
        notes = [flat(x).translate(PLAIN) for x in self.K['epa_known_data_problems']['quotes']]
        end_date, population = 'The date the permit expired or is scheduled to expire (MM/DD/YYYY).', 'Estimated average daily population served by a system.'
        also = {'F01': [end_date], 'F02': [end_date], 'F11': [end_date, *notes], 'F10': notes, 'F04': [population], 'F05': [population]}       # EPA's definitions of a column the finding prints; never law
        status = {'F07': ['Q11', 'Q12'], 'F08': ['Q11', 'Q12'], 'F09': ['Q11'], 'F12': ['Q10'] if self.epa_runs or self.pl == 'NN' else []}
        for k, f in sorted(FK.items()):
            due_text = {flat(Q[q]['text']).translate(PLAIN) for q in need.get(k, []) + status.get(k, [])} | set(also.get(k, []))
            sec = flat(self.section.get(f['title'], '')).translate(PLAIN)
            odd = [text.get(x, x)[:60] for x in f['law_quote_ids'] + f['definition_quote_ids'] if text.get(x) not in due_text] + [q for q in Q if f'"{flat(Q[q]["text"]).translate(PLAIN)}"' in sec and flat(Q[q]['text']).translate(PLAIN) not in due_text]
            self.put(f'{k}: it carries and prints no other law or EPA sentence', not odd, odd[:3])
        for q in ('Q18', 'Q22'):
            if q in ([] if yearly else ['Q18']) + ([] if limits else ['Q22']):
                self.put(f'trap X22: the rule for states ({q}) is quoted nowhere, because EPA does this work here', flat(Q[q]['text']).translate(PLAIN) not in set(text.values()), '')
        self.put("quotes: EPA's own note on this place's data is printed with F10 and F11", all(f'"{x}"' in flat(self.section.get(FK[k]['title'], '')).translate(PLAIN) for x in notes for k in ('F10', 'F11') if k in FK), notes[:1])
        about = self.K['epa_known_data_problems']['about']
        self.put('report 01: says what EPA prints about data problems here', ('has a note on this place' if notes else f'has an entry for this place, about {about}.' if about else 'has no entry for this place') in self.rep['01-record.md'], '')
        self.put('quotes: the ones every packet carries', all(flat(Q[q]['text']).translate(PLAIN) in set(text.values()) for q in ('Q26', 'Q30', 'Q31', 'Q32')), '')
        self.put('quotes: every key sentence used is word for word in the pinned source', all(flat(q['text']).translate(PLAIN) in S['pintext'][q['source']] for q in Q.values()), '')
        summ = {flat(no_mail(c['ENF_SUMMARY_TEXT'])) for c in S['cases'].values()}
        bad = [q['quote_text'][:60] for q in self.Q if flat(q['quote_text']) not in summ and not any(flat(q['quote_text']).translate(PLAIN) in t_ for t_ in S['pintext'].values())]
        self.put("quotes: every quotation in the bundle is in a pinned source or is EPA's case summary, whole", not bad, bad[:2])
        self.same('gaps: the twelve, in the key\'s words', sorted(g['required_item'] for g in self.G), sorted(g['gap'] for g in S['key']['gaps_every_packet_names']))
        self.put('gaps: each says why it matters and what it holds back, and is printed', all(g['blocks'] and g['why_required'] and g['required_item'] in self.rep['03-gaps-and-conflicts.md'] and g['required_item'] in self.rep['00-synopsis.md'] for g in self.G), '')

    def must_say(self):
        FK = {f['key_item']: f for f in self.F}; sec = lambda k: self.section.get(FK[k]['title'], '').lower()
        said = {'F10': ["a blank in epa's file does not show that nobody went", 'any type epa\'s file records except visits to industrial users; whether it was a comprehensive inspection is not tested'],
                'F11': ["a blank in epa's file does not show that nobody went", 'shows that someone came back to the facility; it does not show that the renewal moved, or that the action was about the end date', 'a penalty is counted once per action and federal and state amounts are not added together'],
                'F12': ["a blank in epa's file does not show that no survey was done"] + (["epa's file does not say which community systems a state allows five years, so no system is said to be past its own limit"] if self.K['survey_interval_rule_applies'] else [])}
        for k, g in (('F04', 'own_program'), ('F07', 'epa_listed'), ('F08', 'epa_tied')):
            if self.X[g]['unaddressed']['violations']: said[k] = ['a survey is not an enforcement action and does not show that a violation was dealt with']
        for k, xs in sorted(said.items()):
            if k in FK:
                self.put(f"{k}: says what the key requires beside the counts", all(x in sec(k) for x in xs), [x for x in xs if x not in sec(k)][:1])
        late = sum(x['systems_whose_latest_survey_is_dated_after_the_quarter'] for x in self.X['sanitary_surveys'].values())
        self.put('report 01: surveys dated after the quarter are disclosed', (f"the latest survey on record is dated after {QEND}" in self.rep['01-record.md']) == bool(late), late)
        bad = self.X['visits']['visits_without_a_usable_date']
        self.put('report 01: visits without a usable date are disclosed', ('is placed in no time window' in self.rep['01-record.md']) == bool(bad), bad)

    def oversight(self, T1, FK, cell):
        S, V, A, Y = self.S, self.X['visits'], self.X['formal_actions'], self.X['sanitary_surveys']
        w = lambda x: [n(x[k]) for k in ('permits', 'visited_in_last_year', 'visited_in_last_2_years', 'visited_in_last_5_years', 'no_visit_recorded', 'only_visits_without_a_usable_date')]
        iss = {'ST6': 'state-issued', 'EP6': 'EPA-issued', 'CT6': 'issued under code CT6', 'SO6': 'issued under code SO6'}
        want = [['In force, major facilities', *w(V['majors'])]] + [[f'In force, major facilities, {iss[c]} ({c})', *w(x)] for c, x in V['majors_by_issuer_code'].items()] + [['In force, not major facilities', *w(V['not_majors'])], ['Marked Expired, major facilities (never added to the lines above)', *w(V['majors_marked_expired'])]]
        self.same('report 01: the visits table', [r[:7] for r in T1.get('Visits at the permits', [])], want)
        want = [['Formal actions', n(A['distinct_actions'])], ['Formal actions without a date', n(A['actions_without_a_date'])], ['Permits with at least one', n(A['permits_with_an_action'])], ['Permits with one in the last five years', n(A['permits_with_an_action_in_last_5_years'])],
                ['Federal penalties', usd(A['federal_penalties_each_action_once'])], ['State or local penalties', usd(A['state_local_penalties_each_action_once'])]]
        self.same('report 01: the formal actions table, each penalty once and the two amounts apart', [r[:2] for r in T1.get('Formal enforcement actions at the permits in force', [])], want)
        self.same('report 01: the kinds of formal action', {r[0]: r[1] for r in T1.get("Kinds of formal action, in EPA's words", [])}, {cell(k): n(v) for k, v in A['actions_naming_each_type'].items()})
        gw = {'own_program': f'Under primacy code {self.pl}', 'epa_listed': 'EPA-run, listed here', 'epa_tied': 'EPA-run, not listed here'}
        want = [[gw[g], f"{S['words']['PWS_TYPE_CODE'][t]} ({t})", *(n(Y[g][t][k]) for k in ('systems', 'in_three_years', 'in_five_years', 'latest_is_older_than_five_years', 'none_recorded'))] for g in gw if self.X[g]['systems'] for t in ('CWS', 'NTNCWS', 'TNCWS')]
        self.same('report 01: the survey table, three groups apart', [r[:7] for r in T1.get(f"Complete sanitary surveys at active systems (EPA's file for {QW})", [])], want)
        # F10: every major permit in force, from the key's list and EPA's rows
        kind = lambda p: '; '.join(sorted({f"{cell(v[1])} ({'state' if v[2] == 'S' else 'EPA'})" for v in self.seen[p] if self.last[p] and usable(v[0]) == self.last[p]})) or '(none)'
        want = [[r['permit'], cell(self.per[r['permit']]['PERMIT_NAME']), r['issuer_code'], r['latest_visit'] or 'none recorded', kind(r['permit']), yn(r['latest_visit'][:1] == '2' and r['latest_visit'] >= back(1)), yn(r['latest_visit'][:1] == '2' and r['latest_visit'] >= back(2))] for r in sorted(self.maj, key=lambda r: r['permit']) if r['status'] != 'EXP']
        self.same('F10: every major permit in force is on its page, with its latest visit', [r[:7] for r in FK.get('F10', {}).get('The major permits in force, in number order', [])], want)
        want, acts = [], []
        for p, r in sorted(self.per.items()):
            if r['PERMIT_STATUS_CODE'] in PAST and not self.last[p] > self.end[p]:
                want.append([p, cell(r['PERMIT_NAME']), r['PERMIT_STATUS_CODE'], r['AGENCY_TYPE_CODE'], yn(r['MAJOR_MINOR_STATUS_FLAG'] == 'M'), self.end[p], str(whole_years(self.end[p])), self.last[p] or ('no usable date' if self.seen[p] else 'none recorded'), yn(self.since[p])])
        self.same('F11: every permit with no visit recorded since is on its page', [r[:9] for r in FK.get('F11', {}).get('The permits with no visit recorded since the end date', [])], want)
        for r in sorted(self.after, key=lambda r: (r['permit'], r['action_date'], r['ACTIVITY_ID'])):
            acts.append([r['permit'], r['status'], self.end[r['permit']], r['action_date'], '; '.join(sorted(cell(x) for x in r['types'].split('; '))), r['agency'], usd(r['federal_penalty']), usd(r['state_local_penalty']), r['ACTIVITY_ID']])
        self.same("F11: every formal action after an end date is on its page, once per permit, as the key's list has it", [r[:9] for r in FK.get('F11', {}).get('The formal enforcement actions dated after the end date', [])], acts)
        want = []
        for r in sorted((r for r in self.old if r['group'] == 'own_program'), key=lambda r: r['PWSID']):
            x = S['systems'][r['PWSID']]
            want.append([r['PWSID'], cell(x['PWS_NAME']), n(int(x['POPULATION_SERVED_COUNT'] or 0)), iso(x['FIRST_REPORTED_DATE']) or '(blank)', r['latest_survey'] or 'none recorded'])
        self.same("F12: every community system in the key's list is on its page, with its latest survey", [r[:5] for r in FK.get('F12', {}).get('The community systems with no complete survey on record since 2021-06-30', [])], want)
        for k, g in (('F04', 'own_program'), ('F07', 'epa_listed'), ('F08', 'epa_tied')):
            want = [[r['PWSID'], cell(S['systems'][r['PWSID']]['PWS_NAME']), r['first_listed_violation_began'], r['latest_survey'] or 'none recorded', r['surveyed_since']] for r in sorted(self.open, key=lambda r: r['PWSID']) if r['group'] == g]
            self.same(f"{k}: the latest survey at each system with an Unaddressed violation is on its page", [r[:5] for r in FK.get(k, {}).get('Complete sanitary surveys at the systems with a violation marked Unaddressed', [])], want)

    def region(self):
        return self.S['region'][self.pl]

    def tables(self, text):
        """{heading: [rows]} with codes removed; a row is a list of cells."""
        out, head = collections.defaultdict(list), ''
        for line in text.split('\n'):
            if line.startswith('#'):
                head = line.lstrip('# ')
            elif line.startswith('|') and not re.fullmatch(r'[|\s-]+', line):
                out[head].append([c.strip() for c in CODE.sub('', line)[1:-1].split('|')])
        return {h: r[1:] for h, r in out.items()}

    def printed(self):
        X, P, S = self.X, self.X['permits'], self.S
        E, cell = P['marked_expired'], lambda s: flat(s).replace('|', '/')
        T1 = self.tables(self.rep['01-record.md'])
        two = lambda h, cols=1: {r[0]: r[1:1 + cols] for r in T1.get(h, [])}
        num = two(f"Discharge permits: the record in numbers (EPA's file of {AS_OF})")
        want = {'Individual permits, every status': P['individual'], 'Marked Effective or Administratively Continued': P['in_force'], 'Marked Administratively Continued': P['continued'], 'Marked Expired': E['permits'], 'Continued, five whole years or more past the end date': P['five_years_or_more'],
                'Expired, five whole years or more past the end date': E['five_years_or_more'], 'Continued, at major facilities': P['continued_majors'], 'Expired, at major facilities': E['majors'], 'Continued, at facilities EPA types as Tribal Government': P['continued_at_tribal_facility_type'],
                'Marked Effective although the end date has passed': len(P['effective_but_end_date_passed']), 'Effective or Continued, with a facility row in another state': P['in_force_with_facility_in_another_state']}
        self.same('report 01: the permit table', num, {k: [n(v)] for k, v in want.items()})
        self.same('report 01: permits by status', {r[0]: r[2] for r in T1.get("By EPA's status", [])}, {k: n(v) for k, v in P['by_status'].items()})
        years = ['under_1', '1_to_2', '2_to_5', '5_to_10', 'over_10']
        self.same('report 01: whole years past the end date, Continued and Expired apart', [r[1:3] for r in T1.get('Past the end date, by whole years', [])], [[n(P['continued_by_years_past_end_date'][y]), n(E['by_years_past_end_date'][y])] for y in years])
        self.same('report 01: by number series', {r[0]: r[1] for r in T1.get('By number series', [])}, {k: n(v) for k, v in P['effective_continued_and_expired_by_number_series'].items()})
        g3, w = ('own_program', 'epa_listed', 'epa_tied'), two(f"Drinking water: the record in numbers (EPA's file for {QW})", 3)
        rows3 = {'Water systems, active or not': lambda t: t['systems'], 'Active': lambda t: t['active'], 'Unaddressed: active systems': lambda t: t['unaddressed']['systems'], 'Unaddressed: with a public-notice violation linked': lambda t: t['unaddressed']['with_linked_public_notice_violation'],
                 'Addressed: active systems': lambda t: t['addressed']['systems'], 'Active systems with both an Unaddressed and an Addressed violation': lambda t: t['systems_in_both'],
                 "EPA's population estimates for the active systems, added up (a sum of estimates; one household can be in more than one)": lambda t: t['active_population_estimates_summed'],
                 **{f'Health-based violations at active systems: {s}': (lambda t, s=s: t['active_health_based_by_status'].get(s, 0)) for s in ('Resolved', 'Archived', 'Addressed', 'Unaddressed')}}
        self.same('report 01: the drinking water table, three groups in three columns', {k: v for k, v in w.items() if not k.startswith('Active, by EPA')}, {k: [n(f(X[g])) for g in g3] for k, f in rows3.items()})
        for lab, col, vt in (('Active, by EPA system type', 'active_by_type', 'PWS_TYPE_CODE'), ('Active, by EPA owner type', 'active_by_owner_type', 'OWNER_TYPE_CODE')):
            self.same(f'report 01: {lab}', w.get(lab), ['; '.join(f"{S['words'][vt].get(c, c) or '(blank)'} {n(k)}" for c, k in X[g][col].items()) or 'none' for g in g3])
        rows3 = {'Systems looked up': 'systems_checked', 'Systems with an order': 'systems_with_an_order', 'Orders': 'distinct_orders', 'System and order pairs dated before every listed violation began': 'pairs_dated_before_every_listed_violation_began',
                 'Pairs dated on or after the first listed violation began': 'pairs_dated_on_or_after_the_first_listed_violation_began', "Orders for which EPA's file gives no summary": 'orders_without_a_summary',
                 'Systems with an order whose EPA facility ID is shared with another water system': 'systems_whose_facility_id_is_shared', 'Drinking water order cases left out because the file gives no single final order date': 'order_cases_without_one_final_date'}
        self.same('report 01: the federal order table', two("Federal drinking water orders (EPA's case file of 2026-12-19)", 3), {k: [n(X[g]['federal_orders'][f]) for g in g3] for k, f in rows3.items()})
        rep = [[{'ST6': 'State-issued', 'EP6': 'EPA-issued'}[c] + ' existing individual permits', n(v[0]), n(v[1])] for c, v in self.report_lines.items()]
        self.same("report 01: EPA's report", [r[:3] for r in T1.get("EPA's own backlog reports (a different date: data as of 2025-10-01)", [])], rep)
        act = {'A': 'Active', 'I': 'Inactive', 'N': 'Changed from public to non-public', 'M': 'Merged with another system', 'P': 'Potential future system to be regulated'}
        for g, h in (('epa_listed', f'Water systems EPA runs directly and lists as serving {self.the}'), ('epa_tied', f'Water systems EPA runs directly and does not list as serving {self.the}')):
            want = []
            for p in sorted(p for p, r in self.runs.items() if r['group'] == g):
                r, (st, tr, _) = S['systems'][p], S['geo'].get(p, [[], [], []])
                want.append([p, cell(r['PWS_NAME']), act[r['PWS_ACTIVITY_CODE']], S['words']['OWNER_TYPE_CODE'].get(r['OWNER_TYPE_CODE'], '(blank)'), ', '.join(st) or '(blank)', '; '.join(f"{cell(S['words']['TRIBAL_CODE'].get(c, '(not in the code list)'))} ({c})" for c in tr) or '(none)', self.runs[p]['tied_by']])
            self.same(f'report 01: every system in {g} is listed, in ID order, with what ties it here', [r[:7] for r in T1.get(h, [])], want)
        # report 02, finding by finding
        FK = {f['key_item']: self.tables('## ' + self.section.get(f['title'], '')) for f in self.F}
        for k, s in (('F01', 'ADC'), ('F02', 'EXP')):
            want = []
            for p in sorted(p for p, r in self.per.items() if r['PERMIT_STATUS_CODE'] == s):
                r, f = self.per[p], S['facilities'][p]; e = iso(r['EXPIRATION_DATE'])
                want.append([p, cell(r['PERMIT_NAME']), cell(', '.join(x for x in (f['FACILITY_NAME'], f['CITY'], f['STATE_CODE']) if x)), r['AGENCY_TYPE_CODE'], 'yes' if r['MAJOR_MINOR_STATUS_FLAG'] == 'M' else 'no', e, str(whole_years(e))])
            self.same(f'{k}: every permit is on its page, in number order, with the end date and years EPA\'s file gives', [r[:7] for r in FK.get(k, {}).get('The permits, in number order', [])], want)
        for k, g, s in (('F04', 'own_program', 'Unaddressed'), ('F05', 'own_program', 'Addressed'), ('F07', 'epa_listed', 'Unaddressed'), ('F07', 'epa_listed', 'Addressed'), ('F08', 'epa_tied', 'Unaddressed'), ('F08', 'epa_tied', 'Addressed')):
            vs = sorted(v for v, r in self.vio.items() if r['group'] == g and r['status'] == s)
            per = collections.Counter(v[0] for v in vs); want = []
            for p in sorted(per):
                r = S['systems'][p]; org, adm = cell(r['ORG_NAME']) or '(organization blank)', cell(r['ADMIN_NAME']) or '(contact blank)'
                want.append([p, cell(r['PWS_NAME']), S['words']['PWS_TYPE_CODE'][r['PWS_TYPE_CODE']], S['words']['OWNER_TYPE_CODE'].get(r['OWNER_TYPE_CODE'], '(blank)'), n(int(r['POPULATION_SERVED_COUNT'] or 0)), org if org == adm else f'{org}; {adm}', str(per[p])])
            self.same(f'{k}: every {s} system is named on its page, in ID order', [r[:7] for r in FK.get(k, {}).get(f'The systems with a violation marked {s}, as EPA lists them', [])], want)
            want = []
            for v in vs:
                r, acts = S['violations']['|'.join(v)]
                a = '; '.join(f"{iso(x[0])} {cell(S['words']['ENFORCEMENT_ACTION_TYPE_CODE'].get(x[2], 'type ' + x[2]))}, {x[3]}" for x in sorted(acts, key=lambda x: (iso(x[0]), x[1]))) or 'none'
                formal = [iso(x[0]) for x in acts if x[3] == 'Formal']; b = iso(r['COMPL_PER_BEGIN_DATE'])
                want.append([*v, cell(S['words']['RULE_CODE'].get(r['RULE_CODE'], 'code ' + r['RULE_CODE'])), f"{cell(S['words']['VIOLATION_CODE'].get(r['VIOLATION_CODE'], 'code'))} ({r['VIOLATION_CODE']})", b, a]
                            + ([('no formal action is linked' if not formal else 'yes' if max(formal) < b else 'no')] if s == 'Addressed' else []) + ['yes' if S['pn'].get('|'.join(v)) else 'no'])
            self.same(f'{k}: every {s} violation is on its page, with its rule, date, linked actions and notice', [r[:-1] for r in FK.get(k, {}).get(f'The violations marked {s}, as EPA records them', [])], want)
        self.oversight(T1, FK, cell)
        gw = {'own_program': f'primacy code {self.pl}', 'epa_listed': 'EPA-run, listed here', 'epa_tied': 'EPA-run, not listed here'}
        for tag, h in (('before', 'Dated before every listed violation at the system began'), ('after', 'Dated on or after the first listed violation at the system began')):
            want = []
            for (p, c), a in self.ords.items():
                if (a['dated_against_first_listed_violation'] == 'before') == (tag == 'before'):
                    r = S['cases'][c]; reg, share = S['registry'][p]
                    want.append([p, cell(S['systems'][p]['PWS_NAME']), gw[a['group']], c, a['final_order_date'], self.first(p), '; '.join(S['kinds'][r['ACTIVITY_ID']]), cell(r['ACTIVITY_STATUS_DESC']), str(share)])
            got = [r[:9] for r in FK.get('F09', {}).get(h, [])]
            self.put(f'F09: the orders dated {tag} are under their own heading, each with its dates, type and status', sorted(got) == sorted(want), f'{len(got)} rows, {len(want)} expected')
        sec = self.section.get(next((f['title'] for f in self.F if f['key_item'] == 'F09'), ''), '')
        bad = []
        for c in {k[1] for k in self.ords}:
            words = flat(no_mail(S['cases'][c]['ENF_SUMMARY_TEXT']))
            if (f'- {c}: "{words}" [Q:' if words else f"- {c}: EPA's file gives no summary.") not in sec:
                bad.append(c)
        self.put("F09: EPA's own summary of every order is printed whole", not bad, bad[:3])

    def system_names(self):
        """Key v0.6, X25: a listed water system stands by its number alone, in every file of the packet and on its page."""
        S = self.S; mine = {r['fields']['PWSID'] for r in self.by['epa_sdwis_public_water_system']}; H = {p: r for p, r in S['left_systems'].items() if p in mine}
        held = sorted((r['fields']['PWSID'], c) for r in self.by['epa_sdwis_public_water_system'] for c, _ in SYSTEM_COLS if r['fields'].get(c) == NAME_OUT)
        self.same('system names: the marker stands at the systems and in the columns the list gives, and nowhere else', held, sorted((p, c) for p, r in H.items() for c, x in SYSTEM_COLS if r[x] == '1'))
        self.put('system names: every record of a listed system carries the marker as its name', all(r['entity_id'][4:] not in H for r in self.R if r['entity_id'][:4] == 'pws:' and self.entity.get(r['entity_id']) != NAME_OUT), '')
        # a run of words EPA also gives a system or permit that stays named is not looked for
        named = '\n'.join([*(S['systems'][p][c] for p in mine if p in S['systems'] for c, _ in SYSTEM_COLS), *(x for p, r in self.per.items() for x in (r['PERMIT_NAME'], S['facilities'][p]['FACILITY_NAME']))])
        look = {tuple(words_of(x)) for p in H for x in S['system_left_out'][p]}; look = {x for x in look if len(x) > 1}
        look -= runs_of_words(named, look)
        files = [os.path.join(d, f) for d, _, fs in os.walk(self.B) for f in fs] + ([self.pages] if self.pages else [])
        there = set().union(*(runs_of_words(html.unescape(open(f, encoding='utf-8').read()), look) for f in files)) if look else set()
        found = sorted(p for p in H if any(tuple(words_of(x)) in there for x in S['system_left_out'][p]))
        self.put('system names: none of the names left out is in any file of the packet or on its page (X25)', not found, found[:5])
        want = [] if not H else [f"{n(len(H))} of the water systems in this packet the name, the organization and the contact are left out, because EPA's file does not show whether the name is a private person's."]
        self.same('system names: report 01 says how many systems this touches, and why', re.findall(r"(?m)^- At ([\d,]+ of the water systems in this packet the name, .*? a private person's\.) The words \[name left out\] stand in their place", self.rep['01-record.md']), want)
        self.same('system names: the list is a source of the packet, by its sha256', S['left_systems_sha'] in {d['doc_id'] for d in self.docs}, bool(H))

    def names(self):
        """Key v0.7, X25: no private person's name and no home address on the list, in any file of the packet or on its page."""
        S = self.S; H = {p: r for p, r in S['left'].items() if p in self.per}
        held = {(r['fields'].get('EXTERNAL_PERMIT_NMBR') or r['fields'].get('NPDES_ID'), c) for r in self.R for c in ('PERMIT_NAME', 'FACILITY_NAME') if r['fields'].get(c) == NAME_OUT}
        self.same('names: the marker stands at the permits and in the columns the list gives, and nowhere else', sorted(held), sorted((p, c) for p, r in H.items() for c, x in (('PERMIT_NAME', 'holder_name_left_out'), ('FACILITY_NAME', 'facility_name_left_out')) if r[x] == '1'))
        files = [os.path.join(d, f) for d, _, fs in os.walk(self.B) for f in fs] + ([self.pages] if self.pages else [])
        named = '\n'.join([*(x for p, r in self.per.items() for x in (r['PERMIT_NAME'], S['facilities'][p]['FACILITY_NAME'])),                # names EPA also gives a permit or a water system that stays named
                           *(S['systems'][r['fields']['PWSID']][c] for r in self.by['epa_sdwis_public_water_system'] if r['fields']['PWSID'] in S['systems'] for c, _ in SYSTEM_COLS)])
        look = {tuple(words_of(x)) for p in H for x in S['left_out'][p]}
        self.shared_names = runs_of_words(named, {x for x in look if len(x) > 1})
        look = {x for x in look if len(x) > 1} - self.shared_names
        there = set().union(*(runs_of_words(html.unescape(open(f, encoding='utf-8').read()), look) for f in files))
        found = sorted(p for p in H if any(tuple(words_of(x)) in there for x in S['left_out'][p]))
        self.put('names: none of the names left out is in any file of the packet or on its page (X25)', not found, found[:5])
        one, unc = (sum(r['group'] == g for r in H.values()) for g in ('one home', 'not clear'))
        want = [] if not H else [f"At {n(len(H))} of the permits in this packet a name is left out, because only the system side is named here: agencies, companies and facilities, and people EPA names together with them. "
                + (('It is' if len(H) == 1 else 'They are') + ' held for one home.' if not unc else (f"{n(one)} {'is' if one == 1 else 'are'} held for one home. " if one else '')
                   + f"At {n(unc) if len(H) > 1 else 'it'} EPA's file does not show whether the name is a private person's or a business's, so it is left out until that is known.")]
        self.same('names: report 01 says how many permits this touches, and why', re.findall(r"(?m)^- (At [\d,]+ of the permits in this packet a name is left out, .*?) The words \[name left out\] stand in its place", self.rep['01-record.md']), want)
        self.same('names: the list is a source of the packet, by its sha256', S['left_sha'] in {d['doc_id'] for d in self.docs}, bool(H))

    def prose(self):
        """The sentences between the tables: no trap, no number the key does not give, every line cited."""
        X = self.X
        traps = {'distinct_visits_with_industrial_user_visits', 'majors_visited_in_last_year_if_industrial_user_visits_were_counted'}       # wrong counts the key holds so that they can be caught
        clean = {**self.K, 'expected': {**X, 'visits': {k: v for k, v in X['visits'].items() if k not in traps}}}
        known = ints(clean) | {len(X['permits']['effective_but_end_date_passed']), len(self.F), len({k[1] for k in self.ords}), len({k[0] for k in self.ords}), len(self.ords), sum(X[g]['federal_orders']['systems_checked'] for g in ('own_program', 'epa_listed', 'epa_tied')),
                                 sum(X[g]['federal_orders']['pairs_dated_before_every_listed_violation_began'] for g in ('own_program', 'epa_listed', 'epa_tied')), sum(X[g]['federal_orders']['pairs_dated_on_or_after_the_first_listed_violation_began'] for g in ('own_program', 'epa_listed', 'epa_tied')),
                                 X['epa_listed']['systems'] - 0, X['epa_tied']['systems'] - X['epa_tied'].get('state_served_blank', 0)}
        p = X['permits']
        for c in p['effective_continued_and_expired_by_issuer_code']:
            known.add(p['continued_by_issuer_code'].get(c, 0) + p['marked_expired']['by_issuer_code'].get(c, 0))
        c5, others = X['sanitary_surveys']['own_program']['CWS'], [X['sanitary_surveys']['own_program'][t] for t in ('NTNCWS', 'TNCWS')]
        known |= {p['continued'] + p['marked_expired']['permits'], c5['systems'] - c5['in_five_years'], sum(x['systems'] for x in others), sum(x['in_five_years'] for x in others)}        # the only sums F11 and F12 make
        known |= {len(f['record_ids']) for f in self.F}
        known |= {40, 180, 2014, 2024, 2025, 2026, 14, 122, 33, 42, 1342, 11}                         # dates, the backlog rule, section numbers, and the key's own words in the gaps
        self.known = {float(x) for x in known if isinstance(x, (int, float))}
        texts = {x: t for x, t in self.rep.items()}
        texts['01-record.md'] = texts['01-record.md'].split('\n## Sources')[0]
        self.scan('reports', '\n'.join(texts.values()).split('\n'))
        bad = [l[:80] for t in self.rep.values() for l in t.split('\n') if l.strip() and not l.startswith('#') and not re.fullmatch(r'[|\s-]+', l) and not (l.startswith('_') and l.endswith('_') and '[' not in l) and not re.search(r'\[[QRLFDG]:', l)]
        self.put('reports: every line carries a citation', not bad, bad[:2])
        for wrong in ([f"{self.the}'s drinking water program"] if self.epa_runs else []) + ([f"{self.the}'s permitting authority"] if 'ST6' not in p['effective_continued_and_expired_by_issuer_code'] else []):
            self.put(f'trap X11: "{wrong}" is nowhere, because EPA holds that duty', wrong not in ''.join(self.rep.values()) + json.dumps(self.man['cover']), '')
        if self.K['state_issued_records_differ_from_epa_report']:
            self.put('trap U05: no percentage is a headline where the two counts are far apart', not re.search(r'\d%', self.rep['00-synopsis.md'] + json.dumps(self.man['cover']) + (next((f['statement'] + f['title'] for f in self.F if f['key_item'] == 'F01'), ''))), '')

    def scan(self, where, lines):
        text = [CODE.sub('', l) for l in lines]
        contact = [m.group(0) for l in lines for m in re.finditer(r'[\w.+-]+@[\w-]+\.\w+|\(\d{3}\) ?\d{3}-\d{4}|(?<![\d-])\d{3}-\d{3}-\d{4}(?!\d)', l)]
        self.put(f'trap X12: no e-mail or phone number in the {where}', not contact, contact[:3])
        prose = [re.sub(r'"[^"]*"', ' ', l) for l in text if not l.startswith('|')]
        prose = [l for l in prose if not re.match(r'- \d\d-\d{4}-\d{4}:', l)]
        hits = []
        for l in prose:
            low = l
            for s in OK_SENTENCES:
                low = re.sub(re.escape(s), ' ', low, flags=re.I)
            hits += [f'{x}: {m.group(0)}' for x, pat in MUST_NOT for m in [re.search(pat, low, re.I)] if m]
        self.put(f'traps: none of the words the key rules out is in the {where}', not hits, hits[:4])
        stray = []
        for l in prose:
            l = l.replace('The first 12 characters of an ID are printed', ' ')          # the reading guide, not a claim
            l = re.sub(r'https?://\S+|40 CFR [\d.()a-z]+|\d+ U\.S\.C\. [\w().-]+|[A-Z_]+\.(csv|json)|EPA Regions? \d+(, \d+)*( and \d+)?|(version|report|Report) \d[\d.]*', ' ', l)
            for w in self.S['rule_names']:
                l = l.replace(w, ' ')
            stray += [f'{x:g} in {l.strip()[:70]}' for x in numbers(l) if x not in self.known and x > 9]
        self.put(f'numbers: no sentence in the {where} holds a number the key does not give', not stray, stray[:3])

    def page(self):
        if not self.pages:
            return
        raw = open(self.pages, encoding='utf-8').read()
        seen = visible(raw)
        body = squash(seen)
        strip = lambda t: '\n'.join(re.sub(r'^(#+ |- |_(?=.*_$))', '', l).rstrip('_') if not l.startswith('|') else l for l in t.split('\n') if not re.fullmatch(r'\|[|\s-]+', l))
        for x in list(self.rep)[1:]:
            self.put(f'page: {x} is printed whole, in order, nothing changed', squash(strip(self.rep[x])) in body, '')
        self.put('page: the synopsis is printed whole, without its codes', squash(strip(CODE.sub('', self.rep['00-synopsis.md']))) in body, '')
        self.put('page: the cover carries the sealed cover text, the seal and every gap', all(squash(s) in body for s in [self.man['cover']['what'], self.meta['seal'], *self.man['cover']['short'], *self.man['cover']['who'], *(g['required_item'] for g in self.G)]), '')
        size = sum(len(squash(strip(t))) for x, t in self.rep.items() if x[:2] != '00')
        front = re.sub(r'(?s)<h1>Report 01.*', '', raw)
        self.put('page: nothing is added after the reports', body.endswith(squash(strip(self.rep[list(self.rep)[-1]]))) and len(body) - size - len(squash(strip(CODE.sub('', self.rep['00-synopsis.md'])))) < 12000, '')
        self.scan('front pages', [visible(x) for x in re.split(r'</(?:p|li|td|th|h1|h2|h3|div)>', front)])


def shared(facts_path, kd, pin):
    F = json.load(open(facts_path, encoding='utf-8'))
    S = {'key': json.load(open(os.path.join(kd, KEYFILE), encoding='utf-8')), 'national': dict(reversed(l.split()) for l in open(os.path.join(kd, 'national_csv_sha256.txt'))), 'pins': dict(reversed(l.split()) for l in open(os.path.join(kd, 'pinned_documents_sha256.txt')))}
    for x, a in S['key']['annexes'].items():
        if sha_file(os.path.join(kd, x)) != a['sha256']:
            raise SystemExit('annex is not the one the key names: ' + x)
    S['runs'], S['orders'], S['vios'] = annexes(kd); S['newer'] = newer(kd)
    S['left'] = {r['permit']: r for r in tsv(os.path.join(kd, LEFT))}; S['left_sha'] = sha_file(os.path.join(kd, LEFT))
    g = lambda x: F[x + '.csv']['rows']
    S.update(permits=g('ICIS_PERMITS'), facilities=g('ICIS_FACILITIES'), systems=g('SDWA_PUB_WATER_SYSTEMS'), geo=g('SDWA_GEOGRAPHIC_AREAS'), violations=g('SDWA_VIOLATIONS_ENFORCEMENT'), pn=g('SDWA_PN_VIOLATION_ASSOC'), registry=g('SDWA_SYSTEM_SEARCH'), visits=g('NPDES_INSPECTIONS'), actions=g('NPDES_FORMAL_ENFORCEMENT_ACTIONS'), surveys=g('SDWA_SITE_VISITS'),
             cases={r['CASE_NUMBER']: r for r in g('CASE_ENFORCEMENTS')}, at={(r['REGISTRY_ID'], r['ACTIVITY_ID']): r['FACILITY_NAME'] for r in g('CASE_FACILITIES')})
    # EPA's own names at the listed permits are kept aside to look for, and the marker takes their place in what every record and row must say
    S['left_out'] = {}
    for p, h in S['left'].items():
        for rows, col, flag in ((S['permits'], 'PERMIT_NAME', 'holder_name_left_out'), (S['facilities'], 'FACILITY_NAME', 'facility_name_left_out')):
            if h[flag] == '1':
                S['left_out'].setdefault(p, []).append(flat(rows[p][col])); rows[p][col] = NAME_OUT
    S['left_systems'] = {r['system']: r for r in tsv(os.path.join(kd, LEFT_SYSTEMS))}; S['left_systems_sha'] = sha_file(os.path.join(kd, LEFT_SYSTEMS))
    S['system_left_out'] = collections.defaultdict(list)
    for p, h in S['left_systems'].items():
        for col, flag in SYSTEM_COLS:
            if h[flag] == '1':
                S['system_left_out'][p].append(flat(S['systems'][p][col])); S['systems'][p][col] = NAME_OUT
    S['kinds'], S['final'], S['words'] = collections.defaultdict(set), collections.defaultdict(set), collections.defaultdict(dict)
    for r in g('CASE_ENFORCEMENT_TYPE'): S['kinds'][r['ACTIVITY_ID']].add(r['ENF_TYPE_DESC'])
    for r in g('CASE_MILESTONES'): S['final'][r['ACTIVITY_ID']].update({iso(r['ACTUAL_DATE'])} - {''})
    S['kinds'], S['final'] = [{k: sorted(v) for k, v in S[x].items()} for x in ('kinds', 'final')]
    for t, c, d in g('SDWA_REF_CODE_VALUES'): S['words'][t][c] = d
    S['rule_names'] = sorted((flat(x) for x in S['words']['RULE_CODE'].values()), key=len, reverse=True)
    S['pintext'], S['region'] = {}, {}
    for rel in {q['source'] for q in S['key']['quotes']} | {'ref/npdes-state-individual-permit-backlog_0.pdf', 'ref/npdes-epa-existing-individual-permit-backlog.pdf'}:
        p = os.path.join(pin, rel)
        if sha_file(p) != S['pins'][rel]:
            raise SystemExit('pinned document changed: ' + rel)
        t = subprocess.run(['pdftotext', '-layout', p, '-'], capture_output=True, text=True, check=True).stdout if rel.endswith('.pdf') else \
            html.unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'(?s)<script.*?</script>|<style.*?</style>', ' ', open(p, encoding='utf-8', errors='replace').read())))
        S['pintext'][rel] = flat(t).translate(PLAIN)
    for m in re.finditer(r'(?<![\w.%])(\d{1,2}) ([A-Z]{2}) (?:[\d,]+ [\d,]+ [\d.]+%|- -)', S['pintext']['ref/npdes-epa-existing-individual-permit-backlog.pdf']):
        S['region'][m.group(2)] = m.group(1)
    S['region'].setdefault('NN', '9')
    return S


def work(pl):
    return Place(pl, *CTX).run()


if __name__ == '__main__':
    if sys.argv[1] == 'facts':
        facts(*sys.argv[2:5]); sys.exit()
    a = sys.argv[2:]
    opt = lambda o: a[a.index(o) + 1] if o in a else None
    S = shared(*a[:3]); CTX = (S, a[3], opt('--pages'), opt('--replay'))
    places = opt('--places').split(',') if opt('--places') else sorted(S['key']['jurisdictions'])
    with multiprocessing.get_context('fork').Pool(4) as pool:
        rows = [r for rs in pool.imap(work, places) for r in rs]
    bad = [r for r in rows if not r['pass']]
    if opt('--json'):
        json.dump({'key': KEYFILE, 'places': len(places), 'items': len(rows), 'passed': len(rows) - len(bad), 'rows': rows}, open(opt('--json'), 'w'), indent=1)
    for r in bad[:60]:
        print('FAIL', r['place'], r['item'], '|', r['detail'])
    print(f'{len(rows) - len(bad)} of {len(rows)} items pass at {len(places)} places')
    sys.exit(bool(bad))
