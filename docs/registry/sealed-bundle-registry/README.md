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

- 2026-12-20 10:28 UTC, housing: 54 rows in one write, after the backup thread read every folder back in the bucket
  (Washington v1 and v2 at 09:00 UTC, the 52 national folders at 10:20 UTC) and a recheck at 10:25 UTC found all 54
  folders equal to project files on file count and bytes. 53 current: wa-housing-2026-12-v2, the 51 slices
  <st>-housing-federal-2026-12-v1 (49 states, DC, PR) and the US roll-up us-housing-federal-2026-12-v1. 1 superseded:
  wa-housing-2026-12-v1, which v2 supersedes. 494 files, 412,161,735 bytes. Each slice folder is the compact set
  (bundle.zip holds every sealed file); its seal was recomputed from the zip before the write. The dry run's
  fingerprint (md5 c0e31bbc6071a814106c116f67f3e925) matched the intended rows, it rolled back to 0 housing rows, and
  the live write checked the same fingerprint before it committed. Mental health rows were untouched (228). Files:
  `05-insert-housing-rows.sql`, `dryrun-05.sql`, `UNDO-05-housing-rows.sql`, `bucket-recheck-05.sql` (the read-only
  recheck, run on the Lighthouse project), `intended-rows-05.json`.

- 2026-12-20 20:4x UTC, housing in the v24 packet format (file 12): 53 new current rows and 53 earlier rows marked
  superseded (never deleted), after the backup thread read all 53 folders back in the bucket (20:33 UTC note: 409
  files, 319,230,067 bytes, 409 of 409 hashed against housing-lane/national-2026-12-v2/placement-record.json) and my
  own storage.objects recheck at 20:35 UTC (fingerprint 39a7c7d551efa54c85cff4f7f9fd615c, equal to the placement
  record). Current: wa-housing-2026-12-v3 (supersedes v2), the 51 <st>-housing-federal-2026-12-v2 (each supersedes
  its v1) and us-housing-federal-2026-12-v2 (supersedes v1, pins the 52 member seals). Before: 54 housing rows,
  fingerprint c0e31bbc6071a814106c116f67f3e925 (checked live). The dry run returned 107 rows with md5
  073df2cfdc5375099f5063353066b127 and rolled back; the live write checked the same values inside its transaction.
  Checked after: 107 housing rows (53 current, 54 superseded), the same fingerprint; the answer-key, builder, notes
  and read-back text of the 53 new rows matched the file's own text by md5; mental health rows untouched (390, 54
  current). Files: `12-housing-v24-rows.sql`, `dryrun-12-housing-v24.sql`, `UNDO-12-housing-v24-rows.sql` (removes the
  53 new rows and sets the 53 earlier rows back to current), `intended-rows-12-housing.json`,
  `housing-rows-before-12.json`, `make_registry_sql_12_housing.py` (generator).
  Correction: I first saved these as number 06, which mental health had already used, and my `dryrun-06.sql`
  overwrote theirs at 20:34 UTC. Their file was put back at 20:4x UTC from Atlas main (commit e6d2469); its md5
  a2efbf0b0a41f955b801b84eb40e95f4 equals the bucket copy swept at 15:54 UTC, so it is byte for byte the original.
  The copies still named `06-housing-v24-rows.sql`, `UNDO-06-housing-v24-rows.sql`, `intended-rows-06.json`,
  `housing-rows-before-06.json` and `make_registry_sql_06.py` are the same bytes as the 12 files; the 12 names are
  the record. Housing file names carry the word housing from now on, so a shared number can't overwrite another
  lane's file.

## For other lanes

