#!/usr/bin/env python3
"""Writes WA_MENTAL_HEALTH_BUNDLE_KEY v0.25 from key v0.24, recount v25 and the sealed v19 bundle. No name and no count is
typed by hand: the names come from key_recount_v25.py's output (read from the raw OIG file) and everything else from the
sealed v19 bundle's own files.

v20 changes one thing: each of the 9 OIG exclusion (LEIE) records carries the four name fields the OIG file prints
(LASTNAME, FIRSTNAME, MIDNAME, BUSNAME). Alexander's names rule: a system actor that a government file names is named;
only people harmed by the system are protected (Prism lane's names check, 2026-12-21). So:
- the 9 records gain the four fields and so get new record ids (id = sha256 of stream and fields);
- report 01's exclusion table prints the OIG name in its own column, and the line that said names are left out now says
  what is carried;
- the LEIE row of the exclusions spine carries the name (it was empty);
- the manifest says so (prescribers_note, record_columns_kept), names key v0.25 and supersedes v19.
UPIN, birth date and address stay out. The NPI stays the only join; no row is joined by a name.

v20 also takes the national slices' rule for a bed count the CMS POS record leaves empty (their key v0.12): it is printed
"blank on the record", never 0. No WA psychiatric hospital row has an empty count (recount), so no WA line changes.

Everything else is pinned to the sealed v19 (X129, which replaces X128).
Usage: python3 -I make_key_v25.py <key v0.24> <recount v25 output> <v19 bundle dir> <out.json>
"""
import hashlib, json, os, re, sys
K = json.load(open(sys.argv[1], encoding='utf-8')); R = json.load(open(sys.argv[2], encoding='utf-8')); B19 = sys.argv[3]; OUT = sys.argv[4]
assert K['key_version'] == '0.24'
sha_f = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
sha = lambda s: hashlib.sha256(s.encode('utf-8')).hexdigest()
LJ = lambda v: sha(json.dumps(v, sort_keys=True, ensure_ascii=False))
S12 = lambda h: h[:12]
SEAL19 = 'f88d86484dc35f0bb827e50220af8c3215f8df680b6f93a68f13903949b8ef88'
NAME19 = 'wa-mental-health-facilities-cms-2026q3-v19'
STREAM = 'oig_leie_exclusion_prescriber'
NAMES = ['LASTNAME', 'FIRSTNAME', 'MIDNAME', 'BUSNAME']
KEPT = ['NPI', 'GENERAL', 'SPECIALTY', 'EXCLTYPE', 'EXCLDATE', 'REINDATE', 'WAIVERDATE', 'WVRSTATE', 'STATE']
LEFT_OUT = ['UPIN', 'DOB', 'ADDRESS', 'CITY', 'ZIP']
assert sha_f(os.path.join(B19, 'SHA256SUMS')) == SEAL19 == R['from_seal']
assert R['name_fields'] == NAMES and R['carried_in_v19'] == KEPT and R['still_left_out'] == LEFT_OUT and R['records'] == 9
sums = {}
for line in open(os.path.join(B19, 'SHA256SUMS'), encoding='utf-8'):
    if line.strip():
        h, p = line.rstrip('\n').split('  ', 1)
        sums[p] = h
        assert sha_f(os.path.join(B19, p)) == h, p
D19 = lambda n: json.load(open(os.path.join(B19, 'data', n + '.json'), encoding='utf-8'))
man = json.load(open(os.path.join(B19, 'manifest.json'), encoding='utf-8'))
idx = D19('slim_index'); recs = D19('records'); rsp = D19('records_spine'); spine = D19('spine')
rep = {r: open(os.path.join(B19, 'report', r), encoding='utf-8').read() for r in sorted(os.listdir(os.path.join(B19, 'report')))}


def name_as_listed(o):
    """BUSNAME when the list prints one; else LASTNAME, then FIRSTNAME and MIDNAME (a blank part dropped)."""
    if o['BUSNAME'].strip():
        return o['BUSNAME'].strip()
    rest = ' '.join(x.strip() for x in (o['FIRSTNAME'], o['MIDNAME']) if x.strip())
    return o['LASTNAME'].strip() + (', ' + rest if rest else '')


