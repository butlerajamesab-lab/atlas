// Declared lanes: what each Atlas stream is, and the only fields the
// foundation gate may read from it.
//
// A lane is one kind of real-world event (a nursing-home citation, a
// wage-and-hour case, a consumer complaint). Several streams can feed
// one lane (the Washington CMS stream and the national CMS stream both
// feed the CMS lanes); the gate removes the overlap by record key.
//
// For every admitted lane the registry names, from the source's own
// fields:
//   date_field   the event date as the source writes it, and what it means
//   place_field  where the event is, and what that place means
//   key_fields   the source's own identity for one event
//   joinable_ids official IDs other lanes can join on (none = name only)
//   place_not_declared (instead of place_field) the reason the source
//                has no official place for any row; its rows are
//                admitted for patterns over time only
//   release_field (CMS only) which monthly release a row came from; a
//                run must pick one release per lane, so every state is
//                counted from the same file
// It never reads Atlas's own timestamp or ingested_at columns: those
// can be ingest times (the November 1 audit found ProPublica rows
// stamped at ingest).
//
// A stream that cannot meet that bar is listed as not admitted, with
// the reason. Nothing is silently left out.

export const LANE_REGISTRY_VERSION = '1.10.0';

const cmsDeficiency = (laneId, label, streams) => ({
  lane_id: laneId,
  label,
  streams,
  date_field: 'survey_date',
  date_meaning: 'date of the CMS survey (inspection) that cited the deficiency',
  place_field: 'state',
  place_meaning: 'state where the facility is',
  key_fields: ['cms_certification_number_ccn', 'survey_date', 'deficiency_prefix', 'deficiency_tag_number'],
  joinable_ids: ['cms_certification_number_ccn'],
  release_field: 'processing_date',
  release_meaning: 'CMS monthly release the row came from; every state must be read from the same release, or one state gains citations the others lack',
  coverage_note: 'CMS keeps a rolling window of recent survey cycles per facility; older months are incomplete by design and are not a baseline',
});

