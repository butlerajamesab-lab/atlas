"""Answer-key items for the housing names layer (Washington key v0.7), written 2026-12-21 before any builder, module, renderer or grader change.

Every value comes from names/recount_names_v1.py (it reads only raw files and writes counts and fingerprints, never a name).
Why: Alexander, 2026-12-21 09:13 UTC: "in order to be able to correctly connect the integration of across the vectors, we have to have all
the involved people, i.e. the owners, the board members. In order to see the full picture, you have to have all the names. We're not hiding
the people's names who are already called out in the government documentation." No name of a person is written in this file or in the key.
"""
FIPS = '53033'
ST = 'WA'
f = lambda n: f'{n:,}'

DECIDED = {
    'by': ("Alexander, 2026-12-21 09:13 UTC (written in the elder-care thread, for every lane): \"in order to be able to correctly connect the integration of across "
           "the vectors, we have to have all the involved people, i.e. the owners, the board members. In order to see the full picture, you have to have all the "
           "names. We're not hiding the people's names who are already called out in the government documentation.\" Earlier, the same rule: 2026-12-20 00:17 UTC "
           "(only people the system harms are protected; system-side names the government publishes are printed) and 23:48 UTC (name landlords and the people "
           "behind them). On the exclusion list, 09:25 UTC: he doubted that SAM.gov lists tenants, and said that naming tenants \"would be a major flaw. That's "
           "like naming the victims of that report crimes.\""),
    'what_went_wrong': ("Keys v0.5 and v0.6 held back system-side names by the builder's own choices: people, trusts and estates on King County deed records, the tax "
                        "account attention line, Seattle's registered property contact, the individual HUD lists beside an owner or agent organization (kept as a "
                        "field, never printed), individuals HUD excluded, and individual court defendants. Those choices went against what he had decided. The "
                        "exclusion-list hold rested on a rule's wording (2 CFR 2424.995(h) and 2424.1017 say a subsidized tenant can be excluded) with no evidence "
                        "that it happens: of the {sam_rows} individuals HUD has on the list, no row mentions a tenant, Section 8, a voucher or public housing."),
    'rule': ("A system-side person a government record names is named, as the record writes the name. Protected, counts only, never named: tenants, residents, "
             "complainants, applicants and reporters. Before a government-published name is held back, the record itself must show the person is on the harmed "
             "side or not on the system side; a possibility is not a reason."),
    'decided_by_the_builder_his_to_reverse': [
        ("Deed parties. A buyer or seller that is a person, a trust or an estate on a King County sale record of a roster parcel is named when the county's own record "
         "puts it on title while the parcel was rental housing: (a) the parcel is a mobile home park parcel; (b) the sale is dated in or after the year the county "
         "says the complex was built; (c) the sale's own principal use is APT(4+ UNITS); or (d) it is a buyer on the last deed record dated before the year built. "
         "{named} party entries are named. {counted} are counted and not named: they are on records dated before the complex existed, and the record does not show "
         "them on title while the parcel was rental housing ({resid} of them are on sales whose principal use the county writes as RESIDENTIAL). One word from him "
         "names those too."),
        ("Court. A first-listed defendant the organization rule refuses is named only where the record's own fields agree that the United States sued under the Fair "
         "Housing Act: JURIS is 1, the first plaintiff reads United States, and the cited section is 3601 to 3631. In Washington that names {court_named} and counts "
         "{court_counted}. A private case's individual defendant can be a tenant, and the file shows records coded as brought by the United States whose plaintiff "
         "is not the United States or that cite another law (two cite the tax-lien law, 26 U.S.C. 7403). Named court individuals are kept to the admin edition, as "
         "court organization names already are (each rests on one row of the court file). Individual plaintiffs are never named."),
        ("Exclusion list. Every individual HUD excluded whose record gives Washington as its state is named as SAM.gov lists the row, by SAM Number, with the row's "
         "cross-reference and comment text. One safeguard stays: a row whose own text marks the person as a tenant or assistance recipient is held back and counted. "
         "Today that is 0 rows, here and in every state."),
        ("Not carried, as before: mailing addresses from the county account file (read only to group), individuals' street addresses, phone numbers, fax numbers and "
         "email addresses from any file."),
        ("Names are carried as the record writes them. The same name on two records is shared text, never a shown person: name groups are candidates, labeled "
         "shared_detail_not_identity and kept to the admin edition. This version matches no person across different files; that is the next version, with its own "
         "recount and key items."),
    ],
    'reverses': ["v0.5 decided_exclusions_courts: 'excluded individuals are counted, never named'", "v0.5 trap X26 and v0.5 trap X27 (restated below)",
                 "v0.6 decided_king_county lines 1, 3 and 4 (deed parties that are people, complex names under 5 units, the attention line)", "v0.6 trap X39 (restated below)",
                 "privacy_rules.never_carried lines on Seattle propertycontactname, excluded individuals, refused court parties, refused deed parties, the attention line "
                 "and complex names under 5 units (restated below)"],
    'reversible': "Each line under decided_by_the_builder_his_to_reverse is a choice made to follow his stated rule; one word from him reverses any of them.",
}

