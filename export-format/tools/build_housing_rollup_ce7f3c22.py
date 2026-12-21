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
import collections, hashlib, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bundle_core as core
from bundle_core import Bundle, BuildError, S
from python_calamine import CalamineWorkbook

VERSION = '0.2.0'   # 0.1.1: Washington's seal must equal the one the key pins (code review on atlas PR 162)
# 0.2.0 (2026-12-20, national key v0.3): the manifest names the roll-up it supersedes (key rollup.supersedes), the title names the edition,
# Washington's folder comes from the key, and the synopsis lead says the readable edition prints its codes small and grey (v24 layout)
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
    if st == 'WA' and sha_b(sums) != KEY['scope']['washington']['seal']:
        raise BuildError(f"WA: the bundle given has seal {sha_b(sums)}, not the edition the key pins ({KEY['scope']['washington']['seal']})")
    pins.append({'jurisdiction': st, 'bundle': folder, 'seal': sha_b(sums)})
summ = lambda tid, f=lambda x: x['value']: sum(f(MT[s][tid]) for s in MEMBERS)

# ── national files ─────────────────────────────────────────────────────────────────────────────
SUP = KEY['rollup'].get('supersedes')
if SUP and not re.fullmatch(r'us-housing-federal-2026-12-v\d+ \(seal [0-9a-f]{64}\)', SUP):
    raise BuildError('rollup.supersedes in the key is not "<folder> (seal <sha256>)"')
ED = ', second version' if SUP else ''
b = Bundle(f'Housing, United States roll-up of the federal slices{ED} (HUD, USAspending, CFPB national files)', os.path.abspath(__file__),
           'export.bundle_builder.housing_federal_rollup', VERSION,
           {'domain': 'housing', 'files': 'national federal files only', 'pins': "one sealed slice per jurisdiction, and Washington's own bundle for Washington",
            'answer_key': ANSWER_KEY_ARG})
PARTY = {'hud': 'U.S. Department of Housing and Urban Development', 'huduser': 'U.S. Department of Housing and Urban Development (HUD User)',
         'usa': 'U.S. Department of the Treasury, USAspending.gov API', 'cfpb': 'Consumer Financial Protection Bureau', 'lane': 'Housing lane (this project)'}
DOCS = [('mfprops', 'MF-Properties-with-Assistance-Sec8-Contracts1.xlsx', 'hud_release_file', 'hud'),
        ('mfcons', 'MF-Assistance-Sec8-Contracts1.xlsx', 'hud_release_file', 'hud'),
        ('mfinsp', 'multifamily_physical_inspection_scores_04082026.xlsx', 'hud_release_file', 'huduser'),
        ('phinsp', 'public_housing_physical_inspection_scores_04082026.xlsx', 'hud_release_file', 'huduser'),
        ('lihtc', 'LIHTCPUB.xlsx', 'hud_release_file', 'huduser'),
        ('usa', 'usa_fy25_pbra_programs.jsonl', 'api_read', 'usa'),
        ('usapull', 'pull_usa_programs.py', 'lane_pull_script', 'lane'),
        ('cfpb', 'cfpb_mortgage_aggs.json', 'api_read', 'cfpb')]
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

# ── every sum over the members must equal the same count on the national file ──────────────────────
checks = [('T01 properties', summ('T01'), len(p_in)), ('T03 contracts', summ('T03'), len(c_in)), ('T07 multifamily inspections', summ('T07'), mf_in),
          ('T10 public housing inspections', summ('T10'), ph_in), ('T15 tax-credit projects', summ('T15'), li_in),
          ('T11 award records', summ('T11', lambda x: x['split']['award_records']), cls['in']), ('T22 CFPB complaints', summ('T22'), cf_in)]
bad = [f'{w}: members {a} vs national file {c}' for w, a, c in checks if a != c]
if bad:
    raise BuildError('sum over the members differs from the national file: ' + '; '.join(bad))
if len(p_in) + sum(p_out.values()) != len(pstate) or len(c_in) + sum(c_out.values()) != len(cstate):
    raise BuildError('properties or contracts do not add up to the national file')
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
G['state'] = b.gap('source_not_yet_sourced', 'State and city records (county parcels and sales, business registries, manufactured-home community registries, attorney general complaints, '
                   'city rental registries and code records, state housing law, eviction filings) are sourced only for Washington so far; each other slice names them as its own gaps, never as zero',
                   "the spine is land and owners; the national files cover only the HUD and tax-credit overlay, federal awards and mortgage complaints",
                   ['market-rate owners and sales', 'manufactured-home communities', 'city registries and code records', 'evictions'], "each state's own offices")