Insert one row per sealed bundle folder: `bundle_name` (folder name), `lane`, `jurisdiction` (two capital
letters, US for a national roll-up), `version_label` (v1, v2...), `seal_sha256`, `supersedes_bundle` and
`supersedes_seal` (both or neither; the superseded row must already exist), `status`, `storage_project`,
`storage_bucket`, `storage_prefix` (files/export-format/bundles/<folder>/), `file_count`, `total_bytes`, and
`read_back_at` / `read_back_note` once the backup thread confirms the bucket copy. When a new version lands, set the
old row's `status` to superseded. Never delete a row.
- 2026-12-20 11:24 UTC, mental health national v5: 53 rows in one write, after the backup thread read all 53 v5
  folders back in the bucket at 11:16 UTC (1,375 files, 1,663,071,514 bytes, every file matching on size and
  checksum). The 53 `<st>-mental-health-federal-cms-2026q3-v5` rows are current; the 53 v4 rows they supersede are
  now marked superseded (never deleted). v5 corrects the synopsis money line in 10 slices (AL, AR, CA, DC, GA, ME,
  MS, NY, PA, TN). The dry run (53 values, 53 matched v4 rows, 53 of them current, 0 already there) gave md5
  67c61da6b7a4976475fa01e1b4161287, and the live write checked the same fingerprint before and after its update
  and insert, inside one transaction. Files: `dryrun-06.sql`, `06-insert-mental-health-national-v5-rows.sql`,
  `UNDO-06-mental-health-national-v5-rows.sql`.

## 2026-12-20 12:1x UTC, mental health WA v17

- `dryrun-07.sql` returned 1 row, v16 matched and current, 0 already there, fingerprint `2364555b3c195a093213d3c44e0216b7`
  (equal to the local one), after the backup thread's read-back at 12:10:35 UTC (46 files, every file matching).
- `07-insert-mental-health-wa-v17-rows.sql` ran in one transaction with its guard: WA v17 `current` (seal 4cf59a5c...),
  v16 `superseded`. Checked after: 1 current WA facilities row, v17.
- Undo: `UNDO-07-mental-health-wa-v17-rows.sql` (saved before the write) removes the v17 row and sets v16 back to current.

## 2026-12-21 00:26 UTC, mental health WA v19 read-back note (file 14)

- The backup thread re-read WA v19 at 21:00 UTC Dec 20, after the readable PDFs were re-rendered (Codex P2 on atlas PR 166;
  seal f88d8648 unchanged). The bucket's main prefix still holds the first read-back's copies (49 files, 66,131,833 bytes,
  equal to the row), and the new README.md and both PDFs (3 files, 3,774,402 bytes) sit under `updates/20261220T2100Z/`.
  So `file_count` and `total_bytes` stay as they were, and only `read_back_note` gains one sentence.
- `dryrun-14-mental-health-wa-v19-note.sql` (begin..rollback) gave note md5 `b283ecf9f439ef692b5698c68557acdb`, as intended.
  `14-update-mental-health-wa-v19-note.sql` ran in one transaction, guarded on the old note md5 `a8863fd0...` before and the
  new md5 after. Read back after the write: note md5 `b283ecf9...`, 49 files, 66,131,833 bytes.
- Undo: `UNDO-14-mental-health-wa-v19-note.sql` (saved before the write) restores the old note text.

## 2026-12-21 00:3x UTC, mental health national v9 (file 15)

- v9: a bed count that the CMS POS record leaves empty reads "blank on the record" in report 01, never 0 (AR, FL, PR and TX
  slices and the roll-up; key US v0.12, builder 0.9.0, atlas PR 171).
- The backup thread read all 53 v9 folders back in the bucket at about 00:29 UTC: 1,428 files, 1,894,474,603 bytes, every file
  HEAD size + multipart-MD5 ETag against the project files copy, 0 mismatches; the roll-up's SHA256SUMS hashes to 7fce1a9f.
  The per-folder counts in `archive-readback/mh-national-v9-readback-2026-12-21.tsv` equal the local ones for all 53 folders.
- `dryrun-15-mental-health-national-v9.sql`: 53 values, 53 matched v8 rows, all 53 current, 0 already there, fingerprint
  `70303c1f390139eecaf98a6c243b7512`.
