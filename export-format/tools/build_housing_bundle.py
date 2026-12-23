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

0.6.0 (2026-12-21, after Alexander's go-ahead of 2026-12-20 23:33 UTC on federal exclusions and federal court cases; written after
WA_HOUSING_BUNDLE_KEY_v0.5.json was committed, atlas 0ef54a0): reads SAM.gov's public exclusion extract and the nature-of-suit 443
lines of the Federal Judicial Center's civil Integrated Database (cut unchanged from cv88on_0.zip by filter_idb_nos_v2.py). Adds the
firms HUD has excluded whose record gives the state as its address (individuals are counted, never named: HUD's rules let subsidized
tenants be excluded, 2 CFR 2424.995(h) and 2424.1017); the check of every award recipient UEI against the whole exclusion list; the
443 case records in the state's federal district courts, with their outcomes in the codebook's words (the district and disposition
tables are read from the codebook PDF itself); and name-only matches of HUD owner and agent organization names against court
defendants and excluded firms (admin, shared detail, not identity). Court party names are kept only when the organization rule
accepts them, and only in admin records; docket numbers only where the first plaintiff is an organization or the United States.
The court file's amount, county, pro se and in forma pauperis fields are never read into the bundle. Totals T25 to T30, findings f9
to f13, five law rows, five gaps, a synopsis section and three cells per property in the vectors view. Earlier totals and findings
are built as 0.5.0 built them.

0.6.1 (2026-12-21, from the code review of atlas PR 181): a check that was not run is no longer written as 0. With only one of the
two new inputs in the manifest, 0.6.0 still wrote all three kinds into T30 (and the excluded-firm name hits into T29) with the value
0, which reads as "checked, none found". Now T30 lists a kind only when its input was read, T29 carries excluded_name_hits only when
the exclusion extract was read, and each total's wording says which input was not read. In that one-input case the input that was not
read is also a named gap (type input_not_read), the synopsis and report 01 say so in a cited line, their headings name only what was
read, and the synopsis's method line describes only the check that ran. With both inputs present every data file
and report is byte for byte what 0.6.0 wrote; only this builder's own version and fingerprint in manifest.json differ. No sealed
bundle was built from one input alone, so no sealed bundle carried the defect. 0.6.0 is kept beside this file as
build_housing_bundle_969e038e.py, the builder the fourth Washington version and the third state versions name.

