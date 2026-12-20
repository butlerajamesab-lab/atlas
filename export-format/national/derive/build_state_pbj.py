# Builds the WA staffing lane from CMS PBJ Daily Nurse Staffing CY2026Q2 + CMS provider file (Nov 2026).
# Usage: python3 -I build_wa_pbj.py PBJ_CSV PROVIDER_CSV OUTDIR   (deterministic; no clock, no network)
import csv, sys, os, json, hashlib, datetime, collections
ST = os.environ['BUNDLE_STATE']; PFX = ST.lower()   # export thread: the Atlas WA script with only the state literal and file prefix made inputs
pbj, prov, out = sys.argv[1:4]
sha = lambda p: hashlib.sha256(open(p,'rb').read()).hexdigest()
f = lambda r,k: float(r[k] or 0)
RN = ['Hrs_RNDON','Hrs_RNadmin','Hrs_RN']; OTH = ['Hrs_LPNadmin','Hrs_LPN','Hrs_CNA','Hrs_NAtrn','Hrs_MedAide']
H = collections.OrderedDict(); short = []
for r in csv.DictReader(open(pbj, encoding='latin-1')):
    if r['STATE'] != ST: continue
    k = r['PROVNUM']; h = H.setdefault(k, dict(ccn=k, name=r['PROVNAME'], city=r['CITY'], days=0, cen=0.0, rn=0.0, tot=0.0, ctr=0.0,
        wkd_cen=0.0, wkd_tot=0.0, wkd_rn=0.0, wke_cen=0.0, wke_tot=0.0, wke_rn=0.0, rn_under_8_days=0, rn_zero_days=0))
    c = f(r,'MDScensus'); rn = sum(f(r,x) for x in RN); tot = rn + sum(f(r,x) for x in OTH)
    h['days'] += 1; h['cen'] += c; h['rn'] += rn; h['tot'] += tot; h['ctr'] += sum(f(r,x+'_ctr') for x in RN+OTH)
    d = r['WorkDate']; wd = datetime.date(int(d[:4]),int(d[4:6]),int(d[6:])).weekday()
    p = 'wke' if wd >= 5 else 'wkd'; h[p+'_cen'] += c; h[p+'_tot'] += tot; h[p+'_rn'] += rn
    if c > 0 and rn < 8:
        h['rn_under_8_days'] += 1; h['rn_zero_days'] += (rn == 0)
        short.append(dict(ccn=k, name=r['PROVNAME'], work_date=d, weekday=['Mon','Tue','Wed','Thu','Fri','Sat','Sun'][wd],
                          mds_census=r['MDScensus'], rn_hours_all=round(rn,2), hrs_rndon=r['Hrs_RNDON'], hrs_rnadmin=r['Hrs_RNadmin'], hrs_rn=r['Hrs_RN']))
P = {r['CMS Certification Number (CCN)']: r for r in csv.DictReader(open(prov, encoding='utf-8-sig')) if r['State'] == ST}
rows = []
for k, h in H.items():
    p = P.get(k, {})
    q = lambda a,b: round(a/b, 3) if b else ''
    rows.append(dict(ccn=k, name=h['name'], city=h['city'], pbj_days=h['days'], avg_census=q(h['cen'],h['days']),
        total_nurse_hprd=q(h['tot'],h['cen']), rn_hprd=q(h['rn'],h['cen']),
        weekday_total_hprd=q(h['wkd_tot'],h['wkd_cen']), weekend_total_hprd=q(h['wke_tot'],h['wke_cen']),
        weekday_rn_hprd=q(h['wkd_rn'],h['wkd_cen']), weekend_rn_hprd=q(h['wke_rn'],h['wke_cen']),
        contract_share_of_nurse_hours=q(h['ctr'],h['tot']), days_rn_under_8h=h['rn_under_8_days'], days_rn_zero=h['rn_zero_days'],
        cms_reported_total_hprd=p.get('Reported Total Nurse Staffing Hours per Resident per Day',''),
        cms_reported_weekend_total_hprd=p.get('Total number of nurse staff hours per resident per day on the weekend',''),
        cms_case_mix_total_hprd=p.get('Case-Mix Total Nurse Staffing Hours per Resident per Day',''),
        cms_case_mix_weekend_total_hprd=p.get('Case-Mix Weekend Total Nurse Staffing Hours per Resident per Day','')))
os.makedirs(out, exist_ok=True)
HEADERS = {'-pbj-2026Q2-homes.csv': 'ccn,name,city,pbj_days,avg_census,total_nurse_hprd,rn_hprd,weekday_total_hprd,weekend_total_hprd,weekday_rn_hprd,weekend_rn_hprd,contract_share_of_nurse_hours,days_rn_under_8h,days_rn_zero,cms_reported_total_hprd,cms_reported_weekend_total_hprd,cms_case_mix_total_hprd,cms_case_mix_weekend_total_hprd\r\n', '-pbj-2026Q2-rn-under-8h-days.csv': 'ccn,name,work_date,weekday,mds_census,rn_hours_all,hrs_rndon,hrs_rnadmin,hrs_rn\r\n', '-chains-cms-2026-11.csv': 'chain_id,chain_name,states,national_homes,national_homes_with_g_plus,national_g_plus_citations,national_ij_citations,national_fines_count,national_fines_dollars,national_payment_denials,wa_homes,wa_homes_with_g_plus,wa_g_plus_citations,wa_ij_citations,wa_fines_count,wa_fines_dollars,wa_payment_denials\r\n', '-home-owner-orgs-cms-2026-11.csv': 'ccn,home,home_ownership_type,chain_id,org_associate_id,org_name,role,association_date,percent,declared_flags\r\n', '-nonprofit-homes-control-orgs-2026-11.csv': 'ccn,home,home_ownership_type,chain_id,org_associate_id,org_name,role,association_date,percent,declared_flags,org_declares_non_profit\r\n'}
def w(name, data):
    # export thread: a state with no rows gets the header line only (the same header the WA run writes), so two empty files never share a hash
    if not data: open(os.path.join(out, name), 'w', newline='').write(HEADERS[name[len(PFX):]]); return
    with open(os.path.join(out,name),'w',newline='') as fh:
        wr = csv.DictWriter(fh, fieldnames=list(data[0].keys())); wr.writeheader(); wr.writerows(data)
w(PFX + '-pbj-2026Q2-homes.csv', rows); w(PFX + '-pbj-2026Q2-rn-under-8h-days.csv', sorted(short, key=lambda x:(x['ccn'],x['work_date'])))
missing = sorted(set(P) - set(H))
json.dump(dict(inputs=dict(pbj=dict(file=os.path.basename(pbj), sha256=sha(pbj)), provider=dict(file=os.path.basename(prov), sha256=sha(prov))),
    wa_homes_in_provider_file=len(P), wa_homes_in_pbj=len(H), provider_homes_without_pbj_rows=[dict(ccn=c, name=P[c]['Provider Name']) for c in missing],
    pbj_homes_not_in_provider_file=sorted(set(H)-set(P))), open(os.path.join(out,'manifest-inputs.json'),'w'), indent=1)
