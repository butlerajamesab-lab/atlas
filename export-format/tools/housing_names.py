"""The names layer of the housing bundles (build_housing_bundle.py 0.8.0, 2026-12-21).

Why (Alexander, 2026-12-21 09:13 UTC, for every lane): "in order to be able to correctly connect the integration of across the
vectors, we have to have all the involved people, i.e. the owners, the board members. In order to see the full picture, you have
to have all the names. We're not hiding the people's names who are already called out in the government documentation."

Builders up to 0.7.0 held back system-side names by their own choices. This module carries them, as each record writes them:
the individual HUD lists as or beside an owner or a management agent, individuals HUD excluded (by SAM Number), the
cross-reference and comment text of HUD-excluded firms, and the first-listed defendant the organization rule does not read as an
organization in a case the United States brought under the Fair Housing Act (admin edition). A state profile adds its own (Washington: King County deed parties and tax
account attention lines, Seattle's registered property contacts). Tenants, residents, complainants, applicants and reporters are
never named, here or anywhere in the bundle.

The layer is on only when the inputs manifest holds the rule document (RULE_DOC): his words and the rules, as a pinned document
the bundle cites. A build without it writes every data file and report as 0.7.0 wrote them. No name of a person is written in this
file: names live in the sealed records and the editions made from them.
"""
import collections, re, types

from bundle_core import BuildError, S

RULE_DOC = 'rules/housing-names-rule-2026-12-21.md'
DOC = ('namesrule', RULE_DOC, 'decision_record', 'lane')
TRUST_WORDS = {'TRUST', 'TRUSTEE', 'TRUSTEES', 'TTEE', 'TTEES'}
ESTATE_WORDS = {'ESTATE'}
# The marker screen: an excluded individual's row is held back and counted when its own text marks a tenant or a person receiving assistance.
MARK = re.compile(r'\b(tenants?|residents?|section\s*8|vouchers?|public housing|assisted household|program participants?|applicants?|assistance recipients?|'
                  r'recipients? of (housing )?assistance|beneficiar(y|ies))\b', re.I)
MARK_COLS = ('Additional Comments', 'Cross-Reference', 'Exclusion Type', 'Exclusion Program')
IND_COLS = ['SAM Number', 'Classification', 'Name', 'Prefix', 'First', 'Middle', 'Last', 'Suffix', 'City', 'State / Province', 'Country', 'Excluding Agency',
            'Exclusion Program', 'Exclusion Type', 'CT Code', 'Active Date', 'Termination Date', 'Record Status', 'Creation_Date', 'Cross-Reference',
            'Additional Comments']
NOTE_COLS = ['SAM Number', 'Cross-Reference', 'Additional Comments']
SIDES = (('owner', 'owner_participant_id', 'owner_individual_full_name', 'owner_individual_title_text', 'owner_organization_name'),
         ('management_agent', 'mgmt_agent_participant_id', 'mgmt_agent_full_name', 'mgmt_agent_indv_title_text', 'mgmt_agent_org_name'))
SLIM_EXCLUDE = ()   # the federal streams add few entities; a profile names its own (Washington: deed parties and name groups)
# Found from the first build (key v0.8): an organization rule reads a name's words and nothing else, so a name it does not read as an organization is not
# thereby shown to be a person (a state agency or a nonprofit written with none of the rule's words is refused too). The kind is named for what it is.
KIND_OTHER = 'person_or_unrecognized_organization'
KIND_LINE = ("The organization rules read the words of a name and nothing else. A name a rule does not read as an organization is a person, a trust, an "
             "estate, or an organization whose name has none of the rule's words; no party is called a person on the rule alone.")
GAP_KIND = ("Whether a named party is a person: the organization rules read a name's words only, so an organization whose name has none of those words is "
            "carried with the people, under the kind person_or_unrecognized_organization")
