# Company stack fixtures (real public records, filtered, never edited)

Downloaded 2026-12-10. Each fixture is a row filter of the source file;
field values are unchanged (re-written with every field quoted).

| Fixture | Source | Source file sha256 | Filter |
|---|---|---|---|
| cms/wa_snf_enrollments_2026-11-12.csv | https://data.cms.gov/sites/default/files/2026-11/f7ae8d2f-bd31-4729-b735-f47190393f15/SNF_Enrollments_2026.11.12.csv | 21f6b282b07017f2596d9c3cb84dac3eaa100bd2ec637e0d7f03510e0f0acf89 | ENROLLMENT STATE = WA (190 rows) |
| cms/wa_snf_all_owners_2026-11-12.csv | https://data.cms.gov/sites/default/files/2026-11/474b2361-b502-4ef9-8817-fff94d642bb3/SNF_All_Owners_2026.11.12.csv | 538b02368085b57139619c643ef5bad19c1c855cc6643e4a7eb2e6f098f46657 | ENROLLMENT ID in the WA enrollments (4,601 rows) |
| cms/wa_nh_penalties_nov2026.csv | https://data.cms.gov/provider-data/sites/default/files/resources/e071fabe5c22f8600fadb0e056f998b9_1795025715/NH_Penalties_Nov2026.csv | 9d739bc34b2a794880136b2ec26e5d4b3e5a408a1d273bbd2a209dac606eda20 | State = WA (238 rows) |
| cms/wa_nh_health_citations_nov2026.csv | https://data.cms.gov/provider-data/sites/default/files/resources/605fbe37c48be0436ffe91deb5749b69_1795025712/NH_HealthCitations_Nov2026.csv | 3453fd86feb6dd016a177f68978c72ec43566ec60df6ce70ca4c7ad024785b35 | State = WA and (Complaint Deficiency = Y, or CCN in 505004, 505009, 505010) (2,622 rows, 2,456 complaint) |
| cms/wa_psych_hospital_enrollments_2026-11-12.csv | https://data.cms.gov/sites/default/files/2026-11/68a679e0-ec3c-4c6f-98cf-566084547755/Hospital_Enrollments_2026.11.12.csv | d7ce302f73195b3ce6018291f3ee82af0ec026e51a3145bb9af41be8fbaa194e | CCN in the 9 active WA psychiatric hospitals of CMS POS Q3 2026 (9 rows) |
| cms/wa_psych_hospital_owner_orgs_2026-11-12.csv | https://data.cms.gov/sites/default/files/2026-11/937b8468-6c43-423e-bdd0-853e3e969020/Hospital_Owners_2026.11.12.csv | 4886fc907dd67d56d2c45057a13288b5e74a220f11cd6ba32b908a81728038f0 | ENROLLMENT ID in those 9 enrollments and TYPE - OWNER = O (41 rows; individuals left out) |
| gleif/*.json | https://api.gleif.org/api/v1/lei-records/{LEI}/{endpoint} (file name = LEI_endpoint) | golden copy 2026-12-10 | none |

Fixture sha256:

```
bf00199c8c56392e23b1058fffe0be3c5a52424ac2f5670cb9a43f9491180e87  cms/wa_snf_enrollments_2026-11-12.csv
b79414e0e95f6caf1f5996206693c262e4e6d4fdf223ec275a83c36c74025b03  cms/wa_snf_all_owners_2026-11-12.csv
281ca74fa1c49c85e7157acbc94e546d2ac48c7325c247f79458c1a113780f0e  cms/wa_nh_penalties_nov2026.csv
0cc5deec379a5fc1365bfdeb44e017718c7a98f7f4122e567ab1b740f4c3d7a9  cms/wa_nh_health_citations_nov2026.csv
6fd22c6261168633425bb13041be2a96e5688f77bc7d5bf81d83abda9f61b91e  cms/wa_psych_hospital_enrollments_2026-11-12.csv
34387fc891cdee7772b87e5001a040f8ec733aea21e0948d45a8191fc6a40a16  cms/wa_psych_hospital_owner_orgs_2026-11-12.csv
```

Reference numbers used by the tests were computed by a separate Python
pass (csv module, datetime) over the same files, not by the engine:
WA 238 penalties, 2,456 complaint deficiencies, 224 pairs at 110
facilities, 14 penalties with no complaint finding in the 365-day
window. National (full Nov 2026 files): 14,540 penalties, 129,295
complaint deficiencies, 13,015 pairs at 6,114 facilities; the engine
gave the same numbers.
