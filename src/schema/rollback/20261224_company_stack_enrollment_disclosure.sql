-- Undo 20261224_company_stack_enrollment_disclosure.sql.
-- Refuses to run if the table holds rows: stored records are results, and
-- legitimate results are never deleted. Remove a run's records with that
-- run's rollback.sql first (on Alexander's word), then this.
begin;
set local lock_timeout = '5s';

do $$
declare
  n bigint;
begin
  if to_regclass('atlas.company_stack_enrollment_disclosure') is not null then
    select count(*) into n from atlas.company_stack_enrollment_disclosure;
    if n > 0 then
      raise exception 'company_stack_rollback_refused: atlas.company_stack_enrollment_disclosure holds % rows', n;
    end if;
  end if;
end;
$$;

drop table if exists atlas.company_stack_enrollment_disclosure;

commit;
