"""Write WA mental health key v0.22: one correction of v0.21 found by the grade of v17 (seal 4cf59a5c..., 2026-12-20 11:30 UTC).

v17 under v0.21 gave 236 of 237. The one failure, X48, is a key defect, not a bundle defect: v0.21 named two NPPES
organization name fields as names carried on purpose and left out a third, 'Parent Organization LBN'. The organization
whose legal business name holds one screened owner-file name is an NPPES subpart, and its parent organization's legal
business name, as NPPES publishes it, is the same text. v0.22 adds that field. Nothing else changes: every record,
total, spine row and report line stays pinned exactly as v0.19 to v0.21 pinned them, and no builder change follows.
"""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
K = json.load(open(os.path.join(HERE, 'WA_MENTAL_HEALTH_BUNDLE_KEY_v0.21.json')))
assert K['key_version'] == '0.21'
F21 = K['org_name_fields_v21']
K['key_version'] = '0.22'
K['written'] = '2026-12-20, after the grade of v17 (seal 4cf59a5cbda1fccd3c87c511798ea5820620c9ff33060c62bae51d524f722f28) under v0.21; no builder change follows'
K['status'] = ("Answer key v0.22: one correction of v0.21 found by the grade of v17 (236 of 237): X48's NPPES organization name fields also include "
               "'Parent Organization LBN'; see correction_v22. " + K['status'])
K['org_name_fields_v22'] = {'stream': F21['stream'], 'fields': F21['fields'] + ['Parent Organization LBN'],
                            'rule': ("official names of provider organizations as NPPES publishes them, the organization's own and its parent organization's, "
                                     "are names carried on purpose, like prescriber names: the owner-name screen (X48) blanks these three fields of these records, "
                                     "and entities.json's npi entities, before it looks. Shared check 9 runs with --system-name-streams for the first two fields and "
                                     "sets aside an occurrence inside the full name those fields hold wherever it appears. The bundle joins no organization to any owner.")}
for t in K['traps_must_not_appear']:
    if t['id'] == 'X48':
        t['check'] = t['check'] + " [v0.22: the parent organization's legal business name is cleaned too (org_name_fields_v22)]"
assert sum(1 for t in K['traps_must_not_appear'] if '[v0.22:' in t['check']) == 1
K['correction_v22'] = {
    'found': 'Grade of v17 (seal 4cf59a5c..., two identical builds, shared checks 12 of 12) under key v0.21, 2026-12-20 11:30 UTC: 236 of 237, X48 alone.',
    'key_defect': ("X48 found the same screened owner-file name it set aside in the organization's legal business name inside the same record's "
                   "'Parent Organization LBN'. The organization is an NPPES subpart ('Is Organization Subpart' Y) and NPPES lists its parent's legal business name "
                   "as the same text. v0.21 listed only the organization's own two name fields."),
    'where_found': 'located by a scan that prints the file, stream and field of each occurrence and never the name: records.json, stream nppes_org_wa_mh, '
                   "fields 'Provider Organization Name (Legal Business Name)' and 'Parent Organization LBN'; entities.json and slim_index.json npi entities, "
                   'which X48 already blanks',
    'bundle_changes_after_this_key': [],
    'graded_under_older_keys': 'v17 is graded under v0.19, v0.20 and v0.21 too; X48 fails there and that failure is kept.',
    'undo': 'git revert the commit that adds this file; v0.21 remains.'}
json.dump(K, open(os.path.join(HERE, 'WA_MENTAL_HEALTH_BUNDLE_KEY_v0.22.json'), 'w'), indent=1, ensure_ascii=False)
print('written v0.22')
