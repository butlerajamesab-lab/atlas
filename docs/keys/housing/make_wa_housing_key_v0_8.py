#!/usr/bin/env python3
"""Write WA_HOUSING_BUNDLE_KEY_v0.8.json from v0.7 and the second names recount.

Usage: python3 -I make_wa_housing_key_v0_8.py <v0.7.json> <names/names_recount_v2_output.json> <out v0.8.json>

Why there is a v0.8. Key v0.7 was written before any build of the names layer. Scratch builds of the sixth version (never sealed as an
edition, never placed) were then graded against it: 195 of 202 items passed. The 7 that failed were sorted, one by one:
  * 4 were the grader's own readings (a fingerprint looked for in the manifest, which never carries one; a count label read as a name
    field; a one-word text matched inside other names; a place name read as a person's). They are corrected in the grader and listed in
    grader_readings_corrected below. Nothing in the bundle was wrong there.
  * 3 were points where key v0.7 was incomplete or wrong, and sorting them turned up a fourth, a real fault in the builder's wording that
    the key shared. Those four are restated here, each with the v0.7 text kept beside the v0.8 text (restated_from_v0_7).
No expected number in this key comes from a build. Every number comes from names/recount_names_v2.py, which reads only the raw King County
zips, the HUD property file, the Seattle registration file, the SAM exclusion extract, the court file and the Attorney General file.
This key is committed before the sixth edition is built for sealing.

Stream names, definition IDs and field names keep their v0.7 spelling (county_buyer_person_name_group,
king_county_people_named_as_latest_buyer_of_two_or_more_parcels, fjc_443_individual_defendant_named): they are identifiers, not statements.
"""
import hashlib, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
K = json.load(open(sys.argv[1], encoding='utf-8'))
O = json.load(open(sys.argv[2], encoding='utf-8'))
OUT = sys.argv[3]
ST, KIND = 'WA', 'person_or_unrecognized_organization'
assert K['key_version'] == '0.7' and O['recount'] == 'housing names layer v2'
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
f = lambda n: f'{n:,}'
before = json.loads(json.dumps(K))
T = {t['id']: t for t in K['expected_totals']}
EF = {x['definition_id']: x for x in K['expected_findings']}
TR = {x['id']: x for x in K['traps_must_not_appear']}
d, hud = O['king_county_deeds'], O['hud_individuals']['by_state'][ST]
scr = O['screen_list_and_shared_name_strings']
ins = scr['screen_strings_inside_a_name_a_names_source_publishes']
A, C = ins['attorney_general_tenant_category'], ins['federal_court_refused_first_listed_names']
dn, sh = d['named_sellers_on_distress_marked_sales'], d['named']['shapes_of_' + KIND]
F23 = 'export.housing.king_county_people_named_as_latest_buyer_of_two_or_more_parcels'

# the second recount must agree with key v0.7 wherever the two count the same thing (both read the same raw files)
t43, s43 = T['T43'], T['T43']['split']
assert d['named']['value'] == t43['value'] and d['named']['by_clause'] == s43['by_clause'] and d['named']['name_keys_sha256_16'] == t43['names_sha256_16']
assert d['named']['by_kind'] == {KIND: s43['by_kind']['person'], 'trust': s43['by_kind']['trust'], 'estate': s43['by_kind']['estate']}
assert (d['named']['buyers'], d['named']['sellers'], d['named']['distinct_name_keys']) == (s43['buyers'], s43['sellers'], s43['distinct_names'])
assert d['counted_not_named']['value'] == s43['counted_not_named'] and d['non_organization_entries'] == s43['non_organization_entries']
assert d['counted_not_named']['by_kind'] == {KIND: s43['counted_not_named_by_kind']['person'], 'trust': s43['counted_not_named_by_kind']['trust'],
                                             'estate': s43['counted_not_named_by_kind']['estate']}
