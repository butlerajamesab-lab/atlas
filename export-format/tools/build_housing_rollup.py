#!/usr/bin/env python3
"""United States roll-up of the housing federal slices: one sealed slice per jurisdiction, plus Washington's own bundle.

Usage:
  python3 -I build_housing_rollup.py <inputs_dir> <manifest-inputs.json> <key.json> <slice_dir_pattern> <wa_bundle_dir> <out_bundle_dir> \
      --answer-key "export.key.us-housing-federal-slices-2026-12 v0.3"

  slice_dir_pattern  a path holding {st} (the lower-case code) that points at each slice's sealed bundle folder,
                     e.g. /x/{st}-housing-federal-2026-12-v2/bundle
  wa_bundle_dir      Washington's own sealed bundle (the edition the key pins under scope.washington), which stands for Washington here

What it does:
  - pins every member: seal = sha256 of the member's SHA256SUMS; the member's manifest.json must match its own SHA256SUMS line
    before any total is read from it;
  - counts, from the same national files every slice pinned, what no slice holds (territories, blank state, award records
    outside the contract-number rule, CFPB complaints outside the members), and stops if any sum over the members differs
    from the same count taken on the national file;
  - carries no property, owner or complaint rows, so nothing is counted twice beside the slices; runs no finding definition.
Nothing here is a score or a ranking; nothing is put in order by its count. Unknown is never written as zero.
"""
import collections, csv, hashlib, io, json, os, re, subprocess, sys, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bundle_core as core
from bundle_core import Bundle, BuildError, S
from python_calamine import CalamineWorkbook

VERSION = '0.8.0'   # 0.1.1: Washington's seal must equal the one the key pins (code review on atlas PR 162)
# 0.2.0 (2026-12-20, national key v0.3): the manifest names the roll-up it supersedes (key rollup.supersedes), the title names the edition,
# Washington's folder comes from the key, and the synopsis lead says the readable edition prints its codes small and grey (v24 layout)
# 0.3.0 (2026-12-21, national key v0.6): HUD exclusions (SAM.gov public extract) and nature-of-suit 443 court records (FJC Integrated Database)
# are counted on the same files every slice pinned; the sums of T25 and T27 over the members must equal the national counts less what lies
# outside the members, or the build stops. The district table is read from the codebook PDF itself, as the slices read it. The edition word in
# the title comes from the key's folder. Still no names of any kind: the roll-up carries no exclusion or court rows.
# 0.4.0 (2026-12-21, national key v0.7; that key was committed before any fourth roll-up was built): Washington's fifth version holds one county's land records
# (King County). With a key that carries rollup.gaps_must_name_v0_7, the gap about state, county and city records and the two synopsis lines that
# rest on it say what is held for Washington, for one county only, and for no state; the county is read from the pinned Washington bundle's own
# manifest (county_layer) and must be the one the key names, or the build stops. The earlier wording said those records "are sourced only for
# Washington so far", which was more than Washington's bundle holds (the business registry, the manufactured-home community registry and
# eviction filings are gaps there). With an earlier key nothing changes: every data file and report is what 0.3.0 wrote, byte for byte
# (0.3.0 is kept beside this file as build_housing_rollup_5d98d0a6.py). No number changes in either case.
# 0.5.0 (2026-12-21, national key v0.8; that key was committed before any fifth roll-up was built): the members now name the system-side people
# their government records name (Alexander, 2026-12-21). With a key that carries rollup.sums_over_members_v0_8 the roll-up (a) takes the names
# rule document as a pinned input, (b) refuses a member whose manifest has no names layer, (c) adds U12 (individuals HUD lists as or beside an
# owner or a management agent: sums of T46 over the members, and the same count on the national file for properties outside the members) and
# U13 (individuals HUD excluded: national file / named in the members / held back by the marker screen / outside the members / no state on the
# record) and stops unless they add up to the national file, (d) adds a synopsis section, People the records name, and restates the one line
# that said people are counted, never named, (e) adds three gaps. The roll-up itself still names no person and carries no rows. T48 is an
# admin-only total in every member and the roll-up has one edition, so no T48 number is read or printed. With an earlier key nothing changes:
# every data file and report is what 0.4.0 wrote, byte for byte (0.4.0 is kept beside this file as build_housing_rollup_934be350.py).
# 0.6.0 (2026-12-23, national key v0.10; its roll-up lines were committed before any sixth roll-up was built): seven members hold code records of eight cities.
# With a key that carries rollup.city_code_v0_10 the roll-up (a) takes the pinned tie list as an input, (b) refuses a member that should hold a city layer and does
# not, or holds one the key does not name, (c) adds U14 (HUD-assisted addresses) and U15 (public housing addresses), each city on its own line in alphabetical order
# and never added up, checked against the tie list, (d) adds a synopsis section and two gaps, and restates the lines that said city code records are held
# for Washington only and that every other member is built from national files only. With an earlier key nothing changes: every data file and report is what 0.5.0
# wrote (kept beside this file).
# 0.7.0 (2026-12-23, national key v0.11; committed before any seventh roll-up was built): eleven members hold code records of fifteen cities. The cities, their number and the
# number of members are read from the pinned bundles, never written by hand; Columbus prints open cases, not open violations; Indianapolis, like Los Angeles, prints no map point;
# Louisville's and St. Louis's lines carry the days their files cover. 0.6.0 is kept beside this file.
# 0.8.0 (2026-12-23, national key v0.12; its roll-up lines were committed before any eighth roll-up was built): every member carries HUD's inspection file of December 1, 2026.
# With a key that carries rollup.inspection_history_v0_12 the roll-up (a) takes the file's two editions and the notice on its letters as inputs, (b) refuses a member without that
# layer, (c) adds U16 to U19, summed over the members and checked against the national file read here, member by member and as a whole, with the territories apart, (d) adds a
# synopsis section and a gap, and dates the two lines about the April file. With an earlier key nothing changes. 0.7.0 is kept beside this file.
_argv = sys.argv[1:]
ANSWER_KEY_ARG = None
if '--answer-key' in _argv:
    _i = _argv.index('--answer-key'); ANSWER_KEY_ARG = _argv[_i + 1]; del _argv[_i:_i + 2]
if len(_argv) != 6 or '{st}' not in _argv[3] or not ANSWER_KEY_ARG:
    raise SystemExit(__doc__)
IN, MANI, KEYP, PATTERN, WA_DIR, OUT = _argv
M = json.load(open(MANI, encoding='utf-8'))['files']
KEY = json.load(open(KEYP, encoding='utf-8'))
if ANSWER_KEY_ARG != f"{KEY['key_id']} v{KEY['key_version']}":
    raise BuildError('--answer-key does not name the key file given')
PJ = KEY['per_jurisdiction']
SLICES = sorted(PJ)
MEMBERS = sorted(SLICES + ['WA'])
if len(MEMBERS) != KEY['rollup']['members'] or 'WA' in PJ:
    raise BuildError('members differ from the key')
V08 = bool(KEY['rollup'].get('sums_over_members_v0_8'))   # 0.5.0
V10 = KEY['rollup'].get('city_code_v0_10')   # 0.6.0
TIES = 'city_ties.json'
V12 = KEY['rollup'].get('inspection_history_v0_12')   # 0.8.0
if V12:
    import housing_inspection_history as HIST3
RULE_DOC = 'rules/housing-names-rule-2026-12-21.md'
TERR = {'AS': 'American Samoa', 'GU': 'Guam', 'MP': 'the Northern Mariana Islands', 'VI': 'the U.S. Virgin Islands'}
NAMES = {**{s: PJ[s]['name'] for s in SLICES}, 'WA': 'Washington'}
P = lambda f: os.path.join(IN, f)
n = lambda v: f'{v:,}'


def sha_b(b):
    return hashlib.sha256(b).hexdigest()


def t(v):
    if v is None:
        return ''
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def sheet(f):
    rows = CalamineWorkbook.from_path(P(f)).get_sheet_by_index(0).to_python()
    head = [str(h).strip() for h in rows[0]]
    return [dict(zip(head, r)) for r in rows[1:]]


