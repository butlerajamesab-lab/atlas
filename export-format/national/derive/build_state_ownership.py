# WA ownership/chain lane from CMS Nov 2026 files Atlas already holds.
# Usage: python3 -I build_wa_ownership.py PROV DEF PEN ENR OWN OUTDIR  (deterministic; no clock/network)
# Joins only on CMS's own IDs: CCN, ENROLLMENT ID, ASSOCIATE ID - OWNER, Chain ID. No name matching.
import csv, sys, os, json, hashlib, collections
ST = os.environ['BUNDLE_STATE']; PFX = ST.lower()   # export thread: the Atlas WA script with only the state literal and file prefix made inputs
prov, dfc, pen, enr, own, out = sys.argv[1:7]
sha = lambda p: hashlib.sha256(open(p,'rb').read()).hexdigest()
rd = lambda p: csv.DictReader(open(p, encoding='utf-8-sig'))
P = {r['CMS Certification Number (CCN)']: r for r in rd(prov)}
G = collections.Counter(); IJ = collections.Counter(); GH = set()
for r in rd(dfc):
    s = r['Scope Severity Code']
    if s in 'GHIJKL' and s:
        G[r['CMS Certification Number (CCN)']] += 1
        if s in 'JKL': IJ[r['CMS Certification Number (CCN)']] += 1
F = collections.Counter(); FN = collections.Counter(); DEN = collections.Counter()
for r in rd(pen):
    c = r['CMS Certification Number (CCN)']
    if r['Penalty Type'] == 'Fine': F[c] += float(r['Fine Amount'] or 0); FN[c] += 1
    else: DEN[c] += 1
chains = collections.defaultdict(list)
for c, r in P.items():
    if r['Chain ID']: chains[r['Chain ID']].append(c)
def agg(cs):
    return dict(homes=len(cs), homes_with_g_plus=sum(1 for c in cs if G[c]), g_plus_citations=sum(G[c] for c in cs),
                ij_citations=sum(IJ[c] for c in cs), fines_count=sum(FN[c] for c in cs), fines_dollars=round(sum(F[c] for c in cs),2),
                payment_denials=sum(DEN[c] for c in cs))
A = []
for cid, cs in chains.items():
    wa = [c for c in cs if P[c]['State'] == ST]
    if not wa: continue
    n = agg(cs); w = agg(wa)
    A.append(dict(chain_id=cid, chain_name=P[cs[0]]['Chain Name'], states=len({P[c]['State'] for c in cs}),
        **{'national_'+k: v for k, v in n.items()}, **{'wa_'+k: v for k, v in w.items()}))
A.sort(key=lambda x: (-x['wa_homes'], x['chain_id']))
E2C = {r['ENROLLMENT ID']: r['CCN'] for r in rd(enr)}
B = []; mgmt_nonprofit = []
ROLES = {'34','35','86','43'}
for r in rd(own):
    c = E2C.get(r['ENROLLMENT ID'])
    if not c or c not in P or P[c]['State'] != ST or r['TYPE - OWNER'] != 'O' or r['ROLE CODE - OWNER'] not in ROLES: continue
    flags = [k.replace(' - OWNER','').lower().replace(' ','_') for k in ('MANAGEMENT SERVICES COMPANY - OWNER','PRIVATE EQUITY COMPANY - OWNER','REIT - OWNER',
             'HOLDING COMPANY - OWNER','INVESTMENT FIRM - OWNER','CHAIN HOME OFFICE - OWNER','FOR PROFIT - OWNER','NON PROFIT - OWNER') if r.get(k) == 'Y']
    row = dict(ccn=c, home=P[c]['Provider Name'], home_ownership_type=P[c]['Ownership Type'], chain_id=P[c]['Chain ID'],
        org_associate_id=r['ASSOCIATE ID - OWNER'], org_name=r['ORGANIZATION NAME - OWNER'], role=r['ROLE TEXT - OWNER'],
        association_date=r['ASSOCIATION DATE - OWNER'], percent=r['PERCENTAGE OWNERSHIP'], declared_flags=';'.join(flags))
    B.append(row)
    if P[c]['Ownership Type'].lower().startswith('non profit') and r['ROLE CODE - OWNER'] == '43':
        mgmt_nonprofit.append(dict(row, org_declares_non_profit='Y' if 'non_profit' in flags else 'not declared'))
