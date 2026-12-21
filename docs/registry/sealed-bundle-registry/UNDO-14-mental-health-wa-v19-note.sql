begin;
update atlas.sealed_bundle_registry set read_back_note = $n$Backup thread read-back: wa-mental-health-facilities-cms-2026q3-v19 in bucket luminari-project-archive, 49 files, 66,131,833 bytes, every file matching on size and checksum; downloaded copy passed sha256sum -c, SHA256SUMS hashed to the seal, and diff -r against the project files copy was identical.$n$
where bundle_name = 'wa-mental-health-facilities-cms-2026q3-v19' and md5(read_back_note) = 'b283ecf9f439ef692b5698c68557acdb';
select bundle_name, md5(read_back_note) as note_md5, total_bytes, file_count from atlas.sealed_bundle_registry where bundle_name = 'wa-mental-health-facilities-cms-2026q3-v19';
commit;
