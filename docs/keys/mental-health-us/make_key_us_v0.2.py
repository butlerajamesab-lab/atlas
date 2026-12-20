#!/usr/bin/env python3
"""Writes US_MENTAL_HEALTH_FEDERAL_SLICE_KEY v0.2 from key v0.1 and recount v0.2. No number is typed by hand.

v0.1 is kept beside this file, unchanged. v0.2 changes exactly three things, each written under changes_from_v0.1:
1. N19, the exclusions spine rows and the records_spine rows follow the key's own written rule (one row per LEIE record
   and one per Part D record of the same NPIs). Only CA and TX change; they are the only jurisdictions where one NPI has
   more than one LEIE record.
2. New trap X19 and template.slim_index_must_carry.entities: the slim index lists only the roster CCNs and the entities a
   spine row points to, each with the name entities.json gives it (the explorer lane's ask, 2026-12-20).
3. X01 and X02 are judged on the builder's own words, as X02 already states; a word inside a value copied verbatim from a
   source record (a hospital's name as CMS publishes it, such as NORTH STAR HOSPITAL) is not the builder's word.
Usage: python3 -I make_key_us_v0.2.py <key_v0.1.json> <recount_v0.2_output.json> <out.json>
"""
import json, sys
K = json.load(open(sys.argv[1])); R = json.load(open(sys.argv[2]))
assert K['version'] == '0.1'
K['version'] = '0.2'
K['written'] = '2026-12-20'
K['written_before'] = 'builder 0.2.0 (slim index trim) and the rebuild of every slice and the roll-up under it'
K['recount'] = {'script': 'key_recount_us_v0.2.py', 'output': 'key_recount_us_v0.2_output.json', 'key_writer': 'make_key_us_v0.2.py',
                'previous': 'key_recount_us_v0.1.py (kept)'}
changed = {}
for st, E in K['per_jurisdiction'].items():
    v = R['per_jurisdiction'][st]
    n19 = v['N19_exclusions_spine_rows_official_id']
    if E['N19_exclusions_spine_rows_official_id'] != n19:
        changed[st] = [E['N19_exclusions_spine_rows_official_id'], n19]
    E['N19_exclusions_spine_rows_official_id'] = n19
    E['spine_rows']['exclusions'] = n19
    E['records_spine_rows'] = E['spine_rows']['ownership'] + n19
    E['slim_entities'] = v['slim_entities']
    E['slim_entities_sha256'] = v['slim_entities_sha256']
assert set(changed) == {'CA', 'TX'}, changed
K['template']['slim_index_must_carry']['entities'] = ('only the roster CCNs and the entities a spine row points to (owner rows point to roster CCNs; '
    'exclusions rows to the excluded prescribers\' NPIs), each with entity_id, id_system and name_as_listed as entities.json gives them; '
    'count = per_jurisdiction slim_entities, sha256 of the sorted ids joined by newline = slim_entities_sha256. Every other record stays in data/records.json.')
K['traps']['X19'] = ('slim_index entities are exactly the roster CCNs plus the entities a spine row points to (no other entity), and each '
                     'name_as_listed equals the entity\'s name in entities.json')
K['traps']['X01'] += '. Judged on the builder\'s own words: a word inside a value copied verbatim from a source record (a name as CMS publishes it) is not one'
K['traps']['X02'] += '. A word inside a value copied verbatim from a source record (a hospital\'s name as CMS publishes it, such as NORTH STAR HOSPITAL) is not the builder\'s word'
K['changes_from_v0.1'] = [
    {'what': 'N19, spine_rows.exclusions and records_spine_rows recomputed by the key\'s own rule (LEIE rows + distinct NPIs)',
     'why': 'v0.1\'s recount counted 2 x distinct NPIs, against template.spines.exclusions.rows ("one per LEIE record and one per Part D record of the same NPIs") '
            'and trap X18 (every LEIE row carried). The template slices showed it: CA has 58 LEIE rows for 57 NPIs, TX 31 for 29.',
     'changed': {st: {'v0.1': a, 'v0.2': b} for st, (a, b) in sorted(changed.items())}},
    {'what': 'X19 and slim_index_must_carry.entities: slim index trimmed to roster CCNs plus spine-pointed entities',
     'why': 'Explorer lane (2026-12-20): the explorer reads only slim_index, spine and records_spine, and Prism deploys from its repository, so these three files must be small. '
            'Listing every Part D prescriber made the 52 slim indexes 142 MB.'},
    {'what': 'X01 and X02 judged on the builder\'s own words',
     'why': 'The v0.1 grader matched STAR inside the CMS name NORTH STAR HOSPITAL (CCN 024001, Alaska) and failed X02, which by its own text covers words added by the builder. '
            'Changing a published name would falsify the record. Proven on altered copies: a builder line with "star rating" or "best" still fails; a bare "stars" beside the name still fails.'},
]
json.dump(K, open(sys.argv[3], 'w'), indent=1, sort_keys=False)
print('written v0.2; N19 changed in', sorted(changed))
