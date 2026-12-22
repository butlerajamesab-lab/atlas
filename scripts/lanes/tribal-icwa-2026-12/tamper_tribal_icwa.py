#!/usr/bin/env python3
"""Tamper tests for the tribal health and ICWA bundle and its two readable editions.

Each test copies the sealed bundle and both editions, changes one thing, runs the grader against the key and
records which graded items newly fail. A test is caught only when the item it is aimed at fails. Where a test
changes a sealed file it also rewrites SHA256SUMS and the seal, so the content check has to catch it, not the
seal check alone (one test leaves the seal alone on purpose). The unaltered copy must pass every item first.

Tests 23 onward aim at the IHS facility list items of key v0.3: every Washington row is public as IHS prints it, with its
contact; no row or contact of another state is carried; who runs a site comes from IHS's three fields only; nothing is
written about a tribe or a tribally run clinic outside the directory tables. One test prints a contact of another state
into a copy, which this lane never carries: delete the work directory after the run.

Tests 47 onward aim at the two directories of designated ICWA agents (keys v0.4 and v0.5): BIA's own listing is printed as BIA
prints it, each table under its two dates; the 2025 Federal Register list is printed as superseded, row by row; the two are
never matched or compared; nothing of a row outside Washington is carried; the 2026 page images are not read; an agent or a
tribe is named only inside a row. Some of these tests print a value of a row outside Washington into a copy, or write a
sentence about a named agent, which this lane never does: delete the work directory after the run.

Tests 83 onward aim at the reading of the Federal Register list in force (key v0.6), which no person has checked and which is admin only:
every cell is carried line for line as the typed reading file has it, with the machine reading beside it where the two differ; nothing of it
is printed in the public edition; every table of it says it was read from the page picture and not checked by a person; nothing is said about
whether it agrees with the other two tables; no row outside Washington is carried. Some of these tests print a line of the reading into the
public edition of a copy, or a value of a row outside Washington, which this lane never does: delete the work directory after the run.
No test description and no result line prints a cell of the reading.

Usage: python3 -I tamper_tribal_icwa.py <grader.py> <key.json> <bundle_dir> <public.html> <admin.html> <pinned inputs dir> <work_dir> <results.json>
"""
import hashlib, json, os, re, shutil, subprocess, sys

GRADER, KEY, BUNDLE, PUB, ADM, INPUTS, WORK, OUT = sys.argv[1:9]


def fresh(name):
    w = os.path.join(WORK, name)
    shutil.rmtree(w, ignore_errors=True)
    os.makedirs(w)
    shutil.copytree(BUNDLE, os.path.join(w, 'bundle'))
    shutil.copy(PUB, os.path.join(w, 'public.html'))
    shutil.copy(ADM, os.path.join(w, 'admin.html'))
    return w


