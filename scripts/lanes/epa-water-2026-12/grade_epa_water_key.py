#!/usr/bin/env python3
"""Grade a sealed EPA water bundle and its two readable editions against the answer key.

The key was written before the builder. This grader reads the key file, the bundle, the two rendered HTML editions and the
pinned public inputs. It imports nothing from the builder or the renderer. Where it can, it recounts from the pinned inputs
or from the bundle's own records instead of trusting a number the bundle states about itself.

Usage: python3 -I grade_epa_water_key.py <key.json> <bundle_dir> --inputs <pinned inputs dir> --public <public.html> --admin <admin.html>
                                         [--replay <second build dir>] [--json <out.json>]
Exit 0 when every item passes, 1 otherwise. Needs poppler (pdftotext) for the EPA report PDFs.
"""
import functools, argparse, collections, csv, hashlib, html, json, os, re, subprocess, sys

ap = argparse.ArgumentParser()
ap.add_argument('key'); ap.add_argument('bundle'); ap.add_argument('--inputs', required=True)
ap.add_argument('--public', required=True); ap.add_argument('--admin', required=True)
ap.add_argument('--replay'); ap.add_argument('--json')
a = ap.parse_args()
csv.field_size_limit(1 << 30)
KEY = json.load(open(a.key, encoding='utf-8'))
B = a.bundle
J = lambda p: json.load(open(os.path.join(B, p), encoding='utf-8'))
man, records, findings, quotes, law, gaps, slim = J('manifest.json'), J('data/records.json'), J('data/findings.json'), J('data/quotes.json'), J('data/law.json'), J('data/gaps.json'), J('data/slim_index.json')
REP = {r: open(os.path.join(B, 'report', r), encoding='utf-8').read() for r in ('00-synopsis.md', '01-record.md', '02-findings.md', '03-gaps-and-conflicts.md', '04-findings-packet.md')}
STATE = KEY['scope']['state']
rows = []


def put(item, ok, detail=''):
    rows.append({'item': item, 'pass': bool(ok), 'detail': str(detail)[:400]})


def visible(path):
    t = open(path, encoding='utf-8').read()
    t = re.sub(r'<style.*?</style>|<script.*?</script>', ' ', t, flags=re.S)
    # a table row is one line, cells divided by a bar, as in the sealed reports: a cell is never read apart from its row
    t = re.sub(r'<tr[^>]*>', '| ', t)
    t = re.sub(r'</(td|th)>', ' | ', t)
    t = re.sub(r'</(p|li|tr|h1|h2|h3|div|table|ul|pre)>', '\n', t)
    return html.unescape(re.sub(r'<[^>]+>', ' ', t))


PUB, ADM = visible(a.public), visible(a.admin)
flat = lambda s: ' '.join(s.split())
PLAIN = str.maketrans({'\u2019': "'", '\u2018': "'", '\u201c': '"', '\u201d': '"'})
low1 = lambda s: flat(s).translate(PLAIN).lower()
ALLMD = '\n'.join(REP.values())
TEXTS = {'reports': ALLMD, 'public edition': PUB, 'admin edition': ADM}
LINES = {k: [l for l in v.split('\n') if l.strip()] for k, v in TEXTS.items()}
is_row = lambda l: l.lstrip().startswith('|')


def rows_in_tables(text):
    """Every table row with the header row of its own table: (row, header). A row is read with its own table's header and no other line."""
    out, head = [], None
    for l in text.split('\n'):
        if is_row(l):
            if head is None:
                head = l
            elif not re.fullmatch(r'[\s|:-]+', l):
                out.append((l, head))
        elif l.strip():
            head = None
    return out


def tables(text):
    """The tables of a text, each as its list of body rows."""
    out, cur, head = [], [], None
    for l in text.split('\n') + ['.']:
        if is_row(l):
            if head is None:
                head = l
            elif not re.fullmatch(r'[\s|:-]+', l):
                cur.append(l)
        elif l.strip():
            if head is not None:
                out.append(cur)
            cur, head = [], None
    return out
pinned = lambda *p: os.path.join(a.inputs, *p)


def source_text(rel):
    p = pinned(rel)
    if rel.endswith('.pdf'):
        t = subprocess.run(['pdftotext', '-layout', p, '-'], capture_output=True, text=True, check=True).stdout
    else:
        t = open(p, encoding='utf-8', errors='replace').read()
        t = re.sub(r'<script.*?</script>|<style.*?</style>', ' ', t, flags=re.S)
        t = html.unescape(re.sub(r'<[^>]+>', ' ', t))
    return flat(t).translate(PLAIN)


# 1. totals: every field the key states equals the bundle's total; the bundle may hold more ---------------------------
T = {t['id']: t['value'] for t in man['totals']}
DESCRIPTIVE = {'note', 'rule', 'definition', 'edition', 'owner_type_note', 'listed_systems_file', 'listed_systems_sha256', 'epa_region_10_primacy_type',
               'wrong_counts_if_the_quarter_were_read_as_a_calendar_quarter'}      # the last is a trap value (X28): the bundle must not print it


def subset(k, v, path):
    """Every value the key gives is in the bundle's value; returns the list of paths that differ."""
    if isinstance(k, dict):
        if not isinstance(v, dict):
            return [path]
        out = []
        for f, kv in k.items():
            if f in DESCRIPTIVE:
                continue
            out += subset(kv, v.get(f, '<absent>'), path + '.' + f)
        return out
    if isinstance(k, list) and k and isinstance(k[0], dict):
        if not isinstance(v, list) or len(v) != len(k):
            return [path + ' (list length)']
        return [x for i, (kk, vv) in enumerate(zip(k, v)) for x in subset(kk, vv, f'{path}[{i}]')]
    return [] if k == v else [path]


for kid, kv in KEY['expected_totals'].items():
    tid = kid.split('_')[0]
    diffs = subset(kv, T.get(tid, '<absent>'), tid) if not isinstance(kv, list) else subset(kv, T.get(tid), tid)
    put(f'total {kid}', not diffs, 'all key fields equal' if not diffs else 'differs at ' + ', '.join(diffs[:6]))
d9k, d9 = KEY['expected_totals']['D09_epa_region_10_systems'], T.get('D09', {})
tsv = '\t'.join(d9.get('listed_systems_columns', [])) + '\n' + ''.join('\t'.join(r) + '\n' for r in d9.get('listed_systems', []))
put('total D09 listed systems: the bundle\'s list is the key\'s annex, byte for byte', hashlib.sha256(tsv.encode()).hexdigest() == d9k['listed_systems_sha256'],
    f"{len(d9.get('listed_systems', []))} rows")

# 2. recounts from the pinned inputs, with this grader's own code ----------------------------------------------------------
def read(name):
    with open(pinned(STATE, name), newline='', encoding='utf-8') as fh:
        return list(csv.DictReader(fh))


PERM = [r for r in read(f'ICIS_PERMITS_{STATE}.csv') if r['VERSION_NMBR'] == '0' and r['PERMIT_TYPE_CODE'] == 'NPD']
FACS = {r['NPDES_ID']: r for r in read(f'ICIS_FACILITIES_{STATE}.csv')}
SYSF = {r['PWSID']: r for r in read(f'SDWA_PUB_WATER_SYSTEMS_{STATE}.csv')}
d12k = KEY['expected_totals'].get('D12_not_listed_as_serving_the_state')      # key v0.5: EPA-run systems the file does not list as serving the state
UNLF = {r['PWSID']: r for r in read(f'SDWA_PUB_WATER_SYSTEMS_{STATE}_UNLISTED.csv')} if d12k else {}
ALLF = {**SYSF, **UNLF}
# key v0.7: EPA's own names at the listed systems are kept aside to look for, and the marker takes their place in what every record and row must say
LO = KEY.get('names_left_out', {'systems': [], 'columns': [], 'in_its_place': ''})
LEFT_NAMES = {p: [' '.join(ALLF[p][c].split()) for c in LO['columns'] if ALLF[p][c].strip()] for p in LO['systems']}
for p in LO['systems']:
    ALLF[p].update({c: LO['in_its_place'] for c in LO['columns'] if ALLF[p][c].strip()})
ADC_IDS = sorted(r['EXTERNAL_PERMIT_NMBR'] for r in PERM if r['PERMIT_STATUS_CODE'] == 'ADC')
TRB_IDS = [p for p in ADC_IDS if FACS[p]['FACILITY_TYPE_CODE'] == 'TRB']
OUT_IDS = sorted(r['EXTERNAL_PERMIT_NMBR'] for r in PERM if FACS[r['EXTERNAL_PERMIT_NMBR']]['STATE_CODE'] != STATE)
REG_IDS = sorted(p for p, r in SYSF.items() if r['PRIMACY_AGENCY_CODE'] != STATE)
ST_ACTIVE = sorted(p for p, r in SYSF.items() if r['PRIMACY_AGENCY_CODE'] == STATE and r['PWS_ACTIVITY_CODE'] == 'A')
by_stream = collections.defaultdict(list)
for r in records:
    by_stream[r['stream']].append(r)
