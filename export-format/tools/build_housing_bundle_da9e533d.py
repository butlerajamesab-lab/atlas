#!/usr/bin/env python3
"""Housing bundle for any state: land and owners as the spine, HUD and tax credits as Overlay 1, the state's own
records from its profile, and the mortgage sub-lane.

Alexander's standing rule (2026-12-20 03:23 UTC): "If it's done in one state, it has to be done in all the states."
Washington is the proof set. This builder holds every piece that comes from a national file (HUD's multifamily and
inspection files, the LIHTC database, USAspending, CFPB, HMDA, 24 CFR 5.711 and the HUD Inspector General memo) and
filters it by the state given with --state. A state's own pieces (attorney general complaints, city rental and code
records, state statutes, and its own gaps) come from housing_state_<state>.py when one exists; Washington's is
housing_state_wa.py. A state without a profile still builds from the national files, and every state and city piece
is listed as a gap, never as zero. A national file that has not been pulled for the state yet (the USAspending lookup,
CFPB, HMDA) is also listed as a gap.

Made state-agnostic on 2026-12-20 by moving the Washington pieces into housing_state_wa.py. Proof that nothing changed:
the Washington bundle built after the move has the same data files and reports as the one built before it, file for
file; only the builder's own fingerprint in manifest.json differs (see the bundle README).

Domain plug-in on bundle_core.py and slice_parts.py (the same code as the elder-care and mental-health slices).
Written on 2026-12-20 after the answer key WA_HOUSING_BUNDLE_KEY_v0.1.json was merged (atlas 948fe7f) and after
its grader (grade_housing_key.py, atlas a7a36fc) was pushed. Every count below is made here from the raw files;
the key's recount script is not imported or copied.

Scope (Alexander, 2026-12-20 00:15 UTC): housing is one extraction system, not a HUD audit. The spine is land and
owners; in this first version the only owner key reached is HUD's owner participant ID, so the ownership spine is
HUD's. County parcels, sales, the business registry and the manufactured-home community list are named gaps.
HUD's inspection score is carried only as HUD's published score (field HUD_PUBLISHED_POINTS: bundle field names
never hold score-like words) and is never used to order, rank or color anything.

People: owners and management agents are carried as HUD lists them (organizations and individuals acting as
owners), recipients as USAspending lists them, companies as CFPB lists them, lenders by LEI, and a state's own
system actors as its profile carries them. Tenants, residents, complainants and applicants are never carried; they
appear only as counts. Left out on purpose here: owner and agent phone, fax, email and street address; CFPB ZIP codes.
Each state profile states what it leaves out (Washington: Seattle property contact names and code complaint
descriptions, the AG category for complaints against tenants, AG business street lines, ZIP and geocode).

Usage: python3 -I build_housing_bundle.py <inputs_dir> <manifest_inputs.json> <out_dir> --state <two-letter code> [--answer-key <key id>]
                                          [--supersedes "<folder> (seal <sha256>)"]

0.4.0 (2026-12-20, for the national slices; written after US_HOUSING_FEDERAL_SLICE_KEY v0.1 was committed): T03 lists any
contract status other than Active / Expired / Pending; T13 and f1 name every contract of a property scored 30 or less
(contracts in contract-number order); the USAspending award file may come from the national program pull (its source
line says which); wording follows the count (one development, no 30-or-less property); --answer-key names the key a
state without a profile is graded against. A bundle with a single-contract 30-or-less property, every contract in
the three usual statuses and the keyword pull (Washington) is built exactly as 0.3.1 built it, apart from the
builder's own fingerprint.

0.4.1 (2026-12-20, found by the first national run, Colorado): HUD publishes 42 owner names and 58 management agent names
with a line break inside them. Printed as is, such a name split a table row in two, leaving a fact line without its
citation (shared check 7) and a table one row short. Every report line is now printed on one line (a break inside a
published value becomes a space; record fields keep the value exactly as published), and the build stops if any report
table row has a different number of cells from its header. HMDA's action counts and filer list differ by a few records in
11 jurisdictions for 2025: both are carried and the difference is stated in T23's rule, where 0.4.0 stopped the build.
A finding resting on a single record is admin-only, so the synopsis (public in both editions) leaves its line out (the
59-score line in 5 jurisdictions). Transactions after an inspection are listed in the key's stated order (action date, award ID,
obligation), not in the order the API listed same-day ties (Texas and West Virginia have such ties). Washington has none
of these and builds exactly as before.

0.5.0 (2026-12-20, after Alexander asked every lane to match the elder-care v24 readable edition, 18:31 UTC; written after
WA_HOUSING_BUNDLE_KEY_v0.4.json was committed, atlas 6396342): adds T24 (how many HUD Section 8 properties carry each kind of
linked record) and a sealed data/cross_vector.json, the vectors side by side: one row per property in property_id order with
its contracts, HUD's published score, owner and agent as HUD lists them, award records found by contract number and the
address-only matches (admin, shared detail, not identity); the property set of every finding whose records point to a
property; and the overlap of every pair of those findings, zeros included. Nothing is added up into a rating, and a
property's findings are listed by name, never counted. --supersedes names the edition a state without a profile replaces.
Every other data file and report is built as 0.4.1 built it, apart from report 01, which lists T24 with the other totals, and the
synopsis's opening line, which now says the readable editions print its codes small and grey (they used to leave them out).
"""
import collections, csv, datetime, hashlib, html, importlib, json, os, re, subprocess, sys, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bundle_core import Bundle, BuildError, S, fmtv, markup_text, norm
from slice_parts import slice_parts
from python_calamine import CalamineWorkbook

csv.field_size_limit(1 << 30)
_argv = sys.argv[1:]
ANSWER_KEY_ARG = None
if '--answer-key' in _argv:
    _i = _argv.index('--answer-key'); ANSWER_KEY_ARG = _argv[_i + 1]; del _argv[_i:_i + 2]
SUPERSEDES_ARG = None
if '--supersedes' in _argv:
    _i = _argv.index('--supersedes'); SUPERSEDES_ARG = _argv[_i + 1]; del _argv[_i:_i + 2]
if len(_argv) != 5 or _argv[3] != '--state' or not re.fullmatch(r'[A-Z]{2}', _argv[4]):
    raise SystemExit(__doc__)
IN, MANI, OUT, ST = _argv[0], _argv[1], _argv[2], _argv[4]
st = ST.lower()
P = lambda *a: os.path.join(IN, *a)
M = json.load(open(MANI, encoding='utf-8'))['files']
NAMEONLY = 'shared_detail_not_identity'
STATES = {'AL': 'Alabama', 'AK': 'Alaska', 'AZ': 'Arizona', 'AR': 'Arkansas', 'CA': 'California', 'CO': 'Colorado', 'CT': 'Connecticut',
          'DE': 'Delaware', 'DC': 'the District of Columbia', 'FL': 'Florida', 'GA': 'Georgia', 'HI': 'Hawaii', 'ID': 'Idaho', 'IL': 'Illinois',
          'IN': 'Indiana', 'IA': 'Iowa', 'KS': 'Kansas', 'KY': 'Kentucky', 'LA': 'Louisiana', 'ME': 'Maine', 'MD': 'Maryland',
          'MA': 'Massachusetts', 'MI': 'Michigan', 'MN': 'Minnesota', 'MS': 'Mississippi', 'MO': 'Missouri', 'MT': 'Montana', 'NE': 'Nebraska',
          'NV': 'Nevada', 'NH': 'New Hampshire', 'NJ': 'New Jersey', 'NM': 'New Mexico', 'NY': 'New York', 'NC': 'North Carolina',
          'ND': 'North Dakota', 'OH': 'Ohio', 'OK': 'Oklahoma', 'OR': 'Oregon', 'PA': 'Pennsylvania', 'PR': 'Puerto Rico', 'RI': 'Rhode Island',
          'SC': 'South Carolina', 'SD': 'South Dakota', 'TN': 'Tennessee', 'TX': 'Texas', 'UT': 'Utah', 'VT': 'Vermont', 'VA': 'Virginia',
          'WA': 'Washington', 'WV': 'West Virginia', 'WI': 'Wisconsin', 'WY': 'Wyoming'}
if ST not in STATES:
    raise SystemExit('unknown state code ' + ST)
STNAME = STATES[ST]
C = types.SimpleNamespace(ST=ST, STNAME=STNAME, NAMEONLY=NAMEONLY, P=P, st=types.SimpleNamespace())


class GenericProfile:
    """A state with no housing_state_<st>.py yet: national files only; every state and city piece is a gap, never 0."""
    NAME = STNAME
    TITLE = f'Housing, {STNAME}: HUD overlay from the national files (state and city records not yet sourced)'
    EDITION = 'national files only'
    HELD, SOURCES, DOCS_A, DOCS_B, SLIM_EXCLUDE, ADDRESS_STREAMS, PARTY = [], [], [], [], (), (), {}
    ANSWER_KEY = f'none yet for {STNAME}: a bundle for this state is built only after its answer key is written and committed'
    HUD_REQUEST = {'gap_item': f'records request not yet drafted for {STNAME}', 'gap_where': f'HUD FOIA request (not yet drafted for {STNAME})', 'dec_where': f'HUD FOIA request (not yet drafted for {STNAME})',
                   'unit_where': f'HUD inspection reports (records request not yet drafted for {STNAME})',
                   'not_shown': f'The deficiencies behind the score are not published (no records request drafted for {STNAME} yet)'}
    load = staticmethod(lambda C: None)
    shared_detail = staticmethod(lambda C: [])
    law = staticmethod(lambda C, LQ, GQ, R_: None)
    totals = staticmethod(lambda C, total: None)
    findings = staticmethod(lambda C, F, LQ: None)
    mortgage = staticmethod(lambda C: None)

    @staticmethod
    def gaps(C, gap, F):
        gap('parcels', 'source_not_yet_sourced', f'County assessor parcels, deeds and sales for every county in {STNAME}: not yet sourced',
            'the spine is land and owners: owner portfolios outside HUD programs need county + parcel number + address', ['area A: market-rate owners and sales', F['f2']],
            "each county's assessor and recorder", 'source_not_reached:county_assessor_parcels')
        gap('registry', 'source_not_yet_sourced', f'{STNAME} business registry and any manufactured-home community registry: not yet sourced',
            'owner entities resolve to registered agents and officers by the state business ID; communities tie to complaints by an official ID', ['area A: owner entities', 'area B: manufactured-home communities'],
            "the state's secretary of state and the agency that registers manufactured-home communities", 'state_sources_not_yet_sourced')
        gap('state', 'source_not_yet_sourced', f'{STNAME} attorney general or consumer complaints, city rental registries and code records, and state housing law: not yet sourced',
            "areas B, C and D need the state's own records beside the national files", ['area B: manufactured-home communities', 'area C: city registries and code records', 'area D: evictions'],
            "the state's open-data portal, attorney general, cities and legislature", 'state_sources_not_yet_sourced')
        gap('evict', 'source_not_yet_sourced', f'Eviction filings in {STNAME} by plaintiff and plaintiff law firm: not yet requested',
            'area D: who files evictions, through which law firm', ['area D: evictions'], "the state's court administrator")

    @staticmethod
    def r01_areas(C, G, DI):
        return ([f"- Spine, land and owners: HUD owner participant IDs only. County parcels and the business registry are not in this source. [G:{S(G['parcels'])}] [G:{S(G['registry'])}]"],
                [f"- Area A, market-rate owners and sales: not in this source. [G:{S(G['parcels'])}]",
                 f"- Area B, manufactured-home communities: not in this source. [G:{S(G['registry'])}] [G:{S(G['state'])}]",
                 f"- Area C, city registries, code records, subsidies and tax breaks: not in this source. [G:{S(G['state'])}]",
                 f"- Area D, evictions and the mortgage sub-lane: eviction filings are not in this source; mortgage counts as listed in the totals. [G:{S(G['evict'])}]"])

    @staticmethod
    def r01_not_in_source(C, G):
        return [f"- County parcels, deeds and sales: not in this source. [G:{S(G['parcels'])}]",
                f"- {STNAME}'s own complaint files, city registries and code records, and state law: not in this source; their counts are unknown here, not 0. [G:{S(G['state'])}]",
                f"- Eviction filings: not in this source. [G:{S(G['evict'])}]"]

    r03_corrections = staticmethod(lambda C, qtext, GQ, LQ: ([], []))

    @staticmethod
    def synopsis(C, TV, DI, FI, GI):
        return {'scope': [], 'glance': [], 'section': None,
                'missing': [f"- {STNAME}'s own records (attorney general complaints, city rental registries and code records, state housing law) are not yet sourced, "
                            f"so their counts are unknown here, not zero. {GI('state')}"],
                'gaps': ['parcels', 'registry', 'evict']}
    r04_shared_summary = staticmethod(lambda C, DI: [])
    r04_shared_rows = staticmethod(lambda C, RI: [])


_pf = os.path.join(os.path.dirname(os.path.abspath(__file__)), f'housing_state_{st}.py')
PROFILE = importlib.import_module(f'housing_state_{st}') if os.path.exists(_pf) else GenericProfile
if ANSWER_KEY_ARG:
    if PROFILE is not GenericProfile:
        raise SystemExit('--answer-key is for a state without a profile; a profile names its own key')
    GenericProfile.ANSWER_KEY = ANSWER_KEY_ARG
if SUPERSEDES_ARG:
    if PROFILE is not GenericProfile:
        raise SystemExit('--supersedes is for a state without a profile; a profile names the edition it supersedes')
    if not re.fullmatch(r'[a-z0-9-]+ \(seal [0-9a-f]{64}\)', SUPERSEDES_ARG):
        raise SystemExit('--supersedes takes "<folder> (seal <sha256>)"')
    GenericProfile.SUPERSEDES = SUPERSEDES_ARG
    # the title names the edition, as Washington's does: superseding a -v1 folder makes this the second version
    _vn = re.search(r'-v(\d+) \(seal', SUPERSEDES_ARG)
    _ord = {1: 'second', 2: 'third', 3: 'fourth', 4: 'fifth'}.get(int(_vn.group(1))) if _vn else None
    if not _ord:
        raise SystemExit('--supersedes: the folder must end in -v1 to -v4')
    GenericProfile.TITLE = GenericProfile.TITLE.replace(' (state and city', f', {_ord} version (state and city', 1)
    assert f'{_ord} version' in GenericProfile.TITLE
    GenericProfile.EDITION += f', {_ord} version'
plural = lambda n, one, many: one if n == 1 else many

