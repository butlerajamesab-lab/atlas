"""Writes US_CROSS_SECTION_EDITIONS_KEY v0.3 (version 2 of the editions) from the independent recount and the
carry-forward recount, before the builder, renderer or grader are changed for it.
Usage: python3 -I make_key_v0_3.py <recount.json> <carry.json> <slices.json> <law-quotes.json> <previous-editions.json> <key v0.2.json> <out.json>"""
import hashlib, json, os, sys
rc, cf = json.load(open(sys.argv[1])), json.load(open(sys.argv[2])); sl_path = sys.argv[3]
lawq = json.load(open(sys.argv[4])); PREV = json.load(open(sys.argv[5])); k02 = json.load(open(sys.argv[6]))
sha = lambda b: hashlib.sha256(b).hexdigest()
LAW = {k: [(x['cite'], x['file'], x['quote']) for x in v] for k, v in lawq.items() if not k.startswith('_')}
NOTQ = lawq.get('_not_quoted', {})
NO_RULE = 'No rule is claimed for this cross-section: it sets records side by side (documented_anomaly), and its page says so.'
PFX = lambda sp: 'INF' if sp == 'money_influence' else sp.upper()[:3]
assert len({PFX(sp) for sp in rc['spines']}) == len(rc['spines'])
items, eds, sup = [], {}, {}
for sp, v in sorted(rc['spines'].items()):
    e = 'us-cross-section-' + sp.replace('_', '-') + '-2026-12-v2'
    eds[sp] = e; sup[sp] = PREV.get(sp); p = PFX(sp); t = v['totals']; c = cf['spines'][sp]
    items += [
     {'id': f'{p}-01', 'edition': e, 'expect': f"reads the {len(v['per_slice'])} slices that carry or declare spine '{sp}', each seal equal to the slice list, each file read equal to its SHA256SUMS line"},
     {'id': f'{p}-02', 'edition': e, 'expect': f"{v['slices_declaring']} slices declare it, in {len(v['jurisdictions'])} jurisdictions, lanes {v['lanes']}; lanes not declaring it {v['lanes_not_declaring']} read 'not in this source', never 0"},
     {'id': f'{p}-03', 'edition': e, 'expect': f"rows carried: {t['counted_rows']} ({t['official_id_rows']} official ID, {t['name_only_rows']} shared detail, not identity); declared rows equal counted rows in every slice: {v['declared_equals_counted_everywhere']}"},
     {'id': f'{p}-04', 'edition': e, 'expect': f"the sealed bundle carries all {t['counted_rows']} rows ({t['public_rows']} public, {t['admin_rows']} admin) in data/rows.jsonl.gz; the public PDF prints no admin row text and shows the {t['admin_rows']} admin rows as a count only; the admin PDF lists every admin row; neither PDF prints the public rows one by one (it prints the per-slice counts and the cross lists)"},
     {'id': f'{p}-05', 'edition': e, 'expect': f"{v['distinct_official_ids']} distinct official IDs"},
     {'id': f'{p}-06', 'edition': e, 'expect': f"{v['cross_lane_ids']} official IDs appear in more than one lane in the same key system; sorted 'key_system:key_value' list sha256 {v['cross_lane_sha256']}", 'first': v['cross_lane_first']},
     {'id': f'{p}-07', 'edition': e, 'expect': f"{v['cross_state_ids']} official IDs appear in more than one jurisdiction; sorted list sha256 {v['cross_state_sha256']}", 'first': v['cross_state_first']},
     {'id': f'{p}-08', 'edition': e, 'expect': 'law page quotes, word for word from the pinned eCFR file: ' + ('; '.join(f'{c_} "{q}"' for c_, f, q in LAW[sp]) if LAW[sp] else NO_RULE) + (f' It also says, in these words: "{NOTQ[sp]}"' if sp in NOTQ else '')},
     {'id': f'{p}-09', 'edition': e, 'expect': (f"Finding 1 prints, word for word, each reading the slices themselves declare for this cross-section ({len(v['readings_declared'])} distinct text, declared by {sum(v['readings_declared'].values())} slices); nothing is added to it" if v['readings_declared'] else 'no slice declares a reading for this cross-section, and Finding 1 prints none'), 'readings_sha256': v['readings_declared']},
     {'id': f'{p}-10', 'edition': e, 'expect': (f"carry-forward from {c['previous_edition']} (seal {c['previous_seal']}): of its {c['previous_rows']} rows, {c['kept_identical']} are carried with an identical row object, {c['kept_changed']} with a changed one, and {c['gone']} are no longer in any slice" + (f" ({c['gone_re_keyed_by_slice']} of those re-keyed by the slice itself: {'; '.join(c['gone_re_keyed_entities'])}; the same record and key now sit under the home's own entity)" if c['gone'] else '') + f"; {c['added']} rows are new" if c.get('previous_edition') else 'first edition of this cross-section: nothing earlier to carry forward'),
      'carry': {k: c[k] for k in c if k not in ('previous_rows_file_sha256',)}},
     {'id': f'{p}-11', 'edition': e, 'expect': (f"manifest and cover name the edition it supersedes: {PREV[sp]['edition']}, seal {PREV[sp]['seal']}" if sp in PREV else 'manifest supersedes is null (first edition), and the cover says so')},
    ]
