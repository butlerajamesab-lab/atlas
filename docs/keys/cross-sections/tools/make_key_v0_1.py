"""Writes US_CROSS_SECTION_EDITIONS_KEY v0.1 from the independent recount (before any builder).
Usage: python3 -I make_key_v0_1.py <recount.json> <slices.json> <out.json>"""
import hashlib, json, sys
rc = json.load(open(sys.argv[1])); sl_path = sys.argv[2]
sha = lambda b: hashlib.sha256(b).hexdigest()
LAW = {k: [(x['cite'], x['file'], x['quote']) for x in v] for k, v in json.load(open('/mnt/project-files/cross-sections/law/law-quotes-v0.1.json')).items()}
NO_RULE = 'No rule is claimed for this cross-section: it sets records side by side (documented_anomaly), and its page says so.'
items, eds = [], {}
for sp, v in sorted(rc['spines'].items()):
    e = 'us-cross-section-' + sp.replace('_', '-') + '-2026-12-v1'
    eds[sp] = e
    p = sp.upper()[:3]
    items += [
     {'id': f'{p}-01', 'edition': e, 'expect': f"reads the {sum(1 for _ in v['per_slice'])} slices that carry or declare spine '{sp}', each seal equal to the slice list, each file read equal to its SHA256SUMS line"},
     {'id': f'{p}-02', 'edition': e, 'expect': f"{v['slices_declaring']} slices declare it, in {len(v['jurisdictions'])} jurisdictions, lanes {v['lanes']}; lanes not declaring it {v['lanes_not_declaring']} read 'not in this source', never 0"},
     {'id': f'{p}-03', 'edition': e, 'expect': f"rows carried: {v['totals']['counted_rows']} ({v['totals']['official_id_rows']} official ID, {v['totals']['name_only_rows']} name-only); declared rows equal counted rows in every slice: {v['declared_equals_counted_everywhere']}"},
     {'id': f'{p}-04', 'edition': e, 'expect': f"public edition carries the {v['totals']['public_rows']} public rows and shows the {v['totals']['admin_rows']} admin rows as a count only; admin edition carries all {v['totals']['counted_rows']}"},
     {'id': f'{p}-05', 'edition': e, 'expect': f"{v['distinct_official_ids']} distinct official IDs"},
     {'id': f'{p}-06', 'edition': e, 'expect': f"{v['cross_lane_ids']} official IDs appear in more than one lane in the same key system; sorted 'key_system:key_value' list sha256 {v['cross_lane_sha256']}", 'first': v['cross_lane_first']},
     {'id': f'{p}-07', 'edition': e, 'expect': f"{v['cross_state_ids']} official IDs appear in more than one jurisdiction; sorted list sha256 {v['cross_state_sha256']}", 'first': v['cross_state_first']},
     {'id': f'{p}-08', 'edition': e, 'expect': 'law page quotes, word for word from the pinned eCFR file: ' + ('; '.join(f'{c} "{q}"' for c, f, q in LAW[sp]) if LAW[sp] else NO_RULE)},
    ]
key = {
 'key_id': 'US_CROSS_SECTION_EDITIONS_KEY', 'version': '0.1', 'written': '2026-12-21',
 'written_before': 'any cross-section edition builder or renderer',
 'basis': 'Alexander 2026-12-21 00:41 UTC: "Yes, it\'s imperative that I have all of the architecture. These are all things that are going to be inside of our Explorer, so we have to be able to have the cross sections, right?" Each horizontal cross-section (spine) gets its own sealed, labeled edition, public and admin, in the v24 packet shape.',
 'not_redefined': 'Spines and their rules belong to the Prism lane (prism docs/keys explorer-*). These editions carry spine rows exactly as the slices sealed them and restate nothing about how a row is made.',
 'slice_list': {'file': 'cross-sections/slices-2026-12-21-v1.json', 'sha256': sha(open(sl_path, 'rb').read()),
                'rule': json.load(open(sl_path))['rule']},
 'editions': eds,
 'pending_no_sealed_rows': {'regulator_deadlines': 'prism key explorer-regulator-deadlines-spine v0.1 (5afe12a); rows come with EC WA v26 + national v5', 'money_influence': 'prism key explorer-money-influence-spine v0.1 (5e7abf7); rows come with EC WA v26 + national v5; visibility line waits on Alexander'},
 'wa_proof': rc['wa_proof'],
 'wa_proof_restates_prism_keys': {'P02': 'ec:prescriber 633 NPIs at 3 homes', 'P03': 'mh:prescriber 270 NPIs at 8 hospitals', 'P04': 'NPI 1669855409 in both', 'X02/X03': 'mh:exclusions 9 NPIs (18 rows: a row per listing)', 'M04': 'money population stays the roster; no record = not in these sources'},
 'items': items,
 'traps': [
  {'id': 'T01', 'expect': 'a name-only row (shared_detail_not_identity) never enters a cross-lane or cross-state list'},
  {'id': 'T02', 'expect': 'IDs join only within one key system: a HUD participant ID is never matched to a CMS associate ID, an NPI never to a CCN, even when the digits are equal'},
  {'id': 'T03', 'expect': 'WA mental health has two sealed slices (federal v9 and the deep v19); an ID in both is one lane, never a cross-lane join'},
  {'id': 'T04', 'expect': 'no dollar sums, no ranks, no score words; lists ordered by key, never by count'},
  {'id': 'T05', 'expect': "a declared spine with 0 rows reads 0 with its population (residential support: 3,206 settings, 0 joins); an undeclared one reads 'not in this source'"},
  {'id': 'T06', 'expect': 'regulator deadlines and money and influence get no sealed edition until a sealed slice carries their rows; the list of editions says what each waits on'},
  {'id': 'T07', 'expect': 'every carried row keeps folder, seal, spine_row_id, record_id and doc_id; re-deriving each row from its slice by spine_row_id matches 100%'},
  {'id': 'T08', 'expect': 'elder care WA is the v25 slice (real estate), not the v24 the national roll-up v3 pins; the cover says so'},
  {'id': 'T09', 'expect': 'an edition is done only once placed on the platform, read back file by file, and given a registry row'}],
 'undo': 'Editions are new folders; removing them and their registry rows (status left as written, never deleted, superseded by a later version) restores the prior state. Nothing in any slice changes.'}
json.dump(key, open(sys.argv[3], 'w'), indent=1, ensure_ascii=False)
print(len(items), 'items')
