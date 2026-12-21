begin;
update atlas.sealed_bundle_registry set status='withdrawn' where lane='housing' and bundle_name in ('wa-housing-2026-12-v5','us-housing-federal-2026-12-v4');
update atlas.sealed_bundle_registry o set status='current' from (values ('wa-housing-2026-12-v4','298293e379823001baea1b848149652580e0b3be044fd8f6f73139bc29273387'),('us-housing-federal-2026-12-v3','936cbe43f7b4eb3f5854b87b07e94ae720c275558e942f69853fc140d6033a22')) as x(n,s) where o.bundle_name=x.n and o.seal_sha256=x.s and o.status='superseded' and o.lane='housing';
commit;