traps = [t for t in k02['traps'] if t['id'] not in ('T06', 'T08')]
traps += [
 {'id': 'T06', 'expect': "regulator deadlines and money and influence now have sealed rows (elder care WA v26, every-state v5) and get editions. Money and influence is carried by the Washington slice only; every other elder care slice reads 'not in this source' for it, never 0, and no edition says a state has no political money"},
 {'id': 'T08', 'expect': 'elder care is read from the 53 slices the national roll-up v5 pins (WA deep slice v26 among them); no hand swap as in v1. The cover names the roll-up and its seal'},
 {'id': 'T11', 'expect': 'a version 2 edition never drops a version 1 row without saying so: -10 of every edition is recomputed by the grader from the sealed v1 rows and the v2 rows'},
 {'id': 'T12', 'expect': "regulator deadlines: the duty is the State survey agency's, not the home's; no edition calls a home late, overdue or in breach (Prism key DT02). Money and influence: no edition says or implies wrongdoing; a match is the same name (and, where public, street and ZIP) in two filings, not proof of the same legal entity (Prism key rules.words)"}]
traps.sort(key=lambda t: int(t['id'][1:]))
key = {
 'key_id': 'US_CROSS_SECTION_EDITIONS_KEY', 'version': '0.3', 'written': '2026-12-21',
 'written_before': 'any change to the builder, renderer or grader for version 2 of the editions',
 'basis': k02['basis'] + ' Version 2: the Prism lane reported (2026-12-21 05:17 UTC) that elder care WA v26 and every-state v5 are sealed with the real estate (every state), regulator deadlines and money and influence spines; the v0.1 key named exactly this as the point to cut new versions.',
 'not_redefined': k02['not_redefined'],
 'supersedes': {'key': 'US_CROSS_SECTION_EDITIONS_KEY v0.2', 'sha256': sha(open(sys.argv[6], 'rb').read())},
 'slice_list': {'file': 'cross-sections/' + os.path.basename(sl_path), 'sha256': sha(open(sl_path, 'rb').read()), 'rule': json.load(open(sl_path))['rule']},
 'editions': eds, 'supersedes_editions': sup,
 'still_pending': {'money_influence_outside_wa': "the elder care lane adds it to the other slices once the national ownership stack is in (roll-up v5 README); a later version of this edition follows"},
 'wa_proof': rc['wa_proof'],
 'wa_proof_restates_prism_keys': {**k02['wa_proof_restates_prism_keys'],
     'D01+D03': 'ec:regulator_deadlines 399 rows at 193 homes (384 interval records + 15 homes with no later standard survey in the file)',
     'I06': 'ec:money_influence 3,099 rows reach 141 homes; 62 public rows (prism key v0.2 restated)',
     'real estate v0.3': 'ec:real_estate 389 rows in WA, unchanged from v25'},
 'items': items, 'traps': traps,
 'restated': [{'from': '0.2', 'to': '0.3', 'changes': [
     'New slice list (slices-2026-12-21-v2.json): elder care from the 53 slices roll-up v5 pins; mental health and housing slices unchanged (105 folders, same seals, checked against the registry).',
     'Two cross-sections added: regulator_deadlines, money_influence. Real estate now in 53 jurisdictions (v0.2: WA only).',
     "Ownership numbers change because the slices changed, not the method: the elder care lane's owner-join correction (7-character CCNs now join their home by ID) added owner rows in 14 jurisdictions. v0.2: 340,944 rows, 365 IDs in two lanes, 4,515 in two or more jurisdictions. v0.3: the recount's figures in OWN-03, OWN-06, OWN-07.",
     'Items -09 (slice readings printed word for word), -10 (carry-forward from v1) and -11 (supersedes) are new. -03 wording: "name-only" now reads "shared detail, not identity", the label the rows carry, because money and influence rows of that label are keyed by a CMS ID of the matched organization.',
     'Item ids for money_influence use the prefix INF (MON is public money).']}],
 'undo': 'Version 2 editions are new folders; version 1 folders and registry rows stay (rows marked superseded, never deleted). Removing the v2 folders and setting the v1 rows back to current restores the prior state. Nothing in any slice changes.'}
json.dump(key, open(sys.argv[7], 'w'), indent=1, ensure_ascii=False)
print(len(items), 'items', len(traps), 'traps')
