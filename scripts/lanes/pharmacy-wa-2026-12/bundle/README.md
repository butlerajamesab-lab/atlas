# WA pharmacy lane: sealed bundle tools (v1, 2026-12-20)

Builds the pharmacy lane as one sealed bundle in export format 0.1-DRAFT, in the shape of the elder-care v24 packet
(Alexander, 2026-12-20 18:31 UTC: "All lanes should be like this").

- `build_pharmacy_bundle.py <pharmacy-lane dir> <export-format tools dir> <out>`: builds from the lane's published releases (pinned by sha256).
- `grade_pharmacy_bundle_key.py <key> <bundle> [--public html] [--admin html]`: grades against `docs/keys/pharmacy-lane/WA_PHARMACY_BUNDLE_KEY_v0.1.json`.
- `render_pharmacy_readable.py <bundle> <out.pdf> public|admin`: the readable editions.

The key and its separate recount (`docs/keys/pharmacy-lane/`) were committed before the builder (c508719, amendment c987137).

v1 result: seal e0472b183690bdcb398b7e98c515b818fec81905d1cd9c632532885c4a405498; key grade 35 of 35 with both editions;
shared end checks 11 of 12 (check 9 needs the private blocked-names list, run by the exports thread); two builds byte-identical.
Placed at `/mnt/project-files/export-format/bundles/wa-pharmacy-lane-2026-12-v1/` with its README, results and PDFs.

Grader correction, disclosed: after the first render X05 failed on 25 held OCR passages whose mid-passage snippet was boilerplate
also printed in public text-layer passages. The grader now tests the full passage and a window unique to it; the key's rule did not change.

v2 (builder 0.2.0, key v0.2 committed first in 25edafc): same records as v1; count words agree with their number; each prescriber's roles grouped by facility
(start dates in the readable view's Appendix C); every input pin enforced, the eCFR sections included (code review on this PR). Seal
1a668c3fd292a55bc6b892d78beff494799b1b2d77b82872fc0d4f5360f499c6, supersedes v1; key 39/39 with both editions; replay identical.
v1 is reproduced by builder 0.1.0 at commit 7762558. The grader grades both keys (v1 still 35/35).
