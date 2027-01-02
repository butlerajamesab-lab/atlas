#!/usr/bin/env python3
"""Writes US_EPA_WATER_KEY_v0.9.json and WA_EPA_WATER_KEY_v0.8.json: every earlier figure kept; the system side printed in full, and no one else named.

Run: python3 -I make_us_epa_water_key_v0_9.py <key v0.8.json> <WA key v0.6.json> <counts v0.9.json> <written UTC> <US out.json> <WA out.json>
"""
import copy, hashlib, json, os, sys

OLD, WA_OLD, COUNTS, WRITTEN, OUT, WA_OUT = sys.argv[1:7]
k, wa, c = (json.load(open(f, encoding='utf-8')) for f in (OLD, WA_OLD, COUNTS))
was = copy.deepcopy(k)
here = os.path.dirname(os.path.abspath(OLD))
HOMES, INSIDE = 'US_EPA_WATER_annex_home_permits_v0.9.tsv', 'US_EPA_WATER_annex_comment_names_left_out_v0.9.tsv'
for f in (HOMES, INSIDE):
    b = open(os.path.join(here, f), 'rb').read()
    k['annexes'][f] = {'rows': b.count(b'\n') - 1, 'sha256': hashlib.sha256(b).hexdigest()}
for pl, x in k['jurisdictions'].items():
    x['expected'].update(c[pl])
GAP = "What a visit or a survey found is not carried, apart from an inspector's free-text comment on a complete survey. Those are printed in the last part of report 01 as EPA has them, without the name of any private person."
g = next(x for x in k['gaps_every_packet_names'] if x['gap'].startswith("Inspectors' free-text comments")); g['gap'] = GAP
WHO = "Alexander (project chat; the project's coordinator, a Claude session, reads it as the answer to this lane's question)"
DECIDED = [{'when': '2027-01-02T12:55:22Z', 'who': WHO, 'what': 'If the government prints it, we print it.', 'read_as': "Contact details and inspectors' comments go in."},
           {'when': '2027-01-02T12:55:39Z', 'who': WHO, 'what': 'Essentially all system side names. Anybody not on system side being squashed by system not named.', 'read_as': "Owners, operators, contacts, permit holders, inspectors and officials are named. In inspectors' comments, residents, customers and anyone who complained are not."},
           {'when': '2027-01-02T12:58:16Z', 'who': WHO, 'what': 'No naming done to ours.', 'read_as': 'The names on permits for one home are left out.'}]
RULE = {
    'system_side': "Every permit holder, facility, water system, organization, contact, inspector and official is named as EPA's file prints it, with the contact details and addresses EPA prints, except as below.",
    'not_named': {'permits_for_one_home': {'permits': k['annexes'][HOMES]['rows'], 'list': HOMES, 'in_its_place': {'PERMIT_NAME and FACILITY_NAME, as the list says': '[name left out]', 'LOCATION_ADDRESS and SUPPLEMENTAL_ADDRESS_TEXT, where EPA gives one': '[address left out]'},
                                           'how_found': 'make_private_household_list_v1.py: EPA industry code, words for one home, or a person\'s name with no business beside it; then read by eye'},
                  'people_in_comments': {'names': k['annexes'][INSIDE]['rows'], 'list': INSIDE, 'in_its_place': '[name left out]', 'who': 'a resident, a tenant, a customer, or a person who complained; the list gives the place in the comment, never the name',
                                         'how_found': "Names were looked for by machine in the 14,979 comments of the every-state packets (EPA's own contact names as the word list, and words such as complaint, resident, tenant, customer, residence) and the lines found were read by eye. A name the search does not know could be missed."}},
    'unclear_names_stay': 'A farm, a land site or a bare personal name with no sign that the permit is for one home stays named.',
    'still_not_carried': ["the evaluation codes of a site visit, the security one among them: EPA's file prints them and no one has decided on them"],
    'order_summaries': "EPA's summary of an order is printed verbatim, with any e-mail address in it.",
    'lists_kept': k['names_rule']['lists_kept'], 'public_repository': k['names_rule']['public_repository'], 'trap': 'X25'}
TRAPS = {'X12': "an e-mail address, phone number or street address in the reports that EPA's own order summary does not hold; in the last part of report 01 or a record, one that differs from EPA's file",
         'X17': "SECURITY_EVAL_CODE in any file; a comment changed in any character but the names the list gives",
         'X25': 'the name or home address at a permit for one home, or a listed name in a comment, in any file of a packet or on its page; any other name left out, shortened or replaced'}
for t in k['traps_must_not_appear']:
    t['trap'] = TRAPS.get(t['id'], t['trap'])
k['decided'] += DECIDED; k['names_rule'] = RULE
k['contacts_and_comments'] = {'report': '01-record.md, its last part', 'contact_details': "one record for each water system record in the packet, with EPA's e-mail, phone, fax and mailing address columns", 'facility_addresses': 'one record for each permit in the packet',
                              'comments': "one record for each row of SDWA_SITE_VISITS with VISIT_REASON_CODE SNSV and a comment, at a system that has a record of surveys", 'counted': ['count_contacts_and_comments_v1.py', 'recount_contacts_and_comments_v1.py (SQLite, from the built packets)'],
                              'washington_own_packet': c['WA_own_packet']}
k.update(key_version='0.9', written=WRITTEN, supersedes='0.8 (every figure and quote in it is kept; its names rule is not)', written_before_run=True, status='written before the builder was changed to match it; not frozen')
k['changed_from_0_8'] = [{'what': "Contact details, facility addresses and inspectors' comments are added.", 'figures_changed': 0}, {'what': f"Names are left out at {k['annexes'][HOMES]['rows']:,} permits for one home.", 'figures_changed': 0}]
for a in ('national', 'quotes', 'findings'):
    assert k[a] == was[a]
for pl, x in k['jurisdictions'].items():
    assert {a: v for a, v in x['expected'].items() if a not in c[pl]} == was['jurisdictions'][pl]['expected']
json.dump(k, open(OUT, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)

wa['expected_gaps_must_name'][13]['gap'] = GAP
m = wa['expected_findings'][11]['must_say']
m[m.index("inspectors' comments and what each survey found are not carried")] = "inspectors' comments are in the last part of report 01; what each survey found is not otherwise carried"
o = wa['scope']['out_of_scope']; o[o.index('what an inspector found: comments, outcome codes and survey evaluation codes')] = 'what an inspector found: outcome codes and survey evaluation codes'
wa['privacy_rules'][2] = "A water system contact's e-mail, phone, fax and mailing address are printed as EPA's file prints them, in the last part of report 01 and its records."
for t in wa['traps_must_not_appear']:
    t['trap'] = {'X18': TRAPS['X12'], 'X27': TRAPS['X17']}.get(t['id'], t['trap'])
wa['decided'] += DECIDED
wa['contacts_and_comments'] = c['WA_own_packet']['contacts_and_comments']
wa['permits_for_one_home'] = c['WA_own_packet']['names_left_out']['permits']
wa.update(key_version='0.8', written=WRITTEN, written_before_run=True, status='written before the builder was changed to match it; not frozen',
          supersedes='WA_EPA_WATER_KEY_v0.6.json (kept beside this file, unchanged). No v0.6 count is wrong; this version adds contact details, facility addresses and comments. Version 0.7 left names out and no packet uses it.')
json.dump(wa, open(WA_OUT, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print(k['changed_from_0_8'], wa['contacts_and_comments'])