0.7.0 (2026-12-21, for county land records; written after WA_HOUSING_BUNDLE_KEY_v0.6.json was committed, atlas e7eba5c): the spine of
the lane is land and owners (Alexander, 2026-12-20 00:15 UTC), and the first county's assessor files are read (King County, Washington).
County files are a state's own pieces, so they are read by the state's profile and a county module it calls
(housing_county_wa_king.py); this builder only gains the places a profile can add to. A profile may now: switch its edition on what
the inputs manifest holds (configure); add totals after T30 and findings after f13 (totals_after, findings_after); add a section to
report 01 and sections, method lines and core numbers to the synopsis; name more address-match streams for the property grid and a
cell per property (ADDRESS_STREAMS_MORE, cv_cells_more); give the not-shown phrase of a finding that touches no HUD property
(NOPROP_MORE); restate three lines that said county land records were not reached (WORDING); and add rules to the manifest. Every
one of these has an empty default. A build whose inputs hold no county files (any state without a profile, and Washington from the
fourth version's inputs) writes every data file and report byte for byte as 0.6.1 wrote them; only this builder's own version and
fingerprint in manifest.json differ (proof: prove_builder_070.py). 0.6.1 is kept beside this file as build_housing_bundle_89b491c4.py.

0.8.0 (2026-12-21, after Alexander's word of 2026-12-21 09:13 UTC: "We're not hiding the people's names who are already called out in
the government documentation"; written after WA_HOUSING_BUNDLE_KEY_v0.7.json was committed, atlas 5ae3d1e): the names layer
(housing_names.py). Builders up to 0.7.0 held back system-side names by their own choices, against what he had decided. With the
rule document rules/housing-names-rule-2026-12-21.md among the inputs, the bundle carries, as each record writes them: the
individual HUD lists as or beside an owner or a management agent (by participant ID), individuals HUD excluded (by SAM Number, after
a marker screen that holds back any row whose own text marks a tenant or a person receiving assistance), the cross-reference and
comment text of HUD-excluded firms, and the first-listed defendant the organization rule does not read as an organization, in a
case the United States brought under the Fair Housing Act (admin edition). A profile adds its own names records, totals, findings, gaps and report lines through hooks
(names_records, names_totals, names_findings, names_gaps, names_r01, names_synopsis, names_manifest), each with a federal default.
Tenants, residents, complainants, applicants and reporters are never named. Lines of 0.7.0 that said a name is held back are
restated where the layer carries it (NW below); f9's statement is restated, so its finding ID changes. A build whose inputs hold no
rule document writes every data file and report byte for byte as 0.7.0 wrote them; only this builder's own version and fingerprint
in manifest.json differ (proof: prove_builder_080.py). 0.7.0 is kept beside this file as build_housing_bundle_46f8f9dd.py.
0.8.1 (2026-12-21, before any sixth Washington version or fourth-version slice was placed): two not-shown lines of the court findings said
"an individual is named" of a first-listed court defendant. The court organization rule reads a name's words only, so a defendant it does not
read as an organization is not shown to be a person (the key's trap X56 / NX41). Both lines now say "a first-listed defendant the organization
rule does not read as an organization". They are written only with the names layer on; without the rule document the 0.7.0 lines stand, as
before. No record, total, finding count or gap changes. 0.8.0 is kept beside this file as build_housing_bundle_32f40d2c.py.
0.9.0 (2026-12-22, keys v0.9): HUD's property file writes participant ID 0, with no name, company type, address or phone, where it lists no
owner or no management agent. Every version before this one made an owner or agent record of it and counted it. Now a 0 makes no record, entity,
count, finding row, overlap or explorer row; the property's own record keeps the 0 as HUD wrote it, the property view says HUD lists none, and
T04 and T05 carry properties_none_listed. A 0 beside a name, type, address or phone stops the build. Two additions the Prism lane asked for:
the compact explorer files (data/explorer_index.json.gz, data/records_spine.json.gz, the same cut the elder-care slices ship), and
visibility_reason address_only on links made by address text (explorer link key, item V09). 0.8.1 is kept as build_housing_bundle_e8085a3b.py.
0.10.0 (2026-12-23, after Alexander's "Go." of 03:47 UTC; key US_HOUSING_CITY_CODE_KEY_v0.6.json committed first, v0.7 corrects one reason count): city code records at HUD addresses,
in housing_city_code.py, for a state whose inputs hold city_ties_<st>.json. This builder gains only the places that module adds to: a spine of its own,
the wording of when files were read, more streams for the property grid, more vectors, and a finding on public housing alone kept out of the property
grid. Every one has an empty default: a build without city inputs writes every data file and report byte for byte as 0.9.0 wrote them, and only this
builder's version and fingerprint in manifest.json differ. 0.9.0 is kept beside this file under the first eight letters of its sha256.
0.11.0 (2026-12-23, after Alexander's "Build all seven" of 05:59 UTC; keys US_HOUSING_CITY_CODE_KEY_v0.8.json and national v0.11 committed first): seven more cities, all in
housing_city_code.py. This file changes only its version and the edition name "sixth" (Ohio, Pennsylvania). 0.10.0 and its module are kept beside this file under the first eight letters of their sha256.
0.12.0 (2026-12-23, after Alexander's "Build it for every state" of 07:00 UTC; keys US_HOUSING_INSPECTION_HISTORY_KEY_v0.2.json, national v0.12 and Washington v0.10 committed first):
HUD's file of December 1, 2026, up to three inspections per multifamily property, in housing_inspection_history.py, on in every state and in Washington when the inputs hold both of its
editions. The April 8, 2026 file, its totals and its findings are unchanged; the lines that said two successive scores can't be compared now say where they can. 0.11.0 is kept beside this file.
"""
import collections, csv, datetime, gzip, hashlib, html, importlib, io, json, os, re, subprocess, sys, types, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bundle_core import Bundle, BuildError, S, canon, fmtv, markup_text, norm
from slice_parts import slice_parts
import housing_names as NAMES
import housing_inspection_history as HIST3
import housing_city_code as CITY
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
NAMES_ON = C.NAMES_ON = NAMES.on(M)                         # 0.8.0: the names layer is on when the inputs hold its rule document
NW = lambda before, after: after if NAMES_ON else before   # 0.8.0: a line the names layer restates; without the layer the 0.7.0 line stands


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
    _ord = {1: 'second', 2: 'third', 3: 'fourth', 4: 'fifth', 5: 'sixth', 6: 'seventh'}.get(int(_vn.group(1))) if _vn else None
    if not _ord:
        raise SystemExit('--supersedes: the folder must end in -v1 to -v6')
    GenericProfile.TITLE = GenericProfile.TITLE.replace(' (state and city', f', {_ord} version (state and city', 1)
    assert f'{_ord} version' in GenericProfile.TITLE
    GenericProfile.EDITION += f', {_ord} version'
plural = lambda n, one, many: one if n == 1 else many
# 0.7.0: a profile may switch its edition on what the inputs hold (Washington: King County's land records, from the fifth version)
if hasattr(PROFILE, 'configure'):
    PROFILE.configure(M)
if PROFILE is GenericProfile and CITY.on(M, st):   # 0.10.0: city code records at HUD addresses
    CITY.attach(GenericProfile, ST, STNAME, M)
_hook = lambda name, default: getattr(PROFILE, name, default)   # 0.7.0: the optional pieces of a profile, each with an empty default
H3 = HIST3.Layer(ST, STNAME) if HIST3.on(M) else None   # 0.12.0: HUD's last three inspections per property
WORDING = _hook('WORDING', {})                                  # 0.7.0: lines a profile restates once county land records are held
if H3:
    WORDING = HIST3.wording(WORDING)
ADDRESS_STREAMS_MORE = tuple(_hook('ADDRESS_STREAMS_MORE', ()))  # 0.7.0: address-match streams keyed by street text + ZIP

# Optional national pieces: each needs a per-state pull; one not pulled yet becomes a gap, never a 0
HAS_USA = f'usa_{st}_contract_awards.jsonl' in M
HAS_CFPB = f'cfpb_{st}_mortgage.csv' in M
HAS_HMDA = all(f'hmda_{k}_{st}_{y}.json' in M for k in ('filers', 'agg') for y in ('2025', '2024'))
HIST = sorted(f for f in M if re.fullmatch(r'usa_([A-Z0-9]+)_all_years\.json', f))
# 0.6.0: federal exclusions (SAM.gov public extract) and federal court cases (FJC Integrated Database, nature of suit 443)
SAMF = sorted(f for f in M if re.fullmatch(r'SAM_Exclusions_Public_Extract_V2_\d+\.ZIP', f))
if len(SAMF) > 1:
    raise SystemExit('more than one SAM exclusion extract in the inputs manifest')
HAS_SAM = bool(SAMF)
HAS_FJC = 'fjc_idb_civil_nos443.tsv' in M
if HAS_FJC and 'civil_codebook_1988_forward_10252023.pdf' not in M:
    raise SystemExit('the court file needs its codebook in the inputs')
if HAS_SAM and not HAS_USA:
    raise SystemExit('the exclusion check reads the award records: pull USAspending for the state first')

b = Bundle(PROFILE.TITLE, os.path.abspath(__file__), 'export.bundle_builder.housing', '0.12.0',
           {'state': ST, 'domain': 'housing',
            'decided': "Alexander, 2026-12-20 00:15 UTC: housing is one extraction system on Luminari's export and investigative side; "
                       "the spine is land and owners; HUD Section 8, public housing and tax credits are Overlay 1",
            'held': ['HUD multifamily properties with Section 8 or PRAC contracts, their contracts, owners and management agents',
                     "HUD multifamily and public housing inspections (HUD's published score, one inspection per property or development)",
                     'HUD LIHTC tax-credit projects'] + (HIST3.HELD if H3 else []) + (['USAspending award records joined by HUD contract number'] if HAS_USA else [])
                    + PROFILE.HELD + ([f'CFPB mortgage complaints about {STNAME}'] if HAS_CFPB else [])
                    + ([f'HMDA {STNAME} lender lists and action counts (2024, 2025)'] if HAS_HMDA else [])
                    + ([f"SAM.gov's current exclusion list: HUD exclusions with a {STNAME} address {NW('(firms named, individuals counted)', '(firms and individuals named by SAM Number)')} and every award recipient UEI checked"] if HAS_SAM else [])
                    + ([f"Federal civil case records with nature of suit 443 in {STNAME}'s federal district courts (FJC Integrated Database)"] if HAS_FJC else []),
            'answer_key': PROFILE.ANSWER_KEY})

# ── documents ────────────────────────────────────────────────────────────
PARTY = {'huduser': 'U.S. Department of Housing and Urban Development (HUD User)', 'hud': 'U.S. Department of Housing and Urban Development',
         'usa': 'U.S. Department of the Treasury, USAspending.gov API', 'cfpb': 'Consumer Financial Protection Bureau',
         'ffiec': 'FFIEC / CFPB HMDA Data Browser API', 'ecfr': 'Office of the Federal Register (eCFR versioner API)',
         'oig': 'HUD Office of Inspector General', 'gsa': 'U.S. General Services Administration (SAM.gov)', 'fjc': 'Federal Judicial Center',
         'govinfo': 'U.S. Government Publishing Office (govinfo.gov)', 'lane': 'Housing lane (this project)', **PROFILE.PARTY}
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
if HAS_SAM:
    DOCS += [('sam', SAMF[0], 'federal_release_file', 'gsa'), ('cfr180', 'law/ecfr_2cfr180_2026-12-01.xml', 'ecfr_part_xml', 'ecfr'),
             ('cfr2424', 'law/ecfr_2cfr2424_2026-12-01.xml', 'ecfr_part_xml', 'ecfr')]
if HAS_FJC:
    DOCS += [('fjc', 'fjc_idb_civil_nos443.tsv', 'federal_release_file', 'fjc'), ('fjccut', 'filter_idb_nos_v2.py', 'lane_pull_script', 'lane'),
             ('fjccode', 'civil_codebook_1988_forward_10252023.pdf', 'fjc_data_dictionary', 'fjc'),
             ('usc3613', 'law/govinfo_usc42_3613.htm', 'usc_section_html', 'govinfo'), ('usc3614', 'law/govinfo_usc42_3614.htm', 'usc_section_html', 'govinfo')]
if NAMES_ON:   # 0.8.0: the rule document the names layer rests on
    DOCS.append(NAMES.DOC)
if H3:   # 0.12.0
    DOCS += HIST3.DOCS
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
none_listed = {'owner': set(), 'agent': set()}   # 0.9.0: properties for which HUD writes participant ID 0


def lists_none(p, side):
    """True where HUD's participant ID is 0. HUD writes it, with no name, type, address or phone, where it lists none (a few rows hold a contact email only)."""
    col, pre = {'owner': ('owner_participant_id', 'owner_'), 'agent': ('mgmt_agent_participant_id', 'mgmt_')}[side]
    if p[col] != '0':
        return False
    filled = [k for k in p if k.startswith(pre) and k != col and 'email' not in k and p[k]]
    if filled:
        raise BuildError(f"participant ID 0 beside filled {side} fields on property {p['property_id']}: {filled}")
    none_listed[side].add(p['property_id'])
    return True


for p in st_props:
    pid = p['property_id']
    prop_rec[pid] = b.record('hud_mf_property', REL_MF, PE(pid), 'hud_property_id', p['property_name_text'], keep(p, PROP_COLS), 'mfprops')
    if p['owner_participant_id'] and not lists_none(p, 'owner'):
        nm = p['owner_organization_name'] or p['owner_individual_full_name']
        owner_rec[pid] = b.record('hud_owner_participant', REL_MF, 'hud_owner:' + p['owner_participant_id'], 'hud_owner_participant_id', nm,
                                  keep(p, OWN_COLS), 'mfprops')
    if p['mgmt_agent_participant_id'] and not lists_none(p, 'agent'):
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
if H3:   # 0.12.0: the December 1, 2026 file, both editions, beside the April file and never in place of it
    H3.load(b, {r['property_id'] for r in xlsx(P('MF-Properties-with-Assistance-Sec8-Contracts1.xlsx'))},
            {k: (int(pts(v[0][0])), v[0][0]['INSPECTION_DATE']) for k, v in mf_insp.items()})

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

C.b, C.keep, C.rows_csv, C.S = b, keep, rows_csv, S
C.M, C.st_props, C.li_rows, C.name_key, C.NAME_RULE, C.DI, C.RI, C.plural = M, st_props, li_rows, name_key, NAME_RULE, DI, RI, plural   # 0.7.0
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

# ── exclusions and federal court cases (0.6.0) ───────────────────────────
# HUD agent organization names, beside own_org above (owner names): the two name sides compared with excluded firms and court defendants
agt_org = collections.defaultdict(set)
for p in st_props:
    if p['mgmt_agent_org_name']:
        agt_org[name_key(p['mgmt_agent_org_name'])].add((p['mgmt_agent_participant_id'], p['property_id']))
_ids = lambda xs: sorted(set(xs) - {''}, key=int)
ex_rec, ex_hud_st, ex_ind, exm_rec, org_ex = {}, [], 0, {}, {}
ueis_checked, ueis_on = set(), set()
SAM_COLS = ['SAM Number', 'Classification', 'Name', 'City', 'State / Province', 'Country', 'Unique Entity ID', 'CAGE', 'Excluding Agency',
            'Exclusion Program', 'Exclusion Type', 'CT Code', 'Active Date', 'Termination Date', 'Record Status', 'Creation_Date']
if HAS_SAM:
    with zipfile.ZipFile(P(SAMF[0])) as _z:
        if len(_z.namelist()) != 1:
            raise BuildError('the SAM extract zip should hold one file')
        SAM_MEMBER = _z.namelist()[0]
        sam_rows = list(csv.DictReader(io.StringIO(_z.read(SAM_MEMBER).decode('utf-8'), newline='')))
    if any(r['Record Status'] != 'Active' for r in sam_rows):
        raise BuildError('the SAM public extract holds a row whose Record Status is not Active')
    REL_SAM = f'SAM.gov public exclusions extract V2 ({SAM_MEMBER} inside {SAMF[0]}, read 2026-12-20): current exclusions only'
    # HUD's exclusions whose record gives the state as its address. Individuals are counted, never carried: HUD's rules make the
    # ultimate beneficiaries of its programs, subsidized tenants among them, persons it can exclude (2 CFR 2424.995(h), 2424.1017)
    ex_hud_st = [r for r in sam_rows if r['Excluding Agency'] == 'HUD' and r['State / Province'] == ST]
    ex_ind = sum(1 for r in ex_hud_st if r['Classification'] == 'Individual')
    for r in sorted((r for r in ex_hud_st if r['Classification'] != 'Individual'), key=lambda r: r['SAM Number']):
        if r['Classification'] not in ('Firm', 'Special Entity Designation'):
            raise BuildError('a HUD exclusion with classification ' + r['Classification'] + ': the bundle is written for firms, special entities and individuals')
        if r['SAM Number'] in ex_rec:
            raise BuildError('SAM Number listed twice: ' + r['SAM Number'])
        ex_rec[r['SAM Number']] = b.record('sam_hud_exclusion', REL_SAM, 'sam_exclusion:' + r['SAM Number'], 'sam_number', r['Name'], keep(r, SAM_COLS), 'sam')
    b.columns_kept['sam_hud_exclusion'] = ('columns kept, for firms and special entities only: ' + ', '.join(SAM_COLS) + '. Left out: Address 1 to 4 and Zip Code '
                                           '(firms are placed by city and state only), Prefix, First, Middle, Last, Suffix and NPI (person fields), '
                                           + NW('Cross-Reference and '
                                           'Additional Comments (they can name individuals), Open Data Flag and the deprecated blank column. Individuals are not carried at all: '
                                           'they are counted in T25 and f9.',
                                                'Open Data Flag and the deprecated blank column. Cross-Reference and Additional Comments are their own stream, '
                                                'sam_hud_exclusion_notes; individuals are their own stream, sam_hud_excluded_individual (T47).'))
    # the award recipient UEI check: every UEI on the bundle's own award records against every row of the extract (any agency, any classification)
    uei_ex = {r['Unique Entity ID'].strip() for r in sam_rows if r['Unique Entity ID'].strip()}
    ueis_checked = {b.rec_by_id[rid]['fields']['Recipient UEI'] for rid in aw_by_id.values()} - {''}
    ueis_on = ueis_checked & uei_ex
    if ueis_on:
        raise BuildError(f'{len(ueis_on)} award recipient UEIs are on the exclusion list: T26, T30 and the vectors cell are written for none, so a hit needs '
                         'its own record rule and answer-key item before this builder carries it')
    # HUD owner and agent organization names spelled the same as an excluded firm or special entity (any agency): shared detail, not identity
    org_ex = collections.defaultdict(list)
    for r in sam_rows:
        if r['Classification'] in ('Firm', 'Special Entity Designation') and r['Name'].strip():
            org_ex[name_key(r['Name'])].append(r)
    for n in sorted((set(own_org) | set(agt_org)) & set(org_ex)):
        _o, _a = own_org.get(n, set()), agt_org.get(n, set())
        f = {'name_text': n, 'rule': NAME_RULE, 'hud_owner_participant_ids': _ids(o for o, _ in _o), 'hud_agent_participant_ids': _ids(a for a, _ in _a),
             'hud_property_ids': _ids(p for _, p in _o | _a),
             'sam_records': [{'sam_number': r['SAM Number'], 'name_as_listed': r['Name'], 'classification': r['Classification'], 'excluding_agency': r['Excluding Agency'],
                              'exclusion_type': r['Exclusion Type'], 'exclusion_program': r['Exclusion Program'], 'state': r['State / Province'],
                              'active_date': r['Active Date'], 'termination_date': r['Termination Date']} for r in sorted(org_ex[n], key=lambda r: r['SAM Number'])]}
        exm_rec[n] = b.record('hud_excluded_name_match', 'made in this bundle from the HUD property file and the SAM exclusion extract', 'shared_name_excluded:' + n,
                              'exact_name_text', n, f, 'mfprops', extra={'label': NAMEONLY, 'second_doc_id': b.doc_by_key['sam']})

# Court party names: the organization rule (stated in the bundle). A first-listed party name is kept only if the rule accepts it.
ORG_WORDS = set('''LLC INC INCORPORATED CORP CORPORATION COMPANY COMPANIES LP LLP LLLP LTD LIMITED PLLC ASSN ASSOC ASSOCIATES ASSOCIATION AUTH AUTHORITY
TRUST PARTNERS PARTNERSHIP APARTMENTS APARTMENT APTS PROPERTIES PROPERTY MANAGEMENT MGMT MGT HOUSING REALTY REALTORS HOMES CONDOMINIUM CONDOMINIUMS
CONDO CONDOS HOA HOMEOWNERS HOMEOWNER COUNCIL CENTER CENTERS SERVICES SERVICE SERV GROUP HOLDINGS INVESTMENTS INVESTMENT INVESTORS ENTERPRISES
ENTERPRISE DEVELOPMENT DEVELOPERS BUILDERS CONSTRUCTION COMMUNITIES COMMUNITY RESIDENTIAL BANCORP MORTGAGE FINANCIAL INSURANCE MUTUAL UNIVERSITY
COLLEGE SCHOOL SCHOOLS DISTRICT HOSPITAL MOTEL HOTEL RESORT CASINO CLUB RESTAURANT STORES FOUNDATION SOCIETY AGENCY DEPARTMENT DEPT COMMISSION BOARD
OFFICE CITY COUNTY STATE TOWN TOWNSHIP BOROUGH COMMONWEALTH GOVERNMENT USA HUD TOWERS GARDENS'''.split())
ORG_GOV = {'US', 'U S', 'U S A', 'USA'}


def court_key(s):
    """Court name key: the exact-name rule, then everything from a token ET AL or ETAL to the end removed."""
    return re.sub(r'(^| )(ET AL|ETAL)( .*)?$', '', name_key(s)).strip()


def is_org(s):
    t = re.sub(r'[^A-Z0-9&]', ' ', court_key(s)).split()
    if not t:
        return False
    j = ' '.join(t)
    if j in ORG_GOV or 'UNITED STATES' in j or 'REAL ESTATE' in j or any(w in ORG_WORDS for w in t):
        return True
    # the court file cuts names at 30 characters: a last token of 5 or more letters that starts a longer list word counts
    return len(t[-1]) >= 5 and any(w.startswith(t[-1]) and w != t[-1] for w in ORG_WORDS)


COURT_KEY_RULE = court_key.__doc__.split(': ', 1)[1].strip()
ORG_RULE = ("A first-listed court party name is kept only if, after the court name key and with every character other than A-Z, 0-9 and & made a space, "
            "it is US, U S, U S A or USA, contains UNITED STATES or REAL ESTATE, has a token in the organization word list, or its last token has 5 or more "
            "letters and is the start of a longer word in that list (the court file cuts names at 30 characters). "
            + NW("Names it refuses are counted, never kept. ",
                 "Names it refuses are counted; a first-listed defendant among them is kept only under the court rule of the names layer "
                 "(names_layer.rules.court_named), in the admin edition. ")
            + "Word list: " + ' '.join(sorted(ORG_WORDS)) + ". Words left out on purpose because they are common surnames: PARK, HILL, HOUSE, KING, CHURCH, CO, PC, "
            "BANK, VILLA, PLAZA, MANOR.")

fjc_rows, case_rec, party_rec, cm_rec, org_def = [], {}, {}, {}, collections.defaultdict(list)
CASE_COLS = ['CIRCUIT', 'DISTRICT', 'OFFICE', 'DOCKET', 'ORIGIN', 'FILEDATE', 'JURIS', 'NOS', 'TITL', 'SECTION', 'SUBSECT', 'TERMDATE', 'PROCPROG',
             'DISP', 'JUDGMENT', 'STATUSCD', 'TAPEYEAR']
JFOR = {'1': 'plaintiff', '2': 'defendant', '3': 'both', '4': 'unknown'}
fdate = lambda d: f'{d[6:10]}-{d[0:2]}-{d[3:5]}'
if HAS_FJC:
    # the district and disposition tables are read from the codebook PDF itself, so a code can't be mapped by hand
    _cb_raw = subprocess.run(['pdftotext', '-layout', b.doc_paths['fjccode'], '-'], capture_output=True, check=True).stdout.decode('utf-8')
    codebook_t = norm(_cb_raw)
    _a = _cb_raw.index('DISTRICT\n(DISTRICT)')
    DIST = {}
    for _ln in _cb_raw[_a:_cb_raw.index('OFFICE\n(OFFICE)', _a)].split('\n'):
        for _c, _n in re.findall(r'(?:^|\s)([0-9][0-9A-Z]|7-)\s+-\s+(.+?)(?=\s{2,}(?:[0-9][0-9A-Z]|7-)\s+-\s|\s*$)', _ln):
            DIST[_c] = _n.strip()
    _byname = {(v[4:] if v.startswith('the ') else v): k for k, v in STATES.items()}
    _byname.update({'Virgin Islands': 'VI', 'Guam': 'GU', 'Northern Mariana Islands': 'MP'})
    if len(DIST) != 94 or any(v.split(' - ')[0] not in _byname for v in DIST.values()):
        raise BuildError(f'the codebook district table read {len(DIST)} codes, or a district name maps to no jurisdiction')
    DIST_ST = {c: _byname[v.split(' - ')[0]] for c, v in DIST.items()}
    _a = _cb_raw.index('(DISP)')
    DISPW, _grp = {}, None
    for _ln in _cb_raw[_a:_cb_raw.index('NATURE OF JUDGMENT', _a)].split('\n'):
        _s = _ln.strip()
        if _s in ('Cases transferred or remanded:', 'Dismissals:', 'Judgment on:'):
            _grp = {'Cases transferred or remanded:': 'transferred_or_remanded', 'Dismissals:': 'dismissal', 'Judgment on:': 'judgment'}[_s]
            continue
        _m = re.fullmatch(r'(-?\d+)\s+[–-]\s+(.+)', _s)
        if _m and _grp and _m.group(1) != '-8':
            DISPW[_m.group(1)] = (_grp, {'transferred_or_remanded': '', 'dismissal': 'dismissed: ', 'judgment': 'judgment: '}[_grp] + _m.group(2).strip())
    if sorted(DISPW, key=int) != [str(i) for i in range(21)]:
        raise BuildError('the codebook disposition table did not read as codes 0 to 20')
    if '1 - plaintiff 2 - defendant 3 - both 4 - unknown 0/-8 - missing' not in codebook_t:
        raise BuildError('the codebook judgment table is not as this builder reads it')
    REL_FJC = ('FJC Integrated Database, civil cases SY1988 to present (cv88on_0.zip, last modified 2026-11-24, read 2026-12-20): '
               'the lines with nature of suit 443, cut unchanged by filter_idb_nos_v2.py')
    _lines = open(P('fjc_idb_civil_nos443.tsv'), encoding='utf-8', newline='').read().split('\n')
    _h = _lines[0].rstrip('\r').split('\t')
    for _ln in _lines[1:]:
        if not _ln:
            continue
        _raw = _ln.rstrip('\r')
        _p = _raw.split('\t')
        if len(_p) != len(_h):   # a few names hold a tab inside double quotes
            _p = next(csv.reader([_raw], delimiter='\t', quotechar='"'))
        if len(_p) != len(_h):
            raise BuildError('a court file line does not split into the header columns')
        r = dict(zip(_h, _p))
        r['_row_id'] = hashlib.sha256(_raw.encode('utf-8')).hexdigest()[:16]   # the row's fingerprint: the file has no case ID that can be shown
        if r['NOS'] != '443' or r['DISTRICT'] not in DIST_ST or not re.fullmatch(r'\d\d/\d\d/\d{4}', r['FILEDATE']):
            raise BuildError('a court file line is not a 443 record with a known district and a filing date')
        if DIST_ST[r['DISTRICT']] == ST:
            fjc_rows.append(r)
    if len({r['_row_id'] for r in fjc_rows}) != len(fjc_rows):
        raise BuildError('two court file lines are identical')
    fjc_rows.sort(key=lambda r: (r['DISTRICT'], r['OFFICE'], r['DOCKET'], fdate(r['FILEDATE']), r['_row_id']))
    for r in fjc_rows:
        pend = r['STATUSCD'] == 'S'   # pending: its TERMDATE (01/01/1900) is a placeholder, never a date
        grp, words = (None, 'pending') if pend else DISPW.get(r['DISP'], (None, 'disposition not recorded'))
        plt_org, def_org = is_org(r['PLT']), is_org(r['DEF'])
        dk = plt_org or r['JURIS'] == '1'
        f = {c: r[c] for c in CASE_COLS}
        f['DOCKET'] = r['DOCKET'] if dk else ''
        f['TERMDATE'] = '' if pend else r['TERMDATE']
        f.update({'fjc_row_id': r['_row_id'], 'district_name': DIST[r['DISTRICT']], 'state': ST, 'filed': fdate(r['FILEDATE']),
                  'terminated': '' if pend or not re.fullmatch(r'\d\d/\d\d/\d{4}', r['TERMDATE']) else fdate(r['TERMDATE']),
                  'status': 'pending' if pend else 'terminated', 'disposition_group': grp or '', 'disposition_words': words,
                  'judgment_for': JFOR.get(r['JUDGMENT'], 'missing') if grp == 'judgment' else '',
                  'fair_housing_act_section_cited': r['SECTION'].strip().isdigit() and 3601 <= int(r['SECTION']) <= 3631,
                  'docket_carried': dk, 'united_states_party': {'1': 'plaintiff', '2': 'defendant'}.get(r['JURIS'], '')})
        case_rec[r['_row_id']] = b.record('fjc_443_case_record', REL_FJC, 'fjc_443_record:' + r['_row_id'], 'fjc_idb_row_fingerprint', '', f, 'fjc')
        for side, nm, ok in (('plaintiff', r['PLT'], plt_org), ('defendant', r['DEF'], def_org)):
            if ok:
                party_rec[(r['_row_id'], side)] = b.record(
                    'fjc_443_party_org_name', REL_FJC, 'court_party_org_name:' + court_key(nm), 'court_name_key', nm.strip(),
                    {'fjc_row_id': r['_row_id'], 'side': side, 'name_as_filed': nm.strip(), 'court_name_key': court_key(nm)}, 'fjc',
                    extra={'visibility': 'admin', 'visibility_reason': 'single_record'})
        if def_org:
            org_def[court_key(r['DEF'])].append(r['_row_id'])
    b.columns_kept['fjc_443_case_record'] = ('columns kept: ' + ', '.join(CASE_COLS) + ". DOCKET only where the first plaintiff passes the organization rule or the "
                                             "United States is plaintiff (JURIS 1), else blank; TERMDATE blank on pending records (the file's 01/01/1900 is a placeholder). "
                                             "Added: fjc_row_id (sha256 of the line, first 16 hex), the district's name and jurisdiction from the codebook table, ISO dates, status, "
                                             "the disposition group and words from the codebook, judgment for (judgment dispositions only), whether a Fair Housing Act section "
                                             "(42 U.S.C. 3601 to 3631) is cited, whether the docket is carried, and the United States' side. Left out: PLT and DEF (" + NW("organization "
                                             "names are their own admin stream", "organization names, and the first-listed defendants the court rule names, are "
                                             "their own admin streams") + "), COUNTY, the amount demanded and amount received, PROSE, IFP, judge and magistrate codes, "
                                             "transfer fields, jury, class action, arbitration and trial dates.")
    b.columns_kept['fjc_443_party_org_name'] = ('admin only (each rests on one row of the court file): the first-listed plaintiff or defendant name exactly as filed, '
                                                'kept only when the organization rule accepts it, with its court name key and the row it is on. '
                                                + NW('Names the rule refuses are '
                                                'counted in T29, never kept.',
                                                     'Names the rule refuses are counted in T29; a first-listed defendant among them is kept only in '
                                                     'fjc_443_individual_defendant_named, under the court rule.'))
    # HUD owner and agent organization names spelled the same as a court record's first defendant (court name key): shared detail, not identity
    for n in sorted((set(own_org) | set(agt_org)) & set(org_def)):
        _o, _a = own_org.get(n, set()), agt_org.get(n, set())
        crs = sorted(org_def[n], key=lambda x: (b.rec_by_id[case_rec[x]]['fields']['filed'], x))
        f = {'name_text': n, 'rule': NAME_RULE + ' The court side by the court name key: ' + COURT_KEY_RULE,
             'hud_owner_participant_ids': _ids(o for o, _ in _o), 'hud_agent_participant_ids': _ids(a for a, _ in _a), 'hud_property_ids': _ids(p for _, p in _o | _a),
             'court_records': [{k: b.rec_by_id[case_rec[x]]['fields'][k] for k in ('fjc_row_id', 'district_name', 'OFFICE', 'DOCKET', 'filed', 'status', 'terminated',
                                                                                    'disposition_words', 'judgment_for')} for x in crs]}
        cm_rec[n] = b.record('hud_court_name_match', 'made in this bundle from the HUD property file and the FJC nature-of-suit 443 records', 'shared_name_court:' + n,
                             'exact_name_text', n, f, 'mfprops', extra={'label': NAMEONLY, 'second_doc_id': b.doc_by_key['fjc']})
# ── the names layer (0.8.0): system-side people a government record names, as the record writes them ───────────
if NAMES_ON:
    C.fed = types.SimpleNamespace(HAS_SAM=HAS_SAM, HAS_FJC=HAS_FJC, REL_MF=REL_MF, ex_hud_st=ex_hud_st, REL_SAM=REL_SAM if HAS_SAM else None,
                                  fjc_rows=fjc_rows, case_rec=case_rec, court_key=court_key, court_is_org=is_org, REL_FJC=REL_FJC if HAS_FJC else None,
                                  tot_now=lambda tid: next(t for t in b.totals if t['id'] == tid))
    NAMES.records(C)                             # HUD individuals, excluded individuals and firm notes, court individuals (admin)
    _hook('names_records', lambda C: None)(C)    # a profile's own (Washington: King County deed parties and attention lines, Seattle contacts)
for _s in (['hud_excluded_name_match'] if HAS_SAM else []) + (['hud_court_name_match'] if HAS_FJC else []):
    b.columns_kept[_s] = 'made in this bundle; label shared_detail_not_identity: an exact shared name is shared detail, never proof of the same owner or business'
ex_props = sorted({p for n in exm_rec for p in b.rec_by_id[exm_rec[n]]['fields']['hud_property_ids']}, key=int)
cm_props = sorted({p for n in cm_rec for p in b.rec_by_id[cm_rec[n]]['fields']['hud_property_ids']}, key=int)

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
if H3:
    H3.law(LQ, GQ, R_)
    H3.lq = LQ['77 FR 47708']
PROFILE.law(C, LQ, GQ, R_)   # the state's statutes (Washington: RCW sections, and the row showing RCW 36.22.179 repealed)
# 0.6.0: the law of the exclusion check and of fair housing suits, and two passages of the court file's codebook
if HAS_SAM:
    _t180, _t2424 = markup_text(b.doc_paths['cfr180']), markup_text(b.doc_paths['cfr2424'])
    ECFR2_ON = 'eCFR point in time 2026-12-01, read 2026-12-21'
    LQ['2 CFR 180.425'] = b.law_row('2 CFR 180.425', 'cfr180', '§ 180.425(a) and (b)', 'As a Federal agency official, you must check to see if a person is excluded or '
                                    'disqualified before you: (a) Enter into a primary tier covered transaction; (b) Approve a principal in a primary tier covered transaction;',
                                    _t180, ECFR2_ON, R_)
    LQ['2 CFR 2424.995'] = b.law_row('2 CFR 2424.995', 'cfr2424', '§ 2424.995(h) to (k)', '(h) Ultimate beneficiaries of HUD programs; (i) Fee appraisers and inspectors; '
                                     '(j) Real estate agents and brokers; (k) Management and marketing agents;', _t2424, ECFR2_ON, R_)
    LQ['2 CFR 2424.1017'] = b.law_row('2 CFR 2424.1017', 'cfr2424', '§ 2424.1017', 'Ultimate beneficiaries of HUD programs include, but are not limited to, subsidized tenants '
                                      'and subsidized mortgagors, such as those assisted under Section 8 Housing Assistance Payment contracts, by Section 236 Rental Assistance, '
                                      'or by Rent Supplement payments.', _t2424, ECFR2_ON, R_)
if HAS_FJC:
    USC_ON = 'United States Code, 2023 Edition (current through 2024-01-03), govinfo.gov, read 2026-12-21'
    LQ['42 U.S.C. 3613(a)(1)(A)'] = b.law_row('42 U.S.C. 3613(a)(1)(A)', 'usc3613', '§ 3613(a)(1)(A)', 'An aggrieved person may commence a civil action in an appropriate '
                                              'United States district court or State court not later than 2 years after the occurrence or the termination of an alleged '
                                              'discriminatory housing practice, or the breach of a conciliation agreement entered into under this subchapter, whichever occurs '
                                              'last, to obtain appropriate relief with respect to such discriminatory housing practice or breach.',
                                              markup_text(b.doc_paths['usc3613']), USC_ON, R_)
    LQ['42 U.S.C. 3614(a)'] = b.law_row('42 U.S.C. 3614(a)', 'usc3614', '§ 3614(a)', 'Whenever the Attorney General has reasonable cause to believe that any person or group '
                                        'of persons is engaged in a pattern or practice of resistance to the full enjoyment of any of the rights granted by this subchapter, or '
                                        'that any group of persons has been denied any of the rights granted by this subchapter and such denial raises an issue of general '
                                        'public importance, the Attorney General may commence a civil action in any appropriate United States district court.',
                                        markup_text(b.doc_paths['usc3614']), USC_ON, R_)
    GQ['fjc_443'] = b.quote('fjccode', 'nature of suit codes', '443 Civil Rights Accommodations', 'codebook_text', codebook_t, R_)
    GQ['fjc_amount'] = b.quote('fjccode', 'AMOUNT RECEIVED', 'The Statistics Division advises against the use for this data for analysis purposes because it is not a mandatory data field.',
                               'codebook_text', codebook_t, R_)

# ── totals ───────────────────────────────────────────────────────────────
def total(tid, what, value, unit, rule, docs, **extra):
    b.total(tid, what, value, unit, rule, docs)
    b.totals[-1].update(extra)


st_pids = set(prop_rec)
ZERO_RULE = '; participant ID 0 is how HUD writes that it lists none, so it is never counted'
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
      'distinct owner_participant_id; properties per ID counted by property_id' + ZERO_RULE, ['mfprops'], property_counts_by_owner_type=dict(sorted(ctype.items())),
      properties_none_listed=len(none_listed['owner']))
agt_props = collections.defaultdict(set)
for pid, rid in agent_rec.items():
    agt_props[b.rec_by_id[rid]['fields']['mgmt_agent_participant_id']].add(pid)
multi_agt = {k: v for k, v in agt_props.items() if len(v) >= 2}
total('T05', f'Management agents by HUD participant ID; agents running 2 or more {ST} properties; properties those agents run',
      [len(agt_props), len(multi_agt), sum(len(v) for v in multi_agt.values())], ['management agents (mgmt_agent_participant_id)', 'management agents', 'properties'],
      'distinct mgmt_agent_participant_id; properties per ID counted by property_id' + ZERO_RULE, ['mfprops'], properties_none_listed=len(none_listed['agent']))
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

# ── T25 to T30 (0.6.0): federal exclusions and federal court cases ───────────
JDG = lambda rs: dict(sorted(collections.Counter(b.rec_by_id[case_rec[r['_row_id']]]['fields']['judgment_for'] for r in rs
                                                 if b.rec_by_id[case_rec[r['_row_id']]]['fields']['disposition_group'] == 'judgment').items()))
DGRP = lambda r: b.rec_by_id[case_rec[r['_row_id']]]['fields']['disposition_group'] or 'missing'
if HAS_SAM:
    _cls = collections.Counter(r['Classification'] for r in ex_hud_st)
    total('T25', f"HUD exclusions on SAM.gov's current exclusion list whose record gives {ST} as its state: records; firms; special entities; individuals (" + NW("counted, never "
          "named", "named by SAM Number: T47") + "); by exclusion type; by program; termination 'Indefinite'; active date blank; with a UEI", len(ex_hud_st), 'exclusion records (SAM Number)',
          f"rows of the SAM public extract where Excluding Agency is HUD and State / Province is {ST}. The state is the address on the exclusion record, not where any "
          "conduct took place. " + NW("Individuals are counted, never named, because HUD's rules let subsidized tenants be excluded (2 CFR 2424.995(h), 2424.1017)",
                                    "Individuals are named by SAM Number in sam_hud_excluded_individual (T47); a row whose own text marks a tenant or a person "
                                    "receiving assistance is held back and counted"), ['sam'],
          split={'firms': _cls['Firm'], 'special_entities': _cls['Special Entity Designation'], 'individuals': _cls['Individual'],
                 'by_type': dict(sorted(collections.Counter(r['Exclusion Type'] for r in ex_hud_st).items())),
                 'by_program': dict(sorted(collections.Counter(r['Exclusion Program'] for r in ex_hud_st).items())),
                 'termination_indefinite': sum(1 for r in ex_hud_st if r['Termination Date'].startswith('Indef')),
                 'active_date_blank': sum(1 for r in ex_hud_st if not r['Active Date'].strip()),
                 'with_uei': sum(1 for r in ex_hud_st if r['Unique Entity ID'].strip())})
    total('T26', f"Recipient UEIs on the award records for {ST} properties that are on SAM.gov's current exclusion list (any agency), of the recipient UEIs checked; award "
          "records; award records with no UEI (not checkable); HUD owner and agent organization names spelled the same as an excluded firm or special entity (shared "
          "detail, not identity): owner names, agent names, distinct names, properties", len(ueis_on), 'recipient UEIs',
          f"each Recipient UEI on the bundle's own award records (an Award ID that begins with a contract number at a {ST} property followed by '-', never picked by the "
          "Award ID's prefix) against the Unique Entity ID of every row of the extract; a counted result, which says nothing about exclusions that have ended (the "
          "public extract lists current ones only). Names by the exact-name rule against Firm and Special Entity Designation rows only", ['usa', 'sam', 'mfprops'],
          of=len(ueis_checked),
          split={'award_records': len(aw_by_id), 'awards_without_uei': sum(1 for r in aw_by_id.values() if not b.rec_by_id[r]['fields']['Recipient UEI']),
                 'owner_names_equal_excluded': len(set(own_org) & set(org_ex)), 'agent_names_equal_excluded': len(set(agt_org) & set(org_ex)),
                 'names_equal_excluded': len(exm_rec), 'properties_with_name_equal_excluded': len(ex_props)})
if HAS_FJC and fjc_rows:
    _term = [r for r in fjc_rows if r['STATUSCD'] != 'S']
    _gov = [r for r in fjc_rows if r['JURIS'] == '1']
    _govt = [r for r in _gov if r['STATUSCD'] != 'S']
    _cf = lambda r: b.rec_by_id[case_rec[r['_row_id']]]['fields']
    total('T27', f"Federal civil case records coded nature of suit 443 (the codebook's 'Civil Rights Accommodations': housing or public accommodation claims) in {ST}'s "
          "federal district courts: records; distinct dockets; terminated; pending; filed on or after 2016-10-01; citing a Fair Housing Act section (42 U.S.C. 3601 to "
          "3631, a floor); United States plaintiff; United States defendant", len(fjc_rows), 'case records (FJC row)',
          f"lines of the FJC Integrated Database civil file with nature of suit 443 whose DISTRICT is one of {ST}'s districts in the codebook's table. A record is one "
          "statistical case as the courts report it, so a reopened case is a second record; distinct dockets (district, office, docket) stand beside the count. "
          "Pending = STATUSCD S (its termination date 01/01/1900 is a placeholder, never a date). JURIS 1 = United States plaintiff, 2 = United States defendant. "
          "Fair Housing Act = SECTION 3601 to 3631, a floor because many records name no section", ['fjc', 'fjccode', 'fjccut'],
          split={'distinct_dockets': len({(r['DISTRICT'], r['OFFICE'], r['DOCKET']) for r in fjc_rows}), 'terminated': len(_term), 'pending': len(fjc_rows) - len(_term),
                 'filed_on_or_after_2016_10_01': sum(1 for r in fjc_rows if fdate(r['FILEDATE']) >= '2016-10-01'),
                 'fha_section_cited': sum(1 for r in fjc_rows if _cf(r)['fair_housing_act_section_cited']),
                 'us_plaintiff': len(_gov), 'us_defendant': sum(1 for r in fjc_rows if r['JURIS'] == '2')},
          filed_years=[min(r['FILEDATE'][6:] for r in fjc_rows), max(r['FILEDATE'][6:] for r in fjc_rows)],
          districts=sorted({DIST[r['DISTRICT']] for r in fjc_rows}))
    total('T28', "How the terminated 443 records ended, by the codebook's disposition groups and codes; among judgments, judgment for; United States plaintiff records "
          "by disposition code and judgment for", len(_term), 'case records (FJC row)',
          "DISP grouped as the codebook groups it (cases transferred or remanded 0 1 10 11; dismissals 2 3 12 13 14; judgment on 4 to 9 and 15 to 20), each record "
          "counted once, so the groups and the codes each add up to the terminated count; JUDGMENT read only on judgment dispositions (1 plaintiff, 2 defendant, "
          "3 both, 4 unknown, 0 or -8 missing). The amount demanded and amount received are never read: the codebook advises against using the amount received",
          ['fjc', 'fjccode'],
          split={'by_group': dict(sorted(collections.Counter(DGRP(r) for r in _term).items())),
                 'by_code': dict(sorted(collections.Counter(r['DISP'] for r in _term).items())),
                 'settled_13': sum(1 for r in _term if r['DISP'] == '13'), 'consent_judgment_5': sum(1 for r in _term if r['DISP'] == '5'),
                 'judgment_for': JDG(_term), 'us_plaintiff_terminated': len(_govt), 'us_plaintiff_pending': len(_gov) - len(_govt),
                 'us_plaintiff_by_code': dict(sorted(collections.Counter(r['DISP'] for r in _govt).items())), 'us_plaintiff_judgment_for': JDG(_govt)})
    _exd = sorted(k for k in org_def if k in org_ex) if HAS_SAM else []
    total('T29', f"First-listed party names on the {ST} 443 records: defendants the organization rule accepts and refuses; plaintiffs the same; records whose docket "
          f"number is carried; distinct organization defendants; organization defendants spelled the same as a HUD owner or agent organization name of a {ST} Section 8 "
          "property (shared detail, not identity): names, as owner, as agent, properties, court records"
          + ("; organization defendants spelled the same as an excluded firm's name (shared detail): names, court records" if HAS_SAM else
             "; the exclusion extract was not read for this bundle, so defendants are not compared with excluded firms (not checked, never 0)"),
          len(org_def), 'names (court name key)',
          ORG_RULE + ' A docket number is carried only where the first plaintiff passes the organization rule or JURIS is 1 (United States plaintiff). Court name key: '
          + COURT_KEY_RULE, ['fjc', 'mfprops'] + (['sam'] if HAS_SAM else []),
          split={'defendants_org': sum(1 for r in fjc_rows if (r['_row_id'], 'defendant') in party_rec),
                 'defendants_not_org': sum(1 for r in fjc_rows if (r['_row_id'], 'defendant') not in party_rec),
                 'plaintiffs_org': sum(1 for r in fjc_rows if (r['_row_id'], 'plaintiff') in party_rec),
                 'plaintiffs_not_org': sum(1 for r in fjc_rows if (r['_row_id'], 'plaintiff') not in party_rec),
                 'records_with_docket_carried': sum(1 for r in fjc_rows if _cf(r)['docket_carried']),
                 'hud_name_hits': {'names': len(cm_rec), 'as_owner_name': len(set(own_org) & set(org_def)), 'as_agent_name': len(set(agt_org) & set(org_def)),
                                   'properties': len(cm_props), 'court_records': len({x for n in cm_rec for x in org_def[n]})},
                 # 0.6.1: only when the exclusion extract was read; an unread list is not "0 names"
                 **({'excluded_name_hits': {'names': len(_exd), 'court_records': len({x for n in _exd for x in org_def[n]})}} if HAS_SAM else {})})
if HAS_SAM or HAS_FJC:
    # 0.6.1: a kind is listed only when its input was read. 0.6.0 wrote 0 for the kinds of an input that was absent, which reads as "checked, none"
    _v30, _k30, _n30 = {'properties': len(st_pids)}, [], []
    if HAS_SAM:
        _uei_props = {b.rec_by_id[r]['fields']['property_id'] for r in aw_by_id.values() if b.rec_by_id[r]['fields']['Recipient UEI'] in ueis_on}
        _v30['with_award_recipient_uei_on_exclusion_list'] = len(_uei_props)
        _v30['with_owner_or_agent_name_equal_excluded_firm_shared_detail'] = len(ex_props)
        _k30 += ['an award recipient UEI on the exclusion list',
                 "an owner or agent organization name spelled the same as an excluded firm's (shared detail, not identity)"]
    else:
        _n30.append("SAM.gov's exclusion extract was not read for this bundle, so the two exclusion kinds are not listed (not checked, never 0)")
    if HAS_FJC:
        _v30['with_owner_or_agent_name_equal_court_defendant_shared_detail'] = len(cm_props)
        _k30.append("an owner or agent organization name spelled the same as a 443 court record's first defendant (shared detail, not identity)")
    else:
        _n30.append('the federal court file was not read for this bundle, so the court kind is not listed (not checked, never 0)')
    total('T30', f"{ST} properties on HUD's Section 8 property file, and how many carry each new linked record: " + '; '.join(_k30), _v30, 'properties (HUD property_id)',
          'each property counted once per kind; a property with none of a kind is counted out of that kind, never as 0 of a value' + ''.join('; ' + x for x in _n30),
          ['mfprops'] + (['usa', 'sam'] if HAS_SAM else []) + (['fjc'] if HAS_FJC else []))

_hook('totals_after', lambda C, total: None)(C, total)   # 0.7.0: a profile's totals after T30 (Washington: King County, T31 to T42)
if NAMES_ON:   # 0.8.0: T46 to T48 in every state; a profile puts its own around them (Washington: T43 to T45, T49, T50)
    _hook('names_totals', NAMES.totals)(C, total)
if H3:   # 0.12.0: T101 to T106
    H3.totals(total)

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
    [WORDING.get('f2_outside_hud', 'Owners outside HUD programs: county parcel and deed records were not reached, so market-rate holdings of the same owners are not shown'),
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
        (MX['not_shown_first'] if MX else []) + [WORDING.get('f8_foreclosure', 'Foreclosure filings by servicer: county and court records were not reached'),
                                                  'CFPB company names and HMDA lender names are never joined except as shared detail'],
        extra={'values': mort_vals})

# ── findings f9 to f13 (0.6.0): federal exclusions and federal court cases ─────
tot_now = lambda tid: next(t for t in b.totals if t['id'] == tid)
if HAS_SAM and ex_rec:
    _nf = len(ex_rec)
    _sed = sum(1 for r in ex_rec.values() if b.rec_by_id[r]['fields']['Classification'] == 'Special Entity Designation')
    _what = plural(_nf, 'firm', 'firms') if not _sed else plural(_nf, 'firm or special entity', 'firms and special entities')
    F['f9'] = b.finding(
        'export.housing.hud_excluded_firms_on_exclusion_list', '1', 'found', ['documented_anomaly'], ['law', 'record'],
        f"{_nf:,} {_what} that HUD has excluded {'is' if _nf == 1 else 'are'} on SAM.gov's current exclusion list with an address in {STNAME}; "
        f"{'it is' if _nf == 1 else 'each is'} listed by name, with its exclusion type, program and dates as SAM lists them. The state is the address on the exclusion record, "
        f"not where any conduct took place. " + NW(f"{ex_ind:,} {plural(ex_ind, 'individual', 'individuals')} HUD excluded with a {STNAME} address "
        f"{'is' if ex_ind == 1 else 'are'} counted and not named: HUD's rules list the ultimate beneficiaries of its programs, subsidized tenants among them, as persons "
        "who can be excluded (2 CFR 2424.995(h), 2424.1017).",
        f"The {ex_ind:,} {plural(ex_ind, 'individual', 'individuals')} HUD excluded with a {STNAME} address {'is' if ex_ind == 1 else 'are'} named by SAM Number in "
        "their own records (T47); HUD's rules count principals, and the ultimate beneficiaries of its programs, among the persons who can be excluded "
        "(2 CFR 2424.995(h), 2424.1017), and a row whose own text marks a tenant or a person receiving assistance would be held back and counted.")
        + " A federal agency official must check the list before entering a covered transaction or approving a "
        "principal, and HUD's principals include management agents (2 CFR 180.425, 2424.995(k)).",
        [LQ['2 CFR 180.425'], LQ['2 CFR 2424.995'], LQ['2 CFR 2424.1017']], list(ex_rec.values()), _nf, 'exclusion records (SAM Number)',
        ['Why each was excluded: the extract gives the exclusion type and program, not the conduct or the decision',
         "Exclusions that have ended: SAM's public extract lists current exclusions only",
         'Whether any of these firms owns, manages or is paid for a HUD property: no official ID ties a SAM record to a HUD participant ID, so names are compared '
         'only as shared detail (T26)',
         NW("Who the individuals are: they are counted, never named, because HUD's rules let subsidized tenants be excluded",
            "Whether an excluded individual is tied to any property, owner or deed party here: no ID ties a SAM record to them, and this version matches no "
            "person across files")],
        extra={**NW({'individuals_counted_not_named': ex_ind},
                    {'individuals_named': len(C.names.sam_rec) if NAMES_ON else None,
                     'individuals_held_back_by_the_marker_screen': C.names.sam['held_back_by_the_marker_screen'] if NAMES_ON else None}), 'special_entities': _sed})
if HAS_FJC and fjc_rows:
    _t27, _t28 = tot_now('T27'), tot_now('T28')
    _jf = _t28['split']['judgment_for']
    _yrs = collections.Counter(r['FILEDATE'][6:] for r in fjc_rows)
    F['f10'] = b.finding(
        'export.housing.federal_443_civil_rights_cases', '1', 'found', ['documented_anomaly'], ['law', 'record'],
        f"{len(fjc_rows):,} federal civil case {plural(len(fjc_rows), 'record', 'records')} in {STNAME}'s federal district courts carry nature of suit 443, which the "
        "court file's codebook names 'Civil Rights Accommodations': housing or public accommodation claims. "
        f"{_t27['split']['fha_section_cited']:,} of them cite a Fair Housing Act section (42 U.S.C. 3601 to 3631); that count is a floor, because many records name no "
        f"section. They were filed from {_t27['filed_years'][0]} to {_t27['filed_years'][1]}; {_t28['value']:,} have ended and {_t27['split']['pending']:,} "
        f"{'is' if _t27['split']['pending'] == 1 else 'are'} pending. Of those that ended, {_t28['split']['settled_13']:,} were dismissed as settled and "
        f"{_t28['split']['consent_judgment_5']:,} ended in a consent judgment; judgments of every kind were for the plaintiff in {_jf.get('plaintiff', 0):,}, for the "
        f"defendant in {_jf.get('defendant', 0):,} and for both in {_jf.get('both', 0):,}, with {_jf.get('missing', 0) + _jf.get('unknown', 0):,} not recorded. "
        "A filing is an allegation, and a settlement is not an admission.",
        [LQ['42 U.S.C. 3613(a)(1)(A)']], list(case_rec.values()), len(fjc_rows), 'case records (FJC row)',
        ['What each case alleged: the court file carries codes, not complaints',
         "Amounts paid: the court file's amount received is not used, on the codebook's own advice",
         'Housing and public accommodation cases are not told apart: nature of suit 443 holds both, and the Fair Housing Act count is a floor',
         "Housing cases in state courts and before HUD's administrative law judges are not held",
         NW('Who the parties are: party names are kept only for organizations, and only in the admin edition',
            'Who the parties are: organization names are kept in the admin edition; a first-listed defendant the organization rule does not read as an '
            'organization is named only in a case the United States brought under the Fair Housing Act, also in the admin edition')],
        extra={'distinct_dockets': _t27['split']['distinct_dockets'], 'by_year_filed': dict(sorted(_yrs.items())), 'by_group': _t28['split']['by_group'],
               'judgment_for': _jf, 'guidance_quote_ids': [GQ['fjc_443'], GQ['fjc_amount']]})
    if _gov:
        _gj = _t28['split']['us_plaintiff_judgment_for']
        F['f11'] = b.finding(
            'export.housing.federal_443_cases_brought_by_united_states', '1', 'found', ['documented_anomaly'], ['law', 'record'],
            f"The United States is the plaintiff in {len(_gov):,} of the {len(fjc_rows):,} nature-of-suit 443 case records (housing or public accommodation) in "
            f"{STNAME}'s federal district courts. {len(_govt):,} have ended and {len(_gov) - len(_govt):,} {'is' if len(_gov) - len(_govt) == 1 else 'are'} pending; "
            f"{sum(1 for r in _govt if r['DISP'] == '13'):,} were dismissed as settled and {sum(1 for r in _govt if r['DISP'] == '5'):,} ended in a consent judgment, "
            f"and judgments of every kind were for the United States in {_gj.get('plaintiff', 0):,}, for the defendant in {_gj.get('defendant', 0):,} and for both in "
            f"{_gj.get('both', 0):,}. The Attorney General may bring a civil action over a pattern or practice of resistance to fair housing rights "
            "(42 U.S.C. 3614(a)); each row gives the docket, dates and outcome.",
            [LQ['42 U.S.C. 3614(a)']], [case_rec[r['_row_id']] for r in _gov], len(_gov), 'case records (FJC row)',
            ['What each case alleged: the court file carries codes, not complaints',
             NW('Defendants: named only when the organization rule accepts the name, and only in the admin edition',
                'Defendants: a name the organization rule accepts is named; a first-listed defendant the rule does not read as an organization is named '
                'when the case cites a Fair Housing Act section and its first plaintiff reads United States; both only in the admin edition'),
             "Amounts paid: the court file's amount received is not used, on the codebook's own advice",
             'Housing and public accommodation cases are not told apart: nature of suit 443 holds both'],
            extra={'by_code': _t28['split']['us_plaintiff_by_code'], 'judgment_for': _gj})
if cm_rec:
    _ncr = len({x for n in cm_rec for x in org_def[n]})
    F['f12'] = b.finding(
        'export.housing.hud_owner_agent_names_equal_443_defendants', '1', 'candidate', ['documented_anomaly'], ['record'],
        f"{len(cm_rec):,} HUD owner or management agent organization {plural(len(cm_rec), 'name', 'names')} of {STNAME} Section 8 properties "
        f"{'is' if len(cm_rec) == 1 else 'are'} spelled the same as the first defendant on a nature-of-suit 443 court record (housing or public accommodation), "
        f"by the exact-name rule: {len(cm_props):,} {plural(len(cm_props), 'property', 'properties')}, {_ncr:,} court {plural(_ncr, 'record', 'records')}. A shared name is "
        "shared detail, not identity, and each court record's outcome is listed beside it; a filing is an allegation.",
        [], list(cm_rec.values()), len(cm_rec), 'names (court name key)',
        ['Whether the court party is the same business as the HUD owner or agent: the court file carries names only, cut at 30 characters, with no business ID',
         'What each case alleged: the court file carries codes, not complaints',
         'Court records under other spellings of the same name are not looked for'],
        extra={'label': NAMEONLY, 'properties': len(cm_props), 'court_records': _ncr})
if exm_rec:
    F['f13'] = b.finding(
        'export.housing.hud_owner_agent_names_equal_excluded_firms', '1', 'candidate', ['documented_anomaly'], ['record'],
        f"{len(exm_rec):,} HUD owner or management agent organization {plural(len(exm_rec), 'name', 'names')} of {STNAME} Section 8 properties "
        f"{'is' if len(exm_rec) == 1 else 'are'} spelled the same as a firm or special entity on SAM.gov's current exclusion list (any agency), by the exact-name rule: "
        f"{len(ex_props):,} {plural(len(ex_props), 'property', 'properties')}. A shared name is shared detail, not identity: no official ID ties a SAM record to a HUD "
        "participant ID.",
        [], list(exm_rec.values()), len(exm_rec), 'names (exact-name rule)',
        ['Whether the excluded firm is the same business as the HUD owner or agent: no official ID ties a SAM record to a HUD participant ID',
         'Why each firm was excluded: the extract gives the exclusion type and program, not the conduct or the decision',
         'Excluded firms under other spellings of the same name are not looked for'],
        extra={'label': NAMEONLY, 'properties': len(ex_props)})

_hook('findings_after', lambda C, F, LQ, GQ: None)(C, F, LQ, GQ)   # 0.7.0: a profile's findings after f13 (Washington: King County, f14 to f22)
if NAMES_ON:   # 0.8.0: a profile's name-group findings (Washington: f23, f24); the federal names records make no finding of their own
    _hook('names_findings', lambda C, F, LQ, GQ: None)(C, F, LQ, GQ)
if H3:   # 0.12.0
    _h3con = collections.defaultdict(list)
    for _c in st_cons:
        _h3con[_c['property_id']].append(con_rec[_c['contract_number']])
    H3.findings(F, LQ, _h3con)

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
gap('twosucc', 'source_limit', "Two successive scores under 60 can't be tested for public housing, or for multifamily inspections older than the last three on HUD's December 1, 2026 file: no file with those inspections is held",
    '24 CFR 5.711(i) names two successive scores under 60 as a review trigger', ['T10', 'T103'], "HUD User's yearly score files (its site answers a browser, not a scripted download)") if H3 else \
    gap('twosucc', 'source_limit', 'Two successive scores under 60 can\'t be tested: the published file holds one inspection per property',
    '24 CFR 5.711(i) names two successive scores under 60 as a review trigger', [F1], 'HUD inspection history (not published as a file)')
if H3:
    H3.gaps(gap, F, G)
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
# 0.6.0: what the exclusion and court sources can't show
if HAS_SAM:
    gap('exended', 'source_limit', "Exclusions that have ended: SAM's public extract lists current exclusions only",
        'whether a HUD owner, agent or award recipient was excluded in the past', [F.get('f9', 'T25'), 'T26'], 'SAM.gov exclusion history (not in the public extract)')
if HAS_FJC:
    gap('bankr', 'source_not_yet_sourced', 'Bankruptcy cases of owners and management companies: the FJC bankruptcy database is not pulled yet',
        'owners and agents that went through bankruptcy while holding HUD properties', ['T29'], 'FJC Integrated Database, bankruptcy file')
    gap('amounts', 'source_limit', "Amounts paid in the 443 cases: the court file's amount received is not used, on the codebook's own advice",
        'what the cases cost the defendants or paid the plaintiffs', [F.get('f10', 'T27')], 'settlement and judgment documents in each docket')
    gap('statecourt', 'source_not_yet_sourced', "Housing discrimination cases in state courts and before HUD's administrative law judges: not held",
        'fair housing claims brought outside the federal district courts', [F.get('f10', 'T27')], "state court records and HUD's Office of Administrative Law Judges")
    gap('courtid', 'no_official_id', 'Party identity in federal court records: the file carries names only, cut at 30 characters, so a court party is joined to a HUD owner or agent by name only',
        'joining court cases to HUD owners and agents by an official ID', [F.get('f12', 'T29')], 'the docket and its filings (PACER), read case by case')
# 0.6.1: with one of the two inputs read and the other not, the one not read is a named gap (not checked, never 0)
if HAS_FJC and not HAS_SAM:
    gap('nosam', 'input_not_read', f"SAM.gov's exclusion extract is not among this bundle's inputs: no exclusion check was run for {STNAME}",
        'whether a firm HUD excluded, or an award recipient on the exclusion list, is among the owners, agents and recipients here', ['T30'],
        "SAM.gov's public exclusions extract, the national file read for Washington", 'input_not_read')
if HAS_SAM and not HAS_FJC:
    gap('nofjc', 'input_not_read', f"The federal court file (FJC Integrated Database, nature of suit 443) is not among this bundle's inputs: no court check was run for {STNAME}",
        'housing cases in the federal district courts, and owner or agent names spelled the same as a first defendant', ['T30'],
        "the Federal Judicial Center's civil Integrated Database, the national file read for Washington", 'input_not_read')

if NAMES_ON:   # 0.8.0: what the names layer can't show (a profile may word the first for its state and add its own)
    _hook('names_gaps', NAMES.gaps)(C, gap, F)


def G_NOT_READ_LINE():
    """0.6.1: the sentence for the one input that was not read, cited to its gap. Used only when exactly one of the two was read."""
    if HAS_FJC and not HAS_SAM:
        return (f"SAM.gov's exclusion list was not read for this bundle, so no exclusion check was run for {STNAME}. That is a gap, not a finding of none. "
                f"[G:{S(G['nosam'])}]")
    return (f"The federal court file was not read for this bundle, so no court check was run for {STNAME}. That is a gap, not a finding of none. "
            f"[G:{S(G['nofjc'])}]")


# ── reports ──────────────────────────────────────────────────────────────
qtext = {q['quote_id']: q for q in b.quotes}
law_of_q = {x['quote_id']: x['cite'] for x in b.law}
pname = {p['property_id']: p['property_name_text'] for p in st_props}
pcity = {p['property_id']: p['city_name_text'] for p in st_props}
tot = {t['id']: t for t in b.totals}


def fmtd(v):
    """0.6.0: a value inside a split; a dict inside it (T25 to T29) is printed as (key value, ...), never as Python text."""
    if isinstance(v, dict):
        return '(' + ', '.join(f"{k.replace('_', ' ')} {fmtd(x)}" for k, x in v.items()) + ')'
    return fmtv(v)


def tline(t):
    extra = []
    for k in ('split', 'rows', 'of', 'of_rows', 'national', 'assisted_units', 'business_ids', 'dates', 'property_ids', 'filed_years', 'districts'):
        if k in t:
            v = t[k]
            # 0.7.0: a year inside a split (T33's bill_year) is printed as a year, never with a thousands comma; no earlier split key ends in _year
            extra.append(f"{k.replace('_', ' ')}: " + (', '.join(f"{kk.replace('_', ' ')} {vv if kk.endswith('_year') else fmtd(vv)}" for kk, vv in v.items()) if isinstance(v, dict) else fmtv(v)))
    val = ', '.join(f'{k} {fmtv(v)}' for k, v in t['value'].items()) if isinstance(t['value'], dict) else fmtv(t['value'])
    unit = ' / '.join(t['count_unit']) if isinstance(t['count_unit'], list) else t['count_unit']
    return f"- {t['id']}. {t['what']}: {val} ({unit})" + ('; ' + '; '.join(extra) if extra else '') + f". Rule: {t['rule']}. " + ' '.join(f'[D:{S(d)}]' for d in t['doc_ids'])


def r01_exclusions_courts():
    """0.6.0: report 01's section on federal exclusions and federal court cases. Court party names are not printed here (admin only)."""
    out = []
    if not (HAS_SAM or HAS_FJC):
        return out
    out += ['', '## ' + ('Federal exclusions and federal court cases' if HAS_SAM and HAS_FJC else 'Federal exclusions' if HAS_SAM else 'Federal court cases'), '']
    if not (HAS_SAM and HAS_FJC):   # 0.6.1: name the input that was not read
        out += [f"- {G_NOT_READ_LINE()}", '']
    if HAS_SAM:
        t25, t26 = tot['T25'], tot['T26']
        out += [f"- {t25['value']:,} HUD exclusions on SAM.gov's current exclusion list give {ST} as the record's address (the state is the address on the record, not where "
                f"any conduct took place): {t25['split']['firms']:,} firms, {t25['split']['special_entities']:,} special entities and {t25['split']['individuals']:,} "
                f"individuals. " + NW("Individuals are counted, never named.", "The individuals are named by SAM Number in the section People the records name.") + f" {DI('sam')}",
                (f"- Award recipient UEIs: none of the {t26['of']:,} recipient UEIs on the award records for {ST} properties is on the current exclusion list"
                 if not t26['value'] else f"- Award recipient UEIs: {t26['value']:,} of the {t26['of']:,} recipient UEIs are on the current exclusion list")
                + f" ({t26['split']['awards_without_uei']:,} of the {t26['split']['award_records']:,} award records carry no UEI and could not be checked; exclusions "
                f"that have ended are not in the public extract). {DI('usa')} {DI('sam')} [G:{S(G['exended'])}]"]
        if ex_rec:
            out += ['', f"### Firms and special entities HUD excluded with a {ST} address, in SAM Number order", '',
                    f"| SAM Number | Name as SAM lists it | Classification | Exclusion type | Program | CT code | Active date | Termination | City | Record ({DI('sam')}) |",
                    '|---|---|---|---|---|---|---|---|---|---|']
            for sn, rid in sorted(ex_rec.items()):
                f = b.rec_by_id[rid]['fields']
                out.append(f"| {sn} | {f['Name']} | {f['Classification']} | {f['Exclusion Type']} | {f['Exclusion Program']} | {f['CT Code'] or 'blank'} | "
                           f"{f['Active Date'] or 'not listed'} | {f['Termination Date']} | {f['City'] or 'not listed'} | {RI(rid)} |")
    if HAS_FJC and fjc_rows:
        t27, t28 = tot['T27'], tot['T28']
        out += ['', f"- {t27['value']:,} federal civil case records (FJC rows) with nature of suit 443, housing or public accommodation claims, in {ST}'s federal district "
                f"courts ({', '.join(t27['districts'])}), in {t27['split']['distinct_dockets']:,} distinct dockets; {t27['split']['fha_section_cited']:,} cite a Fair "
                f"Housing Act section, a floor. {DI('fjc')} {DI('fjccode')}",
                '', "### How the terminated 443 records ended, in the codebook's words", '',
                f"| Disposition code | Disposition (codebook) | Case records (FJC row) | Source ({DI('fjccode')}) |", '|---|---|---|---|']
        for c, v in sorted(t28['split']['by_code'].items(), key=lambda x: (len(x[0]), x[0])):
            out.append(f"| {c} | {DISPW[c][1] if c in DISPW else 'not in the codebook table'} | {v:,} | {DI('fjc')} |")
        _gv = [r for r in fjc_rows if r['JURIS'] == '1']
        if _gv:
            out += ['', f"### The 443 records the United States brought, in district, office and docket order (defendants are named only in the admin edition)", '',
                    f"| District | Office | Docket | Filed | Ended | Disposition (codebook) | Judgment for | Record ({DI('fjc')}) |", '|---|---|---|---|---|---|---|---|']
            for r in _gv:
                f = b.rec_by_id[case_rec[r['_row_id']]]['fields']
                out.append(f"| {f['district_name']} | {f['OFFICE']} | {f['DOCKET']} | {f['filed']} | {f['terminated'] or 'pending'} | {f['disposition_words']} | "
                           f"{f['judgment_for'] or 'not a judgment'} | {RI(case_rec[r['_row_id']])} |")
        out += ['', f"- Court party names: {tot['T29']['split']['defendants_org']:,} first defendants and {tot['T29']['split']['plaintiffs_org']:,} first plaintiffs pass "
                f"the organization rule and are kept in admin records; " + NW("the rest are counted, never kept.", "of the rest, a first-listed defendant is kept only "
                "under the court rule (the section People the records name), in an admin record; the others are counted, never kept.") + f" {DI('fjc')}"]
    return out


def r01():
    _src = (["HUD's Multifamily Section 8 property and contract files and its inspection score files (dated 04/08/2026" + ("; its multifamily file of up to three inspections dated December 1, 2026" if H3 else '') + ')', 'the LIHTC database']
            + (['USAspending award records joined by contract number'] if HAS_USA else []) + PROFILE.SOURCES
            + ([('CFPB mortgage complaints and HMDA counts' if HAS_HMDA else 'CFPB mortgage complaints')] if HAS_CFPB else (['HMDA counts'] if HAS_HMDA else [])))
    out = ['# 01. The record', '',
           f"_Housing in {STNAME}, {PROFILE.EDITION}. " + ', '.join(_src) + ", " + WORDING.get('read_line', 'all read 2026-12-20') + ". Each count names its rule and its source; values stand side by side and carry no comparison._", '',
           '## Totals', '']
    out += [tline(t) for t in b.totals]
    _spine, _areas = PROFILE.r01_areas(C, G, DI)
    out += ['', '## Where each area of the housing system stands in this version', ''] + _spine + [
            f"- Overlay 1, HUD and tax credits: held (T01 to T16). {DI('mfprops')} {DI('lihtc')}"] + _areas + ['',
            "## HUD's published score: how it is shown", '',
            f"- HUD's published score is carried as HUD lists it, with its protocol and date, in field HUD_PUBLISHED_POINTS. It is never used to order, rank or color rows; tables are in ID order. {DI('mfinsp')} {DI('phinsp')}",
            f"- HUD's rule for the score: \"{qtext[LQ['24 CFR 5.711(i)']]['quote_text']}\" [Q:{S(LQ['24 CFR 5.711(i)'])}] [L:24 CFR 5.711(i)]",
            (f"- The file dated 04/08/2026 holds one inspection per property. HUD's multifamily file dated December 1, 2026 holds up to three, in its own section below; for public housing two "
             f"successive scores can't be compared. [G:{S(G['twosucc'])}]" if H3 else f"- The published file holds one inspection per property, so two successive scores can't be compared. [G:{S(G['twosucc'])}]"), '',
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
    if H3:   # 0.12.0
        out += H3.r01(G, F, DI, RI, S)
    out += r01_exclusions_courts()
    out += _hook('r01_more', lambda C, G, tot: [])(C, G, tot)   # 0.7.0: a profile's own section (Washington: King County land and owners)
    if NAMES_ON:   # 0.8.0: the section People the records name (a profile adds its own lines and tables)
        out += _hook('names_r01', NAMES.r01_section)(C, G)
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
            _who = 'HUD Inspector General' if qtext[q]['doc_id'] == b.doc_by_key['oig'] else next(d_['source_party'] for d_ in b.documents if d_['doc_id'] == qtext[q]['doc_id'])
            out.append(f"- {_who} ({qtext[q]['location']}): \"{qtext[q]['quote_text']}\" [Q:{S(q)}]")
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


def r04_exclusions_courts():
    """0.6.0: report 04's shared-detail rows for names matched to court defendants and to excluded firms (admin edition only)."""
    out = []
    if HAS_FJC:
        out.append(f"- {len(cm_rec)} exact organization names are shared by a HUD owner or agent and the first defendant of a 443 court record (T29). Rule: {NAME_RULE} "
                   f"Court side: {COURT_KEY_RULE} {DI('mfprops')} {DI('fjc')}")
    if HAS_SAM:
        out.append(f"- {len(exm_rec)} exact organization names are shared by a HUD owner or agent and a firm or special entity on SAM.gov's current exclusion list (T26). "
                   f"Rule: {NAME_RULE} {DI('mfprops')} {DI('sam')}")
    for n in sorted(cm_rec):
        f = b.rec_by_id[cm_rec[n]]['fields']
        out.append(f"- Name \"{n}\": HUD owner participant IDs {', '.join(f['hud_owner_participant_ids']) or 'none'}; agent participant IDs "
                   f"{', '.join(f['hud_agent_participant_ids']) or 'none'}; properties {', '.join(f['hud_property_ids'])}; court records "
                   + '; '.join(f"{c['district_name']} office {c['OFFICE']}" + (f" docket {c['DOCKET']}" if c['DOCKET'] else '') + f", filed {c['filed']}, "
                               + (f"ended {c['terminated']}, {c['disposition_words']}" + (f", judgment for {c['judgment_for']}" if c['judgment_for'] else '') if c['status'] == 'terminated' else 'pending')
                               for c in f['court_records'])
                   + f". Label: {NAMEONLY}. {RI(cm_rec[n])}")
    for n in sorted(exm_rec):
        f = b.rec_by_id[exm_rec[n]]['fields']
        out.append(f"- Name \"{n}\": HUD owner participant IDs {', '.join(f['hud_owner_participant_ids']) or 'none'}; agent participant IDs "
                   f"{', '.join(f['hud_agent_participant_ids']) or 'none'}; properties {', '.join(f['hud_property_ids'])}; SAM records "
                   + '; '.join(f"{x['sam_number']} ({x['excluding_agency']}, {x['exclusion_type']})" for x in f['sam_records']) + f". Label: {NAMEONLY}. {RI(exm_rec[n])}")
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
    out += r04_exclusions_courts()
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
NATIONAL_PARTIES = {'hud', 'huduser', 'usa', 'cfpb', 'ffiec', 'gsa', 'fjc'}
DATA_TYPES = ('hud_release_file', 'api_read', 'socrata_export', 'federal_release_file') + tuple(_hook('DATA_TYPES_MORE', ()))   # 0.7.0: a profile's own data file types


def syn_glance_060(TV, n):
    """0.6.0: the synopsis's core-number lines for T25 and T27."""
    out = []
    if 'T25' in TV:
        s = TV['T25']['split']
        who = (f"{n(s['firms'])} {plural(s['firms'], 'firm', 'firms')}" + (f", {n(s['special_entities'])} special {plural(s['special_entities'], 'entity', 'entities')}"
                                                                           if s['special_entities'] else '')
               + f" and {n(s['individuals'])} {plural(s['individuals'], 'individual', 'individuals')}")
        out.append(f"- {n(TV['T25']['value'])} {plural(TV['T25']['value'], 'exclusion', 'exclusions')} entered by HUD {'is' if TV['T25']['value'] == 1 else 'are'} on "
                   f"SAM.gov's current exclusion list with an address in {STNAME}: {who}" + NW(". Individuals are counted, never named.", ", each named by SAM Number as SAM.gov lists it.") + f" {DI('sam')}")
    if 'T27' in TV:
        out.append(f"- {n(TV['T27']['value'])} federal civil case {plural(TV['T27']['value'], 'record', 'records')} in {STNAME}'s federal district courts carry nature of "
                   f"suit 443, housing or public accommodation claims; {n(TV['T27']['split']['fha_section_cited'])} cite a Fair Housing Act section. {DI('fjc')}")
    return out


def syn_section_060(TV, FI, GI, n, _single):
    """0.6.0: the synopsis section 'Exclusions and federal court cases'. Public in both editions, so it rests on no admin-only finding and names no
    individual and no court party."""
    out = []
    if 'T26' in TV:
        t26 = TV['T26']
        out.append(f"- On the federal money side, none of the {n(t26['of'])} recipient UEIs on the award records for {STNAME} properties is on SAM.gov's current "
                   f"exclusion list. {n(t26['split']['awards_without_uei'])} of the {n(t26['split']['award_records'])} award records carry no UEI and could not be "
                   f"checked, and exclusions that have ended are not in the list. {DI('usa')} {DI('sam')} {GI('exended')}")
    if 'f9' in F and not _single('f9'):
        nf = len(ex_rec)
        out.append(f"- The {n(nf)} {plural(nf, 'firm', 'firms')} HUD excluded with a {STNAME} address {'is' if nf == 1 else 'are'} named in the finding with "
                   f"{'its' if nf == 1 else 'their'} exclusion types and dates, as SAM lists them. The state is the address on the exclusion record, not where any "
                   f"conduct took place. {FI('f9')}")
    if 'T27' in TV:
        t27, t28 = TV['T27'], TV['T28']
        jf = t28['split']['judgment_for']
        out.append(f"- Of the {n(t27['value'])} nature-of-suit 443 case records (housing or public accommodation), {n(t28['value'])} have ended and "
                   f"{n(t27['split']['pending'])} {'is' if t27['split']['pending'] == 1 else 'are'} pending. {n(t28['split']['settled_13'])} were dismissed as settled "
                   f"and {n(t28['split']['consent_judgment_5'])} ended in a consent judgment; judgments of every kind were for the plaintiff in "
                   f"{n(jf.get('plaintiff', 0))}, for the defendant in {n(jf.get('defendant', 0))} and for both in {n(jf.get('both', 0))}. A filing is an allegation, "
                   f"and a settlement is not an admission. " + (FI('f10') if 'f10' in F and not _single('f10') else DI('fjc')))
        if 'f11' in F and not _single('f11'):
            out.append(f"- The United States brought {n(t27['split']['us_plaintiff'])} of them; each is listed with its docket, dates and outcome. {FI('f11')}")
    if HAS_SAM != HAS_FJC:   # 0.6.1: name the input that was not read
        out.append(f"- {G_NOT_READ_LINE()}")
    return out


def r00():
    TV = {t['id']: t for t in b.totals}
    FI = lambda k: f"[F:{S(F[k])}]"
    GI = lambda k: f"[G:{S(G[k])}]"
    n = lambda v: f'{v:,}'
    fed = [k for k, f, dt, party in DOCS if dt in DATA_TYPES and party in NATIONAL_PARTIES]
    stn = [k for k, f, dt, party in DOCS if dt in DATA_TYPES and party not in NATIONAL_PARTIES]
    lawd = [k for k, f, dt, party in DOCS if dt not in DATA_TYPES and party != 'lane' and 'dictionary' not in dt and not dt.endswith('_zip')
            and dt not in _hook('OTHER_DOC_TYPES', ())]   # 0.7.0: a source's own terms page is neither data nor law
    reads = sorted(M[f]['retrieved'] for k, f, dt, party in DOCS if dt in DATA_TYPES)
    SY = PROFILE.synopsis(C, TV, DI, FI, GI)
    t01, t02, t03 = TV['T01']['value'], TV['T02']['value'], TV['T03']['value']
    o, a, t09 = TV['T04']['value'], TV['T05']['value'], TV['T09']['value']
    agencies = (['HUD'] + (['USAspending'] if HAS_USA else []) + (['the CFPB'] if HAS_CFPB else []) + (['the FFIEC for home loan data'] if HAS_HMDA else [])
                + (["SAM.gov's exclusion list"] if HAS_SAM else []) + (['the Federal Judicial Center'] if HAS_FJC else []))
    andj = lambda xs: xs[0] if len(xs) == 1 else ', '.join(xs[:-1]) + ' and ' + xs[-1]
    held = ["HUD's published inspection scores"] + (['the federal awards tied to their contracts'] if HAS_USA else []) + [f"{STNAME}'s federal tax-credit housing projects"] + SY['scope']
    out = [f'# {STNAME} housing: what public records show', '',
           '_A plain-language summary of this bundle. Every line ends with the code of the record, document, finding or gap it rests on; the readable editions print the codes small and grey._', '',
           '## Scope', '',
           f"- The {n(t01)} {STNAME} rental properties that hold a HUD rent assistance contract ({n(t02)} homes), and who owns and manages each one as HUD lists them. "
           f"Beside them: {andj(held)}" + ('; and federal mortgage complaint and home loan counts' if HAS_CFPB and HAS_HMDA else '') + f". {DI('mfprops')} {DI('lihtc')}", '',
           '## Sources', '',
           f"- {len(fed)} public data files from federal agencies ({andj(agencies)})"
           + (f" and {len(stn)} from {WORDING.get('offices', STNAME + ' state and city offices')}" if stn else '') + (f", read on {reads[0]}" if reads[0] == reads[-1] else f", read from {reads[0]} to {reads[-1]}")
           + f", with {len(lawd)} law and oversight texts. "
           f"Each is listed with its fingerprint in report 04. {DI('manifest')}", '',
           '## Method', '',
           f"- Records are set side by side only on official IDs: HUD's property ID, HUD's owner and management agent IDs, and HUD contract numbers. {DI('mfprops')} {DI('mfcons')}",
           f"- Nothing here is a score or ranking of our own. HUD's inspection number appears only as \"HUD's published score\", as HUD prints it, and never orders a list. {DI('mfinsp')}",
           f"- Two records that share only a name or an address are not treated as the same owner or property: they stay out of the public totals and are shown, labeled, in the admin edition. "
           + (GI('uei') if 'uei' in G else f"{DI('mfprops')} {DI('lihtc')}"),   # the UEI gap exists only with a USAspending pull (code review on PR 161)
           f"- A source that could not be reached is listed as missing, never counted as zero. Tenants, applicants and people who complained are never named. {GI('parcels')}"]
    if HAS_SAM or HAS_FJC:   # 0.6.0
        out.append('- ' + ' '.join((['The exclusion check uses the federal Unique Entity ID (UEI) on each award record.'] if HAS_SAM else [])   # 0.6.1: each sentence only when its input was read
                                   + (['Court records carry no business ID, so a court party is compared with HUD owners and agents by name only, as shared detail '
                                       'shown in the admin edition.'] if HAS_FJC else []))
                   + ' ' + ' '.join(DI(k) for k in ('sam', 'fjc') if k in b.doc_by_key))
    out += SY.get('method', [])   # 0.7.0: a profile's own method lines (Washington: the county's parcel and sale IDs)
    out += ['',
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
    out += syn_glance_060(TV, n)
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
            (f"- HUD's published files dated April 8, 2026 hold one inspection per property, the latest: " if H3 else "- HUD's published files hold one inspection per property, the latest: ") + f"{n(TV['T07']['value'])} {STNAME} multifamily inspections and {n(TV['T10']['value'])} public housing "
            f"inspections. What the inspectors found behind each score is not published. {DI('mfinsp')} {DI('phinsp')} {GI('defic')}"] + (H3.synopsis(F, DI, FI, GI, n, _single) if H3 else [])
    # 0.5.0: the table follows the same rule as the lines above. When the score-59 finding rests on a single record it is admin-only, so its
    # property or development is not listed here either (the v1 slices listed it: found by the national v2 grading, 2026-12-20); a table with
    # no rows is not printed
    _f5_admin = _single('f5')
    rows = {}
    for pid in sorted(set(L30) | (set() if _f5_admin else set(at59)), key=str):
        r, rid = mf_insp[pid][0]
        own, agt, cites = 'not on the rent assistance property file, so HUD lists no owner here', 'not listed', RI(rid)
        if pid in owner_rec:
            fo = b.rec_by_id[owner_rec[pid]]['fields']
            on = fo['owner_organization_name'] or fo['owner_individual_full_name']
            own = f"{on} ({fo['owner_participant_id']}; {n(len(own_props[fo['owner_participant_id']]))})"
            cites = f"{RI(rid)} {RI(owner_rec[pid])}"
        elif pid in none_listed['owner']:   # 0.9.0
            own = 'HUD lists no owner'
        if pid in agent_rec:
            fa = b.rec_by_id[agent_rec[pid]]['fields']
            an = fa['mgmt_agent_org_name'] or fa['mgmt_agent_full_name']
            agt = f"{an} ({fa['mgmt_agent_participant_id']}; {n(len(agt_props[fa['mgmt_agent_participant_id']]))})"
            cites += ' ' + RI(agent_rec[pid])
        elif pid in none_listed['agent']:   # 0.9.0
            agt = 'HUD lists no management agent'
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
            f"- What HUD does not list: who stands behind each owner company, and what the same owners hold outside HUD programs. "
            f"{WORDING.get('syn_land_records', 'County land records would show that; they were not reached.')} {GI('parcels')}"]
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
    for _t, _ls in SY.get('more_sections', []):   # 0.7.0: a profile's further sections (Washington: King County land and owners)
        out += ['', f'## {k}. {_t}', ''] + _ls
        k += 1
    _sx = syn_section_060(TV, FI, GI, n, _single)
    if _sx:
        out += ['', f"## {k}. " + ('Exclusions and federal court cases' if HAS_SAM and HAS_FJC else 'Federal exclusions' if HAS_SAM else 'Federal court cases'), ''] + _sx
        k += 1
    if NAMES_ON:   # 0.8.0: public in both editions; it names no person and states no number of an admin-only item
        _t, _ls = _hook('names_synopsis', lambda C, TV, DI, FI, GI: NAMES.synopsis_section(C, TV, DI, GI))(C, TV, DI, FI, GI)
        out += ['', f'## {k}. {_t}', ''] + _ls
        k += 1
    if 'f8' in F:
        mv = [f for f in b.findings if f['finding_id'] == F['f8']][0]['values']
        out += ['', f'## {k}. Mortgages and home loans', '',
                f"- Counts only: {n(mv['cfpb_complaints'])} CFPB mortgage complaints about {STNAME}" + (f" and {MX['phrase']}" if MX else '')
                + f"; HMDA lists {n(mv['hmda_2025_records'])} home loan applications for 2025, {n(mv['hmda_2025_denied'])} of them denied. No rate is computed and no lender is listed by count. {FI('f8')}"]
    out += ['', '## What public files cannot show', '']
    for gk in [g_ for g_ in ('defic', 'dec') + (('histref', 'twosucc') if H3 else ()) + ('unitded',) if g_ in G] + SY['gaps'] + [x for x in ('pull_usa', 'pull_cfpb', 'pull_hmda') if x in G] + [x for x in ('exended', 'amounts', 'statecourt') if x in G] + [x for x in ('officers', 'nomatch') if x in G]:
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
    if r['stream'] in ('owner_recipient_name_match', 'hud_court_name_match', 'hud_excluded_name_match'):   # 0.6.0: the two new match streams
        f = r['fields']
        return [('exact_name_text', f['name_text'], PE(p), f['name_text']) for p in f['hud_property_ids']]
    return []


def agent_links(r):
    if r['record_id'] in AGENT_REC_IDS:
        f = r['fields']
        return [('hud_mgmt_agent_participant_id', f['mgmt_agent_participant_id'], PE(f['property_id']), f['mgmt_agent_org_name'] or f['mgmt_agent_full_name'], 'official_id', None)]
    return []


ADDRESS_LINK_STREAMS = {'lihtc_hud_address_match'} | set(PROFILE.ADDRESS_STREAMS) | set(ADDRESS_STREAMS_MORE)   # 0.9.0: the streams behind the shared_address rows


def address_links(r):
    if r['stream'] in ('lihtc_hud_address_match',) + PROFILE.ADDRESS_STREAMS:
        f = r['fields']
        return [('exact_address_text', f['address_text'] + ', ' + f['city_text'], PE(p), f['address_text'] + ', ' + f['city_text'], NAMEONLY, 'address_only') for p in f['hud_property_ids']]
    if r['stream'] in ADDRESS_STREAMS_MORE:   # 0.7.0: matched by street text + ZIP (the county's complex address carries no city)
        f = r['fields']
        return [('exact_address_text', f['address_text'] + ', ' + f['zip_text'], PE(p), f['address_text'] + ', ' + f['zip_text'], NAMEONLY, 'address_only') for p in f['hud_property_ids']]
    return []


roster = sorted(PE(p) for p in st_pids)
pops = {'management_agent': {'population_total': len(roster), 'population_unit': 'properties (HUD property_id) on the Section 8 property file (T01)'},
        'shared_address': {'population_total': len(roster), 'population_unit': 'properties (HUD property_id) on the Section 8 property file (T01)'}}
_xsp, _xlab = _hook('spines_more', lambda C: ([], ''))(C)   # 0.10.0: a spine whose rows rest on two details, not on an official ID
for _x in _xsp:
    pops[_x['spine_id']] = {'population_total': len(roster), 'population_unit': 'properties (HUD property_id) on the Section 8 property file (T01)'}
slim_ents = [e for e in b.entities.values() if not e['entity_id'].startswith(('cfpb_complaint:', 'fjc_443_record:', 'court_party_org_name:') + PROFILE.SLIM_EXCLUDE)]
parts = slice_parts(b.name, len(roster), 'properties (HUD property_id) on the Section 8 property file (T01)', b.records, b.findings, b.quotes, slim_ents, [],
                    name_only=name_only, owner_links=owner_links, populations=pops, domain='housing', jurisdiction=ST,
                    extra_spines=[{'spine_id': 'management_agent', 'links': agent_links}, {'spine_id': 'shared_address', 'links': address_links}] + _xsp,
                    extra_index={'facility_entity_ids': roster, 'totals': [{'id': t['id'], 'value': t['value']} for t in b.totals],
                                 'entities_note': 'Complaint, registration and code-record entities (one per row) are left out of this list to keep it small; their records are in data/records.json.'
                                                  + (' So are court case records and court party names (0.6.0).' if HAS_FJC else '')
                                                  + _hook('ENTITIES_NOTE_MORE', '')})
for _x in _xsp:   # slice_parts counts every public row as an official ID row; these are not
    _sp = parts['data/slim_index.json']['spines'][_x['spine_id']]
    _sp.update({'official_id_rows': 0, 'two_detail_rows': _sp['rows'], 'label_text': _xlab})
# A finding labeled shared_detail_not_identity rests on address text alone: admin, reason name_only (Alexander's rule of 2026-12-19 09:21 UTC)
for f in b.findings:
    if f.get('label') == NAMEONLY:
        f.update({'visibility': 'admin', 'visibility_reason': 'name_only'})
for x in parts['data/slim_index.json']['findings']:
    src = [f for f in b.findings if f['finding_id'] == x['finding_id']][0]
    x.update({'visibility': src['visibility'], 'visibility_reason': src['visibility_reason']})
_vr = parts['data/slim_index.json']['visibility']
assert _vr['rule'].count('name_only, ocr_only') == 1
_vr['rule'] = _vr['rule'].replace('name_only, ocr_only', 'name_only, address_only, ocr_only')   # 0.9.0
_c = lambda rows: {'public': sum(1 for r in rows if r['visibility'] == 'public'), 'admin': sum(1 for r in rows if r['visibility'] == 'admin')}
parts['data/slim_index.json']['visibility']['findings'] = _c(b.findings)
# shared-detail records are admin wherever they are listed (their spine rows are admin through name_only)
for r in b.records:
    if r.get('label') == NAMEONLY:
        r['visibility'], r['visibility_reason'] = 'admin', ('address_only' if r['stream'] in ADDRESS_LINK_STREAMS | set(_hook('ADDRESS_LABELED_STREAMS', ())) else 'name_only')

# ── the vectors side by side (0.5.0): sealed data/cross_vector.json ───────
PROP_STREAMS = {'hud_mf_inspection', HIST3.STREAM, 'hud_mf_contract', 'usaspending_transaction', 'hud_owner_participant', 'hud_mgmt_agent_participant', 'usaspending_award',
                'lihtc_hud_address_match', 'hud_court_name_match', 'hud_excluded_name_match'} | set(PROFILE.ADDRESS_STREAMS) | set(ADDRESS_STREAMS_MORE) | set(_hook('PROP_STREAMS_MORE', ()))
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
GRID = [fid for fid in F.values() if fdef[fid]['definition_id'] not in _hook('NOPROP_MORE', {}) and any(b.rec_by_id[r]['stream'] in PROP_STREAMS | {'hud_ph_inspection'} for r in fdef[fid]['record_ids'])]
OUTSIDE = [fid for fid in F.values() if fid not in GRID and fdef[fid]['record_ids']]
FSET = {fid: fprops(fid) for fid in GRID}
NOPROP = {'export.housing.mh_landlord_complaints_without_community_registry': 'the manufactured-home complaints',
          'export.housing.mortgage_complaints_and_lending_counts': 'the mortgage counts'}
# 0.6.0: the exclusion and court findings carry no HUD property ID either; they get their own not-shown line, so the line above stays as it was
NOPROP_060 = {'export.housing.hud_excluded_firms_on_exclusion_list': 'excluded firms (SAM records carry no HUD property ID)',
              'export.housing.federal_443_civil_rights_cases': 'federal 443 court records (court records carry no HUD property ID)',
              'export.housing.federal_443_cases_brought_by_united_states': 'federal 443 court records brought by the United States (no HUD property ID)'}
NOPROP_MORE = _hook('NOPROP_MORE', {})   # 0.7.0: a profile's findings that carry no HUD property ID (Washington: the King County findings)
if any(fdef[f]['definition_id'] not in NOPROP and fdef[f]['definition_id'] not in NOPROP_060 and fdef[f]['definition_id'] not in NOPROP_MORE for f in OUTSIDE):
    raise BuildError('a finding with no property in its records has no phrase for the not-shown list: ' + str([fdef[f]['definition_id'] for f in OUTSIDE]))
_np = [NOPROP[fdef[f]['definition_id']] for f in OUTSIDE if fdef[f]['definition_id'] in NOPROP]
_np6 = [NOPROP_060[fdef[f]['definition_id']] for f in OUTSIDE if fdef[f]['definition_id'] in NOPROP_060]
CV_NOT_SHOWN = ['cause: two records side by side do not show that one led to the other',
                'overlap: findings share properties, so the boxes of the grid are not independent of each other',
                'shared detail: an address or name match is not proof that two records are the same property or the same owner',
                'outside HUD: properties outside HUD programs, and parcels, are not in this view']
if _np:
    # both phrases are plural nouns ("the mortgage counts"), so the verb is plural whether one or two are named (corrected before
    # the national v2 run; Washington names both, so its text is unchanged)
    CV_NOT_SHOWN.append('no property: ' + ' and '.join(_np) + ' carry no HUD property ID, so they sit outside the grid')
if _np6:
    CV_NOT_SHOWN.append('no property: ' + (', '.join(_np6[:-1]) + ' and ' + _np6[-1] if len(_np6) > 1 else _np6[0]) + ' sit outside the grid')
_np7 = list(dict.fromkeys(NOPROP_MORE[fdef[f]['definition_id']] for f in OUTSIDE if fdef[f]['definition_id'] in NOPROP_MORE))   # each phrase once, in finding order
if _np7:
    CV_NOT_SHOWN.append('no property: ' + (', '.join(_np7[:-1]) + ' and ' + _np7[-1] if len(_np7) > 1 else _np7[0]) + ' sit outside the grid')
CV_NOT_SHOWN += _hook('CV_NOT_SHOWN_MORE', [])   # 0.10.0
_vid = lambda s_: hashlib.sha256(s_.encode('utf-8')).hexdigest()
cross = [{'view_id': _vid('view|not_shown'), 'view': 'not_shown', 'not_shown': CV_NOT_SHOWN,
          'vectors': ['contracts', 'inspection', 'ownership', 'management', 'money'] + ['shared detail (address, not identity)']
                     + (['exclusions'] if HAS_SAM else []) + (['shared detail (name, not identity)'] if HAS_SAM or HAS_FJC else []) + _hook('VECTORS_MORE', []),
          'findings_touching_no_property': [fdef[f]['definition_id'] for f in OUTSIDE], 'layer': 'L4'}]


def cv_cell(vector, field, value, rids, blank, admin=False):
    rids = sorted(set(rids))
    return {'vector': vector, 'field': field, 'value': value if rids else None, 'record_ids': rids, 'blank_reason': '' if rids else blank,
            'visibility': 'admin' if admin else 'public'}


# ── 0.6.0: three cells per property for exclusions and court names ────────
_p_exm, _p_cm = collections.defaultdict(list), collections.defaultdict(list)
for _n, _rid in exm_rec.items():
    for _p in b.rec_by_id[_rid]['fields']['hud_property_ids']:
        _p_exm[_p].append(_rid)
for _n, _rid in cm_rec.items():
    for _p in b.rec_by_id[_rid]['fields']['hud_property_ids']:
        _p_cm[_p].append(_rid)


def cv_cells_060(pid, aws):
    """The exclusions cell (recipient UEIs on the property's own award records) and the two name cells (shared detail, admin only)."""
    out = []
    if HAS_SAM:
        _wu = [aw_by_id[a] for a in aws if b.rec_by_id[aw_by_id[a]]['fields']['Recipient UEI']]
        _us = {b.rec_by_id[r]['fields']['Recipient UEI'] for r in _wu}
        _bl = ('no award record whose Award ID begins with one of its contract numbers in the FY2025 search window' if not aws else
               'its award records carry no recipient UEI')
        out.append(cv_cell('exclusions', "recipient UEIs on its award records found on SAM.gov's current exclusion list, of the UEIs checked",
                           f'{len(_us & ueis_on)} of {len(_us)}', _wu, _bl))
        _ex = _p_exm.get(pid, [])
        out.append(cv_cell('shared detail (name, not identity)',
                           "excluded firms or special entities whose name equals the owner's or agent's organization name (SAM Number)",
                           sorted({s['sam_number'] for r in _ex for s in b.rec_by_id[r]['fields']['sam_records']}), _ex,
                           "no excluded firm or special entity whose name equals the owner's or agent's organization name", admin=True))
    else:
        out.append(cv_cell('exclusions', "recipient UEIs on its award records found on SAM.gov's current exclusion list, of the UEIs checked", None, [],
                           f'not checked for {ST}: the SAM.gov exclusion extract is not among this bundle\'s inputs'))
    if HAS_FJC:
        _cm = _p_cm.get(pid, [])
        out.append(cv_cell('shared detail (name, not identity)',
                           "nature-of-suit 443 court records whose first defendant's name equals the owner's or agent's organization name (FJC row IDs)",
                           sorted({c['fjc_row_id'] for r in _cm for c in b.rec_by_id[r]['fields']['court_records']}), _cm,
                           (f"no nature-of-suit 443 record whose first defendant's name equals the owner's or agent's organization name" if fjc_rows else
                            f"no nature-of-suit 443 record in {ST}'s federal districts in the court file"), admin=True))
    return out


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
        *([H3.cell(pid, cv_cell)] if H3 else []),
        cv_cell('ownership', 'owner participant ID and name, as HUD lists them',
                (fo['owner_participant_id'] + ' ' + (fo['owner_organization_name'] or fo['owner_individual_full_name'])) if fo else None,
                [owner_rec[pid]] if fo else [],
                'HUD lists no owner for this property (it writes participant ID 0)' if pid in none_listed['owner'] else 'no owner participant ID on the property row'),
        cv_cell('management', 'management agent participant ID and name, as HUD lists them',
                (fa['mgmt_agent_participant_id'] + ' ' + (fa['mgmt_agent_org_name'] or fa['mgmt_agent_full_name'])) if fa else None,
                [agent_rec[pid]] if fa else [],
                'HUD lists no management agent for this property (it writes participant ID 0)' if pid in none_listed['agent'] else 'no management agent participant ID on the property row'),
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
    cells += cv_cells_060(pid, aws)
    cells += _hook('cv_cells_more', lambda C, pid, cv_cell: [])(C, pid, cv_cell)   # 0.7.0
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


def gz(text):   # 0.9.0: no file name and mtime 0, so the same content always gives the same bytes
    out = io.BytesIO()
    with gzip.GzipFile(filename='', mode='wb', compresslevel=9, fileobj=out, mtime=0) as g:
        g.write(text.encode('utf-8'))
    return out.getvalue()


_six = parts['data/slim_index.json']
parts['data/explorer_index.json.gz'] = gz(json.dumps({
    **{k: _six.get(k) for k in ('facility_total', 'facility_unit', 'facility_entity_ids', 'spines', 'domain', 'jurisdiction')},
    'entities': [[e['entity_id'], e['name_as_listed']] for e in _six['entities']],
    'rows': [[x[k] for k in ('spine_id', 'key_system', 'key_value', 'entity_id', 'visibility', 'label', 'name_as_listed', 'record_id')] for x in parts['data/spine.json']],
}, sort_keys=True, ensure_ascii=False, separators=(',', ':')) + '\n')
parts['data/records_spine.json.gz'] = gz(canon(parts['data/records_spine.json']))

_prof = {'file': os.path.basename(PROFILE.__file__), 'sha256': hashlib.sha256(open(PROFILE.__file__, 'rb').read()).hexdigest()} if PROFILE is not GenericProfile else \
        {'file': None, 'note': f'no profile for {ST}: national files only; state and city pieces are gaps'}
res = b.write(OUT, reports, {'state_profile': _prof, **({'supersedes': PROFILE.SUPERSEDES} if getattr(PROFILE, 'SUPERSEDES', None) else {}),
                             'record_streams': dict(sorted(collections.Counter(r['stream'] for r in b.records).items())),
                             'fuzzy_award_rows_dropped': aw_fuzzy,
                             'exact_name_rule': NAME_RULE, 'exact_address_rule': ADDR_RULE,
                             **({'court_name_key_rule': COURT_KEY_RULE, 'court_organization_rule': ORG_RULE} if HAS_FJC else {}),
                             **_hook('manifest_more', lambda C: {})(C),   # 0.7.0: a profile's own rules (Washington: the county rules)
                             **(H3.manifest() if H3 else {}),   # 0.12.0
                             **(_hook('names_manifest', NAMES.manifest_block)(C) if NAMES_ON else {}),   # 0.8.0: the names layer's rules and streams
                             'slice_note': 'Explorer files from export-format/tools/slice_parts.py (shared with every slice): data/slim_index.json (domain housing, '
                                           f'jurisdiction {ST}, facility_entity_ids = the {len(st_pids)} HUD properties), data/spine.json (ownership by HUD owner participant ID; management_agent by HUD agent '
                                           'participant ID; shared_address and exact-name rows admin, labeled shared_detail_not_identity), data/records_spine.json. The two .json.gz files are the compact cut of the same rows and records.'},
              extra_files={k: v for k, v in parts.items()})
meta_p = os.path.join(OUT, 'export_meta.json')
meta = json.load(open(meta_p))
meta['built_by'] = 'Claude (housing lane)'
open(meta_p, 'w').write(json.dumps(meta, sort_keys=True, ensure_ascii=False, indent=1) + '\n')
print(json.dumps(res, indent=1))
