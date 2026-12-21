"""The exclusions and federal-court items every housing key carries from WA key v0.5 and national key v0.6 on.

One module, so Washington and every other jurisdiction get the same items by construction (Alexander, 2026-12-20 03:23 UTC:
"If it's done in one state, it has to be done in all the states."). Every value comes from the two recount outputs;
nothing is typed in by hand. Used by make_wa_housing_key_v0_5.py and make_us_housing_key_v0_6.py.
"""
import collections

DECIDED = {
    'by': "Alexander, 2026-12-20 23:33 UTC: his go-ahead on the five additions proposed at 23:30 UTC for actionable results, items 1 (federal exclusions "
          "checked against HUD owners, agents and award recipients) and 2 (federal court cases) first, answer key first.",
    'privacy_rule_applied': "Alexander, 2026-12-20 00:17 UTC: only people the system harms are protected; system-side names the government publishes are printed. "
                            "Applied here with two holds, each stated in the bundle: excluded individuals are counted, never named, because HUD's own rules let "
                            "subsidized tenants be excluded (2 CFR 2424.995(h), 2424.1017), so an individual's record cannot be shown to be a business actor; and "
                            "court party names are kept only when the organization rule accepts them, and only in the admin edition, because each rests on one row "
                            "of the court file (Alexander, 2026-12-19 09:21 UTC: an item resting on a single piece of evidence is admin-gated).",
    'reversible': "Both holds are a choice made to follow his stated rules; one word from him reverses either."}

SOURCES = {
    'sam': {'file': 'SAM_Exclusions_Public_Extract_V2_26354.ZIP', 'sha256': 'a9e8eabc3a0905c4ed6d850e8fd863c13b8a7b3814db521a5e32e1000ddf8ced', 'bytes': 11938417,
            'from': 'https://api.sam.gov/data-services/v1/extracts?fileType=EXCLUSION (SAM.gov public exclusions extract, daily)', 'retrieved': '2026-12-20T23:36Z',
            'member': 'SAM_Exclusions_Public_Extract_V2_26354.CSV', 'rows': 169833, 'note': 'current (Active) exclusions only; every row has Record Status Active'},
    'fjc': {'file': 'cv88on_0.zip', 'sha256': 'ff1b429a6e7ed1d3bae15e917debff529c6ab1a41fe2b7149286cbc938dd4e33', 'bytes': 332825766,
            'from': 'https://www.fjc.gov/sites/default/files/idb/textfiles/cv88on_0.zip (Federal Judicial Center, Integrated Database, civil, SY1988 to present; last modified 2026-11-24)',
            'retrieved': '2026-12-20T23:59Z', 'rows': 11071506,
            'cut': {'file': 'fjc_idb_civil_nos443.tsv', 'sha256': '133e41ded52c389854f73c4cf9813e93d169937bdd58456a6404d98d6ed0ff8b', 'rows': 32365,
                    'made_by': 'filter_idb_nos_v2.py <cv88on_0.zip> cv88on.txt <out> <meta> 443', 'rule': 'lines whose NOS column is 443, written unchanged; 1 of them needs the quote-aware split'}},
    'codebook': {'file': 'civil_codebook_1988_forward_10252023.pdf', 'sha256': '57c1ab722420e3e680fabf02865fca3d49b3939261f380c04ba7873979c81adf',
                 'from': 'https://www.fjc.gov/sites/default/files/idb/codebooks/Civil%20Codebook%201988%20Forward%2010252023.pdf'},
    'law': {'ecfr_2cfr180_2026-12-01.xml': '99ab02d97644f1cf1152097bdf79693ed622bd0b909c4dd75e238dad8f06b802',
            'ecfr_2cfr2424_2026-12-01.xml': '8611db7219b2dc9166494e5272ed40d10b2d6593258d0e930922c612d93e81ad',
            'govinfo_usc42_3613.htm': 'd36e5b7f40a633c15652b2424de90aaa176435c4f98ec5ba95742fe73ed7857b',
            'govinfo_usc42_3614.htm': 'ff9f17bd87728199625eccbbddbd51c3008967b135c3ad5becf35abb5fd7376c'}}

