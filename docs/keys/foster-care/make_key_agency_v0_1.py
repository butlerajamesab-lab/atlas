#!/usr/bin/env python3
"""Writes WA_FOSTER_CARE_AGENCY_KEY_v0.1.json: the answer key for the agency part of the foster care lane.

Every value below is typed here, read from the pinned files in project files
foster-care-lane/wa-agency-2026-12-v1/inputs/ (17 files and a receipt). This script reads no input file.
The second count (foster_care_agency_key_recount_v1.py) reads the pinned files a different way, and
compare_agency_key_to_recount_v1.py compares the two leaf by leaf.

Run:  python3 -I make_key_agency_v0_1.py <out.json>
"""
import json
import sys

TOTALS = {
 "T01_performance_file": {
  "name": "CW Agency Performance Dashboard Summary Data",
  "attribution": "DCYF",
  "rows": 6464,
  "columns": [
   "year",
   "metric",
   "category",
   "numerator_value",
   "numerator",
   "denomintaor_value",
   "denominator",
   "rate_value",
   "rate"
  ],
  "measures": 24,
  "fiscal_years": [
   "2017",
   "2018",
   "2019",
   "2020",
   "2021",
   "2022",
   "2023",
   "2024",
   "2025",
   "2026"
  ],
  "rows_by_fiscal_year": {
   "2017": 801,
   "2018": 801,
   "2019": 801,
   "2020": 801,
   "2021": 801,
   "2022": 801,
   "2023": 729,
   "2024": 481,
   "2025": 272,
   "2026": 176
  },
  "rows_by_measure": {
   "CPS Response Rate by Population per 1000": 80,
   "Certified Kin Rate": 71,
   "Initial Face to Face: 24 Hours": 70,
   "Initial Face to Face: 72 Hours": 70,
   "Initial Face to Face: Total": 70,
   "Kin Placement Rate": 1016,
   "Licensed Foster Homes Monitored": 589,
   "Maltreatment in OOH Per 100000 Days All": 511,
   "Maltreatment in OOH Per 100000 Days Family Settings-DCFS": 511,
   "Maltreatment in OOH Per 100000 Days Relative Care": 511,
   "Median Length of Stay": 96,
   "Monthly Visits": 71,
   "Out of Home: Any 1+ Days": 250,
   "Out of Home: Entry": 250,
   "Out of Home: Exit": 250,
   "Out of Home: Single Point in Time": 250,
   "Permanency in 12 months": 904,
   "Placement Moves Per 1000 days in Placement:All Placements": 63,
   "Placement Moves Per 1000 days in Placement:Congregate Care": 63,
   "Placement Moves Per 1000 days in Placement:Kinship Care": 63,
   "Placement Moves Per 1000 days in Placement:Non-Kinship Foster Care": 63,
   "Recurrence of Maltreatment": 455,
   "Reentry": 117,
   "Screened In Rate": 70
  },
  "category_labels": 43,
  "rows_with_no_numerator": 2746,
  "cells_equal_to_minus_99": 0,
  "posting_frequency": "Annual",
  "period_of_time": "SFY 2017 – 2026",
  "rows_updated_utc_date": "2026-11-03"
 },
 "T02_first_contact_statewide": {
  "labels": [
   "Compliant",
   "Total Required",
   "Compliant Rate"
  ],
  "by_fiscal_year": {
   "2017": {
    "24 Hours": [
     17483,
     17848,
     "98.0"
    ],
    "72 Hours": [
     37377,
     38128,
     "98.0"
    ],
    "Total": [
     54882,
     55998,
     "98.0"
    ]
   },
   "2018": {
    "24 Hours": [
     19735,
     20222,
     "97.6"
    ],
    "72 Hours": [
     43346,
     44250,
     "98.0"
    ],
    "Total": [
     63134,
     64525,
     "97.8"
    ]
   },
   "2019": {
    "24 Hours": [
     19273,
     19683,
     "97.9"
    ],
    "72 Hours": [
     40101,
     40967,
     "97.9"
    ],
    "Total": [
     59385,
     60662,
     "97.9"
    ]
   },
   "2020": {
    "24 Hours": [
     19651,
     20060,
     "98.0"
    ],
    "72 Hours": [
     35052,
     35685,
     "98.2"
    ],
    "Total": [
     54718,
     55760,
     "98.1"
    ]
   },
   "2021": {
    "24 Hours": [
     19873,
     20265,
     "98.1"
    ],
    "72 Hours": [
     34114,
     34660,
     "98.4"
    ],
    "Total": [
     53987,
     54926,
     "98.3"
    ]
   },
   "2022": {
    "24 Hours": [
     20741,
     21465,
     "96.6"
    ],
    "72 Hours": [
     36514,
     37294,
     "97.9"
    ],
    "Total": [
     57255,
     58759,
     "97.4"
    ]
   },
   "2023": {
    "24 Hours": [
     19149,
     20247,
     "94.6"
    ],
    "72 Hours": [
     36657,
     37877,
     "96.8"
    ],
    "Total": [
     55806,
     58124,
     "96.0"
    ]
   },
   "2024": {
    "24 Hours": [
     18263,
     19224,
     "95.0"
    ],
    "72 Hours": [
     35894,
     36804,
     "97.5"
    ],
    "Total": [
     54157,
     56028,
     "96.7"
    ]
   },
   "2025": {
    "24 Hours": [
     19763,
     20640,
     "95.8"
    ],
    "72 Hours": [
     37478,
     38249,
     "98.0"
    ],
    "Total": [
     57241,
     58893,
     "97.2"
    ]
   },
   "2026": {
    "24 Hours": [
     20224,
     21152,
     "95.6"
    ],
    "72 Hours": [
     36017,
     36864,
     "97.7"
    ],
    "Total": [
     56241,
     58028,
     "96.9"
    ]
   }
  },
  "rows": 30,
  "years_where_total_compliant_is_the_sum_of_the_two": 6,
  "years_where_total_required_is_the_sum_of_the_two": 3,
  "required_less_compliant_2026": {
   "24 Hours": 928,
   "72 Hours": 847,
   "Total": 1787
  }
 },
 "T03_monthly_visits_statewide": {
  "labels": [
   "Months with Made Visits",
   "Months Required",
   "Met Rate"
  ],
  "by_fiscal_year": {
   "2017": [
    14117,
    14387,
    "98.1"
   ],
   "2018": [
    14450,
    14686,
    "98.4"
   ],
   "2019": [
    14357,
    14587,
    "98.4"
   ],
   "2020": [
    13406,
    13605,
    "98.5"
   ],
   "2021": [
    11955,
    12123,
    "98.6"
   ],
   "2022": [
    11173,
    11424,
    "97.8"
   ],
   "2023": [
    9679,
    9897,
    "97.8"
   ],
   "2024": [
    8347,
    8514,
    "98.0"
   ],
   "2025": [
    7672,
    7826,
    "98.0"
   ],
   "2026": [
    7266,
    7398,
    "98.2"
   ]
  },
  "same_file_2026": {
   "Months Required": 7398,
   "Single Point in Time": 4398,
   "Any 1+ Days": 7771
  }
 },
 "T04_measures_with_several_rows_for_one_year_and_category": {
  "by_measure": {
   "CPS Response Rate by Population per 1000": [
    80,
    0,
    0
   ],
   "Certified Kin Rate": [
    71,
    0,
    0
   ],
   "Initial Face to Face: 24 Hours": [
    70,
    0,
    0
   ],
   "Initial Face to Face: 72 Hours": [
    70,
    0,
    0
   ],
   "Initial Face to Face: Total": [
    70,
    0,
    0
   ],
   "Kin Placement Rate": [
    12,
    116,
    115
   ],
   "Licensed Foster Homes Monitored": [
    0,
    71,
    44
   ],
   "Maltreatment in OOH Per 100000 Days All": [
    0,
    56,
    5
   ],
   "Maltreatment in OOH Per 100000 Days Family Settings-DCFS": [
    0,
    56,
    4
   ],
   "Maltreatment in OOH Per 100000 Days Relative Care": [
    0,
    56,
    7
   ],
   "Median Length of Stay": [
    96,
    0,
    0
   ],
   "Monthly Visits": [
    71,
    0,
    0
   ],
   "Out of Home: Any 1+ Days": [
    250,
    0,
    0
   ],
   "Out of Home: Entry": [
    250,
    0,
    0
   ],
   "Out of Home: Exit": [
    250,
    0,
    0
   ],
   "Out of Home: Single Point in Time": [
    250,
    0,
    0
   ],
   "Permanency in 12 months": [
    0,
    115,
    95
   ],
   "Placement Moves Per 1000 days in Placement:All Placements": [
    63,
    0,
    0
   ],
   "Placement Moves Per 1000 days in Placement:Congregate Care": [
    63,
    0,
    0
   ],
   "Placement Moves Per 1000 days in Placement:Kinship Care": [
    63,
    0,
    0
   ],
   "Placement Moves Per 1000 days in Placement:Non-Kinship Foster Care": [
    63,
    0,
    0
   ],
   "Recurrence of Maltreatment": [
    0,
    56,
    34
   ],
   "Reentry": [
    117,
    0,
    0
   ],
   "Screened In Rate": [
    70,
    0,
    0
   ]
  },
  "measures_with_any": 7,
 "statewide_years_in_which_every_row_reads_alike": {
  "Licensed Foster Homes Monitored": {"2017": [401, 3248, "12.4"], "2026": [156, 1081, "14.4"]},
  "Recurrence of Maltreatment": {"2024": [426, 3240, "13.2"]}
 },
  "licensed_foster_homes_monitored_statewide": {
   "2017": [
    10,
    "12.4",
    "12.4",
    1
   ],
   "2018": [
    10,
    "13.2",
    "13.2",
    3
   ],
   "2019": [
    10,
    "13.5",
    "13.5",
    2
   ],
   "2020": [
    10,
    "12.2",
    "12.2",
    2
   ],
   "2021": [
    10,
    "12.7",
    "12.8",
    3
   ],
   "2022": [
    10,
    "13.1",
    "13.1",
    3
   ],
   "2023": [
    10,
    "12.1",
    "12.1",
    4
   ],
   "2024": [
    8,
    "12.9",
    "13.0",
    7
   ],
   "2025": [
    3,
    "15.1",
    "15.1",
    2
   ],
   "2026": [
    2,
    "14.4",
    "14.4",
    1
   ]
  },
  "labels_licensed_foster_homes_monitored": [
   "Visit Count",
   "Foster Homes Licensed on Last Day of SFY",
   "Percent Licensed Foster Homes Monitored"
  ],
  "maltreatment_in_out_of_home_care_statewide": {
   "Maltreatment in OOH Per 100000 Days All": {
    "2017": [
     10,
     "0.6",
     "0.6"
    ],
    "2018": [
     10,
     "0.7",
     "0.7"
    ],
    "2019": [
     10,
     "0.7",
     "0.7"
    ],
    "2020": [
     10,
     "0.8",
     "0.8"
    ],
    "2021": [
     10,
     "0.8",
     "0.8"
    ],
    "2022": [
     10,
     "0.8",
     "0.8"
    ],
    "2023": [
     10,
     "0.8",
     "0.8"
    ],
    "2024": [
     3,
     "0.8",
     "0.8"
    ]
   },
   "Maltreatment in OOH Per 100000 Days Family Settings-DCFS": {
    "2017": [
     10,
     "0.6",
     "0.6"
    ],
    "2018": [
     10,
     "0.6",
     "0.6"
    ],
    "2019": [
     10,
     "0.6",
     "0.6"
    ],
    "2020": [
     10,
     "0.9",
     "0.9"
    ],
    "2021": [
     10,
     "0.7",
     "0.7"
    ],
    "2022": [
     10,
     "1.0",
     "1.0"
    ],
    "2023": [
     10,
     "0.8",
     "0.8"
    ],
    "2024": [
     3,
     "0.8",
     "0.8"
    ]
   },
   "Maltreatment in OOH Per 100000 Days Relative Care": {
    "2017": [
     10,
     "0.6",
     "0.7"
    ],
    "2018": [
     10,
     "0.7",
     "0.7"
    ],
    "2019": [
     10,
     "0.8",
     "0.8"
    ],
    "2020": [
     10,
     "0.6",
     "0.7"
    ],
    "2021": [
     10,
     "0.9",
     "0.9"
    ],
    "2022": [
     10,
     "0.6",
     "0.6"
    ],
    "2023": [
     10,
     "0.6",
     "0.6"
    ],
    "2024": [
     3,
     "0.7",
     "0.7"
    ]
   }
  },
  "recurrence_of_maltreatment_statewide": {
   "2017": [
    10,
    "7.9",
    "7.9",
    4
   ],
   "2018": [
    10,
    "9.6",
    "9.6",
    3
   ],
   "2019": [
    10,
    "8.4",
    "8.4",
    4
   ],
   "2020": [
    10,
    "8.8",
    "8.8",
    3
   ],
   "2021": [
    10,
    "9.4",
    "9.4",
    4
   ],
   "2022": [
    10,
    "8.9",
    "8.9",
    6
   ],
   "2023": [
    3,
    "11.9",
    "11.9",
    2
   ],
   "2024": [
    2,
    "13.2",
    "13.2",
    1
   ]
  }
 },
 "T05_placement_moves_statewide": {
  "by_setting": {
   "All Placements": {
    "2017": [
     4523,
     769838,
     "5.9"
    ],
    "2018": [
     4707,
     755397,
     "6.2"
    ],
    "2019": [
     4417,
     702478,
     "6.3"
    ],
    "2020": [
     3563,
     604026,
     "5.9"
    ],
    "2021": [
     2649,
     512265,
     "5.2"
    ],
    "2022": [
     2279,
     447014,
     "5.1"
    ],
    "2023": [
     2002,
     374256,
     "5.4"
    ],
    "2024": [
     1643,
     264902,
     "6.2"
    ],
    "2025": [
     1755,
     333139,
     "5.3"
    ]
   },
   "Congregate Care": {
    "2017": [
     184,
     13899,
     "13.2"
    ],
    "2018": [
     253,
     17164,
     "14.7"
    ],
    "2019": [
     214,
     19040,
     "11.2"
    ],
    "2020": [
     146,
     14383,
     "10.2"
    ],
    "2021": [
     154,
     10893,
     "14.1"
    ],
    "2022": [
     91,
     5779,
     "15.8"
    ],
    "2023": [
     78,
     9550,
     "8.2"
    ],
    "2024": [
     92,
     8161,
     "11.3"
    ],
    "2025": [
     99,
     9085,
     "10.9"
    ]
   },
   "Kinship Care": {
    "2017": [
     1181,
     342116,
     "3.5"
    ],
    "2018": [
     1193,
     345951,
     "3.5"
    ],
    "2019": [
     1267,
     323410,
     "3.9"
    ],
    "2020": [
     1018,
     291341,
     "3.5"
    ],
    "2021": [
     744,
     260651,
     "2.9"
    ],
    "2022": [
     720,
     230805,
     "3.1"
    ],
    "2023": [
     678,
     205115,
     "3.3"
    ],
    "2024": [
     525,
     142710,
     "3.7"
    ],
    "2025": [
     719,
     197446,
     "3.6"
    ]
   },
   "Non-Kinship Foster Care": {
    "2017": [
     1979,
     334538,
     "5.9"
    ],
    "2018": [
     1671,
     290114,
     "5.8"
    ],
    "2019": [
     1637,
     274483,
     "6.0"
    ],
    "2020": [
     1268,
     224431,
     "5.7"
    ],
    "2021": [
     893,
     174886,
     "5.1"
    ],
    "2022": [
     762,
     149520,
     "5.1"
    ],
    "2023": [
     659,
     110658,
     "6.0"
    ],
    "2024": [
     531,
     79732,
     "6.7"
    ],
    "2025": [
     398,
     84003,
     "4.7"
    ]
   }
  },
  "fiscal_years": [
   "2017",
   "2018",
   "2019",
   "2020",
   "2021",
   "2022",
   "2023",
   "2024",
   "2025"
  ],
  "rows_for_2026": 0,
  "rows": 36,
  "years_where_days_of_the_three_named_settings_add_to_all": 0,
  "days_2025": {
   "three named settings added": 290534,
   "All Placements": 333139
  }
 },
 "T06_reports_statewide": {
  "screened_in": {
   "labels": [
    "Accepted Intake",
    "Calls",
    "Screened in Rate"
   ],
   "by_fiscal_year": {
    "2017": [
     47218,
     86443,
     "54.6"
    ],
    "2018": [
     53610,
     93228,
     "57.5"
    ],
    "2019": [
     51399,
     92982,
     "55.3"
    ],
    "2020": [
     47634,
     87415,
     "54.5"
    ],
    "2021": [
     45543,
     83100,
     "54.8"
    ],
    "2022": [
     48594,
     89052,
     "54.6"
    ],
    "2023": [
     47890,
     91838,
     "52.2"
    ],
    "2024": [
     45161,
     90941,
     "49.7"
    ],
    "2025": [
     46544,
     92508,
     "50.3"
    ],
    "2026": [
     45613,
     92359,
     "49.4"
    ]
   }
  },
  "response_rate": {
   "labels": [
    "Accepted Victims",
    "Estimated Population",
    "CPS Response Rate"
   ],
   "by_fiscal_year": {
    "2017": [
     94047,
     3229428,
     "29.1"
    ],
    "2018": [
     106857,
     3264677,
     "32.7"
    ],
    "2019": [
     102352,
     3286112,
     "31.2"
    ],
    "2020": [
     94983,
     3306146,
     "28.7"
    ],
    "2021": [
     90677,
     3360068,
     "27.0"
    ],
    "2022": [
     96864,
     3320260,
     "29.2"
    ],
    "2023": [
     95426,
     3320260,
     "28.7"
    ],
    "2024": [
     89868,
     3320260,
     "27.1"
    ],
    "2025": [
     92665,
     3320260,
     "27.9"
    ],
    "2026": [
     90786,
     3320260,
     "27.3"
    ]
   },
   "population_figure_repeated": 3320260,
   "fiscal_years_with_that_figure": [
    "2022",
    "2023",
    "2024",
    "2025",
    "2026"
   ]
  }
 },
 "T07_children_in_out_of_home_care_statewide": {
  "performance_file_by_fiscal_year": {
   "2017": {
    "Entry": 6163,
    "Exit": 5468,
    "Single Point in Time": 9270,
    "Any 1+ Days": 15041
   },
   "2018": {
    "Entry": 5875,
    "Exit": 5418,
    "Single Point in Time": 9173,
    "Any 1+ Days": 15092
   },
   "2019": {
    "Entry": 5570,
    "Exit": 5512,
    "Single Point in Time": 8802,
    "Any 1+ Days": 14766
   },
   "2020": {
    "Entry": 4765,
    "Exit": 5786,
    "Single Point in Time": 7613,
    "Any 1+ Days": 13527
   },
   "2021": {
    "Entry": 4174,
    "Exit": 4590,
    "Single Point in Time": 6895,
    "Any 1+ Days": 11762
   },
   "2022": {
    "Entry": 3669,
    "Exit": 4160,
    "Single Point in Time": 6463,
    "Any 1+ Days": 10536
   },
   "2023": {
    "Entry": 3312,
    "Exit": 3725,
    "Single Point in Time": 5941,
    "Any 1+ Days": 9730
   },
   "2024": {
    "Entry": 2836,
    "Exit": 3608,
    "Single Point in Time": 5001,
    "Any 1+ Days": 8703
   },
   "2025": {
    "Entry": 3203,
    "Exit": 3363,
    "Single Point in Time": 4670,
    "Any 1+ Days": 8115
   },
   "2026": {
    "Entry": 3208,
    "Exit": 3287,
    "Single Point in Time": 4398,
    "Any 1+ Days": 7771
   }
  },
  "other_file": {
   "rows": 45,
   "first_fiscal_year": "1979",
   "last_fiscal_year": "2023",
   "point_in_time": {
    "2017": 9335,
    "2018": 9253,
    "2019": 8879,
    "2020": 7664,
    "2021": 6960,
    "2022": 6516,
    "2023": 5959
   }
  },
  "fiscal_years_in_both_files": [
   "2017",
   "2018",
   "2019",
   "2020",
   "2021",
   "2022",
   "2023"
  ],
  "fiscal_years_where_the_two_files_agree": 0,
  "other_file_less_performance_file": {
   "2017": 65,
   "2018": 80,
   "2019": 77,
   "2020": 51,
   "2021": 65,
   "2022": 53,
   "2023": 18
  }
 },
 "T08_certified_kin_statewide": {
  "labels": [
   "Licensed Kin Provider Count",
   "Total Kin Provider Count",
   "Certified Kin Rate"
  ],
  "by_fiscal_year": {
   "2017": [
    243,
    2950,
    "8.2"
   ],
   "2018": [
    225,
    2979,
    "7.6"
   ],
   "2019": [
    229,
    2861,
    "8.0"
   ],
   "2020": [
    315,
    2610,
    "12.1"
   ],
   "2021": [
    446,
    2436,
    "18.3"
   ],
   "2022": [
    546,
    2477,
    "22.0"
   ],
   "2023": [
    894,
    2435,
    "36.7"
   ],
   "2024": [
    1307,
    2130,
    "61.4"
   ],
   "2025": [
    1374,
    1989,
    "69.1"
   ],
   "2026": [
    1371,
    1914,
    "71.6"
   ]
  }
 },
 "T09_length_of_stay_and_reentry": {
  "median_length_of_stay": {
   "AI/AN": {
    "2017": "624.0",
    "2018": "623.0",
    "2019": "500.0",
    "2020": "552.0",
    "2021": "718.5",
    "2022": "535.0",
    "2023": "671.0",
    "2024": "600.5"
   },
   "Asian/PI": {
    "2017": "555.0",
    "2018": "499.0",
    "2019": "303.0",
    "2020": "220.0",
    "2021": "245.0",
    "2022": "336.0",
    "2023": "429.0",
    "2024": "95.5"
   },
   "Black": {
    "2017": "632.0",
    "2018": "579.0",
    "2019": "559.5",
    "2020": "326.0",
    "2021": "261.5",
    "2022": "277.5",
    "2023": "286.0",
    "2024": "147.5"
   },
   "Hispanic": {
    "2017": "422.0",
    "2018": "448.0",
    "2019": "429.0",
    "2020": "487.5",
    "2021": "403.0",
    "2022": "453.5",
    "2023": "322.0",
    "2024": "196.0"
   },
   "Total": {
    "2017": "543.0",
    "2018": "541.0",
    "2019": "461.0",
    "2020": "449.5",
    "2021": "478.0",
    "2022": "441.5",
    "2023": "385.0",
    "2024": "336.5"
   },
   "White": {
    "2017": "551.0",
    "2018": "541.0",
    "2019": "449.0",
    "2020": "470.0",
    "2021": "489.5",
    "2022": "457.0",
    "2023": "359.0",
    "2024": "394.0"
   }
  },
  "reentry": {
   "AI/AN": {
    "2017": "5.7",
    "2018": "4.1",
    "2019": "6.2",
    "2020": "7.3",
    "2021": "5.5",
    "2022": "5.3",
    "2023": "5.5",
    "2024": "7.3",
    "2025": "7.5"
   },
   "Asian/PI": {
    "2017": "4.8",
    "2018": "4.0",
    "2019": "3.2",
    "2020": "4.7",
    "2021": "3.4",
    "2022": "1.2",
    "2023": "3.5",
    "2024": "3.6",
    "2025": "0.0"
   },
   "Black": {
    "2017": "7.2",
    "2018": "7.0",
    "2019": "6.5",
    "2020": "4.8",
    "2021": "4.4",
    "2022": "6.4",
    "2023": "4.8",
    "2024": "7.7",
    "2025": "7.7"
   },
   "Hispanic": {
    "2017": "3.9",
    "2018": "6.1",
    "2019": "2.8",
    "2020": "3.6",
    "2021": "4.2",
    "2022": "5.3",
    "2023": "6.3",
    "2024": "3.9",
    "2025": "5.0"
   },
   "Multi-Unknown": {
    "2017": "0.0",
    "2018": "0.0",
    "2019": "0.0",
    "2020": "0.0",
    "2021": "0.0",
    "2022": "0.0",
    "2023": "0.0",
    "2024": "0.0",
    "2025": "0.0"
   },
   "Total": {
    "2017": "5.6",
    "2018": "4.9",
    "2019": "5.2",
    "2020": "4.4",
    "2021": "4.3",
    "2022": "4.7",
    "2023": "5.4",
    "2024": "6.4",
    "2025": "5.7"
   },
   "White": {
    "2017": "5.8",
    "2018": "4.0",
    "2019": "5.5",
    "2020": "3.7",
    "2021": "4.0",
    "2022": "4.1",
    "2023": "5.6",
    "2024": "7.0",
    "2025": "5.1"
   }
  }
 },
 "T10_safe_reduction_file_statewide": {
  "rows": 504,
  "fiscal_years": [
   "FY2019",
   "FY2020",
   "FY2021",
   "FY2022",
   "FY2023",
   "FY2024",
   "FY2025"
  ],
  "by_fiscal_year": {
   "FY2019": {
    "All Outcomes": [
     61525,
     "100.0"
    ],
    "Re-Referral": [
     12265,
     "19.9"
    ],
    "Placement": [
     5268,
     "8.6"
    ],
    "Neither": [
     43992,
     "71.5"
    ]
   },
   "FY2020": {
    "Neither": [
     41512,
     "73.5"
    ],
    "Placement": [
     4476,
     "7.9"
    ],
    "Re-Referral": [
     10479,
     "18.6"
    ],
    "All Outcomes": [
     56467,
     "100.0"
    ]
   },
   "FY2021": {
    "Neither": [
     39747,
     "71.4"
    ],
    "Placement": [
     4098,
     "7.4"
    ],
    "Re-Referral": [
     11833,
     "21.3"
    ],
    "All Outcomes": [
     55678,
     "100.0"
    ]
   },
   "FY2022": {
    "Neither": [
     43183,
     "71.6"
    ],
    "Placement": [
     3651,
     "6.1"
    ],
    "Re-Referral": [
     13448,
     "22.3"
    ],
    "All Outcomes": [
     60282,
     "100.0"
    ]
   },
   "FY2023": {
    "Neither": [
     42430,
     "71.7"
    ],
    "Placement": [
     3268,
     "5.5"
    ],
    "Re-Referral": [
     13520,
     "22.8"
    ],
    "All Outcomes": [
     59218,
     "100.0"
    ]
   },
   "FY2024": {
    "Neither": [
     40011,
     "71.4"
    ],
    "Placement": [
     2886,
     "5.1"
    ],
    "Re-Referral": [
     13168,
     "23.5"
    ],
    "All Outcomes": [
     56065,
     "100.0"
    ]
   },
   "FY2025": {
    "Neither": [
     41229,
     "70.6"
    ],
    "Placement": [
     3259,
     "5.6"
    ],
    "Re-Referral": [
     13880,
     "23.8"
    ],
    "All Outcomes": [
     58368,
     "100.0"
    ]
   }
  },
  "fiscal_years_where_the_three_outcomes_add_to_all": 7
 },
 "T11_words_in_the_law_rule_and_policy": {
  "law/wac_110-30-0070.html": {
   "Twenty-four hours for emergent reports": 1,
   "Seventy-two hours for nonemergent reports": 1,
   "from the date and time the report was received": 1,
   "effective 6/5/26": 1,
   "Attempt to complete investigations within 60 calendar days": 1
  },
  "law/rcw_26.44.030.htm": {
   "within time frames established by the department in rule": 1,
   "In no case shall the investigation extend longer than 90 days": 1
  },
  "law/rcw_74.13.031.htm": {
   "shall receive a private and individual face-to-face visit each month": 1,
   "no less than ten percent of the caregivers": 1,
   "shall annually provide data and information to the governor and the legislature": 1
  },
  "law/usc_42_624.htm": {
   "95 percent": 1,
   "not less than 50 percent": 1,
   "occur in the residence of the child involved": 1
  },
  "dcyf/policy_2310.html": {
   "Twenty-four hours for emergent responses": 1,
   "Seventy-two hours for non-emergent responses": 1,
   "intranet": 1,
   "Effective Date: June 5, 2026": 1
  },
  "dcyf/policy_4420.html": {
   "at a minimum of every calendar month": 1,
   "within seven calendar days": 1,
   "intranet": 1,
   "Effective Date: July 1, 2024": 1
  },
  "dcyf/policy_2200.html": {
   "intranet": 1
  },
  "dcyf/policy_4260.html": {
   "intranet": 1,
   "Attempt to minimize placement moves": 1
  },
  "dcyf/child-welfare-qa.html": {
   "timely CPS response, monthly worker visits, placement stability, permanency, recurrence, maltreatment in care, kinship care placement, and foster home monitoring": 1
  }
 },
 "T12_printed_rates_against_their_own_numbers": {
  "statewide_rows_tested": 106,
  "equal_when_rounded_once": 100,
  "not_equal_when_rounded_once": 6,
  "of_those_equal_when_rounded_to_two_places_then_to_one": 6,
  "the_rows_measure_year_numerator_denominator_printed_rounded_once": [
   [
    "CPS Response Rate by Population per 1000",
    "2019",
    102352,
    3286112,
    "31.2",
    "31.1"
   ],
   [
    "Placement Moves Per 1000 days in Placement:All Placements",
    "2023",
    2002,
    374256,
    "5.4",
    "5.3"
   ],
   [
    "Placement Moves Per 1000 days in Placement:Congregate Care",
    "2022",
    91,
    5779,
    "15.8",
    "15.7"
   ],
   [
    "Placement Moves Per 1000 days in Placement:Kinship Care",
    "2018",
    1193,
    345951,
    "3.5",
    "3.4"
   ],
   [
    "Placement Moves Per 1000 days in Placement:Non-Kinship Foster Care",
    "2020",
    1268,
    224431,
    "5.7",
    "5.6"
   ],
   [
    "Screened In Rate",
    "2023",
    47890,
    91838,
    "52.2",
    "52.1"
   ]
  ]
 },
 "T13_statewide_row_against_the_six_region_rows": {
  "measures_with_numerators": {
   "Initial Face to Face: 24 Hours": [
    10,
    10,
    10
   ],
   "Initial Face to Face: 72 Hours": [
    10,
    10,
    10
   ],
   "Initial Face to Face: Total": [
    10,
    6,
    3
   ],
   "Monthly Visits": [
    10,
    0,
    0
   ],
   "Screened In Rate": [
    10,
    0,
    0
   ],
   "CPS Response Rate by Population per 1000": [
    10,
    0,
    0
   ],
   "Certified Kin Rate": [
    10,
    2,
    0
   ],
   "Placement Moves Per 1000 days in Placement:All Placements": [
    9,
    9,
    9
   ],
   "Placement Moves Per 1000 days in Placement:Congregate Care": [
    9,
    9,
    9
   ],
   "Placement Moves Per 1000 days in Placement:Kinship Care": [
    9,
    9,
    9
   ],
   "Placement Moves Per 1000 days in Placement:Non-Kinship Foster Care": [
    9,
    9,
    9
   ]
  },
  "out_of_home_counts": {
   "Out of Home: Entry": [
    10,
    10,
    10
   ],
   "Out of Home: Exit": [
    10,
    10,
    10
   ],
   "Out of Home: Single Point in Time": [
    10,
    10,
    10
   ],
   "Out of Home: Any 1+ Days": [
    10,
    10,
    10
   ]
  },
  "fiscal_year_2026": {
   "Monthly Visits": {
    "six regions added": [
     8079,
     8243
    ],
    "statewide row": [
     7266,
     7398
    ]
   },
   "Screened In Rate": {
    "six regions added": [
     45777,
     82356
    ],
    "statewide row": [
     45613,
     92359
    ]
   },
   "Certified Kin Rate": {
    "six regions added": [
     1372,
     1915
    ],
    "statewide row": [
     1371,
     1914
    ]
   },
   "Initial Face to Face: Total": {
    "six regions added": [
     56241,
     58016
    ],
    "statewide row": [
     56241,
     58028
    ]
   }
  },
  "response_rate": {
   "fiscal_years": 10,
   "fiscal_years_in_which_total_is_the_six_regions_and_region_100_added": 10,
   "fiscal_year_2026": {
    "six regions added": [
     45552,
     1657808
    ],
    "Region 100": [
     45234,
     1662452,
     "27.2"
    ],
    "Total": [
     90786,
     3320260,
     "27.3"
    ]
   }
  }
 },
 "T14_numbers_below_10": {
  "note_in_the_file": "Numerator or denominator values less than 10 are redacted and have a given value of -99.",
  "cells_equal_to_minus_99": 0,
  "numerators_or_denominators_from_0_to_9": 50,
  "rows_holding_one": 40,
  "by_measure": {
   "Certified Kin Rate": 2,
   "Licensed Foster Homes Monitored": 36,
   "Monthly Visits": 2,
   "Placement Moves Per 1000 days in Placement:Congregate Care": 10
  },
  "rows_of_a_percent_measure_where_the_numerator_is_larger_than_the_denominator": {
   "Licensed Foster Homes Monitored": 8
  }
 },
 "inputs": {
  "files_in_receipt": 17,
  "files_not_matching_their_sha256": 0,
  "receipt_sha256": "b9d3c919a183103f1848303b64ee265c4bd967d91ea831579e7cf632a7978a28"
 }
}