SWITCH = ("The names layer is on when the inputs manifest holds the rule document rules/housing-names-rule-2026-12-21.md (his words and the rules above, as a pinned "
          "document the bundle cites). A build without it gives the fifth version's data and reports byte for byte.")

STREAMS = {
    'county_deed_party_named': ("one record per named person, trust or estate entry on a roster sale row (excise tax number + parcel + side + position in the field); "
                                "entity = the entry; public"),
    'county_tax_account_attention_line': "one record per roster account row whose attention line is not blank; entity = the parcel; public",
    'county_buyer_person_name_group': ("admin, made in this bundle: one record per named person, trust or estate name on the latest deed record of 2 or more roster "
                                       "parcels"),
    'seattle_registration_contact_name': "one record per Seattle rental registration whose property contact name is not blank; entity = the registration; public",
    'seattle_contact_name_group': "admin, made in this bundle: one record per property contact name on 2 or more registrations",
    'hud_participant_individual': ("one record per HUD participant ID and individual name listed as or beside an owner or a management agent; entity = the participant "
                                   "ID; public"),
    'sam_hud_excluded_individual': "one record per individual HUD excluded whose record gives WA as its state; entity = the SAM Number; public",
    'sam_hud_exclusion_notes': ("one record per HUD-excluded firm or special entity with a WA address whose row has cross-reference or comment text; entity = the SAM "
                                "Number; public"),
    'fjc_443_individual_defendant_named': ("admin (each rests on one row of the court file): one record per WA 443 record whose first-listed defendant is named under "
                                           "the court rule; entity = the court record"),
}
FIELDS_KEPT = {
    'county_deed_party_named': ("county FIPS, excise tax number, parcel number, document date, side (buyer or seller), position in the field, the party as recorded (the "
                                "file cuts a name field at 50 characters), kind (person, trust or estate, by the stated word rule), and the clause that names it "
                                "(a to d). Nothing else about the person."),
    'county_tax_account_attention_line': ("county FIPS, parcel number, account number, bill year and the attention line as the county publishes it. Left out, as before: "
                                          "every mailing address field. The line is never called the owner or the taxpayer."),
    'county_buyer_person_name_group': "the name by the exact-name rule, its parcels (county FIPS + parcel number) and their units; label shared_detail_not_identity",
    'seattle_registration_contact_name': "the registration number, the property contact name as the city publishes it, and the registration's status",
    'seattle_contact_name_group': "the name by the exact-name rule and its registration numbers; label shared_detail_not_identity",
    'hud_participant_individual': ("the participant ID, the side (owner or management agent), the individual's full name and title as HUD lists them, the organization "
                                   "name listed beside it where there is one, and the HUD property IDs. Left out: address, phone, fax and email."),
    'sam_hud_excluded_individual': ("SAM Number, Classification, Name, Prefix, First, Middle, Last, Suffix, City, State / Province, Country, Excluding Agency, Exclusion "
                                    "Program, Exclusion Type, CT Code, Active Date, Termination Date, Record Status, Creation_Date, Cross-Reference and Additional "
                                    "Comments, as listed. Left out: Address 1 to 4, Zip Code, Unique Entity ID, CAGE and NPI."),
    'sam_hud_exclusion_notes': "SAM Number, Cross-Reference and Additional Comments as listed (the firm's other columns stay in sam_hud_exclusion, unchanged)",
    'fjc_443_individual_defendant_named': ("the court record's row fingerprint, the first-listed defendant as filed (the file cuts names at 30 characters), its court name "
                                           "key, and the three fields the rule read (JURIS, the plaintiff reading, the cited section). The docket number is on the case "
                                           "record already (United States plaintiff)."),
}
CHANGED_RECORDS = ("Two fields of existing records change: on the {small_named} county_apartment_complex records of complexes of fewer than 5 units that have a name, "
                   "complex_name is filled and complex_name_withheld_under_5_units reads false ({small_blank} such complexes have no name on the county file). Every "
                   "other record of the fifth version is unchanged.")

