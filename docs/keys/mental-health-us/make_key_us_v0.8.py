#!/usr/bin/env python3
"""Writes US_MENTAL_HEALTH_FEDERAL_SLICE_KEY v0.8 from key v0.7, before builder 0.6.0 is written and before anything is
built or graded under v0.7. No number is typed by hand.

v0.8 changes no fact of v0.7. It restates four things that v0.7 got wrong about its own pins, found while reading the
builder to write 0.6.0:
1. per_jurisdiction.unchanged_from_v5.slim_index_other_sha256 hashed every key of the v5 slim index except spines and
   supersedes. Three of those keys move by design when a layer is added: totals (N46 to N49 join them), gaps (the
   nppescode gap joins them) and records_spine (its row count). No v6 slice could meet that pin. v0.8 hashes the slim
   index without those three keys too, and pins each of them on its own.
2. The roll-up had no "unchanged from v5" pin at all: the v0.6 check X40 would compare the v6 roll-up to v3's data files,
   which the 40 provider numbers placed in no slice change by design. v0.8 adds rollup.unchanged_from_v5.
3. The roll-up's report 03 has always opened with "0 contradictions" citing the smallest gap id. The new roll-up gap
   (nppes_not_placed, 06f204ed...) is smaller than the gap that line cites in v5 (0d74138c..., the state-sources gap).
   v0.8 pins the line as v5 prints it, so the builder keeps citing the state-sources gap there.
4. The roll-up's synopsis bans no sum of the provider numbers with another population. v0.8 adds those bans.
And it names the roll-up's report 01 section for the provider numbers placed in no slice, which v0.7 left unsaid.
X40 and X42 (v0.6, pinned to v3 and v4) are not run under v0.8: X50 and X49 carry them for the slices, X53 and X54 for the
roll-up. v0.7 is kept beside this file, unchanged.
Usage: python3 -I make_key_us_v0.8.py <key_v0.7.json> <recount_v0.7_output_b.json> <v5 slices parent> <out.json>
"""
import hashlib, json, os, re, sys
K = json.load(open(sys.argv[1])); R = json.load(open(sys.argv[2])); V5 = sys.argv[3]; OUT = sys.argv[4]
assert K['version'] == '0.7'
sha = lambda s: hashlib.sha256(s.encode('utf-8')).hexdigest()
fsha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
sj = lambda x: json.dumps(x, sort_keys=True, ensure_ascii=False)
items_sha = lambda xs: sha('\n'.join(sorted(sj(x) for x in xs)))
fmt = lambda v: f'{v:,}'
H = lambda lines: sha('\n'.join(lines))
# the recount output b adds four roll-up fields; every v0.7 field must be unchanged
assert K['rollup']['national']['N50_provider_numbers_national_in_slices_outside'] == [R['national_active_in_scope_npis'], R['placed_in_a_slice'], R['not_placed']]
assert K['rollup']['national']['N52_provider_numbers_outside_by_state_field'] == R['not_placed_by_state_field']
assert K['rollup']['provider_numbers_outside']['npis_sha256'] == R['not_placed_npis_sha256']
assert H(R['not_placed_npis']) == K['rollup']['provider_numbers_outside']['npis_sha256']
for st, E in K['per_jurisdiction'].items():
    v = R['per_jurisdiction'][st]
    assert v['npis_sha256'] == E['provider_number']['npis_sha256'] and v['new_npi_entities'] == E['provider_number']['new_entities'], st

K['version'] = '0.8'
K['basis'] = list(K['basis']) + [
    "Restated from v0.7 (atlas 4dadbf9) before builder 0.6.0 was written and before anything was built or graded under v0.7: four pins of v0.7 "
    "could not be met by design (the slim index pin, the roll-up's missing v5 pin, the roll-up's report 03 first line, the roll-up's synopsis bans). No fact changes."]
K['recount']['output_v0.8'] = 'key_recount_us_v0.7_output_b.json (the same script, four roll-up fields added; every field key v0.7 read is unchanged)'
K['recount']['key_writer_v0.8'] = 'make_key_us_v0.8.py'
K['not_run_from_v0.8'] = {'X40': 'pinned to v3; replaced by X50 (slices) and X53 (roll-up)',
                          'X42': 'pinned to v4; replaced by X49 (slices) and X54 (roll-up)'}

