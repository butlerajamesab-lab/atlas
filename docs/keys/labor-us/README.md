# Wages and workplace safety, national

Alexander chose "Build all six" on 2027-01-02: every state, as a draft, with nothing on the Explorer until they say so.

**Nationwide (v0.2)**
- `US_LABOR_KEY_v0.2.json`: the six findings, each with the rule's own words beside the Department of Labor's (DOL) own field text, the counting rule, what it can't show, and the counts for the nation and every place. It also fingerprints the three source files.
- `pull_labor_us_v0.2.py`: pulls every wage case, every fatality or catastrophe inspection, and every citation from those inspections.
- `key_count_labor_us_v0.2.py`: the first count. `key_recount_labor_us_v0.2.mjs` and its output: a second count that shares no code with it, plus a word-for-word check of each quote.
- The builder and its checker are in `scripts/lanes/labor-us-2027-01/`. Tests: `test/laborUsRecords.test.js`.

The key file now holds v0.3: the wording was rewritten in plain words and two rule quotes were corrected after a full reading. No count changed. `changed_from_v0.2` in the key lists each change.

**First sample (v0.1)**, kept as it was: `US_LABOR_SAMPLE_KEY_v0.1.json`, `pull_labor_us_sample_v0.1.py`, `key_recount_labor_us_v0.1.mjs` and its output. One correction: v0.1 said 152 inspections, but 21 of those records are coded "no inspection". Its finding counts stand.

The raw rows and built records are in the project files, not in this public repository, because some employer names are people's names. The records print every name and address as DOL printed them, and mark the names that may be a person's.