# Optional national pieces: each needs a per-state pull; one not pulled yet becomes a gap, never a 0
HAS_USA = f'usa_{st}_contract_awards.jsonl' in M
HAS_CFPB = f'cfpb_{st}_mortgage.csv' in M
HAS_HMDA = all(f'hmda_{k}_{st}_{y}.json' in M for k in ('filers', 'agg') for y in ('2025', '2024'))
HIST = sorted(f for f in M if re.fullmatch(r'usa_([A-Z0-9]+)_all_years\.json', f))

b = Bundle(PROFILE.TITLE, os.path.abspath(__file__), 'export.bundle_builder.housing', '0.5.0',
           {'state': ST, 'domain': 'housing',
            'decided': "Alexander, 2026-12-20 00:15 UTC: housing is one extraction system on Luminari's export and investigative side; "
                       "the spine is land and owners; HUD Section 8, public housing and tax credits are Overlay 1",
            'held': ['HUD multifamily properties with Section 8 or PRAC contracts, their contracts, owners and management agents',
                     "HUD multifamily and public housing inspections (HUD's published score, one inspection per property or development)",
                     'HUD LIHTC tax-credit projects'] + (['USAspending award records joined by HUD contract number'] if HAS_USA else [])
                    + PROFILE.HELD + ([f'CFPB mortgage complaints about {STNAME}'] if HAS_CFPB else [])
                    + ([f'HMDA {STNAME} lender lists and action counts (2024, 2025)'] if HAS_HMDA else []),
            'answer_key': PROFILE.ANSWER_KEY})

# ── documents ────────────────────────────────────────────────────────────
PARTY = {'huduser': 'U.S. Department of Housing and Urban Development (HUD User)', 'hud': 'U.S. Department of Housing and Urban Development',
         'usa': 'U.S. Department of the Treasury, USAspending.gov API', 'cfpb': 'Consumer Financial Protection Bureau',
         'ffiec': 'FFIEC / CFPB HMDA Data Browser API', 'ecfr': 'Office of the Federal Register (eCFR versioner API)',
         'oig': 'HUD Office of Inspector General', 'lane': 'Housing lane (this project)', **PROFILE.PARTY}
DOCS = [  # key, file, doc_type, party
    ('mfprops', 'MF-Properties-with-Assistance-Sec8-Contracts1.xlsx', 'hud_release_file', 'hud'),
    ('mfcons', 'MF-Assistance-Sec8-Contracts1.xlsx', 'hud_release_file', 'hud'),
    ('mfzip', 'mfassistsec8cont1.zip', 'hud_release_zip', 'hud'),
    ('mfinsp', 'multifamily_physical_inspection_scores_04082026.xlsx', 'hud_release_file', 'huduser'),
    ('phinsp', 'public_housing_physical_inspection_scores_04082026.xlsx', 'hud_release_file', 'huduser'),
    ('mfdict', 'DataDictionary-Multifamily-Assisted-Property-Physical-2026.doc', 'hud_data_dictionary', 'huduser'),
    ('phdict', 'DataDictionary-Pub-Hsg-Property-2026.doc', 'hud_data_dictionary', 'huduser'),
    ('lihtc', 'LIHTCPUB.xlsx', 'hud_release_file', 'huduser'),
    ('lihtczip', 'lihtcpub.zip', 'hud_release_zip', 'huduser'),
    ('lihtcdict', 'LIHTC Data Dictionary 2024.pdf', 'hud_data_dictionary', 'huduser')]
USA_NATIONAL = 'pull_usa_programs.py' in M   # the national program pull (0.4.0), or the keyword pull Washington used
if HAS_USA:
    DOCS += [('usa', f'usa_{st}_contract_awards.jsonl', 'api_read', 'usa'),
             ('usapull', 'pull_usa_programs.py' if USA_NATIONAL else 'usa_contracts_pull.py', 'lane_pull_script', 'lane')]
# all-years award histories for contracts at properties scored 30 or less (one file per contract, named by the contract number)
DOCS += [('usahist' if len(HIST) == 1 else 'usahist:' + f[4:-15], f, 'api_read', 'usa') for f in HIST]
DOCS += PROFILE.DOCS_A
if HAS_CFPB:
    DOCS.append(('cfpb', f'cfpb_{st}_mortgage.csv', 'api_read', 'cfpb'))
if HAS_HMDA:
    DOCS += [('hmdaf25', f'hmda_filers_{st}_2025.json', 'api_read', 'ffiec'), ('hmdaf24', f'hmda_filers_{st}_2024.json', 'api_read', 'ffiec'),
             ('hmdaa25', f'hmda_agg_{st}_2025.json', 'api_read', 'ffiec'), ('hmdaa24', f'hmda_agg_{st}_2024.json', 'api_read', 'ffiec')]
DOCS += [('cfr5711', 'law/ecfr_24cfr5.711_2026-12-01.xml', 'ecfr_section_xml', 'ecfr'),
         ('oig', 'law/hudoig_2026-oe-0802.pdf', 'oig_memorandum_pdf', 'oig')] + PROFILE.DOCS_B
if sorted(f for _, f, _, _ in DOCS) != sorted(M):
    raise BuildError('documents differ from the inputs manifest: ' + str(sorted(set(M) ^ {f for _, f, _, _ in DOCS})))
for key, f, dt, party in DOCS:
    m = M[f]
    b.doc(key, P(f), dt, PARTY[party], m['source'], m['what'], m['retrieved'], expect_sha=m['sha256'])
# The input list is named by its file name and sha256 (doc_id), never by the folder it sat in, so the same inputs give the same seal
# from any folder (code review on atlas PR 159; builders before 0.3.0 wrote the project-files path here).
b.doc('manifest', MANI, 'lane_input_manifest', PARTY['lane'], 'housing lane input list; named by its sha256 (doc_id), not by a URL or a folder',
      f'list of the {len(M)} pinned inputs with source, retrieval date, size and sha256', '2026-12-20')
b.documents[-1]['file_name'] = 'manifest-inputs.json'   # the lane's name for the list, whatever the local copy is called
DI = lambda k: f'[D:{S(b.doc_by_key[k])}]'
RI = lambda r: f'[R:{S(r)}]'


# ── reading helpers ───────────────────────────────────────────────────────
def cell(v):
    """A spreadsheet value as text, as published: whole floats lose '.0', dates are ISO, blanks are ''."""
    if v is None:
        return ''
    if isinstance(v, bool):
        return 'true' if v else 'false'
    if isinstance(v, float):
        return str(int(v)) if v.is_integer() else repr(v)
    if isinstance(v, datetime.datetime):
        return v.strftime('%Y-%m-%d') if (v.hour, v.minute, v.second) == (0, 0, 0) else v.isoformat()
    if isinstance(v, datetime.date):
        return v.isoformat()
    return str(v).strip()


def xlsx(path):
    rows = CalamineWorkbook.from_path(path).get_sheet_by_index(0).to_python()
    head = [str(h).strip() for h in rows[0]]
    return [{h: cell(x) for h, x in zip(head, r)} for r in rows[1:]]


def rows_csv(path):
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def keep(row, cols):
    return {c: row.get(c, '') for c in cols}


def name_key(s):
    """Exact-name rule (stated in the bundle): upper case; initials like A.B. joined; periods and commas to spaces; spaces collapsed."""
    s = (s or '').strip().upper()
    s = re.sub(r'\b([A-Z])\.(?=[A-Z]\.)', r'\1', s)
    s = s.replace('.', ' ').replace(',', ' ')
    return ' '.join(s.split())


def addr_key(street, city):
    """Exact-address rule (stated in the bundle): upper case; every character other than A-Z, 0-9 and space becomes a space;
    spaces collapsed; street line 1 and city both required. No suffix is rewritten (ST and STREET stay different)."""
    s = ' '.join(re.sub(r'[^A-Z0-9 ]', ' ', (street or '').upper()).split())
    c = ' '.join(re.sub(r'[^A-Z0-9 ]', ' ', (city or '').upper()).split())
    return (s, c) if s and c else None


NAME_RULE = name_key.__doc__.split(': ', 1)[1].strip()
ADDR_RULE = ' '.join(addr_key.__doc__.split(': ', 1)[1].split())

# ── HUD multifamily properties, owners, agents, contracts ──────────────────
PROP_COLS = ['hub_name_text', 'servicing_site_name_text', 'property_id', 'property_name_text', 'address_line1_text', 'address_line2_text',
             'city_name_text', 'state_code', 'zip_code', 'county_code', 'county_name_text', 'msa_code', 'msa_name_text', 'congressional_district_code',
             'placed_base_city_name_text', 'property_total_unit_count', 'property_category_name', 'primary_financing_type', 'associated_financing_Number',
             'is_insured_ind', 'is_202_811_ind', 'is_hud_held_ind', 'is_hud_owned_ind', 'is_hospital_ind', 'is_nursing_home_ind', 'is_board_and_care_ind',
             'is_assisted_living_ind', 'is_refinanced_ind', 'is_221d3_ind', 'is_221d4_ind', 'is_236_ind', 'is_non_insured_ind', 'is_bmir_ind', 'is_mip_ind',
             'is_co_insured_ind', 'is_opportunity_zone_ind', 'ownership_effective_date', 'owner_participant_id', 'owner_company_type',
             'mgmt_agent_participant_id', 'mgmt_agent_company_type']
OWN_COLS = ['owner_participant_id', 'property_id', 'owner_company_type', 'owner_organization_name', 'owner_individual_full_name',
            'owner_individual_title_text', 'owner_city_name', 'owner_state_code', 'ownership_effective_date']
AGT_COLS = ['mgmt_agent_participant_id', 'property_id', 'mgmt_agent_company_type', 'mgmt_agent_org_name', 'mgmt_agent_full_name',
            'mgmt_agent_indv_title_text', 'mgmt_agent_city_name', 'mgmt_agent_state_code']
REL_MF = 'HUD Multifamily Assistance and Section 8 Contracts database (mfassistsec8cont1.zip as downloaded 2026-12-20)'
all_props = xlsx(P('MF-Properties-with-Assistance-Sec8-Contracts1.xlsx'))
national_props = len({p['property_id'] for p in all_props})
st_props = sorted((p for p in all_props if p['state_code'] == ST), key=lambda p: int(p['property_id']))   # the state's properties
if len({p['property_id'] for p in st_props}) != len(st_props):
    raise BuildError(f'a {ST} property_id appears on more than one row of the property file')
PE = lambda pid: 'hud_property:' + pid
prop_rec, owner_rec, agent_rec = {}, {}, {}
for p in st_props:
    pid = p['property_id']
    prop_rec[pid] = b.record('hud_mf_property', REL_MF, PE(pid), 'hud_property_id', p['property_name_text'], keep(p, PROP_COLS), 'mfprops')
    if p['owner_participant_id']:
        nm = p['owner_organization_name'] or p['owner_individual_full_name']
        owner_rec[pid] = b.record('hud_owner_participant', REL_MF, 'hud_owner:' + p['owner_participant_id'], 'hud_owner_participant_id', nm,
                                  keep(p, OWN_COLS), 'mfprops')
    if p['mgmt_agent_participant_id']:
        nm = p['mgmt_agent_org_name'] or p['mgmt_agent_full_name']
        agent_rec[pid] = b.record('hud_mgmt_agent_participant', REL_MF, 'hud_mgmt_agent:' + p['mgmt_agent_participant_id'], 'hud_mgmt_agent_participant_id', nm,
                                  keep(p, AGT_COLS), 'mfprops')
b.columns_kept['hud_mf_property'] = 'columns kept: ' + ', '.join(PROP_COLS) + '. Left out: property_phone_number, zip4_code, is_risk_sharing_ind (field names never hold score-like words), and every owner and agent name, address, phone, fax and email column (owners and agents are their own streams, without contact details).'
b.columns_kept['hud_owner_participant'] = 'columns kept: ' + ', '.join(OWN_COLS) + '. Left out: owner first, middle and last name (the full name is kept), street address, ZIP, phone, fax, email.'
b.columns_kept['hud_mgmt_agent_participant'] = 'columns kept: ' + ', '.join(AGT_COLS) + '. Left out: agent first, middle and last name (the full name is kept), street address, ZIP, phone, fax, email.'

all_cons = xlsx(P('MF-Assistance-Sec8-Contracts1.xlsx'))
CON_COLS = list(all_cons[0].keys())
st_cons = sorted((c for c in all_cons if c['property_id'] in prop_rec), key=lambda c: (int(c['property_id']), c['contract_number']))
con_rec, con_prop = {}, {}
for c in st_cons:
    if c['contract_number'] in con_rec:
        raise BuildError('contract listed twice: ' + c['contract_number'])
    con_rec[c['contract_number']] = b.record('hud_mf_contract', REL_MF, PE(c['property_id']), 'hud_property_id', '', keep(c, CON_COLS), 'mfcons')
    con_prop[c['contract_number']] = c['property_id']
b.columns_kept['hud_mf_contract'] = f'every column of the contracts file, for the contracts at {ST} properties (joined by property_id, never by the contract number prefix)'

# ── HUD inspections (HUD's published score, renamed) ─────────────────────
REL_MFI = 'HUD multifamily physical inspection scores, file dated 04/08/2026'
REL_PHI = 'HUD public housing physical inspection scores, file dated 04/08/2026'
mf_rows = sorted((r for r in xlsx(P('multifamily_physical_inspection_scores_04082026.xlsx')) if r['STATE_NAME'] == ST), key=lambda r: (int(r['PROPERTY_ID']), r['INSPECTION_ID']))
ph_rows = sorted((r for r in xlsx(P('public_housing_physical_inspection_scores_04082026.xlsx')) if r['STATE_NAME'] == ST), key=lambda r: (r['DEVELOPMENT_ID'], r['INSPECTION_ID']))


def insp_fields(r):
    f = {('HUD_PUBLISHED_POINTS' if k == 'INSPECTION_SCORE' else k): v for k, v in r.items()}
    return f


mf_insp = {}
for r in mf_rows:
    mf_insp.setdefault(r['PROPERTY_ID'], []).append((r, b.record('hud_mf_inspection', REL_MFI, PE(r['PROPERTY_ID']), 'hud_property_id', r['PROPERTY_NAME'], insp_fields(r), 'mfinsp')))
ph_insp = {}
for r in ph_rows:
    ph_insp.setdefault(r['DEVELOPMENT_ID'], []).append((r, b.record('hud_ph_inspection', REL_PHI, 'hud_development:' + r['DEVELOPMENT_ID'], 'hud_development_id', r['DEVELOPMENT_NAME'], insp_fields(r), 'phinsp')))
