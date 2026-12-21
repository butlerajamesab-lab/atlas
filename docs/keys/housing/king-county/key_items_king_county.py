"""The King County land-and-owners items WA_HOUSING_BUNDLE_KEY carries from v0.6 on.

Every value comes from king_county_recount_v1_output.json (the independent recount over the raw county files); nothing is typed in
by hand. Used by make_wa_housing_key_v0_6.py. A second county gets its own recount and its own items module in the same shape:
the stream names, ID forms and rules below are written for "a county", and only the values, sources and the present-use codes are
King County's.
"""

FIPS = '53033'

DECIDED = {
    'by': "Alexander, 2026-12-20 00:15 UTC (his directive): the spine of the housing lane is land and owners, county + parcel number + address, with HUD as "
          "an overlay; Vector A starts with King County. The county's sites were allowed on 2026-12-21 at 05:36 UTC; the decline recorded on Dec 20 was an "
          "accidental tap (his words, 05:35 UTC: \"I must have accidentally pushed it then\").",
    'decided_by_the_builder_his_to_reverse': [
        "Buyers and sellers: a party's name is kept only when the deed-party organization rule accepts it (a legal form, a business word or a government "
        "phrase). People, trusts and estates are counted and never kept. His real-estate-spine words (2026-12-20 23:48 UTC, elder-care lane: name landlords "
        "and the people behind them) lean the other way; this layer holds back because the roster includes {under5} complexes of fewer than 5 units, where a "
        "buyer can be a person buying a home with a rental unit, and because the county's download terms bar lists of individuals for commercial purposes. "
        "One word from him adds individual deed parties for complexes of 5 or more units.",
        "The roster is the county's apartment complex file plus every parcel whose present use is Mobile Home Park. Single-family, condominium-unit and "
        "single mobile-home parcels are not read.",
        "A complex's name is carried only for complexes of 5 or more units.",
        "The tax account file's attention line is never read. Its mailing address is read only to group roster parcels whose tax bills go to the same "
        "address; the address text is never kept or printed, and the groups are admin-only shared detail.",
        "The assessor's quality, condition, appeal, location and view fields are not carried (they are the assessor's ratings).",
        "The latest deed record's buyer is called the latest recorded buyer, never the owner: the county's bulk account file carries no taxpayer name."],
    'reversible': "Each line above is a choice made to follow his stated rules; one word from him reverses any of them."}

SOURCES = {
    'from': "King County Department of Assessments, Assessor's data download (https://info.kingcounty.gov/assessor/DataDownload/default.aspx); files at "
            "https://aqua.kingcounty.gov/extranet/assessor/<File Name>.zip; server Last-Modified 2026-12-19",
    'retrieved': '2026-12-21T06:52Z',
    'files': {'Apartment Complex.zip': {'sha256': 'e289d91a4de7ed198efeaa3a150512e6a89fdb1e63bbc767ec2181c4a441fce6', 'bytes': 318077, 'member': 'EXTR_AptComplex.csv'},
              'Parcel.zip': {'sha256': 'e9d15472bdf9d6bb4a93ad583831652c2d93e9ec7972bb965e383a40161ec94e', 'bytes': 31944461, 'member': 'EXTR_Parcel.csv'},
              'Real Property Account.zip': {'sha256': '75ff1923ebc8ca293d3769a304f660ec3764b02bbcd701bb19eb9c661235ab93', 'bytes': 18763370, 'member': 'EXTR_RPAcct_NoName.csv'},
              'Real Property Sales.zip': {'sha256': '19e4fd179fc83e054f4e54ee9db7eae3d4edf4dd77900ffb1e7f2f12c6ebcdb3', 'bytes': 151708544, 'member': 'EXTR_RPSale.csv'},
              'Lookup.zip': {'sha256': 'c55dd89ca4781cdb2657f752d87eb3838ff0745a4b9de5b2be11d9060e938c82', 'bytes': 16391, 'member': 'EXTR_LookUp.csv'},
              'kc_assessor_data_download_page.html': {'sha256': '9c206572c707980977ab803992b08a5882cad52c9d9d702e36ae412e1ebf56a6', 'bytes': 69113,
                                                      'note': "the county's download page with its disclaimer, saved as a document of the bundle"}},
    'definitions': {'from': "https://info.kingcounty.gov/assessor/datadownload/desc/<File Name>.doc (the county's record descriptions)",
                    'sha256_16': {'Apartment Complex.doc': '6376c9c04f8fd447', 'Lookup.doc': '9e24a4cfb55f7dec', 'Parcel.doc': 'effe93e31d0a1aea',
                                  'Real Property Account.doc': 'ab4361862cf5818a', 'Real Property Sales.doc': '43fec9a83a732d3f'},
                    'read_rule': "a .doc file's text is read as its bytes in Latin-1 with every character outside the printable ASCII range made a space and "
                                 "spaces collapsed; a definition quote must be found in that text"},
    'law': {'from': 'Washington State Legislature (app.leg.wa.gov), RCW and WAC as served 2026-12-21',
            'sha256_16': {'rcw_84.36.560.html': 'e8e1d0cbada306ea', 'rcw_35.82.210.html': 'ecfd653d18bf779f', 'rcw_82.45.010.html': 'f2161c055d566aec',
                          'rcw_82.45.060.html': '153d2c575e4989fe', 'rcw_82.45.150.html': '2dd25ee96db9acdd', 'rcw_84.40.020.html': '1107ea1be0d4e32d',
                          'rcw_42.56.070.html': 'ead546474e3b7de3', 'wac_458-61A-211.html': '916adf55b5c42245'}},
    'not_read': "Commercial Building.zip, Condo Complex and Units.zip and Unit Breakdown.zip were downloaded with the others and are not read by this layer."}

