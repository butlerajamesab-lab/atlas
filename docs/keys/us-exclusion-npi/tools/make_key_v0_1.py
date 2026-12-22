"""Writes US_EXCLUSION_NPI_KEY_v0.1.json from my independent scan (results/leie-npi-scan-v1.json), the OIG list itself and the denominator recount. Run before the builder exists.
Usage: python3 -I make_key_v0_1.py <scan.json> <leie.csv.gz> <denominator.json> <slices.json> <out.json>"""
import collections, csv, gzip, hashlib, json, sys
scan = json.load(open(sys.argv[1])); den = json.load(open(sys.argv[3])); out = sys.argv[5]
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
tot = collections.Counter(); notreinst = set()
for r in csv.DictReader(gzip.open(sys.argv[2], 'rt', encoding='utf-8', newline='')):
    tot['rows'] += 1
    if not r['LASTNAME'].strip(): continue
    tot['person'] += 1
    npi = r['NPI'].strip()
    if npi in ('', '0000000000'): tot['person_no_npi'] += 1; continue
    tot['person_with_npi'] += 1
    if r['REINDATE'].strip() in ('', '00000000'): notreinst.add(npi)
N = scan['npis']; S = scan['summary']
st = collections.Counter(s for v in N.values() for s in v['held_in'])
types = collections.Counter(x['excltype'] for v in N.values() for x in v['exclusion_records'])
years = collections.Counter(x['excldate'][:4] for v in N.values() for x in v['exclusion_records'])
late = sum(1 for v in N.values() if any(x['excldate'][:4] >= '2024' for x in v['exclusion_records']))
two = sum(1 for v in N.values() if len({x['state'] for x in v['exclusion_records']} | set(v['held_in'])) >= 2)
csvsha = hashlib.sha256(gzip.open(sys.argv[2], 'rb').read()).hexdigest()
assert csvsha.startswith('af5addad'), csvsha
J = lambda d: json.dumps(d, sort_keys=True)
assert len(N) == S['npis_matched_nationally'] == 332 and two == S['npis_with_a_second_state_x11'] == 76 and len(notreinst) == 8186
I = []
def item(i, e): I.append({'id': i, 'expect': e})
item('EX-01', f"inputs: the OIG exclusion list (gz copy sha256 {sha(sys.argv[2])}; uncompressed csv sha256 {csvsha}, {tot['rows']:,} rows, {tot['person']:,} person rows, {tot['person_with_npi']:,} of them with an NPI, {len(notreinst):,} distinct NPIs not reinstated) and the 210 sealed slices of the national owner join slice list (sha256 {sha(sys.argv[4])}), each read at its seal. Counted from the list only: person rows with an NPI that is not 0000000000 and no reinstatement date.")
item('EX-02', f"matched by NPI against every NPI held in every slice at once (Prism exclusions key v0.5 X10): {len(N)} NPIs are on the list and held in a slice, one row each. All {len(N)} are held in the mental health lane and the pharmacy lane; 0 in elder care; 0 in housing. A mental health row and a pharmacy row for the same NPI in the same state are one row. {S['npis_in_two_or_more_slice_states']} NPIs are held in two or more slice states. {sum(1 for p in scan['per_slice'] if p['npis_matched'])} slices hold at least one ({J(dict(collections.Counter(p['lane'] for p in scan['per_slice'] if p['npis_matched'])))}).")
item('EX-03', f"the slice state of each row (for a prescriber, the Part D 2024 state): {J(dict(sorted(st.items())))} ({len(st)} states). The states are the slice jurisdictions; they are not where anyone lives or works.")
item('EX-04', f"two states (X09, X11): {two} of {len(N)} NPIs have a second state, meaning a state on OIG's exclusion record that differs from the slice state; {len(N) - two} have the same one state on both. Each row shows the two side by side, each labeled by its source (\"state on OIG's exclusion record\", \"state of the slice where the same NPI is held\"). No arrow, no 'moved from'.")
item('EX-05', f"exclusion records: {sum(len(v['exclusion_records']) for v in N.values())} records for the {len(N)} NPIs ({sum(1 for v in N.values() if len(v['exclusion_records']) > 1)} NPIs have two records, each printed). By type {J(dict(sorted(types.items())))}. By year of exclusion date {J(dict(sorted(years.items())))}. {late} of {len(N)} NPIs carry an exclusion dated 2024 or later. Waiver state (WVRSTATE) is printed only as its own field, on {sum(1 for v in N.values() for x in v['exclusion_records'] if x['wvrstate'])} record(s), and is never a state where the NPI is held.")
item('EX-06', "each row carries the name as OIG's list prints it: BUSNAME when OIG prints one, else LASTNAME, FIRSTNAME MIDNAME with a blank middle name dropped (X07, X08); the exclusion type and date exactly as OIG prints them; the record ids (first 8 characters) of the exclusion record and of the Part D row in the slice. Not carried: UPIN, date of birth, street address, specialty.")
item('EX-07', f"denominator (XT04): {len(N)} of {den['distinct_partd_prescriber_npis_nationally']:,} distinct Part D 2024 prescriber NPIs in the {den['slices_read']} mental health and pharmacy slices (mental health lane {den['by_lane']['mh']:,}, pharmacy lane {den['by_lane']['ph']:,}), and {len(N)} of {len(notreinst):,} NPIs on the list. Every count on the page has its denominator beside it.")
item('EX-08', f"the NPI is the only join (XT05, X13). Names are shown, never used as a key. The {tot['person_no_npi']:,} person rows on the list with no NPI are counted, never matched to anyone, and the page says so. The 4 business names (50 rows) Atlas found by exact name (XT02) are not in this edition; they are the admin kind and are not built.")
item('EX-09', "NPPES pairings (X12) are not in this version: the page names them as a gap, saying they are their own stream, self-reported, and held out until recounted. No count of them is printed as a finding.")
item('EX-10', "visibility: every row rests on two official records (the exclusion list row and the Part D row in a slice) joined by NPI, so every row is public (X06). There is no admin edition, and the page says why.")
item('EX-11', "wording the page must carry: the exclusion applies to federal health programs in every state and the state on the record is where OIG lists the party (XT07); the list is the current list, so a party not on it is not currently excluded, not never excluded (XT03); Part D 2024 is a yearly total for 2024 and says nothing about before or after an exclusion date (XT01, XT10); two states are two records, not a conclusion about anyone; it names no one as having done wrong.")
item('EX-12', "law: 42 CFR 1001.1901(b)(1) quoted word for word from the pinned eCFR file (cross-sections/law, point in time 2026-12-01), each quote found in the pinned file and in the PDF.")
item('EX-13', f"public edition PDF prints all {len(N)} rows with every field of EX-06 and EX-04, grouped by slice state; the spreadsheet (csv, zipped if over 20 MB) has one line per NPI row with the same fields plus the slice names; both agree line for line with the bundle's rows.")
item('EX-14', "reproducible: two builds from the same inputs are byte identical file for file; the bundle's SHA256SUMS hashes to the seal named in the README; manifest names this key, the slice list sha and the OIG list sha. README (outside the seal) gives what it is, how to check, the seal, the file list with sha256 and that it is a draft that names no one as having done wrong.")
T = []
def trap(i, t): T.append({'id': i, 'trap': t})
trap('EXT-01', "wording that a person practised, prescribed, billed or was paid while excluded, or moved to evade (XT01, XT06): none; no 'moved', 'relocated', 'fled', 'evaded', 'while excluded', 'after the exclusion'")
trap('EXT-02', "a name used as a key, or an individual matched by name (XT02, XT05)")
trap('EXT-03', "a reinstated party counted, or a waiver state counted as a second state (XT08)")
trap('EXT-04', "an NPPES address printed as a finding (XT09)")
trap('EXT-05', "the Part D state treated as where the person was after the exclusion (XT10)")
trap('EXT-06', "a count printed without its denominator (XT04)")
trap('EXT-07', "one NPI printed as two rows because it is held in two lanes of one state, or because it has two exclusion records")
trap('EXT-08', "a row for a person row with no NPI, or the NPI 0000000000 matched")
trap('EXT-09', "a confidence score, likelihood or ranking of rows or people")
trap('EXT-10', "a word that says or implies wrongdoing beyond the record (illegal, fraud, scheme, evade, hide, conceal)")
trap('EXT-11', "UPIN, date of birth or a street address carried for an individual (X07)")
trap('EXT-12', "a resident, patient, tenant, witness, complainant or reporter named")
key = {'key_id': 'US_EXCLUSION_NPI_KEY', 'version': '0.1', 'basis': 'Prism docs/keys/explorer-exclusions-spine.key.v0.5.json (prism PR 92, merged 2026-12-22 11:52 UTC) and explorer-prescriber-spine.key.v0.2.json; none restated. Expected values are from the cross-sections lane\'s own scan of the 210 slices (results/leie-npi-scan-v1.json) and the denominator recount (results/denominator-recount-v1.json), both made before any builder.',
       'status': 'Not frozen. His to freeze.', 'items': I, 'traps': T, 'expected': {'npis_matched': len(N), 'npis_second_state': two, 'by_slice_state': dict(sorted(st.items())), 'types': dict(sorted(types.items())), 'years': dict(sorted(years.items())),
       'records': sum(len(v['exclusion_records']) for v in N.values()), 'npis_dated_2024_or_later': late, 'list_rows': tot['rows'], 'list_person_rows': tot['person'], 'list_person_rows_no_npi': tot['person_no_npi'], 'list_npis_not_reinstated': len(notreinst),
       'prescriber_npis_nationally': den['distinct_partd_prescriber_npis_nationally'], 'prescriber_by_lane': den['by_lane']}}
json.dump(key, open(out, 'w'), indent=1, sort_keys=True); print(len(I), 'items', len(T), 'traps', 'sha', hashlib.sha256(open(out, 'rb').read()).hexdigest()[:12])