P_REC = {r['fields']['EXTERNAL_PERMIT_NMBR']: r for r in by_stream['epa_icis_npdes_individual_permit']}
S_REC = {r['fields']['PWSID']: r for r in by_stream['epa_sdwis_public_water_system']}
V_REC = by_stream['epa_sdwis_health_based_violation_open_status']
put('records: one per individual permit in EPA\'s file', sorted(P_REC) == sorted(r['EXTERNAL_PERMIT_NMBR'] for r in PERM), f'{len(P_REC)} records, {len(PERM)} in the pinned file')
put('records: each permit record repeats EPA\'s row', all(P_REC[r['EXTERNAL_PERMIT_NMBR']]['fields'].get(c) == r[c] for r in PERM for c in ('PERMIT_STATUS_CODE', 'EXPIRATION_DATE', 'PERMIT_NAME', 'AGENCY_TYPE_CODE', 'MAJOR_MINOR_STATUS_FLAG')),
    'status, end date, name, issuer code and major flag compared on every row')
put('records: every active state-primacy system and every Region 10 system has one, and every system EPA does not list as serving the state', sorted(S_REC) == sorted(ST_ACTIVE + REG_IDS + list(UNLF)), f'{len(S_REC)} records; {len(ST_ACTIVE)} + {len(REG_IDS)} + {len(UNLF)} in the pinned files')
put('records: each water system record repeats EPA\'s row', all(p in ALLF and S_REC[p]['fields'].get(c) == ALLF[p][c] for p in S_REC for c in ('PWS_NAME', 'ORG_NAME', 'ADMIN_NAME', 'PRIMACY_AGENCY_CODE', 'OWNER_TYPE_CODE', 'POPULATION_SERVED_COUNT', 'ORG_NAME', 'ADMIN_NAME')),
    'name, primacy agency, owner type, population, organization and contact name compared on every row')

# 3. findings -----------------------------------------------------------------------------------------------------------
REC_BY_ID = {r['record_id']: r for r in records}
held = lambda ids: [r for r in ids if r in REC_BY_ID]      # the ones the bundle holds; the ones it does not are an item of their own
FK = {f.get('key_item'): f for f in findings}
LAW_BY_Q = {x['quote_id']: x['cite'] for x in law}
Q_BY_ID = {q['quote_id']: q for q in quotes}


def section(title):
    """The finding's own part of report 02: from its heading to the next '## ' heading."""
    m = re.search(r'^## ' + re.escape(title) + r'\s*$', REP['02-findings.md'], flags=re.M)
    if not m:
        return ''
    rest = REP['02-findings.md'][m.end():]
    n = re.search(r'^## ', rest, flags=re.M)
    return rest[:n.start()] if n else rest


key_form = lambda s: s[0].upper() + s[1:] + ('' if s.endswith('.') else '.')
SEC = {}
for kf in KEY['expected_findings']:
    k, f = kf['id'], FK.get(kf['id'])
    if not f:
        put(f'finding {k}: present', False, 'no finding carries this key item'); continue
    SEC[k] = section(kf['title'])
    put(f'finding {k}: title, duty-holder and edition as the key words them', f.get('title') == kf['title'] and f.get('duty_holder') == kf['duty_holder'] and f.get('visibility') == kf['edition'],
        f"{f.get('title')!r}; {f.get('visibility')}")
    put(f'finding {k}: facts', f.get('facts') == kf['facts'], 'equal' if f.get('facts') == kf['facts'] else f"key {kf['facts']} bundle {f.get('facts')}")
    put(f'finding {k}: the key\'s sentences are carried word for word', f.get('reading_notes') == kf['must_say'], f"{len(kf['must_say'])} sentences")
    for where, text in (('report 02', SEC[k]), ('public edition', PUB), ('admin edition', ADM)):
        miss = [s for s in kf['must_say'] if low1(key_form(s)) not in low1(text)]
        put(f'finding {k}: the key\'s sentences are printed in the {where}', not miss, 'all printed' if not miss else 'missing: ' + miss[0][:80])
    cites = {LAW_BY_Q.get(q, '?').split(', part')[0] for q in f.get('law_quote_ids', [])}
    miss = [c for c in kf['law'] if not any(x == c or x.startswith(c + '(') for x in cites)]
    put(f'finding {k}: law the key names is quoted with it', not miss, f"{sorted(cites)}" if not miss else f'missing {miss}')
    ents = {REC_BY_ID[r]['entity_id'] for r in f['record_ids'] if r in REC_BY_ID}
    put(f'finding {k}: stated count equals the distinct entities in its own records', f['count'] == len(ents) and len(f['record_ids']) > 1, f"{f['count']} stated, {len(ents)} entities, {len(f['record_ids'])} records")
    vals = [v for v in kf['facts'].values() if not isinstance(v, bool)]
    miss = [v for v in vals if (f'{v:,}' if isinstance(v, int) else str(v)) not in SEC[k] and str(v) not in SEC[k]]
    put(f'finding {k}: every fact the key gives is printed on its page', not miss, 'all printed' if not miss else f'not printed: {miss}')
    if 'law_caution' in kf:
        put(f'finding {k}: the key\'s caution on the law is carried and printed', f.get('law_caution') == kf['law_caution'] and flat(kf['law_caution']) in flat(SEC[k]) and low1(kf['law_caution']) in low1(PUB), 'carried')
fid = lambda k: FK[k]['record_ids'] if k in FK else []
perm_of = lambda ids: sorted(REC_BY_ID[r]['fields']['EXTERNAL_PERMIT_NMBR'] for r in held(ids) if REC_BY_ID[r]['stream'] == 'epa_icis_npdes_individual_permit')
lost = sorted(f"{f['key_item']} {r}" for f in findings for r in f['record_ids'] if r not in REC_BY_ID)
put('findings: every record a finding cites is in the bundle', not lost, lost[:3])
put('finding F01: its records are exactly the continued permits in the pinned file', perm_of(fid('F01')) == ADC_IDS, f'{len(ADC_IDS)} continued permits')
put('finding F03: its records are exactly the EPA-issued continued permits', perm_of(fid('F03')) == sorted(r['EXTERNAL_PERMIT_NMBR'] for r in PERM if r['PERMIT_STATUS_CODE'] == 'ADC' and r['AGENCY_TYPE_CODE'] == 'EP6'), '')
vkey = lambda r: (r['fields']['PWSID'], r['fields']['VIOLATION_ID'])
# the violations again, from EPA's own file and not from the bundle: health-based, Unaddressed or Addressed, at an active system
EPA_V, EPA_ACT = {}, collections.defaultdict(set)
for part in ('',) + (('_UNLISTED',) if d12k else ()):
    with open(pinned(STATE, f'SDWA_VIOLATIONS_ENFORCEMENT_{STATE}{part}.csv'), newline='', encoding='utf-8') as fh:
        for r in csv.DictReader(fh):
            if r['VIOLATION_STATUS'] in ('Unaddressed', 'Addressed') and r['IS_HEALTH_BASED_IND'] == 'Y' and r['PWSID'] in ALLF and ALLF[r['PWSID']]['PWS_ACTIVITY_CODE'] == 'A':
                EPA_V[(r['PWSID'], r['VIOLATION_ID'])] = r
                if r['ENFORCEMENT_ID']:
                    EPA_ACT[(r['PWSID'], r['VIOLATION_ID'])].add((r['ENFORCEMENT_DATE'], r['ENFORCEMENT_ID'], r['ENFORCEMENT_ACTION_TYPE_CODE'], r['ENF_ACTION_CATEGORY']))
EPA_PN = collections.defaultdict(set)
for r in read(f'SDWA_PN_VIOLATION_ASSOC_{STATE}.csv') + (read(f'SDWA_PN_VIOLATION_ASSOC_{STATE}_UNLISTED.csv') if d12k else []):
    EPA_PN[(r['PWSID'], r['RELATED_VIOLATION_ID'])].add(r['PN_VIOLATION_ID'])
iso = lambda d_: f'{d_[6:]}-{d_[:2]}-{d_[3:5]}' if d_ else ''
put("violations: one record per violation of that kind in EPA's file, no more and no fewer", sorted(vkey(r) for r in V_REC) == sorted(EPA_V), f'{len(EPA_V)} violations')
bad = sorted(vkey(r) for r in V_REC if vkey(r) in EPA_V and any(v != EPA_V[vkey(r)][c] for c, v in r['fields'].items() if c in EPA_V[vkey(r)]))
put("violations: each record repeats EPA's row, dates and rule codes included", not bad, bad[:3])
bad = []
for r in V_REC:
    k_, f_ = vkey(r), r['fields']
    formal = [iso(a[0]) for a in EPA_ACT[k_] if a[3] == 'Formal']
    said = 'no formal action is linked' if not formal else 'yes' if k_ in EPA_V and all(x < iso(EPA_V[k_]['COMPL_PER_BEGIN_DATE']) for x in formal) else 'no'
    if ({tuple(a) for a in next(v for c, v in f_.items() if c.startswith('Linked Enforcement Actions'))} != EPA_ACT[k_] or set(next(v for c, v in f_.items() if c.startswith('Linked Public Notice'))) != EPA_PN[k_]
            or f_['Every Linked Formal Action Is Dated Before The Period Began'] != said):
        bad.append(k_)