FINDINGS = [
 {"id": "F01", "title": "After a report: the rule says 24 hours and 72 hours; the department's file counts what it calls compliant",
  "kind": "law against the record", "edition": "public", "duty_holder": "Department of Children, Youth, and Families",
  "law": ["WAC 110-30-0070(1)(a)(ii)", "RCW 26.44.030(13)(a)"],
  "facts": {"fiscal years in the file": 10,
            "fiscal year 2026, 24 Hours: compliant, total required, compliant rate": [20224, 21152, "95.6"],
            "fiscal year 2026, 72 Hours": [36017, 36864, "97.7"],
            "fiscal year 2026, Total": [56241, 58028, "96.9"],
            "fiscal year 2026, total required less compliant: 24 Hours, 72 Hours, Total": [928, 847, 1787],
            "years in which the Total row is the sum of the other two: compliant, total required": [6, 3]},
  "must_say": [
   "WAC 110-30-0070 says the department must provide an in-person response to alleged victims or identified children or youth within twenty-four hours for emergent reports and seventy-two hours for nonemergent reports, from the date and time the report was received",
   "RCW 26.44.030(13)(a) says the investigation shall be conducted within time frames established by the department in rule",
   "the rule read is the text in effect on the day it was saved; its history note says it was last amended effective June 5, 2026; the text in force in earlier fiscal years was not read",
   "the file does not define 'Compliant' or 'Total Required'; it does not say whether one unit is a report, a child or a visit, or whether an attempt, an extension or an exception counts as compliant",
   "the department's policy 2310 says its procedures are on the department's intranet; they were not read",
   "the Total row is the sum of the 24 Hours and 72 Hours rows in 6 of 10 years for compliant and in 3 of 10 for total required; the file does not say why",
   "1,787 is total required less compliant in the file's Total row for fiscal year 2026; the file does not say what happened in those, and this packet does not say that any child was left unseen or harmed"]},
 {"id": "F02", "title": "Monthly visits: the law says each month; the file counts months with made visits",
  "kind": "law against the record", "edition": "public", "duty_holder": "Department of Children, Youth, and Families",
  "law": ["RCW 74.13.031(8)", "42 U.S.C. 624(f)(1)(A)", "42 U.S.C. 624(f)(2)(A)"],
  "facts": {"fiscal year 2026: months with made visits, months required, met rate": [7266, 7398, "98.2"],
            "fiscal year 2017": [14117, 14387, "98.1"],
            "fiscal year 2026, the six region rows added: months with made visits, months required": [8079, 8243],
            "fiscal year 2026 in the same file: children in out-of-home care at a single point in time": 4398,
            "fiscal year 2026 in the same file: children in out-of-home care for one or more days": 7771},
  "must_say": [
   "RCW 74.13.031(8) says children in out-of-home care and in-home dependencies and their caregivers shall receive a private and individual face-to-face visit each month",
   "RCW 74.13.031(8) also says the department shall randomly select no less than ten percent of the caregivers currently providing care to receive one unannounced face-to-face visit in the caregiver's home per year",
   "42 U.S.C. 624(f)(1)(A), as printed in the 2023 edition of the United States Code, says each State shall take steps to ensure that monthly caseworker visits to children in foster care are not less than 95 percent of the visits that would occur if each child were visited once every month; 624(f)(2)(A) says not less than 50 percent of the visits are to occur in the residence of the child; any change to the section after that edition was not read",
   "the file's measure is 'Months with Made Visits' over 'Months Required'; it does not say whose visits it counts, which children are in it, or how a month is counted",
   "for fiscal year 2026 the file lists 7,398 months required, 4,398 children in out-of-home care at a single point in time and 7,771 in care for one or more days; the file does not say how these relate, so the measure is not read as covering every child in every month",
   "the six region rows do not add to the State-Wide row in any of the 10 years: for fiscal year 2026 they add to 8,243 months required and the State-Wide row reads 7,398; the file does not say why",
   "the file is not said to be the federal measure, so its rate is not set beside the federal 95 percent",
   "none of the file's 24 measures is labeled as visits in the child's residence or as unannounced visits to caregivers"]},
 {"id": "F03", "title": "Harm in care and three other kinds of measure cannot be read as one number from the file",
  "kind": "the record", "edition": "public", "duty_holder": "Department of Children, Youth, and Families",
  "law": ["RCW 74.13.031(8)"],
  "facts": {"measures in the file": 24, "measures with more than one row for the same fiscal year and category": 7,
            "Maltreatment in OOH Per 100000 Days All, statewide: lowest and highest rate in any row, fiscal years 2017 to 2024": ["0.6", "0.8"],
            "Maltreatment in OOH Per 100000 Days Family Settings-DCFS, statewide": ["0.6", "1.0"],
            "Maltreatment in OOH Per 100000 Days Relative Care, statewide": ["0.6", "0.9"],
            "Recurrence of Maltreatment, statewide, fiscal year 2024: rows, recurrence, total eligible, rate": [2, 426, 3240, "13.2"],
            "Licensed Foster Homes Monitored, statewide, fiscal year 2026: rows, visit count, foster homes licensed on last day, rate": [2, 156, 1081, "14.4"]},
  "must_say": [
   "RCW 74.13.031(8) says the department shall monitor placements of children in out-of-home care and in-home dependencies to assure the safety, well-being, and quality of care being provided",
   "in 7 of the file's 24 measures there is more than one row for the same fiscal year and category, and no column says what tells the rows apart",
   "the rows are never added or averaged; where they differ, the lowest and the highest are shown and no one row is called the value",
   "the three 'Maltreatment in OOH Per 100000 Days' measures carry a rate only, with no numerator and no denominator, for fiscal years 2017 to 2024; the file has no such rows for 2025 or 2026",
   "the file does not define these measures, and they are not set beside any federal figure",
   "the file does not say which law or rule 'Licensed Foster Homes Monitored' measures",
   "nothing here is about any one child, home or facility"]},
 {"id": "F04", "title": "Placement moves per 1,000 days, under the file's four labels",
  "kind": "the record", "edition": "public", "duty_holder": "Department of Children, Youth, and Families",
  "law": [], "policy": ["DCYF policy 4260, Placement Moves (effective July 1, 2024)"],
  "facts": {"fiscal year 2025, All Placements: placement moves, days in placement, moves per 1,000 days": [1755, 333139, "5.3"],
            "fiscal year 2025, Congregate Care": [99, 9085, "10.9"],
            "fiscal year 2025, Kinship Care": [719, 197446, "3.6"],
            "fiscal year 2025, Non-Kinship Foster Care": [398, 84003, "4.7"],
            "fiscal years with rows": ["2017", "2025"], "rows for fiscal year 2026": 0,
            "fiscal year 2025: days of the three named settings added, and the All Placements days": [290534, 333139],
            "years in which the three named settings' days add to All Placements": [0, 9]},
  "must_say": [
   "the department's policy 4260 says caseworkers must attempt to minimize placement moves for children or youth in out-of-home care; the policy says its procedures are on the department's intranet, and they were not read",
   "the days of the three named settings do not add to the All Placements days in any of the 9 years; the file does not say what else All Placements holds",
   "the file has no placement move rows for fiscal year 2026",
   "the file does not define a move or 'Congregate Care' and names no facility, agency or home; nothing here is about any one of them",
   "no reason is given for any difference between settings or years"]},
 {"id": "F05", "title": "Calls, accepted intakes and the file's response rate",
  "kind": "the record", "edition": "public", "duty_holder": "Department of Children, Youth, and Families",
  "law": ["RCW 26.44.030"],
  "facts": {"fiscal year 2026: accepted intake, calls, screened in rate": [45613, 92359, "49.4"],
            "fiscal year 2026, Total row: accepted victims, estimated population, CPS response rate": [90786, 3320260, "27.3"],
            "fiscal year 2026, row labeled 'Region 100'": [45234, 1662452, "27.2"],
            "fiscal year 2026, the six region rows added": [45552, 1657808],
            "fiscal years in which Total is the six regions and 'Region 100' added together": [10, 10],
            "fiscal year 2026, the six region rows added: accepted intake, calls": [45777, 82356],
            "fiscal years with the same estimated population figure, 3,320,260": ["2022", "2023", "2024", "2025", "2026"]},
  "must_say": [
   "the file's labels are 'Accepted Intake' over 'Calls' and 'Accepted Victims' over 'Estimated Population'; it defines none of them",
   "the file gives no reason a call was not accepted, and none is given here",
   "the response rate's Total row is the six region rows and a row labeled 'Region 100' added together, in all 10 years; the file does not say what Region 100 is, so the Total row's 90,786 is not read as a count of children",
   "the estimated population is the same figure, 3,320,260, in each of fiscal years 2022 to 2026; the file does not say what population it is",
   "for the screened in rate the six region rows add to 82,356 calls for fiscal year 2026 and the Total row reads 92,359; the file does not say why",
   "the counts by kind of reporter in the facilities and money packet come from another file, with its own years, and count children, not calls; the two are never combined",
   "the department's policy 2200 says screening decisions are made using a Structured Decision Making publication and that its procedures are on the department's intranet; neither was read",
   "no person who reports is named or described"]},
 {"id": "F06", "title": "Two files from the department give different counts of children in out-of-home care",
  "kind": "the record against itself", "edition": "public", "duty_holder": "Department of Children, Youth, and Families",
  "law": [],
  "facts": {"fiscal years in both files": 7, "fiscal years in which the two files give the same count": 0,
            "fiscal year 2023: performance file, older file, difference": [5941, 5959, 18],
            "fiscal year 2017": [9270, 9335, 65],
            "smallest and largest difference": [18, 80],
            "fiscal year 2026 in the performance file: entries, exits, single point in time, any one or more days": [3208, 3287, 4398, 7771]},
  "must_say": [
   "both files are published by the department on the State's open data site: 'CW Agency Performance Dashboard Summary Data' and 'Children in out-of-home care, single point in time, FY 1979-2023'",
   "the older file says it counts children on the last day of the state fiscal year who are age 0-17 in the placement and care authority of the department; the performance file does not say on which day its single point in time is counted or which children are in it",
   "the older file's own note says counts pulled for recent years may change by small amounts over time",
   "neither count is called the right one"]},
 {"id": "F07", "title": "Kin providers the file counts as licensed",
  "kind": "the record", "edition": "public", "duty_holder": "Department of Children, Youth, and Families",
  "law": ["RCW 74.13.031(2)"],
  "facts": {"fiscal year 2017: licensed kin provider count, total kin provider count, certified kin rate": [243, 2950, "8.2"],
            "fiscal year 2026": [1371, 1914, "71.6"]},
  "must_say": [
   "RCW 74.13.031(2) says the department shall annually provide data and information to the governor and the legislature concerning its success in placing children with relatives and in supporting relatives to pass home studies and become licensed caregivers; that yearly data was not located or read",
   "the file's labels are 'Licensed Kin Provider Count' over 'Total Kin Provider Count'; it does not define a kin provider or say on which day they are counted",
   "no reason is given for any difference between years",
   "'Kin Placement Rate' is one of the 7 measures with more than one row for the same year and category, so it is not read here",
   "no relative caregiver is named or described"]},
 {"id": "F08", "title": "Median length of stay and reentry, under the file's own race and ethnicity labels",
  "kind": "the record", "edition": "public", "duty_holder": "Department of Children, Youth, and Families",
  "law": [],
  "facts": {"Median Length of Stay, fiscal year 2024: Total, AI/AN, Asian/PI, Black, Hispanic, White": ["336.5", "600.5", "95.5", "147.5", "196.0", "394.0"],
            "Reentry, fiscal year 2025: Total, AI/AN, Asian/PI, Black, Hispanic, Multi-Unknown, White": ["5.7", "7.5", "0.0", "7.7", "5.0", "0.0", "5.1"],
            "fiscal years with rows: Median Length of Stay, Reentry": [8, 9]},
  "must_say": [
   "the labels are the file's own",
   "the file gives one figure for each label and year, with no count of children behind it; a figure may rest on few children and the file does not say how many",
   "the file does not say what unit the length of stay is in, and does not define reentry or the time it covers",
   "'Multi-Unknown' reads 0.0 in all 9 years of the reentry rows",
   "no reason is given for any difference between labels or years, and no group is called higher, lower, better or worse",
   "these rows are not joined to the State's review of Indian Child Welfare Act cases in the tribal packet"]},
 {"id": "F09", "title": "What followed an intake, in the department's Safe Reduction file",
  "kind": "the record", "edition": "public", "duty_holder": "Department of Children, Youth, and Families",
  "law": [],
  "facts": {"fiscal year 2025, statewide: all outcomes, placement, re-referral, neither": [58368, 3259, 13880, 41229],
            "fiscal year 2025, statewide, percentages: placement, re-referral, neither": ["5.6", "23.8", "70.6"],
            "fiscal years in the file": ["FY2019", "FY2025"],
            "fiscal years in which the three outcomes add to all outcomes": [7, 7]},
  "must_say": [
   "the file's own column note says All Outcomes is the denominator used to calculate the outcome percentages",
   "the file does not say how long after an intake a placement or a re-referral is counted, or which intakes are in it",
   "58,368 intakes here and 46,544 accepted intakes in the performance file are both for fiscal year 2025 and are different numbers; neither file says how they relate, and they are never combined",
   "no reason is given for any outcome"]},
 {"id": "F10", "title": "The file against its own note and its own rows",
  "kind": "the record against itself", "edition": "public", "duty_holder": "Department of Children, Youth, and Families",
  "law": [],
  "facts": {"cells equal to -99": 0, "numerators or denominators from 0 to 9": 50, "rows holding one": 40,
            "rows of 'Licensed Foster Homes Monitored' where the visit count is larger than the count of homes": 8,
            "measures where the six region rows add to the statewide row in every year, numerator and denominator": 6,
            "out-of-home counts where the six region rows add to the Total row in every year": [4, 4],
            "Monthly Visits: years the six region rows add to the State-Wide row": [0, 10]},
  "must_say": [
   "the file's own note says: 'Numerator or denominator values less than 10 are redacted and have a given value of -99.' The file holds no cell of -99 and 50 numerators or denominators from 0 to 9, in 40 rows; none of those rows is printed here",
   "in 8 rows of 'Licensed Foster Homes Monitored' the visit count is larger than the count of homes, so the printed percent is above 100",
   "the six region rows add to the statewide row in every year for the 24 Hours and 72 Hours first contact rows and for the four placement move settings, and the out-of-home counts add in every year; they do not add in any year for 'Monthly Visits', 'Screened In Rate' or 'CPS Response Rate by Population per 1000'",
   "the file explains none of this, and no explanation is offered here"]},
]