IDS = {'parcel': f"county_parcel:{FIPS}:<10-digit parcel number> (Major zero-filled to 6 + Minor zero-filled to 4). A parcel number is unique only inside its "
                 "county, so it is never written without the county's FIPS code.",
       'sale': f"county_sale:{FIPS}:<excise tax number>. The county's own unique identifier for a sale row is Excise Tax Number + Major + Minor; one sale is one excise number.",
       'no_official_id_to': "HUD property IDs, tax-credit project IDs, Seattle registration or code record numbers, Attorney General business IDs: none of these "
                            "files carries a parcel number, and the county files carry none of theirs."}

LAW = ['RCW 84.36.560', 'RCW 35.82.210', 'RCW 82.45.010', 'RCW 82.45.060', 'RCW 82.45.150', 'WAC 458-61A-211', 'RCW 84.40.020', 'RCW 42.56.070']
LAW_TEXT = {
    'RCW 84.36.560': "The real and personal property owned or used by a nonprofit entity in providing rental housing for qualifying households or used to provide "
                     "space for the placement of a mobile home for a qualifying household within a mobile home park is exempt from taxation if:",
    'RCW 35.82.210': "The property of an authority is declared to be public property used for essential public and governmental purposes and such property and an "
                     "authority shall be exempt from all taxes and special assessments of the city, the county, the state or any political subdivision thereof",
    'RCW 82.45.010': "The term \"sale\" also includes the transfer or acquisition within any 36 month period of a controlling interest in any entity with an "
                     "interest in real property located in this state for a valuable consideration.",
    'RCW 82.45.060': "There is imposed an excise tax upon each sale of real property.",
    'RCW 82.45.150': "The rules must prescribe and furnish a real estate excise tax affidavit form verified by both the seller and the buyer, or agents of each",
    'WAC 458-61A-211': "A transfer of real property is exempt from the real estate excise tax if it consists of a mere change in identity or form of ownership of an entity.",
    'RCW 84.40.020': "Such listing and all supporting documents and records shall be open to public inspection during the regular office hours of the assessor's office",
    'RCW 42.56.070': "This chapter shall not be construed as giving authority to any agency"}
LAW_NOTE = ("Each passage must be quoted from the file named in sources.law and found in it. RCW 42.56.070: the county's download page cites subsection (9) for the rule "
            "against lists of individuals for commercial purposes; the section as served on 2026-12-21 carries that rule in subsection (8). The bundle quotes the "
            "section as served and says which subsection the county cites.")
DEFINITION_QUOTES = {
    'Real Property Sales.doc': ["The unique identifier is Excise Tax Number + Major + Minor.",
                                "The number of records per sale depends upon the number of properties involved in the sale."],
    'Real Property Account.doc': ["There is usually one account per Major/Minor; however there may be up to three.", "T = Taxable; X = Exempt; O = Operating",
                                  "EX = exempt", "NP = non profit exemption", "MX = more than one reason applies"],
    'Apartment Complex.doc': ["This file contains one record for each apartment complex."]}

ORG_RULE = ("A buyer or seller field is split into parties at each '+'. A party is kept, as recorded with outer spaces trimmed, only if, in upper case with every "
            "character other than A-Z, 0-9 and & made a space, it has a token in the legal-form list or the business-word list, or contains one of the phrases as "
            "whole words. Parties it refuses are counted, never kept. Legal forms: {forms}. Business words: {business}. Phrases: {phrases}. Left out on purpose: "
            "{left_out}. Initials are not joined before the test, so a person's initials never read as a legal form.")

STREAMS = {
    'county_apartment_complex': 'one record per row of the apartment complex file; entity = the parcel',
    'county_mobile_home_park_parcel': 'one record per parcel whose present use is Mobile Home Park; entity = the parcel',
    'county_tax_account': 'one record per roster row of the account file; entity = the parcel (a parcel can have up to three accounts)',
    'county_sale': 'one record per roster row of the sale file (excise tax number + parcel); entity = the sale',
    'county_latest_deed_record': 'made in this bundle: one record per roster parcel with a deed record left after the set-aside rule; entity = the parcel',
    'county_buyer_name_group': 'admin, made in this bundle: one record per kept buyer name on the latest deed record of 2 or more roster parcels',
    'county_tax_mail_group': 'admin, made in this bundle: one record per group of 2 or more roster parcels whose tax accounts share a mailing address (the address is not in the record)',
    'county_hud_address_match': 'admin, made in this bundle: one record per street text + ZIP shared by a HUD Section 8 property in the county and a complex',
    'county_lihtc_address_match': 'admin, made in this bundle: one record per street text + ZIP shared by a tax-credit project and a complex',
    'county_seattle_registration_address_match': 'admin, made in this bundle: one record per street text + ZIP shared by a Seattle rental registration and a complex',
    'county_seattle_code_address_match': 'admin, made in this bundle: one record per street text + ZIP shared by a Seattle LandLord/Tenant code record and a complex',
    'county_mhp_ag_name_match': "admin, made in this bundle: one record per mobile home park property name equal to an Attorney General manufactured-home landlord business name"}

FIELDS_KEPT = {
    'county_apartment_complex': "county FIPS, parcel number, complex name (5 or more units only), number of buildings, stories and units, year built, the address as "
                                "the county writes it, and from the parcel file the present use in the lookup's words, district name and property type. Left out: "
                                "the assessor's quality, condition, appeal, location and view fields.",
    'county_tax_account': "county FIPS, parcel number, account number, levy code, tax status, bill year, new construction flag, taxable value reason, appraised land "
                          "and improvement values, taxable land and improvement values. Left out: the attention line and every mailing address field.",
    'county_sale': "county FIPS, excise tax number, parcel number, document date, sale price, recording number, and in the lookup's words property type, principal "
                   "use, sale instrument, sale reason, property class and each sale warning; the affidavit's forest land, current use, nonprofit use and historic "
                   "property marks; kept buyer and seller organizations as recorded, and the number of buyer and seller parties not carried. Left out: every party "
                   "the organization rule refuses, and the plat fields."}


