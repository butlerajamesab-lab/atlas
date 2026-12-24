-- Undo 20261224_entity_registry_trigger_off.sql: turns the trigger back on, as
-- it was. Writes to atlas.entity_registry will fail again until the function it
-- runs is repaired. No row changes.

begin;
set local lock_timeout = '5s';
alter table atlas.entity_registry enable trigger trg_bridge_entity;
commit;
