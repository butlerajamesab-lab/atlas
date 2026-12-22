# Correction note, 2026-12-22: HUD participant ID "0" counted as a real ID

Edition: `us-cross-section-management-agent-2026-12-v4` (sealed; this note sits beside it and is not part of the seal 46d0d4316334).

What was wrong: HUD's multifamily file writes participant ID `0` where a property lists no management agent. The slices this edition was cut from kept that `0` as an ID, and this edition counted it as one management agent found in 35 jurisdictions on 72 properties (lane housing). It is not an entity. Found by the housing and Prism lanes on 2026-12-22 (wa-housing-2026-12-v6: 3 properties for agent 0); confirmed here on this edition's own files (`data/cross_state.json`, `data/name_index.jsonl.gz`).

Counts, before and after the correction (nothing else in the edition changes):

| Count | As printed | Corrected |
|---|---|---|
| IDs in two or more states | 539 | 538 |
| Name index rows | 23,573 | 23,501 |
| Properties shown under ID 0 | 72 | 0 (stated apart: "HUD's file lists no management agent") |

The Prism explorer rule (explorer-housing-slice key v0.2, H05 and H12): ID 0 is never a row, never counted as an ID, never joined.

Status: the printed pages above are not changed in place (the edition is sealed). The next version of this edition corrects it and reads the corrected housing slices when they land. Until then, read the table above as the correction. The Washington owner join (`wa-owner-join-2026-12-v1`) and the national owner join in progress never treat `0` as an ID (key traps OJT-05 and UJT-04, graded).

Added 2026-12-22 (found by the copy-out thread, checked on the edition's own name index): the ID 0 rows are all in the name index's Section C, with a blank name. The README line "Section C 1 official IDs whose rows list no name" is therefore one too high; read it as Section C 0 official IDs whose rows list no name. Section A is not affected.