assert [hud['owner']['distinct_participant_and_name'], hud['management_agent']['distinct_participant_and_name']] == T['T46']['value']
assert d['latest_buyer_people_on_two_or_more_parcels']['value'] == T['T49']['value'] == EF[F23]['value']
assert O['federal_court_individual_defendants']['by_state'][ST]['named'] == T['T48']['value']
assert scr['names_found_only_there'] == A['strings'] and sh['entries'] == d['named']['by_kind'][KIND]
assert C['inside_a_name_by_side']['plaintiff'] == 0, 'a protected plaintiff string is inside a published name: that needs a decision, not a key line'

R8 = []   # restated_from_v0_7


def restate(ident, found, why, v07, v08):
    R8.append({'id': ident, 'on': '2026-12-21', 'found': found, 'why': why, 'v0_7': v07, 'v0_8': v08})


def swap(obj, key, old, new):
    """Replace one stated piece of a v0.7 text; the piece must be there exactly once."""
    assert obj[key].count(old) == 1, (key, old)
    obj[key] = obj[key].replace(old, new)


# ── 1. the kind: a name the organization rule does not read is not thereby a person ──────────────────────────────────────────────
KIND_WHY = ("Key v0.7 and the first builds called every deed party the organization rule refuses a person, a trust or an estate, and the first of those kinds 'person'. "
            "The rule reads the words of a name and nothing else: a public agency or a nonprofit written with none of the rule's words is refused too. So the rule "
            "cannot say a party is a person, and the bundle must not say it. The names carried do not change; what they are called does.")
KIND_FOUND = "while sorting the first grade's failures: a name a non-names record also carries as a property or agency name was filed under 'person'"
old = {'T43.split.by_kind': dict(s43['by_kind']), 'T43.split.counted_not_named_by_kind': dict(s43['counted_not_named_by_kind']), 'T43.what': t43['what'], 'T49.what': T['T49']['what'],
       'rules_v0_7.deed_party_kind': K['rules_v0_7']['deed_party_kind'], 'packet_format.v0_7.finding_titles': K['packet_format']['v0_7']['finding_titles'][F23]}
ren = lambda dct: {(KIND if k == 'person' else k): v for k, v in dct.items()}
s43['by_kind'], s43['counted_not_named_by_kind'] = ren(s43['by_kind']), ren(s43['counted_not_named_by_kind'])
s43['shapes_of_' + KIND] = {k: sh[k] for k in ('entries', 'one_word', 'with_a_digit', 'with_an_ampersand')}
t43['what'] = ("Parties the deed organization rule does not read as organizations (people, trusts, estates, and organizations the rule does not recognize), named as buyer "
               "or seller on King County sale records of roster parcels, under the deed rule: party entries named; by clause; by kind; the shapes of the names of the kind "
               "the rule cannot read further; buyers and sellers; distinct names; named sellers on distress-marked sales; entries counted and not named; sale rows with a "
               "named party; rows with every party shown and rows with a party counted")
swap(T['T49'], 'what', 'Named people, trusts and estates that are', 'Named parties the deed organization rule does not read as organizations that are')
swap(K['rules_v0_7'], 'deed_party_kind', 'Otherwise person.',
     f"Otherwise {KIND}: the rule reads the words of the name and nothing else, so this kind holds people and any organization whose name has none of the rule's words; "
     "no party is called a person on the rule alone.")
NEW_TITLE = 'Names not read as organizations that are the latest recorded buyer of two or more parcels (name only)'
K['packet_format']['v0_7']['finding_titles'][F23] = NEW_TITLE
LIMIT = 'No party is called a person on the rule alone'
K['kind_v0_8'] = {
    'kind': KIND, 'limitation_line_must_contain': LIMIT,
    'rule': ("The organization rules read the words of a name and nothing else. A name a rule does not read as an organization is a person, a trust, an estate, or an "
             "organization whose name has none of the rule's words. The bundle carries such a deed party under the kind " + KIND + " (a trust or an estate under its own "
             "kind) and never states, as a fact, that such a party, name or first-listed defendant is a person. The limitation line is in the synopsis section and in "
             "the names section of both editions."),
    'measured': {'named_entries_of_that_kind': sh['entries'], 'one_word': sh['one_word'], 'with_a_digit': sh['with_a_digit'], 'with_an_ampersand': sh['with_an_ampersand'],
                 'reading': sh['reading'], 'where': 'T43.split.shapes_of_' + KIND + '; the same three numbers are stated in report 01, the synopsis section and the names section'},
    'identifiers_kept': ("Stream names, definition IDs and field names keep their v0.7 spelling (county_buyer_person_name_group, "
                         "king_county_people_named_as_latest_buyer_of_two_or_more_parcels, fjc_443_individual_defendant_named, individuals_named): identifiers, not statements."),
    'hud_and_sam': ("HUD's property file has its own columns for an individual's name, and SAM.gov's list classifies each row as Individual, Firm or Special Entity Designation. "
                    "'Individual' for those two sources is the source's own word and stays.")}