def _f(n):
    return f'{n:,}'


def totals(o):
    """T31 to T42 from the recount output."""
    t31, t32, t33, t34, t35, t36, t37, t38, t39, t40, t41, t42 = (o[f'T{i}'] for i in range(31, 43))
    par = f'parcels (county {FIPS} + parcel number)'
    return [
        {'id': 'T31', 'what': "King County apartment complexes on the assessor's apartment complex file: complexes; units; under 5 units and 5 or more; complexes whose "
                              "address is blank, has a ZIP, or has no ZIP; complexes with no name; names withheld (under 5 units)",
         'value': t31['value'], 'rows': t31['rows'], 'count_unit': par,
         'rule': "one row per complex and per parcel (the count of rows and of distinct parcel numbers is the same); units = the file's number of units; every complex is "
                 "on the parcel file; present use and district come from the parcel file",
         'split': {k: t31[k] for k in ('units', 'complexes_under_5_units', 'complexes_5_or_more_units', 'address_blank', 'address_with_zip', 'address_without_zip',
                                       'complex_name_blank', 'complex_name_withheld_under_5_units')},
         'detail': {'by_present_use': t31['by_present_use'], 'by_district': t31['by_district']}, 'parcel_ids_sha256_16': t31['parcel_ids_sha256_16']},
        {'id': 'T32', 'what': "King County parcels whose present use is Mobile Home Park: parcels; with a property name; also on the apartment complex file",
         'value': t32['value'], 'count_unit': par,
         'rule': "parcel file rows whose present use is lookup 102 code 38 (Mobile Home Park); a park can lie on more than one parcel, so parcels are not parks",
         'split': {'with_property_name': t32['with_property_name'], 'also_on_apartment_file': t32['also_on_apartment_file']},
         'detail': {'by_district': t32['by_district'], 'by_property_type': t32['by_prop_type'], 'parcel_file_rows': t32['parcel_file_rows']},
         'parcel_ids_sha256_16': t32['parcel_ids_sha256_16']},
        {'id': 'T33', 'what': "Tax account rows of the roster parcels (bill year 2026): rows; distinct account numbers; account numbers on two rows; parcels with an "
                              "account, without one, and with more than one; by tax status and taxable value reason, for complexes and for parks",
         'value': t33['value'], 'count_unit': 'tax account rows',
         'rule': "rows of the account file whose parcel is on the roster; T = Taxable, X = Exempt as the county defines them; values are the county's appraised and "
                 "taxable values for the most recently certified roll; no tax amount is computed (levy rates are not read)",
         'split': {'distinct_account_numbers': t33['distinct_account_numbers'], 'account_numbers_on_more_than_one_row': t33['account_numbers_on_more_than_one_row'],
                   'parcels_with_account': t33['parcels_with_account'], 'parcels_without_account': t33['parcels_without_account'],
                   'parcels_with_more_than_one_account': t33['parcels_with_more_than_one_account'], 'bill_year': 2026},
         'detail': {'apartment_complexes': t33['apartments'], 'mobile_home_parks': t33['mobile_home_parks'],
                    'parcels_without_account_ids': t33['parcels_without_account_ids'],
                    'parcels_of_account_numbers_on_two_rows': sorted(p for x in t33['duplicate_account_detail'] for p in x['parcels']),
                    'account_file_rows': t33['account_file_rows']}},
        {'id': 'T34', 'what': "Sale records of the roster parcels: rows; distinct sales; parcels with a sale record and without; rows and sales with a price above 0; "
                              "sales covering more than one roster parcel; sales that also cover parcels outside the roster",
         'value': t34['value'], 'count_unit': 'sale records (excise tax number + parcel)',
         'rule': "rows of the sale file whose parcel is on the roster; a sale = one excise tax number; a sale's price and date repeat on each of its rows, so a price is "
                 "counted once per sale and no price total is taken over rows; a sale that also covers parcels outside the roster carries one price for all of them",
         'split': {k: t34[k] for k in ('distinct_sales', 'parcels_with_a_sale_record', 'parcels_without_a_sale_record', 'rows_price_above_0', 'sales_price_above_0',
                                       'sales_with_more_than_one_roster_parcel', 'sales_that_also_include_parcels_outside_the_roster')},
         'dates': t34['dates'],
         'detail': {'rows_by_kind': t34['rows_by_kind'], 'by_instrument': t34['by_instrument'], 'by_reason': t34['by_reason'],
                    'sale_file_rows': t34['sale_file_rows'], 'sale_file_distinct_excise_numbers': t34['sale_file_distinct_excise_numbers']}},
        {'id': 'T35', 'what': "The assessor's sale warnings on those rows: rows with at least one warning; sales with one; rows with none; rows and sales by warning code",
         'value': t35['value'], 'count_unit': 'sale records (excise tax number + parcel)',
         'rule': "the sale warning field is a list of codes read against lookup type 7; a warning is the assessor's own mark on a sale, made for valuing property, and "
                 "is printed in the lookup's words",
         'split': {'sales_with_a_warning': t35['sales_with_a_flag'], 'rows_without_a_warning': t35['rows_without_a_flag']},
         'detail': {'by_code': t35['by_code']}},
        {'id': 'T36', 'what': "Buyer and seller parties on those rows: distinct organization names kept, buyers / sellers; rows with a kept organization, with no party "
                              "kept, and blank; parties kept and not kept; rows mixing kept and not-kept parties; names at the file's 50-character cut",
         'value': [t36['buyer']['distinct_kept_names'], t36['seller']['distinct_kept_names']], 'count_unit': 'organization names (exact-name rule)',
         'rule': "the deed-party organization rule; distinct names by the exact-name rule; a party the rule refuses is counted in parties_not_kept and appears nowhere",
         'split': {'buyer_rows_with_a_kept_organization': t36['buyer']['rows_with_a_kept_organization'], 'buyer_rows_with_no_party_kept': t36['buyer']['rows_with_no_party_kept'],
                   'buyer_rows_blank': t36['buyer']['rows_blank'], 'seller_rows_with_a_kept_organization': t36['seller']['rows_with_a_kept_organization'],
                   'seller_rows_with_no_party_kept': t36['seller']['rows_with_no_party_kept'], 'seller_rows_blank': t36['seller']['rows_blank']},
         'detail': {'buyer': {k: v for k, v in t36['buyer'].items() if not k.endswith('sha256_16')}, 'seller': {k: v for k, v in t36['seller'].items() if not k.endswith('sha256_16')}},
         'buyer_names_sha256_16': t36['buyer']['kept_names_sha256_16'], 'seller_names_sha256_16': t36['seller']['kept_names_sha256_16']},
        {'id': 'T37', 'what': "Roster parcels with a latest deed record: parcels; complexes and parks; sale rows set aside; parcels whose only records are set aside; "
                              "parcels with no deed record; latest recorded buyer is a kept organization, no party kept, or blank; price above 0; marked corporate affiliates",
         'value': t37['value'], 'count_unit': par,
         'rule': "per parcel, the sale row with the latest document date (ties: the higher excise number) after setting aside rows the assessor marks 24 easement or "
                 "right-of-way, 33 lease or lease-hold, 37 securing of debt, 42 or 43 development rights, and rows whose sale reason is 15 Easement; the party on it is "
                 "the latest recorded buyer, never called the owner",
         'split': {k: t37[k] for k in ('apartment_complexes', 'mobile_home_parks', 'rows_set_aside', 'parcels_whose_only_records_are_set_aside', 'parcels_without_a_deed_record',
                                       'buyer_has_a_kept_organization', 'buyer_no_party_kept', 'buyer_blank', 'with_price_above_0', 'flagged_corporate_affiliates')},
         'detail': {'by_decade': t37['by_decade']}, 'excise_by_parcel_sha256_16': t37['excise_by_parcel_sha256_16']},
        {'id': 'T38', 'what': "Kept buyer names that are the latest recorded buyer of 2 or more roster parcels (shared detail, not identity): names; parcels; names on one "
                              "parcel only; groups by size",
         'value': t38['value'], 'count_unit': 'organization names (exact-name rule)', 'label': 'shared_detail_not_identity',
         'rule': "kept buyer parties on the latest deed record, grouped by the exact-name rule; the same name on two deeds is not shown to be the same company",
         'split': {'parcels': t38['parcels'], 'names_on_one_parcel_only': t38['names_on_one_parcel_only'], 'by_group_size': t38['by_group_size']},
         'names_sha256_16': t38['names_sha256_16'], 'group_members_sha256_16': t38['group_members_sha256_16']},
        {'id': 'T39', 'what': "Groups of 2 or more roster parcels whose tax accounts share a mailing address (shared detail, not identity): groups; parcels; addresses with "
                              "one roster parcel; groups by size; groups whose parcels' latest recorded buyers are 2 or more, and 5 or more, different organization names",
         'value': t39['value'], 'count_unit': 'address groups (named by lowest parcel number)', 'label': 'shared_detail_not_identity',
         'rule': "tax accounts grouped by address line + city/state + first 5 ZIP digits (upper case, other characters to spaces, spaces collapsed; a blank address line is "
                 "never grouped); groups are ordered by lowest parcel number, then their sorted parcel numbers, then the address key, and a group is named by its lowest "
                 "parcel number, with #1, #2, ... added in that order when more than one group has the same lowest parcel; the address is never kept; a shared mailing "
                 "address can be a tax agent, a lender or a manager and is never proof of a shared owner",
         'split': {k: t39[k] for k in ('parcels', 'addresses_with_one_roster_parcel', 'account_rows_with_blank_address_line', 'by_group_size',
                                       'groups_sharing_their_lowest_parcel_with_another', 'parcels_in_more_than_one_group', 'groups_with_the_same_parcels_as_another',
                                       'groups_whose_parcels_have_2_or_more_latest_buyer_names', 'groups_whose_parcels_have_5_or_more_latest_buyer_names')},
         'group_keys_sha256_16': t39['group_keys_sha256_16'], 'group_members_sha256_16': t39['group_members_sha256_16']},
        {'id': 'T40', 'what': "Street text + ZIP shared by a King County apartment complex and a HUD Section 8 property in King County (shared detail, not identity): "
                              "addresses; of the HUD address keys in the county; HUD properties and parcels matched; the same for tax-credit projects",
         'value': t40['hud']['addresses_matched'], 'of': t40['hud']['address_keys'], 'count_unit': 'addresses (street text + ZIP)', 'label': 'shared_detail_not_identity',
         'rule': "street text and 5-digit ZIP both required; upper case, every character other than A-Z, 0-9 and space made a space, spaces collapsed; no street suffix is "
                 "rewritten; the county side is the apartment file's address with its trailing ZIP split off; HUD side: address_line1_text + zip_code of properties whose "
                 "county_name_text is King; tax credits: proj_add + proj_zip of Washington projects; an address that does not match is not shown to be unassisted",
         'split': {'hud_king_county_properties': t40['hud']['king_county_properties'], 'hud_properties_matched': t40['hud']['hud_properties_matched'],
                   'parcels_matched_hud': t40['hud']['parcels_matched'],
                   'tax_credit': {k: t40['lihtc'][k] for k in ('wa_projects', 'address_keys', 'addresses_matched', 'projects_matched', 'parcels_matched')},
                   'county_side': t40['county_side']},
         'detail': {'parcels_by_hud_property': t40['hud']['parcels_by_hud_property']},
         'hud_property_ids_sha256_16': t40['hud']['hud_property_ids_sha256_16'], 'hud_rows_sha256_16': t40['hud']['rows_sha256_16'],
         'tax_credit_hud_ids_sha256_16': t40['lihtc']['hud_ids_sha256_16']},
        {'id': 'T41', 'what': "Street text + ZIP shared by a King County apartment complex and a Seattle LandLord/Tenant code record (shared detail, not identity): "
                              "addresses; code records and parcels matched; the same for Seattle rental registrations; complexes in the Seattle district",
         'value': t41['code_landlord_tenant']['addresses_matched'], 'of': t41['code_landlord_tenant']['address_keys'], 'count_unit': 'addresses (street text + ZIP)',
         'label': 'shared_detail_not_identity',
         'rule': "the same street text + ZIP rule; Seattle side: originaladdress1 + originalzip; code records are counted by recordnum; an address that does not match is "
                 "not shown to have no code record",
         'split': {'code_records_matched': t41['code_landlord_tenant']['code_records_matched'], 'parcels_matched_code': t41['code_landlord_tenant']['parcels_matched'],
                   'registrations': {k: t41['rrio'][k] for k in ('address_keys', 'addresses_matched', 'registrations_matched', 'parcels_matched')},
                   'seattle_district_complexes': t41['seattle_district_complexes'],
                   'seattle_district_complexes_with_street_and_zip': t41['seattle_district_complexes_with_street_and_zip']},
         'detail': {'code_records_by_year_opened': t41['code_landlord_tenant']['code_records_by_year_opened']},
         'parcels_sha256_16': t41['code_landlord_tenant']['parcels_sha256_16'], 'code_rows_sha256_16': t41['code_landlord_tenant']['rows_sha256_16']},
        {'id': 'T42', 'what': "Mobile home park property names equal to an Attorney General manufactured-home landlord business name (shared detail, not identity): names; "
                              "of the park names and the AG business names compared; parcels; complaints",
         'value': t42['value'], 'count_unit': 'names (exact-name rule)', 'label': 'shared_detail_not_identity',
         'rule': "the parcel file's property name of Mobile Home Park parcels and the business field of AG complaints in the manufactured-home landlord category, equal by "
                 "the exact-name rule; a park name is not a company, so a match says only that the two texts are the same",
         'split': {'park_names': t42['park_names'], 'ag_business_names': t42['ag_business_names'], 'parcels': t42['parcels'], 'complaints': t42['complaints']},
         'names_sha256_16': t42['names_sha256_16']}]