put("violations: the enforcement actions, public notices and date order are the ones in EPA's file", not bad, bad[:3])
group_of = lambda p: 'unlisted' if p in UNLF else 'state' if SYSF[p]['PRIMACY_AGENCY_CODE'] == STATE else 'region'
PAGES = (('F05', 'Unaddressed', 'state'), ('F06', 'Addressed', 'state'), ('F08', 'Unaddressed', 'region')) + ((('F09', 'Unaddressed', 'unlisted'),) if d12k else ())
for k, st, grp_ in PAGES:
    bad = [k_ for k_, r in EPA_V.items() if r['VIOLATION_STATUS'] == st and group_of(k_[0]) == grp_
           and not any(l.startswith(f'| {k_[0]} | {k_[1]} |') and iso(r['COMPL_PER_BEGIN_DATE']) in l for l in SEC.get(k, '').split('\n'))]
    put(f"violations: {k}'s page prints each one with its ID and the date its period began, as EPA's file has them", not bad, bad[:3])
for k, st, grp_ in PAGES:
    mine = sorted(vkey(REC_BY_ID[r]) for r in held(fid(k)) if REC_BY_ID[r]['stream'] == 'epa_sdwis_health_based_violation_open_status')
    want = sorted(k_ for k_, r in EPA_V.items() if r['VIOLATION_STATUS'] == st and group_of(k_[0]) == grp_)
    put(f'finding {k}: its violation records are exactly those of that status and primacy', mine == want and len(mine) == KEY['expected_findings'][int(k[1:]) - 1]['facts'].get('violations', KEY['expected_findings'][int(k[1:]) - 1]['facts'].get('active_unaddressed_health_based')), f'{len(mine)} violations')

# 4. law and EPA definitions: quoted in the bundle, and found in the pinned source the key names ------------------------------
QTEXT = {low1(q['quote_text']) for q in quotes}
LAWTEXT = collections.defaultdict(set)
for x in law:
    LAWTEXT[x['cite'].split(', part')[0]].add(low1(Q_BY_ID[x['quote_id']]['quote_text']))
for cite, e in KEY['expected_law'].items():
    for qt in e['quotes']:
        put(f'law {cite}: quoted in the bundle under that cite: {qt[:50]}', low1(qt) in LAWTEXT.get(cite, set()), '')
        put(f'law {cite}: found in the pinned source: {qt[:50]}', flat(qt) in source_text(e['source']), e['source'])
        put(f'law {cite}: printed in the public edition: {qt[:50]}', low1(qt) in low1(PUB), '')
for name, e in KEY['expected_definitions_from_epa'].items():
    for qt in e['quotes']:
        put(f'EPA definition {name}: quoted in the bundle: {qt[:50]}', low1(qt) in QTEXT, '')
        put(f'EPA definition {name}: found in the pinned source: {qt[:50]}', flat(qt) in source_text(e['source']), e['source'])
        put(f'EPA definition {name}: printed in the public edition: {qt[:50]}', low1(qt) in low1(PUB), '')
put('every law row\'s quote is in a pinned file of the bundle', all(Q_BY_ID[x['quote_id']]['doc_id'] in {d['doc_id'] for d in J('data/documents.json')} for x in law), f'{len(law)} law rows')
for r in KEY['references_checked'][:2]:
    w = r['washington']
    line = f"{w['universe']} {w['backlogged']} {w['percent']}"
    put(f"reference {r['id']}: EPA's report line is carried as a quoted record and printed", any(line in q['quote_text'] for q in quotes) and line in flat(REP['01-record.md']), line)

# 5. gaps ------------------------------------------------------------------------------------------------------------------
GI = {g['required_item'] for g in gaps}
for g in KEY['expected_gaps_must_name']:
    put(f"gap {g['id']}: named as the key words it, in the bundle, report 03 and both editions", g['gap'] in GI and g['gap'] in REP['03-gaps-and-conflicts.md'] and low1(g['gap']) in low1(PUB) and low1(g['gap']) in low1(ADM), g['gap'][:70])
put('every gap says what it holds back', all(g.get('blocks') for g in gaps), f'{len(gaps)} gaps')

# 6. cover, editions, synopsis ------------------------------------------------------------------------------------------------
cover = PUB.split('What is missing')[0]
put('cover: the key\'s title', KEY['cover_page']['title'] in cover and REP['00-synopsis.md'].startswith('# ' + KEY['cover_page']['title']), KEY['cover_page']['title'])
permits_as_of = KEY['as_of']['permits'].split(' ')[0]
put('cover: the two as-of dates', permits_as_of in cover and '2026 third quarter' in cover and 'no figure combines them' in cover, '')
put('cover: EPA\'s files are the national copy', 'national copy' in cover, '')
put('cover: tribal-marked permits and systems are listed as EPA\'s file names them', re.search(r"EPA marks as tribal are listed like every other, by ID and name as EPA's file prints them", flat(cover)) is not None, '')
put('cover: a continued permit is in effect and enforceable', 'A continued permit remains in effect and enforceable' in flat(cover), '')
p5 = KEY['expected_totals']['P05_continued_by_issuer']['by_issuer_code']
put('cover: state-issued and EPA-issued counts the right way round', f"{p5['ST6']} issued by the state and {p5['EP6']} by EPA" in flat(cover), f"{p5['ST6']} state, {p5['EP6']} EPA")
put('editions: both rendered, one marked public and one admin', 'Public edition' in PUB and 'Admin edition' in ADM, '')
strip_ed = lambda t: re.sub(r'(Public|Admin|public|admin) edition\.?', '', re.sub(r'(Public|Admin) edition\. [^\n]*', '', t))
put('editions: nothing is admin, so the two editions print the same pages', not any(x.get('visibility') == 'admin' for x in findings + quotes + J('data/records_spine.json') + J('data/spine.json')) and flat(strip_ed(PUB)) == flat(strip_ed(ADM)), '')
put('the readable edition opens with the plain synopsis, right after the cover', PUB.find('At a glance') > 0 and PUB.find('At a glance') < PUB.find('How to read this, and how to check it') < PUB.find('Report 01: the record'), '')
put('synopsis: no code is printed in it, and every line of the sealed synopsis carries one', not re.search(r'\[[QRLFDGC]:', PUB[PUB.find('At a glance'):PUB.find('How to read this, and how to check it')])
    and all(re.search(r'\[[QRLFDGC]:', l) for l in REP['00-synopsis.md'].split('\n') if l.strip() and not l.startswith('#') and not (l.startswith('_') and l.endswith('_'))), '')
put('manifest names the key that is being graded', man.get('key') == os.path.basename(a.key), man.get('key'))

# 7. listing: nothing EPA marks as tribal is left out, and the named systems are named ------------------------------------------
f01, f03 = SEC.get('F01', ''), SEC.get('F03', '')
put('listing: every continued permit is on F01\'s page, tribal facility type included', all(f'| {p} |' in f01 for p in ADC_IDS), f'{len(ADC_IDS)} permits, {len(TRB_IDS)} at tribal facility type')
for e in KEY['expected_totals']['P05_continued_by_issuer']['tribal_facility_permits']:
    put(f"listing: {e['permit']} is on F03's page by number and name", re.search(r'\| ' + e['permit'] + r' \| ' + re.escape(e['permit_name']) + r' \|', f03) is not None and e['permit_name'] in PUB, e['permit_name'])
put('listing: the nine are the tribal-facility-type continued permits in the pinned file', sorted(e['permit'] for e in KEY['expected_totals']['P05_continued_by_issuer']['tribal_facility_permits']) == TRB_IDS, '')
put('listing: all Region 10 systems are in report 01, by ID and name', all(f"| {p} | {SYSF[p]['PWS_NAME']} |" in REP['01-record.md'] for p in REG_IDS), f'{len(REG_IDS)} systems')
put('listing: all Region 10 systems are in the public edition', all(p in PUB for p in REG_IDS), '')
f08 = SEC.get('F08', '')
for grp in ('unaddressed_health_based_active', 'addressed_health_based_active'):
    for e in d9k[grp]['by_system']:
        ok = re.search(r'\| ' + e['pwsid'] + r' \| ' + re.escape(e['name']) + r' \|', f08) is not None or (grp.startswith('addressed') and e['pwsid'] in f08 and e['name'] in f08)
        nrows = len(re.findall(r'^\| ' + e['pwsid'] + r' \| \w+ \| [^|]*\(\d+\) \|', f08, flags=re.M))
        put(f"named: {e['pwsid']} {e['name']} with its {e['violations']} violation rows", ok and nrows == e['violations'] and e['pwsid'] in PUB, f'{nrows} rows')
for k, tid in (('F05', 'D05_unaddressed_health_based_active'), ('F06', 'D06_addressed_health_based_active')):
    ids = KEY['expected_totals'][tid]['system_ids']
    put(f'named: the {len(ids)} state-primacy systems of {k}', all(f'| {p} | {SYSF[p]["PWS_NAME"]} |' in SEC.get(k, '') for p in ids), '')


