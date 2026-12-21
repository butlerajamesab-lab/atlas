"""Independent recount for the housing names layer in every jurisdiction's federal slice (v1): the screen list.
Reads only raw files; shares no code with the builder. No name is ever written to the output: counts only.

Why: Alexander, 2026-12-20 03:23 UTC: what is done for Washington is done for every state. The names layer's three national parts (the
individuals HUD lists as or beside an owner or a management agent, the individuals HUD excluded, the first-listed defendants in Fair
Housing Act cases the United States brought) are already counted for every state by names/recount_names_v2.py (by_state blocks; the
national key reads them there). What that recount holds for Washington only is the screen list. This file counts it for every
jurisdiction, by the rule of the Washington key v0.8 (screen_v0_8), so that each slice's key can say what its screen list holds and how
many of its strings also sit inside a name the slice carries.

Usage: python3 -I recount_names_us_v1.py <mf_props_xlsx> <sam_exclusions_zip> <fjc_443_tsv> <out_json>

The screen list of a slice (a slice carries no Attorney General complaints, so it has the court half only): every first-listed court party
name (plaintiff or defendant) on the jurisdiction's nature-of-suit-443 rows that the court organization rule refuses, of 2 or more tokens
and 8 or more characters, lower case, less the name keys of the first-listed defendants the court rule names. (A refused form that is part
of an organization or place name another record of the bundle carries may be left off the list given to the shared name check; that reading
needs the bundle and is the grader's, not this recount's.)

For each jurisdiction it also counts the strings of that list that occur inside a name one of the slice's three names sources publishes
(case ignored, runs of spaces read as one): as whole words, or only as part of a longer word, by source and by the side the string came from.
"""
import collections, csv, hashlib, io, json, re, sys, zipfile
from python_calamine import CalamineWorkbook

PROPS, SAMZ, FJC, OUT = sys.argv[1:5]
srt = lambda c: dict(sorted(c.items()))
norm = lambda v: ' '.join((v or '').lower().split())
txt = lambda v: ' '.join(str(v).split()) if v is not None and str(v).strip() else ''


def name_key(s):
    """The bundle's exact-name rule: upper case; initials like A.B. joined; periods and commas to spaces; spaces collapsed."""
    s = (s or '').strip().upper()
    s = re.sub(r'\b([A-Z])\.(?=[A-Z]\.)', r'\1', s)
    s = s.replace('.', ' ').replace(',', ' ')
    return ' '.join(s.split())


# the FJC codebook's district codes (the same table as names/recount_names_v2.py)
DIST = {'00':'ME','01':'MA','02':'NH','03':'RI','04':'PR','05':'CT','06':'NY','07':'NY','08':'NY','09':'NY','10':'VT','11':'DE','12':'NJ',
 '13':'PA','14':'PA','15':'PA','16':'MD','17':'NC','18':'NC','19':'NC','20':'SC','22':'VA','23':'VA','24':'WV','25':'WV','26':'AL','27':'AL',
 '28':'AL','29':'FL','3A':'FL','3C':'FL','3E':'GA','3G':'GA','3J':'GA','3L':'LA','3N':'LA','36':'LA','37':'MS','38':'MS','39':'TX','40':'TX',
 '41':'TX','42':'TX','43':'KY','44':'KY','45':'MI','46':'MI','47':'OH','48':'OH','49':'TN','50':'TN','51':'TN','52':'IL','53':'IL','54':'IL',
 '55':'IN','56':'IN','57':'WI','58':'WI','60':'AR','61':'AR','62':'IA','63':'IA','64':'MN','65':'MO','66':'MO','67':'NE','68':'ND','69':'SD',
 '7-':'AK','70':'AZ','71':'CA','72':'CA','73':'CA','74':'CA','75':'HI','76':'ID','77':'MT','78':'NV','79':'OR','80':'WA','81':'WA','82':'CO',
 '83':'KS','84':'NM','85':'OK','86':'OK','87':'OK','88':'UT','89':'WY','90':'DC','91':'VI','93':'GU','94':'MP'}
