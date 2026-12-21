"""Writes US_CROSS_SECTION_EDITIONS_KEY v0.4 (version 3 of the editions: the name index) from the independent
row recount, the carry-forward recount and the name recount, before the builder, renderer or grader are changed.
Usage: python3 -I make_key_v0_4.py <recount.json> <carry.json> <names.json> <slices.json> <law-quotes.json> <previous-editions.json> <name-index-fields.json> <key v0.3.1.json> <out.json>"""
import hashlib, json, os, sys
rc, cf, nm = json.load(open(sys.argv[1])), json.load(open(sys.argv[2])), json.load(open(sys.argv[3])); sl_path = sys.argv[4]
lawq = json.load(open(sys.argv[5])); PREV = json.load(open(sys.argv[6])); fm_path = sys.argv[7]; k03 = json.load(open(sys.argv[8]))
sha = lambda b: hashlib.sha256(b).hexdigest()
assert nm['slice_list_sha256'] == rc['slice_list_sha256'] == cf['new_slice_list_sha256'] == sha(open(sl_path, 'rb').read())
assert nm['field_list_sha256'] == sha(open(fm_path, 'rb').read())
LAW = {k: [(x['cite'], x['file'], x['quote']) for x in v] for k, v in lawq.items() if not k.startswith('_')}
NOTQ = lawq.get('_not_quoted', {})
NO_RULE = 'No rule is claimed for this cross-section: it sets records side by side (documented_anomaly), and its page says so.'
PFX = lambda sp: 'INF' if sp == 'money_influence' else sp.upper()[:3]
assert len({PFX(sp) for sp in rc['spines']}) == len(rc['spines'])
n = lambda v: f'{v:,}'
items, eds, sup = [], {}, {}
for sp, v in sorted(rc['spines'].items()):
    e = 'us-cross-section-' + sp.replace('_', '-') + '-2026-12-v3'
    eds[sp] = e; sup[sp] = PREV.get(sp); p = PFX(sp); t = v['totals']; c = cf['spines'][sp]
    N = nm['spines'].get(sp) or {k: 0 for k in ('public_rows', 'admin_rows', 'party_rows', 'non_party_rows', 'section_A_ids', 'section_A_rows', 'section_B_rows', 'section_C_ids', 'section_C_rows', 'detail_values', 'section_C_ids_with_a_name_field_in_the_source_record', 'public_rows_not_official_id')}
    assert N['public_rows'] == t['public_rows'] and N['admin_rows'] == t['admin_rows'] and N['public_rows_not_official_id'] == 0
    assert N['party_rows'] + N['non_party_rows'] == t['public_rows'] and N['section_A_rows'] + N['section_B_rows'] + N['section_C_rows'] == N['party_rows']
    items += [
     {'id': f'{p}-01', 'edition': e, 'expect': f"reads the {len(v['per_slice'])} slices that carry or declare spine '{sp}', each seal equal to the slice list, each file read equal to its SHA256SUMS line"},
     {'id': f'{p}-02', 'edition': e, 'expect': f"{v['slices_declaring']} slices declare it, in {len(v['jurisdictions'])} jurisdictions, lanes {v['lanes']}; lanes not declaring it {v['lanes_not_declaring']} read 'not in this source', never 0"},
     {'id': f'{p}-03', 'edition': e, 'expect': f"rows carried: {t['counted_rows']} ({t['official_id_rows']} official ID, {t['name_only_rows']} shared detail, not identity); declared rows equal counted rows in every slice: {v['declared_equals_counted_everywhere']}"},
     {'id': f'{p}-04', 'edition': e, 'expect': f"the sealed bundle carries all {t['counted_rows']} rows ({t['public_rows']} public, {t['admin_rows']} admin) in data/rows.jsonl.gz; the public PDF, its name volumes and the public spreadsheet print no admin row text and show the {t['admin_rows']} admin rows as a count only; the admin PDF lists every admin row. Restated from v0.3: the public rows that name a party are now printed one by one in the name index (-12 to -15)"},
     {'id': f'{p}-05', 'edition': e, 'expect': f"{v['distinct_official_ids']} distinct official IDs"},
     {'id': f'{p}-06', 'edition': e, 'expect': f"{v['cross_lane_ids']} official IDs appear in more than one lane in the same key system; sorted 'key_system:key_value' list sha256 {v['cross_lane_sha256']}", 'first': v['cross_lane_first']},
     {'id': f'{p}-07', 'edition': e, 'expect': f"{v['cross_state_ids']} official IDs appear in more than one jurisdiction; sorted list sha256 {v['cross_state_sha256']}", 'first': v['cross_state_first']},
     {'id': f'{p}-08', 'edition': e, 'expect': 'law page quotes, word for word from the pinned eCFR file: ' + ('; '.join(f'{c_} "{q}"' for c_, f, q in LAW[sp]) if LAW[sp] else NO_RULE) + (f' It also says, in these words: "{NOTQ[sp]}"' if sp in NOTQ else '')},
     {'id': f'{p}-09', 'edition': e, 'expect': (f"Finding 1 prints, word for word, each reading the slices themselves declare for this cross-section ({len(v['readings_declared'])} distinct text, declared by {sum(v['readings_declared'].values())} slices); nothing is added to it" if v['readings_declared'] else 'no slice declares a reading for this cross-section, and Finding 1 prints none'), 'readings_sha256': v['readings_declared']},
     {'id': f'{p}-10', 'edition': e, 'expect': (f"carry-forward from {c['previous_edition']} (seal {c['previous_seal']}): of its {c['previous_rows']} rows, {c['kept_identical']} are carried with an identical row object, {c['kept_changed']} with a changed one, and {c['gone']} are no longer in any slice" + (f" ({c['gone_re_keyed_by_slice']} of those re-keyed by the slice itself: {'; '.join(c['gone_re_keyed_entities'])})" if c['gone'] else '') + f"; {c['added']} rows are new" if c.get('previous_edition') else 'first edition of this cross-section: nothing earlier to carry forward'),
      'carry': {k: c[k] for k in c if k not in ('previous_rows_file_sha256',)}},
     {'id': f'{p}-11', 'edition': e, 'expect': (f"manifest and cover name the edition it supersedes: {PREV[sp]['edition']}, seal {PREV[sp]['seal']}" if sp in PREV else 'manifest supersedes is null (first edition), and the cover says so')},
     {'id': f'{p}-12', 'edition': e, 'expect': (f"name index, sealed as data/name_index.jsonl.gz: {n(N['party_rows'])} public rows name a party; each is carried once, its row object identical to its slice row, with the listed source fields word for word from the slice's data/records_spine.json ({n(N['detail_values'])} field values). {n(N['non_party_rows'])} public rows are keyed by the facility's own CCN and name no party: they are counted, not listed" if N['party_rows'] else f"no public row of this cross-section names a party ({n(N['non_party_rows'])} public rows are keyed by the facility's own CCN with no name; {n(t['admin_rows'])} rows are behind the admin gate): the name index is empty and the edition says why, never 'no one is involved'"),
      'names': {k: N.get(k) for k in ('party_rows', 'non_party_rows', 'detail_values', 'party_rows_sha256', 'details_sha256', 'source_name_fields_sha256', 'streams', 'party_rows_with_empty_name_as_listed')}},
     {'id': f'{p}-13', 'edition': e, 'expect': f"sections: A (an official ID with a name) {n(N['section_A_ids'])} IDs on {n(N['section_A_rows'])} rows, ordered by name as listed then ID; B (a name in the facility's own record, no ID for the named party) {n(N['section_B_rows'])} rows, one line each, ordered by lane, jurisdiction, facility and row, never grouped by name; C (an official ID whose rows list no name) {n(N['section_C_ids'])} IDs on {n(N['section_C_rows'])} rows, ordered by ID, printed by ID with the words that the rows list no name" + (f"; for {n(N['section_C_ids_with_a_name_field_in_the_source_record'])} of them the source record does carry a name field, and it is printed as the source field" if N.get('section_C_ids_with_a_name_field_in_the_source_record') else ''),
      'sections': {k: N.get(k) for k in ('section_A_ids', 'section_A_rows', 'section_A_distinct_names', 'section_A_ids_sha256', 'section_B_rows', 'section_B_distinct_name_texts', 'section_C_ids', 'section_C_rows', 'section_C_ids_sha256', 'section_C_ids_with_a_name_field_in_the_source_record')}},
     {'id': f'{p}-14', 'edition': e, 'expect': "the public and the admin readable editions print the whole name index (inside the PDF, or in numbered name volumes beside it when it is long): every Section A and C entry with its ID and every name the rows list, every Section B line, in the stated order, and with each entry every role, title and other value the field list marks 'pdf', word for word. A legend names the source field behind each label"},
     {'id': f'{p}-15', 'edition': e, 'expect': f"beside the PDFs, outside the seal: <edition>-names-public.csv with exactly the {n(N['party_rows'])} party rows, one line each, values equal to the sealed index; <edition>-names-admin.csv with those plus the {n(t['admin_rows'])} admin rows, each marked admin with its reason. Both are plain UTF-8 CSV a spreadsheet opens"},
    ]
