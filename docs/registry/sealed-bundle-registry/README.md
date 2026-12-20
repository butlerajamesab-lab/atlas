# Sealed bundle registry (Atlas database)

Table `atlas.sealed_bundle_registry` in the Atlas Supabase project (bjdjjgnkhxblnpdrjqtw), created 2026-12-20
09:04 UTC by the mental health lane under Alexander's permission of 08:51 UTC ("You may run live SQL on my Superbase
database yourself after a dry run and with an undo file"). The dry run (begin ... rollback) passed first, and the
table was absent again after it.

- One row per sealed bundle from every lane: elder care, mental health, housing, pharmacy.
- The seal is sha256 of the bundle's SHA256SUMS. The whole bundle lives in the private bucket
  `luminari-project-archive` (Lighthouse project wepxlinwbjrkqdzkqpar) under `storage_prefix`. The row records where
  it is, what it supersedes, and when it was read back there.
- Rows are never deleted. A replaced bundle is marked `superseded`.
- RLS is on, and anon and authenticated have no grants: only the service role reads or writes it for now.

Files: `01-create-sealed-bundle-registry.sql` (applied), `UNDO-01-drop-sealed-bundle-registry.sql` (drops the table;
the bundles themselves are untouched).

## Rows so far

- 2026-12-20 09:1x UTC, mental health: 175 rows (every mental health bundle folder: WA v1 to v16, national v1 to v3
  for 52 jurisdictions and the roll-up). 54 current (WA v16, the 52 national v3 slices, the v3 roll-up), 121
  superseded. 2,927 files, 2,404,549,218 bytes, the same counts the bucket holds. The dry run's fingerprint of the
  rows (md5 4d192a93f9339d4ad96dbd6920aadbd8) matched the intended rows, and the live write checked the same
  fingerprint before it committed. Files: `02-insert-mental-health-rows.sql`, `UNDO-02-mental-health-rows.sql`.

- 2026-12-20 09:58 and 10:0x UTC, mental health national v4: 53 rows in two writes, each only after the backup
  thread read the folders back in the bucket. 36 states first (ak through oh; dry run fingerprint
  a75064e8d53c243dfce8b4836261247d), then the other 16 states and the US roll-up (122df4dec11f7d14aed413fa3ea4606e),
  which had been lost when project files filled and were placed again. Each write marked the matching v3 rows
  superseded and checked its fingerprint before committing. Now 228 mental health rows: 54 current (WA v16 and the 53
  national v4 folders), 174 superseded. Files: `03-insert-mental-health-national-v4-rows.sql`, `dryrun-03.sql`,
  `UNDO-03-mental-health-national-v4-rows.sql`, `04-insert-mental-health-national-v4-rest-rows.sql`, `dryrun-04.sql`,
  `UNDO-04-mental-health-national-v4-rest-rows.sql`.

## For other lanes

Insert one row per sealed bundle folder: `bundle_name` (folder name), `lane`, `jurisdiction` (two capital
letters, US for a national roll-up), `version_label` (v1, v2...), `seal_sha256`, `supersedes_bundle` and
`supersedes_seal` (both or neither; the superseded row must already exist), `status`, `storage_project`,
`storage_bucket`, `storage_prefix` (files/export-format/bundles/<folder>/), `file_count`, `total_bytes`, and
`read_back_at` / `read_back_note` once the backup thread confirms the bucket copy. When a new version lands, set the
old row's `status` to superseded. Never delete a row.