restate('KIND_NOT_SHOWN_TO_BE_A_PERSON', KIND_FOUND, KIND_WHY, old,
        {'T43.split.by_kind': s43['by_kind'], 'T43.split.counted_not_named_by_kind': s43['counted_not_named_by_kind'], 'T43.split.shapes_of_' + KIND: s43['shapes_of_' + KIND],
         'T43.what': t43['what'], 'T49.what': T['T49']['what'], 'rules_v0_7.deed_party_kind': K['rules_v0_7']['deed_party_kind'],
         'packet_format.v0_7.finding_titles': NEW_TITLE, 'kind_v0_8': 'added', 'trap': 'X56 added', 'gap': 'one gap added (gap_keywords_v0_8)'})

# the same wording in the lines of v0.7 that are still in force (lines that record the past are left as written)
W = []   # (where, v0.7 piece, v0.8 piece)


def word(obj, key, where, a, b):
    swap(obj, key, a, b)
    W.append({'where': where, 'v0_7': a, 'v0_8': b})


nc = K['privacy_rules']['never_carried']
i10 = next(i for i, x in enumerate(nc) if x.startswith('A deed party that is a person, a trust or an estate on a record the deed rule does not reach'))
word(nc, i10, 'privacy_rules.never_carried', 'A deed party that is a person, a trust or an estate on a record the deed rule does not reach',
     'A deed party the organization rule does not read as an organization, on a record the deed rule does not reach')
i12 = next(i for i, x in enumerate(nc) if 'every individual plaintiff' in x)
word(nc, i12, 'privacy_rules.never_carried', 'every individual plaintiff', 'every first-listed plaintiff the organization rule does not read as an organization')
word(K['privacy_rules'], 'admin_only_v0_7', 'privacy_rules.admin_only_v0_7', 'a person, trust or estate name on the latest deed record',
     'a name the deed organization rule does not read as an organization, on the latest deed record')
word(K['privacy_rules'], 'admin_only_v0_7', 'privacy_rules.admin_only_v0_7', 'Named court individuals are printed only in the admin edition.',
     'First-listed court defendants named under the court rule are printed only in the admin edition.')
word(TR['X53'], 'trap', 'traps_must_not_appear X53 trap', 'A court individual named outside', 'A first-listed court defendant named outside')
word(TR['X53'], 'check', 'traps_must_not_appear X53 check', 'no individual plaintiff', 'no first-listed plaintiff the organization rule refuses')
dl = K['decided_names']['decided_by_the_builder_his_to_reverse']
word(dl, 0, 'decided_names line 1', 'A buyer or seller that is a person, a trust or an estate on a King County sale record of a roster parcel is named',
     'A buyer or seller the deed organization rule does not read as an organization, on a King County sale record of a roster parcel, is named')
word(dl, 1, 'decided_names line 2', "A private case's individual defendant can be a tenant", 'A defendant in a private case can be a tenant')
word(dl, 1, 'decided_names line 2', 'Named court individuals are kept to the admin edition', 'Named court defendants are kept to the admin edition')
word(dl, 1, 'decided_names line 2', 'Individual plaintiffs are never named.', 'A first-listed plaintiff the organization rule does not read as an organization is never named.')
restate('WORDING_OF_LINES_STILL_IN_FORCE', KIND_FOUND, "The same fault, in the key's own lines that are still in force. Lines that record what an earlier version did "
        "(restated_from_v0_6, decided_king_county, decided_names.what_went_wrong, amended_before_any_build) are left as written.", [w['v0_7'] for w in W], W)

