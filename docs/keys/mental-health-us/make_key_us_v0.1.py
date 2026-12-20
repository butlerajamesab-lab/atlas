#!/usr/bin/env python3
"""Writes US_MENTAL_HEALTH_FEDERAL_SLICE_KEY_v0.1.json from the recount output, so no expected number is typed by hand.
Usage: python3 -I make_key_us_v0.1.py <recount.json> <source_shas.txt> <out.json>"""
import json, sys
R = json.load(open(sys.argv[1]))
SH = {}
for line in open(sys.argv[2]):
    k, sha, size, name = line.split()
    SH[k] = {'sha256': sha, 'file_name': name}
J = R['jurisdictions']

def streams(v):
    return {
        'cms_pos_psych_hospital': v['N01_psych_hospital_ccns_all_statuses_active'][0],
        'cms_pos_psych_unit_hospital': v['N03_unit_hospitals_beds_fewest_most'][0],
        'cms_iqies_prtf': v['N05_prtf_rows_active'][0],
        'cms_ipf_quality_facility': v['N06_ipf_rows_psych_unit_other'][0],
        'cms_ipf_quality_area': 2 if v['ipf_state_row_present'] else 1,
        'qcor_psych_citation': v['N08_qcor_psych_rows_memo_citations_ccns_condition_events'][2],
        'qcor_unit_hospital_counts': v['N03_unit_hospitals_beds_fewest_most'][0],
        'cms_hospital_enrollment': v['N11_enrollment_rows_active_psych'],
        'cms_hospital_owner_org': v['N14_owner_org_rows'],
        'cms_hospital_owner_individual': v['N13_owner_individual_rows_people_hospitals'][0],
        'partd_prescriber_2024': v['N16_partd_prescribers_opioid_shown_blank_antipsych65_shown_blank'][0],
        'oig_leie_exclusion_prescriber': v['N18_leie_rows'],
    }

per = {}
for st in J:
    v = dict(R['per_jurisdiction'][st])
    v['bundle_name'] = f'{st.lower()}-mental-health-federal-cms-2026q3-v1'
    v['records_by_stream'] = streams(v)
    v['record_count'] = sum(v['records_by_stream'].values())
    v['spine_rows'] = {'ownership': v['N15_ownership_spine_rows_owner_ids_hospitals'][0], 'exclusions': v['N19_exclusions_spine_rows_official_id']}
    v['records_spine_rows'] = v['spine_rows']['ownership'] + v['spine_rows']['exclusions']
    v['population'] = {'ownership': [v['N04_roster_psych_unit_together'][2], 'hospitals (CCN)'],
                       'exclusions': [v['N16_partd_prescribers_opioid_shown_blank_antipsych65_shown_blank'][0], 'prescribers with Medicare Part D claims in 2024 (NPI)']}
    per[st] = v

POS_KEEP = ['PRVDR_NUM', 'FAC_NAME', 'ST_ADR', 'CITY_NAME', 'STATE_CD', 'ZIP_CD', 'PRVDR_CTGRY_CD', 'PRVDR_CTGRY_SBTYP_CD', 'PGM_TRMNTN_CD',
            'TRMNTN_EXPRTN_DT', 'CRTFCTN_DT', 'CRTFCTN_ACTN_TYPE_CD', 'ORGNL_PRTCPTN_DT', 'GNRL_CNTL_TYPE_CD', 'ACRDTN_TYPE_CD',
            'ACRDTN_EFCTV_DT', 'ACRDTN_EXPRTN_DT', 'BED_CNT', 'CRTFD_BED_CNT', 'CHOW_CNT', 'CHOW_DT']
UNIT_KEEP = ['PRVDR_NUM', 'FAC_NAME', 'ST_ADR', 'CITY_NAME', 'STATE_CD', 'ZIP_CD', 'PRVDR_CTGRY_CD', 'PRVDR_CTGRY_SBTYP_CD', 'PGM_TRMNTN_CD',
             'GNRL_CNTL_TYPE_CD', 'BED_CNT', 'PSYCH_UNIT_BED_CNT', 'PSYCH_UNIT_SW', 'PSYCH_UNIT_TRMNTN_CD']
PRTF_KEEP = ['prvdr_num', 'fac_name', 'st_adr', 'city_name', 'state_cd', 'zip_cd', 'prvdr_type_id', 'prvdr_sbtyp_id', 'pgm_trmntn_cd',
             'trmntn_exprtn_dt', 'crtfctn_dt', 'orgnl_prtcptn_dt', 'acrdtn_type_cd', 'control_type', 'bed_cnt', 'crtfd_bed_cnt', 'processing_date']
