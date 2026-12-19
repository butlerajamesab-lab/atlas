-- Undo: restore the default of 0. NOT NULL is restored only if no row is empty.
begin;
alter table public.prime_patterns alter column confidence set default 0;
do $$ begin
  if not exists (select 1 from public.prime_patterns where confidence is null) then
    alter table public.prime_patterns alter column confidence set not null;
  end if;
end $$;
comment on column public.prime_patterns.confidence is null;
commit;