ORG_WORDS = set('''LLC INC INCORPORATED CORP CORPORATION COMPANY COMPANIES LP LLP LLLP LTD LIMITED PLLC ASSN ASSOC ASSOCIATES ASSOCIATION AUTH AUTHORITY
TRUST PARTNERS PARTNERSHIP APARTMENTS APARTMENT APTS PROPERTIES PROPERTY MANAGEMENT MGMT MGT HOUSING REALTY REALTORS HOMES CONDOMINIUM CONDOMINIUMS
CONDO CONDOS HOA HOMEOWNERS HOMEOWNER COUNCIL CENTER CENTERS SERVICES SERVICE SERV GROUP HOLDINGS INVESTMENTS INVESTMENT INVESTORS ENTERPRISES
ENTERPRISE DEVELOPMENT DEVELOPERS BUILDERS CONSTRUCTION COMMUNITIES COMMUNITY RESIDENTIAL BANCORP MORTGAGE FINANCIAL INSURANCE MUTUAL UNIVERSITY
COLLEGE SCHOOL SCHOOLS DISTRICT HOSPITAL MOTEL HOTEL RESORT CASINO CLUB RESTAURANT STORES FOUNDATION SOCIETY AGENCY DEPARTMENT DEPT COMMISSION BOARD
OFFICE CITY COUNTY STATE TOWN TOWNSHIP BOROUGH COMMONWEALTH GOVERNMENT USA HUD TOWERS GARDENS'''.split())
court_key = lambda s: re.sub(r'(^| )(ET AL|ETAL)( .*)?$', '', name_key(s)).strip()


def court_org(s):
    """Key v0.5's court organization rule, restated."""
    t = re.sub(r'[^A-Z0-9&]', ' ', court_key(s)).split()
    if not t:
        return False
    j = ' '.join(t)
    if j in {'US', 'U S', 'U S A', 'USA'} or 'UNITED STATES' in j or 'REAL ESTATE' in j or any(w in ORG_WORDS for w in t):
        return True
    return len(t[-1]) >= 5 and any(w.startswith(t[-1]) and w != t[-1] for w in ORG_WORDS)


def reads_united_states(s):
    j = ' '.join(re.sub(r'[^A-Z0-9&]', ' ', court_key(s)).split())
    return j in {'US', 'U S', 'U S A', 'USA'} or j.startswith('USA ') or j.startswith('U S A ') or 'UNITED STATES' in j


# ── the court file, by jurisdiction ──
fields = collections.defaultdict(collections.Counter)          # st -> refused first-listed fields, by side and length
keys = collections.defaultdict(lambda: collections.defaultdict(set))   # st -> name key (lower) -> sides
named_def = collections.defaultdict(set)                       # st -> first-listed defendants the court rule names, as filed
lines = open(FJC, encoding='utf-8', newline='').read().split('\n')
H = lines[0].rstrip('\r').split('\t')
for ln in lines[1:]:
    raw = ln.rstrip('\r')
    if not raw:
        continue
    p = raw.split('\t')
    if len(p) != len(H):
        p = next(csv.reader([raw], delimiter='\t', quotechar='"'))
    r = dict(zip(H, p))
    st = DIST[r['DISTRICT']]
    for side, v in (('plaintiff', r['PLT']), ('defendant', r['DEF'])):
        k = court_key(v)
        if k and not court_org(v):
            long_ = len(k.split()) >= 2 and len(k) >= 8
            fields[st][f"{side}_{'of_2_or_more_tokens_and_8_or_more_characters' if long_ else 'shorter'}"] += 1
            if long_:
                keys[st][k.lower()].add(side)
    d = r['DEF']
    if d.strip() and not court_org(d) and r['JURIS'] == '1' and reads_united_states(r['PLT']) and r['SECTION'].strip().isdigit() and 3601 <= int(r['SECTION']) <= 3631:
        named_def[st].add(d)

# ── the slice's other two names sources, by state ──
rows = CalamineWorkbook.from_path(PROPS).get_sheet_by_index(0).to_python()
hdr = [str(x).strip() for x in rows[0]]
hud = collections.defaultdict(set)
for r in rows[1:]:
    p = dict(zip(hdr, r))
    for full in ('owner_individual_full_name', 'mgmt_agent_full_name'):
        if txt(p.get(full)):
            hud[txt(p.get('state_code'))].add(txt(p.get(full)))
