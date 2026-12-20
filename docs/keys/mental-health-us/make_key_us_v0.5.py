#!/usr/bin/env python3
"""Writes US_MENTAL_HEALTH_FEDERAL_SLICE_KEY v0.5 from key v0.4 and the sealed v3 slices and roll-up. No number is typed by hand:
every number a synopsis must show is read from the v3 slice's (or roll-up's) own sealed totals and data files.

v0.5 adds one thing to every slice and to the roll-up: a plain-language synopsis at the front of the bundle, report/00-synopsis.md,
inside the seal, every line cited so shared check 7 verifies it, every number taken from the sealed bundle, the readable editions
printing it right after the cover. Why: Alexander, 2026-12-20 07:36 UTC ("Every lane, vertical lane should have a human readable
easily readable synopsis attached to the front of the packet bundle"), and his standing rule of 03:23 UTC (what is done in one state
is done in every state; WA bundle v16 carried the synopsis first, WA key v0.18). Nothing else moves: every v3 data file, total and
report 01 to 04 stays as sealed. v0.4 is kept beside this file, unchanged.
Usage: python3 -I make_key_us_v0.5.py <key_v0.4.json> <v3 slices parent (holds every <st>-...-v3 and us-...-v3)> <out.json>
"""
import hashlib, json, os, re, sys
K = json.load(open(sys.argv[1])); V3 = sys.argv[2]
assert K['version'] == '0.4'
sha = lambda s: hashlib.sha256(s.encode('utf-8')).hexdigest()
fsha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
NAMES = {'AK': 'Alaska', 'AL': 'Alabama', 'AR': 'Arkansas', 'AZ': 'Arizona', 'CA': 'California', 'CO': 'Colorado', 'CT': 'Connecticut',
         'DC': 'District of Columbia', 'DE': 'Delaware', 'FL': 'Florida', 'GA': 'Georgia', 'HI': 'Hawaii', 'IA': 'Iowa', 'ID': 'Idaho',
         'IL': 'Illinois', 'IN': 'Indiana', 'KS': 'Kansas', 'KY': 'Kentucky', 'LA': 'Louisiana', 'MA': 'Massachusetts', 'MD': 'Maryland',
         'ME': 'Maine', 'MI': 'Michigan', 'MN': 'Minnesota', 'MO': 'Missouri', 'MS': 'Mississippi', 'MT': 'Montana', 'NC': 'North Carolina',
         'ND': 'North Dakota', 'NE': 'Nebraska', 'NH': 'New Hampshire', 'NJ': 'New Jersey', 'NM': 'New Mexico', 'NV': 'Nevada', 'NY': 'New York',
         'OH': 'Ohio', 'OK': 'Oklahoma', 'OR': 'Oregon', 'PA': 'Pennsylvania', 'PR': 'Puerto Rico', 'RI': 'Rhode Island', 'SC': 'South Carolina',
         'SD': 'South Dakota', 'TN': 'Tennessee', 'TX': 'Texas', 'UT': 'Utah', 'VA': 'Virginia', 'VT': 'Vermont', 'WA': 'Washington',
         'WI': 'Wisconsin', 'WV': 'West Virginia', 'WY': 'Wyoming'}
n = lambda v: f'{v:,}' if isinstance(v, int) else str(v)
pl = lambda k, one, many: one if k == 1 else many   # the builder's own plural rule; groups below use word stems where the form varies
DATA = ('records', 'quotes', 'gaps', 'contradictions', 'documents', 'entities', 'findings', 'law', 'routing', 'spine', 'records_spine')
SL_H = ['## Scope', '## Sources', '## Method', '## At a glance: the core numbers', '## 1. Hospitals and their inspections', '## 2. Owners',
        '## 3. Prescribers', '## 4. Money', '## 5. Beyond the hospitals', '## What public files cannot show']
RU_H = ['## Scope', '## Sources', '## Method', '## At a glance: the core numbers', '## 1. Hospitals and their inspections', '## 2. Prescribers',
        '## 3. Money', '## 4. Beyond the hospitals', '## What public files cannot show']
METHOD = [['official IDs'], ['self-reported'], ['only a name or an address', 'admin edition'], ['missing', 'never counted as zero'], ['never named']]


