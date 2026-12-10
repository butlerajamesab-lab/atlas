-- Undo 20261210_company_stack_and_linked_pairs.sql.
-- Refuses to run if any of the tables holds rows: stored links and
-- pairs are results, and legitimate results are never deleted. Export
-- them first and record why before removing anything.
begin;
set local lock_timeout = '5s';

do $$
declare
  t text;
  n bigint;
begin
  foreach t in array array['company_stack_link_retirement', 'linked_pair_hold', 'linked_pair', 'company_stack_link', 'company_stack_run'] loop
    if to_regclass('atlas.' || t) is not null then
      execute format('select count(*) from atlas.%I', t) into n;
      if n > 0 then
        raise exception 'company_stack_rollback_refused: atlas.% holds % rows', t, n;
      end if;
    end if;
  end loop;
end;
$$;

drop table if exists atlas.company_stack_link_retirement;
drop table if exists atlas.linked_pair_hold;
drop table if exists atlas.linked_pair;
drop table if exists atlas.company_stack_link;
drop table if exists atlas.company_stack_run;
drop function if exists atlas.prevent_company_stack_mutation();

commit;
