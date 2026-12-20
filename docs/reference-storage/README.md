# Atlas reference tables: home on the platform

## What was decided

On 2026-12-20, Alexander said that project files are scratch. Output counts as done only once it has landed on his platform and been read back there (08:49 UTC). At 09:02 UTC he chose on a card where Atlas reads its reference tables from for good. His pick was **a new private bucket in Atlas**. The Lighthouse archive copy (`luminari-project-archive`, prefix `files/`) stays as a backup.

## Where the files are

- Supabase project: Atlas, `bjdjjgnkhxblnpdrjqtw`.
- Bucket: `atlas-reference`. It is private (`public = false`), with no size or type limit set on the bucket. It was created 2026-12-20 10:15:46 UTC.
- Object paths: each table's `project_file` path from `REFERENCE_TABLES` in `src/reference/referenceTables.js`, with no prefix.
- Contents: 31 files, 125,181,750 bytes in all.

## How they got there

The files went in once, through the edge function `atlas-reference-transfer`. Its source is copied here as `atlas-reference-transfer.index.ts`. Alexander approved it before it was deployed.

- It only issues signed upload and download links for this one bucket. It never receives file bytes.
- It cannot delete anything or overwrite an existing object.
- It answers only to a token whose sha256 is pinned in its source. The token itself is not stored anywhere in the repo.
- It refuses every request after 2026-12-23 00:00 UTC.

`atlas-reference-receipts-2026-12-20.jsonl` records every step:

- init (the bucket was created);
- 31 uploads, all HTTP 200, each with its bytes and pinned sha256;
- 31 read-backs from 10:16:26 to 10:16:39 UTC, each downloaded and hashed. 31 of 31 matched their pin and byte count.

The local copies were checked against the same pins before the upload.

## How Atlas reads them

- `loadReferenceTableFromStorage()` loads a table from the bucket and runs the same checks as the folder loader: the sha256 pin, the columns and duplicate keys. The engine version is still 1.1.0.
- `verifyReferenceTableInStorage()` streams a file and reports its bytes and sha256 against the pin. It returns no rows.
- `GET /reference-api/storage-receipts` sits behind the operator gate (`requireControl`). It reads every table back from the bucket and returns receipts only. It uses `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` unless the `REFERENCE_STORAGE_*` overrides are set.
- `node scripts/verify-reference-tables.mjs --storage` does the same read-back from the command line. It never prints the key.

## Undo

- Reverting the PR that added the reader removes the route and the storage loader. The folder loader keeps working unchanged.
- The bucket and its objects stay in place. Objects are deleted only on Alexander's word, and only corrupted items, with a record.
- The helper stops answering on its own on 2026-12-23. It can also be deleted earlier in the Supabase dashboard (Edge Functions).