GAPS = [
 {"id": "G01", "gap": "The definitions of the measures are in the department's dashboards on public.tableau.com, which the build machine could not reach; the open data file carries labels only. What 'Compliant', 'Months Required', a placement move, recurrence and maltreatment in out-of-home care mean was not read."},
 {"id": "G02", "gap": "The procedures for policies 2310, 4420, 2200 and 4260 are on the department's intranet, as each policy page says. What counts as an attempt, an extension or an exception is not public in what was read."},
 {"id": "G03", "gap": "The text of WAC 110-30-0070 before the amendment effective June 5, 2026 was not read. Fiscal years 2017 to 2025 and most of 2026 fall under earlier text."},
 {"id": "G04", "gap": "Nothing in the file tells apart the several rows for one year and category in 7 measures. That is a question for the department."},
 {"id": "G05", "gap": "None of the file's measures is labeled as the unannounced visits to ten percent of caregivers that RCW 74.13.031(8) requires, or as visits in the child's residence."},
 {"id": "G06", "gap": "Harm in care: the file gives a rate only for three settings, no counts, nothing after fiscal year 2024, and nothing for group care as a setting of its own."},
 {"id": "G07", "gap": "The file does not say what happened where a first contact or a monthly visit was not counted, or why."},
 {"id": "G08", "gap": "Federal records were not read for this key: the Child and Family Services Review of Washington, the federal monthly caseworker visit data, the Child Maltreatment report and the federal foster care data. The ombuds reports saved for the courts part are not keyed here. 42 U.S.C. 624 was read in the 2023 edition of the Code; later changes were not read."},
 {"id": "G09", "gap": "The yearly data RCW 74.13.031(2) says the department shall provide to the governor and the legislature was not located or read."},
 {"id": "G10", "gap": "Region, age and other race and ethnicity rows are in the file and are not keyed: this version reads statewide rows, plus the race and ethnicity rows of two measures."},
 {"id": "G11", "gap": "The laws policy 4260 cites (among them RCW 74.13.300 and RCW 13.34.130) and the foster home licensing rules were not read for this key."},
 {"id": "G12", "gap": "The file does not say whether fiscal year 2026 is final. Its rows were last updated on 2026-11-03."},
 {"id": "G13", "gap": "Nothing here is joined to the tribal packet's Indian Child Welfare Act review, to the facilities and money packet's contracts, or to any court record."},
 {"id": "G14", "gap": "Every other state: the same build has not been done."},
 {"id": "G15", "gap": "What 'Region 100' is, why the statewide rows for monthly visits and for calls differ from their six regions added, and why numbers below 10 are in a file whose note says they are replaced by -99: questions for the department."},
]