export const LANES = Object.freeze([
  cmsDeficiency('cms_health_deficiency', 'CMS nursing-home health citations',
    ['cms_nh_health_deficiencies_national', 'cms_nh_health_deficiencies']),
  cmsDeficiency('cms_fire_safety_deficiency', 'CMS nursing-home fire-safety citations',
    ['cms_nh_fire_safety_deficiencies_national', 'cms_nh_fire_safety_deficiencies']),
  {
    lane_id: 'cms_penalty',
    label: 'CMS nursing-home penalties (fines and payment denials)',
    streams: ['cms_nh_penalties_national', 'cms_nh_penalties'],
    date_field: 'penalty_date',
    date_meaning: 'date CMS gives for the penalty',
    place_field: 'state',
    place_meaning: 'state where the facility is',
    // fine_id alone is not unique (12,420 values over 14,759 rows); with
    // CCN, type and date it is (checked 2026-12-10, national stream).
    key_fields: ['cms_certification_number_ccn', 'fine_id', 'penalty_type', 'penalty_date', 'payment_denial_start_date'],
    key_fields_may_be_blank: ['fine_id', 'payment_denial_start_date'],
    joinable_ids: ['cms_certification_number_ccn'],
    release_field: 'processing_date',
    release_meaning: 'CMS monthly release the row came from; every state must be read from the same release',
    coverage_note: 'CMS penalties file is a rolling three-year window',
  },
  {
    lane_id: 'cms_survey_event',
    label: 'CMS nursing-home survey events (Inspection Dates file, every survey including those with no citation)',
    streams: ['cms_nh_survey_dates_national'],
    date_field: 'survey_date',
    date_meaning: 'date of the CMS survey (inspection)',
    place_field: 'state',
    place_meaning: 'state of the facility, attached by CCN from the same release\'s Provider Information file (the Inspection Dates file carries no state; state_source on each record says so)',
    key_fields: ['cms_certification_number_ccn', 'survey_date', 'type_of_survey'],
    joinable_ids: ['cms_certification_number_ccn'],
    release_field: 'processing_date',
    release_meaning: 'CMS monthly release the row came from; every state must be read from the same release',
    coverage_note: 'CMS keeps the last three survey cycles per facility (Survey Cycle 1-3); older surveys are not in the file',
  },
  {
    lane_id: 'cms_pbj_daily_nurse_staffing',
    label: 'CMS Payroll Based Journal daily nurse staffing (paid hours and resident census, one row per home per day)',
    streams: ['cms_pbj_daily_nurse_staffing_national'],
    date_field: 'work_date',
    date_meaning: 'the calendar day the hours were paid for (PBJ WorkDate, written YYYYMMDD by CMS, read as YYYY-MM-DD)',
    place_field: 'state',
    place_meaning: 'state where the facility is, as the PBJ file writes it',
    key_fields: ['cms_certification_number_ccn', 'work_date'],
    joinable_ids: ['cms_certification_number_ccn'],
    coverage_note: 'one CMS file per calendar quarter, 2017 Q1 onward; hours are what facilities submitted to CMS (payroll and contract records), not observed staffing; CMS does not publish file hashes, so each file is pinned by the sha256 Atlas computed when it was stored',
  },
  {
    lane_id: 'cms_snf_ownership_change',
    label: 'CMS skilled nursing facility changes of ownership (buyer, seller, effective date)',
    streams: ['cms_snf_chow_national'],
    date_field: 'effective_date',
    date_meaning: 'effective date of the change of ownership as CMS gives it (written MM/DD/YYYY, read as YYYY-MM-DD)',
    place_field: 'buyer_enrollment_state',
    place_meaning: "state of the buyer's Medicare enrollment, as CMS writes it (67 of 5,340 rows in the 2026-09-29 file give a different seller enrollment state; both are kept)",
    key_fields: ['buyer_enrollment_id', 'seller_enrollment_id', 'effective_date'],
    joinable_ids: ['buyer_ccn', 'seller_ccn', 'buyer_enrollment_id', 'seller_enrollment_id', 'buyer_associate_id', 'seller_associate_id', 'buyer_npi', 'seller_npi'],
    coverage_note: 'one row per change behind a current enrollment, effective 2016 onward; not a full sale history (a home sold twice shows its latest change). Seller enrollments are mostly closed, so sellers are followed by associate ID (PAC ID), never by name',
  },
  {
    lane_id: 'fec_schedule_a_receipt',
    label: 'FEC Schedule A receipts whose contributor name matched an ownership-stack organization name',
    streams: ['fec_schedule_a_receipts_wa_stack_names', 'fec_schedule_a_receipts'],
    date_field: 'event_date',
    date_meaning: 'contribution receipt date as the committee reported it to the FEC',
    place_field: 'contributor_state',
    place_meaning: 'state in the contributor address on the filing (not the committee and not the facility)',
    key_fields: ['record_id'],
    joinable_ids: ['committee_id'],
    coverage_note: 'Only receipts found by querying FEC for ownership-stack organization names, 2022-2026 cycles: the filed WA file (523 WA-stack names and listed variants) and the live pull (every organization in the national stack run, src/reference/fecStackOrgNames.json, read whole once a week); filer_label holds the words the filer used, so INTEREST INCOME or NON-CONTRIBUTION is not a gift; a name with more than 20 result pages is reported truncated; not all FEC money. The receipt joins to a CMS owner ONLY through the money name-match reference table, labeled shared_detail_not_identity: never a finding until an official ID ties them',
  },
  {
    lane_id: 'regulations_gov_comment',
    label: 'Public comments on federal rule dockets filed under an organization name (Regulations.gov)',
    streams: ['regulations_gov_comments'],
    date_field: 'event_date',
    date_meaning: 'date Regulations.gov posted the comment (postedDate), not the date it was written or received',
    place_constant: 'us_federal',
    place_meaning: 'federal rulemaking docket; the state the filer typed, if any, is in state_province_region',
    key_fields: ['record_id'],
    joinable_ids: [],
    coverage_note: 'Only dockets listed in src/reference/regsDocketCommentIndex.json (closed comment periods; first: CMS-2023-0144, the nursing-home minimum staffing rule, 46,720 comments), read one daily slice at a time; only comments whose filer typed an organization are stored, never comment text or personal fields. The organization is what the filer typed, so a join to a CMS owner is by name only, labeled shared_detail_not_identity: never a finding until an official ID ties them',
  },
  {
    lane_id: 'federal_award',
    label: 'Federal awards (contracts, grants, loans, direct payments) to recipients whose name matched an ownership-stack organization name (USAspending)',
    streams: ['usaspending_stack_awards'],
    date_field: 'event_date',
    date_meaning: 'award start date (period of performance or action start) as USAspending publishes it',
    place_constant: 'us_federal',
    place_meaning: 'federal award; the awarding agency is in awarding_agency',
    key_fields: ['record_id'],
    joinable_ids: ['recipient_uei'],
    coverage_note: 'Only awards to recipients found by searching USAspending for ownership-stack organization names (src/reference/fecStackOrgNames.json, one slice a day), FY2008 on, every award group; a UEI with more than 10 pages in a group is reported truncated; not all federal money. The award joins to other records by recipient_uei (an official ID); the recipient joins to a CMS owner by name only, labeled shared_detail_not_identity: never a finding until an official ID ties them',
  },
  {
    lane_id: 'federal_single_audit',
    label: 'Federal single audits of nonprofits, Tribes and public bodies, with every award and finding (Federal Audit Clearinghouse)',
    streams: ['federal_audits'],
    date_field: 'fac_accepted_date',
    date_meaning: 'day the Clearinghouse accepted the report, not the fiscal year it covers (fy_start_date, fy_end_date)',
    place_field: 'auditee_state',
    place_meaning: 'state in the audited organization\'s address',
    key_fields: ['report_id'],
    joinable_ids: ['auditee_ein', 'auditee_uei', 'additional_eins', 'additional_ueis', 'auditor_ein'],
    coverage_note: 'Washington reports accepted since 2023-10-01. Only bodies that spend enough federal money in a year must file, so no report is not a finding. Reports a Tribe keeps off the public site are not stored. Payers are named by the auditor as typed, so a join by payer name is not proof of identity',
  },
  {
    lane_id: 'wa_pdc_contribution',
    label: 'Washington PDC campaign contributions whose contributor name matched a WA ownership-stack organization name',
    streams: ['wa_pdc_contributions_wa_stack_names'],
    date_field: 'event_date',
    date_meaning: 'receipt date as the campaign reported it to the PDC',
    place_constant: 'WA',
    place_meaning: 'Washington state and local campaigns (the PDC covers Washington races only)',
    key_fields: ['record_id'],
    joinable_ids: [],
    coverage_note: 'Only contributions found by exact-name and listed-variant queries of data.wa.gov kv7h-kjye; joins to a CMS owner only through the money name-match reference table (shared_detail_not_identity)',
  },
  {
    lane_id: 'dol_whd_case',
    label: 'U.S. Department of Labor wage-and-hour compliance cases',
    streams: ['dol_whd_violations'],
    date_field: 'findings_end_date',
    date_meaning: 'end of the period the investigation covered (not the date a violation happened)',
    place_field: 'state',
    place_meaning: 'state of the employer address on the case',
    key_fields: ['case_id'],
    joinable_ids: [],
    coverage_note: 'WHD publishes no employer ID; joins to other lanes are by name and address only, shown as shared detail, never identity',
  },
  {
    lane_id: 'osha_inspection',
    label: 'OSHA workplace-safety inspections',
    streams: ['osha_inspections'],
    date_field: 'open_date',
    date_meaning: 'date the inspection opened',
    place_field: 'state',
    place_meaning: 'state of the inspected establishment',
    key_fields: ['activity_nr'],
    joinable_ids: [],
    coverage_note: 'Atlas holds a partial pull (hundreds of inspections); the full-state draw (ingestOshaStateHistory) fills a state\'s history',
  },
  {
    lane_id: 'osha_citation',
    label: 'OSHA citations and penalties',
    streams: ['osha_violations'],
    date_field: 'issuance_date',
    date_meaning: 'date OSHA issued the citation',
    place_field: 'state_of_inspection',
    place_meaning: 'state of the inspection the citation belongs to (the citation table has no state field)',
    key_fields: ['activity_nr', 'citation_id'],
    joinable_ids: [],
    coverage_note: 'Drawn by a state\'s inspection numbers; joins to the inspection lane by activity_nr, to employers by name and address only (shared detail)',
  },
  {
    lane_id: 'sec_filing',
    label: 'SEC filings of followed parent companies',
    streams: ['sec_edgar'],
    date_field: 'filing_date',
    date_meaning: 'date EDGAR accepted the filing as filed',
    place_field: 'business_state',
    place_meaning: 'state of the company\'s business address as EDGAR lists it (older rows from the 30-day search draw carry no place and are held)',
    key_fields: ['accession_number'],
    joinable_ids: ['cik'],
    coverage_note: 'Followed companies only (src/reference/secParentCompanies.json), EDGAR\'s recent-filings index (about the last 1,000 filings per company)',
  },
  {
    lane_id: 'cfpb_complaint',
    label: 'CFPB consumer complaints',
    streams: ['cfpb_complaints'],
    date_field: 'date_received',
    date_meaning: 'date CFPB received the complaint',
    place_field: 'state',
    place_meaning: 'state of the consumer who complained (not the company)',
    key_fields: ['complaint_id'],
    joinable_ids: [],
    coverage_note: 'Atlas holds complaints pulled since May 2026, not the full CFPB history',
  },
  {
    lane_id: 'state_ag_complaint_wa',
    label: 'Washington Attorney General consumer complaints',
    streams: ['wa_ag_consumer_complaints'],
    date_field: 'opened_date',
    date_meaning: 'date the Attorney General opened the complaint',
    place_field: 'business_state',
    place_meaning: 'state of the business complained about, as filed',
    key_fields: ['complaint_id'],
    joinable_ids: [],
    coverage_note: 'Atlas holds complaints opened since June 2026 only',
  },
  {
    lane_id: 'state_ag_complaint_or',
    label: 'Oregon Department of Justice consumer complaints',
    streams: ['or_doj_consumer_complaints'],
    date_field: 'opened_date',
    date_meaning: 'date the complaint was opened',
    place_field: 'business_state',
    place_meaning: 'state of the business complained about, as filed',
    key_fields: ['complaint_id'],
    joinable_ids: [],
    coverage_note: 'Atlas holds 2019 only',
  },
  {
    lane_id: 'municipal_311_nyc',
    label: 'New York City 311 service requests',
    streams: ['nyc_311_service_requests'],
    date_field: 'created_date',
    date_meaning: 'date the request was created',
    place_constant: 'NY',
    place_meaning: 'New York City only (the lane covers one city, filed under NY)',
    key_fields: ['request_id'],
    joinable_ids: [],
    coverage_note: 'Atlas holds requests since August 2026 only',
  },
  {
    lane_id: 'municipal_311_chicago',
    label: 'Chicago 311 service requests',
    streams: ['chicago_311_service_requests'],
    date_field: 'created_date',
    date_meaning: 'date the request was created',
    place_constant: 'IL',
    place_meaning: 'Chicago only (the lane covers one city, filed under IL)',
    key_fields: ['request_id'],
    joinable_ids: [],
    coverage_note: 'Atlas holds requests since August 2026 only',
  },
  {
    lane_id: 'tsa_fams_misconduct_case',
    label: 'TSA Federal Air Marshal Service misconduct cases (FOIA release, Nov 2002 to Feb 2012)',
    streams: ['tsa_fams_misconduct_release_2016'],
    date_field: 'date_case_opened',
    date_meaning: 'date TSA opened the misconduct case (not the date of the conduct)',
    place_not_declared: 'field-office codes (WFO, NYC, HQ...) only; TSA published no office-to-state list for 2002-2012, so no row is placed in a state (choice recorded 2026-12-11)',
    place_meaning: 'none: the lane serves patterns over time only',
    // Record number alone is not unique (5 numbers name two different
    // cases); with field office and date opened it is (checked 2026-12-11).
    key_fields: ['record_number', 'field_office', 'date_case_opened'],
    joinable_ids: [],
    coverage_note: 'One released file, sha256 079a297e...c265, issued by TSA under FOIA and published by ProPublica 2016-02-24; ends Feb 2012. No names or employee IDs, so no case joins to anything else and repeat cases by one person cannot be seen',
  },
].map((lane) => Object.freeze(lane)));