- `15-insert-mental-health-national-v9-rows.sql` ran in one transaction: a guard first (0 v9 rows, 53 current v8 rows), the
  53 v8 rows marked superseded, the 53 v9 rows inserted (joined on the v8 name and seal), and a guard after on the same
  fingerprint. Read back after: 53 v9 current, fingerprint `70303c1f...`, 1,428 files / 1,894,474,603 bytes, 53 v8
  superseded. Mental health lane totals: 54 current (WA v19 + 53 national v9), 442 superseded. No row deleted.
- Undo: `UNDO-15-mental-health-national-v9-rows.sql` (saved before the write) removes the 53 v9 rows and sets the 53 v8
  rows back to current.

- 16 (cross-section editions, 2026-12-21 ~02:04 UTC): 10 rows, lane other, jurisdiction US, status current; fingerprint a04c580ee0ac2ca98ca0ce73137221f1; files 16-insert-cross-section-editions-v1-rows.sql, dryrun-16-cross-section-editions-v1.sql, UNDO-16-cross-section-editions-v1-rows.sql (undo marks them withdrawn, never deletes), intended-rows-16-cross-sections.json, make_registry_sql_16_cross_sections.py. Next free number: 17.

## 2026-12-21 02:1x UTC, pharmacy, every state (file 17)