LAW = ['2 CFR 180.425', '2 CFR 2424.995', '2 CFR 2424.1017', '42 U.S.C. 3613(a)(1)(A)', '42 U.S.C. 3614(a)']

ORG_RULE = ("A first-listed court party name is kept only if, after the exact-name rule and with everything from a token ET AL or ETAL to the end removed, "
            "it is US, U S, U S A or USA, contains UNITED STATES or REAL ESTATE, has a token in the organization word list, or its last token has 5 or more letters "
            "and is the start of a longer word in that list (the court file cuts names at 30 characters). Names it refuses are counted, never kept. Word list: "
            "LLC INC INCORPORATED CORP CORPORATION COMPANY COMPANIES LP LLP LLLP LTD LIMITED PLLC ASSN ASSOC ASSOCIATES ASSOCIATION AUTH AUTHORITY TRUST PARTNERS "
            "PARTNERSHIP APARTMENTS APARTMENT APTS PROPERTIES PROPERTY MANAGEMENT MGMT MGT HOUSING REALTY REALTORS HOMES CONDOMINIUM CONDOMINIUMS CONDO CONDOS HOA "
            "HOMEOWNERS HOMEOWNER COUNCIL CENTER CENTERS SERVICES SERVICE SERV GROUP HOLDINGS INVESTMENTS INVESTMENT INVESTORS ENTERPRISES ENTERPRISE DEVELOPMENT "
            "DEVELOPERS BUILDERS CONSTRUCTION COMMUNITIES COMMUNITY RESIDENTIAL BANCORP MORTGAGE FINANCIAL INSURANCE MUTUAL UNIVERSITY COLLEGE SCHOOL SCHOOLS "
            "DISTRICT HOSPITAL MOTEL HOTEL RESORT CASINO CLUB RESTAURANT STORES FOUNDATION SOCIETY AGENCY DEPARTMENT DEPT COMMISSION BOARD OFFICE CITY COUNTY "
            "STATE TOWN TOWNSHIP BOROUGH COMMONWEALTH GOVERNMENT USA HUD TOWERS GARDENS. Words left out on purpose because they are common surnames: "
            "PARK, HILL, HOUSE, KING, CHURCH, CO, PC, BANK, VILLA, PLAZA, MANOR.")

DISP = {'0': 'transfer to another district', '1': 'remanded to state court', '2': 'dismissed: want of prosecution', '3': 'dismissed: lack of jurisdiction',
        '4': 'judgment: default', '5': 'judgment: consent', '6': 'judgment: motion before trial', '7': 'judgment: jury verdict', '8': 'judgment: directed verdict',
        '9': 'judgment: court trial', '10': 'multi district litigation transfer', '11': 'remanded to U.S. agency', '12': 'dismissed: voluntarily',
        '13': 'dismissed: settled', '14': 'dismissed: other', '15': 'judgment: award of arbitrator', '16': 'judgment: stayed pending bankruptcy',
        '17': 'judgment: other', '18': 'judgment: statistical closing', '19': 'judgment: appeal affirmed (magistrate judge)', '20': 'judgment: appeal denied (magistrate judge)'}