def spine_row_id(row):
    return sha('spine|' + json.dumps({k: v for k, v in row.items() if k != 'spine_row_id'}, sort_keys=True, ensure_ascii=False))


EXS = K['slice']['spines']['exclusions']
assert EXS['fields_kept'] == KEPT and EXS['fields_left_out'] == NAMES + LEFT_OUT and EXS['records'] == 9
by19 = {r['record_id']: r for r in recs}
assert [r['record_id'] for r in recs] == sorted(by19) and [r['record_id'] for r in rsp] == sorted(r['record_id'] for r in rsp)
order = []
for x in spine:
    if x['spine_id'] not in order:
        order.append(x['spine_id'])
skey = lambda x: (order.index(x['spine_id']), x['key_value'], x['entity_id'], x['record_id'])
assert spine == sorted(spine, key=skey) and all(x['spine_row_id'] == spine_row_id(x) for x in spine)

rows, idmap = [], {}
for x in R['rows']:
    r9 = by19[x['v19_record_id']]
    f9 = r9['fields']
    assert r9['stream'] == STREAM and sorted(f9) == sorted(KEPT) and f9['NPI'] == x['NPI']
    assert sha(STREAM + '|' + json.dumps(f9, sort_keys=True, ensure_ascii=False)) == x['v19_record_id'], 'the record id rule does not reproduce the v19 id'
    f10 = {k: x[k] for k in NAMES} | f9
    rid = sha(STREAM + '|' + json.dumps(f10, sort_keys=True, ensure_ascii=False))
    idmap[x['v19_record_id']] = rid
    rows.append({'NPI': x['NPI'], 'EXCLTYPE': x['EXCLTYPE'], 'EXCLDATE': x['EXCLDATE'], **{k: x[k] for k in NAMES},
                 'name_as_listed': name_as_listed(x), 'v19_record_id': x['v19_record_id'], 'record_id': rid, 'fields': f10})
assert len(idmap) == 9 == len(set(idmap.values())) and not (set(idmap.values()) & set(by19))
assert {r['record_id'] for r in recs if r['stream'] == STREAM} == set(idmap)
nm = {x['v19_record_id']: x for x in rows}

# expected v20 records, records_spine and spine: v19's content with the one change, in the builder's order
def rec20(r):
    if r['record_id'] not in idmap:
        return r
    return r | {'record_id': idmap[r['record_id']], 'fields': nm[r['record_id']]['fields']}
recs20 = sorted((rec20(r) for r in recs), key=lambda r: r['record_id'])
rsp20 = sorted((rec20(r) for r in rsp), key=lambda r: r['record_id'])
assert sum(1 for r in rsp if r['record_id'] in idmap) == 9
spine20 = []
for x in spine:
    if x['record_id'] in idmap:
        assert x['spine_id'] == 'exclusions' and x['name_as_listed'] == '' and x['key_system'] == 'npi' and x['label'] == 'official_id' and x['visibility'] == 'public'
        y = dict(x, record_id=idmap[x['record_id']], name_as_listed=nm[x['record_id']]['name_as_listed'])
        y['spine_row_id'] = spine_row_id(y)
        nm[x['record_id']]['spine_row'] = y
        spine20.append(y)
    else:
        spine20.append(x)
spine20.sort(key=skey)
assert all('spine_row' in x for x in rows) and len({x['spine_row_id'] for x in spine20}) == len(spine20) == len(spine)

# expected v20 report 01: the carried-fields line, the table header, the rule line and the 9 rows
HEAD = K['exclusions_section']['heading']
OLD_LINE = re.compile(r"^- Each LEIE row is carried with the NPI, the general and specialty fields as the list gives them, the exclusion type and date, the reinstatement "
                      r"and waiver fields and the state on the row\. Names, UPIN, birth date and address are left out; the name below is the prescriber's name as CMS "
                      r"Part D lists it\. (\[D:[0-9a-f]{12}\])$")
NEW_LINE = ('- Each LEIE row is carried with the name as the OIG list prints it (last name, first name, middle name, business name), the NPI, the general and '
            'specialty fields as the list gives them, the exclusion type and date, the reinstatement and waiver fields and the state on the row. UPIN, birth '
            "date and address are left out. The table prints two names for each row: the prescriber's name as CMS Part D lists it, and the name as the OIG list "
            'prints it (last name, then first and middle name, or the business name when the list prints one). The join is still the NPI alone, never the name.')
