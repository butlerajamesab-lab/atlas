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

## Version 0.4 (2026-12-22): visits, formal actions and sanitary surveys

Written before the every-state builder was changed. Every figure, quote, trap and list of version 0.2 is kept. There is no version 0.3 here: that number was used by a draft that was withdrawn and never published.

"2026 third quarter" in EPA's drinking water file is EPA's fiscal quarter, April to June 2026. The next packets say so in words.

| File | What it is |
|---|---|
| US_EPA_WATER_KEY_v0.4.json | version 0.2 plus the three new subjects, EPA's own notes on each place's data, and where each quoted rule applies |
| US_EPA_WATER_annex_major_permit_visits_v0.4.tsv | 6,845 major permits (6,289 in force, 556 marked Expired) with the latest visit |
| US_EPA_WATER_annex_formal_actions_after_end_date_v0.4.tsv | 1,756 permit-and-action rows dated after the permit's end date |
| US_EPA_WATER_annex_community_systems_without_a_survey_in_five_years_v0.4.tsv | 1,241 community systems |
| US_EPA_WATER_annex_surveys_at_systems_with_an_unaddressed_violation_v0.4.tsv | 4,221 rows, one per system in its group |
| epa_water_us_oversight_recount_v1.py | first count, standard library |
| epa_water_us_oversight_second_count_v1.py | second count, SQL, written separately |
| make_us_epa_water_key_v0_4.py | writes the key |
| check_us_epa_water_key_oversight_v1.py | nothing lost from 0.2, parts add up, lists match counts, EPA's notes are EPA's words, Washington equals its key v0.6 |
| tamper_us_epa_water_key_oversight_v1.py, tamper_results_oversight_v0.4.json | 28 altered copies of the key and its lists |

Results: new second count 1,944 of 1,944 comparisons agree; old second count 3,488 of 3,488; new checks 1,869 of 1,869; old checks 1,730 of 1,730; altered copies 28 of 28 caught, unaltered key passes. 10 of the 28 are seen only by the second count, which reads EPA's raw files, and 6 only by the checks, so both must be run.

What differs from Washington:
1. A blank is not proof that nobody went. EPA's file shows a visit at 1 of Oregon's 72 major permits in two years. EPA's own page says Oregon's data is accurate according to state databases, except actual inspection dates for stormwater permits, so the low count is printed as the file has it and no reason is given. EPA's note is quoted beside the counts at the 12 places where it bears on them.
2. 556 major permits are marked Expired, not in force. They are counted beside the majors in force, never added in.
3. The yearly visit rule (40 CFR 123.26) speaks of state programs, and the three and five year survey rule (40 CFR 142.16) of states. Neither is quoted as a duty where EPA does the work.
4. 1,263 formal actions carry no date and are never placed before or after an end date. 527 visits have no usable date. Neither is corrected.
5. 719 survey rows in five states are dated after June 30, 2026. They count, and the packets say so. The plan of 2026-12-22 left them out and gave 43,671 and 48,094 community systems surveyed in three and five years; the right figures are 43,736 and 48,101 of 49,342.
6. One action can name permits in more than one place (4 do). It is shown in each and counted once in the nation.

## Version 0.5 (December 31, 2026): private people are not named

Alexander, by voice, 2026-12-31 01:17 UTC: "I said system side names only." The decision card of 2026-12-22 14:36 UTC, quoted in version 0.4, was not their choice and is marked void in the key.
No figure changed. The key adds a list of 1,831 permits, by number and without names, where the holder's name, the facility name or both are left out.

| File | What it is |
|---|---|
| US_EPA_WATER_KEY_v0.5.json | version 0.4 plus the names rule, a count for each place, and trap X25 |
| US_EPA_WATER_annex_names_left_out_v0.5.tsv | 1,375 permits held for one home; 456 where EPA's file does not show which side the name is on, in four kinds |
| make_private_household_list_v1.py | makes 1,369 of the 1,375; the other rows were added by reading, by permit number |
| make_us_epa_water_key_v0_5.py | writes the key |

The first list had 1,792 permits. 36 were added the same day, after the first build: 2 on a recount and 34 when the names still standing were read again.

3 more were added on January 2, 2027, when a check that shares no code with the first read the names still standing: a person's full name in the facility field of a
company's site (PAD060021, MO0128228, both "not clear"), and one home's street address (PA0284874, "one home"). The list maker passed over the last one because the road is
called Airport, a word it takes for a works. Rows of the same kinds were already on the list.

A judgment made by reading names can miss one. Mines, quarries, mobile home parks, shops and other clear businesses stay named even when one person runs them.

## Version 0.6 (January 2, 2027): the same names stay out as on the Explorer

Alexander, decision card, 2027-01-02 09:28 UTC: the water packets also leave out every name the Explorer withholds. No water figure changed.

| File | What it is |
|---|---|
| US_EPA_WATER_KEY_v0.6.json | version 0.5 plus the longer lists, a count for each place, and trap X25 widened to water systems |
| US_EPA_WATER_annex_names_left_out_v0.6.tsv | 2,142 permits: the 1,831 of version 0.5, 287 more from Prism's key `private-names-withheld` v0.1, 9 permits that carry the same bare personal name as one of those, and 15 unclear facility names at sites a company holds |
| US_EPA_WATER_annex_system_names_left_out_v0.6.tsv | the 52 water systems of that key. A system's name, organization and contact are left out |
| make_names_left_out_lists_v0_6.py | makes both lists |
| make_us_epa_water_key_v0_6.py | writes the key |

