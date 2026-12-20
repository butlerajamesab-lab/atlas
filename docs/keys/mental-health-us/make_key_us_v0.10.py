#!/usr/bin/env python3
"""Writes US_MENTAL_HEALTH_FEDERAL_SLICE_KEY v0.10 from key v0.9 and the sealed v6 slices and roll-up, before builder 0.7.0
is written and before anything is built under v0.10. No number is typed by hand.

Why: WA mental health bundle v18 (WA key v0.23) adds the residential care settings that DSHS lists with a behavior support
contract or as an enhanced services facility (3,206 settings, their own population). Alexander's standing rule of 2026-12-20
03:23 UTC: what WA carries, every state carries, with WA as the proof set; where a state has nothing equivalent, the state
gets a named gap. No federal file lists the residential care settings a state contracts with for behavior support, and these
federal slices carry federal files only (as they do for state licensing lists, court competency waits and protection and
advocacy reports). So v7 adds one gap to each slice (and one to the roll-up) naming that state source, cites it in report 03,
in synopsis section 5 and under "What public files cannot show", and changes nothing else. Washington's slice names the
Washington mental health bundle, which carries the settings. The gap does not say any state lacks such a list: it says the
list is not in the federal files and is not read for the slice.

What v0.10 adds:
- per_jurisdiction[st].residential_support_v0.10: the gap as the slice must carry it (gap_id = sha256 of 'gap_type|required_item').
- per_jurisdiction[st].unchanged_from_v6: the v6 slice pinned (seal; every sealed file other than manifest.json, gaps.json,
  slim_index.json, report 00 and report 03 by its SHA256SUMS line; gaps; report 03; synopsis; slim index without gaps and
  supersedes; manifest totals).
- rollup.residential_support_v0.10 and rollup.unchanged_from_v6 the same way (report 01 compared with slice pin lines reduced
  to PIN, since every slice seal changes).
- X49, X50, X53 and X54 (the v5 pins) also set aside the v0.10 gap and the lines citing it (set_aside_v0.10); traps X56 to X59.
v0.9 is kept beside this file, unchanged.
Usage: python3 -I make_key_us_v0.10.py <key_v0.9.json> <parent folder of the sealed v6 slices and roll-up> <out.json>
"""
import hashlib, json, os, re, sys
K = json.load(open(sys.argv[1])); V6 = sys.argv[2]; OUT = sys.argv[3]
assert K['version'] == '0.9'
sha = lambda s: hashlib.sha256(s.encode('utf-8')).hexdigest()
fsha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
sj = lambda x: json.dumps(x, sort_keys=True, ensure_ascii=False)
items_sha = lambda xs: sha('\n'.join(sorted(sj(x) for x in xs)))
GT = 'source_not_federal'
MOVE = {'manifest.json', 'data/gaps.json', 'data/slim_index.json', 'report/00-synopsis.md', 'report/03-gaps-and-conflicts.md'}


def sums_of(b):
    out = {}
    for l_ in open(os.path.join(b, 'SHA256SUMS'), encoding='utf-8').read().splitlines():
        h_, p_ = l_.split(None, 1)
        out[p_.strip().lstrip('*')] = h_
    return out


def gap_entry(item, why, blocks, where):
    return {'gap_id': sha(GT + '|' + item), 'gap_type': GT, 'required_item': item, 'why_required': why, 'blocks': blocks,
            'where_it_usually_comes_from': where}


def gap_for(st, nm):
    if st == 'WA':
        return gap_entry('Residential care settings in Washington that DSHS lists with a behavior support contract or as an enhanced services facility are not '
                         'in the federal files and are not carried in this slice; the Washington mental health bundle carries them',
                         'no federal file lists the residential care settings a state contracts with for behavior support',
                         ['those settings beside the hospitals in this slice'],
                         'DSHS adult family home, assisted living and enhanced services facility lookups (carried in the Washington mental health bundle)')
    return gap_entry(f'Residential care settings in {nm} that the state contracts with for behavior support, or lists as enhanced services settings, are not in '
                     'the federal files and are not read for this slice',
                     'no federal file lists the residential care settings a state contracts with for behavior support; in Washington, DSHS lists adult family homes '
                     'and assisted living facilities with an expanded community services contract, and enhanced services facilities',
                     [f'a count of residential care settings under behavior support contracts in {nm}'],
                     f'{nm} Medicaid long-term care or behavioral health agency')