def findings(o):
    """f14 to f22."""
    f14, f15, f16, f17, t38, t39, t40, t41, t42 = o['f14'], o['f15'], o['f16'], o['f17'], o['T38'], o['T39'], o['T40'], o['T41'], o['T42']
    adm = {'required_status': 'candidate', 'required_domains': ['record'], 'label': 'shared_detail_not_identity', 'visibility': 'admin', 'visibility_reason': 'name_only'}
    P = 'export.housing.'
    return [
        {'definition_id': P + 'king_county_apartment_complexes_with_exempt_tax_account', 'value': f14['value'], 'count_unit': f'parcels (county {FIPS} + parcel number)',
         'units': f14['units'], 'required_status': 'found', 'required_domains': ['law', 'record'], 'required_law': ['RCW 84.36.560', 'RCW 35.82.210'], 'visibility': 'public',
         'statement_must_contain': [_f(f14['value']), _f(f14['units']), _f(f14['every_account_exempt']), _f(f14['some_accounts_exempt']),
                                    _f(f14['by_reason_on_exempt_rows'].get('EX', 0))],
         'parcel_ids_sha256_16': f14['parcel_ids_sha256_16'],
         'note': "An exemption is provided by law and is not a finding against any owner. not_shown must say: which law each exemption rests on is not in the file (the "
                 "reason on most exempt rows is EX, exempt, and no code stands for the RCW 84.14 multifamily exemption); whether an exemption's conditions are met; who the "
                 "taxpayer is (the bulk file carries no name); and that no tax amount is computed. The appraised value on exempt rows is the county's value, never called "
                 "tax lost or a subsidy amount."},
        {'definition_id': P + 'king_county_sales_marked_corporate_affiliates', 'value': f15['value'], 'count_unit': 'sales (excise tax number)',
         'rows': f15['rows'], 'parcels': f15['parcels'], 'required_status': 'found', 'required_domains': ['law', 'record'],
         'required_law': ['WAC 458-61A-211', 'RCW 82.45.010'], 'visibility': 'public',
         'statement_must_contain': [_f(f15['value']), _f(f15['parcels']), _f(f15['sales_price_above_0'])],
         'excise_numbers_sha256_16': f15['excise_numbers_sha256_16'],
         'note': "The mark is the assessor's (sale warning 11, CORPORATE AFFILIATES), made for valuing property; it is not a finding of common control. not_shown must say: "
                 "who controls either company; that a transfer of a controlling interest in a company leaves no deed and is not on this file (RCW 82.45.010); and that "
                 "people among the parties are counted, never named."},
        {'definition_id': P + 'king_county_bulk_portfolio_sales', 'value': f16['value'], 'count_unit': 'sales (excise tax number)',
         'rows': f16['rows'], 'parcels': f16['parcels'], 'required_status': 'found', 'required_domains': ['record'], 'visibility': 'public',
         'statement_must_contain': [_f(f16['value']), _f(f16['parcels']), _f(f16['sales_price_above_0'])],
         'excise_numbers_sha256_16': f16['excise_numbers_sha256_16'],
         'note': "Sale warning 59, BULK PORTFOLIO SALE, as the assessor marks it. Each sale's price is printed once. not_shown must say a sale's price can cover parcels "
                 "outside the roster, and that the mark is the assessor's."},
        {'definition_id': P + 'king_county_distress_sales', 'value': f17['value'], 'count_unit': 'sales (excise tax number)',
         'rows': f17['rows'], 'parcels': f17['parcels'], 'required_status': 'found', 'required_domains': ['record'], 'visibility': 'public',
         'statement_must_contain': [_f(f17['value']), _f(f17['parcels']), _f(f17['by_mark']['sale_reason_foreclosure'])],
         'excise_numbers_sha256_16': f17['excise_numbers_sha256_16'],
         'note': "Sales the assessor marks 13 bankruptcy (receiver or trustee), 14 sheriff or tax sale, 23 forced sale or 60 short sale, or whose sale reason is "
                 "Foreclosure. Summary counts only, in both editions: never a row per sale. not_shown must say who lost the property is not carried, and that a mark "
                 "says nothing about why."},
        {'definition_id': P + 'king_county_buyer_names_on_two_or_more_parcels', 'value': t38['value'], 'count_unit': 'organization names (exact-name rule)',
         'parcels': t38['parcels'], **adm, 'names_sha256_16': t38['names_sha256_16'], 'group_members_sha256_16': t38['group_members_sha256_16'],
         'note': "The same name on two deeds is shared text, not a shown company: no business registry ID is on the county file."},
        {'definition_id': P + 'king_county_tax_bills_sent_to_one_address', 'value': t39['value'], 'count_unit': 'address groups (named by lowest parcel number)',
         'parcels': t39['parcels'], **adm, 'group_keys_sha256_16': t39['group_keys_sha256_16'], 'group_members_sha256_16': t39['group_members_sha256_16'],
         'statement_must_contain': [_f(t39['value']), _f(t39['parcels']), _f(t39['groups_whose_parcels_have_2_or_more_latest_buyer_names'])],
         'note': "The address itself is in no sealed file. not_shown must say a shared mailing address can be a tax agent, a lender or a manager."},
        {'definition_id': P + 'king_county_parcels_at_hud_property_addresses', 'value': t40['hud']['addresses_matched'], 'count_unit': 'addresses (street text + ZIP)',
         'of': t40['hud']['address_keys'], 'hud_properties': t40['hud']['hud_properties_matched'], 'parcels': t40['hud']['parcels_matched'], **adm,
         'hud_property_ids_sha256_16': t40['hud']['hud_property_ids_sha256_16'], 'rows_sha256_16': t40['hud']['rows_sha256_16'],
         'note': "This is the only tie between the HUD overlay and the county land record, and it is address text. It joins the property grid as shared detail."},
        {'definition_id': P + 'seattle_landlord_tenant_records_at_king_county_complex_addresses', 'value': t41['code_landlord_tenant']['addresses_matched'],
         'count_unit': 'addresses (street text + ZIP)', 'code_records': t41['code_landlord_tenant']['code_records_matched'],
         'parcels': t41['code_landlord_tenant']['parcels_matched'], **adm, 'parcels_sha256_16': t41['code_landlord_tenant']['parcels_sha256_16'],
         'rows_sha256_16': t41['code_landlord_tenant']['rows_sha256_16'],
         'note': "Summary counts only in the readable edition (code records by year opened); the rows are sealed records. What a code record found is not carried."},
        {'definition_id': P + 'king_county_park_names_equal_ag_mh_landlord_business_names', 'value': t42['value'], 'count_unit': 'names (exact-name rule)',
         'parcels': t42['parcels'], 'complaints': t42['complaints'], **adm, 'names_sha256_16': t42['names_sha256_16'],
         'note': "A park's property name on the parcel file against the business named in a complaint: the same text, not a shown tie."}]


