"""R052, R053, R054, R057 (CFPB part). Up: csv module row by row. Down: DuckDB. Args: work dir, output dir."""
import csv, sys, collections, duckdb
W, O = sys.argv[1:3]; q = duckdb.connect(); q.sql("set preserve_insertion_order=false")
# FJC codebook district codes, by state
D = dict(x.split(':') for x in '00:ME 01:MA 02:NH 03:RI 04:PR 05:CT 06:NY 07:NY 08:NY 09:NY 10:VT 11:DE 12:NJ 13:PA 14:PA 15:PA 16:MD 17:NC 18:NC 19:NC 20:SC 22:VA 23:VA 24:WV 25:WV 26:AL 27:AL 28:AL 29:FL 3A:FL 3C:FL 3E:GA 3G:GA 3J:GA 3L:LA 3N:LA 36:LA 37:MS 38:MS 39:TX 40:TX 41:TX 42:TX 43:KY 44:KY 45:MI 46:MI 47:OH 48:OH 49:TN 50:TN 51:TN 52:IL 53:IL 54:IL 55:IN 56:IN 57:WI 58:WI 60:AR 61:AR 62:IA 63:IA 64:MN 65:MO 66:MO 67:NE 68:ND 69:SD 7-:AK 70:AZ 71:CA 72:CA 73:CA 74:CA 75:HI 76:ID 77:MT 78:NV 79:OR 80:WA 81:WA 82:CO 83:KS 84:NM 85:OK 86:OK 87:OK 88:UT 89:WY 90:DC 91:VI 93:GU 94:MP'.split())
def cmp(n, a, b): print(n, 'up', sum(a.values()), 'down', sum(b.values()), 'AGREE' if a == b else 'DIFFER', {k: (a[k], b.get(k)) for k in a if a[k] != b.get(k)})
T = f"""read_csv('{W}/fjc/443.tsv',delim='\t',header=true,all_varchar=true,quote='"',escape='"',encoding='latin-1')"""
q.execute("create table d(c varchar, s varchar)"); q.executemany("insert into d values (?,?)", list(D.items()))
R = list(csv.DictReader(open(f'{W}/fjc/443.tsv', encoding='latin-1', newline=''), delimiter='\t'))
for n, f, w in (('R052', lambda r: 1, '1=1'), ('R053', lambda r: r['JURIS'] == '1', "JURIS='1'")):
    up = collections.Counter(D[r['DISTRICT']] for r in R if f(r)); dn = dict(q.sql(f"select s,count(*) from {T} join d on c=DISTRICT where {w} group by 1").fetchall()); cmp(n, up, dn); print(dict(up))
q.sql(f"""copy (select 'R052' measure, right(FILEDATE,4) "year", s state, 'federal docket number' number_type, DOCKET "number", PLT plaintiff_as_printed, DEF defendant_as_printed, DISTRICT district_code, OFFICE office, FILEDATE filed, case when TERMDATE='01/01/1900' then 'pending (file prints 01/01/1900)' else TERMDATE end ended, JURIS jurisdiction_code, TITL title, SECTION section, DISP disposition_code, JUDGMENT judgment_code, NOS nature_of_suit, 'cv88on.txt (Federal Judicial Center, 2026-11-24)' source_file from {T} join d on c=DISTRICT order by 3,2,5) to '{O}/courts/R052-R053-federal-accommodation-cases.csv.gz' (header)""")
# R054
up = collections.Counter(r['State / Province'] for r in csv.DictReader(open(f'{W}/x/sam.csv', newline='')) if r['Excluding Agency'] == 'HUD' and r['Classification'] != 'Individual' and r['Country'] == 'USA')
S = f"read_csv('{W}/x/sam.csv',header=true,all_varchar=true,quote='\"',escape='\"')"; w = "\"Excluding Agency\"='HUD' and Classification<>'Individual' and Country='USA'"
cmp('R054', up, dict(q.sql(f"select \"State / Province\",count(*) from {S} where {w} group by 1").fetchall()))
q.sql(f"copy (select 'R054' measure, * from {S} where {w} order by \"State / Province\") to '{O}/housing-other/R054-firms-HUD-has-barred.csv' (header)")
# R057
up = collections.Counter(); yr = collections.Counter()
with open(f'{W}/cf/complaints.csv', encoding='utf-8', newline='') as fh:
    r = csv.reader(fh); h = next(r); a, b, c = h.index('Product'), h.index('State'), h.index('Date received')
    for x in r:
        if x[a] == 'Mortgage': up[x[b]] += 1; yr[x[c][:4]] += 1
C = f"read_csv('{W}/cf/complaints.csv',header=true,all_varchar=true,quote='\"',escape='\"',parallel=false)"
q.sql(f"copy (select 'R057' measure, left(\"Date received\",4) \"year\", State state, 'CFPB complaint number' number_type, \"Complaint ID\" \"number\", Company company, \"ZIP code\" zip, \"Sub-product\" sub_product, Issue issue, \"Sub-issue\" sub_issue, \"Date received\" received, \"Company response to consumer\" company_response, \"Timely response?\" timely, 'complaints.csv (CFPB, 2027-01-02)' source_file from {C} where Product='Mortgage') to '{O}/housing-other/R057-mortgage-complaints.csv.gz' (header)")
dn = dict(q.sql(f"select coalesce(state,''),count(*) from read_csv('{O}/housing-other/R057-mortgage-complaints.csv.gz',all_varchar=true) group by 1").fetchall()); cmp('R057', up, dn); print('WA', up['WA'], sorted(yr.items()))
