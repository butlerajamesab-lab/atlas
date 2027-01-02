#!/usr/bin/env python3
"""List the individual permits held for a private household, by permit number and reason. No name is written to the list.

EPA's permit file holds permits for the sewage of single homes and for work on private lots, in the resident's own name, and the facility name is often the
home's street address. A permit is on the list when one of these holds:
  code     EPA's industry code for it is Private Households (SIC 8811 or NAICS 814110) and no organization holds it
  words    the permit or facility name says it is one home (SRSTP, SFS, single family, residence ...) and no organization holds it
  person   the holder's name reads as a person's, and nothing in the facility name shows a business, an institution or a works
  read     a resident's own permit the four rules miss, found by reading the names that would have stayed (the numbers are in ADDED below)
  site     an organization holds it, but the facility name is one home's address or a resident's name: only the facility name is left out
A name is read as a person's when it has no word of an organization and holds a first name that EPA's own contact column (ADMIN_NAME, "LAST, FIRST") uses
at five or more water systems. The rule leans toward leaving a name out: nothing is lost, because the permit number leads to EPA's own record.

Usage: python3 -I make_private_household_list_v1.py <national csv dir> <dir with NPDES_SICS.csv and NPDES_NAICS.csv> <out.tsv> [--show]
"""
import collections, csv, re, sys

NAT, CODES, OUT = sys.argv[1:4]
csv.field_size_limit(1 << 30)
read = lambda p: csv.DictReader(open(p, newline='', encoding='utf-8', errors='replace'))
flat = lambda s: ' '.join(s.split())
ORG = re.compile(r"\b(INC|INCORPORATED|LLC|LLP|LP|LTD|LIMITED|CORP|CORPORATION|CO|COMPANY|COMPANIES|CITY|TOWN|TOWNSHIP|TWP|VILLAGE|COUNTY|CNTY|BORO|BOROUGH|AUTH|AUTHORITY|MUN|MUNI\w*|MUD|PUA|PWA|PSD|RSD|WSC|ISD|CSD|FWSD|SUD|WCID|SCHOOLS?|SCH|DIST|DISTRICT|DEPT|DEPARTMENT|"
                 r"STATE|UNITED STATES|US|USA|USDA|USFS|USAF|USCG|USACE|NYS\w*|DOT|DNR|DCNR|ASSOC\w*|ASSN|ASSO|HOA|HOAS|HOMEOWNERS?'?S?'? ASSOC\w*|HOMEOWNERS|CHURCH|CAMP|CAMPGROUNDS?|UTIL\w*|UTILITIES|WATER|SEWER|SEWAGE|SANITARY|SANITATION|SERVICES?|SVCS?|UNIV\w*|COLLEGE|ACADEMY|HOSPITAL|TRUST|HALL|HOME|YARD|SPEEDWAY|DISTILLERY|BANK|BODIES|CORRECTIONAL|OFFICE|CHILDRENS|REGIONAL|CENTRAL|SONS?|MARBLE|COMM|BOCES|HS|SAINT|FORT|MOUNT|BAND|PRASA|PUD|WQTC|MSD|SD|S C|POST|TOWNS|GLEN|BUILDINGS?|RENTALS|POINT|BAY|JOINT|WASTEWATER|CONGREGATION|FATHERS|TRUSTEES|COMPLEX|MOBIL|SENSE|EVANG|CH|"
                 r"FOUNDATION|PARTNERS\w*|ENTERPRISES?|HOLDINGS?|PROPERTIES|PROP(?= LLC)|DEVELOP\w*|DEV|BUILDERS?|CONSTRUCTION|CONTRACT\w*|EXCAVAT\w*|REALTY|REAL ESTATE|GROUP|MANAGEMENT|MGMT|HOMES|FARMS|DAIRY|CLUB|CENTER|CTR|SEMINARY|MISSION|MINISTR\w*|DIOCESE|SOCIETY|LEAGUE|HOUSING|CONDO\w*|"
                 r"APARTMENTS?|APTS?|SUBDIVISION|OWNERS|ORGANIZATION|COMMUNITY|COUNCIL|TRIBE|TRIBAL|NATION|INN|RESTAURANT|LODGE|RESORT|ENERGY|OPERATING|OPERATIONS|SYSTEMS?|TREATMENT|WWTP|WWTF|STP|WTP|WTF|POTW|WPCF|WPCP|MHP|MHC|MHV|LANDFILL|QUARRY|MINE|MINES|MINING|MATERIALS|STONE|SAND|GRAVEL|COAL|OIL|"
                 r"GAS|PIPELINE|TERMINALS?|PLANT|PLASTICS|STEEL|METALS?|RECYCLING|PRODUCTS|INDUSTR\w*|MANUFACTURING|MFG|FOODS?|MARKET|LIVESTOCK|FEEDYARDS?|FEEDLOTS?|CATTLE|POULTRY|SWINE|PORK|RANCH|SOLAR|WIND|POWER|ELECTRIC|STATION|FACILITY|FEDERAL|NATIONAL|NATL|ARMY|NAVY|NAVAL|FORCE|GOVERNMENT|GOVT|"
                 r"BOARD|COMMISSION|BUREAU|AGENCY|STORES?|SUPPLY|SOLUTIONS|INVEST\w*|VENTURES?|INTERNATIONAL|SEAFOODS?|FISHERIES|HATCHERY|MOTEL|HOTEL|LAUNDROMAT|TRUCK\w*|TRAILERS?|AUTO|SALVAGE|CONCRETE|ASPHALT|LUMBER|WOOD|PAPER|CHEMICALS?|PARISH|AIRPORT|MUSEUM|GOLF|MARINA|NURSER\w*|SPECIALT\w*|"
                 r"CHURCHES|FELLOWSHIP|TEMPLE|SENIORS|TRANSPORT\w*|LOGISTICS|AMERICA\w*|DBA|D/B/A)\b|\([VTC]\)|^ST\. |L\.L\.C|INC\.|\d", re.I)