OLD_HEADER = re.compile(r'^\| NPI \| Prescriber, as CMS Part D lists it \| Part D year \| LEIE exclusion type \| LEIE exclusion date \| Records \((\[D:[0-9a-f]{12}\]) (\[D:[0-9a-f]{12}\])\) \|$')
HEADER_FORM = '| NPI | Prescriber, as CMS Part D lists it | Name, as the OIG list prints it | Part D year | LEIE exclusion type | LEIE exclusion date | Records ({partd} {leie}) |'
RULE19, RULE20 = '|---|---|---|---|---|---|', '|---|---|---|---|---|---|---|'
r01 = rep['01-record.md'].split('\n')
li = [i for i, l in enumerate(r01) if OLD_LINE.match(l)]
hi = [i for i, l in enumerate(r01) if OLD_HEADER.match(l)]
assert len(li) == 1 and len(hi) == 1 and li[0] < hi[0] and r01[hi[0] + 1] == RULE19
sec = [i for i, l in enumerate(r01) if l.strip() == HEAD]
assert len(sec) == 1 and sec[0] < li[0] and not any(l.startswith('## ') for l in r01[sec[0] + 1:hi[0]])
leie_doc = OLD_LINE.match(r01[li[0]]).group(1); mh = OLD_HEADER.match(r01[hi[0]])
assert mh.group(2) == leie_doc == '[D:' + S12(by19[rows[0]['v19_record_id']]['doc_id']) + ']'
trows = []
for l in r01[hi[0] + 2:]:
    if not l.startswith('| '):
        break
    trows.append(l)
assert len(trows) == 9
for l, x in zip(trows, rows):    # the table and the recount are both in (NPI, EXCLTYPE, EXCLDATE) order
    parts = l.split(' | ')
    cite19 = f"[R:{S12(x['v19_record_id'])}]"
    assert len(parts) == 6 and parts[0] == '| ' + x['NPI'] and parts[3] == x['EXCLTYPE'] and parts[5].endswith(cite19 + ' |') and parts[5].count('[R:') == 2, l
    parts[5] = parts[5].replace(cite19, f"[R:{S12(x['record_id'])}]")
    assert '|' not in x['name_as_listed']
    parts.insert(2, x['name_as_listed'])
    x['table_row'] = ' | '.join(parts)
header20 = HEADER_FORM.format(partd=mh.group(1), leie=mh.group(2))
line20 = NEW_LINE + ' ' + leie_doc
r01_20 = r01[:li[0]] + [line20] + r01[li[0] + 1:hi[0]] + [header20, RULE20] + [x['table_row'] for x in rows] + r01[hi[0] + 2 + 9:]
assert len(r01_20) == len(r01)
assert sum(t.count(S12(v)) for t in rep.values() for v in idmap) == 9, 'an LEIE record is cited outside the table'
assert not any(S12(v) in json.dumps(D19(n)) for n in ('cross_vector', 'findings', 'gaps', 'quotes', 'entities', 'law', 'slim_index') for v in idmap)

# the key
K['key_version'] = '0.25'
K['written'] = '2026-12-21, before any v20 builder change'
K['status'] = ('Answer key v0.25 for the WA mental-health facilities bundle, written before any v20 builder change. v20 changes one thing: each of the 9 OIG '
               'exclusion (LEIE) records carries the four name fields the OIG file prints (LASTNAME, FIRSTNAME, MIDNAME, BUSNAME), report 01\'s exclusion table '
               'prints the name in its own column, and the exclusions spine row carries it. UPIN, birth date and address stay out; the NPI stays the only '
               'join. v20 also takes the rule that a bed count the POS record leaves empty is printed "blank on the record", never 0; no WA row has one, so '
               'no WA line changes. Every other v19 record, quote, finding, gap, law row, document, spine row, total and report line stays as sealed.')
EXS['fields_before_v25'] = {'fields_kept': KEPT, 'fields_left_out': NAMES + LEFT_OUT, 'records_fields_sha256': EXS['records_fields_sha256'],
                            'leie_pairs_sha256': EXS['leie_pairs_sha256']}