def unchanged(b, with_slim=True):
    u = {'bundle': os.path.basename(os.path.dirname(b)), 'seal': fsha(os.path.join(b, 'SHA256SUMS')),
         'data_file_sha256': {k: fsha(os.path.join(b, 'data', k + '.json')) for k in DATA if os.path.exists(os.path.join(b, 'data', k + '.json'))},
         'totals_sha256': sha(json.dumps(json.load(open(os.path.join(b, 'manifest.json')))['totals'], sort_keys=True, ensure_ascii=False)),
         'report_sha256': {r: fsha(os.path.join(b, 'report', r)) for r in sorted(os.listdir(os.path.join(b, 'report')))}}
    assert sorted(u['report_sha256']) == ['01-record.md', '02-findings.md', '03-gaps-and-conflicts.md', '04-findings-packet.md'], b
    if with_slim:
        si = json.load(open(os.path.join(b, 'data', 'slim_index.json')))
        u['slim_index_without_supersedes_sha256'] = sha(json.dumps({k: v for k, v in si.items() if k != 'supersedes'}, sort_keys=True, ensure_ascii=False))
    return u


def tot_ints(totals):
    """Every whole number in a bundle's totals values (lists and dicts walked)."""
    out = set()
    def walk(v):
        if isinstance(v, bool): return
        if isinstance(v, int): out.add(v)
        elif isinstance(v, (list, tuple)): [walk(x) for x in v]
        elif isinstance(v, dict): [walk(x) for x in v.values()]
    for t in totals: walk(t['value'])
    return out


PIN_LINE = re.compile(r'^_([A-Z]{2}) ([^:]+): [a-z]{2}-mental-health-federal-cms-2026q3-v\d+, seal [0-9a-f]{64} ', re.M)


def pin_normal(text):
    """The roll-up's report 01 names every slice bundle and its seal; those lines move with the slices (v3 to v4) by design.
    This form replaces each such slice name and seal with PIN, so everything else in the report can be held byte for byte."""
    return PIN_LINE.sub(lambda m: f'_{m.group(1)} {m.group(2)}: PIN ', text)


def gap_ids(gaps, nm):
    """The slice's gaps by the builder's gap keys, found by the wording the v3 builder gave each one."""
    pre = {'ipf': 'CMS psychiatric quality figures are reported by each facility', 'unitwhole': 'QCOR citations at general hospitals with psychiatric unit beds',
           'rxafter': 'Whether any 2024 Part D claim of a listed prescriber', 'partd': 'Medicare Part D prescriber records cover Part D claims only',
           'pastexcl': 'Past exclusions that were later reinstated', 'state_licensing': f'Psychiatric places in {nm} licensed only by the state',
           'court_competency': 'Waits for court-ordered competency', 'pa_reports': f"Reports of {nm}'s protection and advocacy system",
           'unit_owners': 'Owner rows for the general hospitals with psychiatric unit beds', 'bridge': 'Links between owner-file individuals and prescribers',
           'moneymiss': f'Roster hospitals in {nm} with no FY2024', 'unitmoney': f"Amounts in the {nm} general hospitals' cost reports",
           'findings': 'Finding definitions of the WA line', 'excltype': 'What each LEIE exclusion type code means',
           'samhsaid': f'SAMHSA FindTreatment listings for {nm} are self-reported', 'samhsanoread': f'SAMHSA FindTreatment listings for {nm}: the FindTreatment API guide'}
    out = {}
    for k, p in pre.items():
        m = [g['gap_id'] for g in gaps if g['required_item'].startswith(p)]
        assert len(m) <= 1, (nm, k)
        if m: out[k] = m[0]
    assert len(out) == len(gaps), (nm, sorted(out), len(gaps))
    return out


K['version'] = '0.5'
K['written'] = '2026-12-20'
K['written_before'] = 'builder 0.5.0 (the plain-language synopsis, report/00-synopsis.md, in every slice and the roll-up) and the rebuild of every slice and the roll-up under it as -v4'
K['basis'] = list(K['basis']) + [
    'Alexander, 2026-12-20 07:36 UTC: "Every lane, vertical lane should have a human readable easily readable synopsis attached to the front of the packet bundle." '
    'WA bundle v16 carried it first (WA key v0.18); the housing lane\'s convention, relayed by the coordinator: report/00-synopsis.md inside the seal, every line cited, '
    'the readable PDF printing it right after the cover.']
K['recount'] = dict(K['recount'], key_writer='make_key_us_v0.5.py',
                    note_v0_5='no recount: v0.5 changes no count; every number the synopsis must show is read from the sealed v3 slice it restates')