WORDS = re.compile(r"\b(SRSTPS?|SRSTF|SR STP|SFSTP|SFSTF|SFS|SRTP|SRST|SINGLE[ -]?FAM(ILY)?|SINGLE[ -]?RES(IDENCE|IDENTIAL)?|SGL FAM|SING FAM|SING RES|RESIDENCE|RES|DWELLING|DWLG|PRIVATE SEWAGE)\b", re.I)
WORKS = re.compile(r"\b(MHP|MHC|MHV|MOBILE|TRAILER|TLR|PARK|COURT(?= WW)|WWTF|WWTP|WWTW|WPCP|WPCF|WTP|LAGOON|FARMS?|DAIRY|DAIRIES|FEED\w*|HOGS?|SWINE|SOWS?|PORK|POULTRY|TURKEY|EGG|BEEF|CATTLE|LIVESTOCK|RANCH|QUARRY|QUARRIES|MINES?|MINING|PIT|SAND|GRAVEL|COAL|SURFACE|REMINING|DEEP|STRIP|JOB|"
                   r"RESTAURANT|TAVERN|BAR|GRILL|DINER|CAFE|PIZZA|STORE|MARKET|MART|SHOP\w*|PLAZA|CENTER|CTR|MALL|STATION|GAS|OIL|LEASE|WELLS?|SALVAGE|AUTO\w*|TRUCK\w*|TIRE|REPAIR|GARAGE|CAR ?WASH|LAUNDR\w*|MOTEL|HOTEL|INN|LODGE|RESORT|CABINS|CAMP\w*|RV|GOLF|CLUB|MARINA|MARINE|SKI|FISH\w*|TROUT|HATCHERY|"
                   r"APTS?|APARTMENTS?|TOWNHOMES|TOWNHOUSES|SUBDIVISION|SUBDIV|SUBD|SD|S/D|ESTATES|ESTS?|ACRES|LOTS|PHASE|SECTION|SEC|DEVELOPMENT|DEV|LAND ?DEV|HOMES|VILLAGE|VILLAS?|COMMONS|CONDO\w*|SCHOOL|ACADEMY|CHURCH|TEMPLE|HOSPITAL|NURSING|CARE|HEALTH|DENTAL|OFFICES?|MEDICAL|BANQUET|WINERY|BREWERY|"
                   r"PLANTS?|PARCELI[SZ]ATION|MS4|TRACT|SUPPLY|DRIVEWAY|METAL|FABRICATION|FOODMARTS?|CAFO|VET|AG|BARNS?|BROILER|OPERATION|OPR|WHOLESALE|NONCOAL|GFCC|VFD|TREATMENT|PUMPING|MINERALS?|FACTORY|MILL|MFG|INDUSTR\w*|COMMERCE|BUSINESS|WAREHOUSE|STORAGE|TERMINAL|PIPELINE|LANDFILL|TRANSFER|BORROW|STOCKPILE|FILL|EXCAVAT\w*|CONST\w*|PROJECT|IMPROVEMENTS?|RECLAMATION|MITIGATION|SOLAR|UTILIT\w*|SEWER|WATER|WATERLINE|SYSTEMS?|CO|COMPANY|INC|LLC|LP|LTD|CORP|ASSOC\w*|"
                   r"ENTERPRISES?|PROPERTIES|SALES|SERVICES?|TRAINING|MUSEUM|TWP|TOWNSHIP|BORO|COUNTY|CITY|MUNI\w*|BLDGS?|BUILDINGS|AIRPORT|BRIDGE|DAM|RESTORATION|NURSER\w*|GREENHOUSES?|KENNELS?|SLAUGHTER\w*|MEATS?|BAKERY|LUMBER|SAWMILL|CONCRETE|BLOCK|MANUFACTURING|PRODUCTS|SPA|FITNESS|THEAT\w*|DRIVE-IN)\b", re.I)
