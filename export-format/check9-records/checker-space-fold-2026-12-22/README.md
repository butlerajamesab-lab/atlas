# Check 9: fold runs of spaces when comparing a set-aside name (PROPOSED, not installed)

Date: 2026-12-22, 14:41 to 14:54 UTC. Owner: exports / elder-care lane. Keel agreed with conditions; the shared tools/check_bundle.py (sha256 7f7e43e583205464…) is unchanged until the housing lane says it is free.

Why: a field as filed can hold a run of spaces (EPA SDWIS ADMIN_NAME) that a report prints as one space. The checker set a name aside only on the field's exact text, so the same system-side name printed with one space was flagged.

Change (change.diff, 8 added lines): a second comparison against each set-aside full name with its runs of spaces folded to one. The search for a blocked name (_found) is unchanged. Proposed file sha256 50c45ce56bbbc852….

Proof
- Pennsylvania EPA water (names-check-v1), four fields set aside: old FAIL, new PASS. Two fields only: still FAIL. Nothing set aside: still FAIL.
- Same lines old and new: EPA 57 folders x 2 forms (114 of 114); pharmacy 54 folders (54 of 54, all PASS); elder care WA v28 + 52 states v7 (53 of 53, all PASS); tribal WA v6 with and without its set-aside (2 of 2).
- Altered copies of the Pennsylvania bundle, four fields set aside (alt.py): A bare term added FAIL; B term with another surname FAIL; C the same with many spaces FAIL; D term between runs of spaces FAIL; E term put in a field that is not set aside FAIL; I the contact's name with two spaces (neither as filed nor folded) FAIL. Controls: G unaltered PASS; H contact's name with one space added again PASS. A ninth case (F) broke the JSON it altered, so the checker printed no line; it is not counted.

Undo: do not install, or restore the dated copy of the old checker.

## Installed 2026-12-22 14:58 UTC

- Housing lane said the file was free at 14:57 UTC. Installed 14:58 UTC: tools/check_bundle.py is now sha256 50c45ce56bbbc852… ; the old checker is kept as tools/check_bundle_7f7e43e5.py (sha256 7f7e43e583205464…). Undo: copy the old file back over check_bundle.py.
- After install: Pennsylvania EPA water with four fields set aside prints "9 PASS ... 0 found"; check 11 PASS.
- Housing bundles, old and new, private list, nothing set aside (14:58 to 15:00 UTC): wa-housing-2026-12-v7 every printed line identical; or-housing-federal-2026-12-v4 (unzipped to scratch with its export_meta.json) every printed line identical. On both, check 9 prints "FAIL 1 names checked; 1 found" with nothing set aside: the housing lane has not declared system-side name fields to this check yet.
- NOT DONE (paused at 14:59 UTC on Alexander's word): the Atlas repository copy export-format/tools/check_bundle.py still holds 7f7e43e5; lanes other than EPA, housing and Keel have not been told.
