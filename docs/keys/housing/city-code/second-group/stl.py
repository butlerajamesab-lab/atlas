"""St. Louis: the city's live inspection feed, which answers for the past 90 days. Owner, inspector, notes and letter text are dropped before anything is saved."""
import json,subprocess,csv,sys
sys.path.insert(0,'/tmp/cv8/py'); from pyproj import Transformer
b=subprocess.run(['curl','-s','-m','100','https://www.stlcitypermits.com/API/HCES/GetAllInspectionsReporting'],capture_output=True,text=True).stdout
d=json.loads(b); d=d if isinstance(d,list) else next(v for v in d.values() if isinstance(v,list))
T=Transformer.from_crs('EPSG:102696' if False else 'ESRI:102696','EPSG:4326',always_xy=True)
F=['InspectionID','InspectionType','ProjectAddress','ProjectZipCode','ProjectParcelID','CreatedDate','CurrentResult','CurrentResultDate','violations_listed','LON','LAT']
with open('raw/stl.csv','w',newline='') as o:
    w=csv.DictWriter(o,F,extrasaction='ignore'); w.writeheader()
    for r in d:
        r['violations_listed']=len(r['Violations'] or []); x,y=float(r['ProjectX'] or 0),float(r['ProjectY'] or 0)
        r['LON'],r['LAT']=T.transform(x,y) if x>1000 and y>1000 else ('','')
        w.writerow(r)
print('stl',len(d),'distinct',len({r['InspectionID'] for r in d}))