RULES = {
    'who_is_named': ("A system-side person a government record names is named, as the record writes the name. Never named, counts only: tenants, residents, "
                     "complainants, applicants and reporters. Before a government-published name is held back, the record itself must show the person is on the "
                     "harmed side or not on the system side; a possibility is not a reason."),
    'hud_individual': ("owner side: owner_individual_full_name with owner_participant_id, owner_individual_title_text and owner_organization_name; agent side: "
                       "mgmt_agent_full_name with mgmt_agent_participant_id, mgmt_agent_indv_title_text and mgmt_agent_org_name. One record per side, participant "
                       "ID and name (exact-name rule). Left out: address, phone, fax and email."),
    'excluded_individual': ("every row of the SAM extract whose Excluding Agency is HUD, Classification is Individual and State / Province is the state, named by SAM "
                            "Number with the columns the stream lists. Left out: Address 1 to 4, Zip Code, Unique Entity ID, CAGE and NPI. The state is the address "
                            "on the exclusion record, not where any conduct took place."),
    'marker_screen': ("a HUD individual row is held back and counted when its " + ', '.join(MARK_COLS[:-1]) + ' or ' + MARK_COLS[-1]
                      + " text matches, ignoring case: " + MARK.pattern),
    'excluded_firm_notes': "the Cross-Reference and Additional Comments text of a HUD-excluded firm or special entity with an address in the state, as listed",
    'court_named': ("a first-listed defendant the court organization rule refuses is named only where JURIS is 1; the first plaintiff reads United States (after "
                    "the court name key, with every character other than A-Z, 0-9 and & made a space, it is US, U S, U S A or USA, begins with USA or U S A "
                    "followed by a space, or contains UNITED STATES); and SECTION is a number from 3601 to 3631. Kept to the admin edition: each rests on one row "
                    "of the court file. A first-listed plaintiff the rule refuses is never named, and no case title is kept."),
    'kind_is_the_rules_reading': KIND_LINE + " The kind of a party the rules do not read as an organization, a trust or an estate is " + KIND_OTHER + ".",
    'name_is_not_identity': ("names are carried as the record writes them; the same name on two records is shared text, never a shown person. No file carries an ID "
                             "for a person, and this version matches no person in one file to a person in another."),
}
GAP_OFFICERS = ("Board members, officers and governors of owner organizations: in no file held (IRS Form 990 Part VII and SAM.gov's entity registrations are "
                "reachable and not yet pulled; no state business registry is held)")
GAP_PHA = "Housing authority directors and commissioners: HUD's housing authority files give a phone number and an email address, no name"
GAP_MATCH = ("People named in one file are not matched to people named in another: the files write names in different orders and no file carries a person ID")

one = lambda s: ' '.join(str(s or '').split())
n_ = lambda v: f'{v:,}'


def on(M):
    return RULE_DOC in M


def kind(party, is_org):
    """organization (the caller's organization rule), else trust (a token TRUST, TRUSTEE, TRUSTEES, TTEE or TTEES), else estate (a token ESTATE), else
    person_or_unrecognized_organization (KIND_OTHER: the rule reads words, it does not show a person). Tokens are the party text upper-cased with every character other than A-Z, 0-9 and & made a space."""
    if is_org(party):
        return 'organization'
    t = set(re.sub(r'[^A-Z0-9&]', ' ', party.upper()).split())
    return 'trust' if t & TRUST_WORDS else 'estate' if t & ESTATE_WORDS else KIND_OTHER


def reads_united_states(court_key_text):
    j = ' '.join(re.sub(r'[^A-Z0-9&]', ' ', court_key_text).split())
    return j in {'US', 'U S', 'U S A', 'USA'} or j.startswith('USA ') or j.startswith('U S A ') or 'UNITED STATES' in j


def person_name(r):
    """An excluded individual's name as SAM lists it: the Name column, or where it is blank the Prefix, First, Middle, Last and Suffix columns in that order."""
    return one(r['Name']) or ' '.join(x for x in (one(r[c]) for c in ('Prefix', 'First', 'Middle', 'Last', 'Suffix')) if x)


def idsort(x):
    return (0, int(x), '') if x.isdigit() else (1, 0, x)