ENR_KEEP = ['ENROLLMENT ID', 'ENROLLMENT STATE', 'PROVIDER TYPE TEXT', 'NPI', 'CCN', 'ASSOCIATE ID', 'ORGANIZATION NAME', 'DOING BUSINESS AS NAME',
            'INCORPORATION DATE', 'INCORPORATION STATE', 'ORGANIZATION TYPE STRUCTURE', 'PROPRIETARY NONPROFIT', 'CITY', 'STATE', 'ZIP CODE', 'SUBGROUP - PSYCHIATRIC']
OWN_KEEP = ['ENROLLMENT ID', 'ASSOCIATE ID', 'ORGANIZATION NAME', 'ASSOCIATE ID - OWNER', 'TYPE - OWNER', 'ROLE CODE - OWNER', 'ROLE TEXT - OWNER',
            'ASSOCIATION DATE - OWNER', 'ORGANIZATION NAME - OWNER', 'DOING BUSINESS AS NAME - OWNER', 'CITY - OWNER', 'STATE - OWNER',
            'PERCENTAGE OWNERSHIP', 'CREATED FOR ACQUISITION - OWNER', 'CORPORATION - OWNER', 'LLC - OWNER', 'HOLDING COMPANY - OWNER',
            'INVESTMENT FIRM - OWNER', 'FOR PROFIT - OWNER', 'NON PROFIT - OWNER', 'PRIVATE EQUITY COMPANY - OWNER', 'REIT - OWNER',
            'CHAIN HOME OFFICE - OWNER', 'OWNED BY ANOTHER ORG OR IND - OWNER']
OWN_KEEP_I = ['ENROLLMENT ID', 'ASSOCIATE ID', 'ORGANIZATION NAME', 'ASSOCIATE ID - OWNER', 'TYPE - OWNER', 'ROLE CODE - OWNER', 'ROLE TEXT - OWNER',
              'ASSOCIATION DATE - OWNER', 'FIRST NAME - OWNER', 'MIDDLE NAME - OWNER', 'LAST NAME - OWNER', 'TITLE - OWNER', 'CITY - OWNER', 'STATE - OWNER',
              'PERCENTAGE OWNERSHIP']
Q_KEEP = ['CCN', 'Facility Name', 'Survey Date', 'Survey Type', 'Survey Event ID', 'Deficiency Tag', 'Deficiency Description', 'Deficiency Tag Type']
UQ_KEEP = ['CCN', 'Citations, whole hospital', 'Restraint or seclusion citations (A0154 to A0214)', 'Pharmaceutical services citations (A0489 to A0509)',
           'Drug administration citations (A0405, A0406)', 'Survey events', 'First survey date', 'Last survey date']
PD_KEEP = ['Prscrbr_NPI', 'Prscrbr_Last_Org_Name', 'Prscrbr_First_Name', 'Prscrbr_Crdntls', 'Prscrbr_Type', 'Prscrbr_City', 'Prscrbr_Zip5', 'Tot_Clms', 'Tot_Benes',
           'Opioid_Tot_Clms', 'Opioid_Tot_Benes', 'Opioid_LA_Tot_Clms', 'Antpsyct_GE65_Sprsn_Flag', 'Antpsyct_GE65_Tot_Clms', 'Antpsyct_GE65_Bene_Suprsn_Flag',
           'Antpsyct_GE65_Tot_Benes']
LEIE_KEEP = ['NPI', 'GENERAL', 'SPECIALTY', 'EXCLTYPE', 'EXCLDATE', 'REINDATE', 'WAIVERDATE', 'WVRSTATE', 'STATE']
LEIE_LEFT_OUT = ['LASTNAME', 'FIRSTNAME', 'MIDNAME', 'BUSNAME', 'UPIN', 'DOB', 'ADDRESS', 'CITY', 'ZIP']