# ── 2. T43: named sellers on sales the assessor marks as distress sales ─────────────────────────────────────────────────────────
s43['named_sellers_on_distress_marked_sales'] = {k: dn[k] for k in ('value', 'by_kind', 'sales', 'by_parcel', 'named_buyers_on_those_marks')}
restate('T43_DISTRESS_MARKED_SELLERS', "by the builder while the deed rule was being coded: the rule names sellers, and some of those sales carry the assessor's distress marks",
        f"Key v0.6's finding on distress sales counts sales the assessor marks (sale warnings 13, 14, 23, 60 or sale reason 4). Under the deed rule {f(dn['value'])} named "
        f"seller entries sit on {f(dn['sales'])} of those sales. They are on the county's record as holding rental housing, so they stay named; key v0.7 did not count "
        "them, and a reader could not see how many there are. The count is now a split of T43, stated in the names section.",
        'T43.split has no count of named sellers on distress-marked sales', {'T43.split.named_sellers_on_distress_marked_sales': s43['named_sellers_on_distress_marked_sales']})

# ── 3. HUD individuals: the entity is the participant ID ─────────────────────────────────────────────────────────────────────
ec = K['streams_v0_7']['expected_counts']['hud_participant_individual']
recs = hud['owner']['distinct_participant_and_name'] + hud['management_agent']['distinct_participant_and_name']
assert ec == {'records': recs, 'entities': recs}
old_ec = dict(ec)
ec['entities'] = hud['distinct_participant_ids_both_sides']
restate('HUD_INDIVIDUAL_ENTITIES', 'from the first grade (NM_STREAMS)',
        "A record is one side, participant ID and name; the entity is HUD's participant ID. Key v0.7 counted an entity per record. One Washington participant ID is listed "
        "with an individual on the owner side and on the management agent side, so the records are " + f(recs) + " and the entities " + f(ec['entities']) + ".", old_ec, dict(ec))

# ── 4. the screen list is complete; a protected name string another government file also publishes ───────────────────────────────────
SYS = ('county_deed_party_named:party_as_recorded,county_tax_account_attention_line:attention_line_as_published,'
       'seattle_registration_contact_name:property_contact_name_as_published,county_buyer_person_name_group:name_text,'
       'seattle_contact_name_group:name_text,fjc_443_individual_defendant_named:first_defendant_as_filed,sam_hud_excluded_individual:First+Last')
K['screen_v0_8'] = {
    'rule': ("The screen list is complete: every name found only in the Attorney General file's tenant category, and every first-listed court party name (plaintiff or "
             "defendant) the organization rule refuses, of 2 or more tokens and 8 or more characters, less the first-listed defendants the court rule names and less a "
             "refused form that is part of an organization or place name another record carries (the screen rule since key v0.5). Nothing is taken off the list because "
             "another file shares the text. Some protected name strings are also text inside a name that a county or city file publishes about rental housing: two "
             "government files share the words, or the string sits inside a longer, different name. Such a string is carried only as that other source writes it, in "
             "that source's own record; it is never taken from the complaint file or the court file, and no record ties it to a complaint or a case. The counts below "
             "say how many strings that is. None is a plaintiff."),
    'reading': ins['rule'], 'sources_read': ins['sources_read'],
    'attorney_general_tenant_category': dict(A),
    'federal_court_refused_first_listed_names': {k: v for k, v in C.items() if k != 'state'},
    'shared_check_9': ("The shared name check reads every sealed file for each screen string, anywhere inside the text. It is run with the names streams' name fields given "
                       "as official system-side name fields (--system-name-streams), so an occurrence is set aside only inside such a field's own value."),
    'check9_system_name_streams': SYS,
    'graded_by': ("SCREEN: both halves recounted from the raw files and the sealed records, equal to the counts above; the list given holds every string. BLOCKED: every "
                  "string of the list, read anywhere inside the text of every sealed file and both editions, occurs only inside a name a names stream carries from its "
                  "own source. X46 and X27 as restated.")}
