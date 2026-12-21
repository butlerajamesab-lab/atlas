"""Writes WA_OWNER_JOIN_KEY_v0.2.json from the recount. Run before the builder exists. Usage: python3 -I make_key_v0_1.py <recount.json> <fields.json> <out.json>"""
import hashlib, json, sys
rc = json.load(open(sys.argv[1])); fl = json.load(open(sys.argv[2])); out = sys.argv[3]
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
I = []
def item(i, expect): I.append({'id': i, 'expect': expect})
item('OJ-01', 'the join reads exactly four sealed Washington slices, each named with its seal in wa-owner-join-fields-v0.2.json: ' + '; '.join(f"{k} {v['folder']} {v['seal'][:12]}" for k, v in fl['inputs'].items()) + '. Each slice passes sha256sum -c and its SHA256SUMS hashes to the pinned seal.')
item('OJ-02', f"party rows: {rc['rows']:,} in all (by lane {json.dumps(rc['rows_by_lane'], sort_keys=True)}; by party type {json.dumps(rc['rows_by_party_type'], sort_keys=True)}). One row per party type, source record and list position, by the field list. Graded: every row's name, role, ID values, address strings and facility equal the source record's own fields, found by record_id in that slice's data/records.json.")
item('OJ-03', f"{rc['rows_with_no_name']} rows list no name (CMS leaves the owner name fields blank on them). They stay as rows because the official ID is real; they print as 'the source lists no name for this ID', never with a name taken from anywhere else.")
item('OJ-04', "no row comes from a record whose visibility in its slice is admin; no record stream outside the field list contributes a row; the ID values '' and '0' are never an ID (HUD uses 0 for no management agent).")
item('OJ-05', f"official ID links (Prism link key V01, public): {rc['l1_links']} IDs sit on rows at two or more places (a place = a lane and a facility). Cross-lane {rc['l1_cross_lane']} (by lanes {json.dumps(rc['l1_cross_lane_by_lanes'], sort_keys=True)}; by ID system {json.dumps(rc['l1_cross_lane_by_system'], sort_keys=True)}). Within one lane, at two or more facilities: {json.dumps(rc['l1_within_lane_by_lane'], sort_keys=True)}. Every one is visibility public and names the system, the value, every member row and every facility.")
item('OJ-06', f"distinct official IDs by system: {json.dumps(rc['distinct_official_ids_by_system'], sort_keys=True)}. A PECOS associate ID is one number space across the owner files and the enrollment files; the pharmacy lane's owner-to-prescriber bridge row carries both the owner's PAC and the prescriber's NPI.")
item('OJ-07', f"name links (Prism link key V04, admin): {rc['name_groups_cross_lane']} names appear on party rows of two or more lanes that no official ID connects (by lanes {json.dumps(rc['name_groups_name_only_by_lanes'], sort_keys=True)}), {rc['name_group_member_rows']} member rows. Names are compared as V02 normalizes them (uppercase, punctuation to spaces, one space) and are never reordered or standardized. Each is admin, label shared_detail_not_identity, reason name_only.")
item('OJ-08', f"name and address links (V02, V02b, public): {rc['name_groups_public_v02']} by exact street and ZIP, {rc['name_groups_public_v02b']} after postal standardizing. Only {rc['rows_with_street_and_zip']:,} rows carry a street and ZIP at all, all of them elder care owner organizations; the housing slice lists a city and state for a HUD owner or agent and no street, a county deed party has no address, so a name and address match across lanes cannot be tested. The edition says so.")
item('OJ-09', f"address-only links (V09, admin): {rc['address_only_groups']} groups. Same street and ZIP, different names, in two lanes.")
item('OJ-10', "public edition: prints a party only when its row is in an official ID link; every printed party line carries the first 8 characters of its record_id; prints counts and no names for the admin name links; never prints a county deed party, a Seattle registration contact or a buyer organization (none has an official ID).")
item('OJ-11', "admin edition: public edition plus every admin name link with every member row (name as listed, party type, role as listed, facility, record_id) and every address-only link.")
item('OJ-12', "two spreadsheets: wa-owner-join-public.csv has one line per member row of every official ID link; wa-owner-join-admin.csv has the same lines plus one per member row of every admin link, each marked admin with its reason. Counts equal the data files line for line.")
item('OJ-13', "law: 42 CFR 420.206(a)(1) and 24 CFR 200.216(a)(1) quoted word for word from the pinned eCFR files (cross-sections/law, point in time 2026-12-01); named as the reason the owner lists exist, nothing more is claimed from them.")
item('OJ-14', "gaps named on the page: (a) no street address on the housing side, so no name and address test across lanes; (b) no EIN or TIN in the HUD files, so no official ID joins HUD owners to CMS owners; (c) county deed parties and Seattle contacts are written 'last first' or 'first last' and are not reordered, so a person is matched only when both files write the name the same way; (d) no IRS Form 990 officer or director stream is sealed, so nonprofit boards are not in; (e) the related parties spine is not installed in the explorer yet; (f) the housing WA v6 registry rows are not written yet; (g) the pharmacy bridge covers Washington Part D prescribers only.")
item('OJ-15', "reproducible: two builds from the same four slices are byte identical file for file; the bundle's SHA256SUMS hashes to the seal named in manifest.json; manifest names this key, the builder's version and sha256, the four input seals and the field list's sha256.")
item('OJ-16', "README (outside the seal) says what it is, how to check it with commands, the seal, the file list with sha256, and that it is a draft that names no one as having done wrong.")
T = []
def trap(i, t): T.append({'id': i, 'trap': t})
trap('OJT-01', 'a name link printed in the public edition')
trap('OJT-02', 'a county deed party, a Seattle registration contact or a buyer organization printed in the public edition')
trap('OJT-03', 'two rows called the same person or the same company on a name link: the words are same name, not shown to be the same person or entity')
trap('OJT-04', "a row from an admin-visibility record, or a stream outside the field list")
trap('OJT-05', "the ID value 0 or blank treated as an official ID")
trap('OJT-06', 'a name group in one lane only counted as a cross-lane link')
trap('OJT-07', 'a prescriber called an owner on the strength of a name; only the bridge row (PAC and NPI) does that')
trap('OJT-08', 'a kind (individual or organization) that the source record does not itself give: a county party stays person_or_unrecognized_organization')
trap('OJT-09', 'a count printed without its denominator')
trap('OJT-10', 'a confidence score, a likelihood or a ranking of links')
trap('OJT-11', 'a word that says or implies wrongdoing (illegal, fraud, scheme, shell, evade, hide)')
trap('OJT-12', 'a resident, patient, tenant, witness, complainant or reporter named')
trap('OJT-13', 'a row dropped or added between the party rows file and the links (every link member exists as a row)')
trap('OJT-14', 'an address-only or name-only link given the label official_id')
key = {'key_id': 'WA_OWNER_JOIN_KEY', 'version': '0.2', 'restates': 'WA_OWNER_JOIN_KEY_v0.1 (atlas 02c769f, committed before any builder). The field list was corrected in two facility references after reading the records (wa-owner-join-fields-v0.2.json says which); no builder had run, and no count in the recount changed (recount-v1.json and recount-v2.json are identical in every value). Item OJ-01 now names the v0.2 field list; every other item and every trap is carried word for word.', 'written': '2026-12-21', 'written_before': 'the builder (build_owner_join.py) exists; counts are the independent recount (recount-v2.json), not the builder',
       'status': 'Not frozen. His to freeze.',
       'asked_by': 'Alexander, 2026-12-21 18:48 UTC: "Run it." (the complete Washington cross-lane owner join, joined by official ID across elder care v28, housing including the WA v6 names version, mental health and pharmacy)',
       'link_rules': 'the Prism lane\'s explorer-link-visibility key v0.5 (prism docs/keys): V01 official ID equal is public; V02 and V02b name and address equal is public; V03 a name printed in the entity\'s own record is public on that entity\'s own key; V04 name equal only across separate filings is admin; V09 address equal with names different is admin. This key restates none of them and adds none.',
       'inputs': fl['inputs'], 'field_list': {'file': 'wa-owner-join-fields-v0.2.json', 'sha256': sha(sys.argv[2])}, 'recount': {'file': 'recount-v2.json', 'sha256': sha(sys.argv[1])},
       'expected': rc, 'items': I, 'traps': T,
       'undo': 'nothing is written outside project files by this key. Delete the folder export-format/bundles/wa-owner-join-2026-12-v1 and its registry rows (UNDO file) to take it back.'}
json.dump(key, open(out, 'w'), indent=1, sort_keys=False)
print(len(I), 'items', len(T), 'traps', sha(out))