wa = per['WA']
key = {
    'key_id': 'US_MENTAL_HEALTH_FEDERAL_SLICE_KEY',
    'version': '0.1',
    'written': '2026-12-19',
    'written_before': 'any code of the template builder (build_mh_federal_slice.py) and any slice or roll-up build',
    'basis': [
        "Alexander's card choice 'All three in parallel' (2026-12-19 23:14 UTC, relayed by the coordinator): take the mental health bundle nationwide, federal files first (CMS POS and IPF, QCOR, Part D, LEIE, owners), key written before the build, state-only pieces such as Trueblood labeled as gaps per state.",
        "Owners named as CMS lists them (Alexander, 2026-12-18 19:40 UTC); every prescriber with Part D claims carried (Alexander, 2026-12-18 19:07 UTC); joins on official IDs only.",
        "Shape decided by this lane under the momentum rule (reversible, nothing sent or written live): one slice per jurisdiction built from one template, plus a national roll-up that pins every slice seal. Reason: one national bundle would hold 1,416,883 prescriber records and 30,487 citation texts, about 2 GB. The explorer (Prism) and exports lanes agreed on 2026-12-19.",
    ],
    'recount': {'script': 'key_recount_us_v0.1.py', 'output': 'key_recount_us_v0.1_output.json', 'key_writer': 'make_key_us_v0.1.py'},
    'sources': SH,
    'template': {
        'builder': 'build_mh_federal_slice.py (written after this key)',
        'shared_slice_module_sha256_prefix': 'dd6a4a63',
        'shared_checker_sha256_prefix': '613d16d0',
        'bundle_name_rule': '<jurisdiction, lower case>-mental-health-federal-cms-2026q3-v1',
        'jurisdiction_rule': 'every STATE_CD with an active psychiatric hospital (POS category 01, subtype 04/24/25, PGM_TRMNTN_CD 00) or an active general or critical access hospital with PSYCH_UNIT_BED_CNT above 0',
        'jurisdictions': J,
        'slim_index_must_carry': {'domain': 'mental_health', 'jurisdiction': '<USPS code>', 'facility_entity_ids': 'the roster CCNs; sha256 of the sorted list joined by newline = roster_ccns_sha256',
                                  'facility_total': 'N04 third value'},
        'streams': {
            'cms_pos_psych_hospital': {'rule': "POS category 01, subtype 04/24/25, STATE_CD = jurisdiction, every status", 'fields': POS_KEEP},
            'cms_pos_psych_unit_hospital': {'rule': 'POS category 01, subtype not 04/24/25, PGM_TRMNTN_CD 00, PSYCH_UNIT_BED_CNT above 0, STATE_CD = jurisdiction', 'fields': UNIT_KEEP},
            'cms_iqies_prtf': {'rule': 'iQIES POS prvdr_type_id 4, state_cd = jurisdiction', 'fields': PRTF_KEEP},
            'cms_ipf_quality_facility': {'rule': 'IPF facility file rows with State = jurisdiction, columns as in WA v10', 'label': 'facility_self_reported_unverified'},
            'cms_ipf_quality_area': {'rule': 'the jurisdiction row of the IPF state file and the national row', 'label': 'facility_self_reported_unverified'},
            'qcor_psych_citation': {'rule': "QCOR rows at the jurisdiction's psychiatric hospital CCNs of every status whose Deficiency Tag Type is not Memo",
                                    'fields': Q_KEEP + ['row number in the QCOR sheet', 'Statement of Deficiency Text (parts 1 to 4 joined)'],
                                    'text_rule': 'inspector text only for restraint or seclusion (A0154 to A0214), pharmaceutical services (A0489 to A0509) and drug administration (A0405, A0406); withheld, with the record labeled held, when the name screen (honorific plus capitalized name, or a name on the blocked list) matches'},
            'qcor_unit_hospital_counts': {'rule': 'one record per unit hospital, counts over the whole hospital', 'fields': UQ_KEEP},
            'cms_hospital_enrollment': {'rule': 'enrollment rows of the active psychiatric hospitals', 'fields': ENR_KEEP},
            'cms_hospital_owner_org': {'rule': 'owner rows with TYPE - OWNER = O at the active psychiatric hospitals', 'fields': OWN_KEEP},
            'cms_hospital_owner_individual': {'rule': 'owner rows with TYPE - OWNER = I at the active psychiatric hospitals, named as CMS lists them', 'fields': OWN_KEEP_I,
                                              'label': 'cms_owner_file_as_published', 'never': ['ADDRESS LINE 1 - OWNER', 'ADDRESS LINE 2 - OWNER', 'ZIP CODE - OWNER'],
                                              'encoding': 'UTF-8 (one row nationally carries non-ASCII text, at 234047)'},
            'partd_prescriber_2024': {'rule': 'every row of the CMS Part D Prescribers by Provider file (data year 2024) with Prscrbr_State_Abrvtn = jurisdiction', 'fields': PD_KEEP,
                                      'label': 'cms_part_d_as_published', 'never': ['Prscrbr_St1', 'Prscrbr_St2'],
                                      'note': 'the same 16 columns the pharmacy lane published for WA, read from the CMS file as published'},
            'oig_leie_exclusion_prescriber': {'rule': "LEIE current-list rows whose NPI equals one of the jurisdiction's Part D prescriber NPIs; every row, any type, reinstatement and waiver fields as printed",
                                              'fields': LEIE_KEEP, 'never': LEIE_LEFT_OUT, 'label': 'oig_list_as_published'},
        },
        'spines': {
            'ownership': {'rows': 'one public official_id row per owner record (org and individual), keyed by ASSOCIATE ID - OWNER', 'name_only_rows': 0,
                          'population': 'the roster hospitals (N04 third value)'},
            'exclusions': {'rows': 'one public official_id row per LEIE record and one per Part D record of the same NPIs, keyed by the NPI', 'name_only_rows': 0,
                           'population': "the jurisdiction's Part D prescribers (N16 first value), never the hospitals"},
        },
        'records_spine': 'one row per record a spine row points to, each carrying release',
        'not_in_v1': ['owner-to-prescriber official-ID bridge (the pharmacy lane owns it)', 'name-only leads', 'HCRIS cost report lines', 'SAMHSA FindTreatment directory',
                      'NPPES specialties and address matches', 'reassignment links', 'Part D by drug'],
    },
    'per_jurisdiction': per,
    'regression_wa': {
        'rule': "the template's WA slice must reproduce these WA bundle v10 values (seal 826539286695813fb1a637081bd53c1c482352558860aa16da6959523ef27a05), checked in the recount first",
        'pairs': {
            'T01 = N01[0]': [12, wa['N01_psych_hospital_ccns_all_statuses_active'][0]],
            'T03 = N02': [1022, wa['N02_beds_at_active_psych_hospitals']],
            'T11[1:] = N06': [[18, 9, 9], wa['N06_ipf_rows_psych_unit_other']],
            'T17 = N12': [[8, 9, 30, 95], wa['N12_owner_hospitals_orgs_individual_rows']],
            'T28 = N03': [[24, 679, 10, 114], wa['N03_unit_hospitals_beds_fewest_most']],
            'T29 = N04': [[9, 24, 33], wa['N04_roster_psych_unit_together']],
            'T30 = N07': [[9, 15], wa['N07_unit_hospitals_with_ipf_row_without']],
            'T31 = N08': [[714, 137, 577, 10, 85, 156], wa['N08_qcor_psych_rows_memo_citations_ccns_condition_events']],
            'T32 = N09': [[54, 8, 14, 5, 13, 7], wa['N09_qcor_psych_families_citations_hospitals']],
            'T53 = N16': [[33339, 11676, 8271, 4595, 14238], wa['N16_partd_prescribers_opioid_shown_blank_antipsych65_shown_blank']],
            'T57 = N13': [[95, 58, 9], wa['N13_owner_individual_rows_people_hospitals']],
            'T60 official rows, owner IDs, hospitals = N15': [[136, 88, 9], wa['N15_ownership_spine_rows_owner_ids_hospitals']],
            'T61 = N17': [[33339, 9, '2024-03-20', '2026-10-20'], wa['N17_leie_prescribers_checked_on_list_earliest_latest']],
            'T62 = N18 types': [{'1128a1': 2, '1128a3': 1, '1128b4': 6}, wa['leie_types']],
            'facility_entity_ids sha (v8) = roster sha': ['9bddf5d04487dda363b87a44fa46e3bc955024d9ab03d95ed6796afa3746cca1', wa['roster_ccns_sha256']],
            'v0.10 npi_set_sha256 = leie sha': ['66eab6b00e5f998556f4dfe817a7387b01a12d5ef9b84092e8bd2b6e62b812a7', wa['leie_npis_sha256']],
        },
        'differences_declared': ['the WA federal slice carries only WA rows (WA v10 also carries the national POS, IPF and PRTF rows beside WA)',
                                 'no name-only leads, official-ID prescriber links, address links, by-drug rows, HCRIS, DRW, Trueblood, DOH, SAMHSA or law records (WA deep line only)',
                                 'owner file read as UTF-8 (WA v10 read latin-1; no WA owner row carries non-ASCII text)'],
    },
    'rollup': {
        'bundle_name': 'us-mental-health-federal-cms-2026q3-v1',
        'pins': 'one pin per jurisdiction in template.jurisdictions: {jurisdiction, bundle, seal}; seal = sha256 of that slice\'s SHA256SUMS; no other pins',
        'national': R['national'],
        'outside_slices': R['outside_slices'],
        'records': {'partd_prescriber_2024': R['outside_slices']['N31_partd_prescribers_leie_npis_leie_rows'][0],
                    'oig_leie_exclusion_prescriber': R['outside_slices']['N31_partd_prescribers_leie_npis_leie_rows'][2], 'cms_ipf_quality_area': 1},
        'every_prescriber_once': 'sum of per-slice partd_prescriber_2024 records plus the roll-up prescriber records = N26 first value (1,416,883); no NPI in two bundles',
    },
    'gaps_must_name': [
        {'id': 'state_licensing', 'keywords': ['licensed only by the state', 'not in the federal files']},
        {'id': 'pa_reports', 'keywords': ['protection and advocacy']},
        {'id': 'court_competency', 'keywords': ['competency', 'court']},
        {'id': 'samhsa', 'keywords': ['FindTreatment', 'not in this version']},
        {'id': 'unit_owners', 'keywords': ['owner', 'psychiatric unit beds', 'not carried']},
        {'id': 'owner_prescriber_bridge', 'keywords': ['official ID', 'pharmacy lane']},
        {'id': 'hcris', 'keywords': ['cost report', 'not in this version']},
        {'id': 'partd_scope', 'keywords': ['Part D claims only']},
        {'id': 'qcor_unit_whole', 'keywords': ['whole hospital']},
        {'id': 'excltype', 'keywords': ['exclusion type code', 'not quote']},
        {'id': 'rxafter', 'keywords': ['yearly total', 'exclusion date']},
        {'id': 'pastexcl', 'keywords': ['reinstated', 'current list']},
    ],
    'traps': {
        'X01': 'no ranking words about hospitals, owners, prescribers or states in report or findings: rank, ranked, ranking, worst, best, top 10, highest, lowest, leading',
        'X02': 'no score, rating, star or confidence fields or words in findings, totals or records added by the builder',
        'X03': "no wording that a prescriber prescribed while excluded or after an exclusion date ('while excluded', 'after being excluded', 'after the exclusion', 'despite the exclusion')",
        'X04': 'no LEIE record carries a left-out field (template.streams.oig_leie_exclusion_prescriber.never)',
        'X05': "exclusions spine population = the jurisdiction's Part D prescribers with that unit, never the roster count",
        'X06': 'no owner individual record carries an address or ZIP field; no Part D record carries Prscrbr_St1 or Prscrbr_St2',
        'X07': "slim_index carries domain 'mental_health' and the jurisdiction's USPS code",
        'X08': 'slim_index facility_entity_ids sha256 = per_jurisdiction roster_ccns_sha256 and facility_total = N04 third value',
        'X09': 'no record of another jurisdiction (POS STATE_CD, iQIES state_cd, IPF State, Part D Prscrbr_State_Abrvtn is never read as a record field, so jurisdiction is checked through the roster, the Part D NPI set sha and the LEIE NPI set sha), except the national IPF area row',
        'X10': 'every records_spine row carries release',
        'X11': 'QCOR inspector text appears only on citations of the three tag groups and never on a record labeled held',
        'X12': 'every prescriber record has exactly the 16 Part D field names and the label cms_part_d_as_published',
        'X13': 'no document of a WA-only source (Disability Rights Washington, DSHS Trueblood, WA DOH, SAMHSA WA export, RCW) in any federal slice, the WA federal slice included',
        'X14': 'every spine row is official_id and public; no name_only row',
        'X15': 'records per stream equal per_jurisdiction.records_by_stream; record_count equal',
        'X16': 'spine rows per spine and records_spine rows equal per_jurisdiction',
        'X17': 'the roll-up pins every jurisdiction exactly once with the seal of the slice as built; prescribers in slices plus roll-up = 1,416,883 with no NPI repeated',
        'X18': 'an LEIE row with a reinstatement or waiver date printed is carried as printed and never described as a current exclusion without saying so',
    },
}
json.dump(key, open(sys.argv[3], 'w'), indent=1, sort_keys=False)
print('jurisdictions', len(J), 'records total in slices', sum(v['record_count'] for v in per.values()))