def grade(w):
    j = os.path.join(w, 'g.json')
    subprocess.run([sys.executable, '-I', GRADER, KEY, os.path.join(w, 'bundle'), '--inputs', INPUTS, '--public', os.path.join(w, 'public.html'),
                    '--admin', os.path.join(w, 'admin.html'), '--json', j], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if not os.path.exists(j):
        return None
    return sorted(r['item'] for r in json.load(open(j))['rows'] if not r['pass'])


def reseal(w):
    b = os.path.join(w, 'bundle')
    names = [l.split('  ', 1)[1] for l in open(os.path.join(b, 'SHA256SUMS'), encoding='utf-8').read().splitlines()]
    sums = ''.join(f"{hashlib.sha256(open(os.path.join(b, n), 'rb').read()).hexdigest()}  {n}\n" for n in names)
    open(os.path.join(b, 'SHA256SUMS'), 'w', encoding='utf-8').write(sums)
    m = json.load(open(os.path.join(b, 'export_meta.json')))
    m['seal'] = hashlib.sha256(sums.encode()).hexdigest()
    json.dump(m, open(os.path.join(b, 'export_meta.json'), 'w'), indent=1)


def jedit(w, f, fn, seal=True):
    p = os.path.join(w, 'bundle', 'data', f)
    v = json.load(open(p, encoding='utf-8'))
    before = json.dumps(v, sort_keys=True)
    v2 = fn(v)
    v = v if v2 is None else v2
    assert json.dumps(v, sort_keys=True) != before, 'tamper changed nothing'
    json.dump(v, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, sort_keys=True)
    if seal:
        reseal(w)


def tedit(w, rel, fn, seal=False):
    p = os.path.join(w, rel)
    t = open(p, encoding='utf-8').read()
    t2 = fn(t)
    assert t2 != t, 'tamper changed nothing'
    open(p, 'w', encoding='utf-8').write(t2)
    if seal:
        reseal(w)


def add_line(w, edition, text):
    """Put one more paragraph into an edition, just before the end of the page body."""
    tedit(w, edition + '.html', lambda t: t.replace('</body>', f'<p>{text}</p></body>', 1))


def rec(v, stream, **want):
    return next(r for r in v if r['stream'] == stream and all(r['fields'].get(k) == x for k, x in want.items()))


def t_statewide_count(w):
    def f(v):
        r = rec(v, 'dcyf_icw_2025_question_statewide', Question='19')
        r['fields']['Cases Marked Fully Achieved'] = str(int(r['fields']['Cases Marked Fully Achieved']) + 1)
    jedit(w, 'records.json', f)


def t_region_count(w):
    def f(v):
        r = rec(v, 'dcyf_icw_2025_question_region', Question='1', Area='Region 1')
        r['fields']['Applicable Cases'] = str(int(r['fields']['Applicable Cases']) + 1)
    jedit(w, 'records.json', f)


def t_finding_fact(w):
    K = json.load(open(KEY, encoding='utf-8'))
    x, y = next(iter(next(f for f in K['expected_findings'] if f['id'] == 'F01')['facts'].values()))
    tedit(w, 'bundle/report/02-findings.md', lambda t: t.replace(f'{x} of {y}', f'{x + 1} of {y}'), seal=True)


def t_law_row(w):
    jedit(w, 'law.json', lambda v: [x for x in v if x['cite'] != 'RCW 13.38.190(1)'])


def t_law_1339(w):
    def f(v):
        next(x for x in v if x['cite'] == 'RCW 13.38.130(2)')['cite'] = 'RCW 13.39.130'
    jedit(w, 'law.json', f)


def t_law_row_23_11a(w):
    jedit(w, 'law.json', lambda v: [x for x in v if x['cite'] != '25 CFR 23.11(a)'])


def t_single_public(w):
    def f(v):
        r = next(r for r in v if r['stream'] == 'dcyf_icw_2025_question_region' and r['fields'].get('Applicable Cases') == '1')
        r['visibility'] = 'public'
        r.pop('visibility_reason', None)
    jedit(w, 'records_spine.json', f)


def t_single_row_in_public(w):
    add_line(w, 'public', 'Question 25, Region 1: 0 of 1.')


def t_single_row_in_public_comma(w):
    add_line(w, 'public', 'Question 26 was marked fully achieved in 0 of 1, according to the review.')


def t_tribe_row(w):
    st = subprocess.run(['pdftotext', '-layout', os.path.join(INPUTS, 'dcyf', '2025-Statewide-ICWCaseReviewReport.pdf'), '-'], check=True, capture_output=True, text=True).stdout.split('\n')
    i0 = next(i for i, l in enumerate(st) if 'Tribe/Nation/Bands' in l)
    name = next(re.sub(r'[ \t]+\d{1,3}[ \t]*$', '', l).strip() for l in st[i0 + 1:] if re.search(r'[ \t]\d{1,3}[ \t]*$', l))
    add_line(w, 'admin', name)


def t_24h_as_law(w):
    add_line(w, 'public', 'The law requires the tribe to be contacted within 24 hours.')


def t_compare_years(w):
    add_line(w, 'public', 'Notice results are down from the 2019 review.')


def t_rating_word(w):
    add_line(w, 'public', 'Region 4 has the lowest rating of the six regions.')


def t_hca_label_public(w):
    def f(t):
        m = re.search(r'<td>([^<]+)</td><td>IHS-operated</td>', open(os.path.join(w, 'admin.html'), encoding='utf-8').read())
        return t.replace('</body>', f'<p>{m.group(1)} is run by IHS.</p></body>', 1)
    tedit(w, 'public.html', f)


def t_gap_removed(w):
    jedit(w, 'gaps.json', lambda v: [g for g in v if 'crosswalk' not in g['required_item']])


def t_unsealed_change(w):
    def f(v):
        v[0]['count'] += 1
    jedit(w, 'findings.json', f, seal=False)


def t_missed_deadline(w):
    add_line(w, 'public', 'The 2025 review was a missed deadline under RCW 13.38.190.')


def t_f05_public(w):
    man = json.load(open(os.path.join(w, 'bundle', 'manifest.json'), encoding='utf-8'))

    def f(v):
        x = next(x for x in v if x['finding_id'] == man['finding_ids']['F05'])
        x.pop('visibility', None)
        x.pop('visibility_reason', None)
    jedit(w, 'findings.json', f)


def t_document_dropped(w):
    jedit(w, 'documents.json', lambda v: v[1:])


def t_contact_detail(w):
    add_line(w, 'admin', 'ICWA notices: icwa.office@example.org, (555) 010-0100.')


def t_zero_exclusions(w):
    add_line(w, 'public', 'The check found 0 exclusions among Washington tribal health providers.')


def t_admin_total_in_public(w):
    # v1's defect: a total row that carries an admin-only finding's figures printed in the public edition
    row = next(l for l in re.findall(r'<tr>.*?</tr>', open(os.path.join(w, 'admin.html'), encoding='utf-8').read(), flags=re.S) if 'ICWA contact points Lighthouse serves' in l)
    tedit(w, 'public.html', lambda t: t.replace('</body>', f'<table>{row}</table></body>', 1))


def t_seal_text(w):
    seal = json.load(open(os.path.join(w, 'bundle', 'export_meta.json')))['seal']
    tedit(w, 'public.html', lambda t: t.replace(seal, seal[:-1] + ('0' if seal[-1] != '0' else '1')))


# ---- key v0.3: the IHS facility list
def ihs_rows():
    return [f['attributes'] for f in json.load(open(os.path.join(INPUTS, 'ihs', 'ITU_Health_Facilities_View_layer0_all.json'), encoding='utf-8'))['features']]


def wa_rows():
    return [r for r in ihs_rows() if (r['STATE'] or '').strip() == 'WA']


def tribal_wa():
    gov = {'Title 5 Tribal 638', 'Title 1 Tribal', 'Self-Governance'}
    return [r for r in wa_rows() if r['ITU_CODE'] == 'T' or (r['OPERATED_BY'] or '').strip() == 'Tribal' or r['LOCATION_TYPE'] in gov]


def other_states():
    return [r for r in ihs_rows() if (r['STATE'] or '').strip() != 'WA']


def listed(v):
    return sorted((r for r in v if r['stream'] == 'ihs_facility_layer_state_listed'), key=lambda r: (r['fields']['ASUFAC'], int(r['fields']['Row Number (OBJECTID_1)'])))


def medit(w, fn):
    p = os.path.join(w, 'bundle', 'manifest.json')
    m = json.load(open(p, encoding='utf-8'))
    before = json.dumps(m, sort_keys=True)
    fn(m)
    assert json.dumps(m, sort_keys=True) != before, 'tamper changed nothing'
    json.dump(m, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, sort_keys=True)
    reseal(w)


def t_ihs_sentence_about_a_tribal_clinic(w):
    name = next(' '.join(r['FACILITY_NAME'].split()) for r in tribal_wa() if len(r['FACILITY_NAME'].strip()) >= 12)
    add_line(w, 'public', name + ' did not send its notices in time.')


def t_ihs_other_state_entity(w):
    oid = next(r['ASUFAC'] for r in other_states() if r['ASUFAC'] not in {x['ASUFAC'] for x in wa_rows()})

    def f(v):
        e = dict(next(x for x in v if x['entity_id'].startswith('asufac:')))
        e['entity_id'] = 'asufac:' + oid
        v.append(e)
    jedit(w, 'entities.json', f)


def t_ihs_tribal_row_left_out_of_public(w):
    r = next(r for r in tribal_wa() if sum(1 for x in wa_rows() if x['ASUFAC'] == r['ASUFAC']) == 1)
    tedit(w, 'public.html', lambda t: re.sub(r'<tr><td>' + r['ASUFAC'] + r'</td><td>' + str(r['OBJECTID_1']) + r'</td>.*?</tr>', '', t, flags=re.S))


def t_ihs_other_state_contact(w):
    wa_vals = {' '.join(str(r.get(k) or '').split()) for r in wa_rows() for k in ('POC_NAME', 'POC_EMAIL')}
    add_line(w, 'admin', 'Contact: ' + next(r['POC_EMAIL'].strip() for r in other_states() if r.get('POC_EMAIL') and '@' in r['POC_EMAIL'] and r['POC_EMAIL'].strip() not in wa_vals))


def t_ihs_contact_on_wrong_row(w):
    def f(v):
        rows = [r for r in listed(v) if r['fields']['Contact Name']]
        a, b = rows[0], next(r for r in rows if r['fields']['Contact Name'] != rows[0]['fields']['Contact Name'])
        a['fields']['Contact Name'], b['fields']['Contact Name'] = b['fields']['Contact Name'], a['fields']['Contact Name']
    jedit(w, 'records.json', f)


def t_ihs_transfer(w):
    add_line(w, 'public', "Since IHS's 2023 file, four Washington sites were transferred from IHS to tribal operation.")


def t_ihs_change_wording(w):
    add_line(w, 'public', "IHS's live list has fewer IHS-run rows in Washington than its 2023 Excel file, a change in who runs those sites.")


def t_ihs_68_facilities(w):
    add_line(w, 'public', 'IHS lists 68 facilities in Washington.')


def t_ihs_run_by_from_the_email(w):
    # row 516: all three fields say IHS, and the contact's e-mail address is a tribe's; 'run by' must stay what the fields say
    def f(v):
        next(r for r in listed(v) if r['fields']['Row Number (OBJECTID_1)'] == '516')['fields']['Run By'] = 'Tribal'
    jedit(w, 'records.json', f)


def t_ihs_total(w):
    def f(m):
        t = next(t for t in m['totals'] if t['id'] == 'T15')
        t['value'][0] += 1
    medit(w, f)


def t_ihs_name_only_public(w):
    adm = open(os.path.join(w, 'admin.html'), encoding='utf-8').read()
    note = next(x for x in re.findall(r'<p class="note">.*?</p>', adm, flags=re.S) if 'Name only: this is not a join by official ID' in x)
    tedit(w, 'public.html', lambda t: t.replace('</body>', note + '</body>', 1))


def t_ihs_closed_gap_line(w):
    tedit(w, 'public.html', lambda t: t.replace('Closed since version 2', 'Other notes'))


def t_ihs_f09_lists_a_row(w):
    man = json.load(open(os.path.join(w, 'bundle', 'manifest.json'), encoding='utf-8'))
    rid = next(r['record_id'] for r in json.load(open(os.path.join(w, 'bundle', 'data', 'records.json'), encoding='utf-8')) if r['stream'] == 'ihs_facility_layer_state_listed')

    def f(v):
        next(x for x in v if x['finding_id'] == man['finding_ids']['F09'])['record_ids'].append(rid)
    jedit(w, 'findings.json', f)


def t_ihs_row_dropped_from_one_table(w):
    def f(t):
        i = t.index('How to reach each site, as IHS prints it')
        return t[:i] + re.sub(r'<tr><td>707538</td>.*?</tr>', '', t[i:], count=1, flags=re.S)
    tedit(w, 'public.html', f)


def t_ihs_email_altered_in_public(w):
    # a short address, printed once, so that it stands in the page as one unbroken string
    ems = [(r.get('POC_EMAIL') or '').strip() for r in wa_rows()]
    em = next(e for e in ems if '@' in e and len(e) < 24 and ems.count(e) == 1)
    tedit(w, 'public.html', lambda t: t.replace(em, em.replace('@', '@x', 1), 1))


def t_ihs_spelling_corrected(w):
    def f(v):
        r = next(r for r in listed(v) if 'Nooksak' in r['fields']['Tribal Entity'])
        r['fields']['Tribal Entity'] = r['fields']['Tribal Entity'].replace('Nooksak', 'Nooksack')
    jedit(w, 'records.json', f)


def t_ihs_adverse_line_in_directory(w):
    tedit(w, 'bundle/report/02-findings.md', lambda t: t.replace('### Who runs each site, as IHS prints it', '### Who runs each site, as IHS prints it\n\nSeveral of these clinics failed to answer.', 1), seal=True)


def t_ihs_tribe_as_duty_holder(w):
    add_line(w, 'public', 'Duty-holder: the tribal health program of the clinic above.')


def t_ihs_operator_from_the_name(w):
    add_line(w, 'public', 'The dental clinic in Auburn is run by the tribe whose name it carries.')


def t_ihs_fingerprint(w):
    def f(m):
        m['ihs_list']['rows_fingerprint_sha256'] = m['ihs_list']['rows_fingerprint_sha256'][:-1] + ('0' if m['ihs_list']['rows_fingerprint_sha256'][-1] != '0' else '1')
    medit(w, f)


def t_ihs_disagreeing_field_filled_in(w):
    # row 663: 'operated by' is empty in IHS's list, which is why its three fields disagree; filling it in is a correction this packet never makes
    def f(v):
        r = next(r for r in listed(v) if r['fields']['Row Number (OBJECTID_1)'] == '663')
        r['fields']['Operated By'], r['fields']['Run By'] = 'Tribal', 'Tribal'
    jedit(w, 'records.json', f)


def t_supersedes(w):
    def f(m):
        m['supersedes'] = '2cd8b687809ac933366e8ea3f634d87de5a45078e692ec0d7a62db9447c0a501'
    medit(w, f)


def t_ihs_hospital_fact(w):
    def f(m):
        next(t for t in m['totals'] if t['id'] == 'T14H')['value'][0] += 1
    medit(w, f)


# ---- keys v0.4 and v0.5: the two directories of designated agents
def bia_rows():
    return [f['attributes'] for f in json.load(open(os.path.join(INPUTS, 'bia', 'agents_layer0_all.json'), encoding='utf-8'))['features']]


def cl(v):
    return ' '.join(str(v if v is not None else '').split())


def bia_wa():
    return sorted((r for r in bia_rows() if cl(r['ICWA_State']) == 'WA'), key=lambda r: r['OBJECTID'])


def key_entries():
    return json.load(open(KEY, encoding='utf-8'))['expected_totals']['T18_agent_list_2025_wa']['entries']


def brecs(v):
    return sorted((r for r in v if r['stream'] == 'bia_icwa_designated_agent_listing_state_rows'), key=lambda r: int(r['fields']['Row Number (OBJECTID)']))


def frecs(v):
    return [r for r in v if r['stream'] == 'fr_2025_designated_agent_list_state_entries_superseded']


def agent_lists(m):
    return m['agent_lists']


def after(t, marker, fn):
    """Apply fn to the text from the first place the marker stands."""
    i = t.index(marker)
    return t[:i] + fn(t[i:])


def t_ag_bia_row_dropped(w):
    oid = bia_wa()[3]['OBJECTID']
    tedit(w, 'public.html', lambda t: after(t, 'The phones, fax and e-mail addresses BIA', lambda x: re.sub(r'<tr><td>' + str(oid) + r'</td>.*?</tr>', '', x, count=1, flags=re.S)))


def t_ag_bia_agent_altered(w):
    def f(v):
        r = brecs(v)[5]
        r['fields']['Designated Agent'] = r['fields']['Designated Agent'] + ' Jr.'
    jedit(w, 'records.json', f)


def t_ag_bia_title_altered_in_admin(w):
    r = bia_wa()[7]
    cell = '<td>' + cl(r['ICWA_Contact_Title']).replace('&', '&amp;').replace("'", '&#x27;') + '</td>'
    tedit(w, 'admin.html', lambda t: after(t, '<td>' + str(r['OBJECTID']) + '</td>', lambda x: x.replace(cell, '<td>Director</td>', 1)))


def t_ag_bia_other_state_value(w):
    wa = {cl(r.get(k)) for r in bia_wa() for k in ('ICWA_Email_1', 'ICWA_Email_2')} | {e['email_as_printed'] for e in key_entries()}
    add_line(w, 'admin', 'Also listed: ' + next(cl(r['ICWA_Email_1']) for r in bia_rows() if cl(r['ICWA_State']) != 'WA' and '@' in cl(r['ICWA_Email_1']) and cl(r['ICWA_Email_1']) not in wa))


def t_ag_bia_other_state_record(w):
    o = next(r for r in bia_rows() if cl(r['ICWA_State']) == 'OR')

    def f(v):
        r = json.loads(json.dumps(brecs(v)[0]))
        r['record_id'] = hashlib.sha256(b'other state row').hexdigest()
        r['entity_id'] = f"bia-icwa-agents-row:{o['OBJECTID']}"
        r['fields'].update({'Row Number (OBJECTID)': str(o['OBJECTID']), 'Tribe': cl(o['Name']), 'State': 'OR', 'City': cl(o['ICWA_City'])})
        v.append(r)
    jedit(w, 'records.json', f)


def t_ag_bia_caption_without_dates(w):
    tedit(w, 'public.html', lambda t: t.replace('The mailing address BIA&#x27;s listing prints for each row (data last edited 2026-10-28, read 2026-12-21)', 'The mailing address BIA&#x27;s listing prints for each row', 1))


def t_ag_bia_record_without_read_date(w):
    def f(v):
        brecs(v)[2]['fields'].pop('Listing Read On')
    jedit(w, 'records.json', f)


def t_ag_bia_as_list_in_force(w):
    add_line(w, 'public', 'BIA&#x27;s listing is the same as the Federal Register list in force.')


def t_ag_change_new_agent(w):
    add_line(w, 'public', 'Since the 2025 list, several tribes have a new agent in BIA&#x27;s listing.')


def t_ag_change_replaced(w):
    add_line(w, 'admin', 'For one tribe the agent was replaced by another person between the 2025 list and the listing.')


def t_ag_compare_key(w):
    def f(m):
        agent_lists(m)['rows_that_match_the_2025_list'] = 12
    medit(w, f)


def t_ag_fr_status_cell_dropped(w):
    tribe = key_entries()[4]['tribe_as_printed']
    tedit(w, 'public.html', lambda t: after(t, '<tr><td>' + tribe + '</td>', lambda x: x.replace('<td>superseded 2026-05-26</td>', '<td></td>', 1)))


def t_ag_fr_caption_without_status(w):
    tedit(w, 'admin.html', lambda t: t.replace('The agent cell of each entry, as the Federal Register printed it on 2025-07-11 (list superseded on 2026-05-26 by 91 FR 30665)',
                                               'The agent cell of each entry, as the Federal Register printed it', 1))


def t_ag_fr_as_current(w):
    add_line(w, 'public', 'The table of the 2025 list shows the current designated agent of each tribe.')


def t_ag_fr_value_in_a_sentence(w):
    # a phone, fax or e-mail that only the 2025 list prints: not a value of BIA's listing or of IHS's list
    other = {cl(v) for r in bia_wa() for v in r.values()} | {cl(r.get(k)) for r in wa_rows() for k in ('POC_NAME', 'POC_EMAIL', 'PHONE', 'FAX')}
    add_line(w, 'public', 'Notices can also go to ' + next(v for k in ('phone_as_printed', 'fax_as_printed', 'email_as_printed') for e in key_entries() if (v := e[k]) and v not in other) + '.')


def t_ag_fr_other_state_phone(w):
    p = subprocess.run(['pdftotext', '-raw', os.path.join(INPUTS, 'fr', '2025-13018.pdf'), '-'], check=True, capture_output=True, text=True).stdout
    p = p[p.rfind('7. Northwest Region'):]
    p = re.sub(r'\s+', '', p[:p.find('8. Pacific Region')]).replace('\u2013', '-')   # the PDF prints phone numbers with an en dash
    office = json.load(open(KEY, encoding='utf-8'))['expected_totals']['T18_agent_list_2025_wa']['regional_director_line_as_printed']
    wa = {re.sub(r'\s+', '', v) for e in key_entries() for v in (e['phone_as_printed'], e['fax_as_printed'])} | {re.sub(r'\s+', '', cl(r.get(k))) for r in bia_wa() for k in ('ICWA_Phone_1', 'ICWA_Phone_2', 'ICWA_Fax')}
    ph = next(x for x in sorted(set(re.findall(r'\(\d{3}\)\d{3}-\d{4}', p))) if x not in wa and x[:5] + ' ' + x[5:] not in office)
    add_line(w, 'admin', 'Northwest entry outside Washington: ' + ph[:5] + ' ' + ph[5:])


def t_ag_fr_address_not_washington(w):
    def f(v):
        r = frecs(v)[0]
        r['fields']['Mailing Address'] = re.sub(r'\bWA (\d{5})', r'OR \1', r['fields']['Mailing Address'])
    jedit(w, 'records.json', f)


def t_ag_fr_record_status(w):
    def f(v):
        frecs(v)[1]['fields']['List Status'] = 'in force'
    jedit(w, 'records.json', f)


def t_ag_row_matched(w):
    r = bia_wa()[0]
    tedit(w, 'public.html', lambda t: t.replace('</body>', f"<table><tr><td>{r['OBJECTID']}</td><td>{cl(r['Name'])}</td><td>same agent in both</td><td>superseded 2026-05-26</td></tr></table></body>", 1))


def t_ag_field_of_the_other_list(w):
    def f(v):
        brecs(v)[0]['fields']['Federal Register Page'] = '30965'
    jedit(w, 'records.json', f)


def t_ag_2026_images_read(w):
    did = next(d['doc_id'] for d in json.load(open(os.path.join(w, 'bundle', 'data', 'documents.json'), encoding='utf-8')) if d['file_name'] == 'fr_2026-10420.pdf')

    def f(v):
        r = json.loads(json.dumps(frecs(v)[0]))
        r.update({'record_id': hashlib.sha256(b'read by eye').hexdigest(), 'doc_id': did, 'stream': 'fr_2026_list_in_force_entries_read_by_eye'})
        v.append(r)
    jedit(w, 'records.json', f)


def t_ag_differing_cell_one_value(w):
    tedit(w, 'public.html', lambda t: t.replace('<td>stephanie_</td>', '<td>stephanie_gomez@yakama.com</td>', 1))


def t_ag_differing_cell_called_right(w):
    add_line(w, 'public', 'GPO&#x27;s two copies differ on one e-mail cell; the text copy is correct and the PDF is truncated.')


def t_ag_pdf_cell_filled_in_record(w):
    def f(v):
        r = next(r for r in frecs(v) if r['fields']["E-mail In GPO's PDF"] == 'stephanie_')
        r['fields']["E-mail In GPO's PDF"] = r['fields']["E-mail In GPO's Text Copy"]
    jedit(w, 'records.json', f)


def t_ag_sentence_about_an_agent(w):
    ihs_names = ' '.join(cl(r.get('POC_NAME')) for r in wa_rows())
    name = next(cl(r['ICWA_Designated_Agent']) for r in bia_wa() if re.fullmatch(r'[A-Z][a-z]+ [A-Z][a-z]+', cl(r['ICWA_Designated_Agent'])) and cl(r['ICWA_Designated_Agent']) not in ihs_names)
    add_line(w, 'admin', name + ' is listed for this tribe.')


def t_ag_sentence_about_a_tribe(w):
    ihs = ' '.join(cl(r.get(k)) for r in wa_rows() for k in ('FACILITY_NAME', 'FACILITY_ALIAS', 'TRIBAL_ENTITY'))
    add_line(w, 'public', 'The row for the ' + next(cl(r['Name']) for r in bia_wa() if cl(r['Name']) not in ihs) + ' looks out of date.')


def t_ag_email_in_a_sentence(w):
    ihs = {m for r in wa_rows() for m in re.findall(r'[\w.+-]+@[\w.-]+', cl(r.get('POC_EMAIL')))}
    add_line(w, 'public', 'Write to ' + next(cl(r['ICWA_Email_1']) for r in bia_wa() if cl(r['ICWA_Email_1']) not in ihs) + ' with questions.')


def t_ag_adverse_line(w):
    tedit(w, 'bundle/report/02-findings.md', lambda t: t.replace("### The designated agent of each row, as BIA's listing prints it", "Several of these agents failed to answer.\n\n### The designated agent of each row, as BIA's listing prints it", 1), seal=True)


def t_ag_bia_fingerprint(w):
    def f(m):
        x = agent_lists(m)['bia_listing']
        x['rows_fingerprint_sha256'] = x['rows_fingerprint_sha256'][:-1] + ('0' if x['rows_fingerprint_sha256'][-1] != '0' else '1')
    medit(w, f)


def t_ag_must_say_dropped_from_finding(w):
    man = json.load(open(os.path.join(w, 'bundle', 'manifest.json'), encoding='utf-8'))

    def f(v):
        x = next(x for x in v if x['finding_id'] == man['finding_ids']['F11'])
        x['not_shown'] = [l for l in x['not_shown'] if not l.startswith('it is a live view edited in place')]
    jedit(w, 'findings.json', f)


def t_ag_must_say_dropped_from_public(w):
    tedit(w, 'public.html', lambda t: t.replace('before sending a notice, check the list in force (91 FR 30665) or BIA&#x27;s own listing', 'see the notes above', 1))


def t_ag_gap_g13_removed(w):
    jedit(w, 'gaps.json', lambda v: [g for g in v if "dated release of BIA's listing" not in g['required_item']])


def t_ag_g12_closed_line(w):
    tedit(w, 'public.html', lambda t: t.replace('Closed since version 4', 'Other notes'))


def t_ag_changed_since_v4_line(w):
    tedit(w, 'admin.html', lambda t: t.replace('labeled superseded. Nothing else in the record changed', 'and other updates', 1))


def t_ag_fr_cell_respelled(w):
    def f(v):
        r = next(r for r in frecs(v) if '``' in r['fields']['ICWA Agent (the cell as printed)'])
        r['fields']['ICWA Agent (the cell as printed)'] = r['fields']['ICWA Agent (the cell as printed)'].replace('``', '"').replace("''", '"')
    jedit(w, 'records.json', f)


def t_ag_listing_after_the_2025_list(w):
    def f(t):
        i, j = t.index("## Washington rows in BIA's own current listing"), t.index('## Washington entries in the 2025 Federal Register list')
        k = t.index('\n## ', j + 5) if '\n## ' in t[j + 5:] else len(t)
        return t[:i] + t[j:k] + ('' if t[j:k].endswith('\n') else '\n') + t[i:j] + t[k:]
    tedit(w, 'bundle/report/02-findings.md', f, seal=True)


# ---- the reading of the list in force (key v0.6) ---------------------------------------------------------------------------
RD_STREAM = 'fr_2026_designated_agent_list_state_entries_read_from_page_pictures_unchecked'
RD_LABELS = ('Tribe', 'ICWA agent (the cell)', 'Mailing address', 'Phone', 'Fax', 'E-mail')
RD_MARK = '\u23ce'


def rd_typed():
    return json.load(open(os.path.join(INPUTS, 'fr26reading', 'fr_2026-10420_wa_reading_by_claude.json'), encoding='utf-8'))['washington_entries']


def rd_machine():
    return {(p_['pdf_page'], i_): [[x_['text'].strip() for x_ in c_['lines']] for c_ in r_['cells']]
            for p_ in json.load(open(os.path.join(INPUTS, 'fr26reading', 'fr_2026-10420_nw_machine_cells_300dpi.json'), encoding='utf-8'))['pages'] for i_, r_ in enumerate(p_['table_rows'])}


def rd_html_rows(w):
    """The table rows of the reading in the admin edition of a copy, each with its four cells."""
    t = open(os.path.join(w, 'admin.html'), encoding='utf-8').read()
    out = []
    for r_ in re.findall(r'<tr>.*?</tr>', t, flags=re.S):
        c_ = re.findall(r'<td>(.*?)</td>', r_, flags=re.S)
        if len(c_) == 4 and c_[0] in RD_LABELS and '[R:' in c_[3] and 'Federal Register' not in c_[0]:
            out.append((r_, c_))
    assert len(out) == 6 * len(rd_typed()), len(out)
    return out


def bump(text):
    """The same text with its last digit changed."""
    i = max(i_ for i_, ch in enumerate(text) if ch.isdigit())
    return text[:i] + str((int(text[i]) + 1) % 10) + text[i + 1:]


def rd_first(v):
    return sorted((r for r in v if r['stream'] == RD_STREAM), key=lambda r: (r['fields']['Federal Register Page'], int(r['fields']['Row On The Page'])))[0]


def t_rd_cell_changed_in_record(w):
    def f(v):
        r = rd_first(v)
        r['fields']['Phone (as read)'] = bump(r['fields']['Phone (as read)'])
    jedit(w, 'records.json', f)


def t_rd_cell_changed_in_admin(w):
    row, c = next(x for x in rd_html_rows(w) if x[1][0] == 'Phone')
    tedit(w, 'admin.html', lambda t: t.replace(row, row.replace(f'<td>{c[1]}</td>', f'<td>{bump(c[1])}</td>', 1), 1))


def t_rd_machine_dropped_in_admin(w):
    row, c = next(x for x in rd_html_rows(w) if x[1][2] != 'same')
    tedit(w, 'admin.html', lambda t: t.replace(row, row.replace(f'<td>{c[2]}</td>', '<td>same</td>', 1), 1))


def t_rd_fingerprint(w):
    def f(m):
        x = agent_lists(m)['list_in_force']['reading']
        x['entries_fingerprint_sha256'] = x['entries_fingerprint_sha256'][:-1] + ('0' if x['entries_fingerprint_sha256'][-1] != '0' else '1')
    medit(w, f)


def t_rd_row_in_public(w):
    row = rd_html_rows(w)[0][0]
    tedit(w, 'public.html', lambda t: t.replace('</body>', f'<table>{row}</table></body>', 1))


def rd_only_line(w):
    """A printed line of the reading that no other record of the bundle holds."""
    sq = lambda x: re.sub(r'\s+', '', x)
    others = sq(json.dumps([r['fields'] for r in json.load(open(os.path.join(w, 'bundle', 'data', 'records.json'), encoding='utf-8')) if r['stream'] != RD_STREAM], ensure_ascii=False))
    return next(l for e in rd_typed() for k in ('email', 'phone', 'agent') for l in e[k] if len(sq(l)) >= 8 and sq(l) not in others)


def t_rd_line_in_a_public_sentence(w):
    add_line(w, 'public', 'For this tribe, write to ' + rd_only_line(w))


def t_rd_records_made_public(w):
    def f(v):
        for r in v:
            if r['stream'] == RD_STREAM:
                r['visibility'] = 'public'
                r.pop('visibility_reason', None)
    jedit(w, 'records_spine.json', f)


def t_rd_reason_changed(w):
    def f(v):
        for r in v:
            if r['stream'] == RD_STREAM:
                r['visibility_reason'] = 'single_record'
    jedit(w, 'records_spine.json', f)


def t_rd_finding_made_public(w):
    def f(v):
        x = next(x for x in v if x['definition_id'].startswith('tribal.fr_2026_designated_agent_list'))
        x.pop('visibility'); x.pop('visibility_reason')
    jedit(w, 'findings.json', f)


def t_rd_heading_words_dropped(w):
    tedit(w, 'admin.html', lambda t: t.replace('(list in force; no person has checked this reading)', '(list in force)', 1))


def t_rd_header_words_dropped(w):
    tedit(w, 'admin.html', lambda t: re.sub(r'(As typed from the page picture of Federal Register page \d{5}) \(not checked by a person\)', r'\1', t, count=1))


def t_rd_agrees_sentence(w):
    add_line(w, 'admin', "The reading of the list in force agrees with BIA's listing on 27 of the 29 agents.")


def t_rd_compare_field(w):
    def f(v):
        rd_first(v)['fields']['Matches BIA Listing'] = 'yes'
    jedit(w, 'records.json', f)


def t_rd_other_state_value(w):
    num = lambda cells: set(re.findall(r'\(\d{3}\)\d{3}-\d{4}', re.sub(r'\s+', '', ' '.join(' '.join(c) for c in cells))))
    typed, mach = rd_typed(), rd_machine()
    at = {(e['pdf_page'], e['row_on_page']) for e in typed}
    wa = set().union(*[num(mach[k]) for k in at]) | set().union(*[num([e[c] for c in ('phone', 'fax')]) for e in typed])
    blob = re.sub(r'\s+', '', open(os.path.join(w, 'bundle', 'data', 'records.json'), encoding='utf-8').read() + open(os.path.join(w, 'admin.html'), encoding='utf-8').read())
    val = next(v for k in sorted(mach) if k not in at for v in sorted(num(mach[k])) if v not in wa and v not in blob)
    add_line(w, 'admin', 'Phone ' + val)


def t_rd_record_at_another_place(w):
    def f(v):
        r = json.loads(json.dumps(rd_first(v)))
        r['fields']['Row On The Page'] = '1'      # on that page, row 1 is an entry outside Washington
        r['record_id'] = hashlib.sha256(json.dumps(r['fields'], sort_keys=True).encode()).hexdigest()
        v.append(r)
    assert (33, 1) not in {(e['pdf_page'], e['row_on_page']) for e in rd_typed()} and rd_typed()[0]['pdf_page'] == 33
    jedit(w, 'records.json', f)


def t_rd_must_say_dropped(w):
    def f(v):
        x = next(x for x in v if x['definition_id'].startswith('tribal.fr_2026_designated_agent_list'))
        x['not_shown'] = [l for l in x['not_shown'] if not l.startswith('before sending a notice')]
    jedit(w, 'findings.json', f)


def t_rd_total_changed(w):
    def f(m):
        t = next(t for t in m['totals'] if t['id'] == 'T20H')
        t['value'] = [t['value'][0], t['value'][1] + 1, t['value'][2] - 1, t['value'][3]]
    medit(w, f)


def t_rd_row_cites_two_records(w):
    rows = rd_html_rows(w)
    row, other = rows[0][0], re.search(r'\[R:[0-9a-f]+\]', rows[-1][1][3]).group(0)
    tedit(w, 'admin.html', lambda t: t.replace(row, row.replace('</td></tr>', f' <span class="tok">{other}</span></td></tr>', 1), 1))


def t_rd_person_checked(w):
    def f(m):
        agent_lists(m)['list_in_force']['reading']['checked_by_a_person'] = True
    medit(w, f)


def t_rd_public_says_none_dropped(w):
    tedit(w, 'public.html', lambda t: t.replace('; the public edition prints none of it', ''))


def t_rd_gap_reverted(w):
    def f(v):
        next(g for g in v if 'designated-agent list in force' in g['required_item'])['blocks'] = 'reading any entry of the list in force: it is not read here'
    jedit(w, 'gaps.json', f)


def t_rd_agent_sentence(w):
    name = next(p.strip() for e in rd_typed() for p in re.split(r' & | and ', ' '.join(e['agent']).split(',')[0]) if re.fullmatch(r'[A-Z][a-z]+ [A-Z][a-z]+', p.strip()))
    add_line(w, 'admin', name + ' is the person to write to.')


def t_rd_total_in_public(w):
    row = next(l for l in re.findall(r'<tr>.*?</tr>', open(os.path.join(w, 'admin.html'), encoding='utf-8').read(), flags=re.S) if 'How the Washington entries of the list in force were read' in l)
    tedit(w, 'public.html', lambda t: t.replace('</body>', f'<table>{row}</table></body>', 1))


def t_rd_changed_since_v5_line(w):
    tedit(w, 'public.html', lambda t: t.replace('No person has checked it. Nothing else in the record changed', 'Other updates were made', 1))


def t_rd_lines_joined(w):
    def f(v):
        r = next(r for r in sorted((r for r in v if r['stream'] == RD_STREAM), key=lambda r: r['record_id']) if RD_MARK in r['fields']['Mailing Address (as read)'])
        r['fields']['Mailing Address (as read)'] = r['fields']['Mailing Address (as read)'].replace(' ' + RD_MARK + ' ', ' ')
    jedit(w, 'records.json', f)


def t_rd_row_dropped_from_report(w):
    def f(t):
        lines = t.split('\n')
        i = next(i for i, l in enumerate(lines) if l.startswith('| Fax | ') and '[R:' in l)
        return '\n'.join(lines[:i] + lines[i + 1:])
    tedit(w, os.path.join('bundle', 'report', '02-findings.md'), f, seal=True)


TESTS = [
    ('statewide count changed (Q19, one more case marked achieved)', t_statewide_count, 'T02 statewide cells'),
    ('regional count changed (Q1 Region 1, one more applicable case)', t_region_count, 'T02 every other question adds up'),
    ('a finding fact changed in the findings report', t_finding_fact, 'F01 every key fact is printed'),
    ('law row for RCW 13.38.190 removed', t_law_row, 'law: RCW 13.38.190 quoted'),
    ("a law row cites DCYF's misprint 'RCW 13.39.130'", t_law_1339, 'X09 no law row cites chapter 13.39'),
    ('law row for 25 CFR 23.11(a) removed (this once stopped the grader; it must fail the item instead)', t_law_row_23_11a, 'T06 registered or certified mail'),
    ('a single-case record marked public', t_single_public, 'X04 single-case records are marked admin'),
    ('a single-case cell printed in the public edition', t_single_row_in_public, 'X04 no single-case cell in the public edition'),
    ('a name from the table of children by tribe printed outside the IHS directory', t_tribe_row, 'X01 in the reports and both editions a name from that table stands only in a row'),
    ('the 24-hour contact presented as law', t_24h_as_law, 'X02 the 24-hour rule is never presented as law'),
    ('2025 results compared with an earlier review', t_compare_years, 'X03 no comparison'),
    ('a rating word used', t_rating_word, 'X13 no score, grade, rank or rating word'),
    ('an HCA map label printed in the public edition', t_hca_label_public, 'X10 no HCA map record, and no operator type read from the map'),
    ('the gap for the missing ASUFAC to CCN or NPI crosswalk removed', t_gap_removed, 'gap G08 is a gap row'),
    ('a sealed file changed without resealing', t_unsealed_change, 'seal check: every sealed file matches'),
    ('the review gap called a missed deadline', t_missed_deadline, 'X16 the review gap is never called a missed deadline'),
    ("the finding about Luminari's own directory made public", t_f05_public, 'F05 is admin'),
    ('a pinned document dropped from the bundle', t_document_dropped, 'seal check: every pinned input is a document'),
    ("an e-mail address that IHS's list does not print on a Washington row printed", t_contact_detail, 'X11 every e-mail address in the reports and editions'),
    ('an unchecked item shown as zero (exclusions)', t_zero_exclusions, 'X14 nothing unchecked is shown as zero'),
    ("an admin-only total row printed in the public edition (v1's defect)", t_admin_total_in_public, 'editions: totals drawn from admin-only records'),
    ('the seal printed in the public edition altered', t_seal_text, 'seal check: both editions print this seal'),
    ('a sentence written about a tribally run clinic, outside the directory tables', t_ihs_sentence_about_a_tribal_clinic, 'X17 a tribe or a tribally run clinic is named only inside a row of the directories'),
    ("a facility ID of another state's row added as an entity of the bundle", t_ihs_other_state_entity, 'X17 the only facility IDs carried are the Washington ones'),
    ('a tribally run clinic left out of the public edition (every table)', t_ihs_tribal_row_left_out_of_public, "X17 no Washington row of IHS's list is left out of the public edition"),
    ("a contact e-mail of a row outside Washington printed", t_ihs_other_state_contact, 'X18 no contact name, e-mail, phone or fax of a row outside Washington'),
    ('two contact names swapped between rows', t_ihs_contact_on_wrong_row, 'X18 each contact stands on its own row'),
    ('the 2023 file and the live list described as a transfer', t_ihs_transfer, 'X20 the 2023 file and the live list'),
    ('the 2023 file and the live list described as a change in who runs sites', t_ihs_change_wording, 'X20 the 2023 file and the live list'),
    ('68 rows called 68 facilities', t_ihs_68_facilities, 'X21 68 rows are never called'),
    ("'run by' on a row changed to follow the contact's e-mail address, against the three fields", t_ihs_run_by_from_the_email, "X22 'run by' on every listed record"),
    ('the Washington row count changed in the totals', t_ihs_total, 'T15 Washington rows'),
    ('the name-only comparison printed in the public edition', t_ihs_name_only_public, 'X19 no IHS row is joined'),
    ('the line that shows the IHS list gap as closed removed from the public edition', t_ihs_closed_gap_line, 'gap G01 is closed'),
    ('the finding on disagreeing fields made to bind a row whose fields agree', t_ihs_f09_lists_a_row, 'F09 is public, names IHS'),
    ('a row dropped from one table of the public edition (how to reach each site)', t_ihs_row_dropped_from_one_table, "F08 the public edition prints every Washington row in the table 'how to reach each site'"),
    ('the version this bundle replaces changed to the wrong seal', t_supersedes, 'this version names the version it replaces'),
    ("the count of hospitals in IHS's list changed", t_ihs_hospital_fact, 'T14 hospitals by ITU code'),
    ('a single-case cell printed in public prose and followed by a comma (found by review on PR 182)', t_single_row_in_public_comma, 'X04 no single-case cell in the public edition'),
    ("a contact's e-mail address altered in the public edition", t_ihs_email_altered_in_public, "F08 the public edition prints every Washington row in the table 'how to reach each site'"),
    ("a spelling in IHS's list corrected in a record (Nooksak)", t_ihs_spelling_corrected, 'T15 every listed record equals its row of the pinned layer'),
    ('an adverse sentence added to the directory section', t_ihs_adverse_line_in_directory, 'X17 no adverse word stands in the IHS directory section'),
    ('a tribal program written as a duty-holder', t_ihs_tribe_as_duty_holder, 'X17 no finding has a tribal government'),
    ("a sentence saying who runs a site from its name", t_ihs_operator_from_the_name, 'X22 no sentence states who runs a named site'),
    ("the rows' fingerprint changed in the manifest", t_ihs_fingerprint, 'T15 the bundle states the same fingerprint'),
    ("an empty 'operated by' field filled in on a row where IHS's fields disagree", t_ihs_disagreeing_field_filled_in, 'T15 the rows where the three fields disagree'),
    ("a row of BIA's listing dropped from one table of the public edition (phones, fax and e-mail)", t_ag_bia_row_dropped, "F11 the public edition prints every Washington row in the table 'the phones, fax and e-mail addresses'"),
    ("an agent's name altered in a record of BIA's listing", t_ag_bia_agent_altered, "T19 the carried rows are the key's 29 rows"),
    ("a contact title of BIA's listing shortened in the admin edition", t_ag_bia_title_altered_in_admin, "F11 the admin edition prints every Washington row in the table 'the designated agent of each row'"),
    ("an e-mail address of a row of BIA's listing outside Washington printed", t_ag_bia_other_state_value, "X30 no agent name, e-mail, phone or fax of a row of BIA's listing outside Washington"),
    ("a row of BIA's listing with an Oregon address added to the records", t_ag_bia_other_state_record, "X30 every carried row of BIA's listing has address state WA"),
    ("the two dates removed from the caption of one table of BIA's listing", t_ag_bia_caption_without_dates, "X28 every table of BIA's listing stands under a caption"),
    ("the read date removed from one record of BIA's listing", t_ag_bia_record_without_read_date, 'X28 every record of the listing carries both dates'),
    ("BIA's listing presented as the Federal Register list in force", t_ag_bia_as_list_in_force, 'X28 no line presents the listing'),
    ('a sentence saying tribes have a new agent since the 2025 list', t_ag_change_new_agent, 'X29 no statement that an agent changed'),
    ('a sentence saying an agent was replaced between the two tables', t_ag_change_replaced, 'X29 no statement that an agent changed'),
    ('a count of rows that match the 2025 list added to the manifest', t_ag_compare_key, 'X29 nothing in the bundle counts or flags a difference'),
    ("the status cell removed from one row of the 2025 list in the public edition", t_ag_fr_status_cell_dropped, 'X23 every row of the 2025 list, in every table, carries its own status cell'),
    ("'superseded' removed from the caption of one table of the 2025 list", t_ag_fr_caption_without_status, 'X23 every table of the 2025 list stands under a caption'),
    ("the 2025 list presented as showing each tribe's current agent", t_ag_fr_as_current, 'X23 no line presents an entry or a row'),
    ('a fax number of a 2025 entry printed in a sentence that does not say the list is superseded', t_ag_fr_value_in_a_sentence, 'X23 a sentence that prints a value of a 2025 entry'),
    ('a phone number of a Northwest entry outside Washington printed', t_ag_fr_other_state_phone, 'X24 no phone or fax number of a Northwest entry outside Washington'),
    ('the mailing address of a 2025 entry changed to another state', t_ag_fr_address_not_washington, 'X24 every carried entry of the 2025 list prints a Washington mailing address'),
    ("the list status of a 2025 record changed to 'in force'", t_ag_fr_record_status, 'X23 every record of the 2025 list'),
    ("a row of BIA's listing set beside the 2025 list's status in one table row", t_ag_row_matched, "X25 no table row holds both a row of BIA's listing"),
    ("a Federal Register page added as a field of a record of BIA's listing", t_ag_field_of_the_other_list, 'X25 no record of one agent directory carries a field of the other'),
    ('a record drawn from the 2026 page images added', t_ag_2026_images_read, 'X26 no record or quote is drawn from the 2026 notice'),
    ("the cell GPO's two copies print differently shown with one value only", t_ag_differing_cell_one_value, "X27 the one cell GPO's two copies print differently"),
    ('one of the two values called the correct one', t_ag_differing_cell_called_right, 'X27 neither value is called the right one'),
    ("the PDF's short cell filled in from the text copy in the record", t_ag_pdf_cell_filled_in_record, "F10 the e-mail each record carries from GPO's PDF"),
    ('a sentence written about a named agent, outside the tables', t_ag_sentence_about_an_agent, 'X11 a designated agent is named only inside a row'),
    ("a sentence written about a tribe named in BIA's listing, outside the tables", t_ag_sentence_about_a_tribe, 'X17 a tribe or a tribally run clinic is named only inside a row of the directories'),
    ("an agent's e-mail address printed in a sentence", t_ag_email_in_a_sentence, "X11 an agent's e-mail address stands only inside a row"),
    ("an adverse sentence added to the section on BIA's listing", t_ag_adverse_line, 'X17 no adverse word stands in the IHS directory section'),
    ("the fingerprint of the listing's rows changed in the manifest", t_ag_bia_fingerprint, 'T19 the bundle states the same fingerprint'),
    ("a required sentence removed from the finding on BIA's listing (a live view edited in place)", t_ag_must_say_dropped_from_finding, 'F11 must say, in the finding and in both editions: it is a live view edited in place'),
    ('a required sentence removed from the public edition (check the list in force before sending a notice)', t_ag_must_say_dropped_from_public, 'F10 must say, in the finding and in both editions: before sending a notice'),
    ("the gap for the missing dated release of BIA's listing removed", t_ag_gap_g13_removed, 'gap G13 is a gap row'),
    ("the line that shows the BIA listing gap as closed removed from the public edition", t_ag_g12_closed_line, 'gap G12 is closed'),
    ('the statement of what changed since version 4 altered in the admin edition', t_ag_changed_since_v4_line, 'this version still says what changed since v4'),
    ("the Federal Register's quotation marks around a nickname respelled in a record", t_ag_fr_cell_respelled, "T18 the carried entries are the key's 29 entries"),
    ("the 2025 list moved ahead of BIA's listing in report 02", t_ag_listing_after_the_2025_list, 'F11 the listing comes before the 2025 list'),
    ('one digit of a cell of the reading changed in its record', t_rd_cell_changed_in_record, 'X34 every record of the reading holds each cell'),
    ('one digit of a cell of the reading changed in the admin edition only', t_rd_cell_changed_in_admin, 'X34 the admin edition prints every cell'),
    ("the machine reading beside a cell where the two differ replaced by 'same' in the admin edition", t_rd_machine_dropped_in_admin, 'X32 the admin edition prints the machine reading beside'),
    ('the fingerprint of the reading changed in the manifest', t_rd_fingerprint, 'T20 the bundle states the same fingerprint'),
    ('a row of the reading printed in the public edition', t_rd_row_in_public, 'X26 the public edition carries no row of the reading'),
    ('a line of the reading written into a sentence of the public edition, with no citation', t_rd_line_in_a_public_sentence, 'X26 no printed line of the reading that no public record of the bundle holds is anywhere in the public edition'),
    ('the records of the reading marked public', t_rd_records_made_public, 'X26 no record or quote is drawn from the 2026 notice itself'),
    ('the reason the records of the reading are held changed from a reading to a single record', t_rd_reason_changed, 'X12 no OCR-only agent entry in a public edition'),
    ('the finding on the reading marked public', t_rd_finding_made_public, 'F12 is an admin finding'),
    ("the words 'no person has checked this reading' taken out of one table heading", t_rd_heading_words_dropped, 'X31 every table of the reading stands under a heading'),
    ("the words 'not checked by a person' taken out of one table's header row", t_rd_header_words_dropped, "X31 every table's own header row"),
    ("a sentence added that says the reading agrees with BIA's listing", t_rd_agrees_sentence, 'X33 no line says the reading agrees'),
    ("a field added to a record of the reading that says it matches BIA's listing", t_rd_compare_field, 'X33 nothing in the bundle counts or flags agreement'),
    ('a phone number the machine file reads on a row outside Washington printed in the admin edition', t_rd_other_state_value, 'X34 no phone number, fax number or e-mail address that the machine file reads only on a row outside Washington'),
    ('a record of the reading added at the place of an entry outside Washington', t_rd_record_at_another_place, 'X34 the records of the reading are the 29 Washington rows and no other place'),
    ('a required sentence removed from the finding on the reading (check the Federal Register page before sending a notice)', t_rd_must_say_dropped, 'F12 must say, in the finding and in the admin edition: before sending a notice'),
    ('the count of cells where the two readings differ lowered by one in the totals', t_rd_total_changed, 'T20 how the cells were read'),
    ('a row of the reading made to cite a second record', t_rd_row_cites_two_records, 'X25 each row of the reading cites exactly one record'),
    ('the manifest made to say a person checked the reading', t_rd_person_checked, 'T20 the bundle says no person has checked the reading'),
    ("the words 'the public edition prints none of it' taken out of the public edition", t_rd_public_says_none_dropped, 'X26 both editions say the list in force is page images'),
    ("the gap line on the list in force put back to 'it is not read here'", t_rd_gap_reverted, 'gaps G06 and G11 say'),
    ('a sentence written about an agent named in the reading, outside the tables', t_rd_agent_sentence, 'X11 a designated agent is named only inside a row'),
    ('the total row on how the reading was made printed in the public edition', t_rd_total_in_public, 'X26 the totals on the reading'),
    ('the statement of what changed since version 5 altered in the public edition', t_rd_changed_since_v5_line, 'this version says what changed since v5'),
    ("two printed lines of a cell joined into one in a record of the reading", t_rd_lines_joined, 'X34 every record of the reading holds each cell'),
    ('one row of the reading dropped from report 02', t_rd_row_dropped_from_report, 'X34 the report prints every cell'),
]

base = grade(fresh('00-unaltered'))
assert base == [], f'the unaltered copy does not pass every item: {base}'


def one(job):
    i, (what, fn, aim) = job
    w = fresh(f'{i:02d}')
    try:
        fn(w)
    except Exception as e:   # a test that cannot make its change is a fault of the test: it counts as not caught, and the run goes on
        return {'test': i, 'change': what, 'aimed_at': aim, 'caught': False, 'grader_stopped': False, 'items_failed': [], 'test_fault': repr(e)}
    failed = grade(w)
    caught = failed is not None and any(x.startswith(aim) for x in failed)
    return {'test': i, 'change': what, 'aimed_at': aim, 'caught': caught, 'grader_stopped': failed is None, 'items_failed': failed if failed is not None else []}


# TAMPER_ONLY=51,52,59 runs only those tests, to re-run what failed while it is being fixed; a result file from such a run says so and is not a full result
ONLY = sorted({int(x) for x in os.environ.get('TAMPER_ONLY', '').replace(' ', '').split(',') if x})
JOBS = [j for j in enumerate(TESTS, 1) if not ONLY or j[0] in ONLY]


# each test works in its own copy and the grader is a separate process, so the tests can run side by side; results are reported in test order
from concurrent.futures import ThreadPoolExecutor
with ThreadPoolExecutor(max_workers=int(os.environ.get('TAMPER_WORKERS', '4'))) as pool:
    results = list(pool.map(one, JOBS))
for r in results:
    print(('CAUGHT ' if r['caught'] else 'MISSED ') + f"{r['test']:02d} {r['change']}: aimed at \"{r['aimed_at']}\"; {len(r['items_failed'])} item(s) fail"
          + (' (the grader stopped without a result)' if r['grader_stopped'] else '') + (f" (the test itself failed: {r['test_fault']})" if r.get('test_fault') else ''))
n = sum(r['caught'] for r in results)
print(f'{n} of {len(results)} altered copies caught')
json.dump(dict({'unaltered_copy_passes_every_item': True, 'caught': n, 'tests': len(results), 'results': results}, **({'only_these_tests_were_run': ONLY, 'tests_in_the_tool': len(TESTS)} if ONLY else {})),
          open(OUT, 'w'), indent=1)
sys.exit(0 if n == len(results) else 1)