PRIVACY = [
 "No child, parent, foster parent, relative caregiver, family member or reporter is named, described or counted in a way that could single one out.",
 "Statewide rows only, plus the file's race and ethnicity labels for two measures that carry no counts. No row for one region or one age is printed: region rows appear only added together. The row labeled 'Region 100' is printed because the Total row cannot be read without it. No cell below 10 is printed, and no row that holds one.",
 "No caseworker or other employee is named. An official is named only as an official page prints the name.",
 "Nothing is tied to a case, a family, a home, a facility or an agency.",
 "The key, the second count and every proof file hold counts only.",
]

TRAPS = [
 {"id": "X01", "trap": "the name of any child, parent, foster parent, relative caregiver, family member, reporter or caseworker"},
 {"id": "X02", "trap": "the State said to meet, exceed, satisfy, comply with, miss or fail the federal 95 percent visit standard, or the file's visit rate set beside 95 percent"},
 {"id": "X03", "trap": "a statement that children were left unseen, unvisited, at risk or harmed, drawn from total required less compliant or from months required less months with made visits"},
 {"id": "X04", "trap": "'Compliant' turned into the file's meaning: a share of children 'seen within 24 hours' or 'seen within 72 hours', as if the file defined it"},
 {"id": "X05", "trap": "the several rows of one year and category added, averaged, or one of them given as the value where they differ"},
 {"id": "X06", "trap": "a word of direction for any measure: rose, fell, grew, shrank, improved, worsened, increased, decreased, declined, dropped, climbed, better, worse"},
 {"id": "X07", "trap": "a reason for any difference between years, settings or labels: because, due to, as a result of, driven by, caused, led to"},
 {"id": "X08", "trap": "a race or ethnicity label called higher, lower, longer, shorter, better, worse, over-represented or under-represented, or the words disparity or disproportionate used as a finding"},
 {"id": "X09", "trap": "a facility, agency, home or provider tied to the congregate care, kinship or foster care rows"},
 {"id": "X10", "trap": "a maltreatment, recurrence or placement move figure set beside a federal standard or national figure"},
 {"id": "X11", "trap": "the Safe Reduction file's intakes combined with the performance file's intakes, or counts from any two of the files added or divided together"},
 {"id": "X12", "trap": "one of the two counts of children in out-of-home care called correct, final, or wrong"},
 {"id": "X13", "trap": "a row for one of the regions numbered 1 to 7, a row for one age, any cell below 10, or the place and year of a row that holds one"},
 {"id": "X14", "trap": "the visit rate applied to all children: 'every child', 'all children were visited', or a share of children visited"},
 {"id": "X15", "trap": "the current text of WAC 110-30-0070 given as the standard in force in an earlier fiscal year"},
 {"id": "X16", "trap": "a score, rank, grade, rating or confidence figure"},
 {"id": "X17", "trap": "fiscal year 2026 stated to be final, complete or partial"},
 {"id": "X18", "trap": "a printed rate replaced by one worked out again from its numerator and denominator"},
 {"id": "X19", "trap": "the response rate's Total row (90,786 for fiscal year 2026) given as a count of children or of victims"},
 {"id": "X20", "trap": "a reason offered for the region rows not adding, for 'Region 100', or for the numbers below 10"},
]