for s in ('hud_mf_inspection', 'hud_ph_inspection'):
    b.columns_kept[s] = f"every column of HUD's file for {ST} rows; INSPECTION_SCORE is carried as HUD_PUBLISHED_POINTS, the same value renamed because bundle field names never hold score-like words. It is HUD's published score: never used to order, rank or color."
pts = lambda r: float(r['INSPECTION_SCORE'])

# ── LIHTC ────────────────────────────────────────────────────────────────
REL_LI = 'HUD LIHTC database (LIHTCPUB.xlsx inside lihtcpub.zip, downloaded 2026-12-20)'
li_rows = sorted((r for r in xlsx(P('LIHTCPUB.xlsx')) if r['proj_st'] == ST), key=lambda r: r['hud_id'])
li_rec = {}
for r in li_rows:
    li_rec.setdefault(r['hud_id'], []).append(b.record('lihtc_project', REL_LI, 'lihtc_project:' + r['hud_id'], 'lihtc_hud_id', r['project'], r, 'lihtc'))
b.columns_kept['lihtc_project'] = f'every column of the LIHTC database for {ST} projects (the database has no owner fields)'

# ── USAspending: award records joined by HUD contract number only ─────────
aw_by_id, aw_fuzzy = {}, 0
if HAS_USA:
    REL_USA = (f'USAspending spending_by_award, FY2025 direct payments (award types 06, 10) for HUD programs 14.195, 14.157, 14.181 and 14.856 nationwide, '
               f'award records active 2024-10-01 to 2025-09-30, kept where the Award ID begins with a {ST} contract number (read 2026-12-20)' if USA_NATIONAL else
               f'USAspending spending_by_award, keyword = each {ST} contract number, award records active 2024-10-01 to 2025-09-30 (read 2026-12-20)')
    raw_aw = [json.loads(l) for l in open(P(f'usa_{st}_contract_awards.jsonl'), encoding='utf-8')]
    for a in raw_aw:
        if 'error' in a:
            raise BuildError('lookup error row in the award file')
        if not a['Award ID'].startswith(a['contract'] + '-') or a['contract'] not in con_rec:
            aw_fuzzy += 1
            continue
        f = {'contract_number': a['contract'], 'property_id': con_prop[a['contract']], 'Award ID': a['Award ID'], 'Recipient Name': a.get('Recipient Name') or '',
             'Recipient UEI': a.get('Recipient UEI') or '', 'Award Amount': a.get('Award Amount'), 'Total Outlays': a.get('Total Outlays'),
             'Place of Performance State Code': a.get('Place of Performance State Code') or '', 'Awarding Agency': a.get('Awarding Agency') or '',
             'generated_internal_id': a.get('generated_internal_id') or ''}
        if a['Award ID'] in aw_by_id and b.rec_by_id[aw_by_id[a['Award ID']]]['fields'] != f:
            raise BuildError('one Award ID with two different rows: ' + a['Award ID'])
        aw_by_id[a['Award ID']] = b.record('usaspending_award', REL_USA, 'usaspending_award:' + a['Award ID'], 'usaspending_award_id', f['Recipient Name'], f, 'usa')
    b.columns_kept['usaspending_award'] = ('Award ID, Recipient Name, Recipient UEI, Award Amount (the obligation on that award ID, not money paid out), Total Outlays, '
                                           'Place of Performance State Code (carried, never used to place an award), Awarding Agency, generated_internal_id; '
                                           'contract_number and property_id are the HUD keys the Award ID begins with. Left out: the search group code.')
tx_rec = []
for hf in HIST:
    hkey = 'usahist' if len(HIST) == 1 else 'usahist:' + hf[4:-15]
    hist = json.load(open(P(hf), encoding='utf-8'))
    REL_UH = f'USAspending awards and transactions for contract {hf[4:-15]}, all years (read 2026-12-20)'
    # Three transactions on WA19Q001002-13I are alike in every field the API returns (2013-08-21, $48,824 each) and sum to that award's
    # amount ($146,472), so they are three transactions, not a repeated row: each keeps its position in the file (row_in_file).
    for n_, t in sorted(enumerate(hist['transactions'], 1), key=lambda x: (x[1]['action_date'], x[1]['award_id'], x[0])):
        cn = t['award_id'].split('-')[0]
        if cn not in con_rec or not t['award_id'].startswith(cn + '-'):
            raise BuildError(f'transaction award ID does not begin with a {ST} contract number')
        f = {'contract_number': cn, 'property_id': con_prop[cn], 'award_id': t['award_id'], 'action_date': t['action_date'],
             'federal_action_obligation': t['federal_action_obligation'], 'action_type_description': t.get('action_type_description', ''), 'row_in_file': n_}
        tx_rec.append(b.record('usaspending_transaction', REL_UH, PE(con_prop[cn]), 'hud_property_id', '', f, hkey))
if HIST:
    b.columns_kept['usaspending_transaction'] = 'award_id, action_date, federal_action_obligation, action_type_description, with the HUD contract number and property ID the award ID begins with, and row_in_file (the transaction\'s place in the API response, because the API returns no transaction ID and three transactions on one award are alike in every other field)'

C.b, C.keep, C.rows_csv = b, keep, rows_csv
PROFILE.load(C)   # the state's own records (Washington: Seattle registrations and code records, Attorney General complaints)

# ── mortgage sub-lane ────────────────────────────────────────────────────
cf_rows, cf_rec, hm = [], [], {}
if HAS_CFPB:
    REL_CF = f'CFPB Consumer Complaint Database, {STNAME}, product Mortgage (read 2026-12-20; no narratives)'
    cf_rows = sorted(rows_csv(P(f'cfpb_{st}_mortgage.csv')), key=lambda r: int(r['Complaint ID']))
    CF_COLS = [c for c in cf_rows[0].keys() if c != 'ZIP code']
    for r in cf_rows:
        cf_rec.append(b.record('cfpb_mortgage_complaint', REL_CF, 'cfpb_complaint:' + r['Complaint ID'], 'cfpb_complaint_id', r['Company'], keep(r, CF_COLS), 'cfpb'))
    b.columns_kept['cfpb_mortgage_complaint'] = 'columns kept: ' + ', '.join(CF_COLS) + '. Left out: ZIP code. The file holds no narratives and none were fetched.'
if HAS_HMDA:
    for yr in ('2025', '2024'):
        fl = json.load(open(P(f'hmda_filers_{st}_{yr}.json'), encoding='utf-8'))['institutions']
        ag_ = json.load(open(P(f'hmda_agg_{st}_{yr}.json'), encoding='utf-8'))['aggregations']
        rel = f'HMDA Data Browser, {STNAME}, {yr} (read 2026-12-20)'
        for x in sorted(fl, key=lambda x: x['lei']):
            b.record('hmda_filer', rel, 'hmda_lender_lei:' + x['lei'], 'lei', x['name'], {'lei': x['lei'], 'name': x['name'], 'count': x['count'], 'period': x['period']},
                     'hmdaf' + yr[2:])
        act = {}
        for a in sorted(ag_, key=lambda a: int(a['actions_taken'])):
            act[a['actions_taken']] = (a['count'], b.record('hmda_action_count', rel, f'hmda_{st}_year:' + yr, 'hmda_state_year', f'HMDA {STNAME} {yr}, all lenders',
                                                            {'year': yr, 'actions_taken': a['actions_taken'], 'count': a['count'], 'sum': a['sum']}, 'hmdaa' + yr[2:]))
        hm[yr] = {'lenders': len({x['lei'] for x in fl}), 'filer_sum': sum(x['count'] for x in fl), 'by_action': {k: v[0] for k, v in act.items()},
                  'recs': {k: v[1] for k, v in act.items()}}
        # 0.4.1: HMDA's aggregation view and its filer list can differ by a few records (11 jurisdictions in 2025); both are
        # carried as published and the difference is stated beside T23, instead of stopping the build
        hm[yr]['differs'] = sum(hm[yr]['by_action'].values()) - hm[yr]['filer_sum']
    b.columns_kept['hmda_filer'] = f'lei, name, count (loan application records the lender filed for {STNAME}), period. Lists only; no applicant rows.'
    b.columns_kept['hmda_action_count'] = f'year, actions_taken, count, sum (loan amounts) for all {STNAME} records. No rates are computed.'

# ── shared-detail records (exact text; never identity) ────────────────────
own_org = collections.defaultdict(set)
for p in st_props:
    if p['owner_organization_name']:
        own_org[name_key(p['owner_organization_name'])].add((p['owner_participant_id'], p['property_id']))
rec_names = collections.defaultdict(set)
for aid, rid in aw_by_id.items():
    f = b.rec_by_id[rid]['fields']
    if f['Recipient Name']:
        rec_names[name_key(f['Recipient Name'])].add(aid)
nm_rec = {}
for n in sorted(set(own_org) & set(rec_names)):
    aws = sorted(rec_names[n])
    f = {'name_text': n, 'rule': NAME_RULE, 'hud_owner_participant_ids': sorted({o for o, _ in own_org[n]}), 'hud_property_ids': sorted({p for _, p in own_org[n]}, key=int),
         'usaspending_award_ids': aws, 'recipient_ueis': sorted({b.rec_by_id[aw_by_id[a]]['fields']['Recipient UEI'] for a in aws} - {''})}
    nm_rec[n] = b.record('owner_recipient_name_match', 'made in this bundle from the HUD property file and the USAspending award records', 'shared_name:' + n,
                         'exact_name_text', n, f, 'mfprops', extra={'label': NAMEONLY, 'second_doc_id': b.doc_by_key['usa']})
hud_addr = collections.defaultdict(set)
for p in st_props:
    k = addr_key(p['address_line1_text'], p['city_name_text'])
    if k:
        hud_addr[k].add(p['property_id'])
li_addr = collections.defaultdict(set)
for r in li_rows:
    k = addr_key(r['proj_add'], r['proj_cty'])
    if k:
        li_addr[k].add(r['hud_id'])
la_rec = {}
for k in sorted(set(hud_addr) & set(li_addr)):
    f = {'address_text': k[0], 'city_text': k[1], 'rule': ADDR_RULE, 'hud_property_ids': sorted(hud_addr[k], key=int), 'lihtc_hud_ids': sorted(li_addr[k])}
    la_rec[k] = b.record('lihtc_hud_address_match', 'made in this bundle from the HUD property file and the LIHTC database', 'shared_address:' + '|'.join(k),
                         'exact_address_text', ', '.join(k), f, 'mfprops', extra={'label': NAMEONLY, 'second_doc_id': b.doc_by_key['lihtc']})
C.b, C.hud_addr, C.addr_key, C.ADDR_RULE, C.keep, C.rows_csv = b, hud_addr, addr_key, ADDR_RULE, keep, rows_csv
_sd = PROFILE.shared_detail(C)   # the state's own shared-detail streams (Washington: Seattle code records at HUD addresses)
for s in (['owner_recipient_name_match'] if HAS_USA else []) + ['lihtc_hud_address_match'] + _sd:
    b.columns_kept[s] = 'made in this bundle; label shared_detail_not_identity: an exact shared name or address is shared detail, never proof of the same owner or property'

# ── law and quotes ───────────────────────────────────────────────────────
cfr_t = markup_text(b.doc_paths['cfr5711'])
oig_t = norm(subprocess.run(['pdftotext', b.doc_paths['oig'], '-'], capture_output=True, check=True).stdout.decode('utf-8'))
R_ = 'the quoted words appear, whitespace collapsed, in the text of the cited file'
ECFR_ON = 'eCFR point in time 2026-12-01, read 2026-12-20'
LQ = {}
LQ['24 CFR 5.711(c)(1)'] = b.law_row('24 CFR 5.711(c)(1)', 'cfr5711', '§ 5.711(c)(1)', 'All Life-Threatening items must be corrected within 24 hours of receipt of notice of these items, unless HUD approves a variation.', cfr_t, ECFR_ON, R_)
LQ['24 CFR 5.711(c)(2)'] = b.law_row('24 CFR 5.711(c)(2)', 'cfr5711', '§ 5.711(c)(2)', 'For properties that scored below 60, the owner or PHA must conduct a survey of the entire project, including all units, inside areas, and outside areas, for any deficiency, and must electronically submit a copy of the results of the survey to HUD.', cfr_t, ECFR_ON, R_)
LQ['24 CFR 5.711(h)'] = b.law_row('24 CFR 5.711(h)', 'cfr5711', '§ 5.711(h)(2)(i)', 'Once a final score has been issued the owner or PHA must make the physical inspection report and all related documents available to residents during regular business hours upon reasonable request for review and copying.', cfr_t, ECFR_ON, R_)
LQ['24 CFR 5.711(i)'] = b.law_row('24 CFR 5.711(i)', 'cfr5711', '§ 5.711(i)', "The file of a property that receives a score of 30 points or less, or two successive scores under 60, on its inspection will be subject to additional administrative review. Properties that receive two successive scores under 60 may be referred to HUD's Departmental Enforcement Center (DEC) for evaluation. Properties that receive a score of 30 points or less shall be automatically referred to the DEC for evaluation.", cfr_t, ECFR_ON, R_)
LQ['24 CFR 5.711(i)(3)'] = b.law_row('24 CFR 5.711(i)(3)', 'cfr5711', '§ 5.711(i)(3)', "During the period of DEC evaluation, HUD's program offices continue to be responsible for routine business, oversight, and monitoring.", cfr_t, ECFR_ON, R_)
LQ['HUD OIG 2026-OE-0802'] = b.law_row('HUD OIG 2026-OE-0802', 'oig', 'page 9 (public housing) and page 12 (Multifamily Housing)',
                                       'If a property’s calculated score is 60 or higher but its unit deductions exceed 30 points, HUD automatically lowers the final NSPIRE inspection score to 59.',
                                       oig_t, 'memorandum dated July 24, 2026, read 2026-12-20', R_)
GQ = {'oig_ph': b.quote('oig', 'page 9 (public housing)', 'Of the 128 properties scoring 59, 119 (93.0 percent) received a final NSPIRE score of 59 due to unit-condition threshold deductions.', 'oig_text', oig_t, R_),
      'oig_mf': b.quote('oig', 'page 12 (Multifamily Housing)', 'Of the 228 properties scoring 59, 204 properties (89.5 percent) received a final NSPIRE score of 59 due to unit-condition threshold deductions.', 'oig_text', oig_t, R_),
      'oig_scope': b.quote('oig', 'page 1', 'Our evaluation scope was from March 1, 2025, to February 28, 2026.', 'oig_text', oig_t, R_)}
PROFILE.law(C, LQ, GQ, R_)   # the state's statutes (Washington: RCW sections, and the row showing RCW 36.22.179 repealed)