# ── records ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def records(C):
    """The federal names records. C.fed carries what the builder read: st_props, REL_MF; ex_hud_st, REL_SAM (with the exclusion extract); fjc_rows,
    case_rec, court_key, court_is_org, REL_FJC (with the court file)."""
    b, X = C.b, C.fed
    N = C.names = types.SimpleNamespace(hud={}, hud_rec={}, sam_rec={}, note_rec={}, court_rec={}, sam=None, court=None)

    # HUD: the individual listed as or beside an owner or a management agent
    for side, cpid, cfull, ctitle, corg in SIDES:
        w = [p for p in C.st_props if one(p[cfull])]
        nopid = [p for p in w if not p[cpid]]
        if nopid:
            raise BuildError(f"{len(nopid)} HUD {side} individuals have no participant ID: the stream is keyed by HUD's participant ID, so this needs a stated reading")
        grp = collections.defaultdict(list)
        for p in w:
            grp[(p[cpid], C.name_key(one(p[cfull])))].append(p)
        for pid, nk in sorted(grp, key=lambda k: (idsort(k[0]), k[1])):
            ps = grp[(pid, nk)]
            names = sorted({one(p[cfull]) for p in ps})
            f = {'participant_id': pid, 'side': side, 'individual_names_as_listed': names,
                 'individual_titles_as_listed': sorted({one(p[ctitle]) for p in ps} - {''}),
                 'organization_names_listed_beside_it': sorted({one(p[corg]) for p in ps} - {''}),
                 'hud_property_ids': sorted({p['property_id'] for p in ps}, key=int)}
            N.hud_rec[(side, pid, nk)] = b.record('hud_participant_individual', X.REL_MF, 'hud_participant:' + pid, 'hud_participant_id', names[0], f, 'mfprops')
        N.hud[side] = {'properties_with_an_individual': len(w), 'of_which_beside_an_organization': sum(1 for p in w if one(p[corg])),
                       'of_which_individual_only': sum(1 for p in w if not one(p[corg])), 'with_a_title': sum(1 for p in w if one(p[ctitle])),
                       'without_a_participant_id': 0, 'distinct_participant_and_name': len(grp)}
    if N.hud_rec:
        b.columns_kept['hud_participant_individual'] = (
            "one record per side (owner or management agent), HUD participant ID and individual name. Kept: the participant ID, the side, the individual's full "
            "name and title as HUD lists them, the organization name HUD lists beside it where there is one, and the HUD property IDs. Left out: first, middle "
            "and last name columns (the full name is kept), street address, city, ZIP, phone, fax and email.")

    # SAM.gov: individuals HUD excluded, by SAM Number; and the note text of HUD-excluded firms
    if X.HAS_SAM:
        own_text = lambda r: ' '.join((r.get(c) or '') for c in MARK_COLS)
        ind = sorted((r for r in X.ex_hud_st if r['Classification'] == 'Individual'), key=lambda r: r['SAM Number'])
        firms = sorted((r for r in X.ex_hud_st if r['Classification'] != 'Individual'), key=lambda r: r['SAM Number'])
        held = 0
        for r in ind:
            sn = r['SAM Number']
            if not sn.strip() or sn != sn.strip():
                raise BuildError('an excluded individual has no SAM Number, or one with outer spaces: the stream is keyed by SAM Number')
            if not person_name(r):
                raise BuildError('an excluded individual has no name in the Name, First or Last columns: SAM Number ' + sn)
            if MARK.search(own_text(r)):
                held += 1
                continue
            if sn in N.sam_rec:
                raise BuildError('SAM Number listed twice: ' + sn)
            N.sam_rec[sn] = b.record('sam_hud_excluded_individual', X.REL_SAM, 'sam_exclusion:' + sn, 'sam_number', person_name(r), C.keep(r, IND_COLS), 'sam')
        for r in firms:
            if not (r['Cross-Reference'].strip() or r['Additional Comments'].strip()):
                continue
            if MARK.search(own_text(r)):
                raise BuildError('the note text of an excluded firm matches the marker screen: it needs a stated reading before it is carried. SAM Number ' + r['SAM Number'])
            N.note_rec[r['SAM Number']] = b.record('sam_hud_exclusion_notes', X.REL_SAM, 'sam_exclusion:' + r['SAM Number'], 'sam_number', r['Name'],
                                                   C.keep(r, NOTE_COLS), 'sam')
        N.sam = {'rows': len(ind), 'held_back_by_the_marker_screen': held, 'with_a_cross_reference': sum(1 for r in ind if r['Cross-Reference'].strip()),
                 'with_a_comment': sum(1 for r in ind if r['Additional Comments'].strip()), 'firm_rows': len(firms), 'firm_rows_with_notes_carried': len(N.note_rec)}
        if N.sam_rec:
            b.columns_kept['sam_hud_excluded_individual'] = (
                'one record per individual HUD excluded whose record gives the state as its address. Columns kept, as listed: ' + ', '.join(IND_COLS)
                + '. Left out: Address 1 to 4, Zip Code, Unique Entity ID, CAGE, NPI, Open Data Flag and the deprecated blank column. A row whose own text '
                'marks a tenant or a person receiving assistance is held back and counted (the marker screen in manifest.json).')
        if N.note_rec:
            b.columns_kept['sam_hud_exclusion_notes'] = ("one record per HUD-excluded firm or special entity whose row has cross-reference or comment text. Columns "
                                                         "kept, as listed: " + ', '.join(NOTE_COLS) + ". The firm's other columns stay in sam_hud_exclusion.")

    # federal court: the first-listed defendant the organization rule does not read as an organization, in a case the United States brought under the
    # Fair Housing Act (admin)
    if X.HAS_FJC:
        c = collections.Counter()
        for r in X.fjc_rows:
            d = r['DEF']
            if not d.strip() or X.court_is_org(d):
                continue
            c['refused'] += 1
            fha = r['SECTION'].strip().isdigit() and 3601 <= int(r['SECTION']) <= 3631
            us = reads_united_states(X.court_key(r['PLT']))
            if r['JURIS'] == '1' and us and fha:
                c['named'] += 1
                f = {'fjc_row_id': r['_row_id'], 'first_defendant_as_filed': d.strip(), 'court_name_key': X.court_key(d), 'JURIS': r['JURIS'],
                     'first_plaintiff_reads_united_states': True, 'SECTION': r['SECTION']}
                N.court_rec[r['_row_id']] = b.record('fjc_443_individual_defendant_named', X.REL_FJC, 'fjc_443_record:' + r['_row_id'], 'fjc_idb_row_fingerprint',
                                                     '', f, 'fjc', extra={'visibility': 'admin', 'visibility_reason': 'single_record'})
            elif r['JURIS'] == '1':
                c['counted_united_states_plaintiff_other_or_no_statute_cited' if us else 'counted_juris_1_but_plaintiff_does_not_read_united_states'] += 1
            else:
                c['counted_private_or_other_case'] += 1
        N.court = c
        if N.court_rec:
            b.columns_kept['fjc_443_individual_defendant_named'] = (
                "admin only (each rests on one row of the court file): the first-listed defendant exactly as filed (the file cuts names at 30 characters), kept "
                "only where the record's own fields say the United States sued under the Fair Housing Act: JURIS 1, a first plaintiff that reads United States, "
                "and a cited section from 3601 to 3631. With it: the row fingerprint, the court name key and the three fields the rule read. Every other name "
                "the organization rule refuses is counted, never kept; a first-listed plaintiff the rule refuses is never named.")
    return N


