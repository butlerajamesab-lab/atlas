"""R058 by fiscal year. Args: hud dir (con.csv, props.csv), work dir, output dir, year. One cut-down copy is read two ways: csv rows up, SQL down."""
import csv,io,sys,zipfile,subprocess,collections,json,os,duckdb
H,W,O,y=sys.argv[1:5]; csv.field_size_limit(10**8)
U=f'https://files.usaspending.gov/award_data_archive/FY{y}_086_Assistance_Full_20261206.zip'; z=f'{W}/{y}.zip'; c=f'{W}/{y}.csv'
K=['award_id_fain','primary_place_of_performance_code','primary_place_of_performance_state_name','primary_place_of_performance_city_name','recipient_name','recipient_state_code','federal_action_obligation']
if not os.path.exists(c):
    subprocess.run(['curl','-s','--retry','3','-o',z,U],check=True)
    with open(c+'.t','w',newline='') as f:
        w=csv.writer(f); w.writerow(K)
        for n in zipfile.ZipFile(z).namelist():
            if n.endswith('.csv'):
                r=csv.reader(io.TextIOWrapper(zipfile.ZipFile(z).open(n),'utf-8','replace',newline='')); h=next(r); ix=[h.index(k) for k in K]
                for x in r: w.writerow([x[i] for i in ix])
    os.rename(c+'.t',c); os.remove(z)
FI={'01AL02AK04AZ05AR06CA08CO09CT10DE11DC12FL13GA15HI16ID17IL18IN19IA20KS21KY22LA23ME24MD25MA26MI27MN28MS29MO30MT31NE32NV33NH34NJ35NM36NY37NC38ND39OH40OK41OR42PA44RI45SC46SD47TN48TX49UT50VT51VA53WA54WV55WI56WY60AS66GU69MP72PR78VI'[i:i+2]:'01AL02AK04AZ05AR06CA08CO09CT10DE11DC12FL13GA15HI16ID17IL18IN19IA20KS21KY22LA23ME24MD25MA26MI27MN28MS29MO30MT31NE32NV33NH34NJ35NM36NY37NC38ND39OH40OK41OR42PA44RI45SC46SD47TN48TX49UT50VT51VA53WA54WV55WI56WY60AS66GU69MP72PR78VI'[i+2:i+4] for i in range(0,224,4)}
NM=dict(zip('ALABAMA,ALASKA,ARIZONA,ARKANSAS,CALIFORNIA,COLORADO,CONNECTICUT,DELAWARE,DISTRICT OF COLUMBIA,FLORIDA,GEORGIA,HAWAII,IDAHO,ILLINOIS,INDIANA,IOWA,KANSAS,KENTUCKY,LOUISIANA,MAINE,MARYLAND,MASSACHUSETTS,MICHIGAN,MINNESOTA,MISSISSIPPI,MISSOURI,MONTANA,NEBRASKA,NEVADA,NEW HAMPSHIRE,NEW JERSEY,NEW MEXICO,NEW YORK,NORTH CAROLINA,NORTH DAKOTA,OHIO,OKLAHOMA,OREGON,PENNSYLVANIA,RHODE ISLAND,SOUTH CAROLINA,SOUTH DAKOTA,TENNESSEE,TEXAS,UTAH,VERMONT,VIRGINIA,WASHINGTON,WEST VIRGINIA,WISCONSIN,WYOMING,AMERICAN SAMOA,GUAM,NORTHERN MARIANA ISLANDS,PUERTO RICO,VIRGIN ISLANDS'.split(','),FI.values()))
def place(r):
    c=r['primary_place_of_performance_code'][:2].upper()
    return c if c.isalpha() and len(c)==2 else FI.get(c) or NM.get(r['primary_place_of_performance_state_name'].strip().upper(),'')
R=lambda p:csv.DictReader(open(p,encoding='utf-8',errors='replace',newline=''))
con={r['contract_number'].strip():r['property_id'] for r in R(H+'/con.csv')}; pr={r['property_id']:r['state_code'] for r in R(H+'/props.csv')}
aw=collections.defaultdict(set); own=collections.defaultdict(set); rows=0
for r in R(c):
    rows+=1; p=pr.get(con.get(r['award_id_fain'][:11]))
    if p: aw[r['award_id_fain'],p].add(place(r)); own[r['award_id_fain'],p].add(r['recipient_state_code'])
up={k for k,v in aw.items() if v-{k[1],''}}; none={k for k,v in aw.items() if v=={''}}
q=duckdb.connect(); q.execute("set memory_limit='1500MB'"); C=lambda p:f"read_csv('{p}',header=true,all_varchar=true,quote='\"',escape='\"')"
q.execute("create table fm(d varchar,st varchar,nm varchar)"); q.executemany("insert into fm values(?,?,?)",[(a,b,{v:k for k,v in NM.items()}[b]) for a,b in FI.items()])
q.execute(f"create table a as select f.award_id_fain n,p.state_code ps,case when regexp_matches(f.primary_place_of_performance_code,'^[A-Za-z]{{2}}') then upper(left(f.primary_place_of_performance_code,2)) else coalesce((select st from fm where d=left(f.primary_place_of_performance_code,2)),(select st from fm where nm=upper(trim(f.primary_place_of_performance_state_name)))) end pop,p.property_name_text nm,p.city_name_text city,p.property_id pid,f.* from {C(c)} f join {C(H+'/con.csv')} k on trim(k.contract_number)=left(f.award_id_fain,11) join {C(H+'/props.csv')} p using(property_id)")
dn={tuple(x) for x in q.execute("select distinct n,ps from a where pop is not null and pop<>ps").fetchall()}; tot=q.execute("select count(*) from (select distinct n,ps from a)").fetchall()[0][0]
blank=len(none); rec=sum(1 for k in up if (aw[k]-{k[1],''})<=own[k])
wa=sum(k[1]=='WA' for k in up); wt=sum(k[1]=='WA' for k in aw)
q.execute(f"copy (select 'R058' question,{y} fiscal_year,ps state,n award_number,any_value(nm) property,any_value(city) city,any_value(pid) hud_property_id,any_value(recipient_name) recipient,string_agg(distinct coalesce(primary_place_of_performance_state_name,'(blank)')||' ('||coalesce(primary_place_of_performance_city_name,'')||')','; ') place_printed from a where pop is not null and pop<>ps group by ps,n order by 3,4) to '{W}/names_{y}.csv' (header)")
o=[y,len(up),len(aw),blank,rec,wa,wt,'agree' if up==dn and tot==len(aw) else 'DIFFER',rows]; json.dump(o,open(f'{W}/r_{y}.json','w')); print(o,flush=True)
