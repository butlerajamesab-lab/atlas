"""Write WA mental health key v0.20: a correction of v0.19 (one check, X113), written before any v17 grade.

Found while the first v17 build ran (2026-12-20 ~10:45 UTC), by reading the builder's report 04 code: the one line
under '## 4. Gaps' counts the gaps ("37 gaps" in v16) and cites the first gap by id. v17 adds one gap, so that line
must read 38 and may cite a different first gap. Key v0.19's X113 allowed only the NUCC document line to differ in
report 04. A key defect, not a bundle defect. Nothing else changes.
"""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
K = json.load(open(os.path.join(HERE, 'WA_MENTAL_HEALTH_BUNDLE_KEY_v0.19.json')))
assert K['key_version'] == '0.19'
K['key_version'] = '0.20'
K['written'] = '2026-12-20, while the first v17 build ran and before any v17 grade; nothing in the builder changed for it'
K['status'] = ('Answer key v0.20: a correction of v0.19, written before any v17 grade. Key v0.19\'s trap X113 let report 04 differ from v16 only by the '
               'NUCC document line, but report 04 also counts the gaps on the line under "## 4. Gaps" (37 in v16) and cites the first gap by id; v17 adds '
               'one gap, so that line reads 38. X113 now allows that one line too. Everything else is v0.19 unchanged. ' + K['status'])
K['unchanged_v19']['report04_also_without'] = {
    'under_heading': '## 4. Gaps',
    'line_contains': ' gaps and 0 contradictions are listed in report 03.',
    'v16_reads': '37 gaps', 'v17_reads': '38 gaps',
    'why': 'the line counts the gaps and cites the first gap by id; v17 adds exactly one gap (nppescode)'}
for t in K['traps_must_not_appear']:
    if t['id'] == 'X113':
        assert t['check'].endswith("report 04 without the NUCC document line equal v16's"), t['check'][-80:]
        t['check'] = t['check'][:-len("report 04 without the NUCC document line equal v16's")] + (
            "report 04 without the NUCC document line and without the gap-count line under '## 4. Gaps' (37 in v16, 38 in v17) equal v16's")
        break
else:
    raise SystemExit('X113 missing')
K['correction_v20'] = {
    'found': 'Reading the report 04 code while the first v17 build ran (2026-12-20 ~10:45 UTC), before any v17 grade.',
    'cause': ("Key v0.19's X113 counted only the NUCC document line as report 04's change. Report 04's '## 4. Gaps' line prints len(gaps) and cites the "
              'first gap by id, so adding the nppescode gap changes it from 37 to 38. A key defect, not a bundle defect.'),
    'change': 'X113 check text restated; unchanged_v19.report04_also_without names the one extra line. Nothing else.',
    'graded_under_v19_too': 'v17 is graded under v0.19 as well; X113 there is expected to fail on this line alone, and the result is kept.',
    'undo': 'git revert the commit that adds this file; v0.19 remains the pre-build key.'}
json.dump(K, open(os.path.join(HERE, 'WA_MENTAL_HEALTH_BUNDLE_KEY_v0.20.json'), 'w'), indent=1, ensure_ascii=False)
print('written v0.20')
