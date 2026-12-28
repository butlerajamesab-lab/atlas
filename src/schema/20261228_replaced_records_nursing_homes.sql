-- Marks the older stored copy of a nursing home that Atlas has read again since,
-- so every count sees each home once per Medicare release.
--
-- Older copy: stored before the pull asked for phone, county and the
-- ownership-change mark (no field_list). Current copy: the same Medicare
-- number (CCN) in the same release, stored since with the current field list.
-- A row is marked only when that current copy is stored. October's rows have
-- none, so they stay counted as history.
--
-- Only adds rows to atlas.signal_event_replaced; no stored record changes.
-- Safe to run again: Washington's homes get their marks once their next run is
-- checked. If a home had two current copies, the
-- table's own key would refuse the whole statement and nothing would be marked.
-- Undo: rollback/20261228_replaced_records_nursing_homes_rollback.sql

begin;

with home as materialized (
  select stream_id, "offset", "timestamp", signal_type, module_hint, jurisdiction_id,
    payload->>'cms_certification_number_ccn' as ccn, payload->>'field_list' as field_list
  from public.signal_events
  where stream_id in ('cms_nh_provider_info', 'cms_nh_provider_info_national')
)
insert into atlas.signal_event_replaced (stream_id, "offset", replaced_by_offset, signal_type, module_hint, jurisdiction_id)
select older.stream_id, older."offset", newer."offset", older.signal_type, older.module_hint, older.jurisdiction_id
from home older
join home newer using (stream_id, ccn, "timestamp")
where older.field_list is null and newer.field_list = 'home-facts-2026-12-28'
  and not exists (
    select 1 from atlas.signal_event_replaced marked
    where marked.stream_id = older.stream_id and marked."offset" = older."offset");

commit;
