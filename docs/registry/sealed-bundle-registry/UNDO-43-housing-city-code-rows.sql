begin;
do $$ begin
  if (select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||coalesce(supersedes_seal,'')||'|'||coalesce(file_count,0)||'|'||coalesce(total_bytes,0)||'|'||status, ',' order by bundle_name)) from atlas.sealed_bundle_registry where lane='housing') <> 'fc4402fd0d4dd8d69d1e42c697f766b1' or (select count(*) from atlas.sealed_bundle_registry where lane='housing') <> 231
  then raise exception 'the housing rows are not the rows read before this file was written'; end if;
end $$;
delete from atlas.sealed_bundle_registry where bundle_name in ('in-housing-federal-2026-12-v5','ky-housing-federal-2026-12-v5','mi-housing-federal-2026-12-v5','mo-housing-federal-2026-12-v5','oh-housing-federal-2026-12-v6','pa-housing-federal-2026-12-v6','us-housing-federal-2026-12-v7') and lane='housing';
update atlas.sealed_bundle_registry set status='current' where bundle_name in ('in-housing-federal-2026-12-v4','ky-housing-federal-2026-12-v4','mi-housing-federal-2026-12-v4','mo-housing-federal-2026-12-v4','oh-housing-federal-2026-12-v5','pa-housing-federal-2026-12-v5','us-housing-federal-2026-12-v6') and lane='housing' and status='superseded';
do $$ begin
  if (select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||coalesce(supersedes_seal,'')||'|'||coalesce(file_count,0)||'|'||coalesce(total_bytes,0)||'|'||status, ',' order by bundle_name)) from atlas.sealed_bundle_registry where lane='housing') <> 'e32311013aa1bbae79ac1991dade3ce3' or (select count(*) from atlas.sealed_bundle_registry where lane='housing') <> 224
  then raise exception 'the housing rows are not the rows read before this file was written'; end if;
end $$;
commit;