# ── members: pin each seal, read totals only from a manifest that matches its own SHA256SUMS ─────────
pins, MT = [], {}
CITY_MAN = {}   # 0.6.0: the members that hold a city layer
for st in MEMBERS:
    d = WA_DIR if st == 'WA' else PATTERN.replace('{st}', st.lower())
    folder = KEY['scope']['washington']['folder'] if st == 'WA' else PJ[st]['folder']
    sums = open(os.path.join(d, 'SHA256SUMS'), 'rb').read()
    listed = dict(reversed(l.split('  ', 1)) for l in sums.decode().splitlines())
    man_b = open(os.path.join(d, 'manifest.json'), 'rb').read()
    if listed.get('manifest.json') != sha_b(man_b):
        raise BuildError(f'{st}: manifest.json does not match its SHA256SUMS line')
    man = json.loads(man_b)
    tot = {x['id']: x for x in man['totals']}
    if not tot['T01']['what'].startswith(st + ' '):
        raise BuildError(f'{st}: the pinned bundle is not this jurisdiction ({tot["T01"]["what"][:40]})')
    MT[st] = tot
    if V08:   # 0.5.0: every member must be a names edition, resting on the same rule document
        _nl = man.get('names_layer') or {}
        if _nl.get('rule_document') != RULE_DOC or 'T46' not in tot or 'T47' not in tot:
            raise BuildError(f'{st}: the pinned bundle has no names layer (the key asks for the names editions)')
        if tot['T47']['value'] + tot['T47']['split']['held_back_by_the_marker_screen'] != tot['T25']['split']['individuals']:
            raise BuildError(f"{st}: individuals named and held back do not add to the member's own T25 individuals")
    if V10 and bool(man.get('city_code_layer')) != ('city_code_v0_10' in PJ.get(st, {})):   # 0.6.0
        raise BuildError(f'{st}: the pinned bundle and the key differ on whether it holds city code records')
    if man.get('city_code_layer'):
        CITY_MAN[st] = man
    if V12 and (not man.get('inspection_history_layer') or 'T105' not in tot):   # 0.8.0
        raise BuildError(f"{st}: the pinned bundle does not carry HUD's December 2026 inspection file")
    if st == 'WA':
        WA_COUNTY = (man.get('county_layer') or {}).get('county')   # 0.4.0: the county whose land records Washington's bundle holds, if any
    if st == 'WA' and sha_b(sums) != KEY['scope']['washington']['seal']:
        raise BuildError(f"WA: the bundle given has seal {sha_b(sums)}, not the edition the key pins ({KEY['scope']['washington']['seal']})")
    pins.append({'jurisdiction': st, 'bundle': folder, 'seal': sha_b(sums)})
summ = lambda tid, f=lambda x: x['value']: sum(f(MT[s][tid]) for s in MEMBERS)

# ── national files ─────────────────────────────────────────────────────────────────────────────
SUP = KEY['rollup'].get('supersedes')
if SUP and not re.fullmatch(r'us-housing-federal-2026-12-v\d+ \(seal [0-9a-f]{64}\)', SUP):
    raise BuildError('rollup.supersedes in the key is not "<folder> (seal <sha256>)"')
_ed = re.fullmatch(r'us-housing-federal-2026-12-v(\d+)', KEY['rollup']['folder'])
if not _ed:
    raise BuildError('rollup.folder in the key is not us-housing-federal-2026-12-v<n>')
ED = {1: '', 2: ', second version', 3: ', third version', 4: ', fourth version', 5: ', fifth version', 6: ', sixth version', 7: ', seventh version', 8: ', eighth version'}[int(_ed.group(1))]
if bool(SUP) != (int(_ed.group(1)) > 1):
    raise BuildError('the key names a superseded roll-up for a first edition, or none for a later one')
b = Bundle(f'Housing, United States roll-up of the federal slices{ED} (HUD, USAspending, CFPB, SAM.gov, federal courts national files)', os.path.abspath(__file__),
           'export.bundle_builder.housing_federal_rollup', VERSION,
           {'domain': 'housing', 'files': 'national federal files only', 'pins': "one sealed slice per jurisdiction, and Washington's own bundle for Washington",
            'answer_key': ANSWER_KEY_ARG})
PARTY = {'govinfo': 'U.S. Government Publishing Office (govinfo)', 'hud': 'U.S. Department of Housing and Urban Development', 'huduser': 'U.S. Department of Housing and Urban Development (HUD User)',
         'usa': 'U.S. Department of the Treasury, USAspending.gov API', 'cfpb': 'Consumer Financial Protection Bureau', 'lane': 'Housing lane (this project)',
         'gsa': 'U.S. General Services Administration (SAM.gov)', 'fjc': 'Federal Judicial Center'}
DOCS = [('mfprops', 'MF-Properties-with-Assistance-Sec8-Contracts1.xlsx', 'hud_release_file', 'hud'),
        ('mfcons', 'MF-Assistance-Sec8-Contracts1.xlsx', 'hud_release_file', 'hud'),
        ('mfinsp', 'multifamily_physical_inspection_scores_04082026.xlsx', 'hud_release_file', 'huduser'),
        ('phinsp', 'public_housing_physical_inspection_scores_04082026.xlsx', 'hud_release_file', 'huduser'),
        ('lihtc', 'LIHTCPUB.xlsx', 'hud_release_file', 'huduser'),
        ('usa', 'usa_fy25_pbra_programs.jsonl', 'api_read', 'usa'),
        ('usapull', 'pull_usa_programs.py', 'lane_pull_script', 'lane'),
        ('cfpb', 'cfpb_mortgage_aggs.json', 'api_read', 'cfpb'),
        ('sam', 'SAM_Exclusions_Public_Extract_V2_26354.ZIP', 'federal_release_file', 'gsa'),
        ('fjc', 'fjc_idb_civil_nos443.tsv', 'federal_release_file', 'fjc'), ('fjccut', 'filter_idb_nos_v2.py', 'lane_pull_script', 'lane'),
        ('fjccode', 'civil_codebook_1988_forward_10252023.pdf', 'fjc_data_dictionary', 'fjc')]
if V08:
    DOCS.append(('namesrule', RULE_DOC, 'decision_record', 'lane'))
if V10:
    DOCS.append(('cityties', TIES, 'lane_join_table', 'lane'))
if V12:
    DOCS += HIST3.DOCS
if sorted(f for _, f, _, _ in DOCS) != sorted(M):
    raise BuildError('documents differ from the inputs manifest: ' + str(sorted(set(M) ^ {f for _, f, _, _ in DOCS})))
for key, f, dt, party in DOCS:
    m = M[f]
    b.doc(key, P(f), dt, PARTY[party], m['source'], m['what'], m['retrieved'], expect_sha=m['sha256'])
b.doc('manifest', MANI, 'lane_input_manifest', PARTY['lane'], 'housing lane input list; named by its sha256 (doc_id), not by a URL or a folder',
      f'list of the {len(M)} pinned inputs with source, retrieval date, size and sha256', '2026-12-20')
b.documents[-1]['file_name'] = 'manifest-inputs.json'
DI = lambda k: f'[D:{S(b.doc_by_key[k])}]'

props = sheet('MF-Properties-with-Assistance-Sec8-Contracts1.xlsx')
pstate = {}
for p in props:
    pstate[t(p.get('property_id'))] = t(p.get('state_code'))
p_in = {p for p, s in pstate.items() if s in MEMBERS}
p_out = collections.Counter((s or '(blank)') for p, s in pstate.items() if s not in MEMBERS)
cons = sheet('MF-Assistance-Sec8-Contracts1.xlsx')
cstate = {}
for c in cons:
    cstate[t(c.get('contract_number'))] = pstate.get(t(c.get('property_id')), '(not on property file)') or '(blank)'
