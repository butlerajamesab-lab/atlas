"""Write WA mental health key v0.21: corrections of v0.20 found by the first grade of v17 run 1 (2026-12-20 ~11:00 UTC).

Each is a key or grader defect, not a bundle defect; each is named below with its cause. The v17 builder also changes
in three small ways after this key is pushed (the link table in NPI order, which X46 already asked for; a citation on
each NUCC code row, which shared check 7 asks for; the words 'secondary practice locations' in lower case, which X112
already asked for). Nothing here relaxes what the bundle must hold: every record, total, spine row and report line
stays pinned exactly as v0.19 and v0.20 pinned them.
"""
import hashlib, json, os
HERE = os.path.dirname(os.path.abspath(__file__))
B16 = '/mnt/project-files/export-format/bundles/wa-mental-health-facilities-cms-2026q3-v16/bundle'
K = json.load(open(os.path.join(HERE, 'WA_MENTAL_HEALTH_BUNDLE_KEY_v0.20.json')))
assert K['key_version'] == '0.20'
meta16 = json.load(open(os.path.join(B16, 'export_meta.json')))
assert meta16['seal'] == K['unchanged_v19']['from_seal']
sha_s = lambda s: hashlib.sha256(s.encode('utf-8')).hexdigest()
r04 = open(os.path.join(B16, 'report', '04-findings-packet.md'), encoding='utf-8').read()
assert sha_s(r04) == K['unchanged_v19']['report_sha256']['04-findings-packet.md']
lines, under, drop = [], None, 0
for l in r04.split('\n'):
    if l.startswith('## '): under = l
    if under == '## 4. Gaps' and l.startswith('- ') and ' gaps and 0 contradictions are listed in report 03.' in l and '37 gaps' in l:
        drop += 1; continue
    lines.append(l)
assert drop == 1
PN = K['slice']['spines']['provider_number']
K['key_version'] = '0.21'
K['written'] = '2026-12-20, after the first grade of v17 run 1 and before the v17 rebuild; the three builder changes it names come after it is pushed'
K['status'] = ('Answer key v0.21: corrections of v0.20 found by the first grade of v17 run 1. Five checks restated (X14, X46, X48, X92, X113), '
               'each because the check, not the bundle, was wrong for a bundle that carries organization provider numbers; see correction_v21. ' + K['status'])
K['unchanged_v19']['report04_without_gap_count_line_sha256'] = sha_s('\n'.join(lines))
K['unchanged_v19']['report04_rule_v21'] = ("report 04 of v17 without the NUCC document line and without its gap-count line under '## 4. Gaps' hashes to "
                                           'report04_without_gap_count_line_sha256 (v16 without its own gap-count line); the gap-count line reads 38')
K['org_name_fields_v21'] = {'stream': PN['stream'], 'fields': ['Provider Organization Name (Legal Business Name)', 'Provider Other Organization Name'],
                            'rule': ("official names of provider organizations as NPPES publishes them are names carried on purpose, like prescriber names: "
                                     "the owner-name screen (X48) blanks these two fields of these records, and entities.json's npi entities, before it looks; "
                                     "shared check 9 runs with --system-name-streams for the same two fields. The bundle joins no organization to any owner.")}
K['x14_codes_set_aside_v21'] = sorted(list(PN['codes_in']) + list(PN['codes_left_out']))
K['x46_rule_v21'] = 'NPIs in report tables are in ascending order within each table (a run of lines starting with |), not across every table of every report'
K['x92_rule_v21'] = "X92's gap clause counts the gaps other than v17's new one (the gap matched by gap_keywords_v19): v12's 36 ids plus the whole-hospital gap (37)"
CH = {
 'X14': ("set aside the NUCC codes of this key (x14_codes_set_aside_v21) before looking for 'N times' or 'Nx' wording", 
         "A NUCC code such as 320800000X ends in a digit run and an X, which the 'Nx' pattern read as a multiplier."),
 'X46': ('NPIs in NPI order within each report table',
         "The grader read every NPI in every table of every report as one list. v17's organization link table sits in report 01 before the prescriber tables, so one combined list cannot be in order even when each table is. The check text always said 'any list'."),
 'X48': ('the NPPES organization name fields are cleaned like prescriber name fields (org_name_fields_v21)',
         "Shared check 9 and X48 found one screened owner-file name inside one organization's legal business name, a counseling practice named after a person, as NPPES publishes it. v6 set aside names found inside names carried on purpose (prescribers, WA owners) the same way. No organization is joined to an owner."),
 'X92': ("the gap clause leaves out v17's new gap (x92_rule_v21)",
         'X92 was written for v14 and counted 37 gaps; key v0.19 adds one gap and did not restate X92.'),
 'X113': ("report 04's gap-count line is dropped from both sides before comparing (report04_without_gap_count_line_sha256)",
          "v0.20 dropped the line from v17 only, so v17 had one line fewer than v16 and could never match.")}
for t in K['traps_must_not_appear']:
    if t['id'] in CH:
        t['check'] = t['check'] + ' [v0.21: ' + CH[t['id']][0] + ']'
assert sum(1 for t in K['traps_must_not_appear'] if '[v0.21:' in t['check']) == 5
K['correction_v21'] = {
    'found': 'First grade of v17 run 1 under key v0.20 (2026-12-20 ~11:00 UTC): 230 of 237; and shared check 9 on the same bundle.',
    'key_or_grader_defects': {k: v[1] for k, v in CH.items()},
    'grader_defect_fixed_before_this_key': "X108 compared the field order of each record with fields_kept; records.json is written with sorted keys. It now compares the field set, as the check text says ('fields exactly records.fields_kept'). The fields hash already passed.",
    'bundle_changes_after_this_key': ['the organization link table in NPI then CCN order (X46 and the key spine_row order already asked for it)',
                                      'a document citation on each NUCC code table row (shared check 7)',
                                      "'secondary practice locations' in lower case in the report 01 section (X112's section_must already asked for it)"],
    'graded_under_older_keys': 'v17 is graded under v0.19 and v0.20 too; the failures these corrections explain are expected there and are kept.',
    'undo': 'git revert the commit that adds this file; v0.20 remains.'}
json.dump(K, open(os.path.join(HERE, 'WA_MENTAL_HEALTH_BUNDLE_KEY_v0.21.json'), 'w'), indent=1, ensure_ascii=False)
print('written v0.21', K['unchanged_v19']['report04_without_gap_count_line_sha256'][:12])
