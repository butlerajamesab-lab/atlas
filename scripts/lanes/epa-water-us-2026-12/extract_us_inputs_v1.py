#!/usr/bin/env python3
"""Cut every place's rows from EPA's national CSV files, for the every-state EPA water packets.

Run:  python3 -I extract_us_inputs_v1.py <dir with EPA's CSV files> <national_csv_sha256.txt> <out_dir> [workers]

Writes <out_dir>/<PLACE>/*.csv and EXTRACT_MANIFEST.json for 57 places, the few rows only the national roll-up uses
under <out_dir>/US/ (see US_RULES), EPA's two code lists whole under <out_dir>/shared/, and <out_dir>/us_inputs_sha256.txt.
Rows are chosen; nothing is changed inside a field. What decides a row is written in RULES and copied into each manifest.
The cut is wider than what a packet states: it keeps every EPA-run system that EPA lists in the place, or whose tribe code's
description holds the place's name, or whose ID number begins with the region and EPA's number for the place. The builder decides
from those rows which tie holds, with its own code. A water system contact's e-mail, phone, fax and street address are not cut, and
neither are an inspector's free-text comments or the security evaluation code of a site visit.
Shares no code with the answer key's two counts. Never reads the clock.
"""
import collections, csv, hashlib, json, multiprocessing, os, shutil, sys

csv.field_size_limit(1 << 30)
SRC, SHA_LIST, OUT = sys.argv[1:4]
WORKERS = int(sys.argv[4]) if len(sys.argv) > 4 else 4
PLACES = {'AL': 'Alabama', 'AK': 'Alaska', 'AZ': 'Arizona', 'AR': 'Arkansas', 'CA': 'California', 'CO': 'Colorado', 'CT': 'Connecticut', 'DE': 'Delaware', 'DC': 'District of Columbia', 'FL': 'Florida', 'GA': 'Georgia',
          'HI': 'Hawaii', 'ID': 'Idaho', 'IL': 'Illinois', 'IN': 'Indiana', 'IA': 'Iowa', 'KS': 'Kansas', 'KY': 'Kentucky', 'LA': 'Louisiana', 'ME': 'Maine', 'MD': 'Maryland', 'MA': 'Massachusetts', 'MI': 'Michigan', 'MN': 'Minnesota',
          'MS': 'Mississippi', 'MO': 'Missouri', 'MT': 'Montana', 'NE': 'Nebraska', 'NV': 'Nevada', 'NH': 'New Hampshire', 'NJ': 'New Jersey', 'NM': 'New Mexico', 'NY': 'New York', 'NC': 'North Carolina', 'ND': 'North Dakota',
          'OH': 'Ohio', 'OK': 'Oklahoma', 'OR': 'Oregon', 'PA': 'Pennsylvania', 'RI': 'Rhode Island', 'SC': 'South Carolina', 'SD': 'South Dakota', 'TN': 'Tennessee', 'TX': 'Texas', 'UT': 'Utah', 'VT': 'Vermont', 'VA': 'Virginia',
          'WA': 'Washington', 'WV': 'West Virginia', 'WI': 'Wisconsin', 'WY': 'Wyoming', 'AS': 'American Samoa', 'GU': 'Guam', 'MP': 'Northern Mariana Islands', 'PR': 'Puerto Rico', 'VI': 'Virgin Islands', 'NN': 'Navajo Nation'}
