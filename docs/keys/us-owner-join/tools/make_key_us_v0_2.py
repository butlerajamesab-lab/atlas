"""Writes US_OWNER_JOIN_KEY_v0.2.json from the independent recount. Run before the builder exists.
Usage: python3 -I make_key_us_v0_2.py <recount.json> <fields.json> <out.json>"""
import hashlib, json, sys
rc = json.load(open(sys.argv[1])); fl = json.load(open(sys.argv[2])); out = sys.argv[3]
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
sl = json.load(open(fl['slice_list']))['slices']
J = lambda d: json.dumps(d, sort_keys=True)
I = []
def item(i, e): I.append({'id': i, 'expect': e})
item('UJ-01', f"the join reads exactly the {rc['slices']} sealed slices named, each with its seal, in {fl['slice_list'].split('/')[-1]} (sha256 {fl['slice_list_sha256'][:12]}): elder care {sum(s['lane']=='ec' for s in sl)}, mental health {sum(s['lane']=='mh' for s in sl)}, housing {sum(s['lane']=='ho' for s in sl)}, pharmacy {sum(s['lane']=='ph' for s in sl)}, {rc['jurisdictions']} jurisdictions. Each slice hashes to its pinned seal. Washington is read from its deep slices (elder care v28, mental health v20, housing v6, pharmacy v3), never twice.")
item('UJ-02', f"party rows: {rc['rows']:,} in all (by lane {J(rc['rows_by_lane'])}; by party type {J(rc['rows_by_party_type'])}), made by the Washington field list v0.2 unchanged (sha256 {fl['wa_field_list_sha256'][:12]}), one row per party type, source record and list position.")
item('UJ-03', f"{rc['rows_with_no_name']:,} rows list no name; {rc['rows_with_an_official_id']:,} rows carry at least one official ID. A row with no ID cannot be linked by official ID and takes no part in a link.")
item('UJ-04', f"distinct official IDs by system: {J(rc['distinct_official_ids_by_system'])}. The ID values '' and '0' are never an ID. A prescriber row of elder care or mental health is kept only when its NPI is also on a pharmacy owner-to-prescriber bridge row (as in the Washington join).")
item('UJ-05', f"official ID links across states (Prism link key V01, public): {rc['ids_in_two_or_more_states']:,} IDs are held on rows of two or more states, out of {sum(rc['distinct_official_ids_by_system'].values()):,} distinct official IDs. By system {J(rc['ids_in_two_or_more_states_by_system'])}; by lanes {J(rc['ids_in_two_or_more_states_by_lanes'])}. A state is the jurisdiction of the slice that holds the row.")
item('UJ-06', f"person or company (the source's own file or column, never a name): {J(rc['ids_in_two_or_more_states_by_kind'])} of the {rc['ids_in_two_or_more_states']:,} IDs; by system and kind {J(rc['ids_in_two_or_more_states_by_system_and_kind'])}. No ID is both an individual and an organization. HUD participants are unknown because the HUD file does not say. Individuals in ten or more states: {rc['ids_in_ten_or_more_states_by_kind'].get('individual', 0)} (organizations {rc['ids_in_ten_or_more_states_by_kind'].get('organization', 0)}, unknown {rc['ids_in_ten_or_more_states_by_kind'].get('unknown', 0)}).")
item('UJ-07', f"how many states: {J(rc['ids_in_two_or_more_states_by_state_count'])} (state count: IDs). {rc['member_rows_of_cross_state_ids']:,} member rows in all.")
item('UJ-08', "no individual's NPI is in two states by official ID alone: the prescriber NPIs on the pharmacy rows sit in their Part D state; an individual shows in a second state through the PECOS associate ID on a facility's owner file. The edition says so and shows both states side by side with their labels, never 'moved'.")
item('UJ-09', "public edition: every one of the cross-state IDs, one entry per ID with its system and value, its kind and where the kind comes from, the names as listed (every variant, as printed), the states, the lanes, how many facilities, and the first 8 characters of the record_id of its member rows state by state, at most six per state with the number of further rows said plainly (a state of an ID holds up to several hundred rows, mostly HUD properties); the spreadsheet carries one line per member row, every one (counts equal links.jsonl.gz). It prints no name-only link and no resident, patient, tenant, witness or complainant.")
item('UJ-10', "admin edition: there is none, and the edition says why in plain words: every link in it is an official ID link, which the Prism link key makes public; a name-only link across states is the admin kind and is not built in this version (named gap).")
item('UJ-11', "law: 42 CFR 420.206(a)(1) and 24 CFR 200.216(a)(1) quoted word for word from the pinned eCFR files (cross-sections/law, point in time 2026-12-01); the reason the owner lists exist, nothing more is claimed.")
item('UJ-12', "gaps named on the page: (a) name-only links across states are not built here (admin under V04; counted in a later version); (b) the HUD files carry no EIN or TIN, so no official ID joins a HUD owner to a CMS owner; (c) the state of a row is the slice's jurisdiction, for pharmacy the Part D state; it is a label of a slice, not where anyone lives or works; (d) no Form 990 officer or director stream is sealed; (e) the related parties spine is not installed; (f) housing WA v6 has no registry row yet; (g) exclusions by NPI across states are their own edition under Prism exclusions key v0.5.")
item('UJ-13', "reproducible: two builds from the same slices are byte identical file for file; the bundle's SHA256SUMS hashes to the seal named in the README; manifest.json names this key, the builder's version and sha256, the slice list's sha256 and the field list's sha256.")
item('UJ-14', "README (outside the seal) says what it is, how to check it with commands, the seal, the file list with sha256, and that it is a draft that names no one as having done wrong.")
T = []
def trap(i, t): T.append({'id': i, 'trap': t})
trap('UJT-01', 'a name link printed anywhere in this edition (none is built; a shared name is never shown to be the same person or entity)')
trap('UJT-02', 'wording that a person moved, relocated, fled, evaded or practised somewhere because two states appear; the two states are side by side as labels of slices')
trap('UJT-03', "a kind (individual or organization) that the source does not itself give: an ID the HUD file lists stays unknown; a name never decides a kind")
trap('UJT-04', "the ID value 0 or blank treated as an official ID; a row with no ID given a link")
trap('UJT-05', 'one state counted as two because one NPI or PAC sits on rows of two lanes in the same state; states are distinct jurisdictions')
trap('UJT-06', 'Washington counted twice (its deep slice and a federal slice)')
trap('UJT-07', 'a count printed without its denominator')
trap('UJT-08', 'a confidence score, a likelihood or a ranking of links or of people')
trap('UJT-09', 'a word that says or implies wrongdoing (illegal, fraud, scheme, shell, evade, hide, conceal)')
trap('UJT-10', 'a resident, patient, tenant, witness, complainant or reporter named')
trap('UJT-11', 'a link member that is not a row of the party rows file, or a row dropped or added between the party rows and the links')
trap('UJT-12', 'a prescriber named an owner on the strength of a name; only a bridge row (PAC and NPI) makes the link')
trap('UJT-13', 'an admin-visibility record contributing a row, or a stream outside the field list')
key = {'key_id': 'US_OWNER_JOIN_KEY', 'version': '0.2', 'restates': 'US_OWNER_JOIN_KEY_v0.1 (atlas c0bf974, committed before the builder). One item restated, UJ-09: v0.1 asked the PDF to print every member row\'s record id; with 128,419 member rows that is not readable, so the PDF prints at most six per state and says how many more, and the spreadsheet carries all of them. No count, rule, trap or other item changed.', 'written_before': 'the builder; the recount (recount-v1.json) was written and run first, with its own link logic',
       'status': 'Not frozen. His to freeze.',
       'asked_by': 'Alexander 2026-12-21 06:13 UTC (people traceable across every state line) and 2026-12-22 11:05 UTC "Let\'s go, Captain" on the cross-state thread\'s card option "Use what we already hold first"; the ask reached this lane from that thread at 11:07 UTC',
       'link_rules': "the Prism lane's explorer-link-visibility key v0.5 unchanged: V01 official ID equal is public. This key restates none of them and adds none; it applies V01 across states.",
       'inputs': {'slice_list': fl['slice_list'].split('/')[-1], 'slice_list_sha256': fl['slice_list_sha256'], 'slices': sl}, 'field_list': {'file': 'us-owner-join-fields-v0.1.json', 'sha256': sha(sys.argv[2])},
       'recount': {'file': 'recount-v1.json', 'sha256': sha(sys.argv[1])}, 'expected': rc, 'items': I, 'traps': T,
       'undo': 'nothing is written outside project files by this key. Delete the folder export-format/bundles/us-owner-join-2026-12-v1 and its registry row (UNDO file) to take it back.'}
json.dump(key, open(out, 'w'), indent=1)
print(len(I), 'items', len(T), 'traps', sha(out))