c_in = {c for c, s in cstate.items() if s in MEMBERS}
c_out = collections.Counter(s for c, s in cstate.items() if s not in MEMBERS)


def insp(f):
    rows = sheet(f)
    ids = {t(r.get('INSPECTION_ID')) for r in rows}
    if len(ids) != len(rows):
        raise BuildError(f'{f}: inspection IDs repeat')
    by = collections.Counter(t(r.get('STATE_NAME')) or '(blank)' for r in rows)
    return len(ids), {s: k for s, k in sorted(by.items()) if s not in MEMBERS}, sum(k for s, k in by.items() if s in MEMBERS)


mf_nat, mf_out, mf_in = insp('multifamily_physical_inspection_scores_04082026.xlsx')
ph_nat, ph_out, ph_in = insp('public_housing_physical_inspection_scores_04082026.xlsx')
li = sheet('LIHTCPUB.xlsx')
li_ids = {t(r.get('hud_id')) for r in li}
if len(li_ids) != len(li):
    raise BuildError('LIHTC hud_id repeats')
li_by = collections.Counter(t(r.get('proj_st')) or '(blank)' for r in li)
li_out = {s: k for s, k in sorted(li_by.items()) if s not in MEMBERS}
li_in = sum(k for s, k in li_by.items() if s in MEMBERS)
aids = set()
for line in open(P('usa_fy25_pbra_programs.jsonl'), encoding='utf-8'):
    aids.add((json.loads(line).get('Award ID') or '').strip())
cls, a_out = collections.Counter(), collections.Counter()
for a in aids:
    if '-' not in a:
        cls['eq' if a in cstate else 'nohy'] += 1
        continue
    pre = a.split('-', 1)[0]
    if pre not in cstate:
        cls['pre'] += 1
    elif cstate[pre] in MEMBERS:
        cls['in'] += 1
    else:
        a_out[cstate[pre]] += 1
cf = json.load(open(P('cfpb_mortgage_aggs.json'), encoding='utf-8'))
cf_tot = cf['hits']['total']['value']
if cf['hits']['total'].get('relation') != 'eq' or cf['aggregations']['state']['state'].get('sum_other_doc_count'):
    raise BuildError('CFPB aggregation is not exact')
cf_b = {x['key']: x['doc_count'] for x in cf['aggregations']['state']['state']['buckets']}
cf_in = sum(v for s, v in cf_b.items() if s in MEMBERS)
cf_out = {s: v for s, v in sorted(cf_b.items()) if s not in MEMBERS}
cf_blank = cf_tot - sum(cf_b.values())
cf_updated = cf['_meta']['last_updated']

# HUD exclusions on SAM.gov's public extract, placed by the record's own State / Province, as each slice places them (T25)
with zipfile.ZipFile(P('SAM_Exclusions_Public_Extract_V2_26354.ZIP')) as _z:
    if len(_z.namelist()) != 1:
        raise BuildError('the SAM extract zip should hold one file')
    sam_rows = list(csv.DictReader(io.StringIO(_z.read(_z.namelist()[0]).decode('utf-8'), newline='')))
if any(r['Record Status'] != 'Active' for r in sam_rows):
    raise BuildError('the SAM public extract holds a row whose Record Status is not Active')
sam_hud = [r for r in sam_rows if r['Excluding Agency'] == 'HUD']
sam_in = sum(1 for r in sam_hud if r['State / Province'] in MEMBERS)
sam_out = dict(sorted(collections.Counter(r['State / Province'] for r in sam_hud if r['State / Province'] and r['State / Province'] not in MEMBERS).items()))
sam_blank = [r for r in sam_hud if not r['State / Province']]
sam_blank_cty = dict(sorted(collections.Counter(r['Country'] or '(blank)' for r in sam_blank).items()))
# nature-of-suit 443 records of the FJC Integrated Database, placed by district; the district table is read from the codebook PDF itself (T27)
_cb_raw = subprocess.run(['pdftotext', '-layout', P('civil_codebook_1988_forward_10252023.pdf'), '-'], capture_output=True, check=True).stdout.decode('utf-8')
_a = _cb_raw.index('DISTRICT\n(DISTRICT)')
DIST = {}
for _ln in _cb_raw[_a:_cb_raw.index('OFFICE\n(OFFICE)', _a)].split('\n'):
    for _c, _n in re.findall(r'(?:^|\s)([0-9][0-9A-Z]|7-)\s+-\s+(.+?)(?=\s{2,}(?:[0-9][0-9A-Z]|7-)\s+-\s|\s*$)', _ln):
        DIST[_c] = _n.strip()
_byname = {v: k for k, v in NAMES.items()}
_byname.update({'Virgin Islands': 'VI', 'Guam': 'GU', 'Northern Mariana Islands': 'MP'})
if len(DIST) != 94 or any(v.split(' - ')[0] not in _byname for v in DIST.values()):
    raise BuildError(f'the codebook district table read {len(DIST)} codes, or a district name maps to no jurisdiction')
DIST_ST = {c: _byname[v.split(' - ')[0]] for c, v in DIST.items()}
_lines = open(P('fjc_idb_civil_nos443.tsv'), encoding='utf-8', newline='').read().split('\n')
_h = _lines[0].rstrip('\r').split('\t')
fjc_by, fjc_dk, fjc_ids = collections.Counter(), set(), set()
for _ln in _lines[1:]:
    if not _ln:
        continue
    _raw = _ln.rstrip('\r')
    _p = _raw.split('\t')
    if len(_p) != len(_h):   # a few names hold a tab inside double quotes
        _p = next(csv.reader([_raw], delimiter='\t', quotechar='"'))
    if len(_p) != len(_h):
        raise BuildError('a court file line does not split into the header columns')
    r = dict(zip(_h, _p))
    if r['NOS'] != '443' or r['DISTRICT'] not in DIST_ST:
        raise BuildError('a court file line is not a 443 record with a known district')
    fjc_ids.add(hashlib.sha256(_raw.encode('utf-8')).hexdigest()[:16])
    fjc_by[DIST_ST[r['DISTRICT']]] += 1
    fjc_dk.add((r['DISTRICT'], r['OFFICE'], r['DOCKET']))
fjc_nat = sum(fjc_by.values())
if len(fjc_ids) != fjc_nat:
    raise BuildError('two court file lines are identical')
fjc_in = sum(v for s, v in fjc_by.items() if s in MEMBERS)
fjc_out = {s: v for s, v in sorted(fjc_by.items()) if s not in MEMBERS}
if V08:   # 0.5.0
    # individuals HUD excluded, placed by the record's own State / Province as each member places them (T47)
    sam_ind = [r for r in sam_hud if r['Classification'] == 'Individual']
    ind_in = sum(1 for r in sam_ind if r['State / Province'] in MEMBERS)
    ind_out = dict(sorted(collections.Counter(r['State / Province'] for r in sam_ind if r['State / Province'] and r['State / Province'] not in MEMBERS).items()))
    ind_blank = sum(1 for r in sam_ind if not r['State / Province'])
    ind_named = summ('T47')
    ind_held = summ('T47', lambda x: x['split']['held_back_by_the_marker_screen'])
    firm_notes = summ('T47', lambda x: x['split']['firm_rows_with_notes_carried'])
    # individuals HUD lists as or beside an owner or a management agent (T46): sums over the members; and, on the national property file,
    # the pairs of participant ID and name at properties outside the members (name as written, runs of spaces made one, upper case)
    pair_in = [summ('T46', lambda x: x['value'][0]), summ('T46', lambda x: x['value'][1])]
    _sq = lambda v: ' '.join(t(v).upper().split())
    pair_out = {}
    for p in props:
        st_ = t(p.get('state_code')) or '(blank)'
        if st_ in MEMBERS:
            continue
        o = pair_out.setdefault(st_, [set(), set()])
        if _sq(p.get('owner_individual_full_name')):
            o[0].add((t(p.get('owner_participant_id')), _sq(p.get('owner_individual_full_name'))))
        if _sq(p.get('mgmt_agent_full_name')):
            o[1].add((t(p.get('mgmt_agent_participant_id')), _sq(p.get('mgmt_agent_full_name'))))
    pair_out = {s: [len(a), len(c)] for s, (a, c) in sorted(pair_out.items())}

