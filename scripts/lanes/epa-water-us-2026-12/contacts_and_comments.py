"""The last part of report 01 and its records: contact details, facility addresses and inspectors' comments, as EPA's file prints them (key v0.9).

Used by the every-state builder and by Washington's own. Reads the second cut (extract_contacts_and_comments_v1.py). The checker shares no code with this file.
"""
import csv, json, os

ST_C, ST_A, ST_M = 'epa_sdwis_water_system_contact_details', 'epa_icis_npdes_facility_address', 'epa_sdwis_sanitary_survey_comments'
NAME, ADDRESS = '[name left out]', '[address left out]'
ECHO = 'U.S. Environmental Protection Agency, Enforcement and Compliance History Online (ECHO)'


def add(b, bc, folder, place, systems, permits, surveyed, past_end, rel_d, rel_p, read_on):
    """systems and permits: number -> name, for every one the packet has a record of; surveyed: systems with a record of surveys; past_end: permits past their end date.
    Returns (lines of the last part of report 01, the counts)."""
    man = json.load(open(os.path.join(folder, place, 'CONTACTS_MANIFEST.json')))
    key_of = {'CONTACTS': 'contacts', 'ADDRESSES': 'addresses', 'COMMENTS': 'comments'}
    data = {}
    for fn, m in man['files'].items():
        k = key_of[fn.split('_')[-2]]; path = os.path.join(folder, place, fn)
        b.doc(k, path, f"{m['from']}, {m['rule']} ({m['rows_kept']:,} of {m['rows_read']:,} rows)", ECHO, 'https://echo.epa.gov/files/echodownloads/' + ('npdes_downloads' if k == 'addresses' else 'SDWA_latest_downloads') + '.zip',
              rel_p if k == 'addresses' else rel_d, read_on, expect_sha=m['sha256'])
        data[k] = list(csv.DictReader(open(path, newline='', encoding='utf-8')))
    b.doc('contacts_extract', os.path.join(folder, place, 'CONTACTS_MANIFEST.json'), "Record of the second cut: each EPA file's sha256, the rule for choosing rows, and how many fields hold a marker", 'Luminari (EPA water lane)',
          'scripts/lanes/epa-water-us-2026-12/extract_contacts_and_comments_v1.py in the Atlas repository', 'cut made 2027-01-02', '2027-01-02')
    S = bc.S; D = lambda k: f'[D:{S(b.doc_by_key[k])}]'; R = lambda r: f'[R:{S(r)}]'
    cell = lambda s: bc.norm(s).replace('|', '/') or '(blank)'
    con, adr = {r['PWSID']: r for r in data['contacts']}, {r['NPDES_ID']: r for r in data['addresses']}
    lost = [p for p in systems if p not in con] + [p for p in permits if p not in adr]
    if lost:
        raise bc.BuildError(f'not in the second cut: {lost[:3]}')
    b.columns_kept[ST_C] = {'SDWA_PUB_WATER_SYSTEMS.csv': list(data['contacts'][0]) if data['contacts'] else []}
    b.columns_kept[ST_A] = {'ICIS_FACILITIES.csv': list(data['addresses'][0]) if data['addresses'] else []}
    b.columns_kept[ST_M] = {'SDWA_SITE_VISITS.csv': ['PWSID', 'VISIT_ID', 'VISIT_DATE', 'VISIT_COMMENTS'], 'which rows': 'VISIT_REASON_CODE SNSV with a comment, at a system with a record of surveys in this packet'}
    crec = {p: b.record(ST_C, rel_d, 'pws:' + p, 'epa_sdwis_pwsid', systems[p], dict(con[p]), 'contacts') for p in sorted(systems)}
    arec = {p: b.record(ST_A, rel_p, 'npdes:' + p, 'epa_npdes_permit_number', permits[p], dict(adr[p]), 'addresses') for p in sorted(permits)}
    day = lambda s: f'{s[6:]}-{s[:2]}-{s[3:5]}' if len(s) == 10 and s[2] == '/' else s
    said = sorted((r for r in data['comments'] if r['PWSID'] in surveyed), key=lambda r: (r['PWSID'], day(r['VISIT_DATE']), r['VISIT_ID']))
    mrec = [b.record(ST_M, rel_d, 'pws:' + r['PWSID'], 'epa_sdwis_pwsid', systems[r['PWSID']], dict(r), 'comments') for r in said]
    gone = lambda p: ADDRESS in (adr[p]['LOCATION_ADDRESS'], adr[p]['SUPPLEMENTAL_ADDRESS_TEXT'])
    street = lambda p: bool((adr[p]['LOCATION_ADDRESS'] + adr[p]['SUPPLEMENTAL_ADDRESS_TEXT']).strip())
    has = lambda *cols: sum(any(con[p][c].strip() for c in cols) for p in systems)
    marks = [r['VISIT_COMMENTS'].count(NAME) for r in said]
    count = {'systems': len(systems), 'with_an_email': has('EMAIL_ADDR'), 'with_a_phone': has('PHONE_NUMBER', 'ALT_PHONE_NUMBER'), 'with_a_fax': has('FAX_NUMBER'), 'with_a_street_or_box_address': has('ADDRESS_LINE1', 'ADDRESS_LINE2'),
             'facilities': len(permits), 'facilities_with_a_street_address_printed': sum(street(p) and not gone(p) for p in permits), 'facilities_where_it_is_left_out': sum(gone(p) for p in permits),
             'comments': len(said), 'systems_with_a_comment': len({r['PWSID'] for r in said}), 'comments_with_a_name_left_out': sum(map(bool, marks)), 'names_left_out_of_comments': sum(marks)}
    b.total('contacts_and_comments', "Contact details, facility addresses and inspectors' comments carried", count, 'water systems; facilities; comments; names', 'one line for each water system record, each permit, and each commented complete survey at a system with a record of surveys', ['contacts', 'addresses', 'comments'])
    join = lambda *xs: cell(', '.join(x.strip() for x in xs if x.strip()))
    out = ["# Report 01, last part: contact details, addresses and inspectors' comments", '', '## Water system contacts', '', f"_As EPA's file prints them, in system ID order. The organization and the contact's name are in the system's own record. {D('contacts')}_", '']
    if systems:
        out += [f"| System ID | Name as EPA prints it | E-mail | Phone | Other phone | Fax | Mailing address | Record {D('contacts')} |", '|---|---|---|---|---|---|---|---|']
        for p in sorted(systems):
            r = con[p]; ph = r['PHONE_NUMBER'].strip() + (' ext. ' + r['PHONE_EXT_NUMBER'].strip() if r['PHONE_EXT_NUMBER'].strip() else '')
            out.append(f"| {p} | {cell(systems[p])} | {cell(r['EMAIL_ADDR'])} | {cell(ph)} | {cell(r['ALT_PHONE_NUMBER'])} | {cell(r['FAX_NUMBER'])} | {join(*(r[c] for c in ('ADDRESS_LINE1', 'ADDRESS_LINE2', 'CITY_NAME', 'STATE_CODE', 'ZIP_CODE', 'COUNTRY_CODE')))} | {R(crec[p])} |")
    else:
        out.append(f"- None. {D('contacts')}")
    out += ['', '## Facility addresses', '', f"_The permits past their end date, in permit number order. The address of every other permit's facility is in the bundle's records. {D('addresses')}_", '']
    if past_end:
        out += [f"| Permit | Street address as EPA prints it | ZIP | Record {D('addresses')} |", '|---|---|---|---|']
        out += [f"| {p} | {join(adr[p]['LOCATION_ADDRESS'], adr[p]['SUPPLEMENTAL_ADDRESS_TEXT'])} | {cell(adr[p]['ZIP'])} | {R(arec[p])} |" for p in sorted(past_end)]
    else:
        out.append(f"- None. {D('addresses')}")
    if count['facilities_where_it_is_left_out']:
        out += ['', f"- {ADDRESS} stands in place of the street address at a permit for one home. {D('addresses')}"]
    out += ['', "## Inspectors' comments on complete sanitary surveys", '', f"_In system ID order, then by date. These are the words in EPA's file, not this packet's. On the page a line break is a space and a vertical bar is a slash; the record holds the comment as EPA has it. {D('comments')}_", '']
    if sum(marks):
        out += [f"- {NAME} stands in place of the name of a private person: a resident, a tenant, a customer, or someone who complained. {D('comments')}", '']
    if said:
        out += [f"| System ID | Survey dated | EPA's visit ID | The comment | Record {D('comments')} |", '|---|---|---|---|---|']
        out += [f"| {r['PWSID']} | {day(r['VISIT_DATE']) or '(blank)'} | {cell(r['VISIT_ID'])} | {cell(r['VISIT_COMMENTS'])} | {R(x)} |" for r, x in zip(said, mrec)]
    else:
        out.append(f"- None. {D('comments')}")
    return out, count