GI = lambda k: f'[G:{S(G[k])}]'

# ── reports ────────────────────────────────────────────────────────────────────────────────────
TV = {x['id']: x for x in b.totals}
_tn = [TERR[s] for s in sorted(TERR)]
terr_names = ', '.join(_tn[:-1]) + ' and ' + _tn[-1]
r00 = ['# United States housing: what the national files show', '',
       '_A plain-language summary of the roll-up. Every line ends with the code of the document or gap it rests on; the readable edition prints the codes small and grey._', '',
       '## Scope', '',
       f"- This roll-up stands over {len(MEMBERS)} sealed housing bundles: one for each of the 50 states, the District of Columbia and Puerto Rico. Washington's bundle is its own deeper edition "
       f"with its state and city records; the other {len(SLICES)} are built from national files only. {DI('manifest')}",
       f"- It carries no property, owner or complaint rows of its own, so nothing is counted twice beside the slices. It counts what no slice holds. {GI('terr')}", '',
       '## Sources', '',
       f"- The same national files every slice pinned: HUD's Section 8 property and contract files, HUD's published inspection scores, HUD's tax-credit database, "
       f"USAspending award records for four HUD rent assistance programs, and the CFPB complaint database. {DI('mfprops')} {DI('usa')} {DI('cfpb')}", '',
       '## Method', '',
       f"- Each bundle is pinned by its seal, and a bundle's totals are read only when its own fingerprint list matches. Every sum over the {len(MEMBERS)} bundles was checked against the same count "
       f"on the national file, and they agree. {DI('mfprops')} {DI('mfcons')}",
       f"- Nothing here is a score or a ranking of our own, and nothing is put in order by its count. Unknown is never written as zero. {GI('state')}", '',
       '## At a glance: the core numbers', '',
       f"- HUD's Section 8 file lists {n(TV['U02']['value'][0])} properties under {n(TV['U03']['value'][0])} contracts. The {len(MEMBERS)} bundles hold {n(TV['U02']['value'][1])} properties "
       f"and {n(TV['U03']['value'][1])} contracts. {DI('mfprops')} {DI('mfcons')}",
       f"- The other {n(TV['U02']['value'][2])} properties are in Guam, the Northern Mariana Islands and the U.S. Virgin Islands ({sum(v for s, v in p_out.items() if s in TERR)}) "
       f"or have no state on HUD's file ({blank_p}). {GI('terr')} {GI('blank')}",
       f"- {n(TV['U09']['value'][0])} properties with a rent assistance contract, in {TV['U09']['value'][1]} jurisdictions, carry HUD's published score at 30 or less, the line where HUD's rule "
       f"sends a property to its enforcement center. Each slice lists its own, with the federal money dated after the inspection. {DI('mfinsp')}",
       f"- HUD's tax-credit database lists {n(TV['U06']['value'][0])} projects; the bundles hold {n(TV['U06']['value'][1])}, and {n(TV['U06']['value'][2])} are in {terr_names}. {DI('lihtc')} {GI('terr')}",
       f"- USAspending lists {n(TV['U07']['value'][0])} award records for the four programs with an action dated between October 1, 2024 and September 30, 2025. {n(TV['U07']['value'][1])} tie to a contract at a member property by contract number; "
       f"{n(sum(TV['U07']['held_by_no_slice'].values()))} tie to no HUD contract by that rule and stay out of every slice. {DI('usa')} {GI('awards')}",
       f"- The CFPB lists {n(TV['U08']['value'][0])} mortgage complaints. {n(TV['U08']['value'][1])} are about the {len(MEMBERS)} members; the other {n(TV['U08']['value'][2])} are from territories, "
       f"military addresses or have no state. {DI('cfpb')} {GI('cfpb')}", '',
       '## What these files cannot show', '',
       f"- For every state but Washington, county parcels and sales, business and manufactured-home registries, attorney general complaints, city rental registries and code records, "
       f"state housing law and eviction filings are not yet sourced. Each slice lists them as missing, never as zero. {GI('state')}",
       f"- The deficiencies behind HUD's published scores and what HUD did after a low score are not in the national files. {DI('mfinsp')}"]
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