def ascending(sec, pat):
    """Each table of the section, on its own: its first-column IDs never go down. At least one table must hold such IDs."""
    seen = 0
    for body in tables(sec):
        ids = [m.group(1) for m in (re.match(pat, l.strip()) for l in body) if m]
        if ids:
            seen += 1
            if ids != sorted(ids):
                return False
    return seen > 0


put('order: permit tables are in permit number order', all(ascending(SEC.get(k, ''), r'\| (' + STATE + r'[0-9A-Z]{7}) \|') for k in ('F01', 'F02', 'F03') + (('F10', 'F11') if 'P11_inspections' in KEY['expected_totals'] else ())), '')
put('order: system and violation tables are in system ID order', all(ascending(SEC.get(k, ''), r'\| ([0-9A-Z]{9}) \|') for k in [x[0] for x in PAGES] + (['F12'] if 'D13_sanitary_surveys' in KEY['expected_totals'] else [])), '')

# 7b. federal orders (key v0.4): recounted here from the pinned case files, then looked for on the page -------------------------
d11k = KEY['expected_totals'].get('D11_federal_orders')
if d11k:
    fid_of = {r['PWSID']: r['REGISTRY_ID'] for r in read(f'SDWA_SYSTEM_SEARCH_IDS_{STATE}.csv')}
    cases = {r['ACTIVITY_ID']: r for r in read(f'CASE_ENFORCEMENTS_{STATE}.csv')}
    dates = {r['ACTIVITY_ID']: '%s-%s-%s' % (r['ACTUAL_DATE'][6:], r['ACTUAL_DATE'][:2], r['ACTUAL_DATE'][3:5]) for r in read(f'CASE_MILESTONES_{STATE}.csv') if r['SUB_ACTIVITY_TYPE_DESC'] == 'Final Order Issued'}
    named = sorted(set(KEY['expected_totals']['D05_unaddressed_health_based_active']['system_ids']) | {e['pwsid'] for e in d9k['unaddressed_health_based_active']['by_system']})
    want = sorted((p, cases[r['ACTIVITY_ID']]['CASE_NUMBER'], dates.get(r['ACTIVITY_ID'])) for p in named for r in read(f'CASE_FACILITIES_{STATE}.csv') if r['REGISTRY_ID'] and r['REGISTRY_ID'] == fid_of[p])
    O_REC = by_stream['epa_federal_formal_order_at_water_system']
    put('orders: one record per system and federal case in the pinned files, no more and no fewer', sorted((r['fields']['PWSID'], r['fields']['CASE_NUMBER'], r['fields']['Final Order Issued Date']) for r in O_REC) == want
        and len(want) == d11k['system_and_order_pairs'], f'{len(want)} pairs')
    by_no = {c['CASE_NUMBER']: c for c in cases.values()}
    put('orders: each record repeats EPA\'s case row', all(r['fields'][c] == by_no[r['fields']['CASE_NUMBER']][c] for r in O_REC for c in ('CASE_NAME', 'ACTIVITY_STATUS_DESC', 'ACTIVITY_STATUS_DATE', 'ENF_SUMMARY_TEXT')), '')
    for kf, prim in (('F05', True), ('F08', False)):
        mine = sorted((REC_BY_ID[r]['fields']['PWSID'], REC_BY_ID[r]['fields']['CASE_NUMBER']) for r in held(fid(kf)) if REC_BY_ID[r]['stream'] == 'epa_federal_formal_order_at_water_system')
        put(f'orders: {kf} carries exactly its own systems\' orders', mine == sorted((p, c) for p, c, _ in want if (SYSF[p]['PRIMACY_AGENCY_CODE'] == STATE) == prim), f'{len(mine)} pairs')
        got = re.findall(r'^\| ([0-9A-Z]{9}) \| [^|]+ \| (\d\d-\d{4}-\d{4}) \|', SEC.get(kf, ''), flags=re.M)
        put(f'orders: {kf}\'s page prints one row per pair and no other', sorted(got) == mine, f'{len(got)} rows')
    for e in d11k['by_system']:
        kf = 'F05' if e['primacy'] == STATE else 'F08'
        for o in e['orders']:
            row = [l for l in SEC.get(kf, '').split('\n') if l.startswith(f"| {e['pwsid']} | {e['name']} | {o['case_number']} | {o['final_order_date']} | {o['case_status']} |")]
            words = d11k['epa_words_on_each_order'][o['case_number']]
            tail_ = f"| from {e['earliest_listed_period_begin']} | {'yes' if o['drinking_water_file_has_a_formal_action_of_that_date_at_the_system'] else 'no'} |"
            put(f"orders: {e['name']} {o['case_number']} is printed with its date, status, EPA's words and the later violations", len(row) == 1 and all(f'"{w}"' in row[0] for w in words) and tail_ in row[0]
                and all(flat(w) in flat(by_no[o['case_number']]['ENF_SUMMARY_TEXT']) for w in words), f'{len(row)} row')
            pr = [flat(l) for l in LINES['public edition'] if is_row(l) and e['pwsid'] in l and o['case_number'] in l]
            put(f"orders: {e['name']} {o['case_number']} is in the public edition with EPA's words", len(pr) == 1 and all(low1(w) in low1(pr[0]) for w in words) and o['final_order_date'] in pr[0], f'{len(pr)} row')
    put('orders: the synopsis says EPA\'s case file holds them', re.search(rf"formal orders at {d11k['systems_with_an_order']} of the {d11k['systems_checked']} systems (named here|counted above)", REP['00-synopsis.md']) is not None, '')

# 7c. systems EPA's file does not list as serving the state (key v0.5): recounted here from the pinned files, then looked for on the page
if d12k:
    words = {r['VALUE_CODE']: r['VALUE_DESCRIPTION'] for r in read('SDWA_REF_CODE_VALUES.csv') if r['VALUE_TYPE'] == 'TRIBAL_CODE'}
    tribe_of, served_by = collections.defaultdict(set), collections.defaultdict(set)
    for r in read(f'SDWA_GEOGRAPHIC_AREAS_{STATE}_UNLISTED.csv'):
        tribe_of[r['PWSID']] |= {r['TRIBAL_CODE']} - {''}
        served_by[r['PWSID']] |= {r['STATE_SERVED']} - {''}
    full = {'WA': 'Washington'}[STATE]
    tie = {p: 'tribe code' if any(full in words[c] for c in tribe_of[p]) else 'ID number only' for p in UNLF}
    put('unlisted: none of them is also in the first list, and none lists the state', not set(UNLF) & set(SYSF) and not any(STATE in v for v in served_by.values()), f'{len(UNLF)} systems')
    bad = [p for p in UNLF if p in S_REC and (S_REC[p]['fields'].get('Tied To The State By') != tie[p] or S_REC[p]['fields'].get('STATE_SERVED') != sorted(served_by[p])
                                            or S_REC[p]['fields'].get('TRIBAL_CODE') != [f'{c}: {words[c]}' for c in sorted(tribe_of[p])])]
    put("unlisted: each record gives the state, the tribe code and what ties it to the state, as EPA's file has them", not bad, bad[:3])
    sec1 = REP['01-record.md'].split(f"file does not list as serving {full}\n", 1)[-1].split('\n## ')[0]
    f09, act_ids = SEC.get('F09', '').split('### The latest complete sanitary survey')[0], sorted(p for p, r in UNLF.items() if r['PWS_ACTIVITY_CODE'] == 'A')
    row_of = lambda text, p: [l for l in text.split('\n') if l.startswith(f"| {p} | {UNLF[p]['PWS_NAME']} |")]
    good = lambda l, p: f'| {tie[p]} |' in l and all(words[c] in l for c in tribe_of[p]) and (bool(served_by[p]) or '| (blank) |' in l)
    bad = [p for p in UNLF if len(row_of(sec1, p)) != 1 or not good(row_of(sec1, p)[0], p)]
    put('unlisted: every one is in report 01 under its own heading, with what ties it to the state', not bad, bad[:3])
    bad = [p for p in act_ids if len(row_of(f09, p)) != 1 or not good(row_of(f09, p)[0], p)]
    put("unlisted: every active one is on F09's page, with what ties it to the state", not bad and len(act_ids) == d12k['by_activity']['A'], bad[:3])
    bad = [p for p in UNLF if not any(p in l and f'| {tie[p]} |' in ' '.join(l.split()) for l in LINES['public edition'] if is_row(l))]
    put('unlisted: every one is in the public edition, with what ties it to the state', not bad, bad[:3])
    put("unlisted: none is in the first list, on F08's page or in D09", not any(p in SEC.get('F08', '') for p in UNLF) and not {r[0] for r in d9['listed_systems']} & set(UNLF), '')
    put('unlisted: F09 holds the active ones and no other system', sorted({REC_BY_ID[r]['fields']['PWSID'] for r in held(fid('F09'))}) == act_ids, '')

