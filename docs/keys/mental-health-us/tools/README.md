# Tools for the US mental health federal slices

These are the files that built and printed the 52 slices (one per jurisdiction) and the national roll-up. Each was built
after the key version it answers to: key v0.1 (0f49d16), key v0.2 (ff4730a, merged in PR 152) and key v0.3 (27188f0, the public money spine in every slice, on Alexander's standing rule of 2026-12-20 03:23 UTC that what WA carries every state carries).

| File | sha256 (first 8) | What it does |
| --- | --- | --- |
| build_mh_federal_slice.py | 7ba0ee11 | Builder 0.3.0 (key v0.3): adds every FY2024 hospital cost report (CMS HCRIS, form 2552-10) of the jurisdiction's psychiatric hospital CCNs of any status and of its general hospitals with psychiatric unit beds (those labeled whole_hospital_not_psych_unit, with line 40 Subprovider - IPF), the public money spine keyed by CCN, totals N33 to N36 (roll-up N37 to N40), the four form quotes and the gaps that go with them. Writes folders ending -v2. Its WA slice reproduces WA bundle v14's money spine record for record. |
| build_mh_federal_slice_0.2.0.py | 29429c78 | Builder 0.2.0, which built the published v1 slices: one slice per jurisdiction, and the roll-up with `--rollup`. N19 counts LEIE rows plus NPIs (key v0.2), and the slim index lists only roster CCNs and the entities a spine row points to (trap X19). |
| build_mh_federal_slice_0.1.0.py | 8f624853 | Builder 0.1.0 (first full build, superseded before anything was published). Kept so that build can be repeated. |
| build_mh_federal_slice_0.1.1.py | 434b3b8e | 0.1.1 changed only the roll-up: its pins moved into manifest.json, because shared check 11 has no pins file in its layout. |
| render_mh_federal_readable.py | 2573cb12 | Readable PDF (v2 slices): the fea8282d version below plus one In short line and one synopsis clause about the fiscal year 2024 cost reports (a general hospital's covers the whole hospital, not the psychiatric unit alone), and HCRIS in the roll-up's sources line. fea8282d is in git history and made the v1 PDFs. Readable PDF of a slice or the roll-up, in public and admin editions. Made from the WA renderer (c68c59db). Place names, the plain-words synopsis and the In short lines come from each slice's own sealed totals. The public edition also leaves admin-marked records out of the appendices and says how many, where they would be. Node now runs in the caller's working directory, so Playwright installed in the checkout is found (before, it ran in /tmp). Both changes came from the Codex review on PR 153. Earlier versions in this PR (fc6046f1, 1fe71814) are in git history; the published PDFs are made with this version. |
| copy_shared_modules.sh | 3f85e840 | Copies bundle_core.py and slice_parts.py beside the builder from the export lane's tools folder, and stops if either is not the exact version the slices were built with. |
| check9_lists_federal.py | cdfa8834 | Builds each slice's private owner-name screen for shared check 9: the screen given as its second argument, minus the names found inside names the slice carries on purpose (Part D prescribers, CMS owner individuals). The lists stay private. Only their counts are published. The published slices used blocked_names_v3.txt (2,060 names), a superset of the builder's blocked_names.txt (2,011), so check 9 screened at least every name the builder screens. The first version (8521ddf2) read that file from a fixed path; given the same file as an argument, this one makes all 52 lists byte for byte the same (Codex review on PR 153). |
| qcor_us_extract.py | 8e743c04 | Streams the national QCOR hospital CMS-2567 xlsx and keeps the header plus every row at a roster CCN. The key's recount reads this extract. The builder reads the xlsx itself. |

The builder imports two shared modules that belong to the export lane and live in export-format/tools in project files:
bundle_core.py (88ff591d) and slice_parts.py (dd6a4a63). They aren't committed here. Copy them beside the builder first;
the builder runs with `python3 -I`, which ignores PYTHONPATH, so it only finds them in this folder:

    sh copy_shared_modules.sh /mnt/project-files/export-format/tools

The script stops if either file is a different version. Tested 2026-12-20: a fresh copy of this folder plus that step
rebuilt the AK slice to the same seal as the build being published (e16445fb...). The shared checker is check_bundle.py. It is 613d16d0, or c986612b,
which adds only the optional `--system-name-streams` flag; that flag is not used for these slices. The v2 slices were checked with 909991e2, which adds only optional handling of compressed explorer copies (.gz); the v2 slices carry none.

Rendering needs Node with Playwright, installed globally or in the folder you run from; run it from a folder you trust.

Run (inputs.json maps key, pos, iqies, layout, ipf, ipfs, ipfn, enr, own, qcorx, partd, partdmeth, leie; builder 0.3.0 also hcris, form2552, instr2552 and v1_parent, the folder that holds the v1 slices, read only to name each slice's predecessor seal):

    python3 -I build_mh_federal_slice.py inputs.json <private_dir> <out_parent> ALL
    python3 -I build_mh_federal_slice.py inputs.json <private_dir> <out_parent> --rollup <slices_parent>
    python3 -I check9_lists_federal.py <slice_bundle> <private_dir>/blocked_names_v3.txt <private_out>/<ST>.txt
    python3 -I ../grade_mh_federal_key.py slice ../US_MENTAL_HEALTH_FEDERAL_SLICE_KEY_v0.3.json <slice_bundle> <ST> <replay_bundle>
    python3 -I ../grade_mh_federal_key.py rollup ../US_MENTAL_HEALTH_FEDERAL_SLICE_KEY_v0.3.json <rollup_bundle> <slices_parent> <replay_bundle>

The builder checks its totals against the key's recount while it runs. It stops rather than seal a slice the key disagrees
with, and it also stops if the exclusions spine rows differ from N19 or the slim index entities differ from the roster plus
the spine-pointed entities. Builder 0.3.0 also stops if the money spine rows differ from N36, and the roll-up stops if N37 to N40 differ from the key.
