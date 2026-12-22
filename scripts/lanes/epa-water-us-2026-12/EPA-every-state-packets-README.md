# EPA lane: every-state water packets and the national roll-up

56 sealed packets (`xx-epa-water-2026-12-v1`: 49 states, the District of Columbia, five territories, the Navajo Nation) and one roll-up (`us-epa-water-2026-12-v1`).
Washington keeps its own, longer packet (`wa-epa-water-2026-12-v2`, built by `../epa-water-2026-12/`); the roll-up reads that one. Washington is also built
here in the every-state form, only as a cross-check, and that build is never placed.

Reference: `docs/keys/epa-water/every-state/US_EPA_WATER_KEY_v0.2.json`, counted twice by separate code and committed before these builders.

| Step | Script | Notes |
|---|---|---|
| 1 | `extract_us_inputs_v1.py` | cuts EPA's national files by place, a `shared/` set of code lists, and a small `US/` cut for the roll-up |
| 2 | `build_epa_water_place.py` | one place, sealed |
| 3 | `build_epa_water_rollup.py` | checks each packet's seal first, then adds; a system shown in two packets is counted once |
| 4 | `render_epa_water_place.py` | HTML and PDF; stops if a page is wider than the paper or an admin item is present |
| 5 | `check_epa_water_places.py`, `check_epa_water_rollup.py` | read the key and EPA's national files; import nothing from the builders |
| 6 | `tamper_epa_water_places.py`, `tamper_epa_water_rollup.py` | one alteration at a time; caught only when the item aimed at fails |

Results of 2026-12-22 are in `results-2026-12-22.json`: 7,244 of 7,244 items at 57 places, 93 of 93 on the roll-up, two builds byte-identical, 49 of 49 and 42 of 42
altered copies caught, with every seal. The shared bundle check passes everything except the blocked-name list, which another lane holds and runs.

What the packets do not say: what a permit marked Expired means for its facility, whether a state's own law continues a permit (read for Washington only), what an
order requires or whether it was met, or that one place is better or worse than another. Continued and Expired are never added together. EPA's file puts Wyoming's and the
District's water systems under WY and DC although EPA has primacy there; the roll-up says so and keeps them out of the "directly under an EPA region" group.
