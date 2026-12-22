begin;
update atlas.sealed_bundle_registry set status='withdrawn' where lane='housing' and bundle_name in ('wa-housing-2026-12-v7','wa-housing-2026-12-v6','us-housing-federal-2026-12-v5');
update atlas.sealed_bundle_registry o set status='current' from (values ('wa-housing-2026-12-v5','547bc3f23415733fd81af7de901c1d1654bb038e0cf054f3b00e442c8e6ba8d0'),('us-housing-federal-2026-12-v4','162c7bfb62ce627c7ce55a0f5ed4e216fa3125835d4dc6d9070eef6d06b45c05')) as x(n,s) where o.bundle_name=x.n and o.seal_sha256=x.s and o.status='superseded' and o.lane='housing';
commit;