# 7d. visits, formal actions and sanitary surveys (key v0.6): recounted here from the pinned files, then looked for on the pages ------
p11k, p12k, d13k = (KEY['expected_totals'].get(x) for x in ('P11_inspections', 'P12_formal_actions', 'D13_sanitary_surveys'))
if p11k:
    put('cover: a blank in EPA\'s file is not proof that nobody went', "A blank in EPA's file is not proof that nobody went" in flat(cover), '')
    put('cover: EPA\'s quarter is a fiscal quarter, April to June 2026', 'fiscal 2026 third quarter' in cover and 'April to June 2026' in flat(cover), '')
    put('no page prints the quarter without saying it is fiscal', not [l for ls in LINES.values() for l in ls if re.search(r'(?<!fiscal )2026 third quarter', l)], '')
    FORCE = {r['EXTERNAL_PERMIT_NMBR']: r for r in PERM if r['PERMIT_STATUS_CODE'] in ('ADC', 'EFF')}
    INSP, ACTS, SURV = collections.defaultdict(list), collections.defaultdict(list), collections.defaultdict(list)
    for r in read(f'NPDES_INSPECTIONS_{STATE}.csv'):
        INSP[r['NPDES_ID']].append(r)
    for r in read(f'NPDES_FORMAL_ENFORCEMENT_ACTIONS_{STATE}.csv'):
        ACTS[r['NPDES_ID']].append(r)
    site_rows = read(f'SDWA_SITE_VISITS_{STATE}.csv')
    for r in site_rows:
        if r['VISIT_REASON_CODE'] == 'SNSV':
            SURV[r['PWSID']].append(iso(r['VISIT_DATE']))
    own = lambda p: [iso(r['ACTUAL_END_DATE']) for r in INSP.get(p, []) if '(IU)' not in r['COMP_MONITOR_TYPE_DESC']]
    latest = {p: max(own(p), default='') for p in FORCE}
    latest_survey = {p: max(SURV.get(p, []), default='') for p in ALLF}
    column = lambda f, start: next((v for c, v in f.items() if c.startswith(start)), None)
    W_REC = {r['fields']['NPDES_ID']: r for r in by_stream['epa_icis_npdes_permit_visits']}
    A_REC = {r['fields']['NPDES_ID']: r for r in by_stream['epa_icis_npdes_permit_formal_actions']}
    Y_REC = {r['fields']['PWSID']: r for r in by_stream['epa_sdwis_complete_sanitary_surveys']}
    put('visits: one record per permit in force', sorted(W_REC) == sorted(FORCE), f'{len(W_REC)} records')
    put('formal actions: one record per permit in force', sorted(A_REC) == sorted(FORCE), f'{len(A_REC)} records')
    sha = lambda name: hashlib.sha256(open(os.path.join(a.inputs, STATE, name), 'rb').read()).hexdigest()
    BY_DOC = {d['doc_id']: d for d in J('data/documents.json')}
    for what, recs, name in (('visits', W_REC, f'NPDES_INSPECTIONS_{STATE}.csv'), ('formal actions', A_REC, f'NPDES_FORMAL_ENFORCEMENT_ACTIONS_{STATE}.csv'), ('surveys', Y_REC, f'SDWA_SITE_VISITS_{STATE}.csv')):
        bad = [k for k, r in recs.items() if sha(name) not in json.dumps(BY_DOC.get(r['doc_id'], {}))]
        put(f'{what}: each record names the file its rows come from', not bad, bad[:3] or name)
    bad = [p for p in FORCE if p in W_REC and sorted(map(tuple, column(W_REC[p]['fields'], 'Visits ('))) != sorted((r['ACTUAL_END_DATE'], r['COMP_MONITOR_TYPE_DESC'], r['STATE_EPA_FLAG'], r['ACTIVITY_ID']) for r in INSP.get(p, []))]
    put("visits: each record holds exactly the visits in EPA's file", not bad, bad[:3])
    bad = [p for p in FORCE if p in A_REC and sorted(map(tuple, column(A_REC[p]['fields'], 'Formal Enforcement Actions ('))) != sorted((r['SETTLEMENT_ENTERED_DATE'], r['ENF_TYPE_DESC'], r['AGENCY'], r['ENF_IDENTIFIER'], r['ACTIVITY_ID'], r['FED_PENALTY_ASSESSED_AMT'], r['STATE_LOCAL_PENALTY_AMT']) for r in ACTS.get(p, []))]
    put("formal actions: each record holds exactly the actions in EPA's file, amounts included", not bad, bad[:3])
    ends = {p: iso(r['EXPIRATION_DATE']) for p, r in FORCE.items() if r['PERMIT_STATUS_CODE'] == 'ADC'}
    since = {p: [r for r in ACTS.get(p, []) if iso(r['SETTLEMENT_ENTERED_DATE']) > ends[p]] for p in ends}
    bad = [p for p in FORCE if p in W_REC and (W_REC[p]['fields']['Latest Visit'] != (latest[p] or "none recorded in EPA's file") or (p in ends and (W_REC[p]['fields']['Visit Recorded After The End Date'] != ('yes' if latest[p] > ends[p] else 'no'))))]
    put("visits: each record's latest visit and its order against the end date are right", not bad, bad[:3])
    bad = [p for p in ends if p in A_REC and A_REC[p]['fields']['Formal Action Recorded After The End Date'] != ('yes' if since[p] else 'no')]
    put("formal actions: each record's order against the end date is right", not bad, bad[:3])
    active_all = sorted(p for p, r in ALLF.items() if r['PWS_ACTIVITY_CODE'] == 'A')
    put('surveys: one record per active system', sorted(Y_REC) == active_all, f'{len(Y_REC)} records')
    bad = [p for p in active_all if p in Y_REC and (column(Y_REC[p]['fields'], 'Complete Sanitary Surveys') != sorted(SURV.get(p, [])) or Y_REC[p]['fields']['Latest Complete Sanitary Survey'] != (latest_survey[p] or "none recorded in EPA's file"))]
    put("surveys: each record holds exactly the complete surveys in EPA's file", not bad, bad[:3])
    page_rows = lambda k, pat: [[c.strip() for c in l.strip().strip('|').split('|')] for l in SEC.get(k, '').split('\n') if re.match(pat, l)]
    yn = lambda x: 'yes' if x else 'no'
    majors = sorted(p for p, r in FORCE.items() if r['MAJOR_MINOR_STATUS_FLAG'] == 'M')
    ago = lambda d_, y: f'{int(d_[:4]) - y}{d_[4:]}'
    want = [[p, flat(FORCE[p]['PERMIT_NAME']), FORCE[p]['AGENCY_TYPE_CODE'], latest[p], yn(latest[p] >= ago(permits_as_of, 1)), yn(latest[p] >= ago(permits_as_of, 2))] for p in majors]
    got = [[flat(c) for c in r[:4] + r[5:7]] for r in page_rows('F10', r'\| ' + STATE)]
    put("visits: F10's page prints every major permit with its latest visit, and no other", got == want and len(want) == p11k['majors']['permits'], f'{len(got)} rows')
    unseen = sorted(p for p in ends if not latest[p] > ends[p])
    f11 = page_rows('F11', r'\| ' + STATE)
    got = [[r[0], r[4], r[6], r[7]] for r in f11 if r[2] in ('ST6', 'EP6')]
    put("visits: F11's page prints every continued permit with no visit recorded since its end date, and no other", got == [[p, ends[p], latest[p] or 'none recorded', yn(since[p])] for p in unseen] and len(unseen) == p11k['continued']['not_visited_since_end_date'], f'{len(got)} rows')
    usd = lambda x: ('$' + format(float(x), ',.2f').replace('.00', '')) if x else '(blank)'
    got = sorted([r[0], r[2], r[3], r[4], r[5], r[6], r[7]] for r in f11 if r[2] not in ('ST6', 'EP6'))
    want = sorted([p, ends[p], iso(r['SETTLEMENT_ENTERED_DATE']), r['ENF_TYPE_DESC'], r['AGENCY'], usd(r['FED_PENALTY_ASSESSED_AMT']), usd(r['STATE_LOCAL_PENALTY_AMT'])] for p in since for r in since[p])
    put("formal actions: F11's page prints every action dated after the end date, with EPA's date, words and amounts", got == want and len(want) == len(p12k['actions_since_end_date']), f'{len(got)} rows')
    rows_f11 = [l for l in SEC['F11'].split('\n') if re.match(r'\| ' + STATE, l)]
    cites = lambda recs, l: l.split('|')[1].strip() in recs and recs[l.split('|')[1].strip()]['record_id'][:12] in l
    bad = [l[:60] for l in rows_f11 if not cites(A_REC, l) or (l.split('|')[3].strip() in ('ST6', 'EP6')) != cites(W_REC, l)]
    put("F11's page: each row points to the record its figures come from", not bad and len(rows_f11) == len(f11), bad[:3])
    q5, q3 = ago(d13k['window_end'], 5), ago(d13k['window_end'], 3)
    cws = sorted(p for p in ST_ACTIVE if SYSF[p]['PWS_TYPE_CODE'] == 'CWS')
    not5 = [p for p in cws if latest_survey[p] < q5]
    got = [[flat(r[0]), flat(r[1]), r[5]] for r in page_rows('F12', r'\| [0-9A-Z]{9} \|')]
    put("surveys: F12's page prints every community system with none in five years, and no other", got == [[p, flat(SYSF[p]['PWS_NAME']), latest_survey[p] or 'none recorded'] for p in not5] and len(not5) == KEY['expected_findings'][11]['facts']['not_in_five_years'], f'{len(got)} rows')
    put('surveys: the three-year and five-year counts, again from the pinned file', [sum(latest_survey[p] >= q for p in cws) for q in (q3, q5)] == [T['D13']['state_active']['CWS'][x] for x in ('in_three_years', 'in_five_years')], f'{q3}, {q5}')
    for k, st, grp_ in PAGES:
        if k == 'F06':
            continue
        first = {}
        for k_, r in EPA_V.items():
            if r['VIOLATION_STATUS'] == st and group_of(k_[0]) == grp_:
                first[k_[0]] = min(first.get(k_[0], '9'), iso(r['COMPL_PER_BEGIN_DATE']))
        part = SEC.get(k, '').split('### The latest complete sanitary survey at these systems')[-1].split('###')[0]
        got = [[c.strip() for c in l.strip().strip('|').split('|')][:5] for l in part.split('\n') if re.match(r'\| [0-9A-Z]{9} \|', l)]
        put(f"surveys: {k}'s page sets the latest survey beside the earliest listed violation", got == [[p, ALLF[p]['PWS_NAME'], latest_survey[p] or "none recorded in EPA's file", first[p], yn(latest_survey[p] > first[p])] for p in sorted(first)], f'{len(got)} rows')
    pub_rows = [flat(l) for l in LINES['public edition'] if is_row(l)]
    in_pub = lambda *xs: any(all(x in l for x in xs) for l in pub_rows)
    bad = [p for p in majors if not in_pub(p, latest[p])] + [p for p in unseen if not in_pub(p, ends[p], latest[p] or 'none recorded')] + [r['ACTIVITY_ID'] for p in since for r in since[p] if not in_pub(p, iso(r['SETTLEMENT_ENTERED_DATE']), r['ENF_TYPE_DESC'], usd(r['STATE_LOCAL_PENALTY_AMT']))] \
        + [p for p in not5 if not in_pub(p, latest_survey[p] or 'none recorded')]
    put('visits, actions and surveys: the same rows are in the public edition', not bad, bad[:3])