- These are the first pharmacy rows in the table: 56 in all. 54 are current: the 52 `<st>-pharmacy-lane-2026-12-v1`, `wa-pharmacy-lane-2026-12-v3` (supersedes v2) and the roll-up `us-pharmacy-lane-2026-12-v1` (pins the 53 member seals). 2 are superseded: `wa-pharmacy-lane-2026-12-v1` and `-v2`, recorded so that v3's lineage resolves (v3 → v2 → v1).
- The seals were recomputed from each folder's `bundle/SHA256SUMS`. For the 54 current rows, the file counts and bytes are the bucket's. My storage.objects recheck at about 02:10 UTC found 54 folders, 1,328 files and 3,763,194,767 bytes, with fingerprint `f90ca6c0852829b2d6e10ece4dc279de`. That equals the placed folders, check 9 README notes included, and agrees with the backup thread's 01:52 UTC read-back. WA v1 and v2 use their main-prefix copies in the bucket (23 files each).
- `dryrun-17-pharmacy-every-state.sql` (begin..rollback) returned 56 rows, 54 current, with md5 `14911ab76d721f5d66e0117f31bb293e`, as intended. It rolled back to 0 pharmacy rows.
- `17-pharmacy-every-state-rows.sql` ran in one transaction, with a guard before (0 pharmacy rows) and a guard after (56 rows, 54 current, the same md5, which also covers the md5 of each row's key, builder, read-back and notes text). Read back after the write: 56 rows, 54 current, 1,328 files / 3,763,194,767 bytes current, md5 `14911ab7…`. Other lanes were untouched: housing 107, mental health 496, other 10.
- Undo: `UNDO-17-pharmacy-every-state-rows.sql` was saved before the write. It marks the 56 rows withdrawn and never deletes them. Generator: `make_registry_sql_17_pharmacy.py`. Intended rows: `intended-rows-17-pharmacy.json`. Rows before: `pharmacy-rows-before-17.json` (none).
- Next free number: 18.

## 2026-12-21 05:58 UTC, cross-section editions version 2 (file 18)

- 12 new rows, lane other, jurisdiction US, version v2, status current: `us-cross-section-<spine>-2026-12-v2` for directory, exclusions, management-agent, money, money-influence, ownership, prescriber, provider-number, real-estate, regulator-deadlines, residential-support and shared-address. Ten name the v1 edition and seal they supersede; regulator-deadlines and money-influence are first editions.
- The ten v1 rows from file 16 are now status superseded, with a note naming the v2 edition. Nothing was deleted.
- File counts and bytes are the bucket's: the copy-out thread read back 12 folders, 192 files, 90,411,854 bytes at 05:54 UTC (`archive-readback/cross-sections-v2-readback-2026-12-21.tsv`), equal to the placed folders.
- `dryrun-18-cross-section-editions-v2.sql` ran the same statements and reported through an exception, which rolled everything back: current 12, superseded 10, 22 rows, 192 files, 90,411,854 bytes, fingerprint `27582d6122b752cc907c517cbb4e8264`, equal to the fingerprint computed from the intended rows. A check after it showed the ten v1 rows still current and no v2 row.
- `18-cross-section-editions-v2-rows.sql` ran in one transaction with a guard before (no v2 row, ten v1 rows current with their seals) and a guard after (the same fingerprint). Read back after the write: other 12 current and 10 superseded, 192 files / 90,411,854 bytes current, the same fingerprint. Other lanes untouched: housing 53 current / 54 superseded, mental health 54 / 442, pharmacy 54 / 2.
- Undo: `UNDO-18-cross-section-editions-v2-rows.sql`, saved before the write. It marks the 12 v2 rows withdrawn and the ten v1 rows current again, and deletes nothing. Generator: `make_registry_sql_18_cross_sections_v2.py`. Intended rows: `intended-rows-18-cross-sections-v2.json`.
- Next free number: 19.

## 2026-12-21 06:2x UTC, housing exclusions and federal court layer (file 19)

- 53 new rows, lane housing, status current: `wa-housing-2026-12-v4`, the 51 `<st>-housing-federal-2026-12-v3` and `us-housing-federal-2026-12-v3` (pins the 52 member seals). Each names the edition it supersedes by name and seal. The 53 earlier editions (51 slices v2, `wa-housing-2026-12-v3`, `us-housing-federal-2026-12-v2`) are now status superseded. Nothing was deleted.
- File counts and bytes are the bucket's: the backup thread read back 53 folders, 409 files, 347,072,738 bytes between 06:11 and 06:17 UTC (size and S3 ETag on a signed HEAD, then all 409 downloaded and compared by sha256 with `housing-lane/national-2026-12-v3/placement-record.json`). The housing lane's own storage.objects recheck at 06:17 UTC found the same 409 names and sizes (md5 `b68120b35149980c102765e0d14b26f3`).
- Rows before: 107 housing rows, 53 current, fingerprint `073df2cfdc5375099f5063353066b127` (`housing-rows-before-19.json`), checked live.
- `dryrun-19-housing-exclusions-courts.sql` (begin..rollback) returned 160 rows with fingerprint `8675d1a412a8a38088c056b54b7ad22f`, as intended, and left the table at 107 rows with the old fingerprint.
- `19-housing-exclusions-courts-rows.sql` ran in one transaction with a guard after (160 rows, 53 current, the same fingerprint). Read back after the write: 160 housing rows, 53 current, 107 superseded, the same fingerprint; current rows 409 files / 347,072,738 bytes; the answer-key, builder, notes and read-back text match the file by md5. Other lanes untouched: 574 rows, 120 current, the same fingerprint before and after.
- Undo: `UNDO-19-housing-exclusions-courts-rows.sql`, saved before the write. It marks the 53 new rows withdrawn and the 53 earlier rows current again, and deletes nothing. Generator: `make_registry_sql_19_housing.py`. Intended rows: `intended-rows-19-housing.json`.
- Next free number: 20.

## 2026-12-21 06:38 UTC, tribal health and ICWA, Washington (file 20)

- Three rows in one write, lane `other` (the table's lane check has no tribal value): `wa-tribal-health-icwa-2026-12-v1` superseded (defective public edition,
  never listed or shared), `-v2` superseded (not wrong; it named the IHS facility list as missing), `-v3` current (seal a85bdcd8f50e..., supersedes v2).
  The chain is entered whole because `supersedes_bundle` must point at a row that exists.
- Before the write: the copy-out thread's read-back of v3 (06:27 to 06:32 UTC: 27 of 27 files on size and S3 ETag, download-back sha256 27 of 27, SHA256SUMS 16 of 16,
  seal recomputed, diff -r identical), check 9 on v3 by the exports thread (0 found, 12 of 12), and my own read-only storage.objects recheck
  (v1 28 files 1,133,714 bytes; v2 28 files 1,135,883; v3 27 files 1,351,350; each equal to project files).
