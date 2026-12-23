begin;
do $$ begin
  if (select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||coalesce(supersedes_seal,'')||'|'||coalesce(file_count,0)||'|'||coalesce(total_bytes,0)||'|'||status, ',' order by bundle_name)) from atlas.sealed_bundle_registry where lane='housing') <> 'e32311013aa1bbae79ac1991dade3ce3' or (select count(*) from atlas.sealed_bundle_registry where lane='housing') <> 224
  then raise exception 'the housing rows are not the rows read before this file was written'; end if;
end $$;
delete from atlas.sealed_bundle_registry where bundle_name in ('ca-housing-federal-2026-12-v5','il-housing-federal-2026-12-v5','ma-housing-federal-2026-12-v5','ny-housing-federal-2026-12-v5','oh-housing-federal-2026-12-v5','pa-housing-federal-2026-12-v5','tx-housing-federal-2026-12-v5','us-housing-federal-2026-12-v6') and lane='housing';
update atlas.sealed_bundle_registry set status='current' where bundle_name in ('ca-housing-federal-2026-12-v4','il-housing-federal-2026-12-v4','ma-housing-federal-2026-12-v4','ny-housing-federal-2026-12-v4','oh-housing-federal-2026-12-v4','pa-housing-federal-2026-12-v4','tx-housing-federal-2026-12-v4','us-housing-federal-2026-12-v5') and lane='housing' and status='superseded';
do $$ begin
  if (select md5(string_agg(bundle_name||'|'||seal_sha256||'|'||coalesce(supersedes_seal,'')||'|'||coalesce(file_count,0)||'|'||coalesce(total_bytes,0)||'|'||status, ',' order by bundle_name)) from atlas.sealed_bundle_registry where lane='housing') <> '9b0df5f8a2331121f44df6864977422b' or (select count(*) from atlas.sealed_bundle_registry where lane='housing') <> 216
  then raise exception 'the housing rows are not the rows read before this file was written'; end if;
end $$;
commit;