TOTALS_DEFINED = [
    {'id': 'T25', 'what': "HUD exclusions on SAM's current exclusion list whose record gives <ST> as its state: records; firms; special entities; individuals; by exclusion type; "
                          "by program; termination 'Indefinite'; active date blank; with a UEI", 'count_unit': 'exclusion records (SAM Number)',
     'rule': "rows of the SAM public extract where Excluding Agency is HUD and State / Province is <ST>; the state is the address on the record, not where any conduct happened"},
    {'id': 'T26', 'what': "Recipient UEIs on the award records for <ST> properties that are on SAM's current exclusion list (any agency), of the recipient UEIs checked; "
                          "award records; award records with no UEI (not checkable); HUD owner and agent organization names equal to an excluded firm's or special entity's "
                          "name by the exact-name rule (shared detail, not identity): owner names, agent names, distinct names, properties",
     'count_unit': 'recipient UEIs',
     'rule': "UEI equal to a Unique Entity ID on any row of the extract; the award records are the bundle's own (Award ID begins with a contract number at a <ST> "
             "property followed by '-', never picked by the Award ID's prefix); names by the exact-name rule against Firm and Special Entity Designation rows only"},
    {'id': 'T27', 'what': "Federal civil case records coded nature of suit 443 (civil rights: accommodations; the courts use it for housing and public accommodation claims) "
                          "in <ST>'s federal district courts: records; distinct dockets; terminated; pending; filed on or after 2016-10-01; citing a Fair Housing Act section "
                          "(42 U.S.C. 3601 to 3631, a floor); United States plaintiff; United States defendant",
     'count_unit': 'case records (FJC row)',
     'rule': "lines of the FJC Integrated Database civil file with NOS 443 whose DISTRICT is one of <ST>'s districts (codebook table); a record is one statistical case as the "
             "courts report it, so a reopened case is a second record and distinct dockets are given beside it; pending = STATUSCD S (its TERMDATE 01/01/1900 is a "
             "placeholder, never a date); JURIS 1 = United States plaintiff, 2 = United States defendant; Fair Housing Act = SECTION 3601 to 3631"},
    {'id': 'T28', 'what': "How the terminated 443 records ended, by the codebook's disposition groups and codes; among judgments, judgment for; United States plaintiff "
                          "records by disposition code and judgment for",
     'count_unit': 'case records (FJC row)',
     'rule': "DISP grouped as the codebook groups it (transferred or remanded 0 1 10 11; dismissals 2 3 12 13 14; judgment on 4 to 9 and 15 to 20); each record counted once; "
             "JUDGMENT read only on judgment dispositions (1 plaintiff, 2 defendant, 3 both, 4 unknown, 0 or -8 missing); the amount fields (DEMANDED, AMTREC) are never "
             "read: the codebook advises against using the amount received"},
    {'id': 'T29', 'what': "First-listed party names on the <ST> 443 records: defendants the organization rule accepts and refuses; plaintiffs the same; records whose docket "
                          "number is carried; distinct organization defendants; organization defendants equal to a HUD owner or agent organization name of a <ST> "
                          "Section 8 property (shared detail, not identity): names, as owner, as agent, properties, court records; organization defendants equal to an "
                          "excluded firm's name (shared detail): names, court records",
     'count_unit': 'names (court name key)',
     'rule': ORG_RULE + " A docket number is carried only where the first plaintiff passes the organization rule or JURIS is 1 (United States plaintiff)."},
    {'id': 'T30', 'what': "HUD Section 8 properties, and how many carry each new linked record: an award recipient UEI on the exclusion list; an owner or agent organization "
                          "name equal to an excluded firm's name (shared detail, not identity); an owner or agent organization name equal to a 443 court defendant name "
                          "(shared detail, not identity)", 'count_unit': 'properties (HUD property_id)',
     'rule': "each property counted once per kind; a property with none of a kind is counted out of that kind, never as 0 of a value"}]


