# Atlas company stack and linked pairs (first slice, 2026-12-10)

Design: "Atlas cross-domain signal recognition" proposal, section "The company stack".
Ruling (Alexander, 2026-12-09): "same entity" means the whole company stack.

## What it does
- `src/stack/companyStack.js` (engine `atlas.company_stack` 1.0.0): links between typed IDs only.
  `declared` links (a filing states the relationship) join a stack. `shared_detail` links
  (same normalized address) are facts, never identity, and are not walked unless asked.
- `src/stack/cmsOwnershipSource.js`: CMS SNF Enrollments + All Owners -> facility -> enrollment ->
  organization -> disclosed parties (CMS role code and text verbatim) and CMS affiliation (chain).
  The role grouping (ownership / control / creditor / additional disclosable party / other) is Atlas's,
  labelled on every link. The default "who controls this" walk uses ownership and control only.
- `src/stack/gleifSource.js`: GLEIF Level 2 parent records -> declared LEI links; reporting
  exceptions (e.g. NO_KNOWN_PERSON) kept as facts.
- `src/stack/linkedPairs.js` (rule `atlas.linked_pair.cms_complaint_then_penalty` 1.0.0): proof rung 3.
  A penalty paired with the latest complaint-deficiency survey at the same CCN on or before the
  penalty date within 365 days (an Atlas window, labelled). Wording "following"; each pair says it
  does not establish which survey the penalty answers. Dates must be real YYYY-MM-DD and not after
  as_of, otherwise held with a reason.
- `scripts/build-company-stack.mjs`: dry run over downloaded files; writes a JSON evidence report.
  Never touches a database.
- `src/schema/20261210_company_stack_and_linked_pairs.sql`: storage, NOT APPLIED. Immutable rows,
  retirement table instead of deletes, RLS, service_role only. Rollback refuses to drop stored results.

## Limits stated
- CMS publishes no LEI, and GLEIF holds few US nursing-home parents: CMS and GLEIF nodes do not join.
  A shared name is not identity.
- Washington's corporate bulk extract page (apps.sos.wa.gov/corps/AllData.aspx) returned 404 on
  2026-12-10, so state registry links are not in this slice.
- Individuals are counted, not ranked, in reports.
- Names shown are display only; they never decide identity.
