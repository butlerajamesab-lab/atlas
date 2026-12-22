"""Shared by make_wa_housing_key_v0_9.py and national/make_us_housing_key_v0_9.py: what key v0.9 corrects, applied to one jurisdiction's block.

The fault. HUD's multifamily property file writes participant ID 0, with no name, company type, address or phone, where it lists no owner or no
management agent. Every housing key up to v0.8, my recounts behind them and the builder counted 0 as one owner or one agent. The Prism lane
found it on three Washington properties (2026-12-22). Every value here is copied from the corrected recounts; none is typed and none comes from
a build. Each old value must equal the old recount's before it is replaced, so nothing else can move."""
OWN, AGT = 'export.housing.owner_portfolio_by_participant_id', 'export.housing.management_agent_reach_by_participant_id'
RULE = ("HUD's property file writes participant ID 0, with no name, company type, address or phone, where it lists no owner or no management agent for a property. ID 0 is "
        "never an owner, an agent, an entity, an explorer row or part of any count. The property's own record keeps the 0 as HUD wrote it.")
SHOWN = 'HUD lists no owner or no management agent'
TRAPS = [('Participant ID 0 counted, carried or shown as an owner or a management agent',
          "No owner or agent record, entity, finding, overlap or explorer row carries participant ID 0. For each property where HUD writes 0, the property view's cell is "
          "blank with a reason that says HUD lists none. T04 and T05 each carry properties_none_listed, equal to the key's (a 0 there is a counted result)."),
         ('Compact explorer files missing, outside the seal, or different from the plain files',
          "data/explorer_index.json.gz and data/records_spine.json.gz are listed in SHA256SUMS. Unpacked, the first holds the same rows, in the same order, entities, roster, "
          "spines, domain and jurisdiction as data/spine.json and data/slim_index.json, and the second equals data/records_spine.json byte for byte."),
         ('A link made by address text alone labeled as made by name alone',
          "Every shared_address explorer row, and every match record behind it, is admin with visibility_reason address_only (explorer link visibility key, item V09). Exact-name "
          "rows stay name_only. Finding-level reasons are unchanged.")]


def apply(totals, findings, xv, tables, r_old, r_new, x_old, x_new, none, changes):
    """r_old/r_new: {'T04': [...], 'T05': [...]}; x_old/x_new: the cross-vector recount's block for this jurisdiction; none: [owner, agent] properties."""
    T = {t['id']: t for t in totals}

    def put(obj, key, old, new, where):
        assert obj[key] == old, (where, obj[key], old)
        if old != new:
            obj[key] = new
            changes.append({'where': where, 'v0_8': old, 'v0_9': new})
    for t, n in (('T04', none[0]), ('T05', none[1])):
        put(T[t], 'value', r_old[t], r_new[t], t)
        T[t]['properties_none_listed'] = n
        assert r_old[t][0] - r_new[t][0] == (1 if n else 0), t
    put(T['T24'], 'value', x_old['T24'], x_new['T24'], 'T24')
    assert T['T24']['value']['with_owner_participant_id'] + none[0] == T['T24']['value']['properties'] == T['T24']['value']['with_agent_participant_id'] + none[1]
    F = {f['definition_id']: f for f in findings}
    for d, t in ((OWN, 'T04'), (AGT, 'T05')):
        put(F[d], 'value', r_old[t][1], r_new[t][1], d + ' value')
        put(F[d], 'properties', r_old[t][2], r_new[t][2], d + ' properties')
        assert F[d]['value'] > 0, 'a finding emptied by the correction needs a decision'
    for d, n in xv['finding_property_sets'].items():
        put(xv['finding_property_sets'], d, x_old['finding_property_sets'][d]['properties'], x_new['finding_property_sets'][d]['properties'], 'finding_property_sets ' + d)
    so = {tuple(sorted(o['findings'])): o['properties_in_both'] for o in x_old['overlap']}
    sn = {tuple(sorted(o['findings'])): o['properties_in_both'] for o in x_new['overlap']}
    for o in xv['overlap']:
        k = tuple(sorted(o['findings']))
        put(o, 'properties_in_both', so[k], sn[k], 'overlap ' + ' | '.join(k))
    for d in tables:
        if d in x_old['entity_tables']:
            for k in tables[d]:
                if k in x_old['entity_tables'][d]:
                    put(tables[d], k, x_old['entity_tables'][d][k], x_new['entity_tables'][d][k], f'entity table {d} {k}')
