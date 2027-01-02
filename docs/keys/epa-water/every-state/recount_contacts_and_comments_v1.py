#!/usr/bin/env python3
"""Second count for key v0.9, by another road: it reads which systems and permits each packet names from the built packets, loads EPA's rows into SQLite and counts there.

Run: python3 -I recount_contacts_and_comments_v1.py <dir with EPA's CSV files> <this folder> <folder of built packets> <Washington's own packet folder> <first count.json>
"""
import csv, json, os, sqlite3, sys

csv.field_size_limit(1 << 30)
nat, kd, built, wa, first = sys.argv[1:6]
db = sqlite3.connect('')
db.executescript('create table e(pl,kind,id); create table s(id,mail,phone,fax,street); create table f(id,street); create table c(id,v,t); create table h(id,a,b); create table g(id,v)')
for pl in sorted(json.load(open(first))):
    for r in json.load(open(os.path.join(wa if pl == 'WA_own_packet' else os.path.join(built, pl), 'data', 'records.json'), encoding='utf-8')):
        k = {'epa_sdwis_public_water_system': ('named', 'PWSID'), 'epa_sdwis_complete_sanitary_surveys': ('surveyed', 'PWSID'), 'epa_icis_npdes_individual_permit': ('permit', 'EXTERNAL_PERMIT_NMBR')}.get(r['stream'])
        if k:
            db.execute('insert into e values(?,?,?)', (pl, k[0], r['fields'][k[1]]))


def rows(f, *groups):
    with open(os.path.join(nat, f), newline='', encoding='utf-8', errors='replace') as fh:
        rd = csv.reader(fh); head = next(rd); ix = [[head.index(c) for c in g] for g in groups]
        for r in rd:
            yield [''.join(r[i] for i in g) for g in ix]


db.executemany('insert into s values(?,trim(?),trim(?),trim(?),trim(?))', rows('SDWA_PUB_WATER_SYSTEMS.csv', ['PWSID'], ['EMAIL_ADDR'], ['PHONE_NUMBER', 'ALT_PHONE_NUMBER'], ['FAX_NUMBER'], ['ADDRESS_LINE1', 'ADDRESS_LINE2']))
db.executemany('insert into f values(?,trim(?))', rows('ICIS_FACILITIES.csv', ['NPDES_ID'], ['LOCATION_ADDRESS', 'SUPPLEMENTAL_ADDRESS_TEXT']))
db.executemany('insert into c values(?,?,?)', ((a, b, t) for a, b, k, t in rows('SDWA_SITE_VISITS.csv', ['PWSID'], ['VISIT_ID'], ['VISIT_REASON_CODE'], ['VISIT_COMMENTS']) if k == 'SNSV' and not t.isspace() and t))
cut = lambda f: [l.rstrip('\n').split('\t') for l in open(os.path.join(kd, f), encoding='utf-8')][1:]
db.executemany('insert into h values(?,?,?)', cut('US_EPA_WATER_annex_home_permits_v0.9.tsv'))
db.executemany('insert into g values(?,?)', [x[:2] for x in cut('US_EPA_WATER_annex_comment_names_left_out_v0.9.tsv')])
db.executescript('create index i1 on s(id); create index i2 on f(id); create index i3 on c(id); create index i4 on h(id)')
q = lambda sql, pl: db.execute(sql, (pl,)).fetchone()
bad = []
for pl, want in json.load(open(first)).items():
    a = q("select count(*),sum(mail<>''),sum(phone<>''),sum(fax<>''),sum(street<>'') from e join s using(id) where pl=? and kind='named'", pl)
    b = q("select count(*),sum(street<>'' and h.id is null),sum(street<>'' and h.id is not null),count(h.id),sum(h.a='1'),sum(h.b='1') from e join f using(id) left join h using(id) where pl=? and kind='permit'", pl)
    c = q("select count(*),count(distinct c.id) from e join c using(id) where pl=? and kind='surveyed'", pl)
    d = q("select count(distinct g.id||g.v),count(*) from e join g using(id) where pl=? and kind='surveyed'", pl)
    got = [x or 0 for x in (*a, *b[:3], *c, *d, *b[3:])]
    k1 = ['systems', 'with_an_email', 'with_a_phone', 'with_a_fax', 'with_a_street_or_box_address', 'facilities', 'facilities_with_a_street_address_printed', 'facilities_where_it_is_left_out', 'comments', 'systems_with_a_comment', 'comments_with_a_name_left_out', 'names_left_out_of_comments']
    k2 = ['permits', 'holder_name_left_out', 'facility_name_left_out']
    if [want['contacts_and_comments'][x] for x in k1] + [want['names_left_out'][x] for x in k2] != got:
        bad.append((pl, got))
print('places', len(json.load(open(first))), 'differences', bad[:3] or 'none')
raise SystemExit(bool(bad))
