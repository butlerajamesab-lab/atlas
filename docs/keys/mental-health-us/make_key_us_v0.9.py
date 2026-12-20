#!/usr/bin/env python3
"""Writes US_MENTAL_HEALTH_FEDERAL_SLICE_KEY v0.9 from key v0.8. No number is typed by hand and no fact changes.

v0.9 restates one v0.6 check that v0.8 said "holds as written" (X52) but that cannot hold for v6 by design:
X31 (unchanged from v2) compares every record id except SAMHSA's, every spine row except the directory's, every records_spine
row except the listings' and every total except N41 and N42 with the sealed v2 slice. v6 adds, by design and as v0.7 keys them,
the provider-number records (nppes_org_<st>_mh), the unit hospitals' enrollment records (cms_unit_hospital_enrollment), the
provider_number spine rows, one records_spine row per enrollment record those rows point to, and totals N46 to N49. So X31 also
sets those aside now (per_jurisdiction.unchanged_from_v2.set_aside_v0.9). What it still compares is unchanged.
Found by grading a trial build of WA, UT, HI and PR (builder 0.6.0, key v0.8, 2026-12-20): X31 failed in all four on exactly
these items, and every other check, X43 to X50 included, passed. v0.8 is kept beside this file, unchanged.
Usage: python3 -I make_key_us_v0.9.py <key_v0.8.json> <out.json>
"""
import json, sys
K = json.load(open(sys.argv[1])); OUT = sys.argv[2]
assert K['version'] == '0.8'
K['version'] = '0.9'
K['basis'] = list(K['basis']) + [
    "Restated from v0.8 (atlas af2817c) before the full build: X31 (unchanged from v2) sets aside what v0.7 adds (provider-number records, the unit hospitals' "
    "enrollment records, provider_number spine rows, the records_spine rows of the records they point to, totals N46 to N49). No fact changes."]
K['recount']['key_writer_v0.9'] = 'make_key_us_v0.9.py'
n = 0
for st, E in K['per_jurisdiction'].items():
    U = E['unchanged_from_v2']
    U['set_aside_v0.9'] = {'record_streams': [E['provider_number']['stream'], 'cms_unit_hospital_enrollment'],
                           'spines': ['provider_number'],
                           'records_spine_of_records_pointed_by': ['provider_number'],
                           'totals': ['N46', 'N47', 'N48', 'N49'],
                           'rule': ("X31 also sets aside the records of these streams, the spine rows of these spines, the records_spine rows of the records a "
                                    "provider_number row points to, and these totals; everything else it compares still equals the sealed v2 slice exactly")}
    n += 1
K['traps']['X31'] = ("unchanged from v2 (per_jurisdiction.unchanged_from_v2): the record ids other than the SAMHSA stream, the spine rows other than directory, "
                     "the records_spine rows other than those of listings, and the totals other than N41 and N42 equal the sealed v2 slice exactly; from v0.9 it "
                     "also sets aside what set_aside_v0.9 names (what v0.7 adds)")
K['traps']['X52'] = ("the v0.6 checks that pin v4 or v5 as unchanged (X40, X42) are read through unchanged_from_v5 and synopsis_from_v5 for v6 (not run from v0.8); "
                     "X31 is read with set_aside_v0.9 (v0.9); every other v0.6 check holds as written")
K['changes_from_v0.8'] = [{'what': 'X31 restated with per_jurisdiction.unchanged_from_v2.set_aside_v0.9; X52 restated to say so',
                           'why': 'X31 could not hold for v6 by design; found by grading a trial build of WA, UT, HI and PR under v0.8, where X31 failed in all four '
                                  'and every other check passed'}]
json.dump(K, open(OUT, 'w'), indent=1, ensure_ascii=False)
print('written', OUT, 'jurisdictions', n)
