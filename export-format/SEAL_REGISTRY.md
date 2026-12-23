# Seal registry

seal = sha256 of the bundle folder's SHA256SUMS, recomputed here; never copied from a note.

Present the seal. The bundle folder whose SHA256SUMS hashes to that seal is the export; its sources are fetched by the URL and sha256 in data/documents.json and the builder must reproduce the same seal byte for byte.

| Folder | Seal | Supersedes | Sources | Key grade beside it | Flags |
|---|---|---|---|---|---|
| bundles/us-cross-section-directory-2026-12-v4 | `4ea52a23e8a419dd…` | `{"edition": "us-…` | None | — | — |
| bundles/us-cross-section-exclusions-2026-12-v4 | `84ee0a2c531504f7…` | `{"edition": "us-…` | None | — | — |
| bundles/us-cross-section-management-agent-2026-12-v4 | `46d0d4316334d72f…` | `{"edition": "us-…` | None | — | — |
| bundles/us-cross-section-money-2026-12-v4 | `d3ddc9588fbc2871…` | `{"edition": "us-…` | None | — | — |
| bundles/us-cross-section-money-influence-2026-12-v4 | `2a8706ad31000b44…` | `{"edition": "us-…` | None | — | — |
| bundles/us-cross-section-ownership-2026-12-v4 | `beaa048d73e4e803…` | `{"edition": "us-…` | None | — | — |
| bundles/us-cross-section-prescriber-2026-12-v4 | `44e4b578318b0e1e…` | `{"edition": "us-…` | None | — | — |
| bundles/us-cross-section-provider-number-2026-12-v4 | `b24385b77356b8a7…` | `{"edition": "us-…` | None | — | — |
| bundles/us-cross-section-real-estate-2026-12-v4 | `dc9cd39306ff09ea…` | `{"edition": "us-…` | None | — | — |
| bundles/us-cross-section-regulator-deadlines-2026-12-v4 | `efbd5dff6feb04b7…` | `{"edition": "us-…` | None | — | — |
| bundles/us-cross-section-residential-support-2026-12-v4 | `93c5752c108687ed…` | `{"edition": "us-…` | None | — | — |
| bundles/us-cross-section-shared-address-2026-12-v4 | `22dac9fd9a5503ef…` | `{"edition": "us-…` | None | — | — |
| bundles/us-exclusion-npi-2026-12-v1 | `5aad8bfc59ee8afd…` | — | None | — | — |
| bundles/us-owner-join-2026-12-v1 | `a10c34fa4172e3c5…` | — | None | — | — |
| bundles/wa-owner-join-2026-12-v1 | `967ac7ec1a61cc30…` | — | None | — | — |
| cda-90026 | `02c81f45e53d602a…` | — | 4 | — | cda_F3_no_clause_link, cda_cited_facts_is_signature_block, cda_defined_terms_duplicated, cda_insurer_name_not_a_name, cda_llm_assisted_rows, cda_run_incomplete, cda_s7_failure_flag_dropped, cda_supported_with_missing_evidence, source_bytes_absent |
| bundles/ak-elder-care-federal-cms-2026-11-v7 | `3583a74f822bba66…` | `9a791da6c8742fc1…` | 48 | — | — |
| bundles/al-elder-care-federal-cms-2026-11-v7 | `14ea0e66a8352687…` | `f54db276d05325e6…` | 48 | — | — |
| bundles/ar-elder-care-federal-cms-2026-11-v7 | `cc645559c1e8d329…` | `8b8dd35e1af733b9…` | 48 | — | harm_without_penalty_count_differs |
| bundles/az-elder-care-federal-cms-2026-11-v7 | `452eda17c6fb6651…` | `3655e8849c6c1fe1…` | 48 | — | harm_without_penalty_count_differs |
| bundles/ca-elder-care-federal-cms-2026-11-v7 | `be1651426d8a722a…` | `fb28fd56249a9c68…` | 48 | — | harm_without_penalty_count_differs |
| bundles/co-elder-care-federal-cms-2026-11-v7 | `e4cb5db26b25f047…` | `d59576f50d38cba0…` | 48 | — | harm_without_penalty_count_differs |
| bundles/ct-elder-care-federal-cms-2026-11-v7 | `8b38ca837be91ec5…` | `8dbce8758980344d…` | 48 | — | harm_without_penalty_count_differs |
| bundles/dc-elder-care-federal-cms-2026-11-v7 | `c347943c683b1792…` | `ba4d59a87abac539…` | 48 | — | — |
| bundles/de-elder-care-federal-cms-2026-11-v7 | `cd5add7ba019fdbc…` | `9d181d451d4361f4…` | 48 | — | — |
| bundles/fl-elder-care-federal-cms-2026-11-v7 | `6de4c4f0c34cfdda…` | `869bb8bae150636e…` | 48 | — | harm_without_penalty_count_differs, upstream_rows_differ:atlas_nonprofit_control_list |
| bundles/ga-elder-care-federal-cms-2026-11-v7 | `4153dcded1bfbb12…` | `cdbee008183ec7cc…` | 48 | — | harm_without_penalty_count_differs |
| bundles/gu-elder-care-federal-cms-2026-11-v7 | `6a695203d99c5cf8…` | `7ef7b4421fd12c6f…` | 48 | — | — |
| bundles/hi-elder-care-federal-cms-2026-11-v7 | `4e8684c8f1af8c98…` | `7429d6b803aecacd…` | 48 | — | harm_without_penalty_count_differs |
| bundles/ia-elder-care-federal-cms-2026-11-v7 | `116e7fbab3518e04…` | `fa6c6eaeb29379d6…` | 48 | — | harm_without_penalty_count_differs |
| bundles/id-elder-care-federal-cms-2026-11-v7 | `cbbce6e0083fd534…` | `5d84aebc65cfbc01…` | 48 | — | — |
| bundles/il-elder-care-federal-cms-2026-11-v7 | `e1f5b35c72c5c73c…` | `920497f7e382413a…` | 48 | — | harm_without_penalty_count_differs |
| bundles/in-elder-care-federal-cms-2026-11-v7 | `0f4d3241cf2285ca…` | `1661c4493023a078…` | 48 | — | — |
| bundles/ks-elder-care-federal-cms-2026-11-v7 | `c79332a0ea7da1ba…` | `0bcc4ab95c313418…` | 48 | — | duplicate_source_rows_not_indexed:leie_leads, harm_without_penalty_count_differs |
| bundles/ky-elder-care-federal-cms-2026-11-v7 | `63e9ce6d7172daf3…` | `24630c3256032b1b…` | 48 | — | harm_without_penalty_count_differs |
| bundles/la-elder-care-federal-cms-2026-11-v7 | `14ef8ca5b3ae18cc…` | `e10d6fa223dcee97…` | 48 | — | harm_without_penalty_count_differs |
| bundles/ma-elder-care-federal-cms-2026-11-v7 | `39ff25a65dcea5fb…` | `839efae9033df9b3…` | 48 | — | harm_without_penalty_count_differs, upstream_rows_differ:atlas_nonprofit_control_list |
| bundles/md-elder-care-federal-cms-2026-11-v7 | `6f6dfb0cdb1f100b…` | `00acaad25c3120b8…` | 48 | — | harm_without_penalty_count_differs |
| bundles/me-elder-care-federal-cms-2026-11-v7 | `6060043d283eb3c6…` | `60dc2f087c042426…` | 48 | — | harm_without_penalty_count_differs |
| bundles/mi-elder-care-federal-cms-2026-11-v7 | `b2b85b161604882f…` | `f5c250e79d4f86a4…` | 48 | — | duplicate_source_rows_not_indexed:leie_leads, harm_without_penalty_count_differs |
| bundles/mn-elder-care-federal-cms-2026-11-v7 | `fc241a0cc2220393…` | `8a54fbe9b90c9ca8…` | 48 | — | harm_without_penalty_count_differs, upstream_rows_differ:atlas_nonprofit_control_list |
| bundles/mo-elder-care-federal-cms-2026-11-v7 | `06cf575b058d8e33…` | `cb8ba954448838cf…` | 48 | — | duplicate_source_rows_not_indexed:leie_leads, harm_without_penalty_count_differs |
| bundles/ms-elder-care-federal-cms-2026-11-v7 | `41664a4898c15c73…` | `c16af8437117ec53…` | 48 | — | harm_without_penalty_count_differs |
| bundles/mt-elder-care-federal-cms-2026-11-v7 | `0a1ece67cd379443…` | `ea78760d145ef909…` | 48 | — | — |
| bundles/nc-elder-care-federal-cms-2026-11-v7 | `e2a64ebf23e9a524…` | `9d4dd72b833c292c…` | 48 | — | duplicate_source_rows_not_indexed:leie_leads |
| bundles/nd-elder-care-federal-cms-2026-11-v7 | `57db22d843b27be8…` | `09549be0f0374b8f…` | 48 | — | harm_without_penalty_count_differs |
| bundles/ne-elder-care-federal-cms-2026-11-v7 | `b232b57392e5e9f9…` | `86804e081ae5dd14…` | 48 | — | duplicate_source_rows_not_indexed:leie_leads, harm_without_penalty_count_differs |
| bundles/nh-elder-care-federal-cms-2026-11-v7 | `f5f15b1a0a216178…` | `adc4df1992e831c5…` | 48 | — | harm_without_penalty_count_differs, upstream_rows_differ:atlas_nonprofit_control_list |
| bundles/nj-elder-care-federal-cms-2026-11-v7 | `a25812396268d8af…` | `172c926db6f5b735…` | 48 | — | harm_without_penalty_count_differs |
| bundles/nm-elder-care-federal-cms-2026-11-v7 | `87e652593192e6f6…` | `d349e37d0fdeb65d…` | 48 | — | — |
| bundles/nv-elder-care-federal-cms-2026-11-v7 | `483e3910cef19149…` | `fc40a13438444fe9…` | 48 | — | harm_without_penalty_count_differs |
| bundles/ny-elder-care-federal-cms-2026-11-v7 | `922456ae00f6bc4e…` | `9e5d8655d1872e84…` | 48 | — | — |
| bundles/oh-elder-care-federal-cms-2026-11-v7 | `f441b514744c12a4…` | `59a20d4e7fa8d571…` | 48 | — | harm_without_penalty_count_differs |
| bundles/ok-elder-care-federal-cms-2026-11-v7 | `22b6e9a826f3871a…` | `b706db8668a14f20…` | 48 | — | — |
| bundles/or-elder-care-federal-cms-2026-11-v7 | `b363321105832edd…` | `11c869aba2562dd1…` | 48 | — | harm_without_penalty_count_differs |
| bundles/pa-elder-care-federal-cms-2026-11-v7 | `dbf2e3f4da48fc2c…` | `88d17c37e8452861…` | 48 | — | duplicate_source_rows_not_indexed:leie_leads, harm_without_penalty_count_differs, upstream_rows_differ:atlas_nonprofit_control_list |
| bundles/pr-elder-care-federal-cms-2026-11-v7 | `b7d9ff6eaa729186…` | `3aeb0265711a4637…` | 48 | — | — |
| bundles/ri-elder-care-federal-cms-2026-11-v7 | `afd317bbbb11214e…` | `aa3b66e4d80bdad7…` | 48 | — | duplicate_source_rows_not_indexed:leie_leads, harm_without_penalty_count_differs |
| bundles/sc-elder-care-federal-cms-2026-11-v7 | `886ae66379b8cdf0…` | `bd98fb7bf7919394…` | 48 | — | harm_without_penalty_count_differs |
| bundles/sd-elder-care-federal-cms-2026-11-v7 | `ba2980a2466da226…` | `2aa7288b61ea6507…` | 48 | — | — |
| bundles/tn-elder-care-federal-cms-2026-11-v7 | `93bfb180316e9924…` | `f51e671d467d33cf…` | 48 | — | harm_without_penalty_count_differs |
| bundles/tx-elder-care-federal-cms-2026-11-v7 | `abcd70652b074ffb…` | `d685156e3f79d862…` | 48 | — | harm_without_penalty_count_differs |
| bundles/ut-elder-care-federal-cms-2026-11-v7 | `c78e902939f25aaf…` | `397818f4c0fc9aa4…` | 48 | — | duplicate_source_rows_not_indexed:leie_leads, harm_without_penalty_count_differs |
| bundles/us-elder-care-federal-cms-2026-11-v2 | `23d5b93fe8f88ca7…` | — | 53 | — | — |
| bundles/us-elder-care-federal-cms-2026-11-v3 | `da051b76297ce3fd…` | `23d5b93fe8f88ca7…` | 53 | — | — |
| bundles/us-elder-care-federal-cms-2026-11-v4 | `4ba013535c686655…` | `da051b76297ce3fd…` | 53 | — | — |
| bundles/us-elder-care-federal-cms-2026-11-v5 | `82e3254237f8a7bd…` | `4ba013535c686655…` | 53 | — | — |
| bundles/us-elder-care-federal-cms-2026-11-v7 | `1543fe926696a74e…` | `46913b4a059fec07…` | 53 | — | — |
| bundles/us-elder-care-federal-cms-2026-11-v8 | `ff0b3d4ebeaca2e6…` | `1543fe926696a74e…` | 53 | — | — |
| bundles/va-elder-care-federal-cms-2026-11-v7 | `91062d6153ff1b67…` | `8619daddeed9b17c…` | 48 | — | duplicate_source_rows_not_indexed:leie_leads |
| bundles/vt-elder-care-federal-cms-2026-11-v7 | `a939ab4a7b74d389…` | `88aeff9d07b62e54…` | 48 | — | — |
| bundles/wa-elder-care-cms-2026-11-v28 | `121983821e8b9732…` | `36bfa0452aa5ff3d…` | 119 | 276/276 | upstream_rows_differ:atlas_nonprofit_control_list |
| bundles/wa-elder-care-cms-2026-11-v29 | `75107a8144938a26…` | `121983821e8b9732…` | 126 | 287/287 | upstream_rows_differ:atlas_nonprofit_control_list |
| bundles/wa-elder-care-cms-2026-11-v30 | `727842f68f34ad29…` | `75107a8144938a26…` | 129 | 292/292 | upstream_rows_differ:atlas_nonprofit_control_list |
| bundles/wi-elder-care-federal-cms-2026-11-v7 | `ff61d64000dbbaa1…` | `8e86c9355b175b20…` | 48 | — | harm_without_penalty_count_differs |
| bundles/wv-elder-care-federal-cms-2026-11-v7 | `72dc6de5abd49727…` | `a56f602440b81e98…` | 48 | — | harm_without_penalty_count_differs |
| bundles/wy-elder-care-federal-cms-2026-11-v7 | `ed667998976a1d98…` | `471f42b19eaf8b9b…` | 48 | — | — |
| bundles/us-housing-federal-2026-12-v5 | `7225a1d7570f0b85…` | `us-housing-feder…` | 14 | 80/[{'id': 'R_SUM_T01', 'pass': True, 'detail': 'bundle 23573 / key 23573'}, {'id': 'R_SUM_T03', 'pass': True, 'detail': 'bundle 24278 / key 24278'}, {'id': 'R_SUM_T15', 'pass': True, 'detail': 'bundle 55173 / key 55173'}, {'id': 'R_SUM_T22', 'pass': True, 'detail': 'bundle 464815 / key 464815'}, {'id': 'R_SUM_T11', 'pass': True, 'detail': 'bundle 26524 / key 26524'}, {'id': 'R_SUM_T13', 'pass': True, 'detail': 'bundle 110 / key 110'}, {'id': 'R_MF_PROPS_NATIONAL', 'pass': True, 'detail': 'bundle 23621 / key 23621'}, {'id': 'R_MF_PROPS_IN', 'pass': True, 'detail': 'bundle 23573 / key 23573'}, {'id': 'R_MF_PROPS_OUT', 'pass': True, 'detail': 'bundle {"(blank)": 23, "GU": 1, "MP": 4, "VI": 20} / key {"(blank)": 23, "GU": 1, "MP": 4, "VI": 20}'}, {'id': 'R_MF_CONTRACTS_NATIONAL', 'pass': True, 'detail': 'bundle 24326 / key 24326'}, {'id': 'R_MF_CONTRACTS_OUT', 'pass': True, 'detail': 'bundle {"(blank)": 23, "GU": 1, "MP": 4, "VI": 20} / key {"(blank)": 23, "GU": 1, "MP": 4, "VI": 20}'}, {'id': 'R_MF_INSP_NATIONAL', 'pass': True, 'detail': 'bundle 28787 / key 28787'}, {'id': 'R_MF_INSP_OUT', 'pass': True, 'detail': 'bundle {"GU": 1, "MP": 4, "VI": 18} / key {"GU": 1, "MP": 4, "VI": 18}'}, {'id': 'R_PH_INSP_NATIONAL', 'pass': True, 'detail': 'bundle 6135 / key 6135'}, {'id': 'R_PH_INSP_OUT', 'pass': True, 'detail': 'bundle {"GU": 4, "VI": 12} / key {"GU": 4, "VI": 12}'}, {'id': 'R_LIHTC_NATIONAL', 'pass': True, 'detail': 'bundle 55345 / key 55345'}, {'id': 'R_LIHTC_OUT', 'pass': True, 'detail': 'bundle {"AS": 119, "GU": 15, "MP": 5, "VI": 33} / key {"AS": 119, "GU": 15, "MP": 5, "VI": 33}'}, {'id': 'R_USA_DISTINCT', 'pass': True, 'detail': 'bundle 27079 / key 27079'}, {'id': 'R_USA_IN', 'pass': True, 'detail': 'bundle 26524 / key 26524'}, {'id': 'R_USA_OUT', 'pass': True, 'detail': 'bundle {"GU": 2, "MP": 4, "VI": 22} / key {"GU": 2, "MP": 4, "VI": 22}'}, {'id': 'R_USA_NO_SLICE', 'pass': True, 'detail': 'bundle {"no_hyphen_equal_to_a_hud_contract_number": 26, "no_hyphen_not_a_hud_contract_number": 212, "prefix_is_no_hud_contract_number": 289} / key {"no_hyphen_equal_to_a_hud_contract_number": 26, "no_hyphen_not_a_hud_contract_number": 212, "prefix_is_no_hud_contract_number": 289}'}, {'id': 'R_USA_RULE', 'pass': True, 'detail': 'the contract-number rule is stated as the key states it'}, {'id': 'R_CFPB_NATIONAL', 'pass': True, 'detail': 'bundle 470925 / key 470925'}, {'id': 'R_CFPB_INDEX', 'pass': True, 'detail': 'bundle "2026-12-19T12:00:00-05:00" / key "2026-12-19T12:00:00-05:00"'}, {'id': 'R_GAP_1', 'pass': True, 'detail': 'Guam, Northern Mariana Islands, U.S. Virgin Islands and American Samoa: in the national files, not yet a slice'}, {'id': 'R_GAP_2', 'pass': True, 'detail': '23 HUD Section 8 properties (23 contracts) with a blank state_code: in no slice'}, {'id': 'R_GAP_3', 'pass': True, 'detail': 'Award records no slice holds under the contract-number rule: 26 IDs equal to a contract number with no suffix, 212 with no hyphen that are no contract number, 289 whose prefix is no contract number'}, {'id': 'R_GAP_4', 'pass': True, 'detail': 'CFPB mortgage complaints outside the 52 members (territories, military addresses, blank state): national total minus the 52 slices'}, {'id': 'R_SUM_T25', 'pass': True, 'detail': 'bundle 2443 / key 2443'}, {'id': 'R_SUM_T27', 'pass': True, 'detail': 'bundle 32315 / key 32315'}, {'id': 'R_SAM_NATIONAL', 'pass': True, 'detail': 'bundle 2459 / key 2459'}, {'id': 'R_SAM_IN', 'pass': True, 'detail': 'bundle 2443 / key 2443'}, {'id': 'R_SAM_OUT', 'pass': True, 'detail': 'bundle {"GU": 1, "VI": 6} / key {"GU": 1, "VI": 6}'}, {'id': 'R_SAM_BLANK', 'pass': True, 'detail': 'bundle 9 / key 9'}, {'id': 'R_SAM_BLANK_COUNTRY', 'pass': True, 'detail': 'bundle {"CAN": 1, "PRI": 8} / key {"CAN": 1, "PRI": 8}'}, {'id': 'R_FJC_NATIONAL', 'pass': True, 'detail': 'bundle 32365 / key 32365'}, {'id': 'R_FJC_IN', 'pass': True, 'detail': 'bundle 32315 / key 32315'}, {'id': 'R_FJC_OUT', 'pass': True, 'detail': 'bundle {"GU": 11, "MP": 10, "VI": 29} / key {"GU": 11, "MP": 10, "VI": 29}'}, {'id': 'R_FJC_DOCKETS', 'pass': True, 'detail': 'bundle 31212 / key 31212'}, {'id': 'R_GAP_V06_1', 'pass': True, 'detail': "HUD exclusions outside the 52 members: GU 1, VI 6 by SAM's state, and 9 with a blank state"}, {'id': 'R_GAP_V06_2', 'pass': True, 'detail': '443 court records in districts outside the 52 members: GU 11, MP 10, VI 29'}, {'id': 'R_CHECK_T25', 'pass': True, 'detail': 'members 2443 + outside 7 + blank state 9 = national 2459 (key 2459)'}, {'id': 'R_CHECK_T27', 'pass': True, 'detail': 'members 32315 + outside districts 50 = national 32365 (key 32365)'}, {'id': 'R_GAP_V07_1', 'pass': True, 'detail': "Held for Washington only: attorney general complaints, state housing law, and Seattle's rental registrations and code records"}, {'id': 'R_GAP_V07_2', 'pass': True, 'detail': 'Held for one county only, King County, Washington: county parcels, tax accounts and sales'}, {'id': 'R_GAP_V07_3', 'pass': True, 'detail': 'Held for no state: a business registry, a manufactured-home community registry, eviction filings'}, {'id': 'R_SUM_T46', 'pass': True, 'detail': 'bundle [64, 79] / key [64, 79]'}, {'id': 'R_SUM_T47', 'pass': True, 'detail': 'bundle [1866, 0, 507] / key [1866, 0, 507]'}, {'id': 'R_NAMES_LAYER', 'pass': True, 'detail': 'pinned members whose manifest has no names layer resting on the rule document: []'}, {'id': 'R_MEMBERS_T46_T47', 'pass': True, 'detail': 'bundle [64, 79, 1866, 0, 507] / key [64, 79, 1866, 0, 507]'}, {'id': 'R_T46_OUT', 'pass': True, 'detail': 'outside the members, owner side / agent side: bundle {"(blank)": [0, 0], "GU": [0, 0], "MP": [0, 0], "VI": [0, 0]} / key {"GU": [0, 0], "MP": [0, 0], "VI": [0, 0]}; a state the key does not list must hold none: {}'}, {'id': 'R_IND_NATIONAL', 'pass': True, 'detail': 'bundle [1876, {"GU": 1, "VI": 3}, 6] / key [1876, {"GU": 1, "VI": 3}, 6]'}, {'id': 'R_CHECK_T47', 'pass': True, 'detail': 'named 1866 + held back 0 + outside 4 + no state 6 = national 1876 (key 1876)'}, {'id': 'R_GAP_V08_1', 'pass': True, 'detail': 'Held for one county and one city only (King County and Seattle, Washington): names on deed records, tax account attention lines and rental registrations'}, {'id': 'R_GAP_V08_2', 'pass': True, 'detail': 'Held for no state: board members and officers'}, {'id': 'R_GAP_V08_3', 'pass': True, 'detail': 'No person is matched across files'}, {'id': 'R_SYN_V08', 'pass': True, 'detail': 'synopsis has the section People the records name; phrases the key requires, missing: []'}, {'id': 'R_OLD_LINE_GONE_V08', 'pass': True, 'detail': 'the earlier line that said excluded people are counted, never named, is not in any report'}, {'id': 'R_RULEDOC', 'pass': True, 'detail': 'the names rule document is among the sealed documents by its fingerprint (3ae9f6222868), as a decision_record'}, {'id': 'R_NO_T48', 'pass': True, 'detail': 'admin-only court-defendant values printed as a number in the reports, totals or gaps: 0; totals that carry them: []'}, {'id': 'R_CARRY_V08', 'pass': True, 'detail': "totals of the superseded roll-up U01 to U11; changed here: []; added here: ['U12', 'U13']"}, {'id': 'R_CHECK_T01', 'pass': True, 'detail': 'members 23573 + outside 48 = national 23621 (key 23621)'}, {'id': 'R_PINS_COUNT', 'pass': True, 'detail': '52 pins; key 52 members'}, {'id': 'R_PINS_SEALS', 'pass': True, 'detail': 'every pinned seal equals the member folder seal; differ: []'}, {'id': 'R_WA_EDITION', 'pass': True, 'detail': 'Washington pinned a704789081346b3e9a14275d5c17126a9a38a9c496cc8b0f518efa5b9cd60a9e; the key pins a704789081346b3e9a14275d5c17126a9a38a9c496cc8b0f518efa5b9cd60a9e (wa-housing-2026-12-v7)'}, {'id': 'R_SUPERSEDES', 'pass': True, 'detail': "manifest supersedes 'us-housing-federal-2026-12-v4 (seal 162c7bfb62ce627c7ce55a0f5ed4e216fa3125835d4dc6d9070eef6d06b45c05)'; key 'us-housing-federal-2026-12-v4 (seal 162c7bfb62ce627c7ce55a0f5ed4e216fa3125835d4dc6d9070eef6d06b45c05)'"}, {'id': 'R_PINS_FOLDERS', 'pass': True, 'detail': "pinned folders equal the key's (slices, Washington wa-housing-2026-12-v7); differ: []"}, {'id': 'R_KEY_NAMED', 'pass': True, 'detail': "manifest answer_key 'export.key.us-housing-federal-slices-2026-12 v0.9'"}, {'id': 'R_NO_ROWS', 'pass': True, 'detail': '0 records, 0 findings (the roll-up carries none)'}, {'id': 'R_SYN', 'pass': True, 'detail': 'report/00-synopsis.md opens the roll-up with scope, sources, method, numbers and what the files cannot show'}, {'id': 'R_NOT_SAID_V07', 'pass': True, 'detail': 'wordings the key retires, found anywhere in the reports, the manifest or the data files: []'}, {'id': 'R_SYN_V07', 'pass': True, 'detail': 'synopsis phrases the key requires, missing: []'}, {'id': 'R_COUNTY_HELD_V07', 'pass': True, 'detail': "key [('King County, Washington', '53033')]; Washington's manifest county_layer ('King County, Washington', '53033'); named in the synopsis and in a gap"}, {'id': 'R_NO_STATEWIDE_CLAIM_V07', 'pass': True, 'detail': '427 sentences of the reports and gap texts read; sentences that name those records without saying one county only, no state or not: []'}, {'id': 'R_NX18', 'pass': True, 'detail': "never '13,402'; never scores 'boosted'"}, {'id': 'R_NO_ID_0_V09', 'pass': True, 'detail': 'lines that name participant ID 0: []; roll-up totals resting on T04 or T05: 0; members whose T04 or T05 does not say how many properties have none listed: []'}, {'id': 'R_NO_RANK', 'pass': True, 'detail': 'lines that rank: []'}, {'id': 'R_PRIVACY', 'pass': True, 'detail': 'privacy field names carried: [] (121 field names read across every data file and the manifest)'}, {'id': 'R_NO_PEOPLE', 'pass': True, 'detail': '2459 HUD exclusion rows read; SAM Numbers found 0; individuals named 0 (names not printed)'}, {'id': 'R_BLOCKED', 'pass': True, 'detail': '84 screened names; found 0'}] (key v0.9) | — |
| bundles/wa-housing-2026-12-v5 | `547bc3f23415733f…` | `wa-housing-2026-…` | 62 | 174/174 (key v0.6) | source_not_reached:county_assessor_parcels, source_refuses_scripted_read |
| bundles/wa-housing-2026-12-v7 | `a704789081346b3e…` | `wa-housing-2026-…` | 63 | 208/208 (key v0.9) | source_not_reached:county_assessor_parcels, source_refuses_scripted_read |
| bundles/wa-housing-2026-12-v6 | `a79a0cf7e2144237…` | `wa-housing-2026-…` | 63 | 205/205 (key v0.8) | source_not_reached:county_assessor_parcels, source_refuses_scripted_read |
| bundles/al-mental-health-federal-cms-2026q3-v10 | `10dff8cfd15fb6fc…` | `al-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/ak-mental-health-federal-cms-2026q3-v10 | `2a7b7699fb5a6fb3…` | `ak-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/az-mental-health-federal-cms-2026q3-v10 | `6a93f007da8bfde3…` | `az-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/ar-mental-health-federal-cms-2026q3-v10 | `3983a9b73160b82c…` | `ar-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/ca-mental-health-federal-cms-2026q3-v10 | `5dab2790dd59249c…` | `ca-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/co-mental-health-federal-cms-2026q3-v10 | `9c8c4e1c90c59856…` | `co-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/ct-mental-health-federal-cms-2026q3-v10 | `df1e20fcfc53b0b7…` | `ct-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/de-mental-health-federal-cms-2026q3-v10 | `ad893da9de7120f6…` | `de-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/dc-mental-health-federal-cms-2026q3-v10 | `286013183ae563c5…` | `dc-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/fl-mental-health-federal-cms-2026q3-v10 | `6b18933b3202a7db…` | `fl-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/ga-mental-health-federal-cms-2026q3-v10 | `be4ce6f0fe4113b7…` | `ga-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/hi-mental-health-federal-cms-2026q3-v10 | `98cef696510c6960…` | `hi-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/id-mental-health-federal-cms-2026q3-v10 | `3499104f397de589…` | `id-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/il-mental-health-federal-cms-2026q3-v10 | `b77714a30733990d…` | `il-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/in-mental-health-federal-cms-2026q3-v10 | `8cef878b09cd6c41…` | `in-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/ia-mental-health-federal-cms-2026q3-v10 | `47e16f813a33b99e…` | `ia-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/ks-mental-health-federal-cms-2026q3-v10 | `57eb9dac19f7ed50…` | `ks-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/ky-mental-health-federal-cms-2026q3-v10 | `5bf7187d78c699bb…` | `ky-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/la-mental-health-federal-cms-2026q3-v10 | `9116aa9cf49be707…` | `la-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/me-mental-health-federal-cms-2026q3-v10 | `b674e525119b6430…` | `me-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/md-mental-health-federal-cms-2026q3-v10 | `4558901469b9b222…` | `md-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/ma-mental-health-federal-cms-2026q3-v10 | `1f397b0b4d5c39d4…` | `ma-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/mi-mental-health-federal-cms-2026q3-v10 | `48d33608ad4a2b37…` | `mi-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/mn-mental-health-federal-cms-2026q3-v10 | `15093b064c1a4fb1…` | `mn-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/ms-mental-health-federal-cms-2026q3-v10 | `1659c5a734d2d9e3…` | `ms-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/mo-mental-health-federal-cms-2026q3-v10 | `b6d9c044433ccab1…` | `mo-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/mt-mental-health-federal-cms-2026q3-v10 | `aa81531dd22b96bf…` | `mt-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/ne-mental-health-federal-cms-2026q3-v10 | `8fb170fcf0a30f6b…` | `ne-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/nv-mental-health-federal-cms-2026q3-v10 | `9f4d69292a6f9756…` | `nv-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/nh-mental-health-federal-cms-2026q3-v10 | `139c1eb5a459b1e2…` | `nh-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/nj-mental-health-federal-cms-2026q3-v10 | `80634da5f3ee2ee2…` | `nj-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/nm-mental-health-federal-cms-2026q3-v10 | `5ed4ceb7442d5b14…` | `nm-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/ny-mental-health-federal-cms-2026q3-v10 | `bfc72c83e015900e…` | `ny-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/nc-mental-health-federal-cms-2026q3-v10 | `16e6f1769fe70b81…` | `nc-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/nd-mental-health-federal-cms-2026q3-v10 | `5565221f79839631…` | `nd-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/oh-mental-health-federal-cms-2026q3-v10 | `03611caa9962ef8d…` | `oh-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/ok-mental-health-federal-cms-2026q3-v10 | `3913a6c3eb2a9ee6…` | `ok-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/or-mental-health-federal-cms-2026q3-v10 | `2a0533a2be5b7c5b…` | `or-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/pa-mental-health-federal-cms-2026q3-v10 | `056c45b6e45552f0…` | `pa-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/pr-mental-health-federal-cms-2026q3-v10 | `80130c51d77957fc…` | `pr-mental-health…` | 17 | 86/86 (key v0.13) | — |
| bundles/ri-mental-health-federal-cms-2026q3-v10 | `7290289d50b8e1e8…` | `ri-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/sc-mental-health-federal-cms-2026q3-v10 | `3e4cf0fd1f212c02…` | `sc-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/sd-mental-health-federal-cms-2026q3-v10 | `1c11dcbc45782627…` | `sd-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/tn-mental-health-federal-cms-2026q3-v10 | `8c828cee6b415181…` | `tn-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/tx-mental-health-federal-cms-2026q3-v10 | `1ac4d0ae3ec25b5b…` | `tx-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/us-mental-health-federal-cms-2026q3-v10 | `9755e61ecaaf6ba2…` | `us-mental-health…` | 66 | 23/23 (key v0.13) | — |
| bundles/ut-mental-health-federal-cms-2026q3-v10 | `45a60d4b0e72e2b2…` | `ut-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/vt-mental-health-federal-cms-2026q3-v10 | `6fd2593bf0f737f6…` | `vt-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/va-mental-health-federal-cms-2026q3-v10 | `29a2ca3b2df1adbc…` | `va-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/wa-mental-health-facilities-cms-2026q3-v20 | `779874160e9bd229…` | `wa-mental-health…` | 144 | 269/269 (key v0.25) | upstream_field_stale:acrdtn_exprtn_dt |
| bundles/wa-mental-health-federal-cms-2026q3-v10 | `3081579ea6139d02…` | `wa-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/wv-mental-health-federal-cms-2026q3-v10 | `ac86d8ae91246fff…` | `wv-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/wi-mental-health-federal-cms-2026q3-v10 | `30602e6c6b8a1779…` | `wi-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/wy-mental-health-federal-cms-2026q3-v10 | `2c7f5a638ae91b25…` | `wy-mental-health…` | 19 | 91/91 (key v0.13) | — |
| bundles/ak-epa-water-2026-12-v1 | `c7bfb49850a53f95…` | — | 25 | — | — |
| bundles/ak-epa-water-2026-12-v2 | `7bb6830034313a0b…` | — | 32 | — | — |
| bundles/ak-pharmacy-lane-2026-12-v1 | `d7c2cf6d24734fc0…` | — | 21 | 34/34 (key v0.2) | — |
| bundles/ak-pharmacy-lane-2026-12-v2 | `5396c355f38e9e7a…` | `d7c2cf6d24734fc0…` | 25 | 68/68 (key v0.5) | — |
| bundles/al-epa-water-2026-12-v1 | `6b6e58fff05b0ee2…` | — | 25 | — | — |
| bundles/al-epa-water-2026-12-v2 | `962622f1f9a3f892…` | — | 32 | — | — |
| bundles/al-pharmacy-lane-2026-12-v1 | `56a056ada463a855…` | — | 21 | 34/34 (key v0.2) | — |
| bundles/al-pharmacy-lane-2026-12-v2 | `07a050b0cb450dcb…` | `56a056ada463a855…` | 25 | 68/68 (key v0.5) | — |
| bundles/ar-epa-water-2026-12-v1 | `090fdcd32d8d833b…` | — | 25 | — | — |
| bundles/ar-epa-water-2026-12-v2 | `726671436a2b33e8…` | — | 32 | — | — |
| bundles/ar-pharmacy-lane-2026-12-v1 | `6ac149779ccee4c7…` | — | 21 | 34/34 (key v0.2) | — |
| bundles/ar-pharmacy-lane-2026-12-v2 | `77298d3acc8a50db…` | `6ac149779ccee4c7…` | 25 | 68/68 (key v0.5) | — |
| bundles/as-epa-water-2026-12-v1 | `ee11bf2111f2e8e4…` | — | 25 | — | — |
| bundles/as-epa-water-2026-12-v2 | `9745b3ec2e150e03…` | — | 32 | — | — |
| bundles/az-epa-water-2026-12-v1 | `5735a96da2ad6c47…` | — | 25 | — | — |
| bundles/az-epa-water-2026-12-v2 | `75ccfeb353e6950d…` | — | 32 | — | — |
| bundles/az-pharmacy-lane-2026-12-v1 | `54c5d32fdb777206…` | — | 21 | 34/34 (key v0.2) | hospital_statement_held |
| bundles/az-pharmacy-lane-2026-12-v2 | `351a3857f9652007…` | `54c5d32fdb777206…` | 25 | 68/68 (key v0.5) | hospital_statement_held |
| bundles/ca-epa-water-2026-12-v1 | `b20d7167ca626fd6…` | — | 25 | — | — |
| bundles/ca-epa-water-2026-12-v2 | `84fc7f60c1453fd7…` | — | 32 | — | — |
| bundles/ca-pharmacy-lane-2026-12-v1 | `2a77e178371746af…` | — | 21 | 34/34 (key v0.2) | hospital_statement_held, nh_statement_held |
| bundles/ca-pharmacy-lane-2026-12-v2 | `79a6ac5dc3bc9dd4…` | `2a77e178371746af…` | 25 | 68/68 (key v0.5) | hospital_statement_held, nh_statement_held |
| bundles/co-epa-water-2026-12-v1 | `296927c9bdca461a…` | — | 25 | — | — |
| bundles/co-epa-water-2026-12-v2 | `dd6f0f6c962b03f9…` | — | 32 | — | — |
| bundles/co-pharmacy-lane-2026-12-v1 | `76daf17e98931afe…` | — | 21 | 34/34 (key v0.2) | — |
| bundles/co-pharmacy-lane-2026-12-v2 | `285b732c458ee7cb…` | `76daf17e98931afe…` | 25 | 68/68 (key v0.5) | — |
| bundles/ct-epa-water-2026-12-v1 | `b44bfb947d1945d1…` | — | 25 | — | — |
| bundles/ct-epa-water-2026-12-v2 | `e6ef5de6a2c9f894…` | — | 32 | — | — |
| bundles/ct-pharmacy-lane-2026-12-v1 | `a22178bd5da9ad65…` | — | 21 | 34/34 (key v0.2) | — |
| bundles/ct-pharmacy-lane-2026-12-v2 | `3ada2f85f956c868…` | `a22178bd5da9ad65…` | 25 | 68/68 (key v0.5) | — |
| bundles/dc-epa-water-2026-12-v1 | `3affca4983bd3090…` | — | 25 | — | — |
| bundles/dc-epa-water-2026-12-v2 | `711a197e9b2619c3…` | — | 32 | — | — |
| bundles/dc-pharmacy-lane-2026-12-v1 | `79407a1381883687…` | — | 21 | 34/34 (key v0.2) | — |
| bundles/dc-pharmacy-lane-2026-12-v2 | `3da5aed3f3c48e59…` | `79407a1381883687…` | 25 | 68/68 (key v0.5) | — |
| bundles/de-epa-water-2026-12-v1 | `4a338f516de65c07…` | — | 25 | — | — |
| bundles/de-epa-water-2026-12-v2 | `a125ec10202bff6f…` | — | 32 | — | — |
| bundles/de-pharmacy-lane-2026-12-v1 | `c181253cf60b3a29…` | — | 21 | 34/34 (key v0.2) | nh_statement_held |
| bundles/de-pharmacy-lane-2026-12-v2 | `c558cc42bfe363aa…` | `c181253cf60b3a29…` | 25 | 68/68 (key v0.5) | nh_statement_held |
| bundles/fl-epa-water-2026-12-v1 | `ee680d19469c6f13…` | — | 25 | — | — |
| bundles/fl-epa-water-2026-12-v2 | `269ae5dda80746e1…` | — | 32 | — | — |
| bundles/fl-pharmacy-lane-2026-12-v1 | `9d671055befb5374…` | — | 21 | 34/34 (key v0.2) | hospital_statement_held, nh_statement_held |
| bundles/fl-pharmacy-lane-2026-12-v2 | `52a783ddf827a519…` | `9d671055befb5374…` | 25 | 68/68 (key v0.5) | hospital_statement_held, nh_statement_held |
| bundles/ga-epa-water-2026-12-v1 | `3e0d48ba47dcae00…` | — | 25 | — | — |
| bundles/ga-epa-water-2026-12-v2 | `b39c9f5607955c52…` | — | 32 | — | — |
| bundles/ga-pharmacy-lane-2026-12-v1 | `c1efed1fba52c48e…` | — | 21 | 34/34 (key v0.2) | — |
| bundles/ga-pharmacy-lane-2026-12-v2 | `85f53c0be5d7ba17…` | `c1efed1fba52c48e…` | 25 | 68/68 (key v0.5) | — |
| bundles/gu-epa-water-2026-12-v1 | `0d7bfe8a590034c9…` | — | 25 | — | — |
| bundles/gu-epa-water-2026-12-v2 | `e569945a1ee2f9ba…` | — | 32 | — | — |
| bundles/gu-pharmacy-lane-2026-12-v1 | `3b7756b3b3cc4204…` | — | 21 | 34/34 (key v0.2) | — |
| bundles/gu-pharmacy-lane-2026-12-v2 | `2ab0940be8573a0a…` | `3b7756b3b3cc4204…` | 25 | 68/68 (key v0.5) | — |
| bundles/hi-epa-water-2026-12-v1 | `f794416514ad5cec…` | — | 25 | — | — |
| bundles/hi-epa-water-2026-12-v2 | `ed82c47b439e9d82…` | — | 32 | — | — |
| bundles/hi-pharmacy-lane-2026-12-v1 | `290ef7c6691e2c03…` | — | 21 | 34/34 (key v0.2) | — |
| bundles/hi-pharmacy-lane-2026-12-v2 | `965e997eb045f17e…` | `290ef7c6691e2c03…` | 25 | 68/68 (key v0.5) | — |
| bundles/ia-epa-water-2026-12-v1 | `011bc900b4432e68…` | — | 25 | — | — |
| bundles/ia-epa-water-2026-12-v2 | `568473766903b47b…` | — | 32 | — | — |
| bundles/ia-pharmacy-lane-2026-12-v1 | `3302bf6db736090a…` | — | 21 | 34/34 (key v0.2) | hospital_statement_held, nh_statement_held |
| bundles/ia-pharmacy-lane-2026-12-v2 | `af1375ecba9c6e17…` | `3302bf6db736090a…` | 25 | 68/68 (key v0.5) | hospital_statement_held, nh_statement_held |
| bundles/id-epa-water-2026-12-v1 | `013c556376f3af15…` | — | 25 | — | — |
| bundles/id-epa-water-2026-12-v2 | `89d0e3dd9e0698e5…` | — | 32 | — | — |
| bundles/id-pharmacy-lane-2026-12-v1 | `d8948ad8bb5fcf5d…` | — | 21 | 34/34 (key v0.2) | — |
| bundles/id-pharmacy-lane-2026-12-v2 | `9d36fdfc8144ade0…` | `d8948ad8bb5fcf5d…` | 25 | 68/68 (key v0.5) | — |
| bundles/il-epa-water-2026-12-v1 | `c08d0b0bd8a8df5d…` | — | 25 | — | — |
| bundles/il-epa-water-2026-12-v2 | `0e47e278f29130cf…` | — | 32 | — | — |
| bundles/il-pharmacy-lane-2026-12-v1 | `65c7624cb80e4524…` | — | 21 | 34/34 (key v0.2) | nh_statement_held |
| bundles/il-pharmacy-lane-2026-12-v2 | `b013486d74eeaff4…` | `65c7624cb80e4524…` | 25 | 68/68 (key v0.5) | nh_statement_held |
| bundles/in-epa-water-2026-12-v1 | `770e2fc359e55c0d…` | — | 25 | — | — |
| bundles/in-epa-water-2026-12-v2 | `096e0f1e52188fc3…` | — | 32 | — | — |
| bundles/in-pharmacy-lane-2026-12-v1 | `ac4ab94ab7f24cbf…` | — | 21 | 34/34 (key v0.2) | nh_statement_held |
| bundles/in-pharmacy-lane-2026-12-v2 | `353b67dc26033c3a…` | `ac4ab94ab7f24cbf…` | 25 | 68/68 (key v0.5) | nh_statement_held |
| bundles/ks-epa-water-2026-12-v1 | `b7a7276ab27e0a7e…` | — | 25 | — | — |
| bundles/ks-epa-water-2026-12-v2 | `9ebe615b4fa1c8de…` | — | 32 | — | — |
| bundles/ks-pharmacy-lane-2026-12-v1 | `7fe2d40cf0827718…` | — | 21 | 34/34 (key v0.2) | — |
| bundles/ks-pharmacy-lane-2026-12-v2 | `f5f7dcb07cb8a71b…` | `7fe2d40cf0827718…` | 25 | 68/68 (key v0.5) | — |
| bundles/ky-epa-water-2026-12-v1 | `2286b35a277c80ad…` | — | 25 | — | — |
| bundles/ky-epa-water-2026-12-v2 | `891232cacfb31a6c…` | — | 32 | — | — |
| bundles/ky-pharmacy-lane-2026-12-v1 | `63af09e4629a00e9…` | — | 21 | 34/34 (key v0.2) | nh_statement_held |
| bundles/ky-pharmacy-lane-2026-12-v2 | `7c161b8a89adcbb7…` | `63af09e4629a00e9…` | 25 | 68/68 (key v0.5) | nh_statement_held |
| bundles/la-epa-water-2026-12-v1 | `d33285468131c275…` | — | 25 | — | — |
| bundles/la-epa-water-2026-12-v2 | `7c2c62f595299cd3…` | — | 32 | — | — |
| bundles/la-pharmacy-lane-2026-12-v1 | `38815caed6a3a246…` | — | 21 | 34/34 (key v0.2) | hospital_statement_held |
| bundles/la-pharmacy-lane-2026-12-v2 | `d295199ca1f06390…` | `38815caed6a3a246…` | 25 | 68/68 (key v0.5) | hospital_statement_held |
| bundles/ma-epa-water-2026-12-v1 | `7874443099570bba…` | — | 25 | — | — |
| bundles/ma-epa-water-2026-12-v2 | `f919956886e35db3…` | — | 32 | — | — |
| bundles/ma-pharmacy-lane-2026-12-v1 | `70a31c955548fd2d…` | — | 21 | 34/34 (key v0.2) | — |
| bundles/ma-pharmacy-lane-2026-12-v2 | `2a5692e1d0d3df8e…` | `70a31c955548fd2d…` | 25 | 68/68 (key v0.5) | — |
| bundles/md-epa-water-2026-12-v1 | `b02e0f19c21d5090…` | — | 25 | — | — |
| bundles/md-epa-water-2026-12-v2 | `505c53154984d8e8…` | — | 32 | — | — |
| bundles/md-pharmacy-lane-2026-12-v1 | `74ce3aa255b1d0c6…` | — | 21 | 34/34 (key v0.2) | — |
| bundles/md-pharmacy-lane-2026-12-v2 | `06c5627dca206a50…` | `74ce3aa255b1d0c6…` | 25 | 68/68 (key v0.5) | — |
| bundles/me-epa-water-2026-12-v1 | `86686fb509a99bac…` | — | 25 | — | — |
| bundles/me-epa-water-2026-12-v2 | `655f3359c761c7da…` | — | 32 | — | — |
| bundles/me-pharmacy-lane-2026-12-v1 | `dd2921cab56608a0…` | — | 21 | 34/34 (key v0.2) | hospital_statement_held |
| bundles/me-pharmacy-lane-2026-12-v2 | `03488d5003e94359…` | `dd2921cab56608a0…` | 25 | 68/68 (key v0.5) | hospital_statement_held |
| bundles/mi-epa-water-2026-12-v1 | `53eb65ab9e21869f…` | — | 25 | — | — |
| bundles/mi-epa-water-2026-12-v2 | `326e05b96e02f205…` | — | 32 | — | — |
| bundles/mi-pharmacy-lane-2026-12-v1 | `34fe108ca7d1f2cb…` | — | 21 | 34/34 (key v0.2) | nh_statement_held |
| bundles/mi-pharmacy-lane-2026-12-v2 | `fc26d019771b352c…` | `34fe108ca7d1f2cb…` | 25 | 68/68 (key v0.5) | nh_statement_held |
| bundles/mn-epa-water-2026-12-v1 | `c7416a5bfbefce41…` | — | 25 | — | — |
| bundles/mn-epa-water-2026-12-v2 | `58cea98a14ff5a75…` | — | 32 | — | — |
| bundles/mn-pharmacy-lane-2026-12-v1 | `44ca5b184541f518…` | — | 21 | 34/34 (key v0.2) | hospital_statement_held, nh_statement_held |
| bundles/mn-pharmacy-lane-2026-12-v2 | `7b36725698efdfad…` | `44ca5b184541f518…` | 25 | 68/68 (key v0.5) | hospital_statement_held, nh_statement_held |
| bundles/mo-epa-water-2026-12-v1 | `5b5bfb7eb03a1ea2…` | — | 25 | — | — |
| bundles/mo-epa-water-2026-12-v2 | `76d6f998a5429709…` | — | 32 | — | — |
| bundles/mo-pharmacy-lane-2026-12-v1 | `b6425cb66536c700…` | — | 21 | 34/34 (key v0.2) | — |
| bundles/mo-pharmacy-lane-2026-12-v2 | `bfe10a883786c2c6…` | `b6425cb66536c700…` | 25 | 68/68 (key v0.5) | — |
| bundles/mp-epa-water-2026-12-v1 | `4a7e4a6426f7dfe2…` | — | 25 | — | — |
| bundles/mp-epa-water-2026-12-v2 | `6acc503c96804bcc…` | — | 32 | — | — |
| bundles/ms-epa-water-2026-12-v1 | `6b9854fe8b9c1156…` | — | 25 | — | — |
| bundles/ms-epa-water-2026-12-v2 | `144910d7e72c6175…` | — | 32 | — | — |
| bundles/ms-pharmacy-lane-2026-12-v1 | `93b363df3db4eeb0…` | — | 21 | 34/34 (key v0.2) | — |
| bundles/ms-pharmacy-lane-2026-12-v2 | `6dcfa4e443a3a1b2…` | `93b363df3db4eeb0…` | 25 | 68/68 (key v0.5) | — |
| bundles/mt-epa-water-2026-12-v1 | `67f685f3868d3d66…` | — | 25 | — | — |
| bundles/mt-epa-water-2026-12-v2 | `96e2ac40cdc8f2ec…` | — | 32 | — | — |
| bundles/mt-pharmacy-lane-2026-12-v1 | `cfdec4e000f96d93…` | — | 21 | 34/34 (key v0.2) | hospital_statement_held |
| bundles/mt-pharmacy-lane-2026-12-v2 | `ed3d7883580ae0b4…` | `cfdec4e000f96d93…` | 25 | 68/68 (key v0.5) | hospital_statement_held |
| bundles/nc-epa-water-2026-12-v1 | `12ff013367ebc0cf…` | — | 25 | — | — |
| bundles/nc-epa-water-2026-12-v2 | `28c368b3d43e95d6…` | — | 32 | — | — |
| bundles/nc-pharmacy-lane-2026-12-v1 | `a8ff487638ea76d6…` | — | 21 | 34/34 (key v0.2) | — |
| bundles/nc-pharmacy-lane-2026-12-v2 | `61ee0904933bc935…` | `a8ff487638ea76d6…` | 25 | 68/68 (key v0.5) | — |
| bundles/nd-epa-water-2026-12-v1 | `72283b33f6e0b8b6…` | — | 25 | — | — |
| bundles/nd-epa-water-2026-12-v2 | `d81708991cd8db70…` | — | 32 | — | — |
| bundles/nd-pharmacy-lane-2026-12-v1 | `931e92bf5c6be407…` | — | 21 | 34/34 (key v0.2) | — |
| bundles/nd-pharmacy-lane-2026-12-v2 | `b3aa3a9a6346fba2…` | `931e92bf5c6be407…` | 25 | 68/68 (key v0.5) | — |
| bundles/ne-epa-water-2026-12-v1 | `0ffdcabf6454b080…` | — | 25 | — | — |
| bundles/ne-epa-water-2026-12-v2 | `46e1edfe97f5cbe9…` | — | 32 | — | — |
| bundles/ne-pharmacy-lane-2026-12-v1 | `4bd23f1f2d83a1eb…` | — | 21 | 34/34 (key v0.2) | nh_statement_held |
| bundles/ne-pharmacy-lane-2026-12-v2 | `764a536ef34b67f2…` | `4bd23f1f2d83a1eb…` | 25 | 68/68 (key v0.5) | nh_statement_held |
| bundles/nh-epa-water-2026-12-v1 | `3f510d181d4fcf55…` | — | 25 | — | — |
| bundles/nh-epa-water-2026-12-v2 | `88a3ff12774ece5a…` | — | 32 | — | — |
| bundles/nh-pharmacy-lane-2026-12-v1 | `df6dcdd3edbfcf74…` | — | 21 | 34/34 (key v0.2) | — |
| bundles/nh-pharmacy-lane-2026-12-v2 | `0d516b882d031753…` | `df6dcdd3edbfcf74…` | 25 | 68/68 (key v0.5) | — |
| bundles/nj-epa-water-2026-12-v1 | `47d86f5ae0e0961d…` | — | 25 | — | — |
| bundles/nj-epa-water-2026-12-v2 | `75f282f76c380e7d…` | — | 32 | — | — |
| bundles/nj-pharmacy-lane-2026-12-v1 | `909f8d042866fafc…` | — | 21 | 34/34 (key v0.2) | — |
| bundles/nj-pharmacy-lane-2026-12-v2 | `cbb6ace879dca9f4…` | `909f8d042866fafc…` | 25 | 68/68 (key v0.5) | — |
| bundles/nm-epa-water-2026-12-v1 | `d2a54badb2d07b10…` | — | 25 | — | — |
| bundles/nm-epa-water-2026-12-v2 | `28d6ee02f9246429…` | — | 32 | — | — |
| bundles/nm-pharmacy-lane-2026-12-v1 | `9b6b81ddd7ac235a…` | — | 21 | 34/34 (key v0.2) | — |
| bundles/nm-pharmacy-lane-2026-12-v2 | `f91eb03ee75b781d…` | `9b6b81ddd7ac235a…` | 25 | 68/68 (key v0.5) | — |
| bundles/nn-epa-water-2026-12-v1 | `247bf5c0749c0b77…` | — | 25 | — | — |
| bundles/nn-epa-water-2026-12-v2 | `9b4a42592254ea53…` | — | 32 | — | — |
| bundles/nv-epa-water-2026-12-v1 | `10928db147330455…` | — | 25 | — | — |
| bundles/nv-epa-water-2026-12-v2 | `7e595adda4b4e5f5…` | — | 32 | — | — |
| bundles/nv-pharmacy-lane-2026-12-v1 | `2c19107fc19718c2…` | — | 21 | 34/34 (key v0.2) | nh_statement_held |
| bundles/nv-pharmacy-lane-2026-12-v2 | `eb67a17d881eadb1…` | `2c19107fc19718c2…` | 25 | 68/68 (key v0.5) | nh_statement_held |
| bundles/ny-epa-water-2026-12-v1 | `2d096f5e315d18aa…` | — | 25 | — | — |
| bundles/ny-epa-water-2026-12-v2 | `95157e78b1f87b32…` | — | 32 | — | — |
| bundles/ny-pharmacy-lane-2026-12-v1 | `84ff4c952c06c60f…` | — | 21 | 34/34 (key v0.2) | hospital_statement_held |
| bundles/ny-pharmacy-lane-2026-12-v2 | `a241b5606d9ce6ad…` | `84ff4c952c06c60f…` | 25 | 68/68 (key v0.5) | hospital_statement_held |
| bundles/oh-epa-water-2026-12-v1 | `c1f58b1e80738c7d…` | — | 25 | — | — |
| bundles/oh-epa-water-2026-12-v2 | `688d4778a3570918…` | — | 32 | — | — |
| bundles/oh-pharmacy-lane-2026-12-v1 | `a860ce7fae144b20…` | — | 21 | 34/34 (key v0.2) | nh_statement_held |
| bundles/oh-pharmacy-lane-2026-12-v2 | `f56a8749db551ac2…` | `a860ce7fae144b20…` | 25 | 68/68 (key v0.5) | nh_statement_held |
| bundles/ok-epa-water-2026-12-v1 | `84f5f8a4c33f149f…` | — | 25 | — | — |
| bundles/ok-epa-water-2026-12-v2 | `02be972a7ad2740c…` | — | 32 | — | — |
| bundles/ok-pharmacy-lane-2026-12-v1 | `03580dec54d9d709…` | — | 21 | 34/34 (key v0.2) | hospital_statement_held, nh_statement_held |
| bundles/ok-pharmacy-lane-2026-12-v2 | `423e9d378cd0c5c7…` | `03580dec54d9d709…` | 25 | 68/68 (key v0.5) | hospital_statement_held, nh_statement_held |
| bundles/or-epa-water-2026-12-v1 | `a3e9e0430ec796ef…` | — | 25 | — | — |
| bundles/or-epa-water-2026-12-v2 | `80ca5126ef7c7184…` | — | 32 | — | — |
| bundles/or-pharmacy-lane-2026-12-v1 | `0c14cc5320acd209…` | — | 21 | 34/34 (key v0.2) | — |
| bundles/or-pharmacy-lane-2026-12-v2 | `0619ab56caa88a8d…` | `0c14cc5320acd209…` | 25 | 68/68 (key v0.5) | — |
| bundles/pa-epa-water-2026-12-v1 | `cf23e96977db5f7b…` | — | 25 | — | — |
| bundles/pa-epa-water-2026-12-v2 | `7e3c2d43d861a661…` | — | 32 | — | — |
| bundles/pa-pharmacy-lane-2026-12-v1 | `54da5cc78c284ace…` | — | 21 | 34/34 (key v0.2) | — |
| bundles/pa-pharmacy-lane-2026-12-v2 | `91beb07210452c59…` | `54da5cc78c284ace…` | 25 | 68/68 (key v0.5) | — |
| bundles/pr-epa-water-2026-12-v1 | `26ab59e8df90cd95…` | — | 25 | — | — |
| bundles/pr-epa-water-2026-12-v2 | `c3632befe81cde7a…` | — | 32 | — | — |
| bundles/pr-pharmacy-lane-2026-12-v1 | `cfb6e16e926ce47a…` | — | 21 | 34/34 (key v0.2) | — |
| bundles/pr-pharmacy-lane-2026-12-v2 | `531e867001f18c7f…` | `cfb6e16e926ce47a…` | 25 | 68/68 (key v0.5) | — |
| bundles/ri-epa-water-2026-12-v1 | `bdda918139bd7ffa…` | — | 25 | — | — |
| bundles/ri-epa-water-2026-12-v2 | `859ac9fb026d777f…` | — | 32 | — | — |
| bundles/ri-pharmacy-lane-2026-12-v1 | `45cb1413b34174f3…` | — | 21 | 34/34 (key v0.2) | — |
| bundles/ri-pharmacy-lane-2026-12-v2 | `5cd7b83cae6b2cf9…` | `45cb1413b34174f3…` | 25 | 68/68 (key v0.5) | — |
| bundles/sc-epa-water-2026-12-v1 | `919e8e373146cd7d…` | — | 25 | — | — |
| bundles/sc-epa-water-2026-12-v2 | `11bae1b8b0245408…` | — | 32 | — | — |
| bundles/sc-pharmacy-lane-2026-12-v1 | `c4ff4362b0a50923…` | — | 21 | 34/34 (key v0.2) | nh_statement_held |
| bundles/sc-pharmacy-lane-2026-12-v2 | `d3616abc8f5118b2…` | `c4ff4362b0a50923…` | 25 | 68/68 (key v0.5) | nh_statement_held |
| bundles/sd-epa-water-2026-12-v1 | `096d8bb024d4f5ae…` | — | 25 | — | — |
| bundles/sd-epa-water-2026-12-v2 | `19bbbcafb850f3b7…` | — | 32 | — | — |
| bundles/sd-pharmacy-lane-2026-12-v1 | `49fa459a0a7cb7df…` | — | 21 | 34/34 (key v0.2) | — |
| bundles/sd-pharmacy-lane-2026-12-v2 | `bbfca43a83e4d63e…` | `49fa459a0a7cb7df…` | 25 | 68/68 (key v0.5) | — |
| bundles/tn-epa-water-2026-12-v1 | `f99cfc8bbf1cc7fe…` | — | 25 | — | — |
| bundles/tn-epa-water-2026-12-v2 | `ab982b9b2363a80d…` | — | 32 | — | — |
| bundles/tn-pharmacy-lane-2026-12-v1 | `f91b97e270e4810a…` | — | 21 | 34/34 (key v0.2) | hospital_statement_held |
| bundles/tn-pharmacy-lane-2026-12-v2 | `2b10c8289b82d970…` | `f91b97e270e4810a…` | 25 | 68/68 (key v0.5) | hospital_statement_held |
| bundles/tx-epa-water-2026-12-v1 | `0b3d3090822e79ca…` | — | 25 | — | — |
| bundles/tx-epa-water-2026-12-v2 | `4da85452e9ae2125…` | — | 32 | — | — |
| bundles/tx-pharmacy-lane-2026-12-v1 | `7892cb66d6c3b13c…` | — | 21 | 34/34 (key v0.2) | hospital_statement_held, nh_statement_held |
| bundles/tx-pharmacy-lane-2026-12-v2 | `4ea3e2d4cfffe7b4…` | `7892cb66d6c3b13c…` | 25 | 68/68 (key v0.5) | hospital_statement_held, nh_statement_held |
| bundles/us-epa-water-2026-12-v1 | `5d575f3011e67264…` | — | 64 | — | — |
| bundles/us-epa-water-2026-12-v2 | `63880e3d4af4d168…` | — | 66 | — | — |
| bundles/us-pharmacy-lane-2026-12-v1 | `3ce26c4ab3cf748a…` | — | 64 | 16/16 (key v0.3) | — |
| bundles/us-pharmacy-lane-2026-12-v2 | `7023571f98341846…` | `3ce26c4ab3cf748a…` | 70 | 30/30 (key v0.7) | — |
| bundles/ut-epa-water-2026-12-v1 | `ba39b8bb7dd51214…` | — | 25 | — | — |
| bundles/ut-epa-water-2026-12-v2 | `a63cb12aa2a96f74…` | — | 32 | — | — |
| bundles/ut-pharmacy-lane-2026-12-v1 | `acea54ac342dc819…` | — | 21 | 34/34 (key v0.2) | nh_statement_held |
| bundles/ut-pharmacy-lane-2026-12-v2 | `e7b13eb8979d543a…` | `acea54ac342dc819…` | 25 | 68/68 (key v0.5) | nh_statement_held |
| bundles/va-epa-water-2026-12-v1 | `109f0c633c1529ff…` | — | 25 | — | — |
| bundles/va-epa-water-2026-12-v2 | `200480c35c7fd70a…` | — | 32 | — | — |
| bundles/va-pharmacy-lane-2026-12-v1 | `9c6674671851f294…` | — | 21 | 34/34 (key v0.2) | — |
| bundles/va-pharmacy-lane-2026-12-v2 | `c418659cf851d476…` | `9c6674671851f294…` | 25 | 68/68 (key v0.5) | — |
| bundles/vi-epa-water-2026-12-v1 | `3b18d5df28fdb4cc…` | — | 25 | — | — |
| bundles/vi-epa-water-2026-12-v2 | `e2567def701ce6a7…` | — | 32 | — | — |
| bundles/vt-epa-water-2026-12-v1 | `5840980d67e81ef7…` | — | 25 | — | — |
| bundles/vt-epa-water-2026-12-v2 | `87b51ac2d1dc4807…` | — | 32 | — | — |
| bundles/vt-pharmacy-lane-2026-12-v1 | `b275716c70dc2e37…` | — | 21 | 34/34 (key v0.2) | — |
| bundles/vt-pharmacy-lane-2026-12-v2 | `c84b269b1002c952…` | `b275716c70dc2e37…` | 25 | 68/68 (key v0.5) | — |
| bundles/wa-epa-water-2026-12-v1 | `55755c8852e392a8…` | — | 28 | None/287 (key v0.4) | — |
| bundles/wa-epa-water-2026-12-v2 | `a06f774653ce1273…` | — | 36 | None/321 (key v0.5) | — |
| bundles/wa-epa-water-2026-12-v3 | `9280a32e6bde7dfb…` | — | 44 | — | — |
| bundles/wa-pharmacy-lane-2026-12-v2 | `1a668c3fd292a55b…` | `e0472b183690bdcb…` | 22 | 39/39 (key v0.2) | hospital_statement_held, nh_words_missing, pmp_quarter_absent |
| bundles/wa-pharmacy-lane-2026-12-v3 | `8f43d08297a4e76e…` | `1a668c3fd292a55b…` | 31 | 40/40 (key v0.2) | hospital_statement_held, pmp_quarter_absent |
| bundles/wa-pharmacy-lane-2026-12-v4 | `2fdd498c195d604e…` | `8f43d08297a4e76e…` | 35 | 74/74 (key v0.5) | hospital_statement_held, pmp_quarter_absent |
| bundles/wa-tribal-health-icwa-2026-12-v4 | `92ec34e3a0f600a8…` | `a85bdcd8f50e4782…` | 32 | 209/209 (key v0.3) | tribal_program_findings_ask_first |
| bundles/wa-tribal-health-icwa-2026-12-v5 | `d8332f7242f377eb…` | `92ec34e3a0f600a8…` | 50 | 314/314 (key v0.5) | tribal_program_findings_ask_first |
| bundles/wa-tribal-health-icwa-2026-12-v6 | `d4ead8aad59200a3…` | `d8332f7242f377eb…` | 53 | 377/377 (key v0.6) | tribal_program_findings_ask_first |
| bundles/wi-epa-water-2026-12-v1 | `c34b8b4d2a6d807d…` | — | 25 | — | — |
| bundles/wi-epa-water-2026-12-v2 | `3b29749095b33f41…` | — | 32 | — | — |
| bundles/wi-pharmacy-lane-2026-12-v1 | `739691bbcd124f09…` | — | 21 | 34/34 (key v0.2) | hospital_statement_held, nh_statement_held |
| bundles/wi-pharmacy-lane-2026-12-v2 | `bb1ea91dae34f898…` | `739691bbcd124f09…` | 25 | 68/68 (key v0.5) | hospital_statement_held, nh_statement_held |
| bundles/wv-epa-water-2026-12-v1 | `d8559deab6d382c6…` | — | 25 | — | — |
| bundles/wv-epa-water-2026-12-v2 | `6cd330ab4e3d74ff…` | — | 32 | — | — |
| bundles/wv-pharmacy-lane-2026-12-v1 | `0a763aad9d74c83d…` | — | 21 | 34/34 (key v0.2) | nh_statement_held |
| bundles/wv-pharmacy-lane-2026-12-v2 | `f1220a4ad3fe8af0…` | `0a763aad9d74c83d…` | 25 | 68/68 (key v0.5) | nh_statement_held |
| bundles/wy-epa-water-2026-12-v1 | `9e56260edd3b00a9…` | — | 25 | — | — |
| bundles/wy-epa-water-2026-12-v2 | `ef8a88b62d75d56d…` | — | 32 | — | — |
| bundles/wy-pharmacy-lane-2026-12-v1 | `729f0530ce406494…` | — | 21 | 34/34 (key v0.2) | — |
| bundles/wy-pharmacy-lane-2026-12-v2 | `923c11e31d0fa976…` | `729f0530ce406494…` | 25 | 68/68 (key v0.5) | — |