def entity_tables(o):
    f14, f16 = o['f14'], o['f16']
    P = 'export.housing.'
    return ({P + 'king_county_apartment_complexes_with_exempt_tax_account': {'rows': len(f14['district_table']), 'unit': 'city districts (summary counts)', 'district_table': f14['district_table']},
             P + 'king_county_sales_marked_corporate_affiliates': {'rows': None, 'unit': 'summary counts only', 'by_year': o['f15']['by_year']},
             P + 'king_county_bulk_portfolio_sales': {'rows': f16['value'], 'unit': 'sales (excise tax number)', 'first_row': f16['first_row'], 'rows_sha256_16': f16['rows_sha256_16']},
             P + 'king_county_distress_sales': {'rows': None, 'unit': 'summary counts only', 'by_year': o['f17']['by_year'], 'by_mark': o['f17']['by_mark']},
             P + 'king_county_buyer_names_on_two_or_more_parcels': {'rows': o['T38']['value'], 'unit': 'names (admin only)', 'parcels': o['T38']['parcels']},
             P + 'king_county_tax_bills_sent_to_one_address': {'rows': o['T39']['value'], 'unit': 'address groups (admin only)', 'parcels': o['T39']['parcels']},
             P + 'king_county_parcels_at_hud_property_addresses': {'rows': o['T40']['hud']['addresses_matched'], 'unit': 'addresses (admin only)',
                                                                   'properties': o['T40']['hud']['hud_properties_matched']},
             P + 'seattle_landlord_tenant_records_at_king_county_complex_addresses': {'rows': None, 'unit': 'summary counts only (admin only)',
                                                                                     'by_year_opened': o['T41']['code_landlord_tenant']['code_records_by_year_opened']},
             P + 'king_county_park_names_equal_ag_mh_landlord_business_names': {'rows': o['T42']['value'], 'unit': 'names (admin only)'}},
            {P + 'king_county_apartment_complexes_with_exempt_tax_account': "summary counts: one row per city district in name order (complexes with an exempt account, their "
                                                                            "units, exempt account rows), then counts by taxable value reason and by the assessor's present use; never a row per complex (the rows are sealed records)",
             P + 'king_county_sales_marked_corporate_affiliates': 'summary counts only: sales by year of the document date; never a row per sale',
             P + 'king_county_bulk_portfolio_sales': "one row per sale in excise number order: excise tax number, document date, the price once, the roster parcels on it and how "
                                                     "many parcels the sale covers in the whole file, kept buyer and seller organizations as recorded, and the number of parties not carried; rows = value",
             P + 'king_county_distress_sales': 'summary counts only, in both editions: sales by year and by mark; never a row per sale',
             P + 'king_county_buyer_names_on_two_or_more_parcels': 'admin only, one row per name in name order: the name as recorded, its parcels (count and parcel numbers, the first 10 printed and the rest in the sealed record) and their units; rows = value',
             P + 'king_county_tax_bills_sent_to_one_address': "admin only, one row per group in group-name order: the group name, its parcels (count), their units, and how many different latest-buyer organization names its parcels carry; never the address; rows = value",
             P + 'king_county_parcels_at_hud_property_addresses': 'admin only, one row per address in address order: the street text and ZIP, the HUD property IDs, the parcel numbers and each parcel\'s latest recorded buyer organization where one is kept; rows = value',
             P + 'seattle_landlord_tenant_records_at_king_county_complex_addresses': 'admin only, summary counts only: matched code records by year opened; never a row per address',
             P + 'king_county_park_names_equal_ag_mh_landlord_business_names': 'admin only, one row per name: the name, the parcel numbers, the AG business IDs and the number of complaints; rows = value'})