keep = {'T01', 'T02', 'T03', 'T05', 'T07', 'T09', 'T10'}
traps = [t for t in k03['traps'] if t['id'] in keep]
traps += [
 {'id': 'T04', 'expect': "no dollar sums, no ranks, no score words in the edition's own text; lists ordered by key or by name as listed, never by count. Text carried word for word from a source is not scanned: a slice reading (-09), a name as listed, and a role, title or other field value in the name index (a title can be 'RISK MANAGER')"},
 {'id': 'T06', 'expect': "money and influence is carried by the Washington slice only; every other elder care slice reads 'not in this source' for it, never 0, and no edition says a state has no political money"},
 {'id': 'T08', 'expect': 'elder care is read from the 53 slices the national roll-up v6 pins (WA deep slice v27 among them); mental health from federal v9 and WA v19; housing from v3 and WA v4. The cover names the elder care roll-up and its seal'},
 {'id': 'T11', 'expect': 'a version 3 edition never drops a version 2 row without saying so: -10 of every edition is recomputed by the grader from the sealed v2 rows and the v3 rows'},
 {'id': 'T12', 'expect': "regulator deadlines: the duty is the State survey agency's, not the home's; no edition calls a home late, overdue or in breach. Money and influence: no edition says or implies wrongdoing. The name index states a role as the source words it; being named is not a finding against anyone, and the index says so"},
 {'id': 'T13', 'expect': "a name without an official ID is never grouped with the same text at another facility: Section B is one line per row, ordered by facility. Two entries are the same party only when the key system and the ID are the same"},
 {'id': 'T14', 'expect': "the edition changes no row's visibility. Alexander's link rule (2026-12-21 09:19 UTC: name plus address or PO box is public, a name printed in the entity's own record is public, a name-only match across filings stays admin) is the Prism lane's key explorer-link-visibility (prism 0def638); it reaches these editions only through re-sealed slices. No admin row enters the name index, the public PDF, a public name volume or the public spreadsheet"},
 {'id': 'T15', 'expect': "role and title words are the source's: every printed value equals the record field. No role is inferred: an owner is called a director, officer or governing-body member only where the source's role or title field says so"},
 {'id': 'T16', 'expect': "an ID whose rows list no name is printed by ID with that fact; no name is borrowed from another record, another slice or the web"},
 {'id': 'T17', 'expect': "named gap: board members of nonprofit owners as IRS Form 990 lists them are in no sealed slice (Washington has 260 rows matched by name, behind the admin gate). The edition says this is not in the source yet; it never reads as 'no board members'"},
 {'id': 'T18', 'expect': "people harmed are never named: the index is built only from the owner, agent, landlord, prescriber, enrollment, exclusion and donation records the field list names. No resident, family member, witness or reporter is in any of them"}]