EXS['fields_kept'] = NAMES + KEPT
EXS['fields_left_out'] = LEFT_OUT
nf = sorted((x['fields'] for x in rows), key=lambda f_: (f_['NPI'], f_['EXCLTYPE'], f_['EXCLDATE']))
EXS['records_fields_sha256'] = hashlib.sha256('\n'.join(json.dumps(f_, sort_keys=True) for f_ in nf).encode()).hexdigest()
EXS['leie_pairs_sha256'] = hashlib.sha256('\n'.join(sorted(f"{x['NPI']}|{x['record_id']}" for x in rows)).encode()).hexdigest()
EXS['pairs_sha256_note_v25'] = 'pairs_sha256 is the v0.10 value (the LEIE rows of bundle v9); no check has read it since X68 was retired, and it is left as written'
EXS['spine_row']['name_as_listed'] = 'by names_v25.name_as_listed_rule, from the LEIE record\'s own fields'
EXS['spine_row']['name_rule'] = ('from key v0.25 the LEIE record carries the name the OIG list prints, and the spine row carries it as name_as_listed; the join is '
                                 'still by NPI only. Before v0.25 name_as_listed was empty because the record held no name.')
EXS['recount_v25'] = ('key_recount_v25.py (reads the raw OIG file and the 9 LEIE records sealed in v19): each record matches exactly one OIG row on its 9 carried '
                      f"fields; {R['with_LASTNAME']} print a last name, {R['with_MIDNAME']} a middle name, {R['with_BUSNAME']} a business name")
EXS['names_v25'] = {
    'fields_added': NAMES,
    'still_left_out': LEFT_OUT,
    'field_rule': ('each LEIE record carries the four added fields exactly as the OIG file prints them on the row whose 9 other carried fields equal the '
                   'record\'s (an empty OIG cell stays an empty string); the 9 other fields are as v19 carried them; record_id = sha256 of '
                   "'oig_leie_exclusion_prescriber|' + the fields as JSON with sorted keys (the bundle core's rule), so each LEIE record id is new"),
    'name_as_listed_rule': ('BUSNAME when the OIG list prints one; else LASTNAME, then a comma, a space, and FIRSTNAME and MIDNAME joined by one space, a blank '
                            'part dropped (no comma when both are blank); built only from the record\'s own fields'),
    'rows': [{k: v for k, v in x.items() if k != 'fields'} for x in rows],
    'report_01': {'carried_line_with_cite': line20, 'table_header': header20, 'table_rule_line': RULE20,
                  'rule': ('in the exclusions section, the line that began "- Each LEIE row is carried with" is carried_line_with_cite; the table header is '
                           'table_header, the next line table_rule_line, and the table rows are the rows\' table_row lines in this order: the OIG name is the '
                           'third cell, every other cell is as v19 printed it, and the last cell cites the same Part D record and the LEIE record under its '
                           'new id')},
    'same_names_as': 'US_MENTAL_HEALTH_FEDERAL_SLICE_KEY v0.13, per_jurisdiction.WA.leie_names_v0.13 (the same 9 records, names and new record ids)',
    'why': "Alexander's names rule: a system actor named in a government file is named; only people harmed by the system are protected",
}
assert K['exclusions_section']['must_have_lines'][3].startswith('a table row per LEIE record')
K['exclusions_section']['must_have_lines'][3] = ("a table row per LEIE record: NPI, the prescriber's name as Part D lists it, the name as the OIG list prints it "
                                                 '(names_v25), the Part D year 2024, the exclusion type and date as LEIE prints them, with the record token')
K['exclusions_section']['must_have_lines'].append("the line that says what each LEIE row carries: slice.spines.exclusions.names_v25.report_01.carried_line_with_cite, word for word")

K['blank_beds_v25'] = {
    'wa_psych_hospital_rows_every_status': R['wa_psych_hospital_rows_every_status'],
    'ccns_with_empty_bed_count': R['wa_psych_hospital_rows_with_empty_bed_count'],
    'cell_text': 'blank on the record',
    'rule': ('in report 01\'s table "WA psychiatric hospitals, every CCN on the file", the Beds listed cell of a hospital whose POS record leaves BED_CNT empty '
             'reads cell_text, never 0, and one cited line after the table names each such hospital; T03 adds nothing for it. The recount finds none in WA, so '
             'every v19 bed cell stays as printed and no line is added'),
    'recount': 'key_recount_v25.py (reads the POS hospital file directly)',
    'national_rule': 'US_MENTAL_HEALTH_FEDERAL_SLICE_KEY v0.12, template.blank_beds_v0.12 and regression_wa_v0.12',
}
assert K['blank_beds_v25']['ccns_with_empty_bed_count'] == []