NOT_CUT = {'EMAIL_ADDR', 'PHONE_NUMBER', 'PHONE_EXT_NUMBER', 'FAX_NUMBER', 'ALT_PHONE_NUMBER', 'ADDRESS_LINE1', 'ADDRESS_LINE2', 'CITY_NAME', 'ZIP_CODE', 'COUNTRY_CODE'}
VISIT_NOT_CUT = {'VISIT_COMMENTS', 'SECURITY_EVAL_CODE'}
RULES = {
    'ICIS_PERMITS.csv': 'PERMIT_TYPE_CODE NPD, VERSION_NMBR 0, and a permit number beginning with the place code',
    'ICIS_FACILITIES.csv': 'NPDES_ID is one of those permit numbers; the street address columns are not cut',
    'SDWA_PUB_WATER_SYSTEMS.csv': 'PRIMACY_AGENCY_CODE is the place code, or it is an EPA region and the system is listed in, or can be tied to, the place; contact and mailing address columns are not cut',
    'SDWA_GEOGRAPHIC_AREAS.csv': 'rows of the EPA-run systems kept',
    'SDWA_VIOLATIONS_ENFORCEMENT.csv': 'IS_HEALTH_BASED_IND Y with a VIOLATION_ID, at a system kept',
    'SDWA_PN_VIOLATION_ASSOC.csv': 'RELATED_VIOLATION_ID is a kept violation whose status is Unaddressed or Addressed',
    'SDWA_SYSTEM_SEARCH.csv': 'three columns; every system in the national file that has the same REGISTRY_ID as a kept system with an Unaddressed health-based violation',
    'CASE_FACILITIES.csv': 'REGISTRY_ID is one of those',
    'CASE_ENFORCEMENTS.csv': 'ACTIVITY_ID is one of those cases',
    'CASE_ENFORCEMENT_TYPE.csv': 'ACTIVITY_ID is one of those cases',
    'CASE_MILESTONES.csv': 'ACTIVITY_ID is one of those cases and SUB_ACTIVITY_TYPE_DESC is Final Order Issued',
    'NPDES_INSPECTIONS.csv': 'NPDES_ID is one of the kept permits whose status is EFF, ADC or EXP',
    'NPDES_FORMAL_ENFORCEMENT_ACTIONS.csv': 'NPDES_ID is one of the kept permits whose status is EFF, ADC or EXP',
    'SDWA_SITE_VISITS.csv': "VISIT_REASON_CODE SNSV (Sanitary Survey, Complete), at a system kept; the inspectors' free-text comments and the security evaluation code are not cut"}
US_RULES = {
    'ICIS_PERMITS.csv': 'PERMIT_TYPE_CODE NPD, VERSION_NMBR 0, and a permit number that begins with none of the 57 place codes',
    'ICIS_FACILITIES.csv': 'NPDES_ID is one of those permit numbers; the street address columns are not cut',
    'SDWA_PUB_WATER_SYSTEMS.csv': 'an EPA region is the primacy agency, and the system was cut for no place or for more than one; contact and mailing address columns are not cut',
    'SDWA_GEOGRAPHIC_AREAS.csv': 'rows of those systems',
    'SDWA_VIOLATIONS_ENFORCEMENT.csv': 'IS_HEALTH_BASED_IND Y with a VIOLATION_ID, at a system cut for more than one place',
    'NPDES_INSPECTIONS.csv': "NPDES_ID is one of Washington's permits whose status is EXP: Washington's own packet carries visits for its permits in force only",
    'NPDES_FORMAL_ENFORCEMENT_ACTIONS.csv': "NPDES_ID is one of Washington's permits whose status is EXP: Washington's own packet carries formal actions for its permits in force only"}
VIOL = 'SDWA_VIOLATIONS_ENFORCEMENT.csv'


def read(name):
    with open(os.path.join(SRC, name), newline='', encoding='utf-8', errors='replace') as fh:
        rd = csv.reader(fh)
        head = next(rd)
        yield head
        yield from rd


class Out:
    """One cut file per place, every field quoted as EPA quotes it."""
    def __init__(self, name, head, keep_cols=None):
        self.name, self.ix = name, [i for i, c in enumerate(head) if keep_cols is None or c in keep_cols]
        self.rows, self.read = collections.defaultdict(list), 0
        self.head = [head[i] for i in self.ix]

    def add(self, place, row):
        self.rows[place].append([row[i] for i in self.ix])

    def write(self, kept):
        for p in [*PLACES] + ['US'] * (self.name in US_RULES):
            with open(os.path.join(OUT, p, self.name[:-4] + f'_{p}.csv'), 'w', newline='', encoding='utf-8') as fh:
                w = csv.writer(fh, quoting=csv.QUOTE_ALL, lineterminator='\n')
                w.writerow(self.head); w.writerows(self.rows[p])
            kept[p][self.name] = {'rows_read': self.read, 'rows_kept': len(self.rows[p])}