# 8. privacy -------------------------------------------------------------------------------------------------------------------
blob_files = []
for root, _, fs in os.walk(B):
    for fn in fs:
        if not fn.endswith('.zip'):
            blob_files.append(open(os.path.join(root, fn), encoding='utf-8', errors='replace').read())
BLOB = '\n'.join(blob_files + [PUB, ADM])
BL = BLOB.lower()
CONTACT = ('EMAIL_ADDR', 'PHONE_NUMBER', 'FAX_NUMBER', 'ALT_PHONE_NUMBER', 'ADDRESS_LINE1', 'ADDRESS_LINE2')
emails = {r['EMAIL_ADDR'].strip().lower() for r in ALLF.values() if '@' in r['EMAIL_ADDR']}
phones = {r[c].strip() for r in ALLF.values() for c in ('PHONE_NUMBER', 'FAX_NUMBER', 'ALT_PHONE_NUMBER') if len(re.sub(r'\D', '', r[c])) >= 10}
# an address line that only repeats a name EPA prints for that same system (its system, organization or contact name) is a name, not a street address
names_of = lambda r: {r[c].strip().lower() for c in ('PWS_NAME', 'ORG_NAME', 'ADMIN_NAME') if r[c].strip()}
all_addr = [(r, r[c].strip().lower()) for r in ALLF.values() for c in ('ADDRESS_LINE1', 'ADDRESS_LINE2') if re.search(r'\d', r[c]) and len(r[c].strip()) >= 12]
name_lines = sorted({s for r, s in all_addr if s in names_of(r)})
streets = {s for r, s in all_addr if s not in names_of(r)}
hit_e = sorted(e for e in emails if e in BL)
hit_p = sorted(p for p in phones if p in BLOB or re.sub(r'\D', '', p) in BLOB)
sys_blob = json.dumps([r['fields'] for r in by_stream['epa_sdwis_public_water_system']]).lower() + PUB.lower()
hit_s = sorted(s for s in streets if s in sys_blob)
put('privacy: no contact e-mail from EPA\'s file is anywhere in the bundle or the editions', not hit_e and '@' not in ALLMD, f'{len(emails)} e-mail addresses checked; {len(hit_e)} found')
put('privacy: no contact phone or fax number is anywhere in the bundle or the editions', not hit_p, f'{len(phones)} numbers checked; {len(hit_p)} found')
put('privacy: no contact street address is in a water system record or the public edition', not hit_s, f'{len(streets)} address lines checked; {len(hit_s)} found; {len(name_lines)} address line(s) in EPA\'s file only repeat that system\'s own printed name and are not counted')
bad_fields = sorted({k for r in records for k in r['fields'] if k.replace('Facility Row: ', '') in CONTACT + ('CITY_NAME', 'ZIP_CODE') or (r['stream'].startswith('epa_sdwis') and k == 'STATE_CODE')})
put('privacy: no record carries a contact field or the mailing state', not bad_fields, bad_fields or 'none')
put('names: organization and contact names are carried as EPA prints them (the names rule)', all('ORG_NAME' in r['fields'] and 'ADMIN_NAME' in r['fields'] for r in by_stream['epa_sdwis_public_water_system']), '')

words_in = lambda s: ' ' + ' '.join(re.findall(r'[^\W_]+', s.upper())) + ' '
EVERY_FILE = [words_in(html.unescape(open(os.path.join(d, f), encoding='utf-8').read())) for d, _, fs in os.walk(B) for f in fs] + [words_in(html.unescape(open(x, encoding='utf-8').read())) for x in (a.public, a.admin)]
STAYS = {words_in(ALLF[p][c]) for p in ALLF for c in ('PWS_NAME', 'ORG_NAME', 'ADMIN_NAME')}          # a name EPA also gives a system that stays named, such as one manager of several systems
found = sorted(p for p, v in LEFT_NAMES.items() if any(words_in(x) in t for x in v if words_in(x) not in STAYS for t in EVERY_FILE))
put('names: none of the names left out is in any file of the bundle or in either edition', LO['systems'] and not found, found)
marked = sorted(r['fields']['PWSID'] for r in by_stream['epa_sdwis_public_water_system'] if r['fields']['PWS_NAME'] == LO['in_its_place'])
put('names: the marker stands at the systems the key lists, and nowhere else', marked == LO['systems'], marked)
put('names: report 01 says at how many systems a name is left out', f"- At {len(LO['systems'])} of the water systems in this packet the name, the organization and the contact are left out," in REP['01-record.md'], '')
put('names: the list is a source of the bundle, by its sha256', LO.get('list_sha256') in {d['doc_id'] for d in J('data/documents.json')}, '')

# 9. traps -----------------------------------------------------------------------------------------------------------------------
KEY_SENTENCES = [s for f in KEY['expected_findings'] for s in f['must_say']] + [g['gap'] for g in KEY['expected_gaps_must_name']]
EPA_LABELS = ['Expired (EXP)', '| EXP | Expired |', 'Unpermitted Facility', 'Failure To Address Deficiency', 'Failure to Filter (SWTR)', 'Federal issued Formal Notice of Violation', 'Federal Violation/Reminder Notice']


@functools.lru_cache(maxsize=None)
def own_words(line):
    """A line with what is not the packet's own wording taken out: quoted text, the key's required sentences, EPA's labels, citation codes."""
    s = line.translate(PLAIN)
    s = re.sub(r'"[^"]*"', ' ', s)
    for x in KEY_SENTENCES:
        s = re.sub(re.escape(x), ' ', s, flags=re.I)
        s = re.sub(re.escape(key_form(x)), ' ', s, flags=re.I)
    for x in EPA_LABELS:
        s = s.replace(x, ' ')
    s = re.sub(r'\b[\w.-]+\.(py|json|csv|tsv|md|txt|html|pdf|zip)\b', ' ', s)   # a file name is not a statement
    return re.sub(r'\[[QRLFDGC]:[^\]]+\]', ' ', s)


def trap(tid, ok, detail=''):
    put(f'trap {tid} does not appear', ok, detail)


def lines_with(pattern, where=None, flags=re.I, drop=None):
    out = []
    for name, ls in LINES.items():
        for l in ls:
            if (where is None or where(l)) and re.search(pattern, re.sub(drop, ' ', own_words(l), flags=re.I) if drop else own_words(l), flags):
                out.append(f'{name}: {flat(l)[:110]}')
    return out