# 1. the slices' slim index pin
SI_MOVE = ['spines', 'supersedes', 'totals', 'gaps', 'records_spine']
for st, E in K['per_jurisdiction'].items():
    U = E['unchanged_from_v5']
    v5b = os.path.join(V5, U['bundle'], 'bundle')
    assert fsha(os.path.join(v5b, 'SHA256SUMS')) == U['seal'], st
    si5 = json.load(open(os.path.join(v5b, 'data', 'slim_index.json')))
    old = sha(sj({k_: v_ for k_, v_ in si5.items() if k_ not in ('spines', 'supersedes')}))
    assert old == U.pop('slim_index_other_sha256'), st
    U['slim_index_rest_sha256'] = sha(sj({k_: v_ for k_, v_ in si5.items() if k_ not in SI_MOVE}))
    U['slim_records_spine_v5'] = si5['records_spine']
    n47 = E['N47_link_rows_npis_ccns'][0]
    rs5 = si5['records_spine']
    E['slim_records_spine_v6'] = {'file': rs5['file'], 'rows': rs5['rows'] + n47,
                                  'visibility': {'admin': rs5['visibility']['admin'], 'public': rs5['visibility']['public'] + n47}}
    U['slim_index_rule'] = ("slim index: every key but spines, supersedes, totals, gaps and records_spine hashes to slim_index_rest_sha256; spines without "
                            "provider_number hash to slim_index_spines_other_sha256; totals equal the manifest totals; gaps equal gaps.json as "
                            "{gap_id, gap_type, required_item, blocks} in gap_id order; records_spine equals slim_records_spine_v6 (v5's plus one public row "
                            "per provider_number spine row)")
    U['rule'] = U['rule'].replace("the slim index minus spines.provider_number and the supersedes line", "the slim index as slim_index_rule says")
    E['entities_count_v6'] = U['entities_count'] + E['provider_number']['new_entities']

# 2 and 3. the roll-up's own v5 pin
RU = K['rollup']
v5r = os.path.join(V5, 'us-mental-health-federal-cms-2026q3-v5', 'bundle')
assert fsha(os.path.join(v5r, 'SHA256SUMS')) == RU['synopsis_from_v5']['seal']
d5 = {f: json.load(open(os.path.join(v5r, 'data', f + '.json'))) for f in ('records', 'documents', 'gaps', 'entities')}
man5 = json.load(open(os.path.join(v5r, 'manifest.json')))
rep5 = {f: open(os.path.join(v5r, 'report', f), encoding='utf-8').read() for f in sorted(os.listdir(os.path.join(v5r, 'report')))}
PIN_LINE = re.compile(r'^_([A-Z]{2}) ([^:]+): [a-z]{2}-mental-health-federal-cms-2026q3-v\d+, seal [0-9a-f]{64} ', re.M)
pin_normal = lambda text: PIN_LINE.sub(lambda m: f'_{m.group(1)} {m.group(2)}: PIN ', text)
first03 = [l_ for l_ in rep5['03-gaps-and-conflicts.md'].split('\n') if l_.startswith('- ')][0]
state_gap = [g for g in d5['gaps'] if g['required_item'].startswith('Psychiatric places licensed only by a state')]
assert len(state_gap) == 1 and f"[G:{state_gap[0]['gap_id'][:12]}]" in first03
new_ent = len(R['not_placed_npis']) - len(R['not_placed_already_entities_in_v5_rollup'])
RU['unchanged_from_v5'] = {
    'bundle': 'us-mental-health-federal-cms-2026q3-v5', 'seal': RU['synopsis_from_v5']['seal'],
    'data_file_sha256': {f: fsha(os.path.join(v5r, 'data', f + '.json')) for f in ('quotes', 'contradictions', 'findings', 'law', 'routing')},
    'records_sha256': items_sha(d5['records']), 'records_count': len(d5['records']),
    'documents_sha256': items_sha(d5['documents']), 'documents_count': len(d5['documents']),
    'gaps_sha256': items_sha(d5['gaps']), 'gaps_count': len(d5['gaps']),
    'entities_sha256': items_sha(d5['entities']), 'entities_count': len(d5['entities']),
    'totals_sha256': sha(sj(man5['totals'])),
    'report_sha256': {f: sha(rep5[f]) for f in ('02-findings.md', '04-findings-packet.md')},
    'report_03_sha256': sha(rep5['03-gaps-and-conflicts.md']),
    'report_03_first_line': first03,
    'report_01_pin_normal_sha256': sha(pin_normal(rep5['01-record.md'])),
    'sorted_json_rule': 'records, documents, gaps and entities: sha256 of each item as json with sorted keys, sorted, one per line',
    'rule': ("roll-up v6 = v5 plus the 40 provider numbers placed in no slice (records of nppes_org_not_in_a_slice and their entities), the NPPES and NUCC documents, "
             "two gaps (nppescode, nppes_not_placed), totals N50 to N52, one report 01 section, two document index lines, two report 03 gap lines and the synopsis "
             "lines that name them. So: quotes, contradictions, findings, law and routing byte-identical; records minus nppes_org_not_in_a_slice, documents minus the "
             "two new, gaps minus the two new, entities minus the new npi entities and totals minus N50 to N52 hash to these values; reports 02 and 04 byte-identical; "
             "report 03 without the two new gap lines equals v5's, and its first fact line is report_03_first_line (it cites the state-sources gap, as every version has); "
             "report 01 without the N50 to N52 lines, the new section (heading to the next heading) and the two new document index lines, with every slice pin line "
             "reduced to PIN, equals v5's reduced the same way")}
