# EPA water, every state: answer key v0.1

Written 2026-12-22, before any every-state builder. Not frozen. 57 places: 50 states, DC, five territories and the Navajo Nation.
Permits as of 2026-12-20, drinking water 2026 third quarter, federal cases 2026-12-19. The dates are never combined.

| File | What it is |
|---|---|
| US_EPA_WATER_KEY_v0.1.json | the key: figures per place, national figures, quotes, gaps, traps, when each finding prints |
| US_EPA_WATER_annex_*_v0.1.tsv | the lists behind the counts, by official ID: 7615 violation rows, 1,113 system-and-order pairs, 1,751 EPA-run system rows |
| epa_water_us_recount_v1.py | first count, standard library, from EPA's national CSV files |
| epa_water_us_second_count_v1.py | second count, SQL, written separately; compares every figure and every list row |
| make_us_epa_water_key_v0_1.py | writes the key from the first count and EPA's own pages |
| check_us_epa_water_key_v1.py | sums, quotes, EPA's published backlog report, the lists, and equality with the Washington key |
| tamper_us_epa_water_key_v1.py, tamper_results_v0.1.json | 18 altered copies of the key |
| national_csv_sha256.txt, pinned_documents_sha256.txt | fingerprints of what was read (zips: ../source_zips_sha256.txt) |

Results: second count 3,488 of 3,488 comparisons agree; key checks 1,707 of 1,707; altered copies 18 of 18 caught, unaltered key passes.

## What does not work the way Washington did
1. Permits past their end date carry two EPA status words. Washington marks 277 Continued and 11 Expired. Nationally it is 8,561 Continued and 5,531 Expired, and 16 places have more Expired than Continued (Wisconsin 162 and 1,073). Both are shown, side by side, never merged. The file does not say what Expired means for a given permit.
2. EPA's 2025 backlog report is close to the file (within 10 percent, or under 10 permits) in 38 of 48 places when the three statuses are taken together, and in 31 when Expired is left out. The other ten (AZ CO IN ME MO NY PA SC VA WV) get no headline percentage.
3. EPA issues the permits in MA, NH, NM, DC, PR, GU, AS, MP and the Navajo Nation, and runs drinking water in WY and DC.
4. 617 of 908 active EPA-run water systems list no state. They are tied by EPA's tribe code, otherwise by ID number, and shown apart with the basis on each row. 40 systems, none active, cannot be placed.
5. 296 of the 1,113 system-and-order pairs are dated on or after the first listed violation began. They are shown apart; neither group is said to cover a violation.
6. Each state's own rule on continued permits has not been read, except Washington's.

The Washington packet and its key v0.5 are unchanged by this key; the two agree on everything they both count.

## Undo
Documents and scripts only. Reverting the commit removes them. No database is touched.

## Version 0.2 (2026-12-22)

One rule changed and no figure. EPA's case file holds staff e-mail addresses inside two order summaries (06-2011-1240, 04-2025-5008). Each address is replaced by the words `[e-mail address left out]`; the rest of the summary is printed whole. The every-state checker found this on the first build. The annexes and the two counts are the ones from version 0.1.
