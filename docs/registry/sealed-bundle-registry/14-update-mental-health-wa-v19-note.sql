begin;
do $do$
declare n int;
begin
  select count(*) into n from atlas.sealed_bundle_registry where bundle_name = 'wa-mental-health-facilities-cms-2026q3-v19' and status = 'current' and md5(read_back_note) = 'a8863fd03923d3ef831519c8a56a5692';
  if n <> 1 then raise exception 'row 14 guard: expected 1 current row with the old note, found %', n; end if;
  update atlas.sealed_bundle_registry set read_back_note = read_back_note || $n$ Update read back 2026-12-20 21:00 UTC: after the readable PDFs were re-rendered (Codex P2 on atlas PR 166; seal f88d8648 unchanged), the new README.md and both readable PDFs (3 files, 3,774,402 bytes) were read back under updates/20261220T2100Z/files/export-format/bundles/wa-mental-health-facilities-cms-2026q3-v19/. The project files folder is now 49 files, 66,174,149 bytes. file_count and total_bytes on this row describe storage_prefix, which still holds the first read-back's copies.$n$
  where bundle_name = 'wa-mental-health-facilities-cms-2026q3-v19' and md5(read_back_note) = 'a8863fd03923d3ef831519c8a56a5692';
  select count(*) into n from atlas.sealed_bundle_registry where bundle_name = 'wa-mental-health-facilities-cms-2026q3-v19' and md5(read_back_note) = 'b283ecf9f439ef692b5698c68557acdb';
  if n <> 1 then raise exception 'row 14 guard: note after update is not the intended text'; end if;
end
$do$;
select bundle_name, md5(read_back_note) as note_md5, total_bytes, file_count from atlas.sealed_bundle_registry where bundle_name = 'wa-mental-health-facilities-cms-2026q3-v19';
commit;