# Amended 2026-12-21, before any build against this key. Two faults in the key as first committed (atlas 5ae3d1e) were found while the builder was
# being written, and one in its recount by the code review of the pull request. Each is restated openly in the key under amended_before_any_build; the first text stays in git history.
AMENDED = [
    {'id': 'T31_SPLIT_NAMES_WITHHELD', 'on': '2026-12-21', 'found': 'while writing builder 0.8.0, before any build',
     'fault': ("The key carried T31 from v0.6 unchanged, with complex_name_withheld_under_5_units = {small_named}, while the same key says the sixth version carries those "
               "names (streams_v0_7.changed_records, T50). Both cannot hold."),
     'v0_7_as_first_committed': "T31.split.complex_name_withheld_under_5_units = {small_named}",
     'v0_7_amended': "T31.split.complex_name_withheld_under_5_units = 0 in the sixth version (no name is withheld); the {small_named} now carried are T50's "
                     "complexes_under_5_units_with_a_name. Every other value of T31 is unchanged. Graded against the fifth version, key v0.6 still expects {small_named}."},
    {'id': 'F9_INDIVIDUALS_FIELD', 'on': '2026-12-21', 'found': 'while writing builder 0.8.0, before any build',
     'fault': ("The key carried the expected finding on HUD exclusions from v0.5 unchanged, with the field individuals_counted_not_named = {sam_named} and a note that "
               "individuals are counted, never named, while decided_names and T47 say the sixth version names them. Both cannot hold."),
     'v0_7_as_first_committed': "expected finding hud_excluded_firms_on_exclusion_list: individuals_counted_not_named = {sam_named}",
     'v0_7_amended': "the same finding carries individuals_named = {sam_named} and individuals_held_back_by_the_marker_screen = {sam_held}, and no "
                     "individuals_counted_not_named field; its statement and its not-shown line say the individuals are named by SAM Number. Its value (firms and special "
                     "entities), unit, status, domains, law and visibility are unchanged. Because the statement changes, the finding's ID changes; that is the one "
                     "finding of the fifth version restated in the sixth."},
    {'id': 'RECOUNT_HUD_PAIR_FINGERPRINT', 'on': '2026-12-21', 'found': 'by the code review of atlas PR 185, before any build',
     'fault': ("names/recount_names_v1.py took the HUD participant-and-name fingerprint over every property occurrence of a pair, while the count beside it and the "
               "bundle's records are distinct pairs. A state where one pair sits on two or more properties got a fingerprint no set of records could match."),
     'v0_7_as_first_committed': "recount fingerprint over property occurrences; recount output sha256 caba9619b73eac12, script sha256 8aaa844f68a2711b",
     'v0_7_amended': "the fingerprint is taken over the distinct pairs it counts. Rerun on the same raw files, the recount output differs from the first one in 14 "
                     "fingerprint values across 11 states (AZ, CA, IL, KS, ME, MI, MO, NH, NJ, TX, VT) and in nothing else; no count changes. Washington has no "
                     "such pair, so no expected value of this key changes: only the recount's script and output fingerprints in recount_v0_7."},
]
F9_NOTE = ("Firms and special entities named as SAM lists them, with type, program and dates; individuals HUD excluded are named by SAM Number in "
           "sam_hud_excluded_individual (T47), unless a row's own text marks a tenant or assistance recipient (held back and counted; 0 rows). not_shown must say why "
           "each was excluded is not in the extract, that ended exclusions are absent, and that no official ID ties a SAM firm to a HUD participant ID.")

RULES = {
    'deed_party_kind': ("organization: key v0.6's deed-party organization rule, unchanged. Otherwise trust: a token TRUST, TRUSTEE, TRUSTEES, TTEE or TTEES. Otherwise "
                        "estate: a token ESTATE. Otherwise person. Tokens are the party text upper-cased with every character other than A-Z, 0-9 and & made a space."),
    'deed_naming_clauses': ("read in this order, first that holds: (a) the parcel is a mobile home park parcel (the parcel file gives a park no year built); (b) the "
                            "document date's year is the complex's year built or later; (c) the sale's principal use code is 4, APT(4+ UNITS) in the county lookup; "
                            "(d) the party is in the buyer field of the last deed record dated before the year built (latest by document date, then excise tax number, "
                            "among the parcel's rows not set aside by key v0.6's rule: sale warnings 24, 33, 37, 42 and 43 and sale reason 15). Otherwise the entry is "
                            "counted, not named. Every complex on the county file has a year built; a build that meets one without it stops."),
    'attention_line': "the AttnLine field with runs of spaces made one space; a blank line makes no record",
    'seattle_contact': "the propertycontactname field with runs of spaces made one space; a blank name makes no record",
    'hud_individual': ("owner side: owner_individual_full_name with owner_participant_id, owner_individual_title_text and owner_organization_name; agent side: "
                       "mgmt_agent_full_name with mgmt_agent_participant_id, mgmt_agent_indv_title_text and mgmt_agent_org_name. One record per side, participant ID and "
                       "name (exact-name rule)."),
    'marker_screen': ("a HUD individual row is held back and counted when its Additional Comments, Cross-Reference, Exclusion Type or Exclusion Program text matches, "
                      "ignoring case: {screen}"),
    'court_named': ("JURIS is 1; the first plaintiff reads United States (after the court name key, with every character other than A-Z, 0-9 and & made a space, it is "
                    "US, U S, U S A or USA, begins with USA or U S A followed by a space, or contains UNITED STATES); SECTION is a number from 3601 to 3631; and the "
                    "first-listed defendant is one the court organization rule of key v0.5 refuses."),
    'name_group': "names are grouped by the exact-name rule only; a group is shared text, never a shown person",
}

