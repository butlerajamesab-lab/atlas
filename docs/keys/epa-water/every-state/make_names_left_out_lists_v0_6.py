#!/usr/bin/env python3
"""Writes the two v0.6 lists of names left out: permits, and water systems. Official numbers only, never a name.

Run: python3 -I make_names_left_out_lists_v0_6.py <permits list v0.5.tsv> <Prism's private-names-withheld.key.v0.1.json> <SDWA_PUB_WATER_SYSTEMS.csv> <out dir>
Alexander, decision card, 2027-01-02 09:28 UTC: the packets leave out every name the Explorer withholds. The Explorer shows no name at all at those
numbers, so here both the holder's and the facility's name are left out, and at a water system its name, its organization and its contact.
"""
import csv, json, os, sys

OLD, PRISM, SYSTEMS, OUT = sys.argv[1:5]
csv.field_size_limit(1 << 30)
with open(OLD, encoding='utf-8') as fh:
    rd = csv.DictReader(fh, delimiter='\t'); COLS, rows = rd.fieldnames, {r['permit']: r for r in rd}
K = json.load(open(PRISM, encoding='utf-8'))
permits, systems = ({x for v in K[k].values() for x in v} for k in ('epa_discharge_permits', 'epa_drinking_water_systems'))
add = lambda p, kind, holder: rows.setdefault(p, dict(zip(COLS, (p, 'not clear', kind, holder, '1'))))
for p in permits:
    add(p, 'withheld by the Explorer', '1')
# the same bare personal name, at a permit the Explorer does not list (it lists permits past their end date; these are in force)
for p in ('INRA06693', 'MO0124133', 'PA0225045', 'PA0225509', 'PA0225517', 'PA0226289', 'PA0278530', 'PA0278564', 'TX0140511'):
    assert p not in rows; add(p, 'same name as a withheld permit', '1')
# the same card: unclear facility names at sites a company holds. The company stays named.
for p in ('PA0103047', 'PA0245135', 'PA0285439'):
    add(p, 'street address in the facility field', '0')
for p in ('PA030002D', 'PAD090013', 'PAD150017', 'PAD150050', 'PAD150060', 'PAD150214', 'PAD150241', 'PAD150292', 'PAD150383', 'PAD360078', 'PAD390041', 'PAD460077'):
    add(p, 'family name on a land site', '0')


def write(name, cols, rs):
    with open(os.path.join(OUT, name), 'w', encoding='utf-8', newline='') as fh:
        w = csv.DictWriter(fh, cols, delimiter='\t', lineterminator='\n'); w.writeheader(); w.writerows(rs)
    print(name, len(rs))


write('US_EPA_WATER_annex_names_left_out_v0.6.tsv', COLS, [rows[p] for p in sorted(rows)])
with open(SYSTEMS, newline='', encoding='utf-8', errors='replace') as fh:
    epa = {r['PWSID']: r for r in csv.DictReader(fh) if r['PWSID'] in systems}
assert set(epa) == systems
flag = lambda p, c: '1' if epa[p][c].strip() else '0'          # a blank in EPA's file stays a blank
write('US_EPA_WATER_annex_system_names_left_out_v0.6.tsv', ['system', 'system_name_left_out', 'organization_left_out', 'contact_left_out'],
      [{'system': p, 'system_name_left_out': flag(p, 'PWS_NAME'), 'organization_left_out': flag(p, 'ORG_NAME'), 'contact_left_out': flag(p, 'ADMIN_NAME')} for p in sorted(systems)])
