-- Undo 20261228_replaced_records_nursing_homes.sql: removes the marks it added.
-- No stored record is involved; both copies of each home are counted again.

begin;

delete from atlas.signal_event_replaced
where stream_id in ('cms_nh_provider_info', 'cms_nh_provider_info_national');

commit;