FAMILY_TRUST = re.compile(r"\b(LIVING|REVOCABLE|IRREVOCABLE|FAMILY) TRUST\b", re.I)
PLUMBING = re.compile(r"\b(WWTF|WWTP|WWTW|STP|SEWAGE|SEW SYS|SYSTEM|DISPOSAL|SR|SF|SFH|NPDES|PROP|PROPERTY|LOT|LOTS|POND)\b", re.I)
LAND = re.compile(r"\b(PROP|PROPERTY|LOT|RES|SR STP|SFH|HOUSE)\b", re.I)
ADDRESS = re.compile(r"^(LOT )?\d+[ -].*[A-Z]|\b(RD|ROAD|STREET|ST|LN|LANE|DR|DRIVE|AVE|AVENUE|CT|WAY|HWY|PIKE|TRL|CIR|CIRCLE)\b\.?( |$)", re.I)

first = collections.Counter()
for r in read(f'{NAT}/SDWA_PUB_WATER_SYSTEMS.csv'):
    m = re.match(r"[A-Z'\-. ]+, ([A-Z]{3,})\b", r['ADMIN_NAME'].upper())
    if m: first[m.group(1)] += 1
FIRST = {w for w, k in first.items() if k >= 5} - {'THE', 'AND', 'CITY', 'TOWN', 'WATER', 'MAYOR', 'MANAGER', 'OPERATOR', 'OWNER', 'NORTH', 'SOUTH', 'EAST', 'WEST', 'LAKE', 'RIVER', 'MOUNT'}
permits = {r['EXTERNAL_PERMIT_NMBR']: r for r in read(f'{NAT}/ICIS_PERMITS.csv') if r['PERMIT_TYPE_CODE'] == 'NPD' and r['VERSION_NMBR'] == '0' and r['PERMIT_STATUS_CODE'] in ('EFF', 'ADC', 'EXP')}
places = {r['NPDES_ID']: r for r in read(f'{NAT}/ICIS_FACILITIES.csv') if r['NPDES_ID'] in permits}
coded = {r['NPDES_ID'] for r in read(f'{CODES}/NPDES_SICS.csv') if r['SIC_CODE'] == '8811'} | {r['NPDES_ID'] for r in read(f'{CODES}/NPDES_NAICS.csv') if r['NAICS_CODE'] == '814110'}


OTHER = collections.defaultdict(set)                                      # industry codes other than households, sewerage and dwellings
for r in read(f'{CODES}/NPDES_SICS.csv'):
    if r['SIC_CODE'] not in ('8811', '4952', '6514', '6513', '1521', '8999', '9999', ''): OTHER[r['NPDES_ID']].add(r['SIC_CODE'])