# ── every sum over the members must equal the same count on the national file ──────────────────────
checks = [('T01 properties', summ('T01'), len(p_in)), ('T03 contracts', summ('T03'), len(c_in)), ('T07 multifamily inspections', summ('T07'), mf_in),
          ('T10 public housing inspections', summ('T10'), ph_in), ('T15 tax-credit projects', summ('T15'), li_in),
          ('T11 award records', summ('T11', lambda x: x['split']['award_records']), cls['in']), ('T22 CFPB complaints', summ('T22'), cf_in),
          ('T25 HUD exclusions', summ('T25'), sam_in), ('T27 443 court records', summ('T27'), fjc_in)]
bad = [f'{w}: members {a} vs national file {c}' for w, a, c in checks if a != c]
if bad:
    raise BuildError('sum over the members differs from the national file: ' + '; '.join(bad))
if len(p_in) + sum(p_out.values()) != len(pstate) or len(c_in) + sum(c_out.values()) != len(cstate):
    raise BuildError('properties or contracts do not add up to the national file')
if sam_in + sum(sam_out.values()) + len(sam_blank) != len(sam_hud) or fjc_in + sum(fjc_out.values()) != fjc_nat:
    raise BuildError('HUD exclusions or court records do not add up to the national file')
if V08:
    if ind_named + ind_held != ind_in or ind_in + sum(ind_out.values()) + ind_blank != len(sam_ind):
        raise BuildError(f'excluded individuals do not add up: members named {ind_named} + held back {ind_held} vs national file in the members {ind_in}; '
                         f'outside {sum(ind_out.values())}, no state {ind_blank}, national {len(sam_ind)}')
    if summ('T25', lambda x: x['split']['individuals']) != ind_in:
        raise BuildError('sum of the members\' T25 individuals differs from the national file')
l30 = {s: MT[s]['T13']['value'] for s in MEMBERS if MT[s]['T13']['value']}

# ── totals ─────────────────────────────────────────────────────────────────────────────────────
T = b.total
nm = lambda d: {('(blank)' if k == '(blank)' else k): v for k, v in d.items()}
T('U01', 'Jurisdictions pinned: slices / Washington (its own bundle) / members in all', [len(SLICES), 1, len(MEMBERS)], 'jurisdictions',
  'one sealed slice for each of the 50 states, DC and Puerto Rico except Washington, which has its own bundle; seals listed under pins in the manifest', ['manifest'])
T('U02', "Properties on HUD's multifamily Section 8 property file: national / in the members / outside the members", [len(pstate), len(p_in), sum(p_out.values())],
  'properties (HUD property_id)', 'state_code of the property; outside = territory or blank', ['mfprops'])
b.totals[-1]['outside_by_state_code'] = nm(dict(sorted(p_out.items())))
T('U03', 'Section 8 contracts: national / at member properties / at properties outside the members', [len(cstate), len(c_in), sum(c_out.values())],
  'contracts (contract_number)', "by the property's state_code, never by the contract prefix", ['mfcons', 'mfprops'])
b.totals[-1]['outside_by_property_state'] = nm(dict(sorted(c_out.items())))
T('U04', "Multifamily inspections on HUD's published score file: national / in the members / outside the members", [mf_nat, mf_in, sum(mf_out.values())],
  'inspections (INSPECTION_ID)', 'STATE_NAME of the inspection row (a two-letter code)', ['mfinsp'])
b.totals[-1]['outside_by_state'] = mf_out
T('U05', "Public housing inspections on HUD's published score file: national / in the members / outside the members", [ph_nat, ph_in, sum(ph_out.values())],
  'inspections (INSPECTION_ID)', 'STATE_NAME of the inspection row (a two-letter code)', ['phinsp'])
b.totals[-1]['outside_by_state'] = ph_out
T('U06', 'Tax-credit (LIHTC) projects: national / in the members / outside the members', [len(li_ids), li_in, sum(li_out.values())], 'projects (LIHTC hud_id)',
  'proj_st of the project', ['lihtc'])
b.totals[-1]['outside_by_proj_st'] = li_out
T('U07', 'USAspending award records for HUD programs 14.195, 14.157, 14.181, 14.856 with an action in the search window 2024-10-01 to 2025-09-30: distinct Award IDs / on contracts at member properties / on contracts at properties outside the members',
  [len(aids), cls['in'], sum(a_out.values())], 'award records (Award ID)',
  "an award belongs to a slice only when its Award ID begins with a contract number followed by '-'", ['usa', 'usapull', 'mfcons'])
b.totals[-1]['outside_by_property_state'] = dict(sorted(a_out.items()))
b.totals[-1]['held_by_no_slice'] = {'no_hyphen_equal_to_a_hud_contract_number': cls['eq'], 'no_hyphen_not_a_hud_contract_number': cls['nohy'],
                                    'prefix_is_no_hud_contract_number': cls['pre']}
T('U08', 'CFPB mortgage complaints: national (every state and none) / about the members / outside the members', [cf_tot, cf_in, cf_tot - cf_in], 'complaints (Complaint ID)',
  "CFPB's own count by state code; outside = territories, military addresses and complaints with no state", ['cfpb'])
b.totals[-1]['outside_by_state_code'] = {**cf_out, '(no state)': cf_blank}
b.totals[-1]['index_last_updated'] = cf_updated
T('U09', "Member properties with a Section 8 contract whose HUD published score is 30 or less: in all / jurisdictions with one", [sum(l30.values()), len(l30)],
  'properties (HUD property_id); jurisdictions', 'sum of T13 over the members; each slice lists its own, with the federal money dated after the inspection', ['mfinsp', 'mfprops'])
b.totals[-1]['by_jurisdiction'] = l30
T('U10', "HUD exclusions on SAM.gov's current exclusion list: national / in the members / outside the members / with no state",
  [len(sam_hud), sam_in, sum(sam_out.values()), len(sam_blank)], 'exclusion records (SAM Number)',
  "rows of the SAM public extract where Excluding Agency is HUD, placed by the record's own State / Province (the address on the record, not where any conduct "
  "took place); counted only, never named here", ['sam'])
b.totals[-1]['outside_by_sam_state'] = sam_out
b.totals[-1]['no_state_by_country'] = sam_blank_cty
T('U11', "Federal civil case records coded nature of suit 443 (the codebook's 'Civil Rights Accommodations'): national / in the members' districts / in districts outside the members",
  [fjc_nat, fjc_in, sum(fjc_out.values())], 'case records (FJC row)',
  "DISTRICT of the line, read against the codebook's own district table; a reopened case is a second record", ['fjc', 'fjccut', 'fjccode'])
b.totals[-1]['outside_by_district_state'] = fjc_out
b.totals[-1]['distinct_dockets_national'] = len(fjc_dk)
if V08:
    T('U12', "Individuals HUD lists as or beside an owner, and as or beside a management agent, of a Section 8 property: participant ID and name pairs in the members, "
      "owner side / agent side", pair_in, 'participant ID and name pairs',
      "sum of T46 over the members, read from each pinned manifest; pairs are counted per jurisdiction, so one participant listed in two jurisdictions is two pairs. "
      "Each member names them; the roll-up carries the counts only", ['mfprops', 'namesrule'])
    b.totals[-1]['outside_members_on_the_national_file_owner_side_agent_side'] = pair_out
    T('U13', "Individuals HUD excluded, on SAM.gov's current exclusion list: national / named in the members by SAM Number / held back by the marker screen / "
      "outside the members / with no state on the record", [len(sam_ind), ind_named, ind_held, sum(ind_out.values()), ind_blank], 'exclusion records (SAM Number)',
      "rows of the SAM public extract where Excluding Agency is HUD and Classification is Individual, placed by the record's own State / Province; a row whose own "
      "text marks a tenant or an assistance recipient is held back and counted by its member. Each member names them; the roll-up carries the counts only",
      ['sam', 'namesrule'])
    b.totals[-1]['outside_by_sam_state'] = ind_out
    b.totals[-1]['hud_excluded_firm_rows_whose_notes_the_members_carry'] = firm_notes

