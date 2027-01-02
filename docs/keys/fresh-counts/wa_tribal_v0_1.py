"""Args: dir with the PDFs as text (st.txt, r1..r6.txt), ihs.json, bia.json, hgi.csv, pos.csv, pos8.csv (the same file as UTF-8); output dir. Two readings of each."""
import sys, re, json, csv, collections, os, duckdb
D, O = sys.argv[1:3]; os.makedirs(O, exist_ok=True); csv.field_size_limit(10**9); T = lambda n: open(f'{D}/{n}', encoding='utf-8', errors='replace').read()
def questions(t):
    out = {}; parts = re.split(r'(?m)^\s*Question (\d+):', t)
    for q, body in zip(parts[1::2], parts[2::2]):
        m = re.search(r'Count of Fully[^\n]*', body[:1600])
        if m:  # a cell printed '11 of' carries its second number on the next line
            nxt = re.findall(r'\d+', body[m.end():].lstrip('\n').split('\n')[0]); line = re.sub(r'(\d+) of(?!\s*\d)', lambda k: k[0] + ' ' + (nxt.pop(0) if nxt else '?'), re.sub(r'of {1,12}(\d+) of', r'of ~ \1 of', m[0])); m = [line]
        if m and int(q) not in out: out[int(q)] = ([(int(a), int(b)) for a, b in re.findall(r'(\d+) of (\d+)', m[0])], ' '.join(body.split('Case Type')[0].split()), m[0])
    return out
S = questions(T('st.txt')); WORD = {x: i for i, x in enumerate('zero one two three four five six seven eight nine ten'.split())}
R = []
for i in range(1, 7):  # second reading: each region's own report says how many cases each question applied to
    t = T(f'r{i}.txt'); k = re.split(r'(?m)^\s*Question (\d+):', t); g = {}
    for q, body in zip(k[1::2], k[2::2]):
        m = re.search(r'appli(?:ed|es) to (?:only |all )?(\w+)', ' '.join(body.split())[:900]); v = m and (int(m[1]) if m[1].isdigit() else WORD.get(m[1])); g.setdefault(int(q), v) if v is not None else None
    R.append(g)
w = csv.writer(open(O + '/icw-review-questions.csv', 'w', newline='')); w.writerow(['question', 'words_as_printed', 'statewide_fully_achieved', 'statewide_cases', 'regions_add_to', 'regions_cases_add_to', 'adds_up', 'cases_it_applied_to_in_each_regions_own_report'])
for q, (c, words, _) in sorted(S.items()):
    if not c: continue
    a, b = sum(x for x, _ in c[1:]), sum(y for _, y in c[1:]); own = [r.get(q) for r in R]
    w.writerow([q, words, *c[0], a, b, 'yes' if (a, b) == c[0] else 'no', ' + '.join('not said' if x is None else str(x) for x in own)])
    if (a, b) != c[0] or any(x is not None and x != y for x, y in zip(own, [v for _, v in c[1:]])): print('Q', q, c[0], 'regions', (a, b), 'cells', [v for _, v in c[1:]], 'own reports', own)
I = [f['attributes'] for f in json.load(open(D + '/ihs.json'))['features']]
U = {'I': 'IHS', 'T': 'Tribal', 'U': 'Urban', 'N': 'Non-IHS'}; G = {'IHS': 'IHS', 'Title 5 Tribal 638': 'Tribal', 'Title 1 Tribal': 'Tribal', 'Self-Governance': 'Tribal', 'Urban': 'Urban', 'Non-IHS': 'Non-IHS'}
def who(r):
    x = (U.get(r['ITU_CODE']), (r['OPERATED_BY'] or '').strip(), G.get(r['LOCATION_TYPE'])); return x[0] if x[0] and x[0] == x[1] == x[2] else 'fields disagree'