- `dryrun-20-tribal-health-icwa-wa.sql` (the same text ending in rollback) ran without raising: the guard (734 rows, fingerprint ad981365d994e83a9133efe2070f2ea1,
  no tribal row), the insert, and the after-check (new-row fingerprint 593072094ff3f9f285c2b08aa3bc9981, 737 rows, 13 other/current). After it: still 734 rows, 0 tribal.
- `20-tribal-health-icwa-wa-rows.sql` then ran with the same guard and after-check inside its transaction. Checked after: 737 rows; the three rows carry the intended
  fingerprint and the intended text (md5 d10421ec88a159c595aae8b13b21d0d5); every other row's fingerprint is unchanged (ad981365d994e83a9133efe2070f2ea1);
  other = 13 current, 12 superseded.
- Undo: `UNDO-20-tribal-health-icwa-wa-rows.sql` (saved before the write) marks the three rows withdrawn; no row is deleted. Intended rows:
  `intended-rows-20-tribal-health-icwa-wa.json`. Generator: `make_registry_sql_20_tribal.py`.

## 2026-12-21 10:35 UTC, housing: King County land and owners (file 21)

Two rows, by the housing lane: `wa-housing-2026-12-v5` (seal `547bc3f2...`, 31 files, 215,621,205 bytes) and `us-housing-federal-2026-12-v4` (seal `162c7bfb...`, 24 files, 265,316 bytes), both current. `wa-housing-2026-12-v4` and `us-housing-federal-2026-12-v3` are marked superseded. The 51 state slices are unchanged (still v3) and got no row.

- Before: 160 housing rows, 53 current, fingerprint `8675d1a412a8a38088c056b54b7ad22f` (the live file raises if the table has moved from that).
- `dryrun-21-housing-king-county.sql` (begin..rollback) ran without raising and returned 162 rows, 53 current, fingerprint `635bd3ccd0ee2ec2d8c70825dd336e3d`; the table read 160 rows with the old fingerprint afterward.
- `21-housing-king-county-rows.sql` ran in one transaction. Its guard checks inside the transaction that the 158 housing rows it does not name are unchanged, that every other lane's rows are unchanged, that the 4 rows it names read as intended, and that the fingerprint of all housing rows equals the dry run's. Read back after the write: 162 housing rows, 53 current, the same fingerprint; other lanes 577 rows, 121 current, as before.
- The bucket was read first: the archive thread's note of 10:29 UTC (55 of 55 files downloaded back, sha256 equal, seals equal) and the housing lane's own read of storage.objects (31 and 24 objects, the same bytes).
- Undo: `UNDO-21-housing-king-county-rows.sql`, saved and read back before the write. It marks the 2 new rows withdrawn and the 2 earlier rows current again, and deletes nothing. Generator: `make_registry_sql_21_housing_king_county.py`. Intended rows: `intended-rows-21-housing-king-county.json`.
- Number 20 was taken by the tribal health lane, so this file is 21. File names carry the lane word.

## 2026-12-21 10:58 UTC, cross-section editions version 3 (file 23)

