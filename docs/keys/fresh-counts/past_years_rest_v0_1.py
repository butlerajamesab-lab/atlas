"""R033 by year, scores by inspection year for the multifamily file, and the courts' printed hearing figures. Up Python, down SQL."""
import sys,csv,duckdb,collections
H,S,O=sys.argv[1:4]; d=duckdb.connect(); out=[]
K=['PRVDR_NUM','STATE_CD','ACRDTN_TYPE_CD','PGM_TRMNTN_CD','PRVDR_CTGRY_SBTYP_CD']; nm=[]
for y in range(2019,2027):
    P=f'{H}/pos{y}.pq'
    R=d.execute(f"select PRVDR_NUM,FAC_NAME,CITY_NAME,STATE_CD,coalesce(ACRDTN_TYPE_CD,'') from read_parquet('{P}') where PGM_TRMNTN_CD in ('0','00') and PRVDR_CTGRY_SBTYP_CD in ('04','24','25')").fetchall()
    up=[r for r in R if r[4].strip() not in('','0')]
    dn=d.execute(f"select count(*) from read_parquet('{P}') where trim(PGM_TRMNTN_CD) in ('0','00') and trim(PRVDR_CTGRY_SBTYP_CD) in ('04','24','25') and trim(ACRDTN_TYPE_CD)<>'0' and trim(ACRDTN_TYPE_CD)<>''").fetchall()[0][0]
    out.append(['R033',y,len(up),len(R),'agree' if dn==len(up) else 'DIFFER']); print(*out[-1])
    nm+=[['R033',y,*r] for r in up]
w=csv.writer(open(O+'/R033-by-year.csv','w',newline='')); w.writerow(['question','provider_file_year_end','hospitals_with_a_private_accreditor','active_psychiatric_hospitals','check']); w.writerows(out)
w=csv.writer(open(O+'/R033-names-by-year.csv','w',newline='')); w.writerow(['question','provider_file_year_end','medicare_number','name','city','state','accreditation_code']); w.writerows(nm)
C=[('2011 report, Exhibits 2 and 3',{2007:(60,68),2008:(61,69),2009:(68,63),2010:(74,62),2011:(75,59)}),
('2016 report, Exhibits 2 and 3',{2012:(74,61),2013:(71,63),2014:(70,64),2015:(68,64),2016:(66,64)}),
('2020 report, Exhibits 2 and 3',{2016:(68,64),2017:(68,66),2018:(70,64),2019:(65,66),2020:(47,74)}),
('2021 report, Exhibits 2 and 3',{2017:(68,66),2018:(70,64),2019:(65,66),2020:(47,78),2021:(53,69)})]
w=csv.writer(open(O+'/R067-hearings-by-year.csv','w',newline='')); w.writerow(['question','year_hearing_was_due','percent_within_75_days_as_printed','median_days_as_printed','printed_in'])
for n,t in C:
    for y,(a,b) in t.items(): w.writerow(['R067',y,a,b,n])
