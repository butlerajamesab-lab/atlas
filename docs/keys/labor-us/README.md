# Wages and workplace safety, national: first sample (v0.1, proposed)

Written 2027-01-02, before any builder code. Alexander has not approved these findings, and nothing here is on the Explorer.

- `US_LABOR_SAMPLE_KEY_v0.1.json`: six proposed findings. Each has the rule's own words, the counting rule, the counts, one example row from the Department of Labor (DOL), and what it doesn't prove. It also holds the counts of what is really held, the official IDs, and the traps.
- `pull_labor_us_sample_v0.1.py`: pulls the sample rows from DOL. Files only, no database.
- `key_recount_labor_us_v0.1.mjs` and its output: a second count that shares no code with the first, plus a word-for-word check of each quote.

The raw rows are in the project files, under `labor-us-sample-2027-01-02/`, not in this public repository, because some employer names are people's names.

**Sample.** 8,378 wage cases whose findings period ended in 2024, in every state. 152 fatality or catastrophe inspections opened January to March 2024, in 23 states with no OSHA-approved state plan. That list of states is from Claude's own knowledge and was not checked against OSHA's page.
