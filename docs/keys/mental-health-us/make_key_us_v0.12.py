#!/usr/bin/env python3
"""Writes US_MENTAL_HEALTH_FEDERAL_SLICE_KEY v0.12 from key v0.11, the sealed v8 slices and roll-up, and the independent recount
key_recount_us_v0.12.py, before builder 0.9.0 is written and before anything is built under v0.12. No number is typed by hand:
every CCN comes from the recount output (the raw POS file), every pin from the sealed v8 files.

Why: Alexander's standing rule, unknown is never zero. In each v8 slice, report 01's table of psychiatric hospitals (every status)
prints the POS field BED_CNT in its "Beds listed" column, and where the POS record leaves BED_CNT empty it prints 0. The recount
finds 4 such hospitals among the 1,436 rows of the 52 tables: AR 044025, FL 104088, PR 404010 and TX 454162, all active. The
hospital-by-hospital view (key v0.11) already holds their bed cells as blank on the record, citing the POS record, and the
roll-up's view section already says 4 psychiatric hospitals are blank on the record. Only the table printed a 0.

The one change (national v9):
- In a slice whose table holds such a hospital, that row's "Beds listed" cell reads "blank on the record", and one note line
  follows the table: it names each such hospital (CCN and name as CMS lists it), says the cell is never printed as 0 and that
  N02 (the sum of BED_CNT) adds nothing for it, citing the POS document and each hospital's POS record. No total changes.
- Everything else is v8 as sealed: the 48 slices without such a hospital differ from v8 only in the manifest's version fields;
  the roll-up differs only in its pins of the 52 v9 slices and its manifest's version fields.

What v0.12 adds:
- template.blank_beds_v0.12: the cell text, the note line's form and placement.
- per_jurisdiction[st]: blank_beds_v0.12 (the CCNs, the expected v9 rows, the note line and its cites), unchanged_from_v8
  (the sealed v8 slice pinned), bundle_name v9.
- rollup: unchanged_from_v8 (the sealed v8 roll-up pinned), bundle_name v9.
- not_run_from_v0.12: X68 and X70 pin v8 to v7 (supersedes line and the files v8 changed by design). Each passed on v8 (graded
  2026-12-20 under v0.11, 53 of 53), and X71 (slices) and X72 (roll-up) pin v9 to v8 byte for byte apart from the one change, so
  every earlier pin still holds through v8. Same precedent as not_run_from_v0.11. The not_run_from_v0.11 list still applies.
- regression_wa_v0.12: the WA slice and WA bundle v19 hold no empty bed count; noted for the WA builder's next version.
- traps X71 and X72.
v0.11 is kept beside this file, unchanged.
Usage: python3 -I make_key_us_v0.12.py <key_v0.11.json> <parent folder of the sealed v8 slices and roll-up> <recount output json> <out.json>
"""
import hashlib, json, os, re, sys
K = json.load(open(sys.argv[1], encoding='utf-8')); V8 = sys.argv[2]; RC = sys.argv[3]; OUT = sys.argv[4]
assert K['version'] == '0.11'
R = json.load(open(RC, encoding='utf-8'))
assert R['from_version'] == 'v8' and R['key_from'] == 'v0.11' and len(R['per_jurisdiction']) == 52
sha = lambda s: hashlib.sha256(s.encode('utf-8')).hexdigest()
fsha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
sj = lambda x: json.dumps(x, sort_keys=True, ensure_ascii=False)
S12 = lambda h: h[:12]
HEADER = '| CCN | Name as listed | City | Subtype | Status | Beds listed | Psychiatric quality row | QCOR citations 2010 to 2026 | Owner rows | Records |'
CELL = 'blank on the record'
SLICE_MOVE = {'manifest.json', 'report/01-record.md'}
SLICE_MAN_MOVE = ['answer_key', 'builder', 'scope', 'slice_note', 'supersedes']
ROLL_MOVE = {'manifest.json', 'report/01-record.md'}
ROLL_MAN_MOVE = ['answer_key', 'builder', 'scope', 'pins', 'supersedes']


def sums_of(b):
    out = {}
    for line in open(os.path.join(b, 'SHA256SUMS'), encoding='utf-8'):
        if line.strip():
            h, p = line.rstrip('\n').split('  ', 1)
            out[p] = h
    return out


def note_line(items):
    """items: [(ccn, name as listed)]"""
    named = '; '.join(f'{c} {n}' for c, n in items)
    return ('- Beds listed reads "blank on the record" where the CMS POS record leaves the bed count empty: it is never printed as 0, '
            f'and N02 adds nothing for it: {named}.')


T = K['template']
T['blank_beds_v0.12'] = {
    'table_header': HEADER,
    'cell_text': CELL,
    'cell_rule': ('in the table of psychiatric hospitals (every status) in report 01, the "Beds listed" cell of a hospital whose CMS POS record leaves '
                  'BED_CNT empty (not a whole number) reads exactly cell_text; every other cell of every row is as v8 printed it'),
    'note_line_form': note_line([('<CCN>', '<name as listed>')]),
    'note_line_rule': ('only in a slice whose table holds such a hospital: right after the table\'s last row come one empty line, then the note line '
                       'with its cites (the POS document, then each named hospital\'s POS record, in CCN order), then the empty line v8 already had'),
    'why': 'unknown is never zero (Alexander\'s standing rule); the recount (key_recount_us_v0.12.py) reads the raw POS file',
}