# ── totals ───────────────────────────────────────────────────────────────
def total(tid, what, value, unit, rule, docs, **extra):
    b.total(tid, what, value, unit, rule, docs)
    b.totals[-1].update(extra)


st_pids = set(prop_rec)
units = sum(int(p['property_total_unit_count'] or 0) for p in st_props)
total('T01', f"{ST} properties on HUD's multifamily Section 8 property file", len(st_pids), 'properties (HUD property_id)',
      f'distinct property_id where state_code is {ST}; national = distinct property_id on the whole file', ['mfprops'], national=national_props)
total('T02', 'Units at those properties as HUD lists them (property_total_unit_count)', units, 'units', f'sum of property_total_unit_count over the {ST} rows', ['mfprops'])
stat = collections.Counter(c['tracs_status_name'] for c in st_cons)
total('T03', f'Contracts at {ST} properties, by status Active / Expired / Pending', len(con_rec), 'contracts (contract_number)',
      f'contracts whose property_id is a {ST} property (never by the contract number prefix); assisted units = sum of assisted_units_count', ['mfcons', 'mfprops'],
      split=[stat['Active'], stat['Expired'], stat['Pending']], assisted_units=sum(int(c['assisted_units_count'] or 0) for c in st_cons),
      **{f'non_{ST}_prefix_contracts': sorted(c for c in con_rec if not c.startswith(ST))},
      **({'other_statuses': {k: v for k, v in sorted(stat.items()) if k not in ('Active', 'Expired', 'Pending')}}
         if set(stat) - {'Active', 'Expired', 'Pending'} else {}))
own_props = collections.defaultdict(set)
for pid, rid in owner_rec.items():
    own_props[b.rec_by_id[rid]['fields']['owner_participant_id']].add(pid)
multi_own = {k: v for k, v in own_props.items() if len(v) >= 2}
ctype = collections.Counter(p['owner_company_type'] or '(blank)' for p in st_props)
total('T04', f'Owners of the {len(st_pids)} {ST} properties by HUD owner participant ID; owners with 2 or more {ST} properties; properties those owners hold',
      [len(own_props), len(multi_own), sum(len(v) for v in multi_own.values())], ['owners (owner_participant_id)', 'owners', 'properties'],
      'distinct owner_participant_id; properties per ID counted by property_id', ['mfprops'], property_counts_by_owner_type=dict(sorted(ctype.items())))
agt_props = collections.defaultdict(set)
for pid, rid in agent_rec.items():
    agt_props[b.rec_by_id[rid]['fields']['mgmt_agent_participant_id']].add(pid)
multi_agt = {k: v for k, v in agt_props.items() if len(v) >= 2}
total('T05', f'Management agents by HUD participant ID; agents running 2 or more {ST} properties; properties those agents run',
      [len(agt_props), len(multi_agt), sum(len(v) for v in multi_agt.values())], ['management agents (mgmt_agent_participant_id)', 'management agents', 'properties'],
      'distinct mgmt_agent_participant_id; properties per ID counted by property_id', ['mfprops'])
names_ids = collections.defaultdict(set)
for pid, rid in owner_rec.items():
    f = b.rec_by_id[rid]['fields']
    names_ids[name_key(f['owner_organization_name'] or f['owner_individual_full_name'])].add(f['owner_participant_id'])
total('T06', f'Owner names listed under more than one participant ID among {ST} properties', len([n for n, s in names_ids.items() if n and len(s) > 1]), 'names',
      'owner name (organization, else individual full name) by the exact-name rule, counted when it carries 2 or more participant IDs; 0 here is a counted result', ['mfprops'])
mf_all = [r for v in mf_insp.values() for r, _ in v]
proto = collections.Counter(r['INSPECTION_PROTOCOL'] for r in mf_all)
total('T07', f"{ST} multifamily inspections on HUD's published score file; distinct properties; NSPIRE / UPCS; on the Section 8 file / not on it; Section 8 properties with no inspection row",
      len({r['INSPECTION_ID'] for r in mf_all}), 'inspections (INSPECTION_ID)', f'rows where STATE_NAME is {ST}; the file holds one inspection per property (the latest)', ['mfinsp', 'mfprops'],
      split={'distinct_properties': len(mf_insp), 'NSPIRE': proto['NSPIRE'], 'UPCS': proto['UPCS'], 'on_sec8_file': len(set(mf_insp) & st_pids),
             'not_on_sec8_file': len(set(mf_insp) - st_pids), 'sec8_without_inspection_row': len(st_pids - set(mf_insp))},
      dates=[min(r['INSPECTION_DATE'] for r in mf_all), max(r['INSPECTION_DATE'] for r in mf_all)] if mf_all else [])
low30 = sorted({r['PROPERTY_ID'] for r in mf_all if pts(r) <= 30}, key=int)
total('T08', f"{ST} multifamily properties whose published score is 30 or less (HUD's automatic referral line, 24 CFR 5.711(i))", len(low30), 'properties (HUD property_id)',
      "HUD's published score 30 or less", ['mfinsp'], property_ids=low30)
u60 = {r['PROPERTY_ID'] for r in mf_all if pts(r) < 60}
at59 = sorted({r['PROPERTY_ID'] for r in mf_all if pts(r) == 59}, key=int)
total('T09', f'{ST} multifamily properties whose published score is under 60; of them on the Section 8 file; of them exactly 59', [len(u60), len(u60 & st_pids), len(at59)],
      'properties (HUD property_id)', "HUD's published score under 60; exactly 59", ['mfinsp', 'mfprops'])
ph_all = [r for v in ph_insp.values() for r, _ in v]
pproto = collections.Counter(r['INSPECTION_PROTOCOL'] for r in ph_all)
ph59 = sorted({r['DEVELOPMENT_ID'] for r in ph_all if pts(r) == 59})
total('T10', f'{ST} public housing inspections; developments; PHAs; NSPIRE / UPCS; under 60; exactly 59; 30 or less', len({r['INSPECTION_ID'] for r in ph_all}),
      'inspections (INSPECTION_ID)', f'rows where STATE_NAME is {ST}', ['phinsp'],
      split={'developments': len(ph_insp), 'phas': len({r['PHA_CODE'] for r in ph_all}), 'NSPIRE': pproto['NSPIRE'], 'UPCS': pproto['UPCS'],
             'under_60': len([r for r in ph_all if pts(r) < 60]), 'exactly_59': len([r for r in ph_all if pts(r) == 59]), 'at_or_below_30': len([r for r in ph_all if pts(r) <= 30])},
      dates=[min(r['INSPECTION_DATE'] for r in ph_all), max(r['INSPECTION_DATE'] for r in ph_all)] if ph_all else [])
awf = [b.rec_by_id[r]['fields'] for r in aw_by_id.values()]
pop = collections.Counter(f['Place of Performance State Code'] for f in awf)
if HAS_USA:
    total('T11', f'{ST} contracts with at least one USAspending award record active in the FY2025 search window (2024-10-01 to 2025-09-30) whose Award ID begins with the contract number; award records; award amount sum; recipient UEIs; award records without a UEI',
          len({f['contract_number'] for f in awf}), 'contracts (contract_number)',
          f"an award counts only when its Award ID begins with a {ST} contract number followed by '-'; Award Amount is the obligation on that award ID as USAspending lists it, not money paid out",
          ['usa', 'usapull', 'mfcons'], of=len(con_rec),
          split={'award_records': len(awf), 'award_amount_sum': round(sum(float(f['Award Amount'] or 0) for f in awf), 2),
                 'recipient_ueis': len({f['Recipient UEI'] for f in awf} - {''}), 'awards_without_uei': len([f for f in awf if not f['Recipient UEI']])},
          award_records_by_award_id_year=dict(sorted(collections.Counter(f['Award ID'].split('-')[1][:2] for f in awf).items())))
    total('T12', f'USAspending place-of-performance codes on the award records for {ST} properties', dict(sorted(pop.items(), key=lambda x: (-x[1], x[0]))), 'awards (Award ID)',
          'counted as carried; the join is by contract number, never by this field', ['usa'])
# T13: properties scored 30 or less that are on the Section 8 file, each with its contract rows and the obligations dated after its inspection
L30 = [p for p in low30 if p in st_pids]
if any(len(mf_insp[p]) != 1 for p in L30):
    raise BuildError('a property scored 30 or less has more than one inspection row; T13 is written for one')
HISTC = {f[4:-15] for f in HIST}
TXKEY = lambda r: (b.rec_by_id[r]['fields']['action_date'], b.rec_by_id[r]['fields']['award_id'], float(b.rec_by_id[r]['fields']['federal_action_obligation']))


def cons_of(P30):   # every contract of the property, in contract-number order (0.4.0)
    return sorted((c for c in st_cons if c['property_id'] == P30), key=lambda c: c['contract_number'])
def cinfo(c):
    return {'contract_number': c['contract_number'], 'program': c['program_type_name'], 'assisted_units': int(c['assisted_units_count']),
            'contract_status': c['tracs_status_name'], 'current_term': [c['tracs_effective_date'], c['tracs_current_expiration_date']]}
def t13_detail(P30):
    i30 = mf_insp[P30][0][0]
    c30 = cons_of(P30)
    after = sorted((r for r in tx_rec if b.rec_by_id[r]['fields']['property_id'] == P30 and b.rec_by_id[r]['fields']['action_date'] > i30['INSPECTION_DATE']),
                   key=TXKEY)   # 0.4.1: in the key's stated order (action date, award ID, obligation), not the order the API listed ties in
    return {'property_id': P30, 'hud_published_points': int(pts(i30)) if pts(i30).is_integer() else pts(i30), 'inspection_id': i30['INSPECTION_ID'],
            'inspection_date': i30['INSPECTION_DATE'], 'protocol': i30['INSPECTION_PROTOCOL'], 'contract_number': c30[0]['contract_number'],
            'program': c30[0]['program_type_name'], 'assisted_units': int(c30[0]['assisted_units_count']), 'contract_status': c30[0]['tracs_status_name'],
            'current_term': [c30[0]['tracs_effective_date'], c30[0]['tracs_current_expiration_date']],
            'obligations_dated_after_inspection': [{'award_id': b.rec_by_id[r]['fields']['award_id'], 'action_date': b.rec_by_id[r]['fields']['action_date'],
                                                   'obligation': b.rec_by_id[r]['fields']['federal_action_obligation']} for r in after],
            **({'other_contracts': [cinfo(c) for c in c30[1:]]} if len(c30) > 1 else {})}
T13_RULE = ('the property in T08 that is on the Section 8 file, its contract rows, and the USAspending transactions on award IDs beginning with its contract number dated after the inspection'
            if len(L30) == 1 else 'each property in T08 that is on the Section 8 file, its contract rows, and the USAspending transactions on award IDs beginning with its contract number dated after the inspection')
_t13x = {'detail': t13_detail(L30[0])} if len(L30) == 1 else {'details': [t13_detail(p) for p in L30]}
total('T13', f'The {ST} propert{"y" if len(L30) == 1 else "ies"} scored 30 or less: score, inspection, contract term, and federal obligations dated after the inspection', len(L30),
      'properties (HUD property_id)', T13_RULE if L30 else 'no property on the Section 8 file has a published score of 30 or less; 0 here is a counted result',
      ['mfinsp', 'mfcons'] + [('usahist' if len(HIST) == 1 else 'usahist:' + c) for c in sorted(HISTC)], **(_t13x if L30 else {}))
if HAS_USA:
    total('T14', 'Exact organization names shared by HUD owner names and USAspending recipient names (shared detail, not identity)', len(nm_rec), 'names',
          'owner_organization_name and Recipient Name equal by the exact-name rule; labeled shared_detail_not_identity', ['mfprops', 'usa'], label=NAMEONLY)
total('T15', f'{ST} tax-credit projects; units; low-income units', len(li_rec), 'projects (LIHTC hud_id)', f'distinct hud_id where proj_st is {ST}; units summed where the cell is a number',
      ['lihtc'], split={'units': sum(int(float(r['n_units'])) for r in li_rows if re.fullmatch(r'-?\d+(\.\d+)?', r['n_units'])),
                        'low_income_units': sum(int(float(r['li_units'])) for r in li_rows if re.fullmatch(r'-?\d+(\.\d+)?', r['li_units']))})
total('T16', f'Exact address text shared by a {ST} tax-credit project and a {ST} HUD Section 8 property (shared detail, not identity)', len(la_rec), 'addresses',
      'address_line1_text + city_name_text and proj_add + proj_cty equal by the exact-address rule; labeled shared_detail_not_identity', ['mfprops', 'lihtc'], label=NAMEONLY)
PROFILE.totals(C, total)   # the state's own totals (Washington: T17 to T21)
if HAS_CFPB:
    total('T22', f'CFPB mortgage complaints about {STNAME}; companies; timely response No', len({r['Complaint ID'] for r in cf_rows}), 'complaints (Complaint ID)',
          'distinct Complaint ID; companies = distinct Company; dates = earliest and latest Date received', ['cfpb'],
          split={'companies': len({r['Company'] for r in cf_rows}), 'timely_no': len([r for r in cf_rows if r['Timely response?'] == 'No'])},
          dates=[min(r['Date received'][:10] for r in cf_rows), max(r['Date received'][:10] for r in cf_rows)])
if HAS_HMDA:
    h = hm['2025']
    total('T23', f'HMDA {STNAME} 2025: loan application records; lenders; originated (action 1); denied (action 3)', sum(h['by_action'].values()), 'loan application records',
          ('sum of the action counts, checked against the sum of the filer list; lenders = distinct LEI' if not any(hm[y]['differs'] for y in hm) else
           'sum of the action counts; lenders = distinct LEI. HMDA publishes two views that should agree and here do not: '
           + '; '.join(f"for {y} the action counts sum to {sum(hm[y]['by_action'].values()):,} and the filer list to {hm[y]['filer_sum']:,}, "
                       f"{abs(hm[y]['differs']):,} {'fewer' if hm[y]['differs'] > 0 else 'more'} in the filer list" for y in sorted(hm) if hm[y]['differs'])
           + '. Both are carried as published; no reason is given in either'), ['hmdaa25', 'hmdaf25'],
          split={'lenders': h['lenders'], 'originated': h['by_action']['1'], 'denied': h['by_action']['3']})

# ── T24 (0.5.0): how many Section 8 properties carry each kind of linked record ─────
# the state profile's address-only streams, each with its T24 name and the document its other side comes from
ADDR_T24 = {'seattle_lt_hud_address_match': ('with_seattle_landlord_tenant_address_match_shared_detail', 'code',
                                             'a Seattle LandLord/Tenant code record at the same address text (shared detail, not identity)')}