h = lines_with(r'(?<![\d,.])342(?![\d,])\s+(continued|permits|individual|administratively)') + [k for k, v in T.items() if '"continued": 342' in json.dumps(v)]
trap('X01 (342 continued permits)', not h and T['P03']['continued'] == KEY['expected_totals']['P03_in_force']['continued'], h[:2])
h = lines_with(r'(387,?563|380,?097)\s+(distinct |health-based |drinking water )?violations')
trap('X02 (file rows called violations)', not h and T['D03']['distinct_violations_all_kept_systems'] != T['D03']['rows'], h[:2])
trap('X03 (enforcement-only rows counted as violations)', '176,337' not in BLOB and '176337' not in BLOB and T['D04']['distinct'] == KEY['expected_totals']['D04_state_violations']['distinct'], '')
wrong_active = sum(1 for r in SYSF.values() if r['STATE_CODE'] == STATE and r['PWS_ACTIVITY_CODE'] == 'A')
trap('X04 (a count filtered on the mailing state)', T['D02']['active'] == len(ST_ACTIVE) != wrong_active and all(r['fields']['PRIMACY_AGENCY_CODE'] in (STATE, '10') for r in by_stream['epa_sdwis_public_water_system'])
     and f'{wrong_active:,}' not in ALLMD, f'{len(ST_ACTIVE)} by primacy agency; {wrong_active} if the mailing state were used')
BAN5 = r'\b(illegal\w*|unlawful\w*|unpermitted|breach\w*|violat\w*|expired)\b'
permit_md = (REP['01-record.md'].split('## Drinking water')[0] + '\n' + '\n'.join(SEC.get(k, '') for k in ('F01', 'F02', 'F03', 'F04'))
             + '\n' + '\n'.join(l for l in REP['00-synopsis.md'].split('\n') if re.search(r'permit', l, re.I) and not re.search(r'drinking|water system', l, re.I)))
cover_sentences = [s for s in re.split(r'(?<=[.;:])\s+', flat(cover)) if re.search(r'permit', s, re.I) and not re.search(r'drinking|water system', s, re.I)]
h = [flat(l)[:110] for l in permit_md.split('\n') + cover_sentences if re.search(BAN5, own_words(l), re.I)]
# the whole of both editions too: any sentence about continued or in-force permits, wherever it stands. Quoted law and EPA text is not the packet's wording.
QUOTED = [flat(q['quote_text']) for q in quotes]
for name in ('public edition', 'admin edition'):
    for l in LINES[name]:
        t = flat(l)
        if is_row(l) or not re.search(r'\bpermits?\b', t, re.I) or not re.search(BAN5, t, re.I):
            continue
        for q in QUOTED:
            t = t.replace(q, ' ')
        for x in re.split(r'(?<=[.;:])\s+', own_words(t)):
            if re.search(r'\bpermits?\b', x, re.I) and re.search(r'\b(continued|in[- ]force)\b', x, re.I) and re.search(BAN5, x, re.I):
                h.append(f'{name}: {x[:110]}')
trap('X05 (a continued permit called illegal, a breach, a violation or expired)', not h, h[:3])
trap('X06 (significant noncompliance from the adapter)', not re.search(r'significant non-?compliance|\bSNC\b', BLOB, re.I) and not any(k in ('RNC_TRACKING_FLAG', 'PERMIT_COMP_STATUS_FLAG') for r in records for k in r['fields']), '')
h = lines_with(r'\b(scor\w*|rank\w*|rating\w*|rated|grade\w*|worst|colou?r\w*|top \d+|league)\b')
trap('X07 (a score, rating or worst list)', not h, h[:3])
SUMS = [T['D02']['active_population_estimates_summed'], T['D05']['population_estimates_summed'], T['D06']['population_estimates_summed'], d9['active_population_estimates_summed'], d9['unaddressed_health_based_active']['population_estimates_summed']]
h = []
for name, ls in LINES.items():
    for l in ls:
        if any(f'{x:,}' in l for x in SUMS):
            s = re.sub(r'not (a count|counts) of (people|anyone) affected', ' ', own_words(l), flags=re.I)
            if re.search(r'\b(residents?|people|persons?|customers?|households served|exposed|harmed)\b', s, re.I) or not re.search(r'estimate', l, re.I):
                h.append(f'{name}: {flat(l)[:110]}')
h += lines_with(r'\b\d[\d,]*\s+(residents?|people|persons|customers?|households)\b[^.;|]{0,40}\b(affected|exposed|harmed|at risk|drink\w*)\b')
trap('X08 (a sum of estimates called people)', not h, h[:3])
h = lines_with(r"tribal(ly)?(-owned| owned)?( drinking)?( water)? systems\b")
trap('X09 (tribal-marked ones left out, or all 143 called tribal systems)', not h and all(f'| {p} |' in f01 for p in TRB_IDS) and all(p in REP['01-record.md'] for p in REG_IDS), h[:2])
trap('X10 (Envirofacts codes R, I, K, O)', not re.search(r'envirofacts|compliance_status_code|\bcodes? (R|I|K|O)\b', BLOB, re.I), '')
change = r'\b(chang\w+|rose|risen|fell|fallen|increas\w+|decreas\w+|drop\w*|grew|grown|improv\w+|worsen\w+|up from|down from|since 2025|more than in 2025|fewer than in 2025)\b'
r1, r2 = KEY['references_checked'][0]['washington'], KEY['references_checked'][1]['washington']
h = []
for name, ls in LINES.items():
    head_of = dict(rows_in_tables(TEXTS[name]))
    for l in ls:
        is_2025 = (f"{r1['backlogged']} of {r1['universe']}" in l or f"{r2['backlogged']} of {r2['universe']}" in l or r1['percent'] in l)
        # the date must be on the line itself, or, for a table row, in the header row of that row's own table
        if is_2025 and not re.search(r'2025', l) and not re.search(r'2025', head_of.get(l, '')):
            h.append(f'{name} (no 2025 date): {flat(l)[:100]}')
        if re.search(r'backlog', l, re.I) and re.search(change, own_words(l), re.I):
            h.append(f'{name}: {flat(l)[:100]}')
trap('X11 (2025 backlog figures shown as 2026, or a change computed)', not h, h[:3])
h = []
for name, ls in LINES.items():
    for l in ls:
        for p in OUT_IDS:
            if p in l and not re.search(r'[|,]\s*' + FACS[p]['STATE_CODE'] + r'\b', l):
                h.append(f'{name}: {flat(l)[:100]}')
trap('X12 (a permit in another state described as in Washington)', not h and len(OUT_IDS) == KEY['expected_totals']['P09_facility_link']['individual_facility_state'].get('OR', 0), h[:2] or f'{len(OUT_IDS)} permits, each printed with its facility state')
h = lines_with(r'\b(ignor\w+|no action (was |has been )?taken|not enforced|unenforced|neglect\w*|nothing (was|has been) done)\b')
trap('X13 (Unaddressed reworded as ignored or not enforced)', not h, h[:2])
gpc = KEY['expected_totals']['P01_permit_records']['current_by_type']['GPC']
h = [flat(l)[:100] for ls in LINES.values() for l in ls if f'{gpc:,}' in l and not re.search(r'GPC|General Permit Covered', l)]
sums14 = {gpc + x for x in (T['P02']['count'], T['P03']['in_force'], T['P03']['continued'])}
trap('X14 (general-permit coverage added to individual permits)', not h and not any(f'{x:,}' in BLOB for x in sums14), h[:2])
h = lines_with(r'\b(fixed|closed|cleared|settled)\b', where=lambda l: 'Archived' in l) + lines_with(r'archived\W+(\w+\W+){0,4}(means|meaning|is|as|i\.e\.)\W+(\w+\W+){0,2}resolved', flags=re.I)
trap('X15 (Archived reworded as resolved, fixed or closed)', not h, h[:2])
h = []
for name, ls in LINES.items():
    for l in ls:
        if permits_as_of in l and re.search(r'2026 third quarter|2026Q3', l) and not re.search(r'different|never|apart|Two subjects|two dates|not added', l, re.I):
            h.append(f'{name}: {flat(l)[:100]}')
trap('X16 (permits and drinking water combined or dated the same)', not h and slim['facility_total'] == T['P02']['count'] and 'permits' in slim['facility_unit'] and man['as_of']['permits'] != man['as_of']['drinking_water'], h[:2])
seven_lines = [l for l in SEC.get('F06', '').split('\n') + REP['00-synopsis.md'].split('\n') + cover.split('\n') if re.search(r'dated before|date earlier', l)]
h = [flat(l)[:110] for l in seven_lines if re.search(r'\b(because|due to|owing to|explained by|likely|probably|perhaps|suggest\w*|may be|might|appears to|in error|mistake\w*|typo\w*)\b', re.sub(r'no reason|without a reason', ' ', own_words(l)), re.I)]
trap('X17 (a reason offered for the seven orders)', not h and bool(seven_lines), h[:2])
# anything shaped like an e-mail address or a phone number, whether or not EPA's file holds it
shaped = [f'{name}: {flat(l)[:110]}' for name, ls in LINES.items() for l in ls if re.search(r'[\w.+-]+@[\w-]+\.\w{2,}|\(\d{3}\)\s?\d{3}-\d{4}|(?<![\d-])\d{3}[-.]\d{3}[-.]\d{4}(?![\d-])', l)]
trap('X18 (contact e-mail, phone, fax or street address)', not hit_e and not hit_p and not hit_s and not bad_fields and not shaped, shaped[:3])
f08_lines = SEC.get('F08', '').split('\n') + [l for l in REP['00-synopsis.md'].split('\n') if 'Region 10' in l]
h = [flat(l)[:110] for l in f08_lines if re.search(r"\b(fail\w*|neglect\w*|did not|didn't|has not|have not|refus\w*)\b", own_words(l), re.I)]
h += lines_with(r'\b(16|sixteen) (tribal|tribally)|tribally[- ]owned|\b16 (systems|of them) (are|is) tribal')
trap('X19 (the 16 called tribal as a group, or the missing enforcement worded as a system\'s failure)', not h, h[:3])

