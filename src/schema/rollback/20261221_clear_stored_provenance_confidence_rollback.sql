-- Undo the provenance confidence clearing: put each kept value back on its
-- record. Run per stream and offset range like the clearing, or whole if
-- the database allows the time. Keeps the backup table (drop it by hand only
-- after the restore is checked).
begin;

update public.signal_events s
set provenance = s.provenance || jsonb_strip_nulls(jsonb_build_object('confidence', b.confidence, 'confidence_basis', b.confidence_basis))
from atlas.provenance_confidence_cleared_20261221 b
where b.stream_id = s.stream_id and b."offset" = s."offset"
  and not (s.provenance ? 'confidence' or s.provenance ? 'confidence_basis');

commit;