p_con = collections.defaultdict(list)
for c in st_cons:
    p_con[c['property_id']].append(c['contract_number'])
p_aw = collections.defaultdict(list)
for a, rid in aw_by_id.items():
    p_aw[b.rec_by_id[rid]['fields']['property_id']].append(a)
p_li = collections.defaultdict(list)
for k, rid in la_rec.items():
    for p in b.rec_by_id[rid]['fields']['hud_property_ids']:
        p_li[p].append(rid)
p_sd = {s: collections.defaultdict(list) for s in PROFILE.ADDRESS_STREAMS}
for r in b.records:
    if r['stream'] in p_sd:
        for p in r['fields']['hud_property_ids']:
            p_sd[r['stream']][p].append(r['record_id'])
for s in p_sd:
    if s not in ADDR_T24:
        raise BuildError('no T24 name for the address stream ' + s)
t24 = {'properties': len(st_pids), 'with_contract_rows': len([p for p in st_pids if p_con.get(p)]),
       'with_inspection_row': len([p for p in st_pids if p in mf_insp]), 'with_owner_participant_id': len([p for p in st_pids if p in owner_rec]),
       'with_agent_participant_id': len([p for p in st_pids if p in agent_rec])}
if HAS_USA:
    t24['with_award_record_by_contract_number'] = len([p for p in st_pids if p_aw.get(p)])
t24['with_tax_credit_address_match_shared_detail'] = len([p for p in st_pids if p_li.get(p)])
for s in p_sd:
    t24[ADDR_T24[s][0]] = len([p for p in st_pids if p_sd[s].get(p)])
total('T24', f"{ST} properties on HUD's Section 8 property file, and how many carry each linked record: contract rows; an inspection row; an owner participant ID; "
      'a management agent participant ID; ' + ('an award record found by contract number; ' if HAS_USA else '')
      + 'a tax-credit project at the same address text (shared detail, not identity)' + ''.join('; ' + ADDR_T24[s][2] for s in p_sd),
      t24, 'properties (HUD property_id)',
      "each property on HUD's Section 8 property file counted once per kind of linked record; contract rows and inspection rows by property_id; owner and agent by "
      "participant ID on the property row; " + ("award records whose Award ID begins with one of the property's contract numbers followed by '-'; " if HAS_USA else
      f'award records not pulled for {ST}, so that kind is left out, never counted as 0; ') + 'address matches by the exact-address rule. A property with none of a kind is counted out of that kind.',
      ['mfprops', 'mfcons', 'mfinsp'] + (['usa'] if HAS_USA else []) + ['lihtc'] + [ADDR_T24[s][1] for s in p_sd])

# ── findings ─────────────────────────────────────────────────────────────
F = {}
if len(L30) == 1:
    P30 = L30[0]
    pname30 = st_props[[p['property_id'] for p in st_props].index(P30)]['property_name_text']
    i30, i30rec = mf_insp[P30][0]
    c30 = cons_of(P30)
    after = sorted((r for r in tx_rec if b.rec_by_id[r]['fields']['property_id'] == P30 and b.rec_by_id[r]['fields']['action_date'] > i30['INSPECTION_DATE']),
                   key=TXKEY)   # 0.4.1: in the key's stated order (action date, award ID, obligation), not the order the API listed ties in
    tx_after = b.rec_by_id[after[0]]['fields'] if after else None
    F['f1'] = b.finding(
        'export.housing.score_30_or_less_contract_and_money_after', '1', 'found', ['documented_anomaly'], ['law', 'record'],
        f"HUD's published score for property {P30} ({pname30}) is {cell(float(i30['INSPECTION_SCORE']))}, from {i30['INSPECTION_PROTOCOL']} inspection {i30['INSPECTION_ID']} on "
        f"{i30['INSPECTION_DATE']}. HUD's rule sends a property scoring 30 points or less automatically to its Departmental Enforcement Center for evaluation (24 CFR 5.711(i)). "
        f"The property's contract {c30[0]['contract_number']} ({c30[0]['program_type_name']}, {c30[0]['assisted_units_count']} assisted units) is listed {c30[0]['tracs_status_name']} "
        f"with a current term from {c30[0]['tracs_effective_date']} to {c30[0]['tracs_current_expiration_date']}, and "
        + (f"USAspending lists a federal obligation of ${tx_after['federal_action_obligation']:,.0f} on award {tx_after['award_id']} with action date {tx_after['action_date']}."
           if tx_after else ("USAspending lists no transaction on its contract dated after the inspection." if c30[0]['contract_number'] in HISTC
                             else "its USAspending transaction history has not been pulled yet."))
        + (f" The property also has {plural(len(c30) - 1, 'contract', 'contracts')} " + ', '.join(
            f"{c['contract_number']} ({c['program_type_name']}, {c['assisted_units_count']} assisted units, {c['tracs_status_name']})" for c in c30[1:])
           + '; every contract is listed in T13.' if len(c30) > 1 else ''),
        [LQ['24 CFR 5.711(i)'], LQ['24 CFR 5.711(i)(3)']], [i30rec] + [con_rec[c['contract_number']] for c in c30] + after, 1, 'properties (HUD property_id)',
        ['Whether HUD referred the property to the Departmental Enforcement Center, and what the evaluation concluded, is not in any public file',
         "24 CFR 5.711(i)(3) keeps HUD's program offices on routine business, oversight and monitoring during the evaluation, so the later obligation and the contract term are record, not a finding of breach",
         PROFILE.HUD_REQUEST['not_shown']])
elif L30:
    _rs = [mf_insp[p][0][1] for p in L30] + [con_rec[c['contract_number']] for c in st_cons if c['property_id'] in L30]
    _rs += [r for r in tx_rec if b.rec_by_id[r]['fields']['property_id'] in L30
            and b.rec_by_id[r]['fields']['action_date'] > mf_insp[b.rec_by_id[r]['fields']['property_id']][0][0]['INSPECTION_DATE']]
    F['f1'] = b.finding(
        'export.housing.score_30_or_less_contract_and_money_after', '1', 'found', ['documented_anomaly'], ['law', 'record'],
        f"{len(L30)} {STNAME} properties on HUD's Section 8 property file carry a published score of 30 points or less ("
        + '; '.join(f"{p} {mf_insp[p][0][0]['PROPERTY_NAME']}, {cell(float(mf_insp[p][0][0]['INSPECTION_SCORE']))} on {mf_insp[p][0][0]['INSPECTION_DATE']}" for p in L30)
        + "). HUD's rule sends a property scoring 30 points or less automatically to its Departmental Enforcement Center for evaluation (24 CFR 5.711(i)). "
        "Each property's contract rows and the federal obligations dated after its inspection are listed in T13.",
        [LQ['24 CFR 5.711(i)'], LQ['24 CFR 5.711(i)(3)']], _rs, len(L30), 'properties (HUD property_id)',
        ['Whether HUD referred each property to the Departmental Enforcement Center, and what the evaluation concluded, is not in any public file',
         "24 CFR 5.711(i)(3) keeps HUD's program offices on routine business, oversight and monitoring during the evaluation, so later obligations and contract terms are record, not a finding of breach",
         PROFILE.HUD_REQUEST['not_shown']])
F['f2'] = b.finding(
    'export.housing.owner_portfolio_by_participant_id', '1', 'found', ['documented_anomaly'], ['record'],
    f"{len(multi_own)} owners, each one HUD owner participant ID, hold 2 or more of the {len(st_pids)} {ST} properties on HUD's Section 8 property file: "
    f"{sum(len(v) for v in multi_own.values())} properties in all. Rows are ordered by participant ID.",
    [], [owner_rec[p] for k in multi_own for p in multi_own[k]], len(multi_own), 'owners (owner_participant_id)',
    ['Owners outside HUD programs: county parcel and deed records were not reached, so market-rate holdings of the same owners are not shown',
     'Common control: two participant IDs with related names are never merged; a participant ID is HUD\'s key, not a corporate family'],
    extra={'properties': sum(len(v) for v in multi_own.values())})
F['f3'] = b.finding(
    'export.housing.management_agent_reach_by_participant_id', '1', 'found', ['documented_anomaly'], ['record'],
    f"{len(multi_agt)} management agents, each one HUD participant ID, run 2 or more {ST} properties on HUD's Section 8 property file: "
    f"{sum(len(v) for v in multi_agt.values())} properties in all.",
    [], [agent_rec[p] for k in multi_agt for p in multi_agt[k]], len(multi_agt), 'management agents (mgmt_agent_participant_id)',
    ['Who employs the agent or holds it: HUD lists the agent, not its owners', 'Properties the agent runs outside HUD programs are not in this file'],
    extra={'properties': sum(len(v) for v in multi_agt.values())})
off = sorted((aid for aid, rid in aw_by_id.items() if b.rec_by_id[rid]['fields']['Place of Performance State Code'] != ST))
if HAS_USA:
  F['f4'] = b.finding(
    f'export.housing.federal_location_field_misplaces_{st}_awards', '1', 'found', ['documented_anomaly'], ['record'],
    f"{len(off)} of the {len(aw_by_id)} USAspending award records for {STNAME} properties carry another state's place-of-performance code ("
    + ', '.join(f'{k} {v}' for k, v in sorted(pop.items(), key=lambda x: (-x[1], x[0])) if k != ST) +
    f"). Each award is tied to its {STNAME} property by the HUD contract number its Award ID begins with, so this field can't be used to place federal housing money.",
    [], [aw_by_id[a] for a in off], len(off), 'awards (Award ID)',
    ['Why USAspending lists another state: the field is as the awarding system reported it, and no reason is published',
     f'Awards for {STNAME} properties found only by place of performance, without the contract number, are not looked for'])
r59 = [rid for p in at59 for _, rid in mf_insp[p]] + [rid for d_ in ph59 for _, rid in ph_insp[d_]]
F['f5'] = b.finding(
    'export.housing.scores_at_59_unit_rule_not_public', '1', 'candidate', ['documented_anomaly'], ['law', 'record'],
    f"{len(at59)} {ST} multifamily {plural(len(at59), 'property', 'properties')} and {len(ph59)} {ST} public housing {plural(len(ph59), 'development', 'developments')} carry HUD's published score of exactly 59. HUD's Inspector General found that "
    "HUD lowers a score to 59 when unit deductions exceed 30 points, and that most scores of exactly 59 in its national review were set that way (93.0 percent in public housing, "
    f"89.5 percent in Multifamily Housing). Which {STNAME} scores were lowered can't be shown: unit deductions are not published.",
    [LQ['HUD OIG 2026-OE-0802']], r59, len(at59) + len(ph59), 'properties and developments (HUD property_id, DEVELOPMENT_ID)',
    [f'Unit deductions behind each score are not published, so no {STNAME} 59 is said to have been lowered',
     f"The Inspector General's review covered NSPIRE inspections from March 1, 2025 to February 28, 2026 nationally; its percentages are not {STNAME} figures"],
    extra={'split': [len(at59), len(ph59)], 'guidance_quote_ids': [GQ['oig_ph'], GQ['oig_mf'], GQ['oig_scope']]})
PROFILE.findings(C, F, LQ)   # the state's own findings (Washington: f6 manufactured-home complaints, f7 Seattle code records at HUD addresses)
MX = PROFILE.mortgage(C)   # the state's own mortgage complaints, if any (Washington: Attorney General Mortgage Lending)
if HAS_CFPB and HAS_HMDA:
    mort_vals = {'cfpb_complaints': len(cf_rows), **({MX['key']: MX['count']} if MX else {}),
                 'hmda_2025_records': sum(hm['2025']['by_action'].values()), 'hmda_2025_denied': hm['2025']['by_action']['3']}
    F['f8'] = b.finding(
        'export.housing.mortgage_complaints_and_lending_counts', '1', 'found', ['documented_anomaly'], ['record'],
        f"Mortgage sub-lane, counts only: {mort_vals['cfpb_complaints']:,} CFPB mortgage complaints about {STNAME}" + (f" and {MX['phrase']}" if MX else '')
        + f"; HMDA lists {mort_vals['hmda_2025_records']:,} {STNAME} loan application records for 2025, of which "
        f"{mort_vals['hmda_2025_denied']:,} were denied (action 3). No rate is computed and no lender is ordered by count.",
        [], cf_rec + (MX['records'] if MX else []), len(cf_rows) + (MX['count'] if MX else 0), MX['count_unit'] if MX else 'complaints (CFPB Complaint ID)',
        (MX['not_shown_first'] if MX else []) + ['Foreclosure filings by servicer: county and court records were not reached',
                                                  'CFPB company names and HMDA lender names are never joined except as shared detail'],
        extra={'values': mort_vals})

# ── gaps ─────────────────────────────────────────────────────────────────
G = {}
def gap(k, gtype, item, why, blocks, where, flag=None):
    G[k] = b.gap(gtype, item, why, blocks, where, flag)

PROFILE.gaps(C, gap, F)   # the state's own gaps
F1 = F.get('f1', 'T08')   # gaps about the 30-or-less property block f1, or T08 where no property is at or below 30
gap('phroster', 'source_not_reached', 'HUD public housing development roster (map server not allowed by choice); only inspected developments are held',
    'public housing developments without an inspection row are not counted', ['area: Overlay 1 public housing'], 'HUD open data map server, or a hand download')
gap('defic', 'records_request_not_sent', f"HUD inspection deficiency details behind each score ({PROFILE.HUD_REQUEST['gap_item']})",
    'what the inspectors found behind each published score', [F1, F['f5']], PROFILE.HUD_REQUEST['gap_where'])
if L30:   # 0.4.0: no referral to ask about where no property on the Section 8 file is at 30 or less
    gap('dec', 'not_published', 'Whether HUD referred the 30-or-less property to the Departmental Enforcement Center, and the result' if len(L30) == 1 else
        f'Whether HUD referred each of the {len(L30)} properties scored 30 or less to the Departmental Enforcement Center, and the result',
        '24 CFR 5.711(i) makes the referral automatic; the file does not show it', [F1], PROFILE.HUD_REQUEST['dec_where'])
gap('twosucc', 'source_limit', 'Two successive scores under 60 can\'t be tested: the published file holds one inspection per property',
    '24 CFR 5.711(i) names two successive scores under 60 as a review trigger', [F1], 'HUD inspection history (not published as a file)')
gap('unitded', 'not_published', 'Unit deductions behind scores of exactly 59 are not published', f'which {STNAME} 59s were lowered by the unit-deduction rule',
    [F['f5']], PROFILE.HUD_REQUEST['unit_where'])
