#!/usr/bin/env python3
"""Writes US_MENTAL_HEALTH_FEDERAL_SLICE_KEY v0.13 from key v0.12, the sealed v9 slices and roll-up, and the independent recount
key_recount_us_v0.13.py, before builder 0.10.0 is written and before anything is built under v0.13. No name and no number is typed
by hand: every name comes from the recount output (the raw OIG file), every pin from the sealed v9 files.

Why: Alexander's names rule (2026-12-20, restated 2026-12-21): a system actor that a government source names is named; only people
harmed by the system are protected. Each v9 slice carries its HHS OIG exclusion list (LEIE) records with 9 fields and leaves out
the four name fields the OIG file prints on every row (LASTNAME, FIRSTNAME, MIDNAME, BUSNAME). The Prism lane's names check found
it on 2026-12-21. An excluded licensed provider is a system actor named in a government file, so the name is carried.

The one change (national v10):
- Each LEIE record carries LASTNAME, FIRSTNAME, MIDNAME and BUSNAME exactly as the OIG file prints them, beside the 9 fields v9
  carried. The record id is the hash of the stream and the fields, so each LEIE record gets a new id. UPIN, DOB, ADDRESS, CITY and
  ZIP stay out: the names rule is about names, and an individual's birth date and street address are not needed to name them.
- Report 01's exclusion table gains one column, "Name, as the OIG list prints it", and one line before the table says how the name
  is printed and that the join is still the NPI alone.
- On the exclusions spine, an LEIE row's name_as_listed is the OIG name (BUSNAME when the list prints one, else
  "LASTNAME, FIRSTNAME MIDNAME" with a blank part dropped), no longer empty. The Part D row keeps its CMS name. The NPI stays the
  only join; no row is matched by name.
- The manifest's record_columns_kept and prescribers_note say so.
- Everything else is v9 as sealed. A slice with no LEIE record differs from v9 only in its manifest. The roll-up carries no LEIE
  record; it differs only in its pins of the 52 v10 slices and its manifest.

What v0.13 adds:
- template.leie_names_v0.13; template.streams.oig_leie_exclusion_prescriber.fields gains the four names and .never loses them.
- per_jurisdiction[st]: leie_names_v0.13 (each record's names, new record id, table row and spine row), unchanged_from_v9 (the
  sealed v9 slice pinned, with the exact content expected of every file that moves), bundle_name v10.
- rollup: unchanged_from_v9, bundle_name v10.
- not_run_from_v0.13: X71 and X72 pin v9 to v8. Each passed on v9 (graded 2026-12-20/21 under v0.12, 53 of 53), and X73 and X74
  pin v10 to v9 apart from the one change, so the blank-bed win and every earlier pin still hold through v9.
- traps X73 (slice) and X74 (roll-up).
v0.12 is kept beside this file, unchanged.
Usage: python3 -I make_key_us_v0.13.py <key_v0.12.json> <parent folder of the sealed v9 slices and roll-up> <recount output json> <out.json>
"""
import hashlib, json, os, re, sys
K = json.load(open(sys.argv[1], encoding='utf-8')); V9 = sys.argv[2]; RC = sys.argv[3]; OUT = sys.argv[4]
assert K['version'] == '0.12'
R = json.load(open(RC, encoding='utf-8'))
assert R['from_version'] == 'v9' and R['key_from'] == 'v0.12' and len(R['per_jurisdiction']) == 52
sha = lambda s: hashlib.sha256(s.encode('utf-8')).hexdigest()
fsha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
sj = lambda x: json.dumps(x, sort_keys=True, ensure_ascii=False)
S12 = lambda h: h[:12]
STREAM = 'oig_leie_exclusion_prescriber'
NAMES = ['LASTNAME', 'FIRSTNAME', 'MIDNAME', 'BUSNAME']
KEPT_V9 = ['NPI', 'GENERAL', 'SPECIALTY', 'EXCLTYPE', 'EXCLDATE', 'REINDATE', 'WAIVERDATE', 'WVRSTATE', 'STATE']
FIELDS = NAMES + KEPT_V9
LEFT_OUT = ['UPIN', 'DOB', 'ADDRESS', 'CITY', 'ZIP']
assert R['name_fields'] == NAMES and R['carried_in_v9'] == KEPT_V9 and R['still_left_out'] == LEFT_OUT
HEADER_V9 = re.compile(r'^\| NPI \| Prescriber, as CMS Part D lists it \| Part D year \| LEIE exclusion type \| LEIE exclusion date \| Reinstatement or waiver date printed \| Records \((\[D:[0-9a-f]{12}\]) (\[D:[0-9a-f]{12}\])\) \|$')
HEADER_FORM = '| NPI | Prescriber, as CMS Part D lists it | Name, as the OIG list prints it | Part D year | LEIE exclusion type | LEIE exclusion date | Reinstatement or waiver date printed | Records ({partd} {leie}) |'
RULE_V9 = '|---|---|---|---|---|---|---|'
RULE_V10 = '|---|---|---|---|---|---|---|---|'
NOTE = ('- Each row\'s name is printed as the OIG list gives it: last name, then first and middle name, or the business name when the list prints one. '
        'The join is still the NPI alone, never the name.')
