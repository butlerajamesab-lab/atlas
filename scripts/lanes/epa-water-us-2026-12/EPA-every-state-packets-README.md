# EPA lane: every-state water packets and the national roll-up

56 sealed packets (`xx-epa-water-2026-12-v3`: 49 states, the District of Columbia, five territories, the Navajo Nation) and one roll-up (`us-epa-water-2026-12-v3`).
Washington keeps its own, longer packet (`wa-epa-water-2026-12-v4`, built by `../epa-water-2026-12/`); the roll-up reads that one. Washington is also built
here in the every-state form, only as a cross-check, and that build is never placed.

Version 2 keeps everything in version 1 and adds three parts: visits EPA's file records at each permit, formal enforcement actions with their penalties, and complete
sanitary surveys of water systems. Inspectors' free-text comments are left out (Alexander, decision card, 2026-12-22 18:05 UTC).

Version 3 keeps every figure in version 2 and leaves out private people's names (Alexander, by voice, 2026-12-31 01:17 UTC). The words `[name left out]` stand in place of a name at 2,991 permits and 52 water systems, listed by number
in the key's two annexes. They cover every name the Explorer withholds (Alexander, decision card, 2027-01-02 09:28 UTC)
and a bare personal name on a permit still in force (849 permits; the choice of the project's coordinator, a Claude session, which Alexander can reverse). At a water system its name, organization and contact are left out, and the names on a federal order at it.
Copies of both annexes go in the pinned documents folder as `us/US_EPA_WATER_annex_names_left_out_v0.7.tsv` and `us/US_EPA_WATER_annex_system_names_left_out_v0.6.tsv`; the builder stops if one is missing or changed.

Reference: `docs/keys/epa-water/every-state/US_EPA_WATER_KEY_v0.7.json`. Its figures are version 0.4's, counted twice by separate code and committed before these builders.

| Step | Script | Notes |
|---|---|---|
| 1 | `extract_us_inputs_v1.py` | cuts EPA's national files by place, a `shared/` set of code lists, and a small `US/` cut for the roll-up |
| 2 | `build_epa_water_place.py` | one place, sealed |
| 3 | `build_epa_water_rollup.py` | checks each packet's seal first, then adds; a system shown in two packets is counted once |
| 4 | `render_epa_water_place.py` | HTML and PDF; stops if a page is wider than the paper or an admin item is present |
| 5 | `check_epa_water_places.py`, `check_epa_water_rollup.py` | read the key and EPA's national files; import nothing from the builders |
| 6 | `tamper_epa_water_places.py`, `tamper_epa_water_rollup.py` | one alteration at a time; caught only when the item aimed at fails |

Version 3, run of 2027-01-02, is in `results-2027-01-02.json`: 11,434 of 11,434 items at 57 places, 126 of 126 on the roll-up, two builds byte-identical, 124 of 124 and 72 of 72 altered copies caught. That run
used fresh copies of seven web pages, so its seals are not the ones to file; the file says which. No version 3 packet has been filed or published.

Version 2, results of 2026-12-22, are in `results-2026-12-22.json`: 10,807 of 10,807 items at 57 places, 126 of 126 on the roll-up, two builds byte-identical, 106 of 106 and 72 of 72
altered copies caught, with every seal. The first run of the places' altered copies caught 97 of 105 and showed two gaps in the checker, both fixed: a finding could carry
another finding's law sentence unnoticed, and the checker stopped when a cited record was missing. The shared bundle check passes everything except the blocked-name list,
which another lane holds and runs.

Counting rules that matter here: a visit or an action is one activity number, however many rows it has; a penalty is counted once per action; types ending "(IU)" are visits to
industrial users and are left out; EPA's 2026Q3 is its fiscal quarter, April to June 2026, so survey windows run back from 2026-06-30. Four actions name permits in more than
one place, so the places add up to more than the national count. Washington's packet carries no visits or actions for its 11 permits marked Expired; the roll-up reads
those from EPA's file and says so.

What the packets do not say: that a blank means nobody went, that a visit was a comprehensive inspection, that a system is past its own survey limit, what a permit marked Expired means for its facility, whether a state's own law continues a permit (read for Washington only), what an
order requires or whether it was met, or that one place is better or worse than another. Continued and Expired are never added together. EPA's file puts Wyoming's and the
District's water systems under WY and DC although EPA has primacy there; the roll-up says so and keeps them out of the "directly under an EPA region" group.