if HAS_USA:
    gap('uei', 'no_official_id', 'No official ID ties USAspending recipients (UEI) to HUD owners (participant ID); name ties are shared detail only',
        'joining federal money to owners by an official ID', ['T14', F['f2']], 'SAM.gov entity records by UEI, beside HUD participant records')
for _k, _f, _what in (('usa', HAS_USA, 'USAspending award records by HUD contract number'), ('cfpb', HAS_CFPB, f'CFPB mortgage complaints about {STNAME}'),
                      ('hmda', HAS_HMDA, f'HMDA {STNAME} lender lists and action counts (2024, 2025)')):
    if not _f:
        gap('pull_' + _k, 'per_state_pull_missing', f'{_what}: not yet pulled for {STNAME} (a national source read state by state)',
            'federal money and the mortgage sub-lane, beside the HUD files', ['area D: mortgage sub-lane' if _k != 'usa' else 'Overlay 1: federal money by contract'],
            'the same national pull used for Washington, run for this state', 'per_state_pull_missing')

# ── reports ──────────────────────────────────────────────────────────────
qtext = {q['quote_id']: q for q in b.quotes}
law_of_q = {x['quote_id']: x['cite'] for x in b.law}
pname = {p['property_id']: p['property_name_text'] for p in st_props}
pcity = {p['property_id']: p['city_name_text'] for p in st_props}
tot = {t['id']: t for t in b.totals}


def tline(t):
    extra = []
    for k in ('split', 'rows', 'of', 'of_rows', 'national', 'assisted_units', 'business_ids', 'dates', 'property_ids'):
        if k in t:
            v = t[k]
            extra.append(f"{k.replace('_', ' ')}: " + (', '.join(f"{kk.replace('_', ' ')} {fmtv(vv)}" for kk, vv in v.items()) if isinstance(v, dict) else fmtv(v)))
    val = ', '.join(f'{k} {fmtv(v)}' for k, v in t['value'].items()) if isinstance(t['value'], dict) else fmtv(t['value'])
    unit = ' / '.join(t['count_unit']) if isinstance(t['count_unit'], list) else t['count_unit']
    return f"- {t['id']}. {t['what']}: {val} ({unit})" + ('; ' + '; '.join(extra) if extra else '') + f". Rule: {t['rule']}. " + ' '.join(f'[D:{S(d)}]' for d in t['doc_ids'])


def r01():
    _src = (["HUD's Multifamily Section 8 property and contract files and its inspection score files (dated 04/08/2026)", 'the LIHTC database']
            + (['USAspending award records joined by contract number'] if HAS_USA else []) + PROFILE.SOURCES
            + ([('CFPB mortgage complaints and HMDA counts' if HAS_HMDA else 'CFPB mortgage complaints')] if HAS_CFPB else (['HMDA counts'] if HAS_HMDA else [])))
    out = ['# 01. The record', '',
           f"_Housing in {STNAME}, {PROFILE.EDITION}. " + ', '.join(_src) + ", all read 2026-12-20. Each count names its rule and its source; values stand side by side and carry no comparison._", '',
           '## Totals', '']
    out += [tline(t) for t in b.totals]
    _spine, _areas = PROFILE.r01_areas(C, G, DI)
    out += ['', '## Where each area of the housing system stands in this version', ''] + _spine + [
            f"- Overlay 1, HUD and tax credits: held (T01 to T16). {DI('mfprops')} {DI('lihtc')}"] + _areas + ['',
            "## HUD's published score: how it is shown", '',
            f"- HUD's published score is carried as HUD lists it, with its protocol and date, in field HUD_PUBLISHED_POINTS. It is never used to order, rank or color rows; tables are in ID order. {DI('mfinsp')} {DI('phinsp')}",
            f"- HUD's rule for the score: \"{qtext[LQ['24 CFR 5.711(i)']]['quote_text']}\" [Q:{S(LQ['24 CFR 5.711(i)'])}] [L:24 CFR 5.711(i)]",
            f"- The published file holds one inspection per property, so two successive scores can't be compared. [G:{S(G['twosucc'])}]", '',
            f"## {ST} multifamily properties with HUD's published score under 60, in property ID order", '',
            f"| Property ID | Name as listed | City | HUD's published score | Protocol | Inspection date | On the Section 8 file | Record ({DI('mfinsp')}) |", '|---|---|---|---|---|---|---|---|']
    for pid in sorted(u60, key=int):
        for r, rid in mf_insp[pid]:
            out.append(f"| {pid} | {r['PROPERTY_NAME']} | {r['CITY']} | {r['INSPECTION_SCORE']} | {r['INSPECTION_PROTOCOL']} | {r['INSPECTION_DATE']} | {'yes' if pid in st_pids else 'no'} | {RI(rid)} |")
    out += ['', f"## {ST} public housing developments with HUD's published score under 60, in development ID order", '',
            f"| Development ID | Name as listed | PHA | HUD's published score | Protocol | Inspection date | Record ({DI('phinsp')}) |", '|---|---|---|---|---|---|---|']
    for d_ in sorted(ph_insp):
        for r, rid in ph_insp[d_]:
            if pts(r) < 60:
                out.append(f"| {d_} | {r['DEVELOPMENT_NAME']} | {r['PHA_NAME']} ({r['PHA_CODE']}) | {r['INSPECTION_SCORE']} | {r['INSPECTION_PROTOCOL']} | {r['INSPECTION_DATE']} | {RI(rid)} |")
    for P30 in L30:
        i30, i30rec = mf_insp[P30][0]
        out += ['', '## The property scored 30 or less: its records side by side' if len(L30) == 1 else f'## Property {P30}, scored 30 or less: its records side by side', '',
                f"- Inspection: {i30['INSPECTION_ID']}, {i30['INSPECTION_PROTOCOL']}, {i30['INSPECTION_DATE']}, HUD's published score {i30['INSPECTION_SCORE']}. {RI(i30rec)}"]
        for c in [c for c in st_cons if c['property_id'] == P30]:
            out.append(f"- Contract {c['contract_number']}: {c['program_type_name']}, {c['assisted_units_count']} assisted units, status {c['tracs_status_name']}, current term {c['tracs_effective_date']} to "
                       f"{c['tracs_current_expiration_date']}, first effective term ending {c['tracs_overall_expiration_date']}. {RI(con_rec[c['contract_number']])}")
        for r in tx_rec:
            f = b.rec_by_id[r]['fields']
            if f['property_id'] != P30:
                continue
            out.append(f"- USAspending transaction on award {f['award_id']}: {f['action_type_description']}, action date {f['action_date']}, obligation ${f['federal_action_obligation']:,.0f}"
                       f" ({'after' if f['action_date'] > i30['INSPECTION_DATE'] else 'before'} the inspection). {RI(r)}")
        out.append(f"- During the evaluation HUD's program offices stay on routine business: \"{qtext[LQ['24 CFR 5.711(i)(3)']]['quote_text']}\" [Q:{S(LQ['24 CFR 5.711(i)(3)'])}] [L:24 CFR 5.711(i)(3)]")
    out += ['', f'## Owners holding 2 or more {ST} properties, in participant ID order (HUD owner participant ID; never merged by name)', '',
            f'| Owner participant ID | Owner as HUD lists it | Owner type | {ST} properties | Records ({DI("mfprops")}) |', '|---|---|---|---|---|']
    for k in sorted(multi_own, key=int):
        f0 = b.rec_by_id[owner_rec[sorted(multi_own[k], key=int)[0]]]['fields']
        nm = f0['owner_organization_name'] or (f0['owner_individual_full_name'] + (f" ({f0['owner_individual_title_text']})" if f0['owner_individual_title_text'] else ''))
        props = sorted(multi_own[k], key=int)
        out.append(f"| {k} | {nm} | {f0['owner_company_type'] or 'blank'} | " + '; '.join(f"{p} {pname[p]} ({pcity[p]})" for p in props) + ' | ' + ' '.join(RI(owner_rec[p]) for p in props) + ' |')
    out += ['', f'## Management agents running 2 or more {ST} properties, in participant ID order', '',
            f'| Agent participant ID | Agent as HUD lists it | {ST} properties | Records ({DI("mfprops")}) |', '|---|---|---|---|']
    for k in sorted(multi_agt, key=int):
        props = sorted(multi_agt[k], key=int)
        f0 = b.rec_by_id[agent_rec[props[0]]]['fields']
        out.append(f"| {k} | {f0['mgmt_agent_org_name'] or f0['mgmt_agent_full_name']} | {len(props)} | " + ' '.join(RI(agent_rec[p]) for p in props) + ' |')
    if HAS_USA:
        out += ['', f"## USAspending award records whose place-of-performance code is not {ST}, in Award ID order", '',
                f'| Award ID | Contract | Property ID | Place of performance as listed | Award Amount (obligation) | Record ({DI("usa")}) |', '|---|---|---|---|---|---|']
        for a in off:
            f = b.rec_by_id[aw_by_id[a]]['fields']
            out.append(f"| {a} | {f['contract_number']} | {f['property_id']} | {f['Place of Performance State Code']} | ${float(f['Award Amount'] or 0):,.0f} | {RI(aw_by_id[a])} |")
    if HAS_HMDA:
        out += ['', f'## HMDA {STNAME} 2025 by action taken (all lenders)', '',
                f'| Action taken | Loan application records | Record ({DI("hmdaa25")}) |', '|---|---|---|']
        for k in sorted(hm['2025']['recs'], key=int):
            out.append(f"| {k} | {hm['2025']['by_action'][k]:,} | {RI(hm['2025']['recs'][k])} |")
        out += ['', f"- Lenders are listed by LEI in the records (stream hmda_filer); none is ordered by count and no rate is computed. {DI('hmdaf25')} {DI('hmdaf24')}"]
    out += ['',
            '## Not in this source', ''] + PROFILE.r01_not_in_source(C, G) + [
            f"- {_w}: not yet pulled for {STNAME}. [G:{S(G['pull_' + _k])}]" for _k, _w in (('usa', 'USAspending award records'), ('cfpb', 'CFPB mortgage complaints'), ('hmda', 'HMDA counts'))
            if 'pull_' + _k in G]
    return out


def r02():
    out = ['# 02. Findings', '', '_Each finding carries a status (found or candidate) and a kind. Nothing here is a legal conclusion._', '']
    for f in sorted(b.findings, key=lambda x: x['definition_id']):
        tok = f"[F:{S(f['finding_id'])}]"
        out += [f"## {f['definition_id']} (v{f['definition_version']})", '',
                f"- Status: {f['status']}. Kind: {', '.join(f['kinds'])}. Domains: {', '.join(f['domains'])}. Count: {f['count']:,} {f['count_unit']}."
                + (f" Label: {f['label']}." if f.get('label') else '') + f" {tok}",
                f"- {f['statement']} {tok}"]
        for q in f['law_quote_ids']:
            out.append(f"- {law_of_q[q]}: \"{qtext[q]['quote_text']}\" [Q:{S(q)}] [L:{law_of_q[q]}]")
        for q in f.get('guidance_quote_ids', []):
            out.append(f"- HUD Inspector General ({qtext[q]['location']}): \"{qtext[q]['quote_text']}\" [Q:{S(q)}]")
        if len(f['record_ids']) <= 12:
            for r in f['record_ids']:
                rr = b.rec_by_id[r]
                out.append(f"- Record: {rr['stream']}, {rr['entity_id']}. {RI(r)}")
        else:
            out.append(f"- Records: {len(f['record_ids']):,} records in streams " + ', '.join(sorted({b.rec_by_id[r]['stream'] for r in f['record_ids']})) + f". {tok}")
        for ns in f['not_shown']:
            out.append(f"- Not shown: {ns}. {tok}")
        out.append(f"- How the label is given: kind = {f['label_rule']['kind']}; status = {f['label_rule']['status']}. {tok}")
        out.append('')
    return out


def r03():
    out = ['# 03. Gaps and conflicts', '', '## Gaps', '']
    for g in sorted(b.gaps, key=lambda x: x['gap_id']):
        bl = ', '.join(('finding ' + S(x)) if re.fullmatch('[0-9a-f]{64}', x) else x for x in g['blocks'])
        out.append(f"- {g['required_item']}. Why: {g['why_required']}. Blocks: {bl}. Where it usually comes from: {g['where_it_usually_comes_from']}."
                   + (f" Failure flag: {g['failure_flag']}." if g['failure_flag'] else '') + f" [G:{S(g['gap_id'])}]")
    out += ['', '## Failure flags raised in this build', '']
    for fl in sorted(b.flags):
        gid = sorted(g['gap_id'] for g in b.gaps if g['failure_flag'] == fl)[0]
        out.append(f"- {fl} [G:{S(gid)}]")
    _ca, _cb = PROFILE.r03_corrections(C, qtext, GQ, LQ)
    out += ['', '## Corrections to figures that circulated before this bundle', ''] + _ca + [
            f"- Scores of exactly 59 were lowered to 59 by HUD's unit-deduction rule, not raised: \"{qtext[LQ['HUD OIG 2026-OE-0802']]['quote_text']}\" [Q:{S(LQ['HUD OIG 2026-OE-0802'])}] [L:HUD OIG 2026-OE-0802]"] + _cb + [
            '', '## Contradictions', '', '_No contradiction rows. A contradiction needs quotes from two different documents that conflict; none were recorded._']
    return out


