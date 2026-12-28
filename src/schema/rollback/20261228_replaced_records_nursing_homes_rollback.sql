-- Undo 20261228_replaced_records_nursing_homes.sql: removes the marks it added.
-- No stored record is involved; both copies of each home are counted again.
-- It removes EVERY mark for these two streams, including any added after that
-- file ran (Washington's 193, or a later release). None existed before it.
-- NOT RUN anywhere yet, not even on a test database (2026-12-28).

begin;

delete from atlas.signal_event_replaced
where stream_id in ('cms_nh_provider_info', 'cms_nh_provider_info_national');

commit;