if V10:   # 0.6.0: each city on its own line, read from its member's manifest and checked against the pinned tie list
    _T = json.load(open(P(TIES), encoding='utf-8'))
    _cn = {'nyc': 'New York City', 'chi': 'Chicago', 'la': 'Los Angeles', 'sf': 'San Francisco', 'bos': 'Boston', 'phl': 'Philadelphia', 'aus': 'Austin', 'cin': 'Cincinnati',
           'cle': 'Cleveland', 'col': 'Columbus', 'pit': 'Pittsburgh', 'det': 'Detroit', 'ind': 'Indianapolis', 'lou': 'Louisville', 'stl': 'St. Louis'}
    NOPT = ('la', 'ind')   # their files print no map point: unknown, never 0
    PERIOD = {'Louisville': 'last 30 days', 'St. Louis': 'past 90 days'}
    _w = 'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty'.split()
    NCITY, NMEM, NCITY1 = _w[len(_cn)], _w[len(CITY_MAN)], _w[len(_cn) + 1]
    _al = sorted(_cn.values()); CITYLIST = ', '.join(_al[:-1]) + ' and ' + _al[-1]
    if sorted(c for m in CITY_MAN.values() for c in m['city_code_layer']['cities']) != sorted(_cn.values()):
        raise BuildError('the members hold other cities than the tie list')
    _tot = [x for m in CITY_MAN.values() for x in m['totals'] if re.fullmatch(r'T[6-9]\d', x['id']) and 'address text only' not in x['what']]

    ELEV = {}   # Cleveland's count never stands without its largest type

    def city_lines(lst, words):
        out = {}
        for c, nm_ in sorted(_cn.items(), key=lambda x: x[1]):
            w = _T[c][lst]
            tied = sum(bool(e['two_detail'] or e.get('nycha_two_detail')) for e in w['ties'])
            o = {'looked_up': w['tested'], 'with_a_city_record': 'not known' if c in NOPT else tied}
            tt = [x for x in _tot if x['what'].startswith(f'{nm_}, {words}:')]
            main, sep = [x for x in tt if 'separate file' not in x['what']], [x for x in tt if 'separate file' in x['what']]
            if bool(w['tested']) != (len(main) == 1) or (main and (main[0]['value'][0] != w['tested'] or main[0]['value'][1] != ('not known' if c in NOPT else sum(bool(e['two_detail']) for e in w['ties'])))):
                raise BuildError(f'{nm_}, {words}: the member and the tie list differ')
            if tied and c not in NOPT:
                o['city_records'], o['rows_the_city_calls_a_violation'] = main[0]['value'][2:]
                if 'open_violations' in main[0]['split']:
                    o['still_open'] = main[0]['split']['open_violations']
                if c == 'cle':
                    ELEV[lst] = main[0]['split']['by_type'].get('Elevator', 0)
                if 'open_cases' in main[0]['split']:
                    o['cases_still_open'] = main[0]['split']['open_cases']
                if sep:
                    o['records_in_the_separate_file_for_public_housing'] = sep[0]['value'][2]
            out[nm_] = o
        return out
    for uid, lst, words, dk in (('U14', 'assisted', 'HUD-assisted properties', ['mfprops', 'cityties']), ('U15', 'public housing', 'public housing addresses', ['cityties'])):
        _c = city_lines(lst, words)
        T(uid, f'City code records, {words} in {NCITY} cities: HUD addresses looked up / with a city record on both address and map location',
          [sum(x['looked_up'] for x in _c.values()), sum(x['with_a_city_record'] for x in _c.values() if x['with_a_city_record'] != 'not known')], 'HUD addresses',
          "same street address, and HUD and city map points within 250 metres (address and map location match, not an official ID). Each city's own counts are listed by city, in "
          "alphabetical order, and never added up, because each city inspects and publishes in its own way; not known means the city's file does not say which records are violations or, for Indianapolis and Los Angeles, prints no map point; Louisville's file holds only the last 30 days and St. Louis's only the past 90; an "
          'address without a record is not shown to be free of violations', dk)
        b.totals[-1]['by_city'] = _c

if V12:   # 0.8.0: the members' sums, each checked against the national file read here
    _X, _F = HIST3.read_excel(b.doc_paths['histx']), HIST3.read_pdf(b.doc_paths['histp'])
    _st = {p: (_X.get(p) or _F[p])['st'] for p in set(_X) | set(_F)}
    _diff = {p for p in set(_X) & set(_F) if HIST3.pair(_X[p]['rows']) != HIST3.pair(_F[p]['rows'])}

    def hist_count(states):
        L = HIST3.Layer('', '')
        ids = [p for p in _st if states is None or _st[p] in states]
        L.rows = {p: (_X.get(p) or _F[p])['rows'] for p in ids if p not in _diff}
        L.count()
        s8 = lambda ps: sum(p in pstate for p in ps)
        return {'U16': [len(ids), len(L.S), sum(len(v) > 1 for v in L.S.values()), sum(len(v) > 2 for v in L.S.values())], 'U17': [len(L.two), s8(L.two)],
                'U18': [len(L.u60), len(L.low), s8(L.low)], 'U19': [len(L.c1), len(L.c2), len(L.star), len(L.plain)]}

    def hist_member(m):
        v = lambda i: m[i]['value']
        sp = lambda i, k: m[i]['split'][k]
        return {'U16': [v('T101')] + v('T102'), 'U17': [v('T103'), sp('T103', 'on_section_8_file')], 'U18': v('T104') + [sp('T104', 'at_or_below_30_on_section_8_file')],
                'U19': v('T105') + [sp('T105', 'smoke_detector_mark_at_least_once'), sp('T105', 'no_letter_on_any_inspection')]}
    HM = {s: hist_member(MT[s]) for s in MEMBERS}
    _bad = [s for s in MEMBERS if hist_count({s}) != HM[s]]
    _outst = sorted({x or '(blank)' for x in _st.values()} - set(MEMBERS))
    HO = {s: hist_count({s}) for s in _outst}
    HN = hist_count(None)
    add = lambda rows: [sum(x) for x in zip(*rows)]
    if _bad or any(add([HM[s][u] for s in MEMBERS] + [HO[s][u] for s in _outst]) != HN[u] for u in HN):
        raise BuildError(f'inspection history: members and the national file differ: {_bad}')
    if set(_outst) - set(TERR):
        raise BuildError(f'inspection history: a state code that is neither a member nor a territory: {_outst}')
    HD, _pu = "HUD's file dated December 1, 2026", 'properties (HUD property_id)'
    _side = ("sums over the members, each equal to the same count on the national file; the territories stand apart. Joined by HUD property ID only. Each member's own numbers are listed by member, in "
             'alphabetical order of the code, never by count')
    for uid, what, rule, dk in (
            ('U16', f"Multifamily properties the members hold on {HD}: in its Excel or its PDF edition / leaving out those whose editions differ / with two or more scores / with three",
             'an inspection counts when HUD prints both its score and its date', ['histx', 'histp']),
            ('U17', f'Properties whose two latest scores on {HD} are both under 60 (24 CFR 5.711(i): may be referred): in the members / of those, on the Section 8 property file',
             "HUD's published score, the two newest inspections by HUD's Release Date; where an inspection without a score is listed between them the pair is not known and not counted. Whether HUD referred any "
             'of them is not in the file', ['histx', 'histp', 'mfprops']),
            ('U18', f'Properties whose latest score on {HD} is under 60 / 30 or less (24 CFR 5.711(i): shall be referred) / 30 or less and on the Section 8 property file',
             "HUD's published score at the newest inspection that has a score and a date; the date can be many years old", ['histx', 'histp', 'mfprops']),
            ('U19', f"Properties on {HD} with HUD's letter c, at least one life-threatening deficiency, on one or more of their listed scores / on two or more / with HUD's smoke detector asterisk at least "
             'once / with no letter on any score', "the letter and asterisk HUD adds to a score (77 FR 47708). A score with no letter does not say whether hazards were found, so these are the known ones only",
             ['histx', 'histp', 'fr47708'])):
        T(uid, what, add([HM[s][uid] for s in MEMBERS]), _pu, rule + '; ' + _side, dk)
        b.totals[-1]['by_member'] = {s: HM[s][uid] for s in MEMBERS}
        b.totals[-1]['outside_members'] = {s: HO[s][uid] for s in _outst}