T = K['template']
T['builder'] = 'build_mh_federal_slice.py 0.5.0 (written after this key)'
T['bundle_name_rule'] = '<jurisdiction, lower case>-mental-health-federal-cms-2026q3-v4'
T['shared_checker_sha256_prefix'] = '4f1a2f9a'
T['shared_checker_note'] = ('4f1a2f9a = 613d16d0 plus additive allowances only (the optional report/00-synopsis.md, held to checks 7 and 12 when present; '
                            'optional compressed explorer copies); 909991e2 is kept beside it')
T['synopsis'] = {
    'file': 'report/00-synopsis.md',
    'title_rule': "'# ' + the jurisdiction's name + ' mental health facilities: what public records show' (roll-up: 'United States')",
    'headings_in_order_slice': SL_H, 'headings_in_order_rollup': RU_H,
    'intro_rule': 'the line after the title is one italic line (skipped by check 7)',
    'ban_words_regex': r'\b(score[sd]?|scoring|rank(s|ed|ing|ings)?|rating[s]?|rated|stars?|worst|best|top|highest|lowest|leading|grade[sd]?|risk[sy]?|dangerous|confidence)\b',
    'number_rule': ('every number in a synopsis fact line, with its citation codes removed, appears in the bundle\'s own sealed manifest totals (what, value, '
                    'count unit or rule), in a document release or read date, in the required item of a gap the same line cites, or is the count of the '
                    'bundle\'s documents or law rows; numbers are compared with commas removed'),
    'group_rule': 'each group of section_must appears together in one fact line of that section; a group item that begins with a digit must stand at a number boundary',
    'visibility_rule': 'no synopsis line cites a quote, record or finding whose visibility is admin',
    'gap_rule': "every gap of the bundle is cited somewhere in the synopsis, and each gap in cannot_show_must_cite_gaps in a line of '## What public files cannot show'",
    'ban_numbers_rule': 'no line holds a sum of two or three populations that are never added together (roster hospitals, Part D prescribers, SAMHSA listings)',
    'pdf_rule': 'the readable editions print the synopsis right after the cover, without the codes (renderer; not graded by this key)'}

for st, E in sorted(K['per_jurisdiction'].items()):
    nm = NAMES[st]
    b = os.path.join(V3, E['bundle_name'], 'bundle')
    assert E['bundle_name'].endswith('-v3') and os.path.isdir(b), st
    man = json.load(open(os.path.join(b, 'manifest.json')))
    tv = {t['id']: t['value'] for t in man['totals']}
    docs = json.load(open(os.path.join(b, 'data', 'documents.json'))); law = json.load(open(os.path.join(b, 'data', 'law.json')))
    gaps = json.load(open(os.path.join(b, 'data', 'gaps.json')))
    GI = gap_ids(gaps, nm)
    read = 'N41' in tv
    N01, N02, N03, N04, N05, N07, N08, N09, N10 = (tv[k] for k in ('N01', 'N02', 'N03', 'N04', 'N05', 'N07', 'N08', 'N09', 'N10'))
    N12, N13, N15, N16, N17, N33, N34, N35, N36 = (tv[k] for k in ('N12', 'N13', 'N15', 'N16', 'N17', 'N33', 'N34', 'N35', 'N36'))
    assert N04 == E['N04_roster_psych_unit_together'] and N16[0] == E['N16_partd_prescribers_opioid_shown_blank_antipsych65_shown_blank'][0]
    M = {'## Scope': [[f"{N04[2]} {nm} hospital", 'psychiatric beds'], [n(N16[0]), 'never added together'] + ([n(tv['N41'][0])] if read else ['unknown, not zero'])],
         '## Sources': [[f"{len(docs)} source document"]],
         '## Method': METHOD,
         '## At a glance: the core numbers': [
             [f"{N04[2]} hospital", f"{N04[0]} psychiatric hospital", f"{n(N02)} bed", f"{N04[1]} general", f"{n(N03[1])} psychiatric unit bed"],
             [f"{n(N08[2])} citation", f"{N08[3]} of the {N01[0]}", n(N09[0]), n(N09[2]), n(N09[4])],
             [f"{N17[1]} of the {n(N16[0])}", 'exclusion list'],
             [f"{N13[1]} {pl(N13[1], 'person', 'people')}", f"{N12[2]} organization"],
             [f"{N36[1]} of the {N36[2]}"]]
         + ([[f"{n(N10[1])} citation", 'whole hospital'], [f"{N07[1]} of the {N03[0]}"]] if N03[0] else []),
         '## 1. Hospitals and their inspections': [[f"{N01[0]} {nm} psychiatric hospital number", f"{N01[1]} active"], [f"{N05[0]}", 'psychiatric residential treatment'],
                                                   [n(N08[4]), 'condition-level', n(N08[5])]],
         '## 2. Owners': [[f"{N12[2]} organization", f"{N13[0]} individual owner record", f"{N13[1]} {pl(N13[1], 'person', 'people')}"], [n(N15[0]), n(N15[1]), 'owner ID']],
         '## 3. Prescribers': [[f"{n(N16[0])} {nm} prescriber"], ([f"{N17[1]}", N17[2], N17[3]] if N17[1] else ['None is on the current federal exclusion list'])],
         '## 4. Money': [([n(N33[0]), n(N34[0]), n(N34[1]), 'blank', 'not zero'] if N33[0] else ['no fiscal year 2024 cost report'])]
                        + ([[n(N35[0]), 'whole hospital']] if N03[0] else []),
         '## 5. Beyond the hospitals': [([f"{n(tv['N41'][0])} listing", 'no facility ID'] if read else ['no state ID', 'unknown, not zero']),
                                        ['licensed only by the state'], ['competency'], ['protection and advocacy']]}
    roster, presc = N04[2], N16[0]
    lst = tv['N41'][0] if read else 0
    sums = {roster + presc} | ({roster + lst, presc + lst, roster + presc + lst} if read else set())
    own_vals = tot_ints(man['totals'])
    kept = {x for x in sums if x not in own_vals}   # a sum that is also one of the slice's own totals is a legitimate number there, not a ban
    E['synopsis'] = {'title': f'# {nm} mental health facilities: what public records show', 'section_must': M,
                     'must_cite_gaps_anywhere': sorted(GI.values()),
                     'cannot_show_must_cite_gaps': sorted(v for k, v in GI.items() if k != 'unitmoney'),
                     'ban_numbers': sorted({n(x) for x in kept} | {str(x) for x in kept})}
    if sums - kept:
        E['synopsis']['ban_numbers_not_banned_because_also_a_total'] = sorted(sums - kept)
    E['unchanged_from_v3'] = unchanged(b)
    E['bundle_name'] = f'{st.lower()}-mental-health-federal-cms-2026q3-v4'

