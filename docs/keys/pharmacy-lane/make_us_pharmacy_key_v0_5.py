#!/usr/bin/env python3
"""Writes US_PHARMACY_STATE_BUNDLES_KEY_v0.5.json: v0.4 with the explorer record file narrowed, on the Prism lane's ask,
written before the bundle builder carries any spine or explorer file. Every other v0.4 item is carried and the script
stops if one differs. No expected count changes.

What changes, and why:
  1. data/records_spine.json.gz holds only the role records the spine rows point to. The Prism lane (rule owner of the
     explorer cut) asked for this on 2026-12-22 13:24 UTC: its instance has 512 MB, sits at 300 to 370 MB idle, and the
     reader opens a slice's whole record file each time a record is read. data/records_spine.json is unchanged: it keeps
     the nursing-home citation records it held before and adds the role records.
  2. T24 counts the records in the compressed file.
  3. The explorer index states each finding's visibility by the shared slice rule (a finding resting on one record is
     admin, reason single_record). findings.json is carried unchanged.
  4. The name of a population facility in the index is stated.

Usage: python3 -I make_us_pharmacy_key_v0_5.py <key v0.4 json> <out json>"""
import copy, hashlib, json, sys

V4 = json.load(open(sys.argv[1], encoding='utf-8'))
assert V4['key_version'] == '0.4'
K = copy.deepcopy(V4)
K['key_version'] = '0.5'
K['written'] = '2026-12-22, after the spine release was built and graded against v0.4 (9 of 9) and before the bundle builder carries any spine or explorer file'
K['amends'] = {'key': 'US_PHARMACY_STATE_BUNDLES_KEY_v0.4.json', 'sha256': hashlib.sha256(open(sys.argv[1], 'rb').read()).hexdigest(),
               'what_changes': ['definitions.prescriber_spine.explorer_files: data/records_spine.json.gz holds the role records only; the index states finding visibility and the facility name rule',
                                'definitions.prescriber_spine.totals: T24 added', 'definitions.prescriber_spine.record_fields added (the field names of the two new streams)',
                                'expected.single_record_findings added', 'traps: the .gz trap reworded for the narrowed record file', 'decided: lines added'],
               'unchanged': 'every other item of v0.4, checked by this script; expected.prescriber_spine is byte for byte the v0.4 value, so the spine release graded against v0.4 stands'}
D = K['definitions']['prescriber_spine']
X = D['explorer_files']
OLD_GZ = 'the bytes of data/records_spine.json, compressed'
assert X['data/records_spine.json.gz'] == OLD_GZ
X['data/records_spine.json.gz'] = ('only the records the spine rows point to (the prescriber_owner_role_by_facility_state records), in record_id order, as one JSON list; '
                                   'each equals the row with the same record_id in data/records_spine.json; no citation record is in it')
X['data/slim_index.json'] += ('. Each finding entry carries visibility by the shared slice rule: admin with reason single_record when the finding rests on one record, else public. '
                              'A population facility is named as entities.json names it: the name an earlier record of the bundle gave it, else the Enrollments file\'s '
                              'DOING BUSINESS AS NAME, else its ORGANIZATION NAME; both Enrollments names are on its cms_facility_enrollment record')
D['totals']['T24'] = 'the compact record file: [records in data/records_spine.json.gz]; equals the role records of T23'
rf = D['release']['state_files']
D['record_fields'] = {'prescriber_owner_role_by_facility_state': rf['<st>/<st>-prescriber-owner-roles-by-facility-state.csv'],
                      'cms_facility_enrollment': rf['<st>/<st>-facility-enrollments-six-files.csv']}
OLD_TRAP = [t for t in K['traps'] if t.startswith('each .gz explorer file decompresses')]
assert len(OLD_TRAP) == 1
K['traps'][K['traps'].index(OLD_TRAP[0])] = ('each .gz explorer file decompresses to rows of its sealed source file: the index rows equal spine.json; every record in data/records_spine.json.gz '
                                             'equals the row with the same record_id in data/records_spine.json, the set is exactly the records the spine rows point to, and no citation record is in it')
# findings resting on one record, read from this key's own per-state expectations (F01, F02: [homes, citations]; F03: [hospitals, citations]; F04 and F05 always rest on two or more records)
single = {}
for st, e in sorted(V4['expected']['per_state'].items()):
    f = e['findings']
    one = [k for k, name in (('F01', 'F01_homes_citations'), ('F02', 'F02_homes_citations'), ('F03', 'F03_hospitals_citations')) if f[name][1] == 1]
    if one:
        single[st] = one
assert single == {'HI': ['F01']}, single
K['expected']['single_record_findings'] = {
    'by_state': single,
    'in_the_index': "Hawaii's F01 (one nursing-home drug citation graded G to L, at one home) is admin, reason single_record, in data/slim_index.json; every other finding entry of the 53 bundles is public",
    'carried_unchanged': "findings.json and the reports of Hawaii's bundle are carried as its first version sealed them, where that finding prints with no visibility mark. "
                         "That is a known difference from the single-evidence rule; this version states it in the bundle's manifest and README and does not rebuild the reports. "
                         "A corrected Hawaii version (the finding marked admin, a public and an admin edition) is Alexander's call."}
K['decided'] = V4['decided'] + [
    "The Prism lane, 2026-12-22 13:24 UTC (rule owner of the explorer cut): the compact record file carries the role records only; the drug-citation records stay in the bundle's own files. "
    "Measured by that lane: its instance has 512 MB, 300 to 370 MB in use idle. This key follows it; data/records_spine.json itself is unchanged from v0.4.",
    "Mine, his to change: the explorer index states each finding's visibility by the shared slice rule (single_record is admin). One finding in the 53 bundles rests on one record: Hawaii's F01. "
    "Its first version printed it with no mark. This version adds the spine only, so it marks the finding in the new index, says so in Hawaii's manifest and README, and leaves the correction of the reports to Alexander.",
]
# nothing else moved
a, b = copy.deepcopy(V4), copy.deepcopy(K)
for d in (a, b):
    for k in ('key_version', 'written', 'amends', 'decided', 'traps'):
        d.pop(k)
    d['expected'].pop('single_record_findings', None)
    ps = d['definitions']['prescriber_spine']
    ps['explorer_files'].pop('data/records_spine.json.gz'); ps['explorer_files'].pop('data/slim_index.json'); ps['totals'].pop('T24', None); ps.pop('record_fields', None)
assert a == b, 'an item of v0.4 other than the named ones differs'
assert K['expected']['prescriber_spine'] == V4['expected']['prescriber_spine']
assert len(K['traps']) == len(V4['traps']) and sum(1 for x, y in zip(K['traps'], V4['traps']) if x != y) == 1
json.dump(K, open(sys.argv[2], 'w', encoding='utf-8'), indent=1, ensure_ascii=False, sort_keys=False)
print('written', sys.argv[2], hashlib.sha256(open(sys.argv[2], 'rb').read()).hexdigest())