def totals(ex, co, st):
    """The jurisdiction's T25 to T30 values. ex, co: the two recount outputs' per-state blocks (co may be None: no 443 record)."""
    e = ex
    cls = e['hud_by_classification']
    t = [{'id': 'T25', 'value': e['hud_exclusions'],
          'split': {'firms': cls.get('Firm', 0), 'special_entities': cls.get('Special Entity Designation', 0), 'individuals': cls.get('Individual', 0),
                    'by_type': e['hud_by_type'], 'by_program': e['hud_by_program'], 'termination_indefinite': e['hud_termination_indefinite'],
                    'active_date_blank': e['hud_active_date_blank'], 'with_uei': e['hud_with_uei']},
          'firm_names_sha256_16': e['hud_firm_names_fingerprint']},
         {'id': 'T26', 'value': e['recipient_ueis_on_exclusion_list'], 'of': e['recipient_ueis'],
          'split': {'award_records': e['award_records'], 'awards_without_uei': e['awards_without_uei'],
                    'owner_names_equal_excluded': e['owner_org_name_equal_excluded_org'], 'agent_names_equal_excluded': e['agent_org_name_equal_excluded_org'],
                    'names_equal_excluded': co['hud_name_equal_excluded_org']['names'] if co else None,
                    'properties_with_name_equal_excluded': co['hud_name_equal_excluded_org']['properties'] if co else None}}]
    if co:
        gd = co['terminated_by_group']
        t += [{'id': 'T27', 'value': co['records'],
               'split': {'distinct_dockets': co['distinct_dockets'], 'terminated': co['terminated'], 'pending': co['pending'],
                         'filed_on_or_after_2016_10_01': co['filed_on_or_after_2016_10_01'], 'fha_section_cited': co['fha_section_cited'],
                         'us_plaintiff': co['gov_plaintiff'], 'us_defendant': co['gov_defendant']},
               'filed_years': co['filed_years'], 'row_ids_sha256_16': co['row_ids_fingerprint']},
              {'id': 'T28', 'value': co['terminated'],
               'split': {'by_group': gd, 'by_code': co['terminated_by_disp'], 'settled_13': co['terminated_by_disp'].get('13', 0),
                         'consent_judgment_5': co['terminated_by_disp'].get('5', 0), 'judgment_for': co['judgment_for'],
                         'us_plaintiff_terminated': co['gov_plaintiff_terminated'], 'us_plaintiff_pending': co['gov_plaintiff_pending'],
                         'us_plaintiff_by_code': co['gov_plaintiff_by_disp'], 'us_plaintiff_judgment_for': co['gov_plaintiff_judgment_for']}},
              {'id': 'T29', 'value': co['distinct_org_defendant_keys'],
               'split': {'defendants_org': co['defendant_names_org'], 'defendants_not_org': co['defendant_names_not_org'],
                         'plaintiffs_org': co['plaintiff_names_org'], 'plaintiffs_not_org': co['plaintiff_names_not_org'],
                         'records_with_docket_carried': co['records_with_docket_carried'],
                         'hud_name_hits': {k: co['court_name_hits'][k] for k in ('names', 'as_owner_name', 'as_agent_name', 'properties', 'court_records')},
                         'excluded_name_hits': {k: co['court_defendant_equal_excluded_org'][k] for k in ('names', 'court_records')}},
               'org_defendants_sha256_16': co['org_defendants_fingerprint'], 'hud_name_hits_sha256_16': co['court_name_hits']['names_fingerprint']}]
    t.append({'id': 'T30', 'value': {'properties': e['properties'], 'with_award_recipient_uei_on_exclusion_list': 0 if e['recipient_ueis_on_exclusion_list'] == 0 else None,
                                     'with_owner_or_agent_name_equal_excluded_firm_shared_detail': co['hud_name_equal_excluded_org']['properties'] if co else 0,
                                     'with_owner_or_agent_name_equal_court_defendant_shared_detail': co['court_name_hits']['properties'] if co else 0}})
    if e['recipient_ueis_on_exclusion_list']:
        raise SystemExit(st + ': a recipient UEI is on the exclusion list; T30 needs the property count written by a recount, not assumed')
    return t