def first_fact(text):
    return [l_ for l_ in text.split('\n') if l_.startswith('- ')][0]


K['version'] = '0.10'
K['written_before'] = 'builder 0.7.0 and any build or grade under v0.10'
K['basis'] = list(K['basis']) + [
    "v0.10 (WA key v0.23 added the DSHS residential settings with behavior support contracts as WA bundle v18; Alexander's standing rule of 2026-12-20 03:23 UTC): "
    "every slice and the roll-up name that state source as a gap, because no federal file carries it; nothing else changes from the sealed v6 slices and roll-up."]
K['recount']['key_writer_v0.10'] = 'make_key_us_v0.10.py (reads the sealed v6 slices and roll-up; no new source file is read)'
K['template']['gaps_v0.10'] = {'residential_support': {
    'gap_type': GT,
    'rule': ("every slice carries exactly one gap of per_jurisdiction[st].residential_support_v0.10, every field as written there; report 03 has one line citing it; "
             "synopsis section 5 has one line citing it that holds every string of synopsis_section_5_must; '## What public files cannot show' has one line citing it. "
             "The gap says the settings are not in the federal files and are not read for the slice (WA: not carried in the slice; the Washington mental health "
             "bundle carries them). It does not say a state lacks such a list.")}}
K['template']['synopsis']['synopsis_section_5_must_v0.10'] = ['Residential care settings', 'behavior support', 'not in the federal files']
K['set_aside_v0.10'] = {'gap': 'residential_support',
                        'rule': ("X49 and X50 (slices, pinned to v5) and X53 and X54 (roll-up, pinned to v5) also set aside the v0.10 gap: its gaps.json item, its report 03 line, "
                                 "and every synopsis line citing it; the gap counts they expect grow by one")}
n = 0
for st, E in K['per_jurisdiction'].items():
    name = f'{st.lower()}-mental-health-federal-cms-2026q3-v6'
    b = os.path.join(V6, name, 'bundle')
    seal = fsha(os.path.join(b, 'SHA256SUMS'))
    sums = sums_of(b)
    for p_ in sums:
        if p_ in MOVE:
            assert fsha(os.path.join(b, p_)) == sums[p_], (st, p_)
    gaps = json.load(open(os.path.join(b, 'data', 'gaps.json')))
    nm = [re.match(r'Psychiatric places in (.+) licensed only by the state', g['required_item']) for g in gaps]
    nm = [m.group(1) for m in nm if m]
    assert len(nm) == 1, st
    nm = nm[0]
    rep03 = open(os.path.join(b, 'report', '03-gaps-and-conflicts.md'), encoding='utf-8').read()
    syn = open(os.path.join(b, 'report', '00-synopsis.md'), encoding='utf-8').read()
    si = json.load(open(os.path.join(b, 'data', 'slim_index.json')))
    man = json.load(open(os.path.join(b, 'manifest.json')))
    G = gap_for(st, nm)
    assert G['gap_id'] not in {g['gap_id'] for g in gaps}
    first03 = first_fact(rep03)
    m03 = re.search(r'\[G:([0-9a-f]{12})\]', first03)
    E['residential_support_v0.10'] = G
    E['unchanged_from_v6'] = {
        'bundle': name, 'seal': seal,
        'file_sha256': {p_: h_ for p_, h_ in sorted(sums.items()) if p_ not in MOVE},
        'gaps_sha256': items_sha(gaps), 'gaps_count': len(gaps),
        'report_03_sha256': sha(rep03), 'report_03_first_line': first03,
        'synopsis_sha256': sha(syn),
        'slim_index_rest_sha256': sha(sj({k_: v_ for k_, v_ in si.items() if k_ not in ('gaps', 'supersedes')})),
        'totals_sha256': sha(sj(man['totals'])),
        'rule': ("v7 = v6 plus the gap residential_support_v0.10, its report 03 line and the synopsis lines citing it. So: every sealed file other than manifest.json, "
                 "data/gaps.json, data/slim_index.json, report 00 and report 03 equals file_sha256; gaps minus the new gap hash to gaps_sha256 and number gaps_count + 1; "
                 "report 03 without the new gap's line equals v6's byte for byte and its first fact line is report_03_first_line (it keeps citing the gap v6 cites); "
                 "the synopsis without every line citing the new gap equals v6's byte for byte; the slim index without gaps and supersedes equals v6's, and its gaps equal "
                 "gaps.json as {gap_id, gap_type, required_item, blocks} in gap_id order; manifest totals equal v6's; the manifest supersedes line names this v6 slice "
                 "and its seal")}
    assert m03 and m03.group(1) != G['gap_id'][:12]
    assert E['bundle_name'] == name
    E['bundle_name'] = f'{st.lower()}-mental-health-federal-cms-2026q3-v7'
    n += 1