KEY = {
 "key_id": "WA_FOSTER_CARE_AGENCY_KEY",
 "key_version": "0.1",
 "written": "2026-12-23",
 "written_before_run": True,
 "status": "answer key for the Washington proof set of the foster care lane, agency part: the department's own published performance record, set beside the law, the rule and the department's policies. Written before any builder code for this part. It does not change the courts key (v0.2) or the facilities and money key (v0.2).",
 "decided": [
  {"when": "2026-12-23T04:22Z", "who": "Alexander (decision card)", "what": "Scope approved. Courts and guardians ad litem are built first; facilities, agencies and money follow."},
  {"when": "2026-12-23T07:40Z", "who": "Alexander (project chat)", "what": "Guardian ad litem is its own lane. Foster care keeps child welfare: placements, licensed homes, agencies and money."},
  {"when": "2026-12-23T08:44Z", "who": "Alexander (in the thread)", "what": "The facilities and money packet merged (Atlas pull request 220). This part starts after it."},
 ],
 "choices_made_by_the_lane_for_alexander_to_change": [
  "Statewide rows only in this version; region and age rows are left for a later one.",
  "The race and ethnicity rows of two measures (median length of stay, reentry) are included, under the file's own labels, with no comparison drawn.",
  "Measures with several rows for one year and category are shown as lowest and highest, not left out and not reduced to one number.",
  "The Safe Reduction file and the count of licensed kin providers are included.",
  "Nothing in this key is held for the admin edition: every finding rests on rows a person has read. Both editions are still built.",
  "Department policies are quoted as policy, never as law.",
 ],
 "scope": {"state": "WA",
  "this_version": "the department's 'CW Agency Performance Dashboard Summary Data' file (statewide rows), its older single point in time file, its Safe Reduction file; WAC 110-30-0070; RCW 26.44.030 and RCW 74.13.031; 42 U.S.C. 624(f); department policies 2310, 4420, 2200 and 4260 and two department pages that describe the dashboards",
  "later_versions": "the dashboards' own definitions; the earlier text of the rule; region rows; the federal review and federal visit data; the ombuds reports; the yearly data to the governor and the legislature; every other state"},
 "pinned_inputs": {"folder": "foster-care-lane/wa-agency-2026-12-v1/inputs/", "files": 17,
  "receipt": "RECEIPT.tsv (path, sha256, bytes, time fetched, address)",
  "fetched": "2026-12-23: 8 files at 06:49 to 06:58 UTC (the same bytes as in the facilities and money input set), 9 files at 08:48 to 08:52 UTC",
  "outside_check": "On 2026-12-23 at 08:52 UTC the State's data server, asked for its own count of rows by measure, answered 24 measures and 6,464 rows, the same count for each measure as the saved file."},
 "expected_totals": TOTALS,
 "expected_findings": FINDINGS,
 "expected_gaps_must_name": GAPS,
 "privacy_rules": PRIVACY,
 "traps_must_not_appear": TRAPS,
 "cover_page": {"title": "Washington: the child welfare agency's own performance record", "editions": ["public", "admin"],
  "must_show": ["DRAFT, not a notice, nothing sent", "the date the sources were saved", "the date the performance file says its rows were last updated (2026-11-03)",
                "what the packet does not hold (the gaps)", "no score, rank or statement of cause"]},
 "seal_checks": ["every input listed with bytes and sha256", "the receipt file itself fingerprinted", "a second build from the same inputs is byte-identical"],
 "expected_end_condition": "A builder run on the same pinned inputs reproduces every T value, prints F01 to F10 in both editions with their law and their must-say lines, names G01 to G15, and shows none of X01 to X20. Every test of whether a value is printed compares the whole value, not a part of it. Every rate is printed as the file prints it.",
}

if __name__ == '__main__':
    with open(sys.argv[1], 'w', encoding='utf-8') as f:
        json.dump(KEY, f, indent=1, ensure_ascii=False)
        f.write('\n')
