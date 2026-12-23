import openpyxl,csv,collections,sys   # argument: HUD's MF-Properties-with-Assistance-Sec8-Contracts1.xlsx
ws=openpyxl.load_workbook(sys.argv[1],read_only=True).worksheets[0]
it=ws.iter_rows(values_only=True); h=[str(x).strip().lower() for x in next(it)]
i={a:h.index(b) for a,b in(('id','property_id'),('name','property_name_text'),('state','state_code'))}
C=collections.Counter()
with open('raw/hud_mf.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['id','state'])
    for r in it: w.writerow([r[i['id']],r[i['state']]]); C[r[i['state']]]+=1
print({s:C[s] for s in('OH','MI','IN','KY','PA','MO','CA','NY')},sum(C.values()))