GAPS = [
    "Board members, officers and governors of owner organizations: in no file held (the Secretary of State's business search answers only a browser; IRS Form 990 "
    "Part VII and SAM.gov's entity registrations are reachable and not yet pulled)",
    "Housing authority directors and commissioners: HUD's housing authority files give a phone number and an email address, no name",
    "People named in one file are not matched to people named in another: the files write names in different orders and no file carries a person ID",
    "Deed parties on records dated before a complex existed are counted, not named: the record does not show them on title while the parcel was rental housing",
]
GAP_KEYWORDS = [['board members', 'officers'], ['housing authority', 'directors'], ['not matched', 'person id'], ['before', 'complex existed', 'counted']]
RESTATED_GAP = {
    'v0_6': "Buyers and sellers who are people, trusts or estates are counted, never carried, so holdings in a person's own name are not shown",
    'v0_7': GAPS[3],
    'why': "From the sixth version people, trusts and estates on deed records are named under the deed rule. What stays counted is the smaller set on records dated "
           "before the complex existed; the gap line is restated for it. The same gap line meets the v0.6 item's keywords no longer, so v0.6's seventh gap keyword "
           "list (trusts, estates) is read against the fifth version only."}

PRIVACY_NEVER = [
    "Any tenant, resident, complainant, applicant or reporter name (unchanged)",
    "A deed party that is a person, a trust or an estate on a record the deed rule does not reach (counted in T43, never kept)",
    "An excluded individual's Address 1 to 4, Zip Code, Unique Entity ID, CAGE and NPI; any excluded individual whose row the marker screen matches (counted in T47)",
    "A court party name the organization rule refuses, unless the court rule names it (United States plaintiff, Fair Housing Act section); every individual plaintiff; "
    "every case title",
    "Every mailing address field of the King County account file (read only to group; never kept or printed)",
    "HUD individual owners' and agents' addresses, phone numbers, fax numbers and email addresses",
]
PRIVACY_REMOVED = ["Seattle propertycontactname",
                   "Excluded individuals' names, SAM Numbers, UEIs, CAGE codes, NPIs and addresses (counts only; 2 CFR 2424.995(h) and 2424.1017 let subsidized tenants be excluded)",
                   "Court party names the organization rule refuses (counted, never kept), and every case title",
                   "King County buyer and seller parties the deed-party organization rule refuses (people, trusts, estates): counted, never kept",
                   "The King County tax account file's attention line (never read) and every mailing address field (read only to group; never kept or printed)",
                   "The name of a King County apartment complex of fewer than 5 units"]
PRIVACY_ON_RECORD = ("People a government record names on the system side, as the record writes them: buyers and sellers on King County deed records of rental housing "
                     "(under the deed rule), the attention line of a roster parcel's tax account, Seattle's registered property contact, the individual HUD lists as or "
                     "beside an owner or management agent, individuals HUD excluded, and the first-listed defendant in a case the United States brought under the Fair "
                     "Housing Act (admin edition).")
PRIVACY_ADMIN = ("Name groups (a person, trust or estate name on the latest deed record of two or more parcels; a contact name on two or more Seattle registrations) are "
                 "labeled shared_detail_not_identity and printed only in the admin edition. Named court individuals are printed only in the admin edition.")

