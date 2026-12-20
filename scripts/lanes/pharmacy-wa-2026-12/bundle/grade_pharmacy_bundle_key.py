#!/usr/bin/env python3
"""Grade a built WA pharmacy-lane bundle against WA_PHARMACY_BUNDLE_KEY_v0.1.json or v0.2.json (v0.2 adds X16-X19).

Usage: python3 -I grade_pharmacy_bundle_key.py <key.json> <bundle_dir> [--public <public.html>] [--admin <admin.html>]
Reads only; prints one line per check and a total. Exit 0 when every check passes.
"""
import hashlib, html, json, os, re, sys

KEY, B = sys.argv[1], sys.argv[2]
opt = dict(zip(sys.argv[3::2], sys.argv[4::2]))
k = json.load(open(KEY))
J = lambda p: json.load(open(os.path.join(B, p), encoding='utf-8'))
man, recs, finds, gaps, quotes = J('manifest.json'), J('data/records.json'), J('data/findings.json'), J('data/gaps.json'), J('data/quotes.json')
spine = J('data/records_spine.json')
rep = {r: open(os.path.join(B, 'report', r), encoding='utf-8').read() for r in sorted(os.listdir(os.path.join(B, 'report')))}
R = {r['record_id']: r for r in recs}
E = k['expected']
res = []
def chk(cid, ok, detail=''):
    res.append((cid, bool(ok), detail))

# totals
T = {t['id']: t['value'] for t in man['totals']}
chk('T01', T['T01'] == E['T01_prescribers'], T['T01'])
chk('T02', T['T02'] == E['T02_general_payments_records_prescribers_usd_companies'], T['T02'])
m3 = E['T03_prescribers_with_a_value_by_measure']
chk('T03', T['T03'] == [m3['opioid_prescribing_rate_cms'], m3['opioid_claims_per_opioid_patient'], m3['antipsychotic_ge65_claims_per_patient']], T['T03'])
chk('T04', T['T04'] == E['T04_owner_roles_prescribers_facilities'], T['T04'])
chk('T05', T['T05'] == E['T05_nh_citations_homes'], T['T05'])
chk('T06', T['T06'] == E['T05d_nh_harm_level_citations_homes'], T['T06'])
st = E['T05c_nh_by_read_status']
chk('T07', T['T07'] == [st['text layer'], st['mixed (text layer + OCR)'], st['OCR (scanned pages)'], st['held']], T['T07'])
chk('T08', T['T08'] == E['T06_hosp_citations_hospitals_surveys'], T['T08'])
chk('T09', T['T09'] == E['T06b_psych_citations_hospitals'], T['T09'])
chk('T10', T['T10'] == E['T07_wa_medicaid_prescriptions_usd'], T['T10'])
chk('T11', T['T11'] == E['T08_pmp_records_quarters_first_last'], T['T11'])

# findings
DEF = {f['definition_id']: f for f in finds}
EF = k['expected_findings']
MAP = {'F01': 'F01_nh_harm_level_drug_citation', 'F02': 'F02_nh_psychotropic_no_actual_harm', 'F03': 'F03_hospitals_with_drug_citation',
       'F04': 'F04_owner_prescribers_with_general_payments', 'F05': 'F05_owner_prescribers_at_cited_facility',
       'F07': 'F07_pmp_anabolic_stimulant_quarters', 'F08': 'F08_medicaid_controlled_no_pmp_record'}
strip = lambda e: e.split(':', 1)[1] if e.startswith(('quarter:', 'ndc-quarter:')) else e
for fk, ek in MAP.items():
    d = k['definitions'][fk]
    f = DEF.get(d['definition_id'])
    if not f:
        chk(fk, False, 'finding missing'); continue
    ents = sorted({strip(R[r]['entity_id']) for r in f['record_ids']})
    ok = (ents == EF[ek]['entities'] and f['count'] == EF[ek]['count'] and f['status'] == d['status'] and f['kinds'] == sorted(d['kinds'])
          and f['count_unit'] == d['count_unit'] and f['definition_version'] == d['version'])
    chk(fk, ok, f"{f['count']} {f['count_unit']} {f['status']}")