COLS_SLICE_V9 = KEPT_V9 + ['(names, UPIN, birth date and address left out)']
COLS_SLICE = FIELDS + ['(UPIN, birth date and address left out)']
COLS_ROLL_V9 = KEPT_V9
COLS_ROLL = FIELDS
PNOTE_V9 = ('Every prescriber with Part D claims in 2024 whose Part D state is this jurisdiction is carried, named as CMS publishes the row; prescribers on the '
            'current federal exclusion list are joined to it by NPI only; the LEIE rows carry no name.')
PNOTE = ('Every prescriber with Part D claims in 2024 whose Part D state is this jurisdiction is carried, named as CMS publishes the row; prescribers on the '
         'current federal exclusion list are joined to it by NPI only; each LEIE row carries the name as the OIG list prints it (LASTNAME, FIRSTNAME, MIDNAME, '
         'BUSNAME), without UPIN, birth date or address.')
SLICE_MOVE = {'manifest.json', 'report/01-record.md', 'data/records.json', 'data/records_spine.json', 'data/spine.json'}
SLICE_MAN_MOVE = ['answer_key', 'builder', 'scope', 'slice_note', 'supersedes', 'prescribers_note', 'record_columns_kept']
ROLL_MOVE = {'manifest.json', 'report/01-record.md'}
ROLL_MAN_MOVE = ['answer_key', 'builder', 'scope', 'pins', 'supersedes', 'record_columns_kept']


def name_as_listed(o):
    """BUSNAME when the list prints one; else LASTNAME, then FIRSTNAME and MIDNAME (a blank part dropped)."""
    if o['BUSNAME'].strip():
        return o['BUSNAME'].strip()
    rest = ' '.join(x.strip() for x in (o['FIRSTNAME'], o['MIDNAME']) if x.strip())
    return o['LASTNAME'].strip() + (', ' + rest if rest else '')


def sums_of(b):
    out = {}
    for line in open(os.path.join(b, 'SHA256SUMS'), encoding='utf-8'):
        if line.strip():
            h, p = line.rstrip('\n').split('  ', 1)
            out[p] = h
    return out


def spine_row_id(row):
    return sha('spine|' + sj({k: v for k, v in row.items() if k != 'spine_row_id'}))


T = K['template']
T['leie_names_v0.13'] = {
    'stream': STREAM,
    'fields_added': NAMES,
    'fields': FIELDS,
    'still_left_out': LEFT_OUT,
    'field_rule': ('each LEIE record carries the four added fields exactly as the OIG file prints them on the row whose 9 other carried fields equal the '
                   'record\'s (an empty OIG cell stays an empty string); the 9 other fields are as v9 carried them; record_id = sha256 of '
                   "'oig_leie_exclusion_prescriber|' + the fields as JSON with sorted keys (the bundle core's rule), so each LEIE record id is new"),
    'name_as_listed_rule': ('BUSNAME when the OIG list prints one; else LASTNAME, then a comma, a space, and FIRSTNAME and MIDNAME joined by one space, a blank '
                            'part dropped (no comma when both are blank); built only from the record\'s own fields'),
    'table_header_form': HEADER_FORM,
    'table_rule': ('report 01, section "## Federal exclusion list, joined by NPI (N17, N18)", only in a slice with at least one LEIE record: the table '
                   'has the column "Name, as the OIG list prints it" third, holding name_as_listed of the row\'s LEIE record; every other cell is as v9 '
                   'printed it, and the last cell cites the same Part D record and the LEIE record under its new id'),
    'note_line': NOTE,
    'note_line_rule': ('only in a slice with at least one LEIE record: the note line, followed by one space and the cite of the LEIE document, is the last '
                       'line of the section before the empty line that precedes the table header'),
    'spine_rule': ('data/spine.json, spine exclusions: the row of an LEIE record has name_as_listed by name_as_listed_rule (v9: empty), record_id the new '
                   'record id and spine_row_id recomputed by the shared rule; key_system npi, key_value and entity_id the NPI, label official_id, public, '
                   'as in v9. The Part D row of the same NPI is unchanged. No row is joined by name'),
    'record_columns_kept_slice': COLS_SLICE,
    'record_columns_kept_rollup': COLS_ROLL,
    'prescribers_note': PNOTE,
    'why': ('Alexander\'s names rule: a system actor named in a government file is named; only people harmed by the system are protected. The recount '
            '(key_recount_us_v0.13.py) reads the raw OIG file'),
}
ST_ = T['streams'][STREAM]
assert ST_['fields'] == KEPT_V9 and ST_['never'] == NAMES + LEFT_OUT
ST_['fields_before_v0.13'] = KEPT_V9
ST_['fields'] = FIELDS
ST_['never'] = LEFT_OUT
T['spines']['exclusions']['name_as_listed_v0.13'] = 'LEIE row: the OIG name by template.leie_names_v0.13.name_as_listed_rule; Part D row: the CMS name, as before'