- 12 new rows, lane other, jurisdiction US, version v3, status current: `us-cross-section-<spine>-2026-12-v3` for directory, exclusions, management-agent, money, money-influence, ownership, prescriber, provider-number, real-estate, regulator-deadlines, residential-support and shared-address. Each names the v2 edition and seal it supersedes. Version 3 adds the name index (every public row that names a party, with the role and title in the source's own words); no row's visibility changed.
- The twelve v2 rows from file 18 are now status superseded, with a note naming the v3 edition. Nothing was deleted.
- File counts and bytes are the bucket's: the copy-out thread read back 12 folders, 244 files, 269,195,517 bytes at 10:49 UTC (`archive-readback/cross-sections-v3-readback-2026-12-21.tsv`; every file downloaded back, sha256 equal, 12 of 12 seals equal), equal to the placed folders.
- `dryrun-23-cross-section-editions-v3.sql` ran the same statements at 10:44 UTC and reported through an exception, which rolled everything back: current 12, superseded 22, 34 rows, 244 files, 269,195,517 bytes, fingerprint `617ac5bd62c73fad767629ca9b04ea07`, equal to the fingerprint computed from the 22 rows as read live plus the intended rows. A read after it showed the twelve v2 rows still current and no v3 row.
- `23-cross-section-editions-v3-rows.sql` ran in one transaction at 10:58 UTC with a guard before (no v3 row, twelve v2 rows current with their seals) and a guard after (the same fingerprint). Read back at 10:58 UTC: cross-sections 12 current and 22 superseded, 244 files / 269,195,517 bytes current, the same fingerprint; the lane, version, answer-key, builder, storage, read-back and notes text of the twelve rows match the file by md5 (`702cb318dd4ec591a957c5171a601b24`); the twelve v2 rows carry the superseded note. The statements name only `us-cross-section-` rows. Whole table after: 805 rows, 174 current.
- Undo: `UNDO-23-cross-section-editions-v3-rows.sql`, saved before the write. It marks the 12 v3 rows withdrawn and the twelve v2 rows current again, and deletes nothing. Generator: `make_registry_sql_23_cross_sections_v3.py`. Intended rows: `intended-rows-23-cross-sections-v3.json`.
- Numbers 21, 22 and 24 were taken by other lanes while this file was prepared; see their sections. Next free number: 25 (as the file 24 section says).

## 2026-12-21 10:4x UTC, mental health national v10 (file 24)

- v10: the 335 OIG exclusion records in the slices carry the four name fields OIG's file prints (LASTNAME, FIRSTNAME, MIDNAME,
  BUSNAME); UPIN, birth date and address stay out, and the NPI is still the only join (key US v0.13, builder 0.10.0, atlas
  PR 186). Alexander's names rule: name every system actor a government source names.
- The backup thread read all 53 v10 folders back in the bucket at 10:40 to 10:41 UTC: 1,428 files, 1,894,748,965 bytes, every
  file by size and S3 ETag against the project files copy, 1,428 of 1,428; every `bundle/SHA256SUMS` downloaded from the bucket,
  53 of 53 equal; the roll-up's hashes to 9755e61e. The per-folder counts and seals in
  `archive-readback/mh-national-v10-readback-2026-12-21.tsv` equal the local ones for all 53 folders.
- Rows before, read live: 53 v9 rows current, fingerprint over name and seal `d7d40eea62a59c44302e97fd92b99545`, equal to the
  seals of the v9 folders' `bundle/SHA256SUMS`.
- `dryrun-24-mental-health-national-v10.sql`: 53 values, 53 matched v9 rows, all 53 current, 0 already there, fingerprint
  `17fbec0c12ed638966169148986e4a3c`.
- `24-insert-mental-health-national-v10-rows.sql` ran in one transaction: a guard first (0 v10 rows, 53 current v9 rows), the
  53 v9 rows marked superseded, the 53 v10 rows inserted (joined on the v9 name and seal), and a guard after on the same
  fingerprint. Read back after: 53 v10 current, the same fingerprint, 1,894,748,965 bytes, 53 v9 superseded, 0 v9 current.
  Mental health lane totals: 54 current (WA v19 + 53 national v10), 495 superseded. No row deleted.
- The file is the generator's `--compact` form: each row gives its two-letter prefix once and both names are rebuilt from it,
  so the whole write goes in one call. Same rows, guards and fingerprint as the long form.
- Undo: `UNDO-24-mental-health-national-v10-rows.sql` (saved before the write) removes the 53 v10 rows and sets the 53 v9
  rows back to current.
- Config: `make_cfg_mental_health_names.py national`. Next free number: 25.

## 2026-12-21 11:1x UTC, mental health WA v20 (file 25)

- v20: the 9 OIG exclusion records carry the four name fields OIG's file prints; UPIN, birth date and address stay out; the
  NPI is still the only join; an empty bed count prints "blank on the record" (none in Washington today). Key v0.25, builder
  0.20.0, atlas PR 186. The 9 record ids equal the Washington slice's in national v10.