def part(job):
    """The health-based rows of the kept systems in one byte range, as EPA's own bytes. A record starts on a line that begins with the submission quarter."""
    path, a, b, mark, where = job
    out, n = collections.defaultdict(list), 0
    with open(path, 'rb') as fh:
        head = next(csv.reader([fh.readline().decode()]))
        i_sys, i_v, i_h = (head.index(c) for c in ('PWSID', 'VIOLATION_ID', 'IS_HEALTH_BASED_IND'))
        if a:
            fh.seek(a - 1); fh.readline()
            while True:
                at = fh.tell(); line = fh.readline()
                if not line or line.startswith(mark):
                    fh.seek(at); break
        rec = b''

        def done(rec):
            if b'"Y"' in rec:
                r = next(csv.reader([rec.decode('utf-8', 'replace')]))
                if r[i_h] == 'Y' and r[i_v] and r[i_sys] in where:
                    for p in where[r[i_sys]]:
                        out[p].append(rec)
        while True:
            at = fh.tell(); line = fh.readline()
            fresh = line.startswith(mark)
            if rec and (fresh or not line):
                n += 1; done(rec); rec = b''
            if not line or (at >= b and fresh):
                break
            rec += line
    return n, dict(out)


def main():
    sha = {l.split()[1]: l.split()[0] for l in open(SHA_LIST)}
    for p in [*PLACES, 'US', 'shared']:
        os.makedirs(os.path.join(OUT, p), exist_ok=True)
    kept = {p: {} for p in [*PLACES, 'US']}

    # permits and their facility rows
    it = read('ICIS_PERMITS.csv'); h = next(it); o = Out('ICIS_PERMITS.csv', h); c = {x: i for i, x in enumerate(h)}
    owner, standing, wa_expired = {}, {}, set()
    for r in it:
        o.read += 1
        if r[c['PERMIT_TYPE_CODE']] == 'NPD' and r[c['VERSION_NMBR']] == '0':
            p = r[c['EXTERNAL_PERMIT_NMBR']][:2]
            owner[r[c['EXTERNAL_PERMIT_NMBR']]] = p = p if p in PLACES else 'US'
            o.add(p, r)
            if p != 'US' and r[c['PERMIT_STATUS_CODE']] in ('EFF', 'ADC', 'EXP'):
                standing[r[c['EXTERNAL_PERMIT_NMBR']]] = p
                if p == 'WA' and r[c['PERMIT_STATUS_CODE']] == 'EXP':
                    wa_expired.add(r[c['EXTERNAL_PERMIT_NMBR']])
    o.write(kept)
    for name in ('NPDES_INSPECTIONS.csv', 'NPDES_FORMAL_ENFORCEMENT_ACTIONS.csv'):
        it = read(name); h = next(it); o = Out(name, h); i = h.index('NPDES_ID')
        for r in it:
            o.read += 1
            if r[i] in standing:
                o.add(standing[r[i]], r)
            if r[i] in wa_expired:
                o.add('US', r)
        o.write(kept)
    it = read('ICIS_FACILITIES.csv'); h = next(it); o = Out('ICIS_FACILITIES.csv', h, set(h) - {'LOCATION_ADDRESS', 'SUPPLEMENTAL_ADDRESS_TEXT'}); i = h.index('NPDES_ID')
    for r in it:
        o.read += 1
        if r[i] in owner:
            o.add(owner[r[i]], r)
    o.write(kept)

    # water systems: which places a system may belong to
    it = read('SDWA_REF_CODE_VALUES.csv'); h = next(it)
    tribe_words = {}
    for r in it:
        r = dict(zip(h, r))
        if r['VALUE_TYPE'] == 'TRIBAL_CODE':
            tribe_words[r['VALUE_CODE']] = r['VALUE_DESCRIPTION'].lower()
    it = read('SDWA_REF_ANSI_AREAS.csv'); h = next(it)
    number = collections.defaultdict(set)
    for r in it:
        r = dict(zip(h, r)); number[r['ANSI_STATE_CODE']].add(r['STATE_CODE'])
    it = read('SDWA_GEOGRAPHIC_AREAS.csv'); h = next(it); geo_head, geo = h, collections.defaultdict(list); geo_read = 0
    c = {x: i for i, x in enumerate(h)}
    for r in it:
        geo_read += 1
        if r[c['PWSID']][:2].isdigit():
            geo[r[c['PWSID']]].append(r)
    it = read('SDWA_PUB_WATER_SYSTEMS.csv'); h = next(it); o = Out('SDWA_PUB_WATER_SYSTEMS.csv', h, set(h) - NOT_CUT); s = {x: i for i, x in enumerate(h)}
    where, active, us = {}, set(), set()
    for r in it:
        o.read += 1
        a, pid = r[s['PRIMACY_AGENCY_CODE']], r[s['PWSID']]
        if a in PLACES:
            to = {a}
        elif a.isdigit():
            to = {g[c['STATE_SERVED']] for g in geo[pid]} | (number.get(pid[2:4], set()) if pid[:2] == a else set())
            for g in geo[pid]:
                w = tribe_words.get(g[c['TRIBAL_CODE']], '')
                to |= {p for p, nm in PLACES.items() if nm.lower() in w}
            to &= set(PLACES)
        else:
            to = set()
        if to:
            where[pid] = sorted(to)
            if r[s['PWS_ACTIVITY_CODE']] == 'A':
                active.add(pid)
            for p in to:
                o.add(p, r)
            if len(to) > 1:
                where[pid].append('US')
        if a.isdigit() and len(to) != 1:
            o.add('US', r); us.add(pid)
    o.write(kept)
    o = Out('SDWA_GEOGRAPHIC_AREAS.csv', geo_head); o.read = geo_read
    for pid in sorted(geo):
        for p in where.get(pid, ()):
            for r in geo[pid]:
                o.add(p, r)
        for r in geo[pid] if pid in us and pid not in where else ():
            o.add('US', r)
    o.write(kept)

    it = read('SDWA_SITE_VISITS.csv'); h = next(it); o = Out('SDWA_SITE_VISITS.csv', h, set(h) - VISIT_NOT_CUT); a, b = h.index('PWSID'), h.index('VISIT_REASON_CODE')
    for r in it:
        o.read += 1
        if r[b] == 'SNSV':
            for p in where.get(r[a], ()):
                if p != 'US':
                    o.add(p, r)
    o.write(kept)

    # violations: 4 GB, read in parts
    vp = os.path.join(SRC, VIOL)
    with open(vp, 'rb') as fh:
        head_line = fh.readline(); mark = fh.readline().split(b',')[0] + b','
    size = os.path.getsize(vp); cut = [size * i // WORKERS for i in range(WORKERS + 1)]
    vh = next(csv.reader([head_line.decode()])); v = {x: i for i, x in enumerate(vh)}
    total, rows = 0, collections.defaultdict(list)
    with multiprocessing.Pool(WORKERS) as pool:
        for n, out in pool.map(part, [(vp, cut[i], cut[i + 1], mark, where) for i in range(WORKERS)], chunksize=1):
            total += n
            for p, x in out.items():
                rows[p] += x
    open_v, need = {}, set()
    for p in [*PLACES, 'US']:
        with open(os.path.join(OUT, p, VIOL[:-4] + f'_{p}.csv'), 'wb') as fh:
            fh.write(head_line); fh.writelines(rows[p])
        kept[p][VIOL] = {'rows_read': total, 'rows_kept': len(rows[p])}
        for r in csv.reader(x.decode('utf-8', 'replace') for x in rows[p]):
            if r[v['VIOLATION_STATUS']] in ('Unaddressed', 'Addressed'):
                open_v[(r[v['PWSID']], r[v['VIOLATION_ID']])] = 1
            if r[v['VIOLATION_STATUS']] == 'Unaddressed':
                need.add(r[v['PWSID']])
    it = read('SDWA_PN_VIOLATION_ASSOC.csv'); h = next(it); o = Out('SDWA_PN_VIOLATION_ASSOC.csv', h); a, b = h.index('PWSID'), h.index('RELATED_VIOLATION_ID')
    for r in it:
        o.read += 1
        if (r[a], r[b]) in open_v:
            for p in where[r[a]]:
                o.add(p, r)
    o.write(kept)

    # EPA facility IDs and federal cases
    it = read('SDWA_SYSTEM_SEARCH.csv'); h = next(it); a, b = h.index('PWSID'), h.index('REGISTRY_ID')
    search = list(it)
    ids = collections.defaultdict(set)
    for r in search:
        if r[a] in need and r[b]:
            for p in where[r[a]]:
                ids[r[b]].add(p)
    o = Out('SDWA_SYSTEM_SEARCH.csv', h, {'PWSID', 'PWS_NAME', 'REGISTRY_ID'}); o.read = len(search)
    blank = 0
    for r in search:
        for p in sorted(ids.get(r[b], ())):
            o.add(p, r)
        if r[a] in need and not r[b]:
            blank += 1
            for p in where[r[a]]:
                o.add(p, r)
    o.write(kept)
    it = read('CASE_FACILITIES.csv'); h = next(it); o = Out('CASE_FACILITIES.csv', h, set(h) - {'LOCATION_ADDRESS'}); a, b = h.index('ACTIVITY_ID'), h.index('REGISTRY_ID')
    act = collections.defaultdict(set)
    for r in it:
        o.read += 1
        for p in sorted(ids.get(r[b], ())):
            o.add(p, r); act[r[a]].add(p)
    o.write(kept)
    for name in ('CASE_ENFORCEMENTS.csv', 'CASE_ENFORCEMENT_TYPE.csv', 'CASE_MILESTONES.csv'):
        it = read(name); h = next(it); o = Out(name, h); a = h.index('ACTIVITY_ID'); m = h.index('SUB_ACTIVITY_TYPE_DESC') if name == 'CASE_MILESTONES.csv' else None
        for r in it:
            o.read += 1
            if r[a] in act and (m is None or r[m] == 'Final Order Issued'):
                for p in sorted(act[r[a]]):
                    o.add(p, r)
        o.write(kept)

    lines = []
    for name in ('SDWA_REF_ANSI_AREAS.csv', 'SDWA_REF_CODE_VALUES.csv'):       # EPA's two code lists, whole
        shutil.copyfile(os.path.join(SRC, name), os.path.join(OUT, 'shared', name))
        lines.append(f'{sha[name]}  shared/{name}\n')
    for p in [*PLACES, 'US']:
        d = os.path.join(OUT, p); files = {}
        rules = US_RULES if p == 'US' else RULES
        for name in rules:
            fn = name[:-4] + f'_{p}.csv'
            files[fn] = {'from': name, 'from_sha256': sha[name], 'rule': rules[name], **kept[p][name], 'sha256': hashlib.sha256(open(os.path.join(d, fn), 'rb').read()).hexdigest()}
        man = {'place': p, 'name': PLACES.get(p, 'rows used only by the national roll-up'), 'made_by': 'extract_us_inputs_v1.py', 'files': files, 'columns_not_cut': sorted(NOT_CUT | VISIT_NOT_CUT | {'LOCATION_ADDRESS', 'SUPPLEMENTAL_ADDRESS_TEXT'})}
        with open(os.path.join(d, 'EXTRACT_MANIFEST.json'), 'w') as fh:
            fh.write(json.dumps(man, indent=1, sort_keys=True) + '\n')
        for fn in sorted(files) + ['EXTRACT_MANIFEST.json']:
            lines.append(hashlib.sha256(open(os.path.join(d, fn), 'rb').read()).hexdigest() + f'  {p}/{fn}\n')
    open(os.path.join(OUT, 'us_inputs_sha256.txt'), 'w').writelines(lines)
    print('violation file records', total, 'systems placed', len(where), 'active', len(active), 'systems looked up without a facility ID', blank)


if __name__ == '__main__':
    main()
