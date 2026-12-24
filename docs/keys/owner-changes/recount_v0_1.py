# Independent recount for the SNF change-of-ownership key (Python, csv module only).
# Not the builder. Usage: recount_v0_1.py CHOW.csv CHOW_NPIs.csv CHOW_Owners.csv SNF_Enrollments.csv SNF_All_Owners.csv
import csv, io, sys, json, hashlib, collections
def rows(p):
    raw = open(p, 'rb').read()
    try:
        text = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        text = raw.decode('latin-1')  # CMS files with a stray 0xA0 (no-break space) byte
    yield from csv.DictReader(io.StringIO(text, newline=''))
def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''): h.update(b)
    return h.hexdigest()
chow_p, npi_p, own_p, enr_p, allown_p = sys.argv[1:6]
C = list(rows(chow_p))
iso = lambda d: f"{d[6:10]}-{d[0:2]}-{d[3:5]}" if len(d) == 10 and d[2] == '/' else d
dates = [iso(r['EFFECTIVE DATE']) for r in C if r['EFFECTIVE DATE']]
key3 = collections.Counter((r['ENROLLMENT ID - BUYER'], r['ENROLLMENT ID - SELLER'], iso(r['EFFECTIVE DATE'])) for r in C)
enr = {r['ENROLLMENT ID']: r for r in rows(enr_p)}
enr_ccn = {r['CCN'] for r in enr.values()}
allown_enr = {r['ENROLLMENT ID'] for r in rows(allown_p)}
N = list(rows(npi_p)); O = list(rows(own_p))
chow_enr = {r['ENROLLMENT ID - BUYER'] for r in C} | {r['ENROLLMENT ID - SELLER'] for r in C}
wa = [r for r in C if r['ENROLLMENT STATE - BUYER'] == 'WA']
out = {
  'inputs_sha256': {k: sha(p) for k, p in zip(['chow', 'chow_npis', 'chow_owners', 'snf_enrollments', 'snf_all_owners'], sys.argv[1:6])},
  'rows': len(C),
  'type_counts': dict(sorted(collections.Counter(r['CHOW TYPE TEXT'] for r in C).items())),
  'effective_date_min': min(dates), 'effective_date_max': max(dates), 'blank_effective_dates': len(C) - len(dates),
  'distinct_buyer_ccn': len({r['CCN - BUYER'] for r in C}),
  'rows_buyer_ccn_ne_seller_ccn': sum(1 for r in C if r['CCN - BUYER'] != r['CCN - SELLER']),
  'duplicate_buyer_seller_date_keys': sum(1 for v in key3.values() if v > 1),
  'rows_by_year': dict(sorted(collections.Counter(d[:4] for d in dates).items())),
  'buyer_state_not_seller_state': sum(1 for r in C if r['ENROLLMENT STATE - BUYER'] != r['ENROLLMENT STATE - SELLER']),
  'wa_rows_buyer_state': len(wa), 'wa_distinct_ccn': len({r['CCN - BUYER'] for r in wa}),
  'wa_rows_2024_on': sum(1 for r in wa if iso(r['EFFECTIVE DATE']) >= '2024-01-01'),
  'wa_newest_effective': max(iso(r['EFFECTIVE DATE']) for r in wa),
  'join_buyer_ccn_in_snf_enrollments': sum(1 for r in C if r['CCN - BUYER'] in enr_ccn),
  'join_buyer_enrollment_in_snf_enrollments': sum(1 for r in C if r['ENROLLMENT ID - BUYER'] in enr),
  'join_seller_enrollment_in_snf_enrollments': sum(1 for r in C if r['ENROLLMENT ID - SELLER'] in enr),
  'join_buyer_enrollment_in_snf_all_owners': sum(1 for r in C if r['ENROLLMENT ID - BUYER'] in allown_enr),
  'npi_rows': len(N), 'npi_rows_enrollment_in_chow': sum(1 for r in N if r['ENROLLMENT ID'] in chow_enr),
  'multiple_npi_flag_rows': sum(1 for r in C if r['MULTIPLE NPI FLAG - BUYER'] == 'Y' or r['MULTIPLE NPI FLAG - SELLER'] == 'Y'),
  'owner_rows': len(O), 'owner_rows_enrollment_in_chow': sum(1 for r in O if r['ENROLLMENT ID'] in chow_enr),
  'owner_distinct_enrollments': len({r['ENROLLMENT ID'] for r in O}),
}
json.dump(out, sys.stdout, indent=1)