K['retired_traps'] += [{'id': 'X128', 'replaced_by': 'X129',
                        'why': ('X128 checked v19 against v18 with records, records_spine and spine byte-identical; v20 gives the 9 LEIE records their names, '
                                'so those three files and report 01 move by design. X129 checks v20 against v19: each moved file must hold exactly the keyed '
                                'content, and everything else must equal v19. v19 passed X128 under v0.24 (237 of 237 and its own grade file).')}]
K['traps_must_not_appear'] = [t for t in K['traps_must_not_appear'] if t['id'] != 'X128']
n_ = 0
for t in K['traps_must_not_appear']:
    if t['id'] == 'X61':
        t['check'] += ' [v0.25: fields_kept holds the four name fields, and records_fields_sha256 is of the 9 records with their names]'; n_ += 1
    if t['id'] == 'X73':
        t['check'] += (' [v0.25: an LEIE row\'s name_as_listed is the OIG name by names_v25.name_as_listed_rule, built from its own record; fields_left_out is '
                       'UPIN, DOB, ADDRESS, CITY and ZIP; each table row holds the OIG name as its third cell, then the Part D year, the type and the date]'); n_ += 1
assert n_ == 2
K['traps_must_not_appear'] += [
    {'id': 'X129', 'trap': 'Anything besides the OIG names moving in v20',
     'check': ('SHA256SUMS lists exactly the files v19 lists; contradictions, cross_vector, documents, entities, findings, gaps, law, quotes and routing are '
               "byte-identical to v19's; records, records_spine and spine hold exactly the keyed content (unchanged_v25.content_sha256); the slim index equals "
               "v19's apart from supersedes, which names v19 and its seal; reports 00, 02, 03 and 04 are byte-identical and report 01 is the keyed text; the "
               "manifest's totals equal v19's, the manifest without manifest_moves equals v19's, its scope without answer_key equals v19's, its "
               'record_columns_kept without the LEIE stream equals v19\'s and its LEIE entry, prescribers_note and supersedes are as keyed')},
    {'id': 'X130', 'trap': 'An exclusion record without the name the OIG list prints, or with a field that stays out',
     'check': ('each of the 9 LEIE records carries LASTNAME, FIRSTNAME, MIDNAME and BUSNAME equal to its names_v25 row, its record id is the row\'s record_id '
               'and follows the id rule, no v19 LEIE record id is left anywhere, and no record carries UPIN, DOB, ADDRESS, CITY or ZIP; every record has a '
               'last name or a business name; each LEIE spine row equals the row\'s spine_row and its spine_row_id follows the shared rule; the exclusion '
               'table is table_header, table_rule_line and the 9 table_row lines in order, and the carried line is word for word; no exclusions spine row is '
               'name_only')},
    {'id': 'X131', 'trap': 'An empty bed count printed as 0',
     'check': ('the psychiatric hospital rows whose POS record leaves BED_CNT empty are exactly blank_beds_v25.ccns_with_empty_bed_count; for each, the Beds '
               'listed cell of its row in report 01\'s psychiatric hospital table reads cell_text; every other row prints its count as the record gives it')}]

cols = dict(man['record_columns_kept']); assert STREAM not in cols
MAN_MOVES = ['builder', 'scope', 'supersedes', 'prescribers_note', 'record_columns_kept', 'totals']
PNOTE19 = ('Every WA prescriber with Part D claims in 2024 is carried, named as CMS publishes the row; a prescriber is linked to an owner-file individual only by '
           'official ID. Prescribers on the current federal exclusion list are joined to it by NPI only; the LEIE rows carry no name.')
assert man['prescribers_note'] == PNOTE19
PNOTE = PNOTE19.replace('the LEIE rows carry no name.', 'each LEIE row carries the name as the OIG list prints it (LASTNAME, FIRSTNAME, MIDNAME, BUSNAME), without UPIN, '
                        'birth date or address.')