# ── totals T46 to T48 ─────────────────────────────────────────────────────────────────────────────────────────────────
def totals(C, total):
    N, X, ST = C.names, C.fed, C.ST
    o, a = N.hud['owner'], N.hud['management_agent']
    total('T46', f"Individuals HUD lists as or beside an owner, and as or beside a management agent, of a {ST} Section 8 property: participant ID and name pairs, "
          "owner side / agent side; properties; beside an organization; individual only; with a title",
          [o['distinct_participant_and_name'], a['distinct_participant_and_name']], 'participant ID and name pairs', RULES['hud_individual'], ['mfprops'],
          split={'owner': o, 'management_agent': a})
    if X.HAS_SAM:
        s = N.sam
        total('T47', f"Individuals HUD excluded whose record gives {ST} as its state, named by SAM Number: named; held back by the marker screen; with a "
              f"cross-reference; with a comment; and HUD-excluded firms with a {ST} address whose cross-reference or comment text is now carried",
              len(N.sam_rec), 'exclusion records (SAM Number)',
              RULES['excluded_individual'] + ' ' + RULES['marker_screen'] + '. held_back_by_the_marker_screen is a counted value: every row was read.', ['sam'],
              split=s)
        if s['rows'] != X.tot_now('T25')['split']['individuals'] or len(N.sam_rec) + s['held_back_by_the_marker_screen'] != s['rows']:
            raise BuildError("T47's rows do not equal T25's individuals, or named and held back do not add to rows")
    if X.HAS_FJC:
        c = N.court
        counted = sum(v for k, v in c.items() if k.startswith('counted_'))
        total('T48', f"First-listed defendants of the {ST} 443 records the organization rule refuses: named under the court rule (admin edition); counted, by reason",
              c['named'], 'court records (row fingerprint)', RULES['court_named'], ['fjc'], visibility='admin',
              split={'first_defendants_the_organization_rule_refuses': c['refused'], 'named': c['named'], 'counted': counted,
                     'counted_private_or_other_case': c['counted_private_or_other_case'],
                     'counted_united_states_plaintiff_other_or_no_statute_cited': c['counted_united_states_plaintiff_other_or_no_statute_cited'],
                     'counted_juris_1_but_plaintiff_does_not_read_united_states': c['counted_juris_1_but_plaintiff_does_not_read_united_states']})
        if X.fjc_rows and (c['refused'] != X.tot_now('T29')['split']['defendants_not_org'] or c['named'] + counted != c['refused']):
            raise BuildError("T48's refused defendants do not equal T29's defendants_not_org, or named and counted do not add to them")