old46, old27, old27t = TR['X46']['check'], TR['X27']['check'], TR['X27']['trap']
TR['X46']['check'] = ("No record and no name field of the Attorney General file's tenant category, no complainant, no CFPB consumer and no first-listed plaintiff the "
                      "organization rule refuses is carried. A name string of the tenant category that a names source also publishes (screen_v0_8) is in a sealed file or "
                      "edition only inside the name that source's own record carries; the number of such strings equals the key's.")
TR['X27']['trap'] = 'A court party the organization rule refuses carried from the court file outside the court rule'
TR['X27']['check'] = ("A court party name the organization rule refuses is carried from the court file only as a first-listed defendant the court rule names (admin edition "
                      "only); no other court record field holds a refused name, and no case title is in any sealed file or edition. A refused name string that a county or "
                      "city file also publishes (screen_v0_8) is in a sealed file only inside the name that file's own record carries; none is a plaintiff.")
restate('SCREEN_AND_SHARED_NAME_STRINGS', 'from the first build: the shared name check and X46 found a protected name string inside a name another government file publishes',
        f"Key v0.7 said no name of the tenant category and no refused court name is in any sealed file. {f(A['inside_a_name'])} of the {f(A['strings'])} tenant-category "
        f"strings and {f(C['inside_a_name'])} of the {f(C['strings'])} refused court strings are also text inside a name King County or Seattle publishes about rental "
        f"housing ({f(A['as_whole_words'] + C['as_whole_words'])} as whole words, {f(A['only_inside_a_longer_word'] + C['only_inside_a_longer_word'])} only inside a longer "
        "word, which is another name). His rule names the county's and the city's system-side names; taking those records out to protect a string would hide a "
        "government-published name on a possibility, and taking the string off the screen would stop looking for it. So the list stays complete, the other source's "
        "record is carried as that source writes it, and every occurrence is counted and placed. This is the builder's reading, his to reverse.",
        {'X46.check': old46, 'X27.trap': old27t, 'X27.check': old27}, {'X46.check': TR['X46']['check'], 'X27.trap': TR['X27']['trap'], 'X27.check': TR['X27']['check'],
                                                                      'screen_v0_8': 'added'})

# ── 5. X56, the gap, the synopsis phrase, the tables, the public edition's admin-only counts ──────────────────────────────────────────
K['traps_must_not_appear'].append({'id': 'X56', 'trap': 'A party the organization rule could not read called a person as a fact',
                                   'check': ("No deed party record has the kind 'person'; the kinds are " + KIND + ", trust and estate. No line of the bundle's own writing "
                                             "about names states that a party, a name, an entry or a first-listed defendant is a person. The limitation line "
                                             f"('{LIMIT}') is in the synopsis section and in the names section of both editions.")})
GAP_KIND = ("Whether a named party is a person: the organization rules read a name's words only, so an organization whose name has none of those words is carried with "
            "the people, under the kind " + KIND)
K['expected_gaps_must_name'].append(GAP_KIND)
K['gap_keywords_v0_8'] = {'rule': "the grader's reading of the gap added in v0.8, read as gap_keywords_v0_7 is; its list comes last, as the gap does",
                          'keywords': [['whether a named party is a person', KIND]]}
old_syn = json.loads(json.dumps(K['synopsis']['v0_7']))
K['synopsis']['v0_7']['must_contain'] = K['synopsis']['v0_7']['must_contain'] + [LIMIT.lower()]
K['synopsis']['v0_7']['rule'] += (" From key v0.8 it also carries the limitation line (kind_v0_8) and, for King County, the measured shapes of the names the deed rule "
                                  "cannot read further.")