# Read by eye on 2026-12-22, by permit number only. ADDED: a resident's own permit the rule misses. KEPT: a business, a road work or an institution the rule catches.
ADDED = """PA0290700 PA0267449 PAD600021 PA0263699 PA0291447 PA0289175 PA0267589 PAD480041 PAD480226 PAD150367 PA0288349 PA0289914 PA0289493 PA0065196 PA0264334 PAD150369 PAD390378 PAD150324 PAD390013
PAD450209 PAD090106 PAD090102 PA0292974 PA0098981 PA0209686 PA0291056 PA0290637 PA0295736 PAD400054 TX0122190 PA0281761 PAD150204 PAD450065 PA0086134 PA0266515 PA0218987
PA0240010 PA0272175 PA0265977 PA0232718 NE0139700 PA0222411 PA0217174 PA0265675 PA0232360 MO0128180""".split()
KEPT = 'INRA05742 NY0065731 NY0212555 NY0230901 SCRNE0979 SCRNE1116 TX0142361 PAD090069 PAD090076 MO0121622 PA0232513 MT0030651 NY0205974 PA0033316 PA0112810 PA0266671 PA0247740 PAD020086 PAD390054'.split()
SITE_ONLY = 'PA0261190 PA0294365 PA0294403 PA0261475 PA0291722 PA0058599 PA0267104 PAD020056 PAD150082 INRA07472'.split()     # held by an organization, the facility name is one home's address or a resident


def reason(p):
    """(reason, holder left out, facility left out) or None."""
    if p in KEPT: return None
    if p in ADDED: return ('read', 1, 1)
    if p in SITE_ONLY: return ('site', 0, 1)
    holder, site = flat(permits[p]['PERMIT_NAME']), flat(places[p]['FACILITY_NAME'])
    org = bool(ORG.search(holder)) and not FAMILY_TRUST.search(holder)
    tokens = lambda t: set(re.findall(r"[A-Z']{2,}", t.upper()))
    person = not org and ',' not in holder and 2 <= len(re.findall(r"[A-Za-z'\-.]+", holder)) <= 9 and bool(tokens(holder) & FIRST)
    home = bool(WORDS.search(site)) or (not org and bool(WORDS.search(holder)))
    rest = PLUMBING.sub(' ', WORDS.sub(' ', site))
    works = bool(WORKS.search(rest))
    if not org and (p in coded or home) and not (works and not home):
        return ('code' if p in coded else 'words', 1, 1)
    own = bool(tokens(rest)) and tokens(rest) <= tokens(holder) | {'AND', 'THE', 'JR', 'SR'}
    if person and not works and not OTHER[p] and (ADDRESS.search(site) or LAND.search(site) or own):
        return ('person', 1, 1)
    if org and home and not works and not ORG.search(re.sub(r'\d', ' ', rest)) and (ADDRESS.search(site) or (tokens(rest) & FIRST and not tokens(rest) <= tokens(holder))):
        return ('site', 0, 1)


L = {p: r for p in sorted(permits) for r in [reason(p)] if r}
with open(OUT, 'w', encoding='utf-8') as fh:
    fh.write('permit\treason\tholder_name_left_out\tfacility_name_left_out\n')
    fh.writelines(f'{p}\t{r}\t{a}\t{b}\n' for p, (r, a, b) in L.items())
past = [p for p in L if permits[p]['PERMIT_STATUS_CODE'] != 'EFF']
print(len(L), 'permits on the list;', len(past), 'past their end date;', dict(collections.Counter(r[0] for r in L.values())), dict(collections.Counter(p[:2] for p in L).most_common(15)))
if '--show' in sys.argv:
    for p, r in L.items(): print(r[0], p, permits[p]['PERMIT_NAME'], places[p]['FACILITY_NAME'], sep=' | ')
    for p in permits:                                                     # names that hold a first name and are still printed
        h = flat(permits[p]['PERMIT_NAME'])
        if p not in L and not ORG.search(h) and set(re.findall(r"[A-Z']+", h.upper())) & FIRST: print('KEPT', p, h, places[p]['FACILITY_NAME'], sep=' | ')
