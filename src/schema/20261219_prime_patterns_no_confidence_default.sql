-- Stream-health and other prime_patterns rows no longer carry a confidence value
-- (Alexander's no-confidence-scores rule). The column stays for the 13 rows already
-- stored; new rows leave it empty instead of being filled with 0.
begin;
alter table public.prime_patterns alter column confidence drop default;
alter table public.prime_patterns alter column confidence drop not null;
comment on column public.prime_patterns.confidence is 'Legacy. New rows carry no confidence value (no-confidence-scores rule, 2026-12-19).';
commit;