- The backup thread read the v20 folder back in the bucket at 11:14 UTC: 50 files, 66,260,505 bytes, 50 of 50 by size and S3
  ETag, all 50 downloaded back with sha256 equal to project files, seal from the bucket copy 77987416.
- `dryrun-25-mental-health-wa-v20.sql`: 1 value, 1 matched v19 row, current, 0 already there, fingerprint
  `0b363c8a7749ef33c814f6e28e812bd4`.
- `25-insert-mental-health-wa-v20-rows.sql` ran in one transaction with the guard before and after. Read back after: v20
  current (50 files, 66,260,505 bytes, seal 77987416..., supersedes f88d8648...), v19 superseded with its row otherwise
  unchanged. Mental health lane totals: 54 current (WA v20 + 53 national v10), 496 superseded. No row deleted.
- Undo: `UNDO-25-mental-health-wa-v20-rows.sql` (saved before the write) removes the v20 row and sets v19 back to current.
- Config: `make_cfg_mental_health_names.py wa`. Next free number: 26.

## 2026-12-21 13:28 UTC, cross-section editions version 4 (file 26)

- 12 new rows, lane other, jurisdiction US, version v4, status current: `us-cross-section-<spine>-2026-12-v4` for directory, exclusions, management-agent, money, money-influence, ownership, prescriber, provider-number, real-estate, regulator-deadlines, residential-support and shared-address. Each names the v3 edition and seal it supersedes. Version 4 is cut from the slices the Explorer reads (elder care roll-up v7 with WA v28, mental health v10 with WA v20) and housing v3 with WA v5: 992 ownership rows and 344 exclusion rows were re-issued by their slices with a name filled in, 56 admin shared-address rows are new, every other row is identical, and no row's visibility changed.
- The twelve v3 rows from file 23 are now status superseded, with a note naming the v4 edition. Nothing was deleted.
- File counts and bytes are the bucket's: the copy-out thread read back 12 folders, 244 files, 269,894,553 bytes at 13:24 UTC (`archive-readback/cross-sections-v4-readback-2026-12-21.tsv`; every file downloaded back, sha256 equal, 12 of 12 seals equal), equal to the placed folders.
- `dryrun-26-cross-section-editions-v4.sql` ran the same statements at 13:26 UTC and reported through an exception, which rolled everything back: current 12, superseded 34, 46 rows, 244 files, 269,894,553 bytes, fingerprint `0d3a803ce506ed228a76e8860d82029e`, equal to the fingerprint computed from the 34 rows as read live plus the seals, file counts and bytes of the twelve placed v4 folders themselves.
- `26-cross-section-editions-v4-rows.sql` ran in one transaction at 13:28 UTC with a guard before (no v4 row, twelve v3 rows current with their seals) and a guard after (the same fingerprint). Read back in a separate call at 13:28:21 UTC: cross-sections 12 current and 34 superseded, 244 files / 269,894,553 bytes current, the same fingerprint; the lane, answer-key, builder, storage, read-back and notes text of the twelve rows match the file by md5 (`43f1d4bf8371957f3ea03ed680aeff9c`); the twelve v3 rows carry the superseded note. The statements name only `us-cross-section-` rows. Whole table after: 818 rows, 174 current.
- Undo: `UNDO-26-cross-section-editions-v4-rows.sql`, saved before the write. It marks the 12 v4 rows withdrawn and the twelve v3 rows current again, and deletes nothing. Generator: `make_registry_sql_26_cross_sections_v4.py`. Intended rows: `intended-rows-26-cross-sections-v4.json`.
- Next free number when this was written: 27. List the folder before naming a file.

## File 36: housing, the 51 fourth-version state slices (2026-12-22, live by 18:08 UTC)

51 new rows, `<st>-housing-federal-2026-12-v4` for every state, DC and Puerto Rico except Washington, current. The 51 v3 slices are superseded. 357 files, 245,672,853 bytes.

