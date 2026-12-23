# HUD's last three inspections of each property

HUD's multifamily inspection file dated December 1, 2026 lists up to three inspections for each property. Every housing packet and the national roll-up now carry it.

**Order of work.** First recount, key v0.1 (draft); a second recount written apart from the first; key v0.2, national key v0.12 and Washington key v0.10, committed before any builder code. National key v0.13 adds only the seal of Washington's eighth version, which the roll-up pins, and says why an older trap is restated.

**What the second recount changed.** Two latest scores both under 60: 189 properties nationally, not 190. One District of Columbia property (800054049) has an inspection without a score listed between the two, so the pair is not known and not counted.

**Rules held by the checks.** The score is HUD's published score, always with its date, never ranked, averaged or read as a trend. A score with no letter does not say whether hazards were found. A listed inspection without a score is blank, never 0. The file does not say whether HUD referred any property. Where the Excel and PDF editions print different inspections, both are shown and the property is in no other count.

| Step | Script | Result (proof/) |
| --- | --- | --- |
| One packet, start to finish | scripts/run_state_history.sh | packet-checks.json: 52 packets, 12 of 12 shared checks, 16 of 16 layer items |
| Nothing else changed | scripts/split_history_layer.py | 0 other differences in all 52 |
| Altered copies | scripts/tamper_history_layer.py | Washington, Alabama and Ohio, 33 of 33 each. The other states were not altered-copy tested |
| Roll-up v8 | ../national/scripts/rollup_v8_final.sh | grade-rollup-v0.13.json 111 of 111; altered copies 81 of 81 |
| Earlier full graders, layer lifted out | wa- and al-earlier-grader files | only the restated trap fails (NX40 repeats it) |
| Placing | scripts/place_history.py | packets-results.json |

**Not held.** Older inspections, and more than one inspection of a public housing development, are in files on HUD's research site that are not yet pulled.