wa = [r for r in I if (r['STATE'] or '').strip() == 'WA']
up = dict(rows=len(I), disagree=sum(who(r) == 'fields disagree' for r in I), wa=len(wa), wa_ids=len({r['ASUFAC'] for r in wa}), wa_who=dict(sorted(collections.Counter(map(who, wa)).items())), wa_hosp=sum(r['FHC_Facility_Type'] == 'Hospital' for r in wa))
A = [f['attributes'] for f in json.load(open(D + '/bia.json'))['features']]; waA = [r for r in A if (r['ICWA_State'] or '').strip().upper() in ('WA', 'WASHINGTON')]
up.update(agents=len(A), agents_wa=len(waA))
H = list(csv.DictReader(open(D + '/hgi.csv', encoding='utf-8-sig'))); P = [r for r in csv.DictReader(open(D + '/pos.csv', encoding='latin-1')) if r['GNRL_CNTL_TYPE_CD'] == '10' and r['PGM_TRMNTN_CD'] == '00']
h = {r['Facility ID'] for r in H if r['Hospital Ownership'] == 'Tribal'}; p = {r['PRVDR_NUM'] for r in P}
up.update(hgi=len(h), pos=len(p), either=len(h | p), wa_hosp_tribal=sum(r['State'] == 'WA' and r['Hospital Ownership'] == 'Tribal' for r in H) + sum(r['STATE_CD'] == 'WA' for r in P), wa_fed=sum(r['State'] == 'WA' and r['Hospital Ownership'] == 'Government - Federal' for r in H))
d = duckdb.connect(); q = lambda s: d.sql(s).fetchall()[0][0]
for n in ('ihs', 'bia'): d.sql(f"create table {n} as select unnest(f.attributes) from (select unnest(features) f from read_json('{D}/{n}.json', maximum_object_size=200000000, sample_size=-1))")
d.sql("create view w as select *, case when ITU_CODE='I' and trim(OPERATED_BY)='IHS' and LOCATION_TYPE='IHS' then 'IHS' when ITU_CODE='T' and trim(OPERATED_BY)='Tribal' and LOCATION_TYPE in ('Title 5 Tribal 638','Title 1 Tribal','Self-Governance') then 'Tribal' when ITU_CODE='U' and trim(OPERATED_BY)='Urban' and LOCATION_TYPE='Urban' then 'Urban' when ITU_CODE='N' and trim(OPERATED_BY)='Non-IHS' and LOCATION_TYPE='Non-IHS' then 'Non-IHS' else 'fields disagree' end who from ihs")
d.sql(f"create view hg as select * from read_csv('{D}/hgi.csv', all_varchar=true)"); d.sql(f"create view ps as select * from read_csv('{D}/pos8.csv', all_varchar=true) where GNRL_CNTL_TYPE_CD='10' and PGM_TRMNTN_CD='00'")
dn = dict(rows=q('select count(*) from ihs'), disagree=q("select count(*) from w where who='fields disagree'"), wa=q("select count(*) from ihs where trim(STATE)='WA'"), wa_ids=q("select count(distinct ASUFAC) from ihs where trim(STATE)='WA'"), wa_who=dict(d.sql("select who,count(*) from w where trim(STATE)='WA' group by 1 order by 1").fetchall()), wa_hosp=q("select count(*) from ihs where trim(STATE)='WA' and FHC_Facility_Type='Hospital'"),
  agents=q('select count(*) from bia'), agents_wa=q("select count(*) from bia where upper(trim(ICWA_State)) in ('WA','WASHINGTON')"), hgi=q("select count(distinct \"Facility ID\") from hg where \"Hospital Ownership\"='Tribal'"), pos=q('select count(distinct PRVDR_NUM) from ps'),
  either=q("select count(*) from (select \"Facility ID\" from hg where \"Hospital Ownership\"='Tribal' union select PRVDR_NUM from ps)"), wa_hosp_tribal=q("select count(*) from hg where State='WA' and \"Hospital Ownership\"='Tribal'") + q("select count(*) from ps where STATE_CD='WA'"), wa_fed=q("select count(*) from hg where State='WA' and \"Hospital Ownership\"='Government - Federal'"))
print(up); print('AGREE' if up == dn else ('DIFFER', dn))
cl = lambda v: re.sub(r'\s+', ' ', str(v)).strip() if v is not None else ''
def put(n, rows, cols, extra=None):
    w = csv.writer(open(f'{O}/{n}', 'w', newline='')); w.writerow(cols + (['run_by_three_fields'] if extra else [])); [w.writerow([cl(r[c]) for c in cols] + ([extra(r)] if extra else [])) for r in rows]
F = 'FACILITY_NAME FACILITY_ALIAS PHYSICAL_STREET CITY STATE ZIP FHC_Facility_Type TRIBAL_ENTITY ITU_CODE OPERATED_BY LOCATION_TYPE ASUFAC'.split()
put('ihs-sites-washington.csv', wa, F, who); put('ihs-sites-fields-disagree.csv', [r for r in I if who(r) == 'fields disagree'], F, who)
put('bia-agents-washington.csv', waA, 'Name Primary_Region ICWA_Designated_Agent ICWA_Contact_Title ICWA_Street_1 ICWA_Street_2 ICWA_City ICWA_State ICWA_Zip_Code'.split())
put('medicare-tribal-hospitals.csv', [r for r in H if r['Facility ID'] in h | p], ['Facility Name', 'Address', 'City/Town', 'State', 'ZIP Code', 'Hospital Ownership', 'Facility ID'])
import html  # the last list printed as text, 90 FR 30950, July 11, 2025: the mailing address column of each entry under Northwest Region
t = html.unescape(re.sub(r'<[^>]+>', '', T('fr25.htm'))); t = t[t.rindex('7. Northwest Region'):]; t = t[:t.index('8. Pacific Region')].split('Email address')[1]; E = []
for l in t.split('\n'):
    if l[:1].strip() and re.search(r'\(\d{3}\) \d{3}-\d{4}', l): E.append('')
    if E: E[-1] += ' ' + l[64:90].strip()
print('2025 list entries', len(E), 'Washington address', sum(bool(re.search(r'\bWA\b', e)) for e in E), 'no state found', sum(not re.search(r'\b(WA|OR|ID|MT|AK|UT)\b', e) for e in E))