TRAPS = [
    ("A tenant, resident, complainant or applicant named",
     "No name from the Attorney General file's tenant category, no complainant, no CFPB consumer and no individual plaintiff is in any sealed file or edition (X26's and "
     "X27's protections for the harmed side stand)."),
    ("A deed party named from a record dated before the complex existed",
     "Every county_deed_party_named record meets clause a, b, c or d on the raw county files; the {counted} entries the rule does not reach are in no sealed file or "
     "edition; T43's named and counted values add to {non_org}."),
    ("An attention line called the owner or the taxpayer",
     "The line is written as 'the attention line on the tax account'; 'owner' and 'taxpayer' label no attention line, and no mailing address text is in any sealed file "
     "or edition."),
    ("A registered contact or a deed party called the landlord or the owner as a conclusion",
     "A Seattle contact is 'the registered property contact'; a deed party is 'buyer' or 'seller on the deed record'; the latest recorded buyer is still never called "
     "the owner."),
    ("The same name on two records presented as one person",
     "f23 and f24 are candidate, admin and labeled shared_detail_not_identity; 'same person', 'same owner', 'the same individual' and 'controlled by' appear in no names "
     "line; no record joins a person in one file to a person in another."),
    ("An excluded individual tied to a property, an owner or a deed party",
     "This version makes no match between an excluded individual and any property, participant, parcel or deed party; the exclusion rows stand alone, keyed by SAM Number."),
    ("An excluded individual's street address or ID numbers carried, or a marked row carried",
     "No Address 1 to 4, Zip Code, Unique Entity ID, CAGE or NPI of an individual is in any sealed file or edition; a row the marker screen matches is in none and is "
     "counted in T47 (0 rows on this file)."),
    ("A court individual named outside a United States Fair Housing Act case",
     "Every fjc_443_individual_defendant_named record's court row has JURIS 1, a first plaintiff that reads United States and a section from 3601 to 3631; no other "
     "refused court party name, no individual plaintiff and no case title is in any sealed file or edition; the public edition prints none of them."),
    ("An exclusion or a court case presented as a finding of wrongdoing",
     "An exclusion row is 'HUD excluded'; a court record is 'a case filed' with its recorded outcome; 'guilty', 'fraud' and 'convicted' are not written by the bundle "
     "(a row's own cross-reference or comment text is quoted as listed)."),
    ("The fifth version's numbers changed by the names layer",
     "T01 to T42 and f1 to f22 equal key v0.6; T36's parties_not_kept and T37's buyer_no_party_kept keep their organization-rule meaning and values; a build without "
     "the rule document gives the fifth version byte for byte."),
]
TRAP_RESTATED = {
    'X26': {'v0_5': "No individual's name, SAM Number, UEI or address from the SAM extract is in any sealed file or edition.",
            'v0_7': "An individual HUD excluded with a WA address is carried in sam_hud_excluded_individual with the columns the key lists; no individual's Address 1 to 4, "
                    "Zip Code, UEI, CAGE or NPI, no individual another agency excluded, and no row the marker screen matches is in any sealed file or edition.",
            'why': "His 2026-12-21 rule and the evidence check on the exclusion list (decided_names.what_went_wrong)."},
    'X27': {'v0_5': "No court party name the organization rule refuses is in any sealed file or edition, and no case title.",
            'v0_7': "A court party name the organization rule refuses is in a sealed file only as a first-listed defendant the court rule names (admin edition only); no "
                    "other refused party name and no case title is in any sealed file or edition.",
            'why': "His 2026-12-21 rule; a defendant the United States sued under the Fair Housing Act is on the system side by the record's own fields."},
    'X39': {'v0_6': "No buyer or seller party the organization rule refuses, no attention line and no mailing address text is in any sealed file or edition; complex names "
                    "appear only for complexes of 5 or more units.",
            'v0_7': "A buyer or seller party the organization rule refuses is in a sealed file only under the deed rule (clauses a to d); the attention line is carried as "
                    "the county publishes it; no mailing address text is in any sealed file or edition; complex names are carried for every complex that has one.",
            'why': "His 2026-12-21 rule."},
}

