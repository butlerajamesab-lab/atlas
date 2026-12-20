# Export format: builders, checkers, graders and answer keys

A copy of the export lane's tools and keys from project files (export-format/), so they live somewhere besides project storage.

- `tools/`: bundle builders (elder care, mental health, housing, CDA), `check_bundle.py` (12 end checks), graders, readable renderers, `slice_parts.py` (Prism explorer pieces). Files with a hash or version in the name are the earlier copies that sealed bundles name in their manifests.
- `keys/`: answer keys, each written before the build it grades.
- `national/`: national elder-care key, grader, roll-up builder and derive scripts (derived data not copied).
- `SEAL_REGISTRY.*`: every sealed bundle folder and its seal, as of this copy.

The sealed bundles themselves are not here. Each bundle lists its sources by URL and sha256 in data/documents.json; the builder reproduces the same seal byte for byte from those sources.