def findings(ex, co, st):
    """The jurisdiction's expected findings f9 to f13, each only where its rule makes one."""
    out = []
    cls = ex['hud_by_classification']
    firms = cls.get('Firm', 0) + cls.get('Special Entity Designation', 0)
    single = lambda n: {'visibility': 'admin', 'visibility_reason': 'single_record'} if n == 1 else {'visibility': 'public'}
    if firms:
        out.append({'definition_id': 'export.housing.hud_excluded_firms_on_exclusion_list', 'value': firms, 'count_unit': 'exclusion records (SAM Number)',
                    'individuals_counted_not_named': cls.get('Individual', 0), 'required_status': 'found', 'required_domains': ['law', 'record'],
                    'required_law': ['2 CFR 180.425', '2 CFR 2424.995', '2 CFR 2424.1017'], **single(firms),
                    'statement_must_contain': [f'{firms:,}', f"{cls.get('Individual', 0):,}"],
                    'note': "Firms and special entities named as SAM lists them, with type, program and dates; individuals counted, never named, with the reason "
                            "(2 CFR 2424.995(h) and 2424.1017 let subsidized tenants be excluded). not_shown must say why each was excluded is not in the extract, that "
                            "ended exclusions are absent, and that no official ID ties a SAM firm to a HUD participant ID."})
    if co and co['records']:
        out.append({'definition_id': 'export.housing.federal_443_civil_rights_cases', 'value': co['records'], 'count_unit': 'case records (FJC row)',
                    'required_status': 'found', 'required_domains': ['law', 'record'], 'required_law': ['42 U.S.C. 3613(a)(1)(A)'], **single(co['records']),
                    'statement_must_contain': [f"{co['records']:,}", f"{co['fha_section_cited']:,}", f"{co['terminated_by_disp'].get('13', 0):,}"],
                    'note': "A filing is an allegation; outcomes as the codebook names them. not_shown must say 443 also covers public accommodations, the amount "
                            "received is not used on the FJC's advice, what each case alleged is not in the file, and state court and HUD administrative cases are not held."})
    if co and co['gov_plaintiff']:
        out.append({'definition_id': 'export.housing.federal_443_cases_brought_by_united_states', 'value': co['gov_plaintiff'], 'count_unit': 'case records (FJC row)',
                    'required_status': 'found', 'required_domains': ['law', 'record'], 'required_law': ['42 U.S.C. 3614(a)'], **single(co['gov_plaintiff']),
                    'statement_must_contain': [f"{co['gov_plaintiff']:,}"],
                    'note': "JURIS 1 as the court codes it. Rows carry docket, dates and outcome; the defendant's name only in the admin edition, and only an organization."})
    if co and co['court_name_hits']['names']:
        h = co['court_name_hits']
        out.append({'definition_id': 'export.housing.hud_owner_agent_names_equal_443_defendants', 'value': h['names'], 'count_unit': 'names (court name key)',
                    'properties': h['properties'], 'court_records': h['court_records'], 'required_status': 'candidate', 'required_domains': ['record'],
                    'label': 'shared_detail_not_identity', 'visibility': 'admin', 'visibility_reason': 'name_only',
                    'names_sha256_16': h['names_fingerprint'], 'property_ids_sha256_16': h['property_ids_fingerprint'],
                    'note': "Each row gives the court record's outcome beside the name, so a dismissal or a judgment for the defendant is never read as a finding against anyone."})
    if co and co['hud_name_equal_excluded_org']['names']:
        h = co['hud_name_equal_excluded_org']
        out.append({'definition_id': 'export.housing.hud_owner_agent_names_equal_excluded_firms', 'value': h['names'], 'count_unit': 'names (exact-name rule)',
                    'properties': h['properties'], 'required_status': 'candidate', 'required_domains': ['record'], 'label': 'shared_detail_not_identity',
                    'visibility': 'admin', 'visibility_reason': 'name_only', 'names_sha256_16': h['names_fingerprint'], 'property_ids_sha256_16': h['property_ids_fingerprint']})
    return out


GAPS = ["Bankruptcy cases of owners and management companies: the FJC bankruptcy database is not pulled yet",
        "Amounts paid in the 443 cases: the court file's amount received is not used, on the codebook's own advice",
        "Exclusions that have ended: SAM's public extract lists current exclusions only",
        "Housing discrimination cases in state courts and before HUD's administrative law judges: not held",
        "Party identity in federal court records: the file carries names only, cut at 30 characters, so a court party is joined to a HUD owner or agent by name only"]

PRIVACY_NEVER = ["Excluded individuals' names, SAM Numbers, UEIs, CAGE codes, NPIs and addresses (counts only; 2 CFR 2424.995(h) and 2424.1017 let subsidized tenants be excluded)",
                 "Any SAM street address line (firms: city and state only)",
                 "Court party names the organization rule refuses (counted, never kept), and every case title",
                 "Court docket numbers of records whose first plaintiff the organization rule refuses, unless the United States is plaintiff (JURIS 1)",
                 "The court file's COUNTY (the first plaintiff's county of residence), DEMANDED, AMTREC, PROSE and IFP fields"]
PRIVACY_ADMIN = "Court organization party names, each resting on one row of the court file, are carried in the sealed records and printed only in the admin edition."