n_blank = 0
for st in sorted(K['per_jurisdiction']):
    E = K['per_jurisdiction'][st]
    RJ = R['per_jurisdiction'][st]
    name8 = E['bundle_name']
    assert name8 == RJ['bundle_v8'] and name8.endswith('-v8')
    b = os.path.join(V8, name8, 'bundle')
    sums = sums_of(b)
    for p_, h_ in sums.items():
        assert fsha(os.path.join(b, p_)) == h_, (st, p_)
    seal = fsha(os.path.join(b, 'SHA256SUMS'))
    rep_text = open(os.path.join(b, 'report', '01-record.md'), encoding='utf-8').read()
    rep = rep_text.split('\n')
    i = rep.index(HEADER)
    first, last = RJ['table_first_row_index_in_report_01'], RJ['table_last_row_index_in_report_01']
    assert first == i + 2 and rep[last].startswith('| ') and not rep[last + 1].startswith('| ')
    assert rep[last + 1] == '', (st, rep[last + 1][:60])
    recs = {r['record_id']: r for r in json.load(open(os.path.join(b, 'data', 'records.json'), encoding='utf-8'))}
    cv = E['cross_vector_v0.11']
    n02 = [l_ for l_ in rep if l_.startswith('- N02. ')]
    assert len(n02) == 1
    dpos = re.findall(r'\[D:([0-9a-f]{12})\]', n02[0])
    assert len(dpos) == 1
    ccns = RJ['blank_bed_ccns']
    rows_v9, items, cites = {}, [], [f'D:{dpos[0]}']
    for c in ccns:
        line = [l_ for l_ in rep[first:last + 1] if l_.startswith(f'| {c} | ')]
        assert len(line) == 1
        parts = line[0].split(' | ')
        assert parts[5] == RJ['v8_printed_for_blank'][c] == '0'
        rid = cv['pos_record_ids'][c]
        f_ = recs[rid]['fields']
        assert f_['PRVDR_NUM'] == c and (f_['BED_CNT'] or '').strip() == '' and parts[1] == f_['FAC_NAME']
        parts[5] = CELL
        rows_v9[c] = ' | '.join(parts)
        items.append((c, f_['FAC_NAME']))
        cites.append(f'R:{S12(rid)}')
    n_blank += len(ccns)
    E['blank_beds_v0.12'] = {
        'ccns': ccns,
        'rows_v9': rows_v9,
        'note_line': note_line(items) if ccns else None,
        'note_cites': cites if ccns else [],
        'rule': ('report 01 of v9: the table rows of these CCNs equal rows_v9; when ccns is not empty, the table is followed by one empty line and '
                 'note_line with note_cites; when ccns is empty, report 01 equals v8\'s byte for byte'),
    }
    man = json.load(open(os.path.join(b, 'manifest.json'), encoding='utf-8'))
    E['unchanged_from_v8'] = {
        'bundle': name8, 'seal': seal,
        'file_sha256': {p_: h_ for p_, h_ in sorted(sums.items()) if p_ not in SLICE_MOVE},
        'report_01_sha256': sha(rep_text),
        'manifest_moves': SLICE_MAN_MOVE,
        'manifest_rest_sha256': sha(sj({k_: v_ for k_, v_ in man.items() if k_ not in SLICE_MAN_MOVE})),
        'manifest_scope_rest_sha256': sha(sj({k_: v_ for k_, v_ in man['scope'].items() if k_ != 'answer_key'})),
        'rule': ('v9 = v8 with the one change. So: SHA256SUMS lists exactly the files v8 lists; every sealed file other than manifest.json and report '
                 '01 equals file_sha256; report 01, with each blank_beds_v0.12 row\'s "Beds listed" cell set back to 0 and the empty line and note '
                 'line after the table taken out, equals v8\'s (report_01_sha256); the manifest without manifest_moves equals v8\'s, its scope '
                 'without answer_key equals v8\'s, and its supersedes line names this v8 slice and its seal'),
    }
    E['bundle_name'] = name8[:-2] + 'v9'
assert n_blank == R['empty_bed_counts'] == 4

RU = K['rollup']
rname = RU['bundle_name']
assert rname == 'us-mental-health-federal-cms-2026q3-v8'
rb = os.path.join(V8, rname, 'bundle')
rsums = sums_of(rb)
for p_, h_ in rsums.items():
    assert fsha(os.path.join(rb, p_)) == h_, p_