# ── gaps ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
def gaps(C, gap, F, officers_item=GAP_OFFICERS):
    gap('officers', 'source_not_yet_sourced', officers_item,
        'who stands behind each owner company: the people who govern it, by name and role, as a government filing lists them',
        [F.get('f2', 'T04'), 'T46'], "IRS Form 990 Part VII (exempt owners), SAM.gov's entity registrations (award recipients, by UEI) and each state's business registry")
    gap('phadirs', 'source_limit', GAP_PHA, 'who runs each public housing agency', ['T10'],
        "each housing authority's own board and staff pages, or a records request to HUD")
    gap('kindread', 'source_limit', GAP_KIND,
        'which named parties are people and which are organizations the rule does not recognize', ['T46'] + (['T48'] if C.fed.HAS_FJC and C.fed.fjc_rows else []),
        'a field on the record that says what kind of party it is; the county sale file and the court file carry none')
    gap('nomatch', 'no_official_id', GAP_MATCH,
        'whether a person named in one file is the person named in another: an owner, a deed party, a registered contact, an excluded individual',
        ['T46'] + (['T47'] if C.fed.HAS_SAM else []), 'a second identifier on both records; none is published')


# ── report lines ──────────────────────────────────────────────────────────────────────────────────────────────────────
def cellsafe(s):
    return one(s).replace('|', '/')