RU = K['rollup']
rb = os.path.join(V3, RU['bundle_name'], 'bundle')
assert RU['bundle_name'].endswith('-v3') and os.path.isdir(rb)
rman = json.load(open(os.path.join(rb, 'manifest.json'))); rt = {t['id']: t['value'] for t in rman['totals']}
rdocs = json.load(open(os.path.join(rb, 'data', 'documents.json'))); rg = json.load(open(os.path.join(rb, 'data', 'gaps.json')))
N20, N21, N22, N23, N25, N26, N29, N30, N31 = (rt[k] for k in ('N20', 'N21', 'N22', 'N23', 'N25', 'N26', 'N29', 'N30', 'N31'))
N37, N38, N39, N43, N44, N45 = (rt[k] for k in ('N37', 'N38', 'N39', 'N43', 'N44', 'N45'))
RU['synopsis'] = {
    'title': '# United States mental health facilities: what public records show',
    'section_must': {
        '## Scope': [[f"{n(N22[0])} hospitals", f"{N22[1]} jurisdictions", 'psychiatric beds'], [n(N30), n(N43[0]), 'never added together']],
        '## Sources': [[f"{len(rdocs)} source documents", f"{N22[1]} slices"]],
        '## Method': METHOD,
        '## At a glance: the core numbers': [[f"{n(N22[0])} hospitals", f"{n(N20[1])} psychiatric hospitals", f"{n(N21[0])} general", f"{n(N21[1])} psychiatric unit beds"],
                                             [f"{N29[1]} of the {n(N26[1])}", 'exclusion list'], [f"{n(N39[1])} of the {n(N39[2])}"], [f"{n(N43[0])} listings", f"{N43[2]} jurisdictions"]],
        '## 1. Hospitals and their inspections': [[n(N20[0]), n(N20[1]), f"{N20[2]} jurisdictions"], [n(N23[0]), n(N23[1]), f"{N23[2]} states"], [n(N25)]],
        '## 2. Prescribers': [[n(N26[0]), n(N30), n(N31[0])], [n(N29[1])]],
        '## 3. Money': [[n(N37[0]), n(N38[0]), 'whole hospital']],
        '## 4. Beyond the hospitals': [[n(N43[0]), 'no facility ID'], [n(N44[0]), 'shared detail'], [f"{N45[0]}", 'another state'], ['Puerto Rico', 'no state ID']]},
    'must_cite_gaps_anywhere': sorted(g['gap_id'] for g in rg),
    'cannot_show_must_cite_gaps': sorted(g['gap_id'] for g in rg),
    'ban_numbers': sorted({n(x) for x in (N22[0] + N30, N22[0] + N43[0], N30 + N43[0], N22[0] + N30 + N43[0])}
                          | {str(x) for x in (N22[0] + N30, N22[0] + N43[0], N30 + N43[0], N22[0] + N30 + N43[0])})}