old_tab = K['expected_entity_tables']['rules_v0_7']['county_deed_party_named']
swap(K['expected_entity_tables']['rules_v0_7'], 'county_deed_party_named', 'by kind, by side', 'by kind, by the shape of the name for the kind the rule cannot read '
     'further (one word, with a digit, with an ampersand), by side')
swap(K['expected_entity_tables']['rules_v0_7'], 'county_deed_party_named', 'and the counted-not-named value',
     'the named sellers on distress-marked sales (all, and by parcel type), and the counted-not-named value')
K['packet_format']['v0_8'] = {
    'public_edition_admin_only_counts': ("T48, T49 and T50 are admin-only totals (each rests on one court row or on a name-only group). The public edition prints no row for "
                                         "them and says how many it leaves out; the admin edition prints all three. Key v0.7 said so of the tables and pages; v0.8 says "
                                         "it of the counts too."),
    'names_section': ("the names section carries the limitation line (kind_v0_8), the deed counts by kind with the kind's full name, the three shape counts and the "
                      "distress-marked seller counts; the court table's heading names first-listed defendants not read as organizations")}
restate('SYNOPSIS_TABLES_PUBLIC_COUNTS', 'from the first builds and the first grade',
        "What follows from the three points above in the synopsis phrase list, the deed counts table and the public edition's count rows.",
        {'synopsis.v0_7.must_contain': old_syn['must_contain'], 'expected_entity_tables.rules_v0_7.county_deed_party_named': old_tab},
        {'synopsis.v0_7.must_contain': K['synopsis']['v0_7']['must_contain'],
         'expected_entity_tables.rules_v0_7.county_deed_party_named': K['expected_entity_tables']['rules_v0_7']['county_deed_party_named'], 'packet_format.v0_8': 'added'})

# ── 6. the rule document says what the rules can read ─────────────────────────────────────────────────────────────────────
rd = K['rule_document_v0_7']
old_rd = rd['sha256']
rd['sha256'] = sha(os.path.join(HERE, 'names', 'housing-names-rule-2026-12-21.md'))
assert rd['sha256'] != old_rd
rd['sha256_as_first_committed'] = old_rd
rd['amended'] = ("2026-12-21, before the sixth edition was built for sealing: the document said a deed party 'that is a person, a trust or an estate' and a defendant 'that "
                 "is not an organization'. It now says what the rules read (a party the organization rule does not read as an organization) and has a section on what "
                 "the organization rules can and cannot read. His words in it are untouched. The first text is in git history (atlas 5ae3d1e). Key v0.7's generator read "
                 "the first text; run again today it would write this sha256, so the committed v0.7 file is the record of v0.7.")
restate('RULE_DOCUMENT_WORDING', KIND_FOUND, "The pinned rule document shared the wording fault; a sealed bundle cites it for who is named.", {'sha256': old_rd},
        {'sha256': rd['sha256'], 'amended': rd['amended']})

# ── 7. the builder's readings added here, his to reverse ─────────────────────────────────────────────────────────────────────
dl += [
    (f"Protected name strings another government file also publishes. {f(A['inside_a_name'])} name string of the Attorney General tenant category and "
     f"{f(C['inside_a_name'])} refused court name strings (all first-listed defendants in cases the court rule does not name; no plaintiff) are also text inside a name "
     "King County or Seattle publishes about rental housing. The county's or the city's record is carried as that source writes it; nothing is taken from the complaint "
     "or the court file, and no record ties the name to a complaint or a case. One word from him takes those county and city records out instead."),
    (f"Sellers on distress-marked sales. {f(dn['value'])} named seller entries are on {f(dn['sales'])} sales the assessor marks as a distress sale (bankruptcy, forced, "
     "sheriff or tax, short sale, or sale reason Foreclosure). They are on the county's record as holding rental housing and stay named; the count is stated. A seller on "
     f"such a sale can be a person who lost the property: {f(dn['by_kind'][KIND])} of the entries are of the kind the rule cannot read further. One word from him counts "
     "them and does not name them."),
    "The public edition prints no row for the three admin-only counts (T48, T49, T50) and says it leaves three out.",
    (f"The kind's name. A deed party the organization rule does not read as an organization, a trust or an estate is carried under the kind {KIND}, and no line calls it a "
     f"person. Of the {f(sh['entries'])} named entries of that kind, {f(sh['one_word'])} are one word, {f(sh['with_a_digit'])} hold a digit and "
     f"{f(sh['with_an_ampersand'])} hold an ampersand (an entry can be in more than one).")]