# ── gaps ───────────────────────────────────────────────────────────────────────────────────────
G = {}
terr_note = (f"HUD properties {', '.join(f'{s} {k}' for s, k in sorted(p_out.items()) if s in TERR)}; tax-credit projects {', '.join(f'{s} {k}' for s, k in li_out.items() if s in TERR)}; "
             f"award records {', '.join(f'{s} {k}' for s, k in sorted(a_out.items()) if s in TERR)}")
G['terr'] = b.gap('scope_limit', 'Guam, Northern Mariana Islands, U.S. Virgin Islands and American Samoa: in the national files, not yet a slice (' + terr_note + ')',
                  "each territory needs its own slice and its own answer key before it is built", ['territory views of HUD properties, tax-credit projects and federal awards'],
                  'the same national files; a slice per territory')
blank_p = p_out.get('(blank)', 0); blank_c = c_out.get('(blank)', 0)
G['blank'] = b.gap('source_defect', f"{blank_p} HUD Section 8 properties ({blank_c} contracts) with a blank state_code: in no slice",
                   'a property is placed in a slice only by its own state_code', ['state views of these properties'], "HUD's multifamily Section 8 property file")
G['awards'] = b.gap('scope_limit', f"Award records no slice holds under the contract-number rule: {cls['eq']} IDs equal to a contract number with no suffix, "
                    f"{cls['nohy']} with no hyphen that are no contract number, {cls['pre']} whose prefix is no contract number",
                    'an award is tied to a property only through a HUD contract number; place of performance is never used', ['federal money for these awards in any state view'],
                    'USAspending award records and HUD contract files')
G['cfpb'] = b.gap('scope_limit', f"CFPB mortgage complaints outside the 52 members (territories, military addresses, blank state): national total minus the 52 slices, {n(cf_tot - cf_in)} complaints",
                  'a slice holds the complaints CFPB lists under its own state code', ['territory and military views of mortgage complaints'], 'the CFPB complaint database')
V07 = bool(KEY['rollup'].get('gaps_must_name_v0_7'))   # 0.4.0
if V07:
    _held = [x['county'] for x in KEY['rollup']['county_land_records_held_v0_7']]
    if _held != [WA_COUNTY]:
        raise BuildError(f"the key says county land records are held for {_held}; the pinned Washington bundle's manifest says {WA_COUNTY!r}")
    G['state'] = b.gap('source_not_yet_sourced', ("Most state, county and city records are not yet sourced. " if V10 else "State, county and city records are not yet sourced outside Washington. ")
                       + "Held for Washington only: attorney general complaints, state housing law, and Seattle's rental registrations and code records. "
                       + (f"Code records of {NCITY} other cities are held in {NMEM} other members. " if V10 else "") + f"Held for one county only, {WA_COUNTY}: county parcels, tax accounts and sales. "
                       "Held for no state: a business registry, a manufactured-home community registry, eviction filings. Each bundle names what it lacks as its own gaps, never as zero",
                       "the spine is land and owners; the national files cover only the HUD and tax-credit overlay, federal awards and mortgage complaints",
                       ['market-rate owners and sales outside ' + WA_COUNTY, 'manufactured-home communities', 'city registries and code records', 'evictions'],
                       "each state's, county's and city's own offices")
else:
    G['state'] = b.gap('source_not_yet_sourced', 'State and city records (county parcels and sales, business registries, manufactured-home community registries, attorney general complaints, '
                       'city rental registries and code records, state housing law, eviction filings) are sourced only for Washington so far; each other slice names them as its own gaps, never as zero',
                       "the spine is land and owners; the national files cover only the HUD and tax-credit overlay, federal awards and mortgage complaints",
                       ['market-rate owners and sales', 'manufactured-home communities', 'city registries and code records', 'evictions'], "each state's own offices")
G['samout'] = b.gap('scope_limit', "HUD exclusions outside the 52 members: " + ', '.join(f'{s} {v}' for s, v in sam_out.items()) + f" by SAM's state, and {len(sam_blank)} with a blank state "
                     f"(country {', '.join(f'{c} {v}' for c, v in sam_blank_cty.items())})",
                     "a slice holds the HUD exclusions whose record gives its own state; a record with no state is placed in none, even when its country is Puerto Rico",
                     ['territory views of HUD exclusions', 'exclusions whose record gives no state'], 'the SAM.gov public exclusions extract')
G['fjcout'] = b.gap('scope_limit', "443 court records in districts outside the 52 members: " + ', '.join(f'{s} {v}' for s, v in fjc_out.items()),
                    "a slice holds the records of its own federal districts; the territorial courts are not yet a slice",
                    ['territory views of federal civil rights accommodation cases'], 'the FJC Integrated Database civil file')
if V08:
    G['names_local'] = b.gap('source_not_yet_sourced', "Held for one county and one city only (King County and Seattle, Washington): names on deed records, tax account "
                             "attention lines and rental registrations. For every other county and city of every state they are not yet sourced",
                             "each county and city publishes its own land and rental records; none is in a national file",
                             ['the people named on deeds, tax accounts and rental registrations outside King County and Seattle'], "each county's and city's own offices")
    G['officers'] = b.gap('source_not_yet_sourced', "Held for no state: board members and officers of the organizations that own or manage housing, and housing authority "
                          "commissioners. HUD's files name an individual beside an owner or an agent, not a board",
                          "IRS Form 990 Part VII and SAM.gov entity registrations are not yet pulled; HUD's housing authority files give no name",
                          ['who governs an owner organization or a housing authority'], 'IRS Form 990 filings; SAM.gov entity registrations; state business registries')
    G['nomatch'] = b.gap('scope_limit', "No person is matched across files: a name is carried as its record writes it, and the same name on two records is shared text, "
                         "never a shown person",
                         "no file carries an ID for a person, and the files write names in different orders", ['one person seen across owners, exclusions and court records'],
                         'a second identifier on both records')
if V10:
    G['city_only'] = b.gap('source_not_yet_sourced', f"City code records at HUD addresses are held for {NCITY1} cities only: {CITYLIST}, "
                           "and Seattle in Washington's own bundle. For every other city of every state they are not yet sourced, and their counts are unknown, never zero",
                           'each city publishes its own code records, or none', ['code records at HUD addresses in every other city'], "each city's own open data site or code office")
    G['city_id'] = b.gap('no_official_id', 'No official ID ties a city code record to a HUD property: the city files print no HUD number. Indianapolis and Los Angeles print no map point either, so their address '
                         'matches stay in the admin editions of the Indiana and California members', 'a tie rests on the address and the map location, and is labeled so',
                         ["city records at a property's other buildings, or listed at another address"], "a HUD property number on the city record, or a city building number on HUD's file")
if V12:
    G['history'] = b.gap('source_not_yet_sourced', "HUD's December 1, 2026 file holds the last three inspections of multifamily properties only. Not held for any member: earlier inspections, more than one inspection of a "
                         "public housing development, and whether HUD referred any property to its Departmental Enforcement Center",
                         "HUD's research site keeps older inspection files for both kinds of housing, not yet pulled; no public file seen lists referrals",
                         ['two successive scores under 60 for public housing', 'what HUD did after a low score'], "HUD's research site (HUD User); HUD's Real Estate Assessment Center")
