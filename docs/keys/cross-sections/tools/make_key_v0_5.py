"""Writes US_CROSS_SECTION_EDITIONS_KEY v0.5 (version 4 of the editions: cut from the slices the Explorer reads on
2026-12-21 12:32 UTC) from the independent row recount, the carry-forward recount and the name recount, before the
builder, renderer or grader are changed. The one change against v0.4: -10 counts rows a slice re-issued.
Usage: python3 -I make_key_v0_5.py <recount.json> <carry.json> <names.json> <slices.json> <law-quotes.json> <previous-editions.json> <name-index-fields.json> <key v0.4.json> <out.json>"""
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
    e = 'us-cross-section-' + sp.replace('_', '-') + '-2026-12-v4'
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
     {'id': f'{p}-10', 'edition': e, 'expect': (f"carry-forward from {c['previous_edition']} (seal {c['previous_seal']}): of its {c['previous_rows']} rows, {c['kept_identical']} are carried with an identical row object, {c['kept_changed']} with a changed one, and {c['gone']} are no longer in the slices under their row id" + (f": {c['gone_reissued_by_slice']} of those were re-issued by their slice (the slice carries, in the same place, a row equal in every field except name_as_listed, spine_row_id, record_id and doc_id; {c['gone_reissued_same_record']} under the same record id, {c['gone_reissued_new_record']} under a re-issued record; {c['gone_reissued_name_filled']} had no name and now carry one, {c['gone_reissued_name_changed']} changed a name they had), {c['gone_re_keyed_by_slice']} were re-keyed to another entity by the slice, and {c['gone_unexplained']} are explained by neither" if c['gone'] else '') + f"; {c['added_new']} rows are new" if c.get('previous_edition') else 'first edition of this cross-section: nothing earlier to carry forward'),
      'carry': {k: c[k] for k in c if k not in ('previous_rows_file_sha256',)}},
     {'id': f'{p}-11', 'edition': e, 'expect': (f"manifest and cover name the edition it supersedes: {PREV[sp]['edition']}, seal {PREV[sp]['seal']}" if sp in PREV else 'manifest supersedes is null (first edition), and the cover says so')},
     {'id': f'{p}-12', 'edition': e, 'expect': (f"name index, sealed as data/name_index.jsonl.gz: {n(N['party_rows'])} public rows name a party; each is carried once, its row object identical to its slice row, with the listed source fields word for word from the slice's data/records_spine.json ({n(N['detail_values'])} field values). {n(N['non_party_rows'])} public rows are keyed by the facility's own CCN and name no party: they are counted, not listed" if N['party_rows'] else f"no public row of this cross-section names a party ({n(N['non_party_rows'])} public rows are keyed by the facility's own CCN with no name; {n(t['admin_rows'])} rows are behind the admin gate): the name index is empty and the edition says why, never 'no one is involved'"),
      'names': {k: N.get(k) for k in ('party_rows', 'non_party_rows', 'detail_values', 'party_rows_sha256', 'details_sha256', 'source_name_fields_sha256', 'streams', 'party_rows_with_empty_name_as_listed')}},
     {'id': f'{p}-13', 'edition': e, 'expect': f"sections: A (an official ID with a name) {n(N['section_A_ids'])} IDs on {n(N['section_A_rows'])} rows, ordered by name as listed then ID; B (a name in the facility's own record, no ID for the named party) {n(N['section_B_rows'])} rows, one line each, ordered by lane, jurisdiction, facility and row, never grouped by name; C (an official ID whose rows list no name) {n(N['section_C_ids'])} IDs on {n(N['section_C_rows'])} rows, ordered by ID, printed by ID with the words that the rows list no name" + (f"; for {n(N['section_C_ids_with_a_name_field_in_the_source_record'])} of them the source record does carry a name field, and it is printed as the source field" if N.get('section_C_ids_with_a_name_field_in_the_source_record') else ''),
      'sections': {k: N.get(k) for k in ('section_A_ids', 'section_A_rows', 'section_A_distinct_names', 'section_A_ids_sha256', 'section_B_rows', 'section_B_distinct_name_texts', 'section_C_ids', 'section_C_rows', 'section_C_ids_sha256', 'section_C_ids_with_a_name_field_in_the_source_record')}},
     {'id': f'{p}-14', 'edition': e, 'expect': "the public and the admin readable editions print the whole name index (inside the PDF, or in numbered name volumes beside it when it is long): every Section A and C entry with its ID and every name the rows list, every Section B line, in the stated order, and with each entry every role, title and other value the field list marks 'pdf', word for word. A legend names the source field behind each label"},
     {'id': f'{p}-15', 'edition': e, 'expect': f"beside the PDFs, outside the seal: <edition>-names-public.csv with exactly the {n(N['party_rows'])} party rows, one line each, values equal to the sealed index; <edition>-names-admin.csv with those plus the {n(t['admin_rows'])} admin rows, each marked admin with its reason. Both are plain UTF-8 CSV a spreadsheet opens"},
    ]