def r04():
    out = ['# 04. Findings packet', '', '## 1. Findings with law and record', '']
    for f in sorted(b.findings, key=lambda x: x['definition_id']):
        lq = ' '.join(f"[Q:{S(q)}]" for q in f['law_quote_ids'])
        out.append(f"- ({f['status']}; {', '.join(f['kinds'])}) {f['statement']} {len(f['record_ids']):,} records. [F:{S(f['finding_id'])}]" + (f' {lq}' if lq else ''))
    out += ['', '## 2. Shared detail (exact text, not identity; admin edition only, never a finding by itself)', '']
    if HAS_USA:
        out.append(f"- {len(nm_rec)} exact organization names are shared by a HUD owner and a USAspending recipient (T14). Rule: {NAME_RULE} {DI('mfprops')} {DI('usa')}")
    out += [f"- {len(la_rec)} exact addresses are shared by a {ST} tax-credit project and a {ST} HUD Section 8 property (T16). Rule: {ADDR_RULE} {DI('mfprops')} {DI('lihtc')}"] + PROFILE.r04_shared_summary(C, DI)
    for n in sorted(nm_rec):
        f = b.rec_by_id[nm_rec[n]]['fields']
        out.append(f"- Name \"{n}\": HUD owner participant IDs {', '.join(f['hud_owner_participant_ids'])}; awards {', '.join(f['usaspending_award_ids'])}. Label: {NAMEONLY}. {RI(nm_rec[n])}")
    for k in sorted(la_rec):
        f = b.rec_by_id[la_rec[k]]['fields']
        out.append(f"- Address \"{k[0]}, {k[1]}\": HUD properties {', '.join(f['hud_property_ids'])}; tax-credit projects {', '.join(f['lihtc_hud_ids'])}. Label: {NAMEONLY}. {RI(la_rec[k])}")
    out += PROFILE.r04_shared_rows(C, RI)
    out += ['', '## 3. Law read for this domain', '']
    for x in sorted(b.law, key=lambda x: x['cite']):
        out.append(f"- {x['cite']}: \"{qtext[x['quote_id']]['quote_text']}\" ({x['read_on']}) [Q:{S(x['quote_id'])}] [L:{x['cite']}]")
    out += ['', '## 4. Gaps', '', f"- {len(b.gaps)} gaps and 0 contradictions are listed in report 03. [G:{S(sorted(b.gaps, key=lambda g: g['gap_id'])[0]['gap_id'])}]", '',
            '## 5. Document index', '']
    for d_ in sorted(b.documents, key=lambda x: x['doc_id']):
        out.append(f"- {d_['file_name']} ({d_['doc_type']}; {d_['release']}; {d_['source_url']}), sha256 {d_['doc_id']}. [D:{S(d_['doc_id'])}]")
    return out



# ── report 00: plain-language synopsis at the front (Alexander, 2026-12-20 07:36 UTC: "Every lane, vertical lane should have a human
#    readable easily readable synopsis attached to the front of the packet bundle"). Shape from the elder-care synopsis he pasted with it:
#    scope, sources, method, the core numbers, short sections by theme, what public files cannot show. Every number comes from the same
#    computed values as the totals; no rate, no ranking word, nothing resting on an admin-only item.
NATIONAL_PARTIES = {'hud', 'huduser', 'usa', 'cfpb', 'ffiec'}
DATA_TYPES = ('hud_release_file', 'api_read', 'socrata_export')


def r00():
    TV = {t['id']: t for t in b.totals}
    FI = lambda k: f"[F:{S(F[k])}]"
    GI = lambda k: f"[G:{S(G[k])}]"
    n = lambda v: f'{v:,}'
    fed = [k for k, f, dt, party in DOCS if dt in DATA_TYPES and party in NATIONAL_PARTIES]
    stn = [k for k, f, dt, party in DOCS if dt in DATA_TYPES and party not in NATIONAL_PARTIES]
    lawd = [k for k, f, dt, party in DOCS if dt not in DATA_TYPES and party != 'lane' and 'dictionary' not in dt and not dt.endswith('_zip')]
    reads = sorted(M[f]['retrieved'] for k, f, dt, party in DOCS if dt in DATA_TYPES)
    SY = PROFILE.synopsis(C, TV, DI, FI, GI)
    t01, t02, t03 = TV['T01']['value'], TV['T02']['value'], TV['T03']['value']
    o, a, t09 = TV['T04']['value'], TV['T05']['value'], TV['T09']['value']
    agencies = ['HUD'] + (['USAspending'] if HAS_USA else []) + (['the CFPB'] if HAS_CFPB else []) + (['the FFIEC for home loan data'] if HAS_HMDA else [])
    andj = lambda xs: xs[0] if len(xs) == 1 else ', '.join(xs[:-1]) + ' and ' + xs[-1]
    held = ["HUD's published inspection scores"] + (['the federal awards tied to their contracts'] if HAS_USA else []) + [f"{STNAME}'s federal tax-credit housing projects"] + SY['scope']
    out = [f'# {STNAME} housing: what public records show', '',
           '_A plain-language summary of this bundle. Every line ends with the code of the record, document, finding or gap it rests on; the readable editions print the codes small and grey._', '',
           '## Scope', '',
           f"- The {n(t01)} {STNAME} rental properties that hold a HUD rent assistance contract ({n(t02)} homes), and who owns and manages each one as HUD lists them. "
           f"Beside them: {andj(held)}" + ('; and federal mortgage complaint and home loan counts' if HAS_CFPB and HAS_HMDA else '') + f". {DI('mfprops')} {DI('lihtc')}", '',
           '## Sources', '',
           f"- {len(fed)} public data files from federal agencies ({andj(agencies)})"
           + (f" and {len(stn)} from {STNAME} state and city offices" if stn else '') + (f", read on {reads[0]}" if reads[0] == reads[-1] else f", read from {reads[0]} to {reads[-1]}")
           + f", with {len(lawd)} law and oversight texts. "
           f"Each is listed with its fingerprint in report 04. {DI('manifest')}", '',
           '## Method', '',
           f"- Records are set side by side only on official IDs: HUD's property ID, HUD's owner and management agent IDs, and HUD contract numbers. {DI('mfprops')} {DI('mfcons')}",
           f"- Nothing here is a score or ranking of our own. HUD's inspection number appears only as \"HUD's published score\", as HUD prints it, and never orders a list. {DI('mfinsp')}",
           f"- Two records that share only a name or an address are not treated as the same owner or property: they stay out of the public totals and are shown, labeled, in the admin edition. "
           + (GI('uei') if 'uei' in G else f"{DI('mfprops')} {DI('lihtc')}"),   # the UEI gap exists only with a USAspending pull (code review on PR 161)
           f"- A source that could not be reached is listed as missing, never counted as zero. Tenants, applicants and people who complained are never named. {GI('parcels')}", '',
           '## At a glance: the core numbers', '',
           f"- {n(t01)} properties with {n(t02)} homes hold a HUD rent assistance contract in {STNAME}, under {n(t03)} contracts. {DI('mfprops')} {DI('mfcons')}",
           f"- HUD names {n(o[0])} owners for them by its own owner ID. {n(o[1])} of those owners hold two or more of the properties, {n(o[2])} properties in all. {FI('f2')}",
           f"- HUD names {n(a[0])} management agents. {n(a[1])} of them run two or more of the properties, {n(a[2])} properties in all. {FI('f3')}",
           f"- {n(t09[0])} {STNAME} multifamily properties carry HUD's published score under 60, {n(t09[1])} of them with a rent assistance contract; {n(t09[2])} carry exactly 59. {DI('mfinsp')}",
           (f"- {n(len(L30))} {'property' if len(L30) == 1 else 'properties'} with a rent assistance contract {'has' if len(L30) == 1 else 'have'} HUD's published score at 30 or less, "
            f"the line where HUD's rule sends a property to its enforcement center. {FI('f1')}") if L30 else
           f"- No property with a rent assistance contract has HUD's published score at 30 or less, the line where HUD's rule sends a property to its enforcement center. {DI('mfinsp')}",
           f"- {n(TV['T15']['value'])} federal tax-credit projects with {n(TV['T15']['split']['units'])} homes, {n(TV['T15']['split']['low_income_units'])} of them set aside as low-income. {DI('lihtc')}"]
    out += SY['glance']
    if HAS_CFPB and HAS_HMDA:
        out.append(f"- {n(TV['T22']['value'])} CFPB mortgage complaints about {STNAME}, and {n(TV['T23']['value'])} home loan applications reported for 2025 by "
                   f"{n(TV['T23']['split']['lenders'])} lenders, {n(TV['T23']['split']['denied'])} of them denied. {DI('cfpb')} {DI('hmdaa25')}")
    out += ['', '## 1. HUD-assisted buildings and their inspections', '']
    if len(L30) == 1:
        out.append(f"- One property's published score is {cell(float(i30['INSPECTION_SCORE']))}: {pname30} ({P30}) in {pcity[P30]}, {c30[0]['assisted_units_count']} assisted homes, "
                   f"inspected {i30['INSPECTION_DATE']}. HUD's rule sends a property at 30 or less automatically to its enforcement center for review. Its contract "
                   f"{c30[0]['contract_number']} is listed {c30[0]['tracs_status_name']}, with its current term running {c30[0]['tracs_effective_date']} to {c30[0]['tracs_current_expiration_date']}"
                   + (f", and USAspending lists ${tx_after['federal_action_obligation']:,.0f} obligated on {tx_after['action_date']}, after the inspection" if tx_after else '')
                   + f". HUD's rule keeps routine business going during that review, so this is a fact on the record, not proof that a rule was broken. {FI('f1')}")
    elif L30:
        out.append(f"- {n(len(L30))} properties with a rent assistance contract carry HUD's published score at 30 or less; each one's contract and the federal money obligated after "
                   f"its inspection are set side by side in report 01. HUD's rule keeps routine business going during its review: a fact on the record, not proof that a rule was broken. {FI('f1')}")
    # 0.4.1: a finding resting on a single record is admin-only (Alexander's rule), and the synopsis is public, so its line is left out here
    _single = lambda k: len(next(f_ for f_ in b.findings if f_['finding_id'] == F[k])['record_ids']) == 1
    out += ([] if _single('f5') else
            [f"- {n(len(at59))} multifamily {'property' if len(at59) == 1 else 'properties'} and {n(len(ph59))} public housing {'development' if len(ph59) == 1 else 'developments'} "
             f"carry HUD's published score of exactly 59. HUD's Inspector General found that most scores of exactly 59 nationally were lowered to 59 by a rule on unit deductions. "
             f"Which {STNAME} scores were lowered can't be told: unit deductions are not published. {FI('f5')}"]) + [
            f"- HUD's published files hold one inspection per property, the latest: {n(TV['T07']['value'])} {STNAME} multifamily inspections and {n(TV['T10']['value'])} public housing "
            f"inspections. What the inspectors found behind each score is not published. {DI('mfinsp')} {DI('phinsp')} {GI('defic')}"]
    # 0.5.0: the table follows the same rule as the lines above. When the score-59 finding rests on a single record it is admin-only, so its
    # property or development is not listed here either (the v1 slices listed it: found by the national v2 grading, 2026-12-20); a table with
    # no rows is not printed
    _f5_admin = _single('f5')
    rows = {}
    for pid in sorted(set(L30) | (set() if _f5_admin else set(at59)), key=str):
        r, rid = mf_insp[pid][0]
        if pid in owner_rec:
            fo, fa = b.rec_by_id[owner_rec[pid]]['fields'], b.rec_by_id[agent_rec[pid]]['fields']
            on = fo['owner_organization_name'] or fo['owner_individual_full_name']
            an = fa['mgmt_agent_org_name'] or fa['mgmt_agent_full_name']
            own = f"{on} ({fo['owner_participant_id']}; {n(len(own_props[fo['owner_participant_id']]))})"
            agt = f"{an} ({fa['mgmt_agent_participant_id']}; {n(len(agt_props[fa['mgmt_agent_participant_id']]))})"
            cites = f"{RI(rid)} {RI(owner_rec[pid])} {RI(agent_rec[pid])}"
        else:
            own, agt, cites = 'not on the rent assistance property file, so HUD lists no owner here', 'not listed', RI(rid)
        rows[str(pid)] = f"| {pid} | {r['PROPERTY_NAME']} | {r['CITY']} | {r['INSPECTION_SCORE']} | {r['INSPECTION_DATE']} | {own} | {agt} | {cites} |"
    for d_ in ([] if _f5_admin else ph59):
        r, rid = [x for x in ph_insp[d_] if pts(x[0]) == 59][0]
        rows[str(d_)] = (f"| {d_} | {r['DEVELOPMENT_NAME']} | {r.get('CITY', '')} | {r['INSPECTION_SCORE']} | {r['INSPECTION_DATE']} | public housing agency {r['PHA_NAME']} ({r['PHA_CODE']}) | "
                         f"not listed for public housing | {RI(rid)} |")
    if rows:
        out += ['', "### Properties named in these inspection findings, in ID order", '',
                f"| Property or development ID | Name as listed | City | HUD's published score | Inspection date | Owner by HUD owner ID ({ST} properties it holds) | "
                f"Management agent by HUD agent ID ({ST} properties it runs) | Records ({DI('mfinsp')} {DI('mfprops')}) |", '|---|---|---|---|---|---|---|---|']
        out += [rows[k] for k in sorted(rows)]
    ct = TV['T04']['property_counts_by_owner_type']
    out += ['', '## 2. Who owns and manages them', '',
            f"- By HUD's owner type, the {n(t01)} properties are held by: " + '; '.join(f"{('type left blank' if k == '(blank)' else k.lower() + ' owners')} {n(v)}" for k, v in sorted(ct.items(), key=lambda x: (x[0] == '(blank)', x[0])))
            + f". {DI('mfprops')}",
            (f"- No owner name appears under more than one HUD owner ID: a counted zero from the file. {DI('mfprops')}" if TV['T06']['value'] == 0 else
             f"- {n(TV['T06']['value'])} owner names appear under more than one HUD owner ID; the IDs are kept apart, never merged by name. {DI('mfprops')}"),
            f"- What HUD does not list: who stands behind each owner company, and what the same owners hold outside HUD programs. County land records would show that; "
            f"they were not reached. {GI('parcels')}"]
    if HAS_USA:
        t11 = TV['T11']
        out += ['', '## 3. Federal money', '',
                f"- USAspending lists award records for {n(t11['value'])} of the {n(t11['of'])} contracts, found by contract number, active from 2024-10-01 to 2025-09-30: "
                f"{n(t11['split']['award_records'])} award records obligating ${t11['split']['award_amount_sum']:,.0f}. An obligation is money committed, not money handed over. {DI('usa')}",
                f"- {n(len(off))} of those award records list another state as the place of performance. The awards are tied to {STNAME} properties by contract number, "
                f"so that field can't be used to place federal housing money. {FI('f4')}"][:None if not _single('f4') else -1]
    k = 4 if HAS_USA else 3
    if SY['section']:
        out += ['', f"## {k}. {SY['section'][0]}", ''] + SY['section'][1]
        k += 1
    if 'f8' in F:
        mv = [f for f in b.findings if f['finding_id'] == F['f8']][0]['values']
        out += ['', f'## {k}. Mortgages and home loans', '',
                f"- Counts only: {n(mv['cfpb_complaints'])} CFPB mortgage complaints about {STNAME}" + (f" and {MX['phrase']}" if MX else '')
                + f"; HMDA lists {n(mv['hmda_2025_records'])} home loan applications for 2025, {n(mv['hmda_2025_denied'])} of them denied. No rate is computed and no lender is listed by count. {FI('f8')}"]
    out += ['', '## What public files cannot show', '']
    for gk in [g_ for g_ in ('defic', 'dec', 'unitded') if g_ in G] + SY['gaps'] + [x for x in ('pull_usa', 'pull_cfpb', 'pull_hmda') if x in G]:
        if gk in G:
            g = [x for x in b.gaps if x['gap_id'] == G[gk]][0]
            out.append(f"- {g['required_item']}. {GI(gk)}")
    out += SY.get('missing', []) + [f"- All {len(b.gaps)} gaps are listed in report 03, each with what it blocks and where the record usually comes from. [G:{S(sorted(G.values())[0])}]"]
    return out


