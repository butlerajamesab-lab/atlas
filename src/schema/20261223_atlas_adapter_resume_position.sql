begin;
create table if not exists public.atlas_adapter_resume_position (
  stream_id text primary key references public.streams(stream_id),
  window_since date not null,
  window_started_at timestamptz not null,
  next_url text check (next_url is null or next_url like 'https://www.courtlistener.com/api/rest/v4/%'),
  hour_started_at timestamptz not null,
  requests_this_hour integer not null default 0 check (requests_this_hour >= 0),
  pages_read integer not null default 0 check (pages_read >= 0),
  records_read integer not null default 0 check (records_read >= 0),
  last_stopped_by text check (last_stopped_by in ('hourly_budget','hourly_cap','window_complete')),
  updated_at timestamptz not null default now()
);
alter table public.atlas_adapter_resume_position enable row level security;
comment on table public.atlas_adapter_resume_position is 'Where a rate-limited adapter stopped, so the next run continues. One row per stream. Added 2026-12-23 for court_listener (50 requests an hour).';
commit;