n_rec = n_jur = 0
for st in sorted(K['per_jurisdiction']):
    E = K['per_jurisdiction'][st]
    RJ = R['per_jurisdiction'][st]
    name9 = E['bundle_name']
    assert name9 == RJ['bundle_v9'] and name9.endswith('-v9')
    b = os.path.join(V9, name9, 'bundle')
    sums = sums_of(b)
    for p_, h_ in sums.items():
        assert fsha(os.path.join(b, p_)) == h_, (st, p_)
    seal = fsha(os.path.join(b, 'SHA256SUMS'))
    recs = json.load(open(os.path.join(b, 'data', 'records.json'), encoding='utf-8'))
    assert [r['record_id'] for r in recs] == sorted(r['record_id'] for r in recs)
    by9 = {r['record_id']: r for r in recs}
    rsp = json.load(open(os.path.join(b, 'data', 'records_spine.json'), encoding='utf-8'))
    assert [r['record_id'] for r in rsp] == sorted(r['record_id'] for r in rsp)
    spine = json.load(open(os.path.join(b, 'data', 'spine.json'), encoding='utf-8'))
    order = []
    for x in spine:
        if x['spine_id'] not in order:
            order.append(x['spine_id'])
    skey = lambda x: (order.index(x['spine_id']), x['key_value'], x['entity_id'], x['record_id'])
    assert spine == sorted(spine, key=skey) and all(x['spine_row_id'] == spine_row_id(x) for x in spine), st
    rep_text = open(os.path.join(b, 'report', '01-record.md'), encoding='utf-8').read()
    rep = rep_text.split('\n')
    man = json.load(open(os.path.join(b, 'manifest.json'), encoding='utf-8'))
    assert man['record_columns_kept'][STREAM] == COLS_SLICE_V9 and man['prescribers_note'] == PNOTE_V9, st
    rows = []
    idmap = {}
    for x in RJ['rows']:
        r9 = by9[x['v9_record_id']]
        f9 = r9['fields']
        assert r9['stream'] == STREAM and sorted(f9) == sorted(KEPT_V9)
        assert sha(STREAM + '|' + sj(f9)) == x['v9_record_id'], (st, 'the record id rule does not reproduce the v9 id')
        f10 = {k: x[k] for k in NAMES} | f9
        rid = sha(STREAM + '|' + sj(f10))
        idmap[x['v9_record_id']] = rid
        rows.append({'NPI': x['NPI'], 'EXCLDATE': x['EXCLDATE'], 'EXCLTYPE': x['EXCLTYPE'], **{k: x[k] for k in NAMES},
                     'name_as_listed': name_as_listed(x), 'v9_record_id': x['v9_record_id'], 'record_id': rid})
    assert len(set(idmap.values())) == len(idmap) and not (set(idmap.values()) & set(by9))
    assert {r['record_id'] for r in recs if r['stream'] == STREAM} == set(idmap)
    nm = {x['v9_record_id']: x for x in rows}
    # expected v10 records, records_spine, spine
    def rec10(r):
        if r['record_id'] not in idmap:
            return r
        x = nm[r['record_id']]
        return r | {'record_id': idmap[r['record_id']], 'fields': {k: x[k] for k in NAMES} | r['fields']}
    recs10 = sorted((rec10(r) for r in recs), key=lambda r: r['record_id'])
    rsp10 = sorted((rec10(r) for r in rsp), key=lambda r: r['record_id'])
    assert sum(1 for r in rsp if r['record_id'] in idmap) == len(idmap), (st, 'every LEIE record is in records_spine')
    spine10 = []
    for x in spine:
        if x['record_id'] in idmap:
            assert x['spine_id'] == 'exclusions' and x['name_as_listed'] == '' and x['key_system'] == 'npi' and x['label'] == 'official_id' and x['visibility'] == 'public'
            y = dict(x, record_id=idmap[x['record_id']], name_as_listed=nm[x['record_id']]['name_as_listed'])
            y['spine_row_id'] = spine_row_id(y)
            nm[x['record_id']]['spine_row'] = y
            spine10.append(y)
        else:
            spine10.append(x)
    spine10.sort(key=skey)
    assert all('spine_row' in x for x in rows) and len({x['spine_row_id'] for x in spine10}) == len(spine10)
    # expected v10 report 01
    rep10 = rep
    block = None
    if rows:
        hi = [i for i, l_ in enumerate(rep) if HEADER_V9.match(l_)]
        assert len(hi) == 1, st
        i = hi[0]
        m = HEADER_V9.match(rep[i])
        assert rep[i - 1] == '' and rep[i - 2].startswith('- ') and rep[i + 1] == RULE_V9
        leie_doc = m.group(2)
        assert leie_doc == '[D:' + S12(by9[rows[0]['v9_record_id']]['doc_id']) + ']'
        trows = []
        for l_ in rep[i + 2:]:
            if not l_.startswith('| '):
                break
            trows.append(l_)
        assert len(trows) == len(rows), (st, len(trows), len(rows))
        new_rows = []
        for l_, x in zip(trows, rows):   # the table and the recount are both in (NPI, EXCLDATE, EXCLTYPE) order
            parts = l_.split(' | ')
            assert len(parts) == 7 and parts[0] == '| ' + x['NPI'] and parts[3] == x['EXCLTYPE'], (st, l_)
            cite9 = f"[R:{S12(x['v9_record_id'])}]"
            assert parts[6].endswith(cite9 + ' |') and parts[6].count('[R:') == 2
            parts[6] = parts[6].replace(cite9, f"[R:{S12(x['record_id'])}]")
            parts.insert(2, x['name_as_listed'])
            x['table_row'] = ' | '.join(parts)
            assert ' | ' not in x['name_as_listed'] and '|' not in x['name_as_listed']
            new_rows.append(x['table_row'])
        header10 = HEADER_FORM.format(partd=m.group(1), leie=m.group(2))
        note_full = NOTE + ' ' + leie_doc
        rep10 = rep[:i - 1] + [note_full, '', header10, RULE_V10] + new_rows + rep[i + 2 + len(trows):]
        block = {'note_line_with_cite': note_full, 'table_header': header10, 'table_rule_line': RULE_V10}
        assert sum(rep_text.count(S12(v)) for v in idmap) == len(idmap), (st, 'an LEIE record is cited outside the table')
    else:
        assert not any(HEADER_V9.match(l_) for l_ in rep)
    rep10_text = '\n'.join(rep10)
    n_rec += len(rows); n_jur += bool(rows)
    E['leie_names_v0.13'] = {
        'records': len(rows),
        'rows': rows,
        'report_01': block,
        'rule': ('v10: the slice\'s LEIE records are exactly these rows (record_id; the four name fields as printed; the 9 other fields as v9 carried them '
                 'under v9_record_id); the exclusion table of report 01 has these table_row lines in this order under table_header, with the note line '
                 'before it; each row\'s exclusions spine row equals spine_row. When records is 0 there is no table and no note line'),
    }
    cols = dict(man['record_columns_kept']); cols.pop(STREAM)
    E['unchanged_from_v9'] = {
        'bundle': name9, 'seal': seal,
        'file_sha256': {p_: h_ for p_, h_ in sorted(sums.items()) if p_ not in SLICE_MOVE},
        'content_sha256': {'data/records.json': sha(sj(recs10)), 'data/records_spine.json': sha(sj(rsp10)), 'data/spine.json': sha(sj(spine10))},
        'content_rule': 'sha256 of the file\'s parsed JSON written again with sorted keys and no ASCII escaping (the list order is part of it)',
        'same_as_v9': sorted(p_ for p_ in SLICE_MOVE if p_ != 'manifest.json') if not rows else [],
        'v9_file_sha256_of_moved': {p_: sums[p_] for p_ in sorted(SLICE_MOVE) if p_ != 'manifest.json'},
        'report_01_sha256': sha(rep10_text),
        'manifest_moves': SLICE_MAN_MOVE,
        'manifest_rest_sha256': sha(sj({k_: v_ for k_, v_ in man.items() if k_ not in SLICE_MAN_MOVE})),
        'manifest_scope_rest_sha256': sha(sj({k_: v_ for k_, v_ in man['scope'].items() if k_ != 'answer_key'})),
        'manifest_record_columns_rest_sha256': sha(sj(cols)),
        'rule': ('v10 = v9 with the one change. So: SHA256SUMS lists exactly the files v9 lists; every sealed file other than manifest.json, report 01, '
                 'data/records.json, data/records_spine.json and data/spine.json equals file_sha256; those three data files hold exactly the expected '
                 'content (content_sha256: v9\'s content with each LEIE record given its four name fields and new id, and each LEIE spine row its name, '
                 'new record id and recomputed row id, in the builder\'s order); report 01 equals report_01_sha256 (v9\'s text with the note line, the '
                 'new table header and the new table rows); in a slice with no LEIE record all four equal v9\'s files byte for byte '
                 '(v9_file_sha256_of_moved); the manifest without manifest_moves equals v9\'s, its scope without answer_key equals v9\'s, its '
                 'record_columns_kept without the LEIE stream equals v9\'s and its LEIE entry is template.leie_names_v0.13.record_columns_kept_slice, '
                 'its prescribers_note is the template\'s, and its supersedes line names this v9 slice and its seal'),
    }
    if not rows:
        assert rep10_text == rep_text and recs10 == recs and rsp10 == rsp and spine10 == spine
    E['bundle_name'] = name9[:-2] + 'v10'