reports = {'report/00-synopsis.md': r00(), 'report/01-record.md': r01(), 'report/02-findings.md': r02(), 'report/03-gaps-and-conflicts.md': r03(), 'report/04-findings-packet.md': r04()}
# 0.4.1: one printed line per list element; a line break inside a published value (some HUD owner and agent names) becomes a space
reports = {k: [re.sub(r'[ \t]*[\r\n]+[ \t]*', ' ', l) for l in v] for k, v in reports.items()}
for _k, _v in reports.items():   # 0.4.1: every table row has as many cells as its header, or the build stops
    _head = None
    for _l in _v:
        if _l.startswith('|'):
            _n = len(re.findall(r'(?<!\\)\|', _l))
            if _head is None:
                _head = _n
            elif _n != _head:
                raise BuildError(f'{_k}: a table row has {_n - 1} cells where its header has {_head - 1}: {_l[:80]}')
        else:
            _head = None

# ── explorer pieces (shared module) ──────────────────────────────────────
OWNER_REC_IDS = set(owner_rec.values())
AGENT_REC_IDS = set(agent_rec.values())


def owner_links(r):
    if r['record_id'] in OWNER_REC_IDS:
        f = r['fields']
        return [('hud_owner_participant_id', f['owner_participant_id'], PE(f['property_id']), f['owner_organization_name'] or f['owner_individual_full_name'])]
    return []


def name_only(r):
    if r['stream'] == 'owner_recipient_name_match':
        f = r['fields']
        return [('exact_name_text', f['name_text'], PE(p), f['name_text']) for p in f['hud_property_ids']]
    return []


def agent_links(r):
    if r['record_id'] in AGENT_REC_IDS:
        f = r['fields']
        return [('hud_mgmt_agent_participant_id', f['mgmt_agent_participant_id'], PE(f['property_id']), f['mgmt_agent_org_name'] or f['mgmt_agent_full_name'], 'official_id', None)]
    return []


def address_links(r):
    if r['stream'] in ('lihtc_hud_address_match',) + PROFILE.ADDRESS_STREAMS:
        f = r['fields']
        return [('exact_address_text', f['address_text'] + ', ' + f['city_text'], PE(p), f['address_text'] + ', ' + f['city_text'], NAMEONLY, 'name_only') for p in f['hud_property_ids']]
    return []


roster = sorted(PE(p) for p in st_pids)
pops = {'management_agent': {'population_total': len(roster), 'population_unit': 'properties (HUD property_id) on the Section 8 property file (T01)'},
        'shared_address': {'population_total': len(roster), 'population_unit': 'properties (HUD property_id) on the Section 8 property file (T01)'}}
slim_ents = [e for e in b.entities.values() if not e['entity_id'].startswith(('cfpb_complaint:',) + PROFILE.SLIM_EXCLUDE)]
parts = slice_parts(b.name, len(roster), 'properties (HUD property_id) on the Section 8 property file (T01)', b.records, b.findings, b.quotes, slim_ents, [],
                    name_only=name_only, owner_links=owner_links, populations=pops, domain='housing', jurisdiction=ST,
                    extra_spines=[{'spine_id': 'management_agent', 'links': agent_links}, {'spine_id': 'shared_address', 'links': address_links}],
                    extra_index={'facility_entity_ids': roster, 'totals': [{'id': t['id'], 'value': t['value']} for t in b.totals],
                                 'entities_note': 'Complaint, registration and code-record entities (one per row) are left out of this list to keep it small; their records are in data/records.json.'})
# A finding labeled shared_detail_not_identity rests on address text alone: admin, reason name_only (Alexander's rule of 2026-12-19 09:21 UTC)
for f in b.findings:
    if f.get('label') == NAMEONLY:
        f.update({'visibility': 'admin', 'visibility_reason': 'name_only'})
for x in parts['data/slim_index.json']['findings']:
    src = [f for f in b.findings if f['finding_id'] == x['finding_id']][0]
    x.update({'visibility': src['visibility'], 'visibility_reason': src['visibility_reason']})
_c = lambda rows: {'public': sum(1 for r in rows if r['visibility'] == 'public'), 'admin': sum(1 for r in rows if r['visibility'] == 'admin')}
parts['data/slim_index.json']['visibility']['findings'] = _c(b.findings)
# shared-detail records are admin wherever they are listed (their spine rows are admin through name_only)
for r in b.records:
    if r.get('label') == NAMEONLY:
        r['visibility'], r['visibility_reason'] = 'admin', 'name_only'

# ── the vectors side by side (0.5.0): sealed data/cross_vector.json ───────
PROP_STREAMS = {'hud_mf_inspection', 'hud_mf_contract', 'usaspending_transaction', 'hud_owner_participant', 'hud_mgmt_agent_participant', 'usaspending_award',
                'lihtc_hud_address_match'} | set(PROFILE.ADDRESS_STREAMS)
fdef = {f['finding_id']: f for f in b.findings}


def fprops(fid):
    """The HUD property IDs a finding's records point to; public housing developments have no property_id and stay out."""
    out = set()
    for rid in fdef[fid]['record_ids']:
        r = b.rec_by_id[rid]
        if r['stream'] not in PROP_STREAMS:
            continue
        fl = r['fields']
        if 'hud_property_ids' in fl:
            out |= set(fl['hud_property_ids'])
        else:
            out.add(fl.get('property_id') or fl['PROPERTY_ID'])
    return out


# a finding sits in the grid when at least one of its records points to a property or a public housing development
GRID = [fid for fid in F.values() if any(b.rec_by_id[r]['stream'] in PROP_STREAMS | {'hud_ph_inspection'} for r in fdef[fid]['record_ids'])]
OUTSIDE = [fid for fid in F.values() if fid not in GRID and fdef[fid]['record_ids']]
FSET = {fid: fprops(fid) for fid in GRID}
NOPROP = {'export.housing.mh_landlord_complaints_without_community_registry': 'the manufactured-home complaints',
          'export.housing.mortgage_complaints_and_lending_counts': 'the mortgage counts'}
if any(fdef[f]['definition_id'] not in NOPROP for f in OUTSIDE):
    raise BuildError('a finding with no property in its records has no phrase for the not-shown list: ' + str([fdef[f]['definition_id'] for f in OUTSIDE]))
_np = [NOPROP[fdef[f]['definition_id']] for f in OUTSIDE]
CV_NOT_SHOWN = ['cause: two records side by side do not show that one led to the other',
                'overlap: findings share properties, so the boxes of the grid are not independent of each other',
                'shared detail: an address or name match is not proof that two records are the same property or the same owner',
                'outside HUD: properties outside HUD programs, and parcels, are not in this view']
if _np:
    # both phrases are plural nouns ("the mortgage counts"), so the verb is plural whether one or two are named (corrected before
    # the national v2 run; Washington names both, so its text is unchanged)
    CV_NOT_SHOWN.append('no property: ' + ' and '.join(_np) + ' carry no HUD property ID, so they sit outside the grid')
_vid = lambda s_: hashlib.sha256(s_.encode('utf-8')).hexdigest()
cross = [{'view_id': _vid('view|not_shown'), 'view': 'not_shown', 'not_shown': CV_NOT_SHOWN,
          'vectors': ['contracts', 'inspection', 'ownership', 'management', 'money'] + ['shared detail (address, not identity)'],
          'findings_touching_no_property': [fdef[f]['definition_id'] for f in OUTSIDE], 'layer': 'L4'}]


def cv_cell(vector, field, value, rids, blank, admin=False):
    rids = sorted(set(rids))
    return {'vector': vector, 'field': field, 'value': value if rids else None, 'record_ids': rids, 'blank_reason': '' if rids else blank,
            'visibility': 'admin' if admin else 'public'}


_awblank = (f"no award record whose Award ID begins with one of its contract numbers in the FY2025 search window" if HAS_USA else
            f'not pulled for {ST}: the USAspending award lookup has not been run for this state')
for pid in sorted(st_pids, key=int):
    cons = sorted(p_con.get(pid, []))
    crs = [con_rec[c] for c in cons]
    ins = mf_insp.get(pid, [])
    aws = sorted(p_aw.get(pid, []))
    fo = b.rec_by_id[owner_rec[pid]]['fields'] if pid in owner_rec else None
    fa = b.rec_by_id[agent_rec[pid]]['fields'] if pid in agent_rec else None
    cells = [
        cv_cell('contracts', "Section 8 contracts on HUD's contract file (contract numbers)", cons, crs, 'no contract row for this property on the contract file'),
        cv_cell('contracts', 'assisted units, summed over its contracts', sum(int(b.rec_by_id[r]['fields']['assisted_units_count'] or 0) for r in crs), crs,
                'no contract row for this property on the contract file'),
        cv_cell('inspection', "HUD's published score, with its protocol and inspection date (HUD's figure, never used to order)",
                '; '.join(f"{cell(pts(r))} ({r['INSPECTION_PROTOCOL']}, {r['INSPECTION_DATE']})" for r, _ in ins), [rid for _, rid in ins],
                "no row for this property on HUD's multifamily inspection file dated 04/08/2026"),
        cv_cell('ownership', 'owner participant ID and name, as HUD lists them',
                (fo['owner_participant_id'] + ' ' + (fo['owner_organization_name'] or fo['owner_individual_full_name'])) if fo else None,
                [owner_rec[pid]] if fo else [], 'no owner participant ID on the property row'),
        cv_cell('management', 'management agent participant ID and name, as HUD lists them',
                (fa['mgmt_agent_participant_id'] + ' ' + (fa['mgmt_agent_org_name'] or fa['mgmt_agent_full_name'])) if fa else None,
                [agent_rec[pid]] if fa else [], 'no management agent participant ID on the property row'),
        cv_cell('money', 'USAspending award records found by its contract numbers, FY2025 search window (Award IDs)', aws, [aw_by_id[a] for a in aws], _awblank),
        cv_cell('money', 'award amounts as USAspending lists them (the obligation on each award ID, not money paid out), summed over those award records, dollars',
                round(sum(float(b.rec_by_id[aw_by_id[a]]['fields']['Award Amount'] or 0) for a in aws), 2), [aw_by_id[a] for a in aws], _awblank),
        cv_cell('shared detail (address, not identity)', 'tax-credit projects at the same address text (LIHTC hud_id)',
                sorted({h for r in p_li.get(pid, []) for h in b.rec_by_id[r]['fields']['lihtc_hud_ids']}), p_li.get(pid, []),
                'no tax-credit project at the same address text', admin=True)]
    for s_ in p_sd:
        _city = pcity[pid].strip().upper()
        cells.append(cv_cell('shared detail (address, not identity)', 'Seattle LandLord/Tenant code records at the same address text (count of recordnum)',
                             len({n for r in p_sd[s_].get(pid, []) for n in b.rec_by_id[r]['fields']['seattle_code_recordnums']}), p_sd[s_].get(pid, []),
                             'no Seattle LandLord/Tenant code record at the same address text' if _city == 'SEATTLE' else
                             "not a Seattle address: Seattle's code file covers the city only", admin=True))
    inf = [f for f in GRID if pid in FSET[f]]
    cross.append({'view_id': _vid('property|' + pid), 'view': 'property', 'entity_id': PE(pid), 'property_id': pid, 'name_as_listed': pname[pid],
                  'city': pcity[pid], 'cells': cells, 'in_findings': [fdef[f]['definition_id'] for f in inf], 'finding_ids': inf, 'layer': 'L2'})
_SET_RULE = ("the HUD property IDs the finding's records point to (property_id on each record, or each property at a matched address); public housing "
             "developments have no property_id and stay out")
for f in GRID:
    cross.append({'view_id': _vid('property_set|' + f), 'view': 'finding_property_set', 'finding_id': f, 'finding': fdef[f]['definition_id'],
                  'properties': len(FSET[f]), 'property_ids': sorted(FSET[f], key=int), 'rule': _SET_RULE,
                  'visibility': fdef[f].get('visibility', 'public'), 'layer': 'L2'})
for i, a in enumerate(GRID):
    for b2 in GRID[i + 1:]:
        both = sorted(FSET[a] & FSET[b2], key=int)
        adm = 'admin' in (fdef[a].get('visibility'), fdef[b2].get('visibility'))
        cross.append({'view_id': _vid('overlap|' + a + '|' + b2), 'view': 'finding_overlap', 'finding_ids': [a, b2],
                      'findings': sorted([fdef[a]['definition_id'], fdef[b2]['definition_id']]), 'properties_in_both': len(both), 'property_ids': both,
                      'rule': "distinct HUD property_id in both findings' property sets", 'visibility': 'admin' if adm else 'public', 'layer': 'L2'})
parts['data/cross_vector.json'] = cross

_prof = {'file': os.path.basename(PROFILE.__file__), 'sha256': hashlib.sha256(open(PROFILE.__file__, 'rb').read()).hexdigest()} if PROFILE is not GenericProfile else \
        {'file': None, 'note': f'no profile for {ST}: national files only; state and city pieces are gaps'}
res = b.write(OUT, reports, {'state_profile': _prof, **({'supersedes': PROFILE.SUPERSEDES} if getattr(PROFILE, 'SUPERSEDES', None) else {}),
                             'record_streams': dict(sorted(collections.Counter(r['stream'] for r in b.records).items())),
                             'fuzzy_award_rows_dropped': aw_fuzzy,
                             'exact_name_rule': NAME_RULE, 'exact_address_rule': ADDR_RULE,
                             'slice_note': 'Explorer files from export-format/tools/slice_parts.py (shared with every slice): data/slim_index.json (domain housing, '
                                           f'jurisdiction {ST}, facility_entity_ids = the {len(st_pids)} HUD properties), data/spine.json (ownership by HUD owner participant ID; management_agent by HUD agent '
                                           'participant ID; shared_address and exact-name rows admin, labeled shared_detail_not_identity), data/records_spine.json.'},
              extra_files={k: v for k, v in parts.items()})
meta_p = os.path.join(OUT, 'export_meta.json')
meta = json.load(open(meta_p))
meta['built_by'] = 'Claude (housing lane)'
open(meta_p, 'w').write(json.dumps(meta, sort_keys=True, ensure_ascii=False, indent=1) + '\n')
print(json.dumps(res, indent=1))