TITLES = {'export.housing.king_county_apartment_complexes_with_exempt_tax_account': 'King County apartment complexes with a tax account listed as exempt',
          'export.housing.king_county_sales_marked_corporate_affiliates': 'Sales the assessor marks as between corporate affiliates',
          'export.housing.king_county_bulk_portfolio_sales': 'Sales the assessor marks as bulk portfolio sales',
          'export.housing.king_county_distress_sales': 'Bankruptcy, forced, sheriff, short and foreclosure sales of rental housing',
          'export.housing.king_county_buyer_names_on_two_or_more_parcels': 'Buyer names that are the latest recorded buyer of two or more parcels (name only)',
          'export.housing.king_county_tax_bills_sent_to_one_address': 'Parcels whose tax bills go to one mailing address (address only)',
          'export.housing.king_county_parcels_at_hud_property_addresses': 'County parcels at the address of a HUD property (address only)',
          'export.housing.seattle_landlord_tenant_records_at_king_county_complex_addresses': 'Seattle code records at the address of an apartment complex (address only)',
          'export.housing.king_county_park_names_equal_ag_mh_landlord_business_names': 'Mobile home park names that match a business in an Attorney General complaint (name only)'}

GAPS = ["Parcels, tax accounts and sales of the other 38 Washington counties: not held (Pierce refuses scripted reads; Snohomish, Spokane and Clark not pulled)",
        "The current taxpayer of a parcel: King County's bulk account file carries no taxpayer name, so the latest recorded buyer is not shown to be the current owner",
        "Which law an exemption rests on: the account file's reason is EX (exempt) on most exempt rows and has no code for the RCW 84.14 multifamily exemption",
        "Transfers of a controlling interest in a company that holds land (RCW 82.45.010): they leave no deed and are not on the county sale file",
        "Complex addresses the county writes without a ZIP, or leaves blank, cannot be matched to any other file by address",
        "No official ID ties a county parcel to a HUD property, a tax-credit project, a Seattle record or an Attorney General complaint: those ties are address or name text only",
        "Buyers and sellers who are people, trusts or estates are counted, never carried, so holdings in a person's own name are not shown"]