traps.sort(key=lambda t: int(t['id'][1:]))
key = {
 'key_id': 'US_CROSS_SECTION_EDITIONS_KEY', 'version': '0.4', 'written': '2026-12-21',
 'written_before': 'any change to the builder, renderer or grader for version 3 of the editions',
 'basis': k03['basis'] + " Version 3: Alexander, 2026-12-21 09:13 UTC (all lanes): 'we have to have all the involved people, i.e. the owners, the board members. In order to see the full picture, you have to have all the names. We're not hiding the people's names who are already called out in the government documentation.' Measured on version 2: the public PDFs printed 5,250 of 99,610 named entries and never a role.",
 'not_redefined': k03['not_redefined'],
 'supersedes': {'key': 'US_CROSS_SECTION_EDITIONS_KEY v0.3.1', 'sha256': sha(open(sys.argv[8], 'rb').read())},
 'slice_list': {'file': 'cross-sections/' + os.path.basename(sl_path), 'sha256': sha(open(sl_path, 'rb').read()), 'rule': json.load(open(sl_path))['rule']},
 'name_index_fields': {'file': 'cross-sections/' + os.path.basename(fm_path), 'sha256': sha(open(fm_path, 'rb').read()), 'party_row_rule': json.load(open(fm_path))['party_row_rule'], 'sections': json.load(open(fm_path))['sections']},
 'editions': eds, 'supersedes_editions': sup,
 'still_pending': {'money_influence_outside_wa': k03['still_pending']['money_influence_outside_wa'],
                   'link_rule_reissue': 'the elder care and mental health lanes reissue slices under the Prism link-visibility key (name plus address goes public); the mental health lane also fills name_as_listed (national v10, WA v20). A later version of these editions follows each reissue.',
                   'nonprofit_boards': 'IRS Form 990 officers and directors for nonprofit owners: not in any sealed slice; asked of the elder care lane.'},
 'wa_proof': rc['wa_proof'],
 'wa_proof_restates_prism_keys': k03['wa_proof_restates_prism_keys'],
 'role_text_owner_values': nm['spines']['ownership']['role_text_owner_values'],
 'items': items, 'traps': traps,
 'restated': k03.get('restated', []) + [{'from': '0.3.1', 'to': '0.4', 'changes': [
     'New slice list (slices-2026-12-21-v3.json): elder care from the 53 slices roll-up v6 pins (adds what Original Medicare paid each home: 13,499 public money rows); housing from v3 and WA v4 (adds 988 admin ownership rows: 872 court-record and 116 excluded-party name matches); mental health unchanged. Every version 2 row is carried with an identical row object (carry-forward recount).',
     'Items -12 to -15 are new: the name index, its three sections, what the readable editions print, and the spreadsheets.',
     '-04 restated: the public rows that name a party are now printed one by one. Admin rows are still a count in the public edition.',
     'T04 restated: source words in the name index are not scanned for score words. T13 to T18 are new.']}],
 'undo': 'Version 3 editions are new folders; version 2 folders and registry rows stay (rows marked superseded, never deleted). Removing the v3 folders and setting the v2 rows back to current restores the prior state. Nothing in any slice changes.'}
json.dump(key, open(sys.argv[9], 'w'), indent=1, ensure_ascii=False)
print(len(items), 'items', len(traps), 'traps')