GI = lambda k: f'[G:{S(G[k])}]'

# ── reports ────────────────────────────────────────────────────────────────────────────────────
TV = {x['id']: x for x in b.totals}
_tn = [TERR[s] for s in sorted(TERR)]
terr_names = ', '.join(_tn[:-1]) + ' and ' + _tn[-1]
r00 = ['# United States housing: what the national files show', '',
       '_A plain-language summary of the roll-up. Every line ends with the code of the document or gap it rests on; the readable edition prints the codes small and grey._', '',
       '## Scope', '',
       f"- This roll-up stands over {len(MEMBERS)} sealed housing bundles: one for each of the 50 states, the District of Columbia and Puerto Rico. Washington's bundle is its own deeper edition "
       + (f"with its state and city records and the land records of one county, {WA_COUNTY}" if V07 else "with its state and city records")
       + (f"; {len(CITY_MAN)} more ({', '.join(NAMES[s] for s in sorted(CITY_MAN, key=NAMES.get))}) add code records of one, two or three cities each, and the other {len(SLICES) - len(CITY_MAN)} are built from national files only. "
          if V10 else f"; the other {len(SLICES)} are built from national files only. ") + DI('manifest'),
       f"- It carries no property, owner or complaint rows of its own, so nothing is counted twice beside the slices. It counts what no slice holds. {GI('terr')}", '',
       '## Sources', '',
       f"- The same national files every slice pinned: HUD's Section 8 property and contract files, HUD's published inspection scores, HUD's tax-credit database, "
       f"USAspending award records for four HUD rent assistance programs, and the CFPB complaint database. {DI('mfprops')} {DI('usa')} {DI('cfpb')}",
       *([f"- HUD's newer inspection file, dated December 1, 2026, in its Excel and PDF editions, and the federal notice that explains its letters. {DI('histx')} {DI('histp')} {DI('fr47708')}"] if V12 else []),
       f"- SAM.gov's public list of current exclusions, and the federal courts' own case database (the Federal Judicial Center's civil file, cut to nature of suit 443, "
       f"with the codebook that names its districts). {DI('sam')} {DI('fjc')} {DI('fjccode')}", '',
       '## Method', '',
       f"- Each bundle is pinned by its seal, and a bundle's totals are read only when its own fingerprint list matches. Every sum over the {len(MEMBERS)} bundles was checked against the same count "
       f"on the national file, and they agree. {DI('mfprops')} {DI('mfcons')}",
       f"- Nothing here is a score or a ranking of our own, and nothing is put in order by its count. Unknown is never written as zero. {GI('state')}", '',
       '## At a glance: the core numbers', '',
       f"- HUD's Section 8 file lists {n(TV['U02']['value'][0])} properties under {n(TV['U03']['value'][0])} contracts. The {len(MEMBERS)} bundles hold {n(TV['U02']['value'][1])} properties "
       f"and {n(TV['U03']['value'][1])} contracts. {DI('mfprops')} {DI('mfcons')}",
       f"- The other {n(TV['U02']['value'][2])} properties are in Guam, the Northern Mariana Islands and the U.S. Virgin Islands ({sum(v for s, v in p_out.items() if s in TERR)}) "
       f"or have no state on HUD's file ({blank_p}). {GI('terr')} {GI('blank')}",
       f"- {n(TV['U09']['value'][0])} properties with a rent assistance contract, in {TV['U09']['value'][1]} jurisdictions, carry HUD's published score at 30 or less{" on HUD's file of April 8, 2026" if V12 else ''}, the line where HUD's rule "
       f"sends a property to its enforcement center. Each slice lists its own, with the federal money dated after the inspection. {DI('mfinsp')}",
       f"- HUD's tax-credit database lists {n(TV['U06']['value'][0])} projects; the bundles hold {n(TV['U06']['value'][1])}, and {n(TV['U06']['value'][2])} are in {terr_names}. {DI('lihtc')} {GI('terr')}",
       f"- USAspending lists {n(TV['U07']['value'][0])} award records for the four programs with an action dated between October 1, 2024 and September 30, 2025. {n(TV['U07']['value'][1])} tie to a contract at a member property by contract number; "
       f"{n(sum(TV['U07']['held_by_no_slice'].values()))} tie to no HUD contract by that rule and stay out of every slice. {DI('usa')} {GI('awards')}",
       f"- The CFPB lists {n(TV['U08']['value'][0])} mortgage complaints. {n(TV['U08']['value'][1])} are about the {len(MEMBERS)} members; the other {n(TV['U08']['value'][2])} are from territories, "
       f"military addresses or have no state. {DI('cfpb')} {GI('cfpb')}",
       f"- SAM.gov lists {n(TV['U10']['value'][0])} current exclusions made by HUD. {n(TV['U10']['value'][1])} give one of the {len(MEMBERS)} members as their state; "
       f"{TV['U10']['value'][2]} give a territory and {TV['U10']['value'][3]} give no state. "
       + ("Each bundle lists its own and names the firms and the people, by SAM Number; this roll-up carries the counts only." if V08
          else "Each slice counts its own and names only firms; people are counted, never named.") + f" {DI('sam')} {GI('samout')}",
       f"- The federal courts' file holds {n(TV['U11']['value'][0])} civil case records coded 443, civil rights accommodations, which holds housing and "
       f"public accommodation claims together, in {n(TV['U11']['distinct_dockets_national'])} dockets. {n(TV['U11']['value'][1])} are in the members' districts and {TV['U11']['value'][2]} in the territorial courts. "
       f"A case filed is an allegation until its outcome says otherwise. {DI('fjc')} {DI('fjccode')} {GI('fjcout')}", '',
       *([] if not V12 else ["## HUD's December 2026 inspection file", '',
           f"- It lists up to three inspections for each property. The {len(MEMBERS)} bundles hold {n(TV['U16']['value'][0])} multifamily properties from it; {n(TV['U16']['value'][2])} have two or more scores, and "
           f"{n(TV['U16']['value'][3])} have three. {DI('histx')} {DI('histp')}",
           f"- Two latest scores both under 60: {n(TV['U17']['value'][0])} properties, {n(TV['U17']['value'][1])} of them with a rent assistance contract. HUD's rule says such a property may be referred for "
           f"enforcement. {DI('histx')} {DI('histp')} {DI('mfprops')}",
           f"- Latest score 30 or less: {n(TV['U18']['value'][1])} properties, {n(TV['U18']['value'][2])} of them with a rent assistance contract. HUD's rule says such a property shall be referred. Latest score under 60: "
           f"{n(TV['U18']['value'][0])}. {DI('histx')} {DI('histp')} {DI('mfprops')}",
           f"- HUD marked a life-threatening deficiency on at least one listed score of {n(TV['U19']['value'][0])} properties, and on two or more of {n(TV['U19']['value'][1])}. Scores from HUD's newer inspection standard "
           f"carry no mark, so whether more had one is not known; {n(TV['U19']['value'][3])} properties have no mark on any score. {DI('histx')} {DI('histp')} {DI('fr47708')}",
           f"- The file does not say whether HUD referred any property, and some latest scores are many years old. Public housing is not in it. {GI('history')}",
           f"- In the territories, not yet a bundle: {sum(x['U16'][0] for x in HO.values())} properties, {sum(x['U17'][0] for x in HO.values())} of them with two latest scores under 60. {DI('histx')} {DI('histp')} {GI('terr')}", '']),
       *([] if not V10 else ['## City code records', '',
           f"- {NCITY.capitalize()} cities' code records are set beside HUD's addresses in {NMEM} bundles. Each tie is labeled \"address and map location match, not an official ID\". {DI('cityties')} {GI('city_id')}",
           f"- HUD-assisted properties: {n(TV['U14']['value'][0])} addresses were looked up, and {n(TV['U14']['value'][1])} have a city record. Public housing: {n(TV['U15']['value'][0])} addresses were "
           f"looked up, and {n(TV['U15']['value'][1])} have one. Indianapolis and Los Angeles addresses are among those looked up, but none can be counted as having one, because the match can't be checked. An address without a record is not shown to be free of violations. {DI('mfprops')} {DI('cityties')}",
           *[(f"- {c}: {n(x['looked_up'])} HUD-assisted addresses were looked up; how many have a city record is not known, because the city prints no map point and no match can be checked a second way"
              if x['with_a_city_record'] == 'not known' else f"- {c}: {n(x['with_a_city_record'])} of {n(x['looked_up'])} HUD-assisted addresses have a city record")
             + ('' if x['with_a_city_record'] in (0, 'not known') else f"; {n(x['city_records'])} records, and the city's file does not say which are violations" + (f"; {n(x['cases_still_open'])} are cases still open by its own status word" if 'cases_still_open' in x else '') if isinstance(x['rows_the_city_calls_a_violation'], str)
                else f"; {n(x['city_records'])} records, {n(x['rows_the_city_calls_a_violation'])} of them called a violation by the city" + (f", {n(x['still_open'])} still open by its own status word" if 'still_open' in x else ''))
             + (f". The city's file holds only the {PERIOD[c]}" if c in PERIOD else '')
             + (f". {n(ELEV['assisted'])} of the records are about elevators" if c == 'Cleveland' else '')
             + ('. That is, tickets with a finding of responsible; dismissed ones are not counted' if c == 'Detroit' else '')
             + f". {DI('cityties')}" for c, x in TV['U14']['by_city'].items()],
           f"- The cities are listed in alphabetical order. Each inspects and publishes in its own way, so one city's numbers can't be set against another's, and they are not added up. {GI('city_only')}", '']),
       *([] if not V08 else [
           '## People the records name', '',
           f"- Decided by Alexander on December 21, 2026: a system-side person a government record names is named, as the record writes the name. "
           f"Tenants, residents, complainants, applicants and reporters are never named; they are counts only. {DI('namesrule')}",
           f"- This roll-up names no one and carries no rows. The names are in the {len(MEMBERS)} bundles; here are the counts. {DI('manifest')}",
           f"- HUD's Section 8 file lists an individual as or beside an owner in {n(TV['U12']['value'][0])} pairings of participant ID and name across the bundles, and as or beside "
           f"a management agent in {n(TV['U12']['value'][1])}. A participant listed in two jurisdictions is counted in each. {DI('mfprops')}",
           f"- SAM.gov lists {n(TV['U13']['value'][0])} individuals HUD excluded. The bundles name {n(TV['U13']['value'][1])} of them, each by SAM Number; "
           f"{TV['U13']['value'][2]} were held back because the record's own text marked a tenant or an assistance recipient; {TV['U13']['value'][3]} give a territory and "
           f"{TV['U13']['value'][4]} give no state. The state is the address on the exclusion record, not where any conduct took place. {DI('sam')} {GI('samout')}",
           f"- The rules that sort names read a name's words and nothing else, so no party is called a person on the rule alone. The same name on two records is shared "
           f"text, never a shown person. {DI('namesrule')} {GI('nomatch')}",
           f"- Each bundle's admin edition also names first-listed defendants in Fair Housing Act cases the United States brought. Those rest on one row of the court file "
           f"each, so their count is kept to the admin editions and is not given here. {DI('fjc')}", '']),
       '## What these files cannot show', '',
       *([f"- County parcels, tax accounts and sales are held for one county only: {WA_COUNTY}, in Washington's own bundle. For every other county of every state "
          f"they are not yet sourced. {GI('state')}",
          (f"- For every state but Washington, attorney general complaints, city rental registries and state housing law are not yet sourced, and city code records are held for the {NCITY} cities named above only. A business registry, " if V10 else
           f"- For every state but Washington, attorney general complaints, city rental registries and code records and state housing law are not yet sourced. A business registry, ") +
          f"a manufactured-home community registry and eviction filings are held for no state, Washington included. Each bundle lists what it lacks as missing, never as zero. {GI('state')}"]
         if V07 else
         [f"- For every state but Washington, county parcels and sales, business and manufactured-home registries, attorney general complaints, city rental registries and code records, "
          f"state housing law and eviction filings are not yet sourced. Each slice lists them as missing, never as zero. {GI('state')}"]),
       *([] if not V08 else [
           f"- Names on deed records, tax account attention lines and rental registrations are held for one county and one city only: King County and Seattle, "
           f"in Washington's own bundle. {GI('names_local')}",
           f"- Board members and officers of owner organizations, and housing authority commissioners, are held for no state. {GI('officers')}"]),
       f"- The deficiencies behind HUD's published scores and what HUD did after a low score are not in the national files. {DI('mfinsp')}",
       f"- The exclusion list shows only exclusions in force today; ended ones are not on it. The court file cuts party names at 30 characters, and the amount received "
       f"is never read, because the codebook advises against using it. {DI('sam')} {DI('fjccode')}"]