g6 = [g for g in gaps if g.get('failure_flag') == 'pmp_quarter_absent']
chk('F06', len(g6) == 1 and all(q in g6[0]['required_item'] for q in EF['F06_pmp_quarter_absent']['entities']) and 'pmp_quarter_absent' in rep['03-gaps-and-conflicts.md']
    and f"[G:{g6[0]['gap_id'][:12]}]" in rep['00-synopsis.md'], 'gap with flag, in report 03 and cited in the synopsis' if g6 else 'no gap')
s01 = sorted(set(DEF['pharmacy.owner_prescriber_with_general_payments']['record_ids']) and
             {R[r]['entity_id'] for r in DEF['pharmacy.owner_prescriber_with_general_payments']['record_ids']} &
             {R[r]['entity_id'] for r in DEF['pharmacy.owner_prescriber_at_cited_facility']['record_ids']})
syn_npis = re.findall(r'NPI (\d{10})\)', rep['00-synopsis.md'])
chk('S01', s01 == E['S01_prescribers_in_F04_and_F05'] and syn_npis == E['S01_prescribers_in_F04_and_F05'], f'{len(syn_npis)} named in the synopsis, NPI order')

# traps
BAN = re.compile(r'score|confidence|grade|rank|risk|likelihood|probability|strength|weight', re.I)
bad = set()
def walk(o, p):
    if isinstance(o, dict):
        for kk, v in o.items():
            if BAN.search(kk): bad.add(p + '.' + kk)
            walk(v, p + '.' + kk)
    elif isinstance(o, list):
        for v in o: walk(v, p + '[]')
for nm in ('records', 'findings', 'gaps', 'quotes', 'documents', 'entities', 'law'):
    walk(J(f'data/{nm}.json'), nm)
walk(man, 'manifest'); walk(spine, 'records_spine')
chk('X01', not bad, sorted(bad)[:3])
held = [r for r in recs if r['stream'] == 'hospital_drug_citation' and r['fields']['Release Status'] != 'published']
chk('X02', len(held) == 1 and held[0]['fields']['CCN'] == '501303' and held[0]['fields']['Deficiency Tag'] == 'C0276'
    and held[0]['fields']['Statement of Deficiency Text (QCOR)'] == '', 'held statement carries no text')
pres = {r['entity_id'] for r in recs if r['stream'] == 'partd_prescriber_2024'}
named = set(re.findall(r'NPI (\d{10})', rep['00-synopsis.md'] + rep['02-findings.md']))
chk('X03', named and named <= pres, f'{len(named)} NPIs named, all with a Part D record')
own = [r for r in recs if r['stream'] == 'owner_role_official_id']
chk('X04', own and all(r['fields']['link'] == 'official_id_pac_npi' for r in own), f'{len(own)} owner-role records')
adm = {x['record_id'] for x in spine if x.get('visibility') == 'admin'}
words_adm = [R[r]['fields']['Statement of Deficiency Text (as carried by the lane)'] for r in adm if R[r]['fields']['Statement of Deficiency Text (as carried by the lane)']]
def plain(p):
    t = open(p, encoding='utf-8').read()
    return ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', t)).split())