- Before: 162 housing rows, 53 current, fingerprint `635bd3ccd0ee2ec2d8c70825dd336e3d`. After: 213 rows, 53 current, `9fbbbfda0bfff5e9e167eb9e332ee71c`, equal to the dry run and read back in a separate call. The other lanes' rows did not change.
- The bucket was read first: `archive-readback/housing-v4-51-states-readback-2026-12-22.tsv` (357 of 357 files equal by sha256), and names and sizes rechecked in storage.objects.
- Not in this file: `wa-housing-2026-12-v7` and `us-housing-federal-2026-12-v5`. They waited on a question about names in Washington, and file 37 adds them.
- Undo: `UNDO-36-housing-names-states-rows.sql`, saved before the write. It marks the 51 rows withdrawn and the v3 rows current again, and deletes nothing.
- Made by `make_registry_sql_housing_names.py --only states` (intended rows, undo) and `make_registry_sql_36_housing_states.py` (dry run and live file).

## File 37: housing, Washington v7 and the national roll-up v5 (2026-12-22, live and read back 18:14 UTC)

Three new rows: `wa-housing-2026-12-v7` (32 files, 293,446,205 bytes) and `us-housing-federal-2026-12-v5` (24 files, 371,715 bytes), current, and `wa-housing-2026-12-v6` (31 files, 293,008,049 bytes), superseded: it was stored on 2026-12-21 but never registered. `wa-housing-2026-12-v5` and `us-housing-federal-2026-12-v4` are now superseded.

- Before: 213 housing rows, 53 current, fingerprint `9fbbbfda0bfff5e9e167eb9e332ee71c` (after file 36). After: 216 rows, 53 current, `9b0df5f8a2331121f44df6864977422b`, equal to the dry run and read back in a separate call. The live file raises if any other row changes.
- The bucket was read first: the archive thread's read-back at 18:12 UTC, and this lane's own check of every name and size in storage.objects.
- The names question is settled. Alexander, 2026-12-22: "I want to make sure that names are named if the document names it." Washington v7 was released exactly as built.
- Undo: `UNDO-37-housing-names-washington-rows.sql`, saved before the write. It deletes nothing.
- Made by `make_registry_sql_housing_names.py --only washington`.

## File 40: housing, city code records in seven states and roll-up v6 (2026-12-23)

Adds `ca`, `il`, `ma`, `ny`, `oh`, `pa` and `tx-housing-federal-2026-12-v5` and `us-housing-federal-2026-12-v6` as current; the seven v4 slices and roll-up v5 are now superseded.

- Before: 216 housing rows, 53 current, fingerprint `9b0df5f8a2331121f44df6864977422b`. After: 224 rows, 53 current, `e32311013aa1bbae79ac1991dade3ce3`, equal to the dry run and read back in a separate call. The live file raises if any other row of the table changes.
- The bucket was read first: the archive thread's read-back at 05:23 UTC (94 files, all sha256 equal), and this lane's own check of every name and size in storage.objects.
- Undo: `UNDO-40-housing-city-code-rows.sql`, saved before the write. It removes the eight new rows and marks the eight earlier ones current; the sealed files stay in the bucket.
- Made by `make_registry_sql_40_housing_city_code.py`.

## File 44: housing, HUD's last three inspections in every state and roll-up v8 (2026-12-23)

Adds 53 current rows: `wa-housing-2026-12-v8`, 51 `<st>-housing-federal-2026-12` editions (v5, v6 or v7) and `us-housing-federal-2026-12-v8`. The 53 editions they replace are now superseded.

- Before: 231 housing rows, 53 current, fingerprint `fc4402fd0d4dd8d69d1e42c697f766b1`. After: 284 rows, 53 current, `a9a68b896acb5ec86d853b14ce1cb0ba`, equal to the dry run and read back in a separate call at 07:56 UTC. The live file raises if any other row of the table changes.
- The bucket was read first: the archive thread's read-back at 07:53 UTC (476 files, all sha256 equal), and this lane's own check of every name and size in storage.objects.
- Undo: `UNDO-44-housing-inspections-rows.sql`, saved before the write. It removes the 53 new rows and marks the 53 earlier ones current; the sealed files stay in the bucket.
- Made by `make_registry_sql_44_housing_inspections.py`.
