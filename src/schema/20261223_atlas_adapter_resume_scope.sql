-- CourtListener reads several court scopes per window (Alexander's card,
-- 2026-12-23 09:49 UTC). The scope to read next is saved with the position.
-- Undo: alter table public.atlas_adapter_resume_position drop column if exists scope;
alter table public.atlas_adapter_resume_position add column if not exists scope text;
comment on column public.atlas_adapter_resume_position.scope is
  'Court scope the next run reads (court_listener: federal_appellate, wash, washctapp, wawd, waed). Null = first scope.';