tline = lambda x: (f"- {x['id']}. {x['what']}: {core.fmtv(x['value'])} {x['count_unit']}. Rule: {x['rule']}. "
                   + ''.join(f" {k.replace('_', ' ')}: {json.dumps(x[k], ensure_ascii=False, sort_keys=True)}." for k in sorted(x) if k not in ('id', 'what', 'value', 'count_unit', 'rule', 'doc_ids'))
                   + ' ' + ' '.join(f'[D:{S(d)}]' for d in x['doc_ids']))
r01 = ['# 01. The record', '', '_United States roll-up of the housing federal slices: national totals, one pinned seal per member, and what no slice holds. '
       'No property, owner or complaint rows are carried here. Nothing here is graded, and nothing is put in order by its count._', '', '## Totals', '']
r01 += [tline(x) for x in b.totals]
r01 += ['', '## Pinned members (in alphabetical order of the code)', '']
for p in pins:
    r01.append(f"_{p['jurisdiction']} {NAMES[p['jurisdiction']]}: {p['bundle']}, seal {p['seal']} (sha256 of that bundle's SHA256SUMS; recompute it from the bundle)._")
r01 += ['', '## Document index', '']
for d in sorted(b.documents, key=lambda x: x['doc_id']):
    r01.append(f"- {d['file_name']} ({d['doc_type']}, {d['release']}; {d['source_url']}), sha256 {d['doc_id']}. [D:{S(d['doc_id'])}]")
r02 = ['# 02. Findings', '', f"- No finding definition is run in the roll-up; each slice carries its own findings. {GI('state')}"]
r03 = ['# 03. Gaps and conflicts', '', f"- 0 contradictions. {GI('terr')}", '']
for g in sorted(b.gaps, key=lambda g: g['gap_id']):
    r03.append(f"- {g['gap_type']}: {g['required_item']}. Blocks: {'; '.join(g['blocks'])}. Usually from: {g['where_it_usually_comes_from']}. [G:{S(g['gap_id'])}]")
r04 = ['# 04. Findings packet', '', f"- No findings in the roll-up; each slice carries its own packet. {GI('state')}"]
res = b.write(OUT, {'report/00-synopsis.md': r00, 'report/01-record.md': r01, 'report/02-findings.md': r02, 'report/03-gaps-and-conflicts.md': r03, 'report/04-findings-packet.md': r04},
              {'answer_key': ANSWER_KEY_ARG, 'pins': pins, 'supersedes': SUP, 'members': MEMBERS,
               'rollup_note': "Pins one sealed bundle per member (seal = sha256 of the member's SHA256SUMS), listed under pins in this manifest. Washington is pinned by its own bundle "
                              f"({KEY['scope']['washington']['folder']}, the seal the key pins). Carries national totals and what no slice holds; no property, owner or complaint rows; no findings."})
meta_p = os.path.join(OUT, 'export_meta.json')
meta = json.load(open(meta_p))
meta['built_by'] = 'Claude (housing lane)'
open(meta_p, 'w').write(json.dumps(meta, sort_keys=True, ensure_ascii=False, indent=1) + '\n')
print(json.dumps(res, indent=1))