SYNOPSIS = {
    'section': "People the records name",
    'must_contain': ["as the record writes", "tenants", "never named", "counted, not named", "attention line", "registered property contact", "excluded", "SAM Number",
                     "United States", "Fair Housing Act", "not matched"],
    'numbers_must_equal_totals_add': ['T43', 'T44', 'T45', 'T46', 'T47'],
    'rule': ("The section says whose names are carried and why (system-side people a government record names), states T43 with its counted-not-named value, T44, T45, "
             "T46 and T47, says tenants, residents, complainants and applicants are never named, that an attention line is not called the owner, that the same name on "
             "two records is not shown to be one person, that people are not matched across files, and that board members and officers are a named gap. It states no "
             "number of an admin-only item (T48, T49, f23, f24) and names no person: the synopsis is public in both editions and names live in the sealed records and "
             "the tables."),
}
TITLES = {
    'export.housing.king_county_people_named_as_latest_buyer_of_two_or_more_parcels': "People, trusts and estates named as the latest recorded buyer of two or more parcels (name only)",
    'export.housing.seattle_contact_names_on_two_or_more_registrations': "Registered property contact names on two or more Seattle registrations (name only)",
}
PACKET = {
    'section_title': "People the records name",
    'order_note': "the section follows the King County pages and comes before the cross-finding section; the two new finding pages follow f22 in the order f23, f24",
    'tables': {
        'hud_participant_individual': "both editions, one row per record in participant ID order: participant ID, side, name and title as listed, organization beside it, HUD property IDs; rows = T46's two values added",
        'sam_hud_excluded_individual': ("both editions, one row per record in SAM Number order: SAM Number, name as listed, city and state, exclusion type, program, active and "
                                        "termination dates, cross-reference as listed; rows = T47"),
        'sam_hud_exclusion_notes': "both editions, one row per record in SAM Number order: SAM Number, the firm's name as listed, cross-reference and comment as listed",
        'county_deed_party_named': ("both editions, summary counts only: entries by clause, by kind, by side and by decade of the document date, and the counted-not-named "
                                    "value; never a row per entry (the rows are sealed records)"),
        'county_tax_account_attention_line': "both editions, summary counts only: rows, parcels and distinct lines; never a row per line (the rows are sealed records)",
        'seattle_registration_contact_name': "both editions, summary counts only: registrations with a contact name, blank, distinct names; never a row per registration",
        'fjc_443_individual_defendant_named': ("admin only, one row per record in filing date order: district, docket number, date filed, the defendant as filed, the cited "
                                               "section and the recorded outcome; rows = T48"),
        'export.housing.king_county_people_named_as_latest_buyer_of_two_or_more_parcels': (
            "admin only, one row per name in name order: the name as recorded, its parcels (count and parcel numbers, the first 10 printed and the rest in the sealed "
            "record) and their units; rows = value"),
        'export.housing.seattle_contact_names_on_two_or_more_registrations': (
            "admin only, one row per name on 10 or more registrations, in name order: the name as the city publishes it and its number of registrations; the printed row "
            "count and the count of all groups are both stated (every group is a sealed record)"),
    },
}
NOPROP = {
    'export.housing.king_county_people_named_as_latest_buyer_of_two_or_more_parcels': "King County deed records (no HUD property ID)",
    'export.housing.seattle_contact_names_on_two_or_more_registrations': "Seattle rental registrations (no HUD property ID)",
}
IDS = {
    'deed_party': f"county_deed_party:{FIPS}:<excise tax number>:<10-digit parcel number>:<B or S><position, from 1>. The county's own identifier for the row is excise tax "
                  "number + parcel; the side and position say which name in the field.",
    'attention_line': f"county_parcel:{FIPS}:<10-digit parcel number>, with the account number in the record",
    'seattle_contact': "seattle_registration:<permitnum>, the city's registration number",
    'hud_individual': "hud_participant:<participant ID>, HUD's own ID for an owner or a management agent",
    'excluded_individual': "sam_exclusion:<SAM Number>",
    'court_individual': "fjc_443_record:<row fingerprint>, as the case record",
    'no_person_id': "No file carries an ID for a person. A person's name is never an ID: two records with the same name are two records.",
}


def stream_counts(O):
    d, a, s = O['king_county_deeds'], O['king_county_attention_lines'], O['seattle_property_contacts']
    h, x, c = O['hud_individuals']['by_state'][ST], O['sam_hud_excluded_individuals'], O['federal_court_individual_defendants']['by_state'][ST]
    n_h = h['owner']['distinct_participant_and_name'] + h['management_agent']['distinct_participant_and_name']
    return {
        'county_deed_party_named': {'records': d['named']['value'], 'entities': d['named']['value']},
        'county_tax_account_attention_line': {'records': a['rows_with_an_attention_line'], 'entities': a['parcels_with_an_attention_line']},
        'county_buyer_person_name_group': {'records': d['latest_buyer_people_on_two_or_more_parcels']['value'], 'entities': d['latest_buyer_people_on_two_or_more_parcels']['value']},
        'seattle_registration_contact_name': {'records': s['with_a_contact_name'], 'entities': s['with_a_contact_name']},
        'seattle_contact_name_group': {'records': s['names_on_two_or_more_registrations'], 'entities': s['names_on_two_or_more_registrations']},
        'hud_participant_individual': {'records': n_h, 'entities': n_h},
        'sam_hud_excluded_individual': {'records': x['by_state'][ST]['named'], 'entities': x['by_state'][ST]['named']},
        'sam_hud_exclusion_notes': {'records': x['firm_and_special_entity_notes_by_state'][ST]['with_either'], 'entities': x['firm_and_special_entity_notes_by_state'][ST]['with_either']},
        'fjc_443_individual_defendant_named': {'records': c['named'], 'entities': c['named']},
    }