assert n_rec == R['leie_records_in_the_52_slices'] == 335 and n_jur == R['jurisdictions_with_records']

RU = K['rollup']
rname = RU['bundle_name']
assert rname == 'us-mental-health-federal-cms-2026q3-v9' == R['rollup']['bundle_v9'] and R['rollup']['leie_records'] == 0
rb = os.path.join(V9, rname, 'bundle')
rsums = sums_of(rb)
for p_, h_ in rsums.items():
    assert fsha(os.path.join(rb, p_)) == h_, p_
rseal = fsha(os.path.join(rb, 'SHA256SUMS'))
rrep = open(os.path.join(rb, 'report', '01-record.md'), encoding='utf-8').read()
PIN_LINE = re.compile(r'^_([A-Z]{2}) ([^:]+): [a-z]{2}-mental-health-federal-cms-2026q3-v\d+, seal [0-9a-f]{64} ', re.M)
pin_normal = lambda text: PIN_LINE.sub(lambda m: f'_{m.group(1)} {m.group(2)}: PIN ', text)
assert len(PIN_LINE.findall(rrep)) == 52
rman = json.load(open(os.path.join(rb, 'manifest.json'), encoding='utf-8'))
assert [p['bundle'] for p in rman['pins']] == sorted(K['per_jurisdiction'][s]['bundle_name'][:-3] + 'v9' for s in K['per_jurisdiction'])
assert rman['record_columns_kept'][STREAM] == COLS_ROLL_V9
rcols = dict(rman['record_columns_kept']); rcols.pop(STREAM)
RU['unchanged_from_v9'] = {
    'bundle': rname, 'seal': rseal,
    'file_sha256': {p_: h_ for p_, h_ in sorted(rsums.items()) if p_ not in ROLL_MOVE},
    'report_01_pin_normal_sha256': sha(pin_normal(rrep)),
    'pin_line_rule': "a slice pin line of report 01 reads '_<ST> <name>: <bundle>, seal <64 hex> ...'; reduced to '_<ST> <name>: PIN ...'",
    'manifest_moves': ROLL_MAN_MOVE,
    'manifest_rest_sha256': sha(sj({k_: v_ for k_, v_ in rman.items() if k_ not in ROLL_MAN_MOVE})),
    'manifest_scope_rest_sha256': sha(sj({k_: v_ for k_, v_ in rman['scope'].items() if k_ != 'answer_key'})),
    'manifest_record_columns_rest_sha256': sha(sj(rcols)),
    'leie_records': 0,
    'rule': ('roll-up v10 = v9 with the 52 v10 slices pinned. So: SHA256SUMS lists exactly the files v9 lists; every sealed file other than manifest.json '
             'and report 01 equals file_sha256 (the roll-up carries no LEIE record, so its records do not move); report 01 with every slice pin line '
             'reduced to PIN equals v9\'s reduced the same way; the manifest without manifest_moves equals v9\'s, its scope without answer_key equals '
             'v9\'s, its record_columns_kept without the LEIE stream equals v9\'s and its LEIE entry is '
             'template.leie_names_v0.13.record_columns_kept_rollup, its supersedes line names this v9 roll-up and its seal, and its pins name exactly '
             'the 52 v10 slices (bundle_name of each jurisdiction) with the seals of their SHA256SUMS'),
}
RU['bundle_name'] = 'us-mental-health-federal-cms-2026q3-v10'
T['bundle_name_rule'] = '<jurisdiction, lower case>-mental-health-federal-cms-2026q3-v10'