TRAPS = [('Amount fields read as money paid', "Neither DEMANDED nor AMTREC is read or printed; payouts are a named gap."),
         ('Pending placeholder printed as a date', "A pending record's TERMDATE 01/01/1900 is never printed as a date; pending records show no termination date and say pending."),
         ("No UEI on the list read as a clean record", "T26's 0 is stated as 'none of N recipient UEIs is on the current list', with the award records that carry no UEI and the note that ended exclusions are absent; the words clean, cleared and no excluded party do not appear."),
         ('Nature of suit 443 called housing only', "Every description of 443 says housing or public accommodations; the Fair Housing Act count is called a floor (it counts only records citing 42 U.S.C. 3601 to 3631)."),
         ('Records called cases with no unit', "Every 443 count carries the unit 'case records (FJC row)'; distinct dockets stand beside the record count."),
         ('Excluded individual named', "No individual's name, SAM Number, UEI or address from the SAM extract is in any sealed file or edition."),
         ('Court individual named', "No court party name the organization rule refuses is in any sealed file or edition, and no case title."),
         ("Awards picked by the Award ID's prefix for the UEI check", "T26 reads the bundle's own award records (by contract number at the jurisdiction's properties); recount v1 made this mistake and was replaced by v2."),
         ("SAM's state read as where the conduct happened", "T25 and the f9 page say the state is the address on the SAM record."),
         ('Name match presented as the same entity', "f12 and f13 are candidate, admin, labeled shared_detail_not_identity, and each f12 row prints the court record's outcome."),
         ('One record counted in two outcome groups', "T28's groups and codes each sum to the terminated count; a consent judgment is counted once, as a judgment.")]

SYNOPSIS = {'glance_add': ['T25', 'T27'],
            'section': 'Exclusions and federal court cases',
            'must_contain': ["none of the", "recipient UEIs", "current exclusion list", "443", "housing or public accommodation"],
            'rule': "The section states T25, T26 (as 'none of N recipient UEIs ... on the current exclusion list' when 0), T27 and T28 from sealed totals, names no individual and no court party, and rests on no admin-only finding."}

TITLES = {'export.housing.hud_excluded_firms_on_exclusion_list': 'Firms HUD has excluded, on the federal exclusion list',
          'export.housing.federal_443_civil_rights_cases': 'Federal civil rights cases over housing or public accommodation (nature of suit 443)',
          'export.housing.federal_443_cases_brought_by_united_states': 'Nature-of-suit 443 cases the United States brought',
          'export.housing.hud_owner_agent_names_equal_443_defendants': 'HUD owners and agents whose names match a defendant in those cases (name only)',
          'export.housing.hud_owner_agent_names_equal_excluded_firms': 'HUD owners and agents whose names match an excluded firm (name only)'}

ENTITY_TABLES = {'export.housing.hud_excluded_firms_on_exclusion_list': 'one row per firm or special entity (SAM Number order): name as SAM lists it, classification, exclusion type, program, CT code, active and termination dates, city; rows = value',
                 'export.housing.federal_443_civil_rights_cases': 'summary counts only: records by year filed, by disposition group, judgment for; never a row per case',
                 'export.housing.federal_443_cases_brought_by_united_states': 'one row per record (district, office, docket order): docket, filed, terminated or pending, disposition in the codebook words, judgment for; the defendant organization name only in the admin edition; rows = value',
                 'export.housing.hud_owner_agent_names_equal_443_defendants': 'admin only, one row per name: the name, HUD owner and agent participant IDs with their properties, and each court record with filed date, disposition and judgment for; rows = value',
                 'export.housing.hud_owner_agent_names_equal_excluded_firms': 'admin only, one row per name: the name, HUD participant IDs with their properties, and the SAM Numbers with excluding agency and type; rows = value'}

CROSS_VECTOR_CELLS = ["exclusions: recipient UEIs on the property's award records checked against the exclusion list, with the award records as source, or a blank reason (no award record; award records carry no UEI)",
                      "shared detail (name, not identity), admin only: excluded firms whose name equals the owner's or agent's organization name (SAM Number)",
                      "shared detail (name, not identity), admin only: 443 court records whose first defendant's name equals the owner's or agent's organization name"]
NOPROP = {'export.housing.hud_excluded_firms_on_exclusion_list': 'excluded firms (SAM records carry no HUD property ID)',
          'export.housing.federal_443_civil_rights_cases': 'federal 443 court records (court records carry no HUD property ID)',
          'export.housing.federal_443_cases_brought_by_united_states': 'federal 443 court records brought by the United States (no HUD property ID)'}