B.sort(key=lambda x: (x['ccn'], x['role'], x['org_associate_id'])); mgmt_nonprofit.sort(key=lambda x: (x['ccn'], x['org_associate_id']))
os.makedirs(out, exist_ok=True)
HEADERS = {'-pbj-2026Q2-homes.csv': 'ccn,name,city,pbj_days,avg_census,total_nurse_hprd,rn_hprd,weekday_total_hprd,weekend_total_hprd,weekday_rn_hprd,weekend_rn_hprd,contract_share_of_nurse_hours,days_rn_under_8h,days_rn_zero,cms_reported_total_hprd,cms_reported_weekend_total_hprd,cms_case_mix_total_hprd,cms_case_mix_weekend_total_hprd\r\n', '-pbj-2026Q2-rn-under-8h-days.csv': 'ccn,name,work_date,weekday,mds_census,rn_hours_all,hrs_rndon,hrs_rnadmin,hrs_rn\r\n', '-chains-cms-2026-11.csv': 'chain_id,chain_name,states,national_homes,national_homes_with_g_plus,national_g_plus_citations,national_ij_citations,national_fines_count,national_fines_dollars,national_payment_denials,wa_homes,wa_homes_with_g_plus,wa_g_plus_citations,wa_ij_citations,wa_fines_count,wa_fines_dollars,wa_payment_denials\r\n', '-home-owner-orgs-cms-2026-11.csv': 'ccn,home,home_ownership_type,chain_id,org_associate_id,org_name,role,association_date,percent,declared_flags\r\n', '-nonprofit-homes-control-orgs-2026-11.csv': 'ccn,home,home_ownership_type,chain_id,org_associate_id,org_name,role,association_date,percent,declared_flags,org_declares_non_profit\r\n'}
def w(name, data):
    # export thread: a state with no rows gets the header line only (the same header the WA run writes), so two empty files never share a hash
    if not data: open(os.path.join(out, name), 'w', newline='').write(HEADERS[name[len(PFX):]]); return
    with open(os.path.join(out, name), 'w', newline='') as fh:
        wr = csv.DictWriter(fh, fieldnames=list(data[0].keys())); wr.writeheader(); wr.writerows(data)
w(PFX + '-chains-cms-2026-11.csv', A); w(PFX + '-home-owner-orgs-cms-2026-11.csv', B); w(PFX + '-nonprofit-homes-control-orgs-2026-11.csv', mgmt_nonprofit)
wa = [c for c in P if P[c]['State'] == ST]
json.dump(dict(inputs={k: dict(file=os.path.basename(p), sha256=sha(p)) for k, p in dict(provider=prov, health=dfc, penalties=pen, enrollments=enr, owners=own).items()},
    wa_homes=len(wa), wa_homes_in_a_cms_chain=sum(1 for c in wa if P[c]['Chain ID']), wa_chains=len(A),
    wa_homes_changed_ownership_last_12_months=sum(1 for c in wa if P[c]['Provider Changed Ownership in Last 12 Months'] == 'Y'),
    wa_homes_with_owner_org_rows=len({r['ccn'] for r in B}), wa_homes_with_org_in_operational_managerial_control=len({r['ccn'] for r in B if r['role'].startswith('OPERATIONAL')}),
    wa_nonprofit_homes_with_control_org=len({r['ccn'] for r in mgmt_nonprofit}),
    wa_nonprofit_homes_with_control_org_not_declared_non_profit=len({r['ccn'] for r in mgmt_nonprofit if r['org_declares_non_profit'] != 'Y'}),
    excluded=['star ratings and chain average ratings (scores)', 'individual persons (organizations only in this lane)']),
    open(os.path.join(out, 'manifest-inputs.json'), 'w'), indent=1)