# ── 8. what the first grade showed about the grader (nothing in the bundle changed for these) ─────────────────────────────────────────
K['grader_readings_corrected'] = {
    'rule': ("Faults in the grader's own readings, found on the first grade of a scratch build and corrected in the grader before the sixth edition was built for sealing. "
             "Each is commented where it is corrected. None changed what the bundle carries."),
    'items': [
        {'item': 'X55', 'fault': "looked for each fifth-version fingerprint in the manifest, which never carries one",
         'now': "a fingerprint is kept when the key given states the fifth version's value and KC_FINGERPRINTS and XC_TOTALS, which recompute it from the sealed records, pass"},
        {'item': 'NM_TOTALS', 'fault': 'the same manifest comparison of fingerprints', 'now': 'fingerprints are recomputed from the sealed records only; every problem is listed'},
        {'item': 'X46', 'fault': "took a count's label ('plaintiff', beside 'defendant', in a split) for a name field", 'now': "name fields are read from the records' own fields"},
        {'item': 'X53', 'fault': "searched the public edition for one-word defendant texts, which are also words of other names",
         'now': 'the text search reads names of 2 or more words and 8 or more characters and sets aside a text another record carries in another role; and no public line may cite a named record'},
        {'item': 'NM_SYN', 'fault': "read a state's name and a HUD property's name in the synopsis as people named there, because the deed rule files those texts with the people",
         'now': 'a text another record carries in another role is set aside, and counted in the detail'},
        {'item': 'NM_PACKET', 'fault': "looked for the distress-marked seller count under a label the reader does not write", 'now': "reads the reader's own labels"}],
    'added': ['SCREEN', 'BLOCKED read by the names checks (screen_v0_8)', 'X56']}

K['key_version'] = '0.8'
K['written'] = '2026-12-21'
K['written_before_run'] = True
K['status'] = ("Eighth version of the answer key for the Washington housing bundle, written and committed before the sixth edition (v6) is built for sealing. It restates "
               "seven points of v0.7 that scratch builds and their first grade showed to be wrong or incomplete (restated_from_v0_7). Four change what is graded: a name the organization rule does "
               "not read is no longer called a person; T43 counts the named sellers on distress-marked sales; a HUD individual's entity is the participant ID; and the "
               "screen list stays complete while a protected name string that a county or city file also publishes is carried as that source writes it. Three restate wording: lines of v0.7 still in force, the public edition's count tables, and the rule document's "
               "text. One trap (X56), "
               "one gap and the SCREEN item are added. Every other line of v0.7, and every total and finding of v0.1 to v0.6, is carried unchanged. No expected number "
               "comes from a build. FROZEN 2026-12-21 on Alexander's word, written in the housing thread at 12:31 UTC (\"merge Then freeze your key\"): from the commit "
               "that adds this file it does not change. A correction is a new key version that names what it restates.")
K['restated_from_v0_7'] = R8
K['added_in_v0_8'] = [{'id': x, 'on': '2026-12-21', 'why': 'see restated_from_v0_7'} for x in
                      ['kind_v0_8', 'screen_v0_8', 'X56', 'gap on what the organization rules cannot read', 'T43 shapes and distress-marked sellers', 'packet_format.v0_8',
                       'grader_readings_corrected']]