GAP_KEYWORDS = [['38', 'counties'], ['taxpayer'], ['84.14', 'exempt'], ['controlling interest'], ['without a zip'], ['county parcel', 'hud property'], ['trusts', 'estates']]

PRIVACY_NEVER = ["King County buyer and seller parties the deed-party organization rule refuses (people, trusts, estates): counted, never kept",
                 "The King County tax account file's attention line (never read) and every mailing address field (read only to group; never kept or printed)",
                 "The name of a King County apartment complex of fewer than 5 units",
                 "A row per distress sale in any readable edition (summary counts only)"]
PRIVACY_ADMIN = ("Buyer-name groups, tax-mail groups, and the address and name matches between county parcels and HUD, tax-credit, Seattle and Attorney General records "
                 "are carried in the sealed records, labeled shared_detail_not_identity, and printed only in the admin edition.")

def stream_counts(o):
    """Records and distinct entities each new stream must hold."""
    c = lambda r, e=None: {'records': r, 'entities': r if e is None else e}
    return {'county_apartment_complex': c(o['T31']['value']), 'county_mobile_home_park_parcel': c(o['T32']['value']),
            'county_tax_account': c(o['T33']['value'], o['T33']['parcels_with_account']), 'county_sale': c(o['T34']['value'], o['T34']['distinct_sales']),
            'county_latest_deed_record': c(o['T37']['value']), 'county_buyer_name_group': c(o['T38']['value']), 'county_tax_mail_group': c(o['T39']['value']),
            'county_hud_address_match': c(o['T40']['hud']['addresses_matched']), 'county_lihtc_address_match': c(o['T40']['lihtc']['addresses_matched']),
            'county_seattle_registration_address_match': c(o['T41']['rrio']['addresses_matched']),
            'county_seattle_code_address_match': c(o['T41']['code_landlord_tenant']['addresses_matched']), 'county_mhp_ag_name_match': c(o['T42']['value'])}