keep = {'T01', 'T02', 'T03', 'T04', 'T05', 'T06', 'T07', 'T09', 'T10', 'T12', 'T13', 'T15', 'T16', 'T18'}
traps = [t for t in k03['traps'] if t['id'] in keep]
traps += [
 {'id': 'T08', 'expect': 'the slice list is what the Explorer (prism main 98552aa, 2026-12-21 12:32 UTC) reads: elder care from the 53 slices the national roll-up v7 pins (WA deep slice v28 among them); mental health from federal v10 and WA v20. Housing is not in the Explorer yet and is read from the registry-current slices: v3 and WA v5. The cover names the elder care roll-up and its seal'},
 {'id': 'T11', 'expect': "a version 4 edition never drops a version 3 row without saying so: -10 of every edition is recomputed by the grader from the sealed v3 rows and the v4 rows. A row counts as re-issued only when the new row equals it in every field except name_as_listed, spine_row_id, record_id and doc_id, in the same lane, jurisdiction and slice; each v4 row answers for at most one v3 row. gone_unexplained is 0 in every edition"},
 {'id': 'T14', 'expect': "the edition changes no row's visibility. Alexander's link rule is the Prism lane's key explorer-link-visibility (v0.5 on prism main 98552aa, not frozen). No slice re-sealed under it is installed yet: every version 3 row is carried with the same visibility (identical or re-issued, and visibility is one of the fields a re-issue cannot change), and the only new rows are 56 admin shared-address rows. No admin row enters the name index, the public PDF, a public name volume or the public spreadsheet"},
 {'id': 'T17', 'expect': "named gaps, said in the edition and never read as 'none': board members of nonprofit owners as IRS Form 990 lists them are in no sealed slice (Washington has 260 rows matched by name, behind the admin gate); and the related parties each home filed on its cost report (stream hcris_a81_related_party_as_filed, in the elder care slices' records since v28 / v7) are on no cross-section yet: the Prism lane's key for a related_parties cross-section is written (explorer-related-parties-spine v0.1) and no slice carries its rows"}]
traps.sort(key=lambda t: int(t['id'][1:]))
key = {
 'key_id': 'US_CROSS_SECTION_EDITIONS_KEY', 'version': '0.5', 'written': '2026-12-21',
 'written_before': 'any change to the builder, renderer or grader for version 4 of the editions',
 'basis': k03['basis'] + " Version 4: Alexander, 2026-12-21 12:39 UTC, after the lane reported version 4 measured and on hold: 'I think that you're a pretty important lane, and we should get you to a solid output.' Read by the lane as: cut now, from exactly what the Explorer reads, so the editions and the Explorer rest on the same slices. Measured before the cut: against version 3, 992 elder care owner rows and 344 mental health exclusion rows were re-issued by their slices with a name filled in, 56 admin shared-address rows are new (Washington housing v5), and every other row is identical.",
 'not_redefined': k03['not_redefined'],
 'supersedes': {'key': 'US_CROSS_SECTION_EDITIONS_KEY v0.4', 'sha256': sha(open(sys.argv[8], 'rb').read())},
 'slice_list': {'file': 'cross-sections/' + os.path.basename(sl_path), 'sha256': sha(open(sl_path, 'rb').read()), 'rule': json.load(open(sl_path))['rule']},
 'name_index_fields': {'file': 'cross-sections/' + os.path.basename(fm_path), 'sha256': sha(open(fm_path, 'rb').read()), 'party_row_rule': json.load(open(fm_path))['party_row_rule'], 'sections': json.load(open(fm_path))['sections']},
 'editions': eds, 'supersedes_editions': sup,
 'still_pending': {'money_influence_outside_wa': k03['still_pending']['money_influence_outside_wa'],
                   'link_rule_reissue': 'the mental health and elder care lanes are re-sealing slices under the Prism link-visibility key (name and address equal goes public). None is installed. A later version of these editions follows the install.',
                   'related_parties': 'the Prism lane has written the key for a related_parties cross-section (one public row per cost report A-8-1 Part B line, keyed by the filing home, name as filed). The elder care lane is asked to carry its rows in WA v29 / states v8. A later version adds it as a 13th edition.',
                   'nonprofit_boards': 'IRS Form 990 officers and directors for nonprofit owners: not in any sealed slice; the Atlas lane has a pull scheduled.'},
 'wa_proof': rc['wa_proof'],
 'wa_proof_restates_prism_keys': k03['wa_proof_restates_prism_keys'],
 'role_text_owner_values': nm['spines']['ownership']['role_text_owner_values'],
 'items': items, 'traps': traps,
 'restated': k03.get('restated', []) + [{'from': '0.4', 'to': '0.5', 'changes': [
     'New slice list (slices-2026-12-21-v4.json): elder care from the 53 slices roll-up v7 pins (WA v28), mental health v10 and WA v20, housing v3 and WA v5.',
     '-10 restated: a version 3 row that is no longer under its spine_row_id is counted as re-issued by its slice when the slice carries, in the same place, a row equal in every field except name_as_listed, spine_row_id, record_id and doc_id. v0.4 had no such count; its re-keyed count would have listed these rows as re-keyed to the same entity, which says nothing true. Re-keyed is now counted only among rows a re-issue does not explain, and gone_unexplained is stated.',
     'T08, T11, T14 and T17 restated for the new slice list, the re-issue count, the state of the link rule and the related-parties gap. The field list is unchanged (name-index-fields-v0.1.json): no new record stream is on any cross-section.',
     'Numbers that move, all from the re-issued names: ownership Section A and C counts, exclusions Section A names; shared address rows 2,042 to 2,098.']}],
 'undo': 'Version 4 editions are new folders; version 3 folders and registry rows stay (rows marked superseded, never deleted). Removing the v4 folders and setting the v3 rows back to current restores the prior state. Nothing in any slice changes.'}
json.dump(key, open(sys.argv[9], 'w'), indent=1, ensure_ascii=False)
print(len(items), 'items', len(traps), 'traps')
