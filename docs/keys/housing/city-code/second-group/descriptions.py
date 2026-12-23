"""What each city of the second group says about its own file: name, description and column names, from the city's own server. Writes raw/city_file_descriptions8.json."""
import json, re, subprocess
S = {'Complaint_Violation_Notices': 'https://services3.arcgis.com/dty2kHktVXHrqO8i/arcgis/rest/services/Complaint_Violation_Notices/FeatureServer',
     'blight_tickets': 'https://services2.arcgis.com/qvkbeam7Wirps6zC/arcgis/rest/services/blight_tickets/FeatureServer',
     'PM_SiteVisit_Violations': 'https://services1.arcgis.com/79kfd2K6fskCAkyg/arcgis/rest/services/PM_SiteVisit_Violations/FeatureServer',
     'OpenData_NonSpatial/1': 'https://gis.indy.gov/server/rest/services/OpenData/OpenData_NonSpatial/MapServer',
     'BuildingZoning/23': 'https://maps2.columbus.gov/arcgis/rest/services/Schemas/BuildingZoning/MapServer'}
def get(u):
    r = subprocess.run(['curl', '-sS', '--fail', '-L', '-m', '60', u], capture_output=True, text=True)
    try: return json.loads(r.stdout)
    except ValueError: return {}
out = {}
for ds, u in S.items():
    lay = get(f"{u}/{ds.split('/')[1] if '/' in ds else 0}?f=json")
    assert lay.get('fields'), ds
    info = get(u + '/info/itemInfo?f=json')
    desc = lay.get('description') or info.get('description') or info.get('snippet') or ''
    out[ds] = {'name': lay['name'], 'description': desc, 'columns': {f['name']: f.get('alias') or '' for f in lay['fields']}, 'page': u}
p = get('https://data.wprdc.org/api/3/action/package_show?id=pittsburgh-pli-violations-report')['result']
out['70c06278-92c5-4040-ab28-17671866f81c'] = {'name': p['title'], 'description': p['notes'], 'columns': {}, 'page': 'https://data.wprdc.org/dataset/pittsburgh-pli-violations-report'}
out['GetAllInspectionsReporting'] = {'name': 'Housing Conservation inspections, past 90 days', 'description': '', 'columns': {}, 'page': 'https://www.stlcitypermits.com/API/HCES/GetAllInspectionsReporting'}
json.dump(out, open('raw/city_file_descriptions8.json', 'w', encoding='utf-8'), indent=1, sort_keys=True, ensure_ascii=False)
for k, v in out.items(): print(k, '|', v['name'], '|', re.sub(r'\s+', ' ', re.sub('<[^>]+>', ' ', v['description']))[:2600])
