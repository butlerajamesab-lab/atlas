"""R025 by year, reading Open Payments from stdin. Args: role json, out json, mode (up or down)."""
import csv,sys,json,collections
ro=json.load(open(sys.argv[1])); m=sys.argv[3]
if m=='up':
    n,a=collections.Counter(),collections.Counter(); sys.stdin.reconfigure(encoding='utf-8',errors='replace',newline='')
    r=csv.reader(sys.stdin); h=next(r); i,j=h.index('Covered_Recipient_NPI'),h.index('Total_Amount_of_Payment_USDollars')
    for x in r:
        if x[i] in ro: n[x[i]]+=1; a[x[i]]+=round(float(x[j])*100)
    out={k:[n[k],a[k]] for k in n}
else:
    import duckdb
    q=duckdb.connect(); q.execute("set memory_limit='3GB'"); q.execute("create table r(n varchar)"); q.executemany("insert into r values(?)",[(k,) for k in ro])
    out={k:[c,int(s)] for k,c,s in q.execute("select Covered_Recipient_NPI,count(*),sum(round(Total_Amount_of_Payment_USDollars::decimal(18,2)*100)) from read_csv('/dev/stdin',header=true,all_varchar=true,quote='\"',escape='\"') semi join r on r.n=Covered_Recipient_NPI group by 1").fetchall()}
json.dump(out,open(sys.argv[2],'w')); print(sys.argv[1:],len(out),sum(v[0] for v in out.values()),sum(v[1] for v in out.values())/100,flush=True)
