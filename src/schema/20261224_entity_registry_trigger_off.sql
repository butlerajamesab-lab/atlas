-- 20261224_entity_registry_trigger_off.sql
-- Makes atlas.entity_registry, the organization list, writable again.
--
-- Why: after every write, trg_bridge_entity runs
-- atlas.bridge_sync_entity_to_lighthouse(). Since early June 2026 that function
-- finds the public view civic_map_signals before the table of the same name,
-- asks it for a column it doesn't have, and stops. The write is undone with it.
--
-- The trigger is turned off, not repaired, and it isn't coming back: its job is
-- to give each organization a risk score and a risk tier, and Atlas doesn't
-- score organizations. It also copied each entry into the staging list
-- atlas.lighthouse_entities, so new entries no longer appear there.
--
-- Applied by hand on December 24, 2026, at 14:41:52 UTC. This file is the record
-- of it, and running it again changes nothing.
--
-- No row, function or view changes. The code it ran is kept in
-- record/2026-06-search-order-change.sql.
-- Undo: rollback/20261224_entity_registry_trigger_off_rollback.sql

begin;
set local lock_timeout = '5s';
alter table atlas.entity_registry disable trigger trg_bridge_entity;
commit;