rseal = fsha(os.path.join(rb, 'SHA256SUMS'))
rrep = open(os.path.join(rb, 'report', '01-record.md'), encoding='utf-8').read()
PIN_LINE = re.compile(r'^_([A-Z]{2}) ([^:]+): [a-z]{2}-mental-health-federal-cms-2026q3-v\d+, seal [0-9a-f]{64} ', re.M)
pin_normal = lambda text: PIN_LINE.sub(lambda m: f'_{m.group(1)} {m.group(2)}: PIN ', text)
assert len(PIN_LINE.findall(rrep)) == 52
rman = json.load(open(os.path.join(rb, 'manifest.json'), encoding='utf-8'))
assert [p['bundle'] for p in rman['pins']] == sorted(K['per_jurisdiction'][s]['bundle_name'][:-2] + 'v8' for s in K['per_jurisdiction'])
RU['unchanged_from_v8'] = {
    'bundle': rname, 'seal': rseal,
    'file_sha256': {p_: h_ for p_, h_ in sorted(rsums.items()) if p_ not in ROLL_MOVE},
    'report_01_pin_normal_sha256': sha(pin_normal(rrep)),
    'pin_line_rule': "a slice pin line of report 01 reads '_<ST> <name>: <bundle>, seal <64 hex> ...'; reduced to '_<ST> <name>: PIN ...'",
    'manifest_moves': ROLL_MAN_MOVE,
    'manifest_rest_sha256': sha(sj({k_: v_ for k_, v_ in rman.items() if k_ not in ROLL_MAN_MOVE})),
    'manifest_scope_rest_sha256': sha(sj({k_: v_ for k_, v_ in rman['scope'].items() if k_ != 'answer_key'})),
    'rule': ('roll-up v9 = v8 with the 52 v9 slices pinned. So: SHA256SUMS lists exactly the files v8 lists; every sealed file other than manifest.json '
             'and report 01 equals file_sha256; report 01 with every slice pin line reduced to PIN equals v8\'s reduced the same way; the manifest '
             'without manifest_moves equals v8\'s, its scope without answer_key equals v8\'s, its supersedes line names this v8 roll-up and its seal, '
             'and its pins name exactly the 52 v9 slices (bundle_name of each jurisdiction) with the seals of their SHA256SUMS'),
}
RU['bundle_name'] = 'us-mental-health-federal-cms-2026q3-v9'
T['bundle_name_rule'] = '<jurisdiction, lower case>-mental-health-federal-cms-2026q3-v9'

WA = K['per_jurisdiction']['WA']['blank_beds_v0.12']
assert WA['ccns'] == []
K['regression_wa_v0.12'] = {
    'wa_slice_empty_bed_counts': 0,
    'wa_bundle_v19': 'wa-mental-health-facilities-cms-2026q3-v19 (seal f88d86484dc35f0bb827e50220af8c3215f8df680b6f93a68f13903949b8ef88)',
    'rule': ('no Washington psychiatric hospital has an empty bed count on the POS record (recount), so the WA slice and WA bundle v19 print every bed '
             'count as CMS lists it; the WA builder (build_mh_bundle.py 0.19.0) prints an empty count the same way v8 did (int(BED_CNT or 0)), so '
             'its next version takes the same fix, with no change to any WA number'),
}

K['not_run_from_v0.12'] = {
    'X68': 'slice pinned to v7 (supersedes line and the files v8 changed by design). Passed on v8 (53 of 53 under v0.11); X71 pins v9 to v8',
    'X70': 'roll-up pinned to v7. Passed on v8 under v0.11; X72 pins v9 to v8',
    'why_no_win_is_lost': ('every v8 slice and the v8 roll-up passed X68 and X70 under v0.11 (2026-12-20, 53 of 53); X71 and X72 prove v9 equals v8 byte '
                           'for byte apart from the declared change, so what each pin protected is still in v9 exactly as v8 held it'),
}
K['version'] = '0.12'
K['written_before'] = 'builder 0.9.0 and any build or grade under v0.12'
TR = K['traps']
TR['X71'] = ('slice: report 01\'s psychiatric hospital table prints "blank on the record", never 0, for each CCN of blank_beds_v0.12 (row equals rows_v9), '
             'followed by one empty line and the note line with its cites where there is such a CCN; and the slice is unchanged from v8 '
             '(per_jurisdiction[st].unchanged_from_v8): everything its rule lists')
TR['X72'] = ('roll-up: unchanged from v8 (rollup.unchanged_from_v8): everything its rule lists, with the pins naming exactly the 52 v9 slices and their '
             'seals')
K['changes_from_v0.11'] = [{'what': ('report 01\'s psychiatric hospital table prints "blank on the record", never 0, where the CMS POS record leaves the bed '
                                     'count empty (4 hospitals: AR 044025, FL 104088, PR 404010, TX 454162), with one note line after the table in those '
                                     '4 slices; no total changes; pins of the sealed v8 slices and roll-up; X68 and X70 not run (passed on v8; X71 and X72 '
                                     'pin v9 to v8); X71 and X72 added'),
                            'why': 'Alexander\'s standing rule: unknown is never zero'}]
json.dump(K, open(OUT, 'w'), indent=1, ensure_ascii=False)
print('written', OUT, 'empty bed counts', n_blank, {s: K['per_jurisdiction'][s]['blank_beds_v0.12']['ccns'] for s in K['per_jurisdiction']
                                                     if K['per_jurisdiction'][s]['blank_beds_v0.12']['ccns']})