RU['documents_count_v6'] = len(d5['documents']) + 2
RU['gaps_count_v6'] = len(d5['gaps']) + 2
RU['entities_count_v6'] = len(d5['entities']) + new_ent
PO = RU['provider_numbers_outside']
PO['npis'] = R['not_placed_npis']
PO['records_fields_sha256'] = R['not_placed_records_fields_sha256']
PO['records_fields_rule'] = 'sha256 of the kept fields of each record, json with sorted keys, one per line, in NPI order'
PO['primary'] = R['not_placed_primary']
PO['npis_already_entities_in_v5_rollup'] = R['not_placed_already_entities_in_v5_rollup']
PO['new_entities'] = new_ent
RU['report_01_section_v0.8'] = {
    'heading': '## Organization provider numbers placed in no slice (N50 to N52)',
    'must': [['not one of the 52', 'as written'], ['exactly one bundle'], ['entered by the organization', 'not a state license']],
    'must_numbers': 'one line holds N50 first, second and third values',
    'table': ('one row per nppes_org_not_in_a_slice record in NPI order: NPI, organization name (NPPES), the practice location state field as written, city, '
              'citing the record and the NPPES document'),
    'gaps': 'the section cites the nppes_not_placed gap and the nppescode gap'}

# 4. the roll-up synopsis bans a sum of the provider numbers with another population
nat = RU['national']
allowed5 = set()
for t_ in man5['totals']:
    allowed5 |= set(re.findall(r'\d+', json.dumps(t_['value']).replace(',', '')))
pops = {'hospitals': nat['N22_roster_hospitals_jurisdictions'][0] if 'N22_roster_hospitals_jurisdictions' in nat else None}
others = []
for k_, v_ in nat.items():
    if k_.startswith(('N22_', 'N43_')) and isinstance(v_, list):
        others.append(v_[0])
    if k_.startswith('N30_'):
        others.append(v_ if isinstance(v_, int) else v_[0])
assert len(others) == 3, others
newban = []
for base in (R['placed_in_a_slice'], R['national_active_in_scope_npis']):
    for o_ in others:
        s_ = base + o_
        if str(s_) not in allowed5:
            newban += [fmt(s_), str(s_)]
RU['synopsis']['ban_numbers'] = sorted(set(RU['synopsis']['ban_numbers']) | set(newban))
RU['synopsis']['ban_numbers_added_v0.8'] = sorted(set(newban))

K['traps']['X50'] = ("unchanged from v5 (per_jurisdiction.unchanged_from_v5): everything its rule lists, the slim index as slim_index_rule says, with the counts: "
                     "documents v5 + 2, gaps v5 + 1, entities entities_count_v6")
K['traps']['X53'] = ("roll-up unchanged from v5 (rollup.unchanged_from_v5): everything its rule lists, with the counts: documents v5 + 2, gaps v5 + 2, entities "
                     "entities_count_v6; report 03's first fact line is report_03_first_line")
K['traps']['X54'] = 'roll-up synopsis: synopsis_from_v5 (v6 without the changed lines equals v5 without them), and no banned sum'
K['traps']['X55'] = ("roll-up report 01 has rollup.report_01_section_v0.8.heading; each group of its must appears in one line of the section; one line holds N50's three "
                     "values; the table has one row per nppes_org_not_in_a_slice record in NPI order with the state field as written, citing the record; the two gaps cited")
K['changes_from_v0.7'] = [{'what': 'four pins restated (slim index, roll-up v5 pin, roll-up report 03 first line, roll-up synopsis bans) and the roll-up report 01 section named; '
                                   'X40 and X42 not run; X50 restated; X53 to X55 added',
                           'why': 'v0.7 could not be met by design on these points; found while reading the builder, before builder 0.6.0 was written or anything was built'}]
json.dump(K, open(OUT, 'w'), indent=1, ensure_ascii=False)
print('written', OUT, 'roll-up new entities', new_ent, 'bans added', sorted(set(newban)))