zf = zipfile.ZipFile(SAMZ)
MARK = re.compile(r'\b(tenants?|residents?|section\s*8|vouchers?|public housing|assisted household|program participants?|applicants?|assistance recipients?|'
                  r'recipients? of (housing )?assistance|beneficiar(y|ies))\b', re.I)
own_text = lambda r: ' '.join((r.get(c) or '') for c in ('Additional Comments', 'Cross-Reference', 'Exclusion Type', 'Exclusion Program'))
sam = collections.defaultdict(set)
for r in csv.DictReader(io.TextIOWrapper(zf.open(zf.namelist()[0]), encoding='utf-8', errors='replace', newline='')):
    if r['Excluding Agency'] == 'HUD' and r['Classification'] == 'Individual' and not MARK.search(own_text(r)):
        sam[r['State / Province']] |= {' '.join(v for v in (r['Name'], r['Prefix'], r['First'], r['Middle'], r['Last'], r['Suffix']) if v.strip()),
                                       f"{r['First']} {r['Last']}", f"{r['Last']} {r['First']}"}

wb = lambda n, t: n in t and re.search(r'(?<![a-z])' + re.escape(n) + r'(?![a-z])', t) is not None
by_state = {}
for st in sorted(set(DIST.values())):
    src = {'hud_individuals': {norm(v) for v in hud.get(st, ()) if norm(v)}, 'sam_hud_excluded_individuals': {norm(v) for v in sam.get(st, ()) if norm(v)},
           'federal_court_named_defendants': {norm(v) for v in named_def.get(st, ()) if norm(v)}}
    named_keys = {court_key(v).lower() for v in named_def.get(st, ())}
    screen = sorted(set(keys[st]) - named_keys)
    whole, part, by_src = set(), set(), {}
    for s_, vals in src.items():
        w = {n for n in screen if any(wb(n, v) for v in vals)}
        a = {n for n in screen if any(n in v for v in vals)}
        whole |= w; part |= a - w
        by_src[s_] = {'as_whole_words': len(w), 'only_inside_a_longer_word': len(a - w)}
    part -= whole
    side_of = lambda ns_: {sd: sum(1 for n in ns_ if sd in keys[st][n]) for sd in ('plaintiff', 'defendant')}
    by_state[st] = {'refused_first_listed_fields': srt(fields[st]), 'distinct_names_of_2_or_more_tokens_and_8_or_more_characters': len(keys[st]),
                    'of_which_first_listed_defendants_the_court_rule_names': len(set(keys[st]) & named_keys), 'named_defendant_name_keys': len(named_keys),
                    'strings': len(screen), 'inside_a_name': len(whole | part), 'as_whole_words': len(whole), 'only_inside_a_longer_word': len(part),
                    'inside_a_name_by_side': side_of(whole | part), 'as_whole_words_by_side': side_of(whole), 'by_source': by_src}
sha = lambda path: hashlib.sha256(open(path, 'rb').read()).hexdigest()
out = {'recount': 'housing names layer, every jurisdiction, v1: the screen list', 'sources': {'hud_mf_properties': sha(PROPS), 'sam_exclusions_zip': sha(SAMZ), 'fjc_443': sha(FJC)},
       'rule': "Washington key v0.8, screen_v0_8, court half; a slice carries no Attorney General complaints, so its list has no other half",
       'sources_read': ['federal_court_named_defendants', 'hud_individuals', 'sam_hud_excluded_individuals'],
       'all_jurisdictions': {'strings': sum(b['strings'] for b in by_state.values()), 'inside_a_name': sum(b['inside_a_name'] for b in by_state.values()),
                             'as_whole_words': sum(b['as_whole_words'] for b in by_state.values()),
                             'jurisdictions_with_a_string_inside_a_name': sorted(st for st, b in by_state.items() if b['inside_a_name'])},
       'by_state': by_state}
open(OUT, 'w', encoding='utf-8').write(json.dumps(out, indent=1, ensure_ascii=False) + '\n')
print(json.dumps(out['all_jurisdictions']), json.dumps(by_state['WA']))