K['unchanged_v25'] = {
    'from_bundle': NAME19, 'from_seal': SEAL19,
    'files_in_sha256sums': sorted(sums),
    'data_file_sha256': {n: sums[f'data/{n}.json'] for n in ('contradictions', 'cross_vector', 'documents', 'entities', 'findings', 'gaps', 'law', 'quotes', 'routing')},
    'content_sha256': {'records': LJ(recs20), 'records_spine': LJ(rsp20), 'spine': LJ(spine20)},
    'content_rule': "sha256 of the file's parsed JSON written again with sorted keys and no ASCII escaping (the list order is part of it)",
    'v19_file_sha256_of_moved': {p: sums[p] for p in ('data/records.json', 'data/records_spine.json', 'data/spine.json', 'data/slim_index.json', 'manifest.json', 'report/01-record.md')},
    'slim_index_without_supersedes_sha256': LJ({k: v for k, v in idx.items() if k != 'supersedes'}),
    'supersedes': f'{NAME19}, seal {SEAL19}',
    'report_sha256': {r: sha(t) for r, t in rep.items() if r != '01-record.md'} | {'01-record.md': sha('\n'.join(r01_20))},
    'report_rules': {'00': 'byte-identical', '02': 'byte-identical', '03': 'byte-identical', '04': 'byte-identical',
                     '01': "v19's text with the carried line, the table header, the rule line and the 9 table rows replaced as names_v25.report_01 says; nothing else"},
    'totals_sha256': LJ(man['totals']),
    'manifest_moves': MAN_MOVES,
    'manifest_rest_sha256': LJ({k: v for k, v in man.items() if k not in MAN_MOVES}),
    'manifest_scope_rest_sha256': LJ({k: v for k, v in man['scope'].items() if k != 'answer_key'}),
    'manifest_record_columns_rest_sha256': LJ(cols),
    'manifest_leie_columns': NAMES + KEPT + ['(UPIN, birth date and address left out)'],
    'manifest_prescribers_note': PNOTE,
    'manifest_answer_key_must_name': 'v0.25',
    'rule': ('v20 = v19 with the one change: the 9 LEIE records carry the name the OIG list prints. records.json, records_spine.json and spine.json hold v19\'s '
             'content with each LEIE record given its four name fields and new id, and each LEIE spine row its name, new record id and recomputed row id, in '
             'the builder\'s order; report 01 is v19\'s text with the exclusion section\'s carried line, table header, rule line and 9 rows as keyed'),
}
K['decision_v25'] = {
    'basis': ("Alexander's names rule (restated 2026-12-21 09:13 UTC): government-printed names of system actors are not to be hidden; only people harmed by "
              "the system are protected. The Prism lane's names check (2026-12-21 09:16 UTC) found that the LEIE records of this bundle and of every "
              'national slice left out the four name fields the OIG file prints. "Names left out" dated from bundle v9 (2026-12-19).'),
    'one_change': 'the four OIG name fields on the 9 LEIE records; the name column and the carried line in report 01; the name on the LEIE spine row',
    'also': 'the blank-bed rule of the national slices (never 0); no WA row has an empty count, so nothing printed changes',
    'not_changed': 'every other v19 data file, report line and total; UPIN, birth date and address stay out; the NPI is the only join',
    'answer_key_field_note': ("the manifest's scope.answer_key named v0.23 in v19 although v19 was built under key v0.24; v20 names v0.25 and says so"),
}
json.dump(K, open(OUT, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print('written v0.25: LEIE records', len(rows), 'traps', len(K['traps_must_not_appear']), 'report 01 sha', K['unchanged_v25']['report_sha256']['01-record.md'][:12])
if len(sys.argv) > 5:   # scratch aid only: the expected moved files, for a dry reading of this key by the grader before any build
    d = sys.argv[5]
    os.makedirs(os.path.join(d, 'data'), exist_ok=True); os.makedirs(os.path.join(d, 'report'), exist_ok=True)
    for n, v in (('records', recs20), ('records_spine', rsp20), ('spine', spine20)):
        json.dump(v, open(os.path.join(d, 'data', n + '.json'), 'w', encoding='utf-8'), indent=1, sort_keys=True, ensure_ascii=False)
    open(os.path.join(d, 'report', '01-record.md'), 'w', encoding='utf-8').write('\n'.join(r01_20))