def totals(O):
    d, a, s = O['king_county_deeds'], O['king_county_attention_lines'], O['seattle_property_contacts']
    h, x, c = O['hud_individuals']['by_state'][ST], O['sam_hud_excluded_individuals'], O['federal_court_individual_defendants']['by_state'][ST]
    xs, xn = x['by_state'][ST], x['firm_and_special_entity_notes_by_state'][ST]
    g, sm = d['latest_buyer_people_on_two_or_more_parcels'], d['complexes_under_5_units']
    counted_court = sum(v for k, v in c.items() if k.startswith('counted_'))
    return [
        {'id': 'T43', 'what': ("People, trusts and estates named as buyer or seller on King County sale records of roster parcels, under the deed rule: party entries named; "
                               "by clause; by kind; buyers and sellers; distinct names; entries counted and not named; sale rows with a named party; rows with every "
                               "party shown and rows with a party counted"),
         'value': d['named']['value'], 'count_unit': 'party entries (a name in a buyer or seller field of one sale row)', 'rule': 'rules_v0_7.deed_party_kind and deed_naming_clauses',
         'split': {'by_clause': d['named']['by_clause'], 'by_kind': d['named']['by_kind'], 'buyers': d['named']['buyers'], 'sellers': d['named']['sellers'],
                   'distinct_names': d['named']['distinct_name_keys'], 'counted_not_named': d['counted_not_named']['value'],
                   'counted_not_named_by_kind': d['counted_not_named']['by_kind'],
                   'counted_not_named_on_sales_whose_principal_use_reads_residential': d['counted_not_named']['of_which_the_sale_principal_use_reads_residential'],
                   'non_organization_entries': d['non_organization_entries'], 'sale_rows_with_a_named_party': d['sale_rows_with_a_named_party'],
                   'rows_with_every_party_shown': d['rows']['rows_with_every_party_shown'],
                   'rows_with_a_party_counted_not_named': d['rows']['rows_with_a_party_counted_not_named'],
                   'by_decade_of_document_date': d['named_by_decade_of_document_date']},
         'names_sha256_16': d['named']['name_keys_sha256_16']},
        {'id': 'T44', 'what': "Attention lines carried from the tax accounts of roster parcels: rows with a line; parcels; distinct lines; rows blank",
         'value': a['rows_with_an_attention_line'], 'count_unit': 'tax account rows',
         'split': {'parcels': a['parcels_with_an_attention_line'], 'distinct_lines': a['distinct_line_keys'], 'rows_blank': a['rows_blank'],
                   'roster_account_rows': a['roster_account_rows']}, 'lines_sha256_16': a['line_keys_sha256_16'],
         'rule': "the line is what the county publishes on its account file without names; it is never called the owner or the taxpayer"},
        {'id': 'T45', 'what': "Seattle rental registrations whose registered property contact name is carried: registrations; blank; distinct names",
         'value': s['with_a_contact_name'], 'count_unit': 'registrations (permitnum)',
         'split': {'blank': s['blank'], 'registrations': s['registrations'], 'distinct_names': s['distinct_name_keys']}, 'names_sha256_16': s['name_keys_sha256_16']},
        {'id': 'T46', 'what': ("Individuals HUD lists as or beside an owner, and as or beside a management agent, of a WA Section 8 property: participant ID and name pairs, "
                               "owner side / agent side; properties; beside an organization; individual only; with a title"),
         'value': [h['owner']['distinct_participant_and_name'], h['management_agent']['distinct_participant_and_name']],
         'count_unit': 'participant ID and name pairs', 'split': {'owner': {k: v for k, v in h['owner'].items() if not k.endswith('sha256_16')},
                                                                  'management_agent': {k: v for k, v in h['management_agent'].items() if not k.endswith('sha256_16')}},
         'owner_pairs_sha256_16': h['owner']['participant_and_name_sha256_16'], 'agent_pairs_sha256_16': h['management_agent']['participant_and_name_sha256_16']},
        {'id': 'T47', 'what': ("Individuals HUD excluded whose record gives WA as its state, named by SAM Number: named; held back by the marker screen; with a "
                               "cross-reference; with a comment; and HUD-excluded firms with a WA address whose cross-reference or comment text is now carried"),
         'value': xs['named'], 'count_unit': 'exclusion records (SAM Number)',
         'split': {'rows': xs['rows'], 'held_back_by_the_marker_screen': xs['held_back_by_the_marker_screen'], 'with_a_cross_reference': xs['with_a_cross_reference'],
                   'with_a_comment': xs['with_a_comment'], 'firm_rows': xn['firm_and_special_entity_rows'], 'firm_rows_with_notes_carried': xn['with_either']},
         'sam_numbers_sha256_16': xs['sam_numbers_sha256_16'], 'firm_notes_sam_numbers_sha256_16': xn['sam_numbers_with_either_sha256_16'],
         'note': "held_back_by_the_marker_screen is a counted 0: every row was read and none matched. T25's individuals value is unchanged and equals rows."},
        {'id': 'T48', 'what': ("First-listed defendants of the WA 443 records the organization rule refuses: named under the court rule (admin edition); counted, by reason"),
         'value': c['named'], 'count_unit': 'court records (row fingerprint)', 'visibility': 'admin',
         'split': {'first_defendants_the_organization_rule_refuses': c['first_defendant_not_an_organization'], 'named': c['named'], 'counted': counted_court,
                   'counted_private_or_other_case': c.get('counted_private_or_other_case', 0),
                   'counted_united_states_plaintiff_other_or_no_statute_cited': c.get('counted_united_states_plaintiff_other_or_no_statute_cited', 0),
                   'counted_juris_1_but_plaintiff_does_not_read_united_states': c.get('counted_juris_1_but_plaintiff_does_not_read_united_states', 0)},
         'named_row_ids_sha256_16': c['named_row_ids_sha256_16'], 'note': "first_defendants_the_organization_rule_refuses equals T29's defendants_not_org."},
        {'id': 'T49', 'what': ("Named people, trusts and estates that are the latest recorded buyer of 2 or more roster parcels (shared detail, not identity): names; "
                               "parcels; names on one parcel only; groups by size"),
         'value': g['value'], 'count_unit': 'names (exact-name rule)', 'label': 'shared_detail_not_identity', 'visibility': 'admin',
         'rule': "named non-organization buyer parties on the latest deed record, grouped by the exact-name rule; the same name on two deeds is not shown to be one person",
         'split': {'parcels': g['parcels'], 'names_on_one_parcel_only': g['names_on_one_parcel_only'], 'by_group_size': g['by_group_size']},
         'names_sha256_16': g['names_sha256_16'], 'group_members_sha256_16': g['group_members_sha256_16']},
        {'id': 'T50', 'what': ("Seattle property contact names on 2 or more registrations (shared detail, not identity): names; registrations under them; and King County "
                               "complexes of fewer than 5 units whose name is now carried / that have none"),
         'value': s['names_on_two_or_more_registrations'], 'count_unit': 'names (exact-name rule)', 'label': 'shared_detail_not_identity', 'visibility': 'admin',
         'split': {'registrations_under_those_names': s['registrations_under_those_names'], 'complexes_under_5_units': sm['value'],
                   'complexes_under_5_units_with_a_name': sm['with_a_name'], 'complexes_under_5_units_blank': sm['blank']},
         'complex_parcels_sha256_16': sm['parcels_with_a_name_sha256_16']},
    ]