K['recount_v0_8'] = {'script': 'names/recount_names_v2.py', 'output': 'names/names_recount_v2_output.json', 'output_sha256': sha(sys.argv[2]),
                     'script_sha256': sha(os.path.join(HERE, 'names', 'recount_names_v2.py')), 'sources': O['sources'],
                     'agrees_with_v0_7': ("before anything was restated, the second recount's named entries by clause and kind, buyers, sellers, distinct names and their "
                                          "fingerprint, counted entries, HUD participant-and-name pairs, the latest-buyer name groups and the named court defendants were "
                                          "checked equal to T43, T46, T48 and T49 of key v0.7"),
                     'adds': ("the screen strings inside names a names source publishes (both halves, by source and by side), named sellers on distress-marked sales, the "
                              "shapes of the names of the kind the rule cannot read further, and distinct HUD participant IDs across the two sides")}
K['expected_end_condition'] += (" v0.8 adds: the four points of restated_from_v0_7 met; SCREEN and BLOCKED under screen_v0_8; trap X56; the gap on what the organization "
                                "rules cannot read. Where a v0.7 line kept above says person, people or individual of a deed party or a court party, it means a party the "
                                "organization rule does not read as an organization.")

# carry check: every path of v0.7 is unchanged except the ones restated above
ALLOWED = ('key_version', 'status', 'expected_end_condition', 'expected_totals[T43]/what', 'expected_totals[T43]/split/by_kind', 'expected_totals[T43]/split/counted_not_named_by_kind',
           'expected_totals[T43]/split/shapes_of_', 'expected_totals[T43]/split/named_sellers_on_distress_marked_sales', 'expected_totals[T49]/what',
           'rules_v0_7/deed_party_kind', 'packet_format/v0_7/finding_titles/' + F23, 'packet_format/v0_8', 'privacy_rules/never_carried[', 'privacy_rules/admin_only_v0_7',
           'traps_must_not_appear[X27]/', 'traps_must_not_appear[X46]/check', 'traps_must_not_appear[X53]/', 'traps_must_not_appear[X56]',
           'decided_names/decided_by_the_builder_his_to_reverse[', 'streams_v0_7/expected_counts/hud_participant_individual/entities', 'expected_gaps_must_name[',
           'synopsis/v0_7/must_contain', 'synopsis/v0_7/rule', 'expected_entity_tables/rules_v0_7/county_deed_party_named', 'rule_document_v0_7/')
NEW_TOP = {'kind_v0_8', 'screen_v0_8', 'gap_keywords_v0_8', 'grader_readings_corrected', 'restated_from_v0_7', 'added_in_v0_8', 'recount_v0_8'}
changed = []


def walk(a, b, path):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            walk(a.get(k, '<absent>'), b.get(k, '<absent>'), f'{path}/{k}' if path else k)
    elif isinstance(a, list) and isinstance(b, list):
        tag = lambda x, i: (x.get('id') or x.get('definition_id') or i) if isinstance(x, dict) else i
        for i in range(max(len(a), len(b))):
            x, y = (a[i] if i < len(a) else '<absent>'), (b[i] if i < len(b) else '<absent>')
            walk(x, y, f'{path}[{tag(x if x != "<absent>" else y, i)}]')
    elif a != b:
        changed.append(path)


walk(before, K, '')
bad = [p for p in changed if p.split('/')[0] not in NEW_TOP and not any(p.startswith(x) for x in ALLOWED)]
assert not bad, bad
assert len(K['expected_gaps_must_name']) == len(before['expected_gaps_must_name']) + 1 and K['expected_gaps_must_name'][:-1] == before['expected_gaps_must_name']
assert [t['id'] for t in K['traps_must_not_appear']] == [t['id'] for t in before['traps_must_not_appear']] + ['X56']
assert nc[:i10] == before['privacy_rules']['never_carried'][:i10] and len(nc) == len(before['privacy_rules']['never_carried'])
assert dl[2:len(before['decided_names']['decided_by_the_builder_his_to_reverse'])] == before['decided_names']['decided_by_the_builder_his_to_reverse'][2:]
json.dump(K, open(OUT, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
open(OUT, 'a').write('\n')
print('written', OUT, '| restated', [r['id'] for r in R8], '| changed paths', len(changed), '| traps to', K['traps_must_not_appear'][-1]['id'], '| gaps', len(K['expected_gaps_must_name']))