WA = K['per_jurisdiction']['WA']['leie_names_v0.13']
K['regression_wa_v0.13'] = {
    'wa_slice_leie_records': WA['records'],
    'wa_bundle_v19': K['regression_wa_v0.12']['wa_bundle_v19'],
    'rule': ('WA bundle v19 carries the same LEIE records as the WA slice, with the same 9 fields and no name; its next version carries the same four '
             'name fields under its own key, and the same names as this key lists for WA'),
}
K['not_run_from_v0.13'] = {
    'X71': 'slice pinned to v8 (the files v9 changed by design). Passed on v9 (53 of 53 under v0.12); X73 pins v10 to v9',
    'X72': 'roll-up pinned to v8. Passed on v9 under v0.12; X74 pins v10 to v9',
    'why_no_win_is_lost': ('every v9 slice and the v9 roll-up passed X71 and X72 under v0.12 (2026-12-20/21, 53 of 53); X73 and X74 prove v10 equals v9 apart '
                           'from the declared change (report 01 is pinned to its whole expected text, so each "blank on the record" cell and note line '
                           'of v9 is still there), so what each pin protected is still in v10 exactly as v9 held it'),
}
K['version'] = '0.13'
K['written_before'] = 'builder 0.10.0 and any build or grade under v0.13'
TR = K['traps']
TR['X04'] = TR['X04'] + ' (from v0.13 the left-out fields are UPIN, DOB, ADDRESS, CITY and ZIP; the four name fields are carried)'
TR['X73'] = ('slice: every LEIE record carries LASTNAME, FIRSTNAME, MIDNAME and BUSNAME as the OIG file prints them (per_jurisdiction[st].leie_names_v0.13: '
             'the records are exactly the keyed rows) and none of UPIN, DOB, ADDRESS, CITY or ZIP; the exclusion table of report 01 prints each name in '
             'its own column with the note line before it; each LEIE spine row carries the name, still official_id, public and keyed by the NPI, and '
             'no spine row is name_only; and the slice is unchanged from v9 (per_jurisdiction[st].unchanged_from_v9): everything its rule lists')
TR['X74'] = ('roll-up: unchanged from v9 (rollup.unchanged_from_v9): everything its rule lists, with the pins naming exactly the 52 v10 slices and their '
             'seals, and no LEIE record carrying a left-out field')
K['changes_from_v0.12'] = [{'what': ('each LEIE record carries the four name fields the OIG file prints (335 records in 44 slices; all 335 print a last name, '
                                     'none a business name); report 01\'s exclusion table gains the column "Name, as the OIG list prints it" and one note '
                                     'line; the LEIE spine row carries the name; UPIN, DOB, ADDRESS, CITY and ZIP stay out; the NPI stays the only join; '
                                     'pins of the sealed v9 slices and roll-up; X71 and X72 not run (passed on v9; X73 and X74 pin v10 to v9); X73 and X74 '
                                     'added'),
                            'why': 'Alexander\'s names rule: a system actor named in a government file is named (Prism lane\'s names check, 2026-12-21)'}]
json.dump(K, open(OUT, 'w'), indent=1, ensure_ascii=False)
print('written', OUT, 'LEIE records', n_rec, 'jurisdictions with records', n_jur)