// Streams Atlas holds that are not event lanes, each with its reason.
export const NOT_ADMITTED = Object.freeze({
  cms_nh_provider_info_national: 'facility snapshot (ratings, counts), not dated events',
  cms_nh_provider_info: 'facility snapshot (ratings, counts), not dated events',
  wa_dshs_afh_directory: 'licensing directory snapshot, not dated events',
  wa_dshs_alf_directory: 'licensing directory snapshot, not dated events',
  pro_publica: 'source dates were stamped at ingest (Atlas audit 2026-11-01); not admitted until rows carry a real source date',
  irs_exempt_orgs: 'reads ProPublica, not the IRS (Atlas audit 2026-11-01)',
  sam_entities: 'SAM.gov registration listing, one row per registrant; a registry for joining by UEI and CAGE code, not dated events',
  irs_eo_bmf: 'IRS exempt-organization master-file listing, one row per EIN (dated by its ruling month); a registry for joining by EIN, not dated events',
  atlas_integrity_observations: 'derived from dol_whd_violations; admitting it would count the same cases twice',
  grants_gov: 'grant opportunities, not events about an entity',
  regulations_gov: 'rulemaking documents, not events about an entity',
  court_listener: 'first page only and no place (Atlas audit 2026-11-01)',
  fec_campaign_finance: 'joins by ID inside the older integrity detector, not as a lane (to become its own lane: plan 2026-12-10)',
  fara_foreign_agents: 'joins by ID inside the older integrity detector, not as a lane (to become its own lane: plan 2026-12-10)',
  open_secrets: 'Senate LDA filings; join by ID inside the older integrity detector, not as a lane (to become its own lane: plan 2026-12-10)',
  census_acs: 'statistics, not events',
  bls_employment: 'statistics, not events',
  hud_housing: 'statistics, not events',
  usda_snap: 'statistics, not events',
  usa_spending: 'latest pulls failed (Atlas audit 2026-11-01); 50 historical rows only; replaced by usaspending_stack_awards (2026-12-21)',
  civic_genome_legislative_versions: 'bill-version structure owned by Civic Genome and Docket, not an event lane',
  eeoc_filings: 'rows carry no record key and no source date',
});

export function laneForStream(streamId) {
  return LANES.find((lane) => lane.streams.includes(streamId)) ?? null;
}