def r01_section(C, G, more_lines=(), more_tables=()):
    """Report 01's section 'People the records name': the federal lines and tables, with a profile's own lines after the first line and its tables at the end.
    A table row that cites an admin record prints only in the admin edition."""
    b, N, X, ST, DI, RI = C.b, C.names, C.fed, C.ST, C.DI, C.RI
    GI = lambda k: f"[G:{S(G[k])}]"
    o, a = N.hud['owner'], N.hud['management_agent']
    out = ['', '## People the records name', '',
           f"- A person on the system side whom a government record names is named here, as the record writes the name. People the system acts on are never "
           f"named: tenants, residents, applicants and people who complained stay counts. The rule and where it comes from: {DI('namesrule')}"]
    out.append(f"- {KIND_LINE} {GI('kindread')}")
    out += list(more_lines)
    out.append(f"- HUD lists an individual as or beside an owner on {n_(o['properties_with_an_individual'])} of the {ST} properties "
               f"({n_(o['of_which_beside_an_organization'])} beside an organization, {n_(o['of_which_individual_only'])} with no organization) and as or beside a "
               f"management agent on {n_(a['properties_with_an_individual'])}: {n_(o['distinct_participant_and_name'])} owner-side and "
               f"{n_(a['distinct_participant_and_name'])} agent-side pairs of HUD participant ID and name (T46). {DI('mfprops')}")
    if X.HAS_SAM:
        s = N.sam
        out.append(f"- {n_(len(N.sam_rec))} of the {n_(s['rows'])} individuals HUD excluded with a {ST} address are named by SAM Number, as SAM.gov lists them (T47). "
                   + ("Every row was read and none is held back by the marker screen" if not s['held_back_by_the_marker_screen'] else
                      f"{n_(s['held_back_by_the_marker_screen'])} are held back by the marker screen")
                   + ": a row whose own text marks a tenant or a person receiving assistance is held back and counted. An exclusion is HUD's action on the "
                   f"record, with its type and dates; why each was excluded is not in the extract. {DI('sam')}")
    if X.HAS_FJC and X.fjc_rows:
        c = N.court
        out.append(f"- Court: of the {n_(c['refused'])} first-listed defendants the organization rule does not read as organizations, one is named only where the "
                   f"record's own fields say the United States sued under the Fair Housing Act, and only in the admin edition. The others are counted, never named: "
                   f"such a defendant in a private case can be a tenant. First-listed plaintiffs the rule does not read as organizations are never named. A filing "
                   f"is an allegation. {DI('fjc')}")
    out.append(f"- The same name on two records is not shown to be one person, and people are not matched across files: no file carries a person ID. {GI('nomatch')}")
    out.append(f"- Board members, officers and governors of owner companies, and housing authority directors, are in no file held here. {GI('officers')} {GI('phadirs')}")
    if N.hud_rec:
        out += ['', f"### Individuals HUD lists as or beside an owner or a management agent of a {ST} property, in participant ID order", '',
                f"| HUD participant ID | Side | Name as HUD lists it | Title as listed | Organization listed beside it | HUD property IDs | Record ({DI('mfprops')}) |",
                '|---|---|---|---|---|---|---|']
        for (side, pid, nk), rid in sorted(N.hud_rec.items(), key=lambda kv: (idsort(kv[0][1]), kv[0][0], kv[0][2])):
            f = b.rec_by_id[rid]['fields']
            out.append(f"| {pid} | {side.replace('_', ' ')} | {cellsafe('; '.join(f['individual_names_as_listed']))} | "
                       f"{cellsafe('; '.join(f['individual_titles_as_listed'])) or 'none listed'} | "
                       f"{cellsafe('; '.join(f['organization_names_listed_beside_it'])) or 'none listed'} | {', '.join(f['hud_property_ids'])} | {RI(rid)} |")
    if N.sam_rec:
        out += ['', f"### Individuals HUD excluded with a {ST} address, in SAM Number order", '',
                f"| SAM Number | Name as SAM lists it | City and state | Exclusion type | Program | Active date | Termination | Cross-reference as listed | Record ({DI('sam')}) |",
                '|---|---|---|---|---|---|---|---|---|']
        for sn, rid in sorted(N.sam_rec.items()):
            f = b.rec_by_id[rid]['fields']
            out.append(f"| {sn} | {cellsafe(person_name(f))} | {cellsafe(f['City']) or 'not listed'}, {f['State / Province']} | {cellsafe(f['Exclusion Type'])} | "
                       f"{cellsafe(f['Exclusion Program'])} | {f['Active Date'] or 'not listed'} | {f['Termination Date']} | "
                       f"{cellsafe(f['Cross-Reference']) or 'none'} | {RI(rid)} |")
    if N.note_rec:
        out += ['', f"### Cross-reference and comment text of the firms HUD excluded with a {ST} address, in SAM Number order", '',
                f"| SAM Number | Firm as SAM lists it | Cross-reference as listed | Comment as listed | Record ({DI('sam')}) |", '|---|---|---|---|---|']
        for sn, rid in sorted(N.note_rec.items()):
            f = b.rec_by_id[rid]['fields']
            out.append(f"| {sn} | {cellsafe(b.entities['sam_exclusion:' + sn]['name_as_listed'])} | {cellsafe(f['Cross-Reference']) or 'none'} | "
                       f"{cellsafe(f['Additional Comments']) or 'none'} | {RI(rid)} |")
    if N.court_rec:
        out += ['', f"### First-listed defendants not read as organizations, in the 443 cases the United States brought under the Fair Housing Act, by filing date "
                    f"(admin edition only)", '',
                f"| District | Docket | Filed | First defendant as filed | Section cited | Outcome (codebook) | Record ({DI('fjc')}) |", '|---|---|---|---|---|---|---|']
        rows = []
        for rowid, rid in N.court_rec.items():
            cf = b.rec_by_id[X.case_rec[rowid]]['fields']
            f = b.rec_by_id[rid]['fields']
            rows.append((cf['filed'], rowid, f"| {cf['district_name']} | {cf['DOCKET']} | {cf['filed']} | {cellsafe(f['first_defendant_as_filed'])} | {f['SECTION']} | "
                                               f"{cf['disposition_words']} | {RI(rid)} |"))
        out += [x[2] for x in sorted(rows)]
    for t in more_tables:
        out += [''] + list(t)
    return out