RU['unchanged_from_v3'] = unchanged(rb, with_slim=False)
r01 = open(os.path.join(rb, 'report', '01-record.md'), encoding='utf-8').read()
assert len(PIN_LINE.findall(r01)) == len(K['per_jurisdiction']) and r01.count('-v3') == len(K['per_jurisdiction'])
del RU['unchanged_from_v3']['report_sha256']['01-record.md']
RU['unchanged_from_v3']['report_01_pin_normal_sha256'] = sha(pin_normal(r01))
RU['unchanged_from_v3']['report_01_rule'] = ('report 01 equals v3\'s once every slice line "_XX Name: <slice bundle>, seal <64 hex> " is reduced to "_XX Name: PIN " '
                                             '(pin_normal in make_key_us_v0.5.py); each such line of v4 names that jurisdiction\'s -v4 bundle and the seal the roll-up pins')
_ru_ban = {N22[0] + N30, N22[0] + N43[0], N30 + N43[0], N22[0] + N30 + N43[0]}
_ru_kept = {x for x in _ru_ban if x not in tot_ints(rman['totals'])}
RU['synopsis']['ban_numbers'] = sorted({n(x) for x in _ru_kept} | {str(x) for x in _ru_kept})
if _ru_ban - _ru_kept:
    RU['synopsis']['ban_numbers_not_banned_because_also_a_total'] = sorted(_ru_ban - _ru_kept)
RU['bundle_name'] = 'us-mental-health-federal-cms-2026q3-v4'
RU['pins_rule_v0.5'] = 'the v4 roll-up pins the v4 slices (per_jurisdiction.bundle_name) by their seals; nothing else in the roll-up moves except the synopsis and the supersedes line'

K['traps']['X34'] = ('synopsis present and in order: report/00-synopsis.md exists and is listed in SHA256SUMS; its first line is the synopsis title; the next non-empty line is '
                     'italic; the ## headings are exactly template.synopsis headings (slice or roll-up), in order, each followed by at least one fact line')
K['traps']['X35'] = 'every synopsis fact line carries a citation code that resolves to exactly one bundle item; none cites a quote, record or finding marked admin'
K['traps']['X36'] = 'template.synopsis.number_rule holds on every synopsis fact line'
K['traps']['X37'] = 'no synopsis line holds a ban_numbers value at a number boundary or a word matching template.synopsis.ban_words_regex (case-insensitive)'
K['traps']['X38'] = 'synopsis.section_must: every group appears together in one fact line of its section (template.synopsis.group_rule)'
K['traps']['X39'] = 'template.synopsis.gap_rule: every gap cited somewhere; cannot_show_must_cite_gaps cited under the cannot-show heading'
K['traps']['X40'] = ('nothing else moves (unchanged_from_v3): the data files listed there, the manifest totals and reports 01 to 04 are byte-identical to the sealed v3 bundle\'s; '
                     'a slice\'s slim_index equals v3\'s except supersedes; in the roll-up, report 01 equals v3\'s under report_01_rule, and its slice lines name the pinned -v4 slices')
K['changes_from_v0.4'] = [{'what': 'report/00-synopsis.md in every slice and the roll-up (X34 to X40); bundle names -v4; shared checker 4f1a2f9a',
                           'why': "Alexander's words of 2026-12-20 07:36 UTC and his standing rule of 03:23 UTC; WA bundle v16 first (WA key v0.18)"}]
json.dump(K, open(sys.argv[3], 'w'), indent=1, ensure_ascii=False)
print('written v0.5', len(K['per_jurisdiction']), RU['bundle_name'])
print(json.dumps(K['per_jurisdiction']['HI']['synopsis'], ensure_ascii=False)[:1500])