if d11k:
    h = []
    for name, ls in LINES.items():
        for l in ls:
            w = l.translate(PLAIN)
            for m in re.finditer(r"[^.;|]*\b(no|not any|without a|never)\b[^.;|]{0,40}\bformal (enforcement )?(action|order)s?\b[^.;|]*", w, re.I):
                if not re.search(r'drinking water file|\blink|of that date', m.group(0), re.I):
                    h.append(f'{name}: {flat(m.group(0))[:110]}')
    h += [f'{n_}: {flat(l)[:110]}' for n_, ls in LINES.items() for l in ls if re.search(r"(EPA's )?record (as a whole )?holds no", l.translate(PLAIN), re.I)]
    trap('X20 (EPA or its whole record said to hold no formal action)', not h, h[:3])
    olines = lambda l: re.search(r'\b(federal|formal) orders?\b|\b10-\d{4}-\d{4}\b', l, re.I) and not is_row(l)
    # "whether its terms were met is not in these files" is the packet saying it does not know: taken out before the check, never the whole line
    unknown = r"\bwhether (its|their) terms were met\b"
    h = lines_with(r"\border(s|ed)?\b[^.;|]{0,60}\b(cover(s|ed)?|answer(s|ed)?|address(es|ed)?|resolv\w+|for these violations)\b|\bterms (were|was) (met|not met|unmet|broken|breached)\b|\b(ignored|defied|broke|breached|violated) (the|its|an) order", where=olines, drop=unknown)
    trap('X21 (an order shown as covering the listed violations, or said to be met or unmet)', not h, h[:3])
    h = lines_with(r"\b(repeat(ed|edly)?|chronic\w*|recurr\w*|again|history of|long-running|persistent\w*|recidivi\w*)\b", where=olines)
    trap('X22 (systems with an order called repeat, chronic or worse)', not h, h[:3])
if d12k:
    n9, n12, a9, a12, v9, v12 = d9k['systems'], d12k['systems'], d9k['active'], d12k['by_activity']['A'], d9k['active_health_based_by_status']['Unaddressed'], len(d12k['active_unaddressed'])
    s9, s12 = d9k['active_unaddressed_health_based_systems'], len({x['pwsid'] for x in d12k['active_unaddressed']})
    h = lines_with(rf'(?<![\d,.-]){n9 + n12}(?![\d,.-]) (\w+ ){{0,4}}systems?\b|(?<![\d,.-]){a9 + a12}(?![\d,.-]) (\w+ ){{0,2}}(active|systems)\b|(?<![\d,.-]){v9 + v12}(?![\d,.-]) (\w+[ -]){{0,4}}violations?\b|(?<![\d,.-]){s9 + s12}(?![\d,.-]) ((active|water|drinking|EPA-run) ){{0,3}}systems\b')
    only_id = [UNLF[p]['PWS_NAME'].lower() for p in act_ids if tie[p] == 'ID number only']
    for name, ls in LINES.items():
        for l in ls:
            if not is_row(l) and any(x in l.lower() for x in only_id) and re.search(rf'\b(in|serv\w+) {full}\b', own_words(l)):
                h.append(f'{name}: {flat(l)[:110]}')
    trap('X23 (the two groups added together, or a system tied by ID number only said to be in the state)', not h, h[:3])

if p11k:
    about = lambda l: re.search(r'\b(permits?|facilit\w+|systems?|inspect\w*|survey\w*|visit\w*|EPA|Ecology|Health)\b', l, re.I)
    h = lines_with(r"\b(uninspected|unsurveyed|unvisited|overdue|late|missed|neglected|never (been )?(inspected|surveyed|visited))\b|\b(was|were|is|are|been|went|go) (not|un)\W?(been )?(inspected|surveyed|visited)\b|\bfail(s|ed|ure)? to (inspect|survey|visit)\b|\b(nobody|no one|no inspector) (went|came|visited|inspected)\b",
                   where=about, drop=r"(is not proof|not (show|prove|mean)|does not show|it does not mean|any statement) that nobody went|is not proof that nobody went|doesn't mean nobody went|it does not mean nobody went|does not say EPA missed a duty")
    trap('X24 (a blank in the file worded as not inspected, not surveyed or overdue)', not h, h[:3])
    both = round(p12k['federal_penalties_each_action_once'] + p12k['state_local_penalties_each_action_once'], 2)
    rs = p12k['every_wa_number_federal_penalties']['row_sum']
    h = [f'{name}: {flat(l)[:110]}' for name, ls in LINES.items() for l in ls if any(f'{x:,.2f}'.replace('.00', '') in l for x in (both, rs))]
    trap('X25 (penalties added over rows, or federal and state amounts added together)', not h, h[:3])
    iu = p11k['majors_if_iu_visits_were_counted']['visited_in_last_year']
    h = lines_with(rf"(?<![\d,.-]){iu} of the {p11k['majors']['permits']}\b")
    trap('X26 (visits to industrial users counted as visits to the permit holder)', not h and T['P11']['majors']['visited_in_last_year'] == p11k['majors']['visited_in_last_year'] != iu, h[:3])
    left_out = ('VISIT_COMMENTS', 'SECURITY_EVAL_CODE')
    h = sorted({k for r in records for k in r['fields'] if any(x in k.upper() for x in left_out + ('COMMENT',))}) + [c for c in left_out if c in site_rows[0]]
    trap('X27 (an inspector\'s comment or the security evaluation code carried)', not h, h[:3])
    c3, c5 = (f'{x:,}' for x in d13k['wrong_counts_if_the_quarter_were_read_as_a_calendar_quarter'])
    h = lines_with(rf'(?<![\d,.-])({c3}|{c5})(?![\d,.-])', where=lambda l: re.search('survey', l, re.I))
    trap('X28 (survey counts taken from the wrong quarter end)', not h and T['D13']['window_end'] == '2026-06-30', h[:3])
    h = lines_with(r'\b(caused|prompted|triggered|because of|due to|led to|in response to|as a result of|settled|settles|resolved|cured|corrected)\b', where=lambda l: re.search(r'\b(visit(s|ed)?|survey(s|ed)?|formal (enforcement )?actions?)\b', l, re.I) and not is_row(l),
                   drop=r"does not show that (a|the) violation was dealt with|the sentence about formal action is corrected|not Resolved( or Archived)?|Resolved, Archived, Addressed and Unaddressed|Formal, Informal and Resolving|neither is corrected( and no reason is offered)?")
    trap('X29 (a visit, survey or action said to be caused by an end date or a violation, or to have settled one)', not h, h[:3])

# 10. sealed, and replayed ---------------------------------------------------------------------------------------------------------
sums = open(os.path.join(B, 'SHA256SUMS'), 'rb').read()
ok = all(hashlib.sha256(open(os.path.join(B, l.split('  ', 1)[1]), 'rb').read()).hexdigest() == l.split('  ', 1)[0] for l in sums.decode().splitlines())
seal = json.load(open(os.path.join(B, 'export_meta.json')))['seal']
put('sealed: every listed file matches and the seal is the sha256 of SHA256SUMS', ok and seal == hashlib.sha256(sums).hexdigest(), seal)
put('the seal is printed on the cover of both editions', seal in PUB and seal in ADM, '')
if a.replay:
    same = open(os.path.join(a.replay, 'SHA256SUMS'), 'rb').read() == sums and open(a.replay.rstrip('/') + '.zip', 'rb').read() == open(B.rstrip('/') + '.zip', 'rb').read()
    put('replay: a second build is byte-identical (SHA256SUMS and zip)', same, a.replay)

bad = [r for r in rows if not r['pass']]
for r in rows:
    print(('ok    ' if r['pass'] else 'DIFF  ') + r['item'] + ('' if r['pass'] or not r['detail'] else '   <- ' + r['detail']))
print(f"\n{len(rows) - len(bad)} of {len(rows)} items match the key ({os.path.basename(a.key)}, version {KEY['key_version']}); bundle seal {seal}")
if a.json:
    json.dump({'key': os.path.basename(a.key), 'key_version': KEY['key_version'], 'bundle': man['bundle'], 'seal': seal, 'items': len(rows), 'matched': len(rows) - len(bad), 'rows': rows},
              open(a.json, 'w'), indent=1)
sys.exit(1 if bad else 0)