def synopsis_section(C, TV, DI, GI, more_lines=()):
    """The synopsis section 'People the records name'. Public in both editions: it names no person and states no number of an admin-only item."""
    N, X, STNAME = C.names, C.fed, C.STNAME
    o, a = TV['T46']['value']
    out = [f"- From this version, a person on the system side whom a government record names is named, as the record writes the name. People the system acts "
           f"on are never named: tenants, residents, applicants and people who complained stay counts. {DI('namesrule')}"]
    out.append(f"- {KIND_LINE} {GI('kindread')}")
    out += list(more_lines)
    out.append(f"- HUD lists {n_(o)} individual {C.plural(o, 'name', 'names')} on the owner side and {n_(a)} on the management agent side of these properties, "
               f"each with HUD's own participant ID. {DI('mfprops')}")
    if 'T47' in TV:
        t = TV['T47']
        v = t['value']
        h = t['split']['held_back_by_the_marker_screen']
        out.append(f"- The {n_(v)} {C.plural(v, 'individual', 'individuals')} HUD excluded with an address in {STNAME} {'is' if v == 1 else 'are'} named by SAM Number, "
                   f"as SAM.gov lists them. "
                   + ("Every row was read and none marks a tenant or a person receiving assistance; a row that did would be held back and counted." if not h else
                      f"{n_(h)} more {C.plural(h, 'row marks', 'rows mark')} a tenant or a person receiving assistance and {'is' if h == 1 else 'are'} held back and counted.")
                   + f" An exclusion is HUD's action on the record, not a finding here. {DI('sam')}")
    if 'T48' in TV:
        out.append(f"- A first-listed defendant the organization rule does not read as an organization is named only where the United States sued under the "
                   f"Fair Housing Act, and only in the admin edition. Such defendants in private cases are counted: a private case's defendant can be a tenant. "
                   f"A filing is an allegation. {DI('fjc')}")
    out.append(f"- The same name on two records is not shown to be one person, and people are not matched across files: no file carries a person ID. {GI('nomatch')}")
    out.append(f"- Board members and officers of owner companies are in no file held here. {GI('officers')}")
    return ('People the records name', out)


def manifest_block(C, more_rules=None, more_streams=None):
    N = C.names
    return {'names_layer': {
        'rule_document': RULE_DOC,
        'decided': ("Alexander, 2026-12-21 09:13 UTC: \"We're not hiding the people's names who are already called out in the government documentation.\" "
                    "The rule document is among the sealed documents."),
        'rules': {**RULES, **(more_rules or {})},
        'never_named': 'tenants, residents, complainants, applicants and reporters',
        'not_carried': "individuals' street addresses, phone numbers, fax numbers and email addresses; an excluded individual's Unique Entity ID, CAGE and NPI",
        'streams': sorted((['hud_participant_individual'] if N.hud_rec else []) + (['sam_hud_excluded_individual'] if N.sam_rec else [])
                          + (['sam_hud_exclusion_notes'] if N.note_rec else []) + (['fjc_443_individual_defendant_named'] if N.court_rec else [])
                          + list(more_streams or []))}}