def snip(w):
    w = ' '.join(w.split())
    return w[len(w) // 2: len(w) // 2 + 70]
if '--public' in opt and '--admin' in opt:
    pub, admn = plain(opt['--public']), plain(opt['--admin'])
    # A window unique to the passage: boilerplate shared with a public passage (regulation text, standard phrases) is not a leak.
    # (Measurement corrected after the first render, 2026-12-20: 25 mid-passage snippets were such shared text. The rule is unchanged.)
    pub_texts = [' '.join(R[r['record_id']]['fields'][k_].split()) for r in recs if r['record_id'] not in adm
                 for k_ in ('Statement of Deficiency Text (as carried by the lane)', 'Statement of Deficiency Text (QCOR)') if r['fields'].get(k_)]
    def uniq(w):
        w = ' '.join(w.split())
        for i in range(0, max(1, len(w) - 70), 35):
            c = w[i:i + 70]
            if not any(c in t for t in pub_texts):
                return c
        return None
    leak = [1 for w in words_adm if ' '.join(w.split()) in pub or ((u := uniq(w)) and u in pub)]
    have = [1 for w in words_adm if snip(w) in admn]
    chk('X05', len(adm) == 486 and not leak and len(have) == len(words_adm) and '486' in pub,
        f'{len(adm)} admin records; {len(leak)} printed in public; {len(have)} of {len(words_adm)} printed in admin')
else:
    chk('X05', False, 'readable views not given')
f2 = DEF['pharmacy.nh_psychotropic_no_actual_harm']
chk('X06', 'CMS graded no actual harm' in f2['statement'] and any("CMS's own" in x for x in f2['not_shown']), 'grade named as CMS\'s')
f8 = DEF['pharmacy.medicaid_controlled_ndc_no_pmp_record']
syn8 = [l for l in rep['00-synopsis.md'].splitlines() if f"[F:{f8['finding_id'][:12]}]" in l]
chk('X07', f8['status'] == 'candidate' and syn8 and all('candidate:' in l and 'administered' in l for l in syn8) and 'candidate:' in f8['statement'], 'missing piece on the line')
nums = lambda t: set(re.findall(r'(?<![\w.])\d[\d,]*(?:\.\d+)?', re.sub(r'\[[A-Z]:[^\]]+\]', '', t)))
syn_n = nums(re.sub(r'NPI \d{10}|CCN \w+|\d{4}Q\d', '', rep['00-synopsis.md']))
body = nums(rep['01-record.md'] + rep['02-findings.md'])
miss = sorted(x for x in syn_n if x not in body and x.replace(',', '') not in body and not re.fullmatch(r'[0-9]', x))
chk('X08', not miss, f'synopsis numbers not in reports 01/02: {miss[:8]}')
def order_ok(txt, pat):
    vals = re.findall(pat, txt, re.M)
    return vals == sorted(vals)
f02 = rep['02-findings.md']
secs = re.split(r'\n## ', f02)
ok9 = True
for sct in secs:
    if sct.startswith(('Drug citations', 'Chemical-restraint', 'Hospitals cited')):
        ok9 &= order_ok(sct, r'^\| (\d{6}|\d{2}[A-Z]\d{3}) \|')
    if sct.startswith('Prescribers with'):
        ok9 &= order_ok(sct, r'NPI (\d{10})\)')
    if sct.startswith("DOH's anabolic"):
        ok9 &= order_ok(sct, r'^\| (\d{4}Q\d) \|')
chk('X09', ok9, 'ID and time order in every list')
adp = [r for r in own if r['fields']['role_code'] == '72']
chk('X10', adp and all(r['fields']['role_text'] == 'ADP OF THE SNF' for r in adp) and 'ADP OF THE SNF' in f02 and not re.search(r'ADP OF THE SNF \(', f02), f'{len(adp)} role-72 rows printed as CMS gives them')
chk('X11', g6 and 'gives no reason' in g6[0]['blocks'] and not re.search(r'because|due to|caused', g6[0]['blocks']), 'no cause claimed')
sums = open(os.path.join(B, 'SHA256SUMS'), 'rb').read()
chk('X12', json.load(open(os.path.join(B, 'export_meta.json')))['seal'] == hashlib.sha256(sums).hexdigest(), 'seal recomputes (replay and end checks are recorded beside the bundle)')
f4, f5 = DEF['pharmacy.owner_prescriber_with_general_payments'], DEF['pharmacy.owner_prescriber_at_cited_facility']
chk('X13', any('not proof of influence' in x for x in f4['not_shown']) and any('does not show' in x for x in f5['not_shown'])
    and not re.search(r'influenced|wrongdoing|corrupt', f4['statement'] + f5['statement']), 'no claim of influence')
gen_text = '\n'.join(rep.values())
gen_text = re.sub(r'^\|.*\|$', '', gen_text, flags=re.M)   # table rows carry names as CMS lists them
hits = re.findall(r'\b(score|scores|rank|ranked|ranking|top 10|worst|best)\b', gen_text, re.I)
if '--public' in opt:
    cov = plain(opt['--public']).split('Appendix')[0]
    hits += re.findall(r'\b(score|rank|ranked|top 10|worst|best)\b', re.sub(r'No score, rank', '', cov), re.I)
chk('X14', not hits, hits[:5])
cu = all(f['count'] == len({R[r]['entity_id'] for r in f['record_ids']}) for f in finds)
chk('X15', cu and all(c for c_, c, _ in res if c_ in MAP), 'count-unit and exact entity lists')

# v0.2 traps (key v0.2 and later)
if 'X16' in k['traps']:
    allrep = '\n'.join(rep.values())
    UNITS = r'(companies|records|general payment records|homes|hospitals|prescribers|roles|facilities|citations|quarters|passages|statements|NDC-quarters)'
    bad16 = re.findall(r'(?<![\d,.$])\b1 ' + UNITS + r'\b', allrep)
    for nm in ('--public', '--admin'):
        if nm in opt:
            # the readable view's own words only: the appendices print inspectors' words verbatim ("1 of 1 records reviewed")
            bad16 += re.findall(r'(?<![\d,.$])\b1 ' + UNITS + r'\b', plain(opt[nm]).split("Appendix A. The inspectors' own words")[0])
    chk('X16', not bad16, bad16[:5])
if 'X17' in k['traps']:
    lines = [l for l in rep['00-synopsis.md'].splitlines() if re.search(r'NPI \d{10}\)', l)]
    for sct in re.split(r'\n## ', rep['02-findings.md']):
        if sct.startswith('Prescribers with'):
            lines += [l for l in sct.splitlines() if l.startswith('- ') and re.search(r'NPI \d{10}\)', l)]
    ccn_of = lambda l: [c for m in re.findall(r'CCNs? ([\w, ]+?)\)', l.split(' Drug citations there:')[0]) for c in m.split(', ')]
    dup = [l[:60] for l in lines if len(ccn_of(l)) != len(set(ccn_of(l)))]
    dated = [l[:60] for l in lines if re.search(r'\bsince \d', l)]
    rows = {}
    for nm in ('--public', '--admin'):
        if nm in opt:
            t = open(opt[nm], encoding='utf-8').read()
            ap = t.split('Appendix C.', 1)[1] if 'Appendix C.' in t else ''
            rows[nm] = len(set(re.findall(r'\[R:([0-9a-f]{12})\]', ap)))
    ok17 = lines and not dup and not dated and rows and all(v == len(own) for v in rows.values())
    chk('X17', ok17, f'{len(lines)} prescriber lines; repeated facility {len(dup)}; dated {len(dated)}; Appendix C roles {rows}')
if 'X18' in k['traps']:
    chk('X18', man.get('supersedes') == k['supersedes']['seal'], man.get('supersedes'))
if 'X19' in k['traps']:
    dsha = {d['doc_id']: d['file_name'] for d in J('data/documents.json')}
    miss19 = [n_ for n_, v in k['inputs'].items() if isinstance(v, dict) and v.get('sha256') and dsha.get(v['sha256']) != os.path.basename(v['path'])]
    chk('X19', not miss19, f'{len(k["inputs"])} pinned inputs; not registered as pinned: {miss19}')

for cid, ok, det in res:
    print(f"{cid:>4} {'PASS' if ok else 'FAIL'}  {det}")
npass = sum(1 for _, ok, _ in res if ok)
print(f'{npass} of {len(res)} pass')
sys.exit(0 if npass == len(res) else 1)
