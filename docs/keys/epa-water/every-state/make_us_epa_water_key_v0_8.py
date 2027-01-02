#!/usr/bin/env python3
"""Writes US_EPA_WATER_KEY_v0.8.json: key v0.7 with every figure kept, and no name left out of a packet any more.

Run: python3 -I make_us_epa_water_key_v0_8.py <key v0.7.json> <key v0.4.json> <written UTC> <out.json>
The lists of names left out stay beside the key, by number only, so names can be obscured later. This key holds no name from them.
"""
import json, sys

OLD, V4, WRITTEN, OUT = sys.argv[1:5]
k, v4 = (json.load(open(f, encoding='utf-8')) for f in (OLD, V4))
LISTS = ['US_EPA_WATER_annex_names_left_out_v0.7.tsv', 'US_EPA_WATER_annex_system_names_left_out_v0.6.tsv']
kept = {f: k['annexes'].pop(f) for f in LISTS}
old = {a: k['national'].pop(a) for a in ('names_left_out', 'system_names_left_out')}
for x in k['jurisdictions'].values():
    for a in old:
        del x['expected'][a]
assert all(k[a] == v4[a] for a in ('national', 'jurisdictions', 'annexes', 'quotes', 'findings'))          # what the packets were checked against while they still printed every name
k.update(key_version='0.8', written=WRITTEN, supersedes='0.7 (every figure and quote in it is kept; its names rule is not)', written_before_run=True, status='written before the builder was changed to match it; not frozen')
k['decided'].append({'when': '2027-01-02T11:04Z', 'who': "Alexander (project thread, about the whole body of work; the project's coordinator, a Claude session, reads it as covering these packets)",
                     'what': 'Make sure not to leave out any names, addresses, places, or things. We can always obscure stuff later if we need to, but it has to be in the audits that are being exported. This has to be transparent straight through for any inspector of our work to corroborate.',
                     'replaces': ['2026-12-31T01:17Z', '2027-01-02T09:28Z', '2027-01-02T09:58Z']})
k['decided'].append({'when': '2027-01-02T11:06Z', 'who': 'Alexander (project chat)',
                     'what': "You must remind everyone that we are the vessel. We do not judge, we do not jury, we do not execute. All we do is present the facts as they are. The only way this works is if we're using the verbatim text, setting it side by side to the verbatim text of other agencies."})
k['names_rule'] = {
    'rule': "Every permit holder, facility, water system, organization and administrative contact is named as EPA's file prints it, and so is an address standing in a name field. Some of them are private people. Nothing stands in place of a name.",
    'lists_kept': {'why': 'so that names can be obscured later; no packet reads them', 'permits': old['names_left_out']['permits'], 'water_systems': old['system_names_left_out']['systems'], 'files': kept},
    'still_not_carried': ["a water system contact's e-mail, phone, fax and street address", "inspectors' free-text comments (Alexander, decision card, 2026-12-22 18:05 UTC)"],
    'order_summaries': "EPA's summary of an order is printed verbatim, with any e-mail address in it. Two summaries hold one (06-2011-1240, 04-2025-5008); versions 0.2 to 0.7 replaced them.",
    'public_repository': 'The Atlas repository is public. No name from the lists is written in it; the packets that print them are not kept in it.',
    'trap': 'X25'}
k['traps_must_not_appear'] = [({'id': 'X25', 'trap': "a name, or an address in a name field, left out, shortened or replaced at any permit, water system or order, in any file of a packet or on its page"} if t['id'] == 'X25' else
                               {'id': 'X12', 'trap': "a water system contact's e-mail, phone, fax or street address, or an e-mail address that EPA's own order summary does not hold; a summary changed in any word"} if t['id'] == 'X12' else t) for t in k['traps_must_not_appear']]
k['changed_from_0_7'] = [{'what': f"Names are printed again at {old['names_left_out']['permits']:,} permits and {old['system_names_left_out']['systems']} water systems.", 'figures_changed': 0},
                         {'what': "E-mail addresses are printed again in EPA's summaries of two orders, so every summary is verbatim.", 'figures_changed': 0}]
json.dump(k, open(OUT, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print(k['changed_from_0_7'], k['names_rule']['lists_kept'])