TRAPS = [
    ("A sale's price summed over its rows",
     "No price total is taken over sale rows. The number {naive} (the row sum) appears in no sealed file and no edition, with or without commas; the bulk-sale table prints each sale's price once."),
    ("The latest recorded buyer called the owner",
     "County lines say 'latest recorded buyer'. The phrases 'owned by' and 'owner of record' appear in no King County line, and 'current owner' appears only in a sentence that says it is not shown."),
    ("An easement, lease, debt or development-rights grantee treated as a buyer",
     "No latest deed record rests on a sale row the assessor marks 24, 33, 37, 42 or 43 or whose sale reason is Easement; T37 states the {aside} rows set aside."),
    ("An address that does not match read as no subsidy or no code record",
     "T40, T41 and the f20 and f21 pages say an unmatched address is not shown to be unassisted or without a code record; the words 'unsubsidized', 'not subsidized' and 'no code records' do not appear."),
    ("The assessor's class 'Apartment(Subsidized)' presented as a count of subsidized housing",
     "Present-use words are printed as the assessor's class; the {subs} complexes of that class are never called HUD's or the number of subsidized complexes."),
    ("A shared mailing address or a repeated name presented as one owner",
     "f18 and f19 are candidate, admin and labeled shared_detail_not_identity; 'same owner', 'common owner', 'commonly owned' and 'controlled by' appear in no King County line."),
    ("An exemption read as wrongdoing, or its value as tax lost",
     "f14 says an exemption is provided by law; the appraised value on exempt rows is never called tax lost, forgone tax, a subsidy or a tax break amount, and no tax amount is computed."),
    ("A person's name carried from the county files",
     "No buyer or seller party the organization rule refuses, no attention line and no mailing address text is in any sealed file or edition; complex names appear only for complexes of 5 or more units."),
    ("The corporate-affiliates mark presented as a finding of common control",
     "f15 says the mark is the assessor's; 'common control' appears only in a sentence that says it is not shown."),
    ("A parcel number written without its county",
     "Every county entity ID is county_parcel:{fips}:<parcel number> or county_sale:{fips}:<excise tax number>, and every county record carries the county FIPS code."),
    ("A row per distress sale printed",
     "The f17 page prints summary counts only in both editions."),
    ("A parcel in two mailing groups counted twice",
     "T39's parcel count is distinct parcels ({mail_parcels}); the {multi} parcels that sit in more than one group are stated."),
    ("Account rows counted as parcels or as accounts",
     "T33's value is rows ({acct_rows}), with distinct account numbers ({acct_nbrs}) and parcels with an account ({acct_parcels}) beside it."),
    ("County land records still called not reached",
     "No line says county parcel, deed or land records were not reached, or are not in this source, without saying King County's are held and that the other 38 counties' are not.")]

SYNOPSIS = {'glance_add': ['T31', 'T32'],
            'section': 'King County land and owners',
            'must_contain': ['apartment complexes', 'mobile home park', 'counted once', 'latest recorded buyer', 'never named', 'other 38 counties'],
            'numbers_must_equal_totals_add': ['T31', 'T32'],
            'rule': "The section states T31 with its units, T32, the exempt complexes (f14), T34 with its sales and dates, the corporate-affiliate, bulk and distress sale "
                    "counts (f15 to f17), says a sale's price is counted once, that organizations are named as recorded and people are counted and never named, that the "
                    "latest recorded buyer is not called the owner, and that matches by address or name alone are kept to the admin edition. It states no number of an "
                    "admin-only finding (T38 to T42) and names no deed party."}

CROSS_VECTOR = {'property_cells_add': ["shared detail (address, not identity), admin only: King County parcels at the same street text and ZIP (county FIPS + parcel number), "
                                       "with the match record as source"],
                'coverage_line_add': "under T30 in the vectors section: HUD properties with a King County parcel at the same street text and ZIP (shared detail, not identity)"}

NOPROP = {'export.housing.king_county_apartment_complexes_with_exempt_tax_account': 'King County tax accounts (county records carry no HUD property ID)',
          'export.housing.king_county_sales_marked_corporate_affiliates': 'King County sale records (no HUD property ID)',
          'export.housing.king_county_bulk_portfolio_sales': 'King County sale records (no HUD property ID)',
          'export.housing.king_county_distress_sales': 'King County sale records (no HUD property ID)',
          'export.housing.king_county_buyer_names_on_two_or_more_parcels': 'King County buyer-name groups (no HUD property ID)',
          'export.housing.king_county_tax_bills_sent_to_one_address': 'King County tax-mail groups (no HUD property ID)',
          'export.housing.seattle_landlord_tenant_records_at_king_county_complex_addresses': 'Seattle code records at complex addresses (no HUD property ID)',
          'export.housing.king_county_park_names_equal_ag_mh_landlord_business_names': 'mobile home park name matches (no HUD property ID)'}