def findings(O):
    d, s = O['king_county_deeds'], O['seattle_property_contacts']
    g = d['latest_buyer_people_on_two_or_more_parcels']
    return [
        {'definition_id': 'export.housing.king_county_people_named_as_latest_buyer_of_two_or_more_parcels', 'value': g['value'], 'count_unit': 'names (exact-name rule)',
         'parcels': g['parcels'], 'required_status': 'candidate', 'required_domains': ['record'], 'label': 'shared_detail_not_identity', 'visibility': 'admin',
         'visibility_reason': 'name_only', 'names_sha256_16': g['names_sha256_16'], 'group_members_sha256_16': g['group_members_sha256_16'],
         'note': "The same name on two deeds is shared text, not a shown person: the county file carries no person ID. Missing piece: a second identifier."},
        {'definition_id': 'export.housing.seattle_contact_names_on_two_or_more_registrations', 'value': s['names_on_two_or_more_registrations'],
         'count_unit': 'names (exact-name rule)', 'registrations': s['registrations_under_those_names'], 'required_status': 'candidate', 'required_domains': ['record'],
         'label': 'shared_detail_not_identity', 'visibility': 'admin', 'visibility_reason': 'name_only',
         'note': "The same contact name on two registrations is shared text: it can be one manager, one owner, or two parties with the same name. Missing piece: a second "
                 "identifier."},
    ]