RU = K['rollup']
rname = 'us-mental-health-federal-cms-2026q3-v6'
rb = os.path.join(V6, rname, 'bundle')
rseal = fsha(os.path.join(rb, 'SHA256SUMS'))
rsums = sums_of(rb)
RMOVE = MOVE | {'report/01-record.md'}
for p_ in rsums:
    if p_ in RMOVE:
        assert fsha(os.path.join(rb, p_)) == rsums[p_], p_
rgaps = json.load(open(os.path.join(rb, 'data', 'gaps.json')))
rrep = {f: open(os.path.join(rb, 'report', f), encoding='utf-8').read() for f in ('00-synopsis.md', '01-record.md', '03-gaps-and-conflicts.md')}
rman = json.load(open(os.path.join(rb, 'manifest.json')))
PIN_LINE = re.compile(r'^_([A-Z]{2}) ([^:]+): [a-z]{2}-mental-health-federal-cms-2026q3-v\d+, seal [0-9a-f]{64} ', re.M)
pin_normal = lambda text: PIN_LINE.sub(lambda m: f'_{m.group(1)} {m.group(2)}: PIN ', text)
assert len(PIN_LINE.findall(rrep['01-record.md'])) == len(K['per_jurisdiction'])
assert not re.search(r'[0-9a-f]{64}', rrep['00-synopsis.md'])
RG = gap_entry("Residential care settings that a state contracts with for behavior support are not in the federal files; each slice names them for its jurisdiction, "
               "and the Washington mental health bundle carries Washington's",
               'no federal file lists the residential care settings a state contracts with for behavior support',
               ['a national count of residential care settings under state behavior support contracts'],
               "each state's Medicaid long-term care or behavioral health agency")