At the 287 both the holder's and the facility's name are left out, because the Explorer shows no name at those numbers. The 9 are in force, and the Explorer lists only permits past their end date, so its key could not hold them; they were found by looking for every withheld name in the built packets.
At the 15 the company stays named and only the facility name is left out.

24 of the 287 carry a name that reads as a town, a public agency or a company. They stay out because the choice was to match the Explorer, and they can come back once judged, in both places at once:
AL0060771, LA0109452, MD0000311, MI0060078, MS0020176, MS0024163, MS0024295, NY0036994, NY0268208, NY0284122, OK0036161, PA0114596, PA0609781, PAC700014, RI0022942, TX0132471, VAM082005, VT0000051, VT0101168, VTS002319, WV1021818, WV1021940, WV1028472, WY0024953.

Undo: point the builder and checker back at version 0.5, which is unchanged.

## Version 0.7 (January 2, 2027): bare personal names on permits still in force

The project's coordinator (a Claude session) made this choice on 2027-01-02 09:58 UTC. It is not Alexander's, and Alexander can reverse it. No water figure changed.

| File | What it is |
|---|---|
| US_EPA_WATER_KEY_v0.7.json | version 0.6 plus the longer permits list and its counts |
| US_EPA_WATER_annex_names_left_out_v0.7.tsv | 2,991 permits: the 2,142 of version 0.6 and 849 permits in force whose holder field is a personal name and nothing else |
| make_names_left_out_list_v0_7.py | makes the list |
| make_us_epa_water_key_v0_7.py | writes the key |

The Explorer lists only permits past their end date, so version 0.6 left these in. At 778 of the 849 the facility stays named and only the holder's name is left out.
At the other 71 the facility name carries the same person's name, and both are left out. A company that only shares the surname stays named (46 permits).

This is narrower than the earlier rule, which named the people who run a site. 260 of the 849 are in South Carolina, where the holder field often holds a plant's contact person. A person EPA names
together with a company or agency stays named. Names were picked by reading, so the list can miss one, and it can hold a business that is named like a person.

Undo: point the builder and checker back at version 0.6, which is unchanged. The water systems list is still version 0.6.

## Version 0.8 (January 2, 2027): every name is printed again

Alexander, project thread, 2027-01-02 11:04 UTC, about the whole body of work: "Make sure not to leave out any names, addresses, places, or things. We can always obscure stuff later if we need to, but it has to be in the
audits that are being exported. This has to be transparent straight through for any inspector of our work to corroborate." The project's coordinator (a Claude session) reads this as covering these packets. It replaces the
names rules of versions 0.5, 0.6 and 0.7. No water figure changed.

| File | What it is |
|---|---|
| US_EPA_WATER_KEY_v0.8.json | version 0.7 without the left-out counts, and with the new names rule. Its figures, quotes and findings equal version 0.4's |
| make_us_epa_water_key_v0_8.py | writes the key, and stops if a figure differs from version 0.4 |

The lists stay, by number only: `US_EPA_WATER_annex_names_left_out_v0.7.tsv` (2,991 permits) and `US_EPA_WATER_annex_system_names_left_out_v0.6.tsv` (52 water systems). No packet reads them now.
To obscure names later: commit a983f66 holds the builders and checkers that read these lists, and key v0.7 is the key they answer to.

Still not carried: a water system contact's e-mail, phone, fax and street address; inspectors' free-text comments (Alexander, decision card, 2026-12-22 18:05 UTC).

Alexander, project chat, 2027-01-02 11:06 UTC: "The only way this works is if we're using the verbatim text, setting it side by side to the verbatim text of other agencies." So EPA's two order summaries that hold e-mail
addresses (06-2011-1240, 04-2025-5008) are verbatim again. Versions 0.2 to 0.7 replaced those addresses.

This repository is public. It holds no name from the lists, and the packets that print them are not kept here.

## Version 0.9 (January 2, 2027): the system side in full, and no one else named

Alexander, project chat, 2027-01-02: "If the government prints it, we print it." (12:55:22 UTC). "Essentially all system side names. Anybody not on system side being squashed by system not named." (12:55:39 UTC).
"No naming done to ours." (12:58:16 UTC). The project's coordinator (a Claude session) reads the first two as adding contact details and inspectors' comments, and the last as leaving out the names on permits for one home.
No earlier water figure changed.

| File | What it is |
|---|---|
| US_EPA_WATER_KEY_v0.9.json, ../WA_EPA_WATER_KEY_v0.8.json | the keys, with the new counts and names rule |
| US_EPA_WATER_annex_home_permits_v0.9.tsv | 1,375 permits for one home, by number (the "home" rows of the v0.7 list) |
| US_EPA_WATER_annex_comment_names_left_out_v0.9.tsv | 7 places in 3 comments where a resident, tenant, customer or person who complained is named: system, visit and position, never the name |
| count_contacts_and_comments_v1.py, recount_contacts_and_comments_v1.py | two counts by separate code; they agree at all 58 packets |
| US_EPA_WATER_contacts_and_comments_counts_v0.9.json | the counts |
| make_us_epa_water_key_v0_9.py | writes both keys, and stops if an earlier figure changes |

Added: a water system contact's e-mail, phone, fax and mailing address; a facility's street address; inspectors' comments on complete sanitary surveys. Still not carried: the evaluation codes of a site visit, the security one among them.

Where it is printed: the last part of report 01. The first wording of this version gave it a report of its own, and a trial build showed that the shared bundle check allows no sixth report file. The keys' wording changed to fit; no count, quote or name rule did.

Limits: EPA has no field that says a permit is for one home or that a person in a comment is a resident. Both lists were made by rules and by reading, and can miss a name.

Undo: point the builders and checkers back at key v0.8 (and v0.6 for Washington), which are unchanged.