assert RG['gap_id'] not in {g['gap_id'] for g in rgaps}
first03r = first_fact(rrep['03-gaps-and-conflicts.md'])
assert first03r == RU['unchanged_from_v5']['report_03_first_line']
RU['residential_support_v0.10'] = RG
RU['unchanged_from_v6'] = {
    'bundle': rname, 'seal': rseal,
    'file_sha256': {p_: h_ for p_, h_ in sorted(rsums.items()) if p_ not in RMOVE},
    'gaps_sha256': items_sha(rgaps), 'gaps_count': len(rgaps),
    'report_03_sha256': sha(rrep['03-gaps-and-conflicts.md']), 'report_03_first_line': first03r,
    'synopsis_sha256': sha(rrep['00-synopsis.md']),
    'report_01_pin_normal_sha256': sha(pin_normal(rrep['01-record.md'])),
    'totals_sha256': sha(sj(rman['totals'])),
    'pin_line_rule': "a slice pin line of report 01 reads '_<ST> <name>: <bundle>, seal <64 hex> ...'; reduced to '_<ST> <name>: PIN ...'",
    'rule': ("roll-up v7 = v6 plus the gap residential_support_v0.10, its report 03 line, the synopsis line citing it, and the 52 new slice pins. So: every sealed file "
             "other than manifest.json, data/gaps.json, report 00, report 01 and report 03 equals file_sha256; gaps minus the new gap hash to gaps_sha256 and number "
             "gaps_count + 1; report 03 without the new gap's line equals v6's and its first fact line is report_03_first_line (the state-sources gap, as every version "
             "has); the synopsis without every line citing the new gap equals v6's; report 01 with every slice pin line reduced to PIN equals v6's reduced the same "
             "way; manifest totals equal v6's; the manifest supersedes line names this v6 roll-up and its seal; the manifest pins name the 52 v7 slices")}
RU['synopsis']['cannot_show_must_cite_gaps'] = sorted(set(RU['synopsis']['cannot_show_must_cite_gaps']) | {RG['gap_id']})
RU['bundle_name'] = 'us-mental-health-federal-cms-2026q3-v7'
K['template']['bundle_name_rule'] = '<jurisdiction, lower case>-mental-health-federal-cms-2026q3-v7'

K['traps']['X49'] = K['traps']['X49'] + ' [v0.10: also sets aside the lines citing the v0.10 gap (set_aside_v0.10)]'
K['traps']['X50'] = K['traps']['X50'] + ' [v0.10: also sets aside the v0.10 gap and its report 03 line; gaps v5 + 2 (set_aside_v0.10)]'
K['traps']['X53'] = K['traps']['X53'] + ' [v0.10: also sets aside the v0.10 roll-up gap and its report 03 line; gaps v5 + 3 (set_aside_v0.10)]'
K['traps']['X54'] = K['traps']['X54'] + ' [v0.10: also sets aside the lines citing the v0.10 roll-up gap (set_aside_v0.10)]'
K['traps']['X56'] = ("slice: the v0.10 gap is carried exactly as per_jurisdiction[st].residential_support_v0.10 (every field); report 03 has exactly one line citing it; "
                     "synopsis section 5 has exactly one line citing it, holding every string of synopsis_section_5_must_v0.10; '## What public files cannot show' has "
                     "exactly one line citing it")
K['traps']['X57'] = 'slice unchanged from v6 (per_jurisdiction[st].unchanged_from_v6): everything its rule lists'
K['traps']['X58'] = ("roll-up: the v0.10 gap is carried exactly as rollup.residential_support_v0.10; report 03 has exactly one line citing it; '## What public files "
                     "cannot show' has exactly one line citing it; the manifest pins name exactly the 52 v7 slices, each with the seal of its SHA256SUMS")
K['traps']['X59'] = 'roll-up unchanged from v6 (rollup.unchanged_from_v6): everything its rule lists'
K['changes_from_v0.9'] = [{'what': ('one gap per slice and one in the roll-up for the residential care settings a state contracts with for behavior support (WA bundle '
                                    "v18's layer), cited in report 03 and the synopsis; pins of the sealed v6 slices and roll-up; X49, X50, X53, X54 set the gap aside; "
                                    'X56 to X59 added'),
                           'why': ("Alexander's standing rule (2026-12-20 03:23 UTC): what WA carries, every state carries; no federal file lists these settings, "
                                   'so each jurisdiction names them as a state source')}]
json.dump(K, open(OUT, 'w'), indent=1, ensure_ascii=False)
print('written', OUT, 'slices', n, 'roll-up gap', RG['gap_id'][:12], 'WA gap', K['per_jurisdiction']['WA']['residential_support_v0.10']['gap_id'][:12])
