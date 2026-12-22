"""Grader checks for the housing names layer: people a government record names on the system side (key WA v0.7 on, builder 0.8.0).
Loaded by grade_housing_key.py when the key given holds 'decided_names'.

Why the layer exists: Alexander, 2026-12-21: system-side people a government record names are named, as the record writes the name.
Tenants, residents, complainants, applicants and reporters stay counts. These checks read both halves: that the people the key names
are carried as their own record writes them, and that nobody on the harmed side is.

Written 2026-12-21, after key v0.7 was committed (atlas 5ae3d1e, amended 3dd9c9d and 625ee47) and after the first sixth-version
builds; no expected number is typed here, every one is read from the key given. The deed rule, the marker screen, the court rule and
the organization rules are re-read from the key's own rule text and applied to the raw files, sharing no code with the builder.

run(B, d, rep, man, totals, readable, put, K, raw) adds, through put():
  NM_RULEDOC   the rule document is a sealed document with the key's sha256, and the manifest says the layer is on
  NM_STREAMS   records, distinct entities, entity ID form, field names and visibility of the nine names streams
  NM_TOTALS    T43 to T50: fingerprints equal the key, and every value that can be recounted from the sealed records is
  NM_FINDINGS  the two name-group findings: counts, fingerprints, candidate, admin, labeled, each resting on exactly its group records
  NM_RAW       (needs --kc and --inputs) every attention line, Seattle contact and HUD individual record equals its row of the raw file
  NM_SYN       the synopsis section: phrases, T43 to T47, no number of an admin-only item, no person named, no admin citation
  NM_PACKET    (needs both editions) the section, its tables and their order, the two finding pages, and what the public edition leaves out
  NM_VECTORS   the two findings sit outside the property grid with the key's phrases; no property cell cites a names record
  NM_PUBLIC    (needs a public edition) no deed party, attention line, Seattle contact or named court defendant found only in the names
               streams is printed in the public edition
  X46 to X54   the key's traps (X55 is put by grade_housing_key.py, which holds the results of the earlier items)
  SCREEN       (key v0.8 on; needs --inputs, --courts, --blocked) the screen list given holds every tenant-category name and every refused
               first-listed court name, and nothing else; both halves recounted from the raw files equal the key's screen_v0_8
  BLOCKED      (key v0.8 on; put here, not by grade_housing_key.py) every line of the screen list read by plain substring in every sealed file
               and edition: none occurs outside a name value a names stream carries from its own source
  X56          (key v0.8 on) no line of the bundle's own writing calls a party the organization rule could not read a person as a fact; the
               kind is the key's; the limitation line is in the synopsis and both editions. Read over every report line, finding, gap and
               edition for a court defendant spoken of as an individual or a person (court_person_lines)

Raw files (options of grade_housing_key.py): --kc <folder with the county's zip files>, --sam <SAM extract zip>, --courts <443 cut>,
--inputs <the bundle's raw inputs folder> (read here: seattle_rrio.csv, wa_ag_all.csv and
MF-Properties-with-Assistance-Sec8-Contracts1.xlsx), --blocked <the screen list given to shared check 9>. An item that needs a raw
file that was not given is not graded and says so; it never passes unseen.

Readings, fixed here
  * Field names of the nine streams (FIELDS below) are this grader's reading of the key's streams_v0_7.fields_kept, which is prose; a
    record with any other field fails NM_STREAMS.
  * X46. Under key v0.7 as first written, no name from the Attorney General file's tenant category may be in any sealed file or edition.
    The first build showed one of those name strings is also, exactly, a name another government file publishes about a rental
    registration. Key v0.8 restates the trap (screen_v0_8): no record of that category is carried and no name is taken from it; a string
    an independent names source also publishes is carried as that source writes it; the number of such strings equals the key's; every
    occurrence in a sealed file or edition is inside a value a names stream carries from its own source row. With a key that has no
    screen_v0_8 the first reading applies.
  * X48, X49, X50, X54 read the bundle's own writing: the report lines, the text of totals, findings and gaps, the manifest's rule text,
    and in an edition the names section, the two finding pages and the T43 to T50 rows. Text a record quotes from its source (a
    cross-reference, a comment, a name) is not the bundle's writing.
  * X49: a line calls a contact or a deed party the landlord or the owner when it says so as a fact ('... contact is the owner'); a line
    that says what is not shown, or what a name can be, does not.
  * NM_PUBLIC and NM_SYN look for names of 2 or more words and 8 or more characters, as whole words. A name the bundle also carries
    outside the names streams (a HUD owner, a business in a complaint, a lender, a place in a gap) is printed in that other role and is
    set aside; so is a name the public edition prints in a table the key puts in both editions (HUD individuals, excluded individuals).
Nothing found is ever printed by name: details give counts and places only.
"""
import collections, csv, hashlib, html as _html, io, json, os, re, zipfile

def _rd(p):   # a sealed file's text; a compact .gz file is opened, so no screen passes it unread
    import gzip
    return (gzip.open(p, 'rt', encoding='utf-8', errors='replace') if p.endswith('.gz') else open(p, encoding='utf-8', errors='replace')).read()

csv.field_size_limit(1 << 30)
h16 = lambda xs: hashlib.sha256('\n'.join(sorted(xs)).encode('utf-8')).hexdigest()[:16]

FIELDS = {
    'county_deed_party_named': {'clause', 'county_fips', 'document_date', 'excise_tax_number', 'kind', 'parcel_number', 'party_as_recorded', 'position_in_field', 'side'},
    'county_tax_account_attention_line': {'account_number', 'attention_line_as_published', 'bill_year', 'county_fips', 'parcel_number'},
    'county_buyer_person_name_group': {'complex_parcels', 'complex_units', 'county_fips', 'deed_party_record_ids', 'mobile_home_park_parcels', 'name_text',
                                       'names_as_recorded', 'parcel_numbers', 'parcels', 'rule'},
    'seattle_registration_contact_name': {'permitnum', 'property_contact_name_as_published', 'statuscurrent'},
    'seattle_contact_name_group': {'name_text', 'names_as_published', 'registration_numbers', 'registrations', 'rule'},
    'hud_participant_individual': {'hud_property_ids', 'individual_names_as_listed', 'individual_titles_as_listed', 'organization_names_listed_beside_it',
                                   'participant_id', 'side'},
    'sam_hud_exclusion_notes': {'SAM Number', 'Cross-Reference', 'Additional Comments'},
    'fjc_443_individual_defendant_named': {'JURIS', 'SECTION', 'court_name_key', 'first_defendant_as_filed', 'first_plaintiff_reads_united_states', 'fjc_row_id'},
}
ADMIN = {'county_buyer_person_name_group': 'name_only', 'seattle_contact_name_group': 'name_only', 'fjc_443_individual_defendant_named': 'single_record'}
GROUPS = ('county_buyer_person_name_group', 'seattle_contact_name_group')
# where a stream's published name text sits (the fields NM_PUBLIC, NM_SYN and X46 read)
NAME_FIELDS = {'county_deed_party_named': ('party_as_recorded',), 'county_tax_account_attention_line': ('attention_line_as_published',),
               'county_buyer_person_name_group': ('name_text', 'names_as_recorded'), 'seattle_registration_contact_name': ('property_contact_name_as_published',),
               'seattle_contact_name_group': ('name_text', 'names_as_published'), 'hud_participant_individual': ('individual_names_as_listed',),
               'sam_hud_excluded_individual': ('Name', 'First', 'Middle', 'Last'), 'fjc_443_individual_defendant_named': ('first_defendant_as_filed', 'court_name_key')}
MARK_FIELDS = ('Additional Comments', 'Cross-Reference', 'Exclusion Type', 'Exclusion Program')
NEG = re.compile(r"\b(not|never|no|cannot|can't|isn't|nor|without|whether)\b", re.I)


def name_key(s):
    s = (s or '').strip().upper()
    s = re.sub(r'\b([A-Z])\.(?=[A-Z]\.)', r'\1', s)
    s = s.replace('.', ' ').replace(',', ' ')
    return ' '.join(s.split())


def court_key(s):
    return re.sub(r'(^| )(ET AL|ETAL)( .*)?$', '', name_key(s)).strip()


def _strs(v):
    if isinstance(v, str):
        yield v
    elif isinstance(v, list):
        for x in v:
            yield from _strs(x)
    elif isinstance(v, dict):
        for x in v.values():
            yield from _strs(x)


def _block_text(h):
    h = re.sub(r'</(li|p|td|th|tr|h\d|div|table|ul|ol)>|<br\s*/?>', '\n', h)
    return '\n'.join(' '.join(_html.unescape(re.sub(r'<[^>]+>', ' ', l)).split()) for l in h.split('\n'))


def _sentences(t):
    return [x for x in re.split(r'(?<=[.!?;])\s+|\n+', t) if x.strip()]


_CP_DEF = re.compile(r'\b(defendants?|sued)\b', re.I)
_CP_PERSON = re.compile(r'\b(individuals?|persons?|people)\b', re.I)
_CP_OK = re.compile(r'called a person|person or (an )?(unrecognized )?organi|person_or_unrecognized', re.I)


def court_person_lines(lines):
    """Sentences of the bundle's own writing that speak of a court defendant, or of whom the United States sued, as an individual, a person or
    people. The court organization rule reads a name's words only, so a first-listed defendant it does not read as an organization is not shown
    to be a person. The section title People the records name and the stream's own ID are not read as such wording."""
    out = []
    for l in lines:
        for s_ in _sentences(l):
            s2 = re.sub(r'people the records name|fjc_443_individual_defendant_named', ' ', s_, flags=re.I)
            if _CP_DEF.search(s2) and _CP_PERSON.search(s2) and not _CP_OK.search(s2):
                out.append(s_)
    return out


def _wb(n, t):
    return n in t and re.search(r'(?<![a-z0-9])' + re.escape(n) + r'(?![a-z0-9])', t) is not None


def _court_org_rule(K):
    txt = K['privacy_rules']['organization_rule']
    words = set(txt.split('Word list: ', 1)[1].split('. Words left out', 1)[0].split())

    def is_org(s):
        t = re.sub(r'[^A-Z0-9&]', ' ', court_key(s)).split()
        if not t:
            return False
        j = ' '.join(t)
        if j in {'US', 'U S', 'U S A', 'USA'} or 'UNITED STATES' in j or 'REAL ESTATE' in j or any(w in words for w in t):
            return True
        return len(t[-1]) >= 5 and any(w.startswith(t[-1]) and w != t[-1] for w in words)
    return is_org


def _reads_us(s):
    j = ' '.join(re.sub(r'[^A-Z0-9&]', ' ', court_key(s)).split())
    return j in {'US', 'U S', 'U S A', 'USA'} or j.startswith('USA ') or j.startswith('U S A ') or 'UNITED STATES' in j


def _deed_rule(kc, K, KIND_OTHER):
    """The deed rule of key v0.7 applied to the county's raw files. Returns (named, counted, facts): named maps an entry
    (excise tax number, parcel, 'B' or 'S', position in the field from 1) to its record fields; counted is the set of entries the rule
    does not reach."""
    m_ = re.search(r'Legal forms: ([A-Z ]+)\. Business words: ([A-Z ]+)\. Phrases: ([A-Z; ]+)\.', K['rules_v0_6']['deed_party_organization_rule'])
    forms, phrases = set(m_.group(1).split()) | set(m_.group(2).split()), [p.strip() for p in m_.group(3).split(';')]
    aside_flags = set(re.search(r'sale warnings ([\d, and]+) and sale reason', K['rules_v0_7']['deed_naming_clauses']).group(1).replace('and', ',').replace(' ', '').split(','))
    aside_flags.discard('')
    aside_reason = re.search(r'sale reason (\d+)', K['rules_v0_7']['deed_naming_clauses']).group(1)

    def kind(party):
        t = re.sub(r'[^A-Z0-9&]', ' ', party.upper()).split()
        j = ' ' + ' '.join(t) + ' '
        if set(t) & forms or any(f' {p} ' in j for p in phrases):
            return 'organization'
        if set(t) & {'TRUST', 'TRUSTEE', 'TRUSTEES', 'TTEE', 'TTEES'}:
            return 'trust'
        return 'estate' if 'ESTATE' in t else KIND_OTHER

    def zrows(zn, member=None):
        zf = zipfile.ZipFile(os.path.join(kc, zn + '.zip'))
        return csv.DictReader(io.TextIOWrapper(zf.open(member or zf.namelist()[0]), encoding='latin-1', newline=''))
    pin = lambda r: r['Major'].strip().zfill(6) + r['Minor'].strip().zfill(4)
    LU = collections.defaultdict(dict)
    for r in zrows('Lookup', 'EXTR_LookUp.csv'):
        LU[r['LUType'].strip()][r['LUItem'].strip()] = r['LUDescription'].strip()
    mhp_code = next(c for c, w in LU['102'].items() if w == 'Mobile Home Park')
    apt_use = next(c for c, w in LU['2'].items() if w == 'APT(4+ UNITS)')
    apt = {}
    for r in zrows('Apartment Complex', 'EXTR_AptComplex.csv'):
        apt.setdefault(pin(r), r)
    mhp = {pin(r) for r in zrows('Parcel', 'EXTR_Parcel.csv') if r['PresentUse'].strip() == mhp_code}
    roster = set(apt) | mhp
    yb = {p: int((a['YrBuilt'] or '0').strip() or 0) for p, a in apt.items()}
    rows = [r for r in zrows('Real Property Sales', 'EXTR_RPSale.csv') if pin(r) in roster]
    ex = lambda r: r['ExciseTaxNbr'].strip()

    def dkey(r):
        mo, dy, yr = r['DocumentDate'].strip().split('/')
        return (int(yr), int(mo), int(dy), int(ex(r)))
    aside = lambda r: bool(set(r['SaleWarning'].split()) & aside_flags) or r['SaleReason'].strip() == aside_reason
    last = {}
    for r in rows:
        p = pin(r)
        if p in apt and yb[p] and dkey(r)[0] < yb[p] and not aside(r) and (p not in last or dkey(r) > dkey(last[p])):
            last[p] = r
    LB = {(p, ex(r)) for p, r in last.items()}
    named, counted, dup, no_year = {}, set(), 0, 0
    seen_rows = set()
    for r in rows:
        p, e = pin(r), ex(r)
        if (e, p) in seen_rows:
            dup += 1
        seen_rows.add((e, p))
        y, mo, dy, _ = dkey(r)
        for col, letter, side in (('BuyerName', 'B', 'buyer'), ('SellerName', 'S', 'seller')):
            for i, x in enumerate([q.strip() for q in r[col].strip().split('+') if q.strip()], 1):
                k = kind(x)
                if k == 'organization':
                    continue
                if p not in apt:
                    c = 'a_mobile_home_park_parcel'
                elif not yb[p]:
                    no_year += 1; c = None
                elif y >= yb[p]:
                    c = 'b_sale_in_or_after_year_built'
                elif r['PrincipalUse'].strip() == apt_use:
                    c = 'c_sale_principal_use_apartments'
                elif letter == 'B' and (p, e) in LB:
                    c = 'd_buyer_on_last_deed_record_before_year_built'
                else:
                    c = None
                if c is None:
                    counted.add((e, p, letter, i))
                else:
                    named[(e, p, letter, i)] = {'party_as_recorded': x, 'kind': k, 'clause': c, 'side': side, 'document_date': f'{y:04d}-{mo:02d}-{dy:02d}',
                                                'position_in_field': i, 'excise_tax_number': e, 'parcel_number': p}
    acct = [r for r in zrows('Real Property Account') if pin(r) in roster]
    attn = collections.Counter((pin(r), r['AcctNbr'].strip(), r['BillYr'].strip(), ' '.join(r['AttnLine'].split())) for r in acct if r['AttnLine'].strip())
    return named, counted, {'duplicate_rows': dup, 'complexes_without_year': no_year, 'attention': attn, 'account_rows': len(acct)}


def run(B, d, rep, man, totals, readable, put, K, raw):
    ET = {t['id']: t for t in K['expected_totals']}
    EF = {f['definition_id']: f for f in K['expected_findings']}
    S7 = K['streams_v0_7']
    FIPS = re.search(r'county_parcel:(\d{5}):', K['ids_v0_7']['attention_line']).group(1)
    st = K['scope']['state'] if isinstance(K['scope'], dict) else K['scope']
    by = collections.defaultdict(list)
    for r in d['records']:
        by[r['stream']].append(r)
    fl = lambda r: r['fields']
    rec = {r['record_id']: r for r in d['records']}
    FD = {f['definition_id']: f for f in d['findings']}
    NS = list(S7['streams'])
    nrec_ids = {r['record_id'] for s in NS for r in by.get(s, [])}
    deed, attn, bgrp = by.get('county_deed_party_named', []), by.get('county_tax_account_attention_line', []), by.get('county_buyer_person_name_group', [])
    contact, cgrp = by.get('seattle_registration_contact_name', []), by.get('seattle_contact_name_group', [])
    hudi, sami, notes = by.get('hud_participant_individual', []), by.get('sam_hud_excluded_individual', []), by.get('sam_hud_exclusion_notes', [])
    crt = by.get('fjc_443_individual_defendant_named', [])
    eds = {}
    for h in readable:
        t = open(h, encoding='utf-8').read()
        eds['public' if '<b>Public edition.</b>' in t else 'admin'] = (os.path.basename(h), t)
    syn_file = K['synopsis']['file'].split('/', 1)[1]
    syn = rep.get(syn_file, '')
    trap = {x['id']: x['trap'] for x in K['traps_must_not_appear']}
    X = {}
    # the kind of a deed party the organization rule does not read as an organization, a trust or an estate: its name is the key's own
    _ko = [k_ for k_ in ET['T43']['split']['by_kind'] if k_ not in ('trust', 'estate')]
    if len(_ko) != 1:
        raise SystemExit('the key\'s T43 by_kind does not name exactly one kind beside trust and estate')
    KIND_OTHER = _ko[0]
    sv = K.get('screen_v0_8')

    # ---------------------------------------------------------------- the rule document and the switch
    rd = K['rule_document_v0_7']
    docs = [x for x in d['documents'] if x['doc_id'].startswith(rd['sha256'][:len(x['doc_id'])]) or rd['sha256'].startswith(x['doc_id'])]
    nl = man.get('names_layer') or {}
    put('NM_RULEDOC', len(docs) == 1 and docs[0].get('doc_type') == rd['doc_type'] and nl.get('rule_document') == rd['file'],
        f"{len(docs)} sealed document with the rule document's sha256; manifest names_layer.rule_document {nl.get('rule_document')!r}")

    # ---------------------------------------------------------------- streams
    bad = []
    fields = dict(FIELDS)
    kept = [c.strip() for c in S7['fields_kept']['sam_hud_excluded_individual'].split('. Left out')[0].replace(' and ', ', ').split(', ')]
    fields['sam_hud_excluded_individual'] = {c for c in kept if c and c != 'as listed'}
    idre = {'county_deed_party_named': r'county_deed_party:%s:\d+:\d{10}:[BS]\d+' % FIPS, 'county_tax_account_attention_line': r'county_parcel:%s:\d{10}' % FIPS,
            'county_buyer_person_name_group': r'shared_name_deed_buyer_person:%s:.+' % FIPS, 'seattle_registration_contact_name': r'seattle_registration:.+',
            'seattle_contact_name_group': r'shared_name_seattle_contact:.+', 'hud_participant_individual': r'hud_participant:\d+',
            'sam_hud_excluded_individual': r'sam_exclusion:.+', 'sam_hud_exclusion_notes': r'sam_exclusion:.+', 'fjc_443_individual_defendant_named': r'fjc_443_record:[0-9a-f]{16}'}
    own_id = {'county_deed_party_named': lambda f: f"county_deed_party:{FIPS}:{f['excise_tax_number']}:{f['parcel_number']}:{'B' if f['side'] == 'buyer' else 'S'}{f['position_in_field']}",
              'county_tax_account_attention_line': lambda f: f"county_parcel:{FIPS}:{f['parcel_number']}",
              'county_buyer_person_name_group': lambda f: f"shared_name_deed_buyer_person:{FIPS}:{f['name_text']}",
              'seattle_registration_contact_name': lambda f: f"seattle_registration:{f['permitnum']}",
              'seattle_contact_name_group': lambda f: f"shared_name_seattle_contact:{f['name_text']}",
              'hud_participant_individual': lambda f: f"hud_participant:{f['participant_id']}",
              'sam_hud_excluded_individual': lambda f: f"sam_exclusion:{f['SAM Number']}", 'sam_hud_exclusion_notes': lambda f: f"sam_exclusion:{f['SAM Number']}",
              'fjc_443_individual_defendant_named': lambda f: f"fjc_443_record:{f['fjc_row_id']}"}
    for s, v in S7['expected_counts'].items():
        rs = by.get(s, [])
        if len(rs) != v['records'] or len({r['entity_id'] for r in rs}) != v['entities']:
            bad.append(f"{s} {len(rs)}/{len({r['entity_id'] for r in rs})} vs {v['records']}/{v['entities']}")
        if any(set(fl(r)) != fields[s] for r in rs):
            bad.append(f'{s} field names')
            continue
        if any(not re.fullmatch(idre[s], r['entity_id']) or r['entity_id'] != own_id[s](fl(r)) for r in rs):
            bad.append(f'{s} entity ID is not its source row\'s own ID')
        if s in ADMIN:
            if any(r.get('visibility') != 'admin' or r.get('visibility_reason') != ADMIN[s] for r in rs): bad.append(f'{s} not admin-only')
            if s in GROUPS and any(r.get('label') != 'shared_detail_not_identity' for r in rs): bad.append(f'{s} not labeled shared detail')
        elif any(r.get('visibility') == 'admin' or r.get('label') for r in rs):
            bad.append(f'{s} carries an admin mark or a label')
    extra = sorted(s for s in by if s not in NS and re.search(r'individual|contact_name|deed_party|attention', s))
    if extra: bad.append(f'a names stream the key does not list: {extra}')
    put('NM_STREAMS', not bad, '; '.join(bad[:4]) or f"{len(NS)} names streams: the key's records and entities, each keyed by its source row's own ID, the key's fields only, 3 admin-only")

    # ---------------------------------------------------------------- totals T43 to T50
    bad = []
    m = lambda tid: totals.get(tid, {})
    for tid in ('T43', 'T44', 'T45', 'T46', 'T47', 'T48', 'T49', 'T50'):
        for k, v in ET[tid].items():
            if k in ('visibility', 'label', 'count_unit') and m(tid).get(k) != v:
                bad.append(f'{tid}.{k} in the manifest differs from the key')
    e43, s43 = ET['T43'], ET['T43']['split']
    dkeys = {name_key(fl(r)['party_as_recorded']) for r in deed}
    got43 = {'value': len(deed), 'by_clause': dict(collections.Counter(fl(r)['clause'] for r in deed)), 'by_kind': dict(collections.Counter(fl(r)['kind'] for r in deed)),
             'buyers': sum(1 for r in deed if fl(r)['side'] == 'buyer'), 'sellers': sum(1 for r in deed if fl(r)['side'] == 'seller'), 'distinct_names': len(dkeys),
             'sale_rows_with_a_named_party': len({(fl(r)['excise_tax_number'], fl(r)['parcel_number']) for r in deed}),
             'by_decade_of_document_date': dict(collections.Counter(fl(r)['document_date'][:3] + '0s' for r in deed)), 'names_sha256_16': h16(dkeys)}
    if 'shapes_of_' + KIND_OTHER in s43:   # key v0.8: the measured shapes of the names the rule cannot read further
        _oth = [fl(r)['party_as_recorded'] for r in deed if fl(r)['kind'] == KIND_OTHER]
        got43['shapes_of_' + KIND_OTHER] = {'entries': len(_oth), 'one_word': sum(1 for x in _oth if len(re.sub(r'[^A-Z0-9&]', ' ', x.upper()).split()) == 1),
                                            'with_a_digit': sum(1 for x in _oth if re.search(r'\d', x)), 'with_an_ampersand': sum(1 for x in _oth if '&' in x)}
    want43 = {'value': e43['value'], 'names_sha256_16': e43['names_sha256_16'], **{k: s43[k] for k in got43 if k in s43}}
    bad += [f'T43.{k} recounted {got43[k]!r} vs key' for k in got43 if got43[k] != want43[k]]
    if s43['counted_not_named'] + e43['value'] != s43['non_organization_entries']: bad.append('T43 named and counted do not add to the non-organization entries')
    akeys = {name_key(fl(r)['attention_line_as_published']) for r in attn}
    e44 = ET['T44']
    if (len(attn), len({fl(r)['parcel_number'] for r in attn}), len(akeys), h16(akeys)) != (e44['value'], e44['split']['parcels'], e44['split']['distinct_lines'], e44['lines_sha256_16']):
        bad.append('T44 recount')
    if e44['value'] + e44['split']['rows_blank'] != e44['split']['roster_account_rows'] or len(by.get('county_tax_account', [])) != e44['split']['roster_account_rows']:
        bad.append('T44 rows with a line and blank rows do not add to the roster account rows')
    ckeys = collections.Counter(name_key(fl(r)['property_contact_name_as_published']) for r in contact)
    e45 = ET['T45']
    nreg = len(by.get('seattle_rental_registration', []))
    if (len(contact), len(ckeys), h16(ckeys), nreg, nreg - len(contact)) != (e45['value'], e45['split']['distinct_names'], e45['names_sha256_16'], e45['split']['registrations'], e45['split']['blank']):
        bad.append('T45 recount')
    e46 = ET['T46']
    pairs = {sd: {f"{fl(r)['participant_id']}|{name_key(n)}" for r in hudi if fl(r)['side'] == sd for n in fl(r)['individual_names_as_listed']} for sd in ('owner', 'management_agent')}
    if [len(pairs['owner']), len(pairs['management_agent'])] != e46['value'] or h16(pairs['owner']) != e46['owner_pairs_sha256_16'] or h16(pairs['management_agent']) != e46['agent_pairs_sha256_16']:
        bad.append('T46 recount')
    if any(len({name_key(n) for n in fl(r)['individual_names_as_listed']}) != 1 for r in hudi): bad.append('a HUD individual record holds two different names')
    e47 = ET['T47']
    firms = by.get('sam_hud_exclusion', [])
    if (len(sami), sum(1 for r in sami if fl(r)['Cross-Reference'].strip()), sum(1 for r in sami if fl(r)['Additional Comments'].strip()), h16(fl(r)['SAM Number'] for r in sami),
            len(firms), len(notes), h16(fl(r)['SAM Number'] for r in notes)) != (e47['value'], e47['split']['with_a_cross_reference'], e47['split']['with_a_comment'], e47['sam_numbers_sha256_16'],
                                                                              e47['split']['firm_rows'], e47['split']['firm_rows_with_notes_carried'], e47['firm_notes_sam_numbers_sha256_16']):
        bad.append('T47 recount')
    if {fl(r)['SAM Number'] for r in notes} - {fl(r)['SAM Number'] for r in firms} or any(not (fl(r)['Cross-Reference'].strip() or fl(r)['Additional Comments'].strip()) for r in notes):
        bad.append('a notes record is not a carried firm with cross-reference or comment text')
    e48 = ET['T48']
    if (len(crt), h16(fl(r)['fjc_row_id'] for r in crt)) != (e48['value'], e48['named_row_ids_sha256_16']) or e48['split']['named'] + e48['split']['counted'] != e48['split']['first_defendants_the_organization_rule_refuses']:
        bad.append('T48 recount')
    # T49: named buyers that are people, trusts or estates on each parcel's latest deed record, grouped by the exact-name rule
    latest = {(fl(r)['excise_tax_number'], fl(r)['parcel_number']) for r in by.get('county_latest_deed_record', [])}
    pg = collections.defaultdict(set)
    for r in deed:
        if fl(r)['side'] == 'buyer' and (fl(r)['excise_tax_number'], fl(r)['parcel_number']) in latest:
            pg[name_key(fl(r)['party_as_recorded'])].add(fl(r)['parcel_number'])
    pm = {n: v for n, v in pg.items() if len(v) >= 2}
    band = lambda n: '2 to 4' if n <= 4 else '5 to 9' if n <= 9 else '10 to 24' if n <= 24 else '25 or more'
    e49 = ET['T49']
    got49 = (len(pm), len({p for v in pm.values() for p in v}), len(pg) - len(pm), dict(collections.Counter(band(len(v)) for v in pm.values())), h16(pm),
             h16(f'{n}:{",".join(sorted(v))}' for n, v in pm.items()))
    if got49 != (e49['value'], e49['split']['parcels'], e49['split']['names_on_one_parcel_only'], e49['split']['by_group_size'], e49['names_sha256_16'], e49['group_members_sha256_16']):
        bad.append('T49 recounted from the named deed records and the latest deed records')
    if {fl(r)['name_text']: set(fl(r)['parcel_numbers']) for r in bgrp} != pm: bad.append('the buyer-name group records are not those groups')
    e50 = ET['T50']
    cm = {n: v for n, v in ckeys.items() if v >= 2}
    cx = by.get('county_apartment_complex', [])
    small = [r for r in cx if fl(r)['units'] < 5]
    named_small = [fl(r)['parcel_number'] for r in small if ' '.join(str(fl(r)['complex_name'] or '').split())]
    if (len(cm), sum(cm.values()), len(small), len(named_small), len(small) - len(named_small), h16(named_small)) != (
            e50['value'], e50['split']['registrations_under_those_names'], e50['split']['complexes_under_5_units'], e50['split']['complexes_under_5_units_with_a_name'],
            e50['split']['complexes_under_5_units_blank'], e50['complex_parcels_sha256_16']):
        bad.append('T50 recount')
    regs_of = collections.defaultdict(set)
    for r in contact:
        regs_of[name_key(fl(r)['property_contact_name_as_published'])].add(fl(r)['permitnum'])
    if {fl(r)['name_text']: set(fl(r)['registration_numbers']) for r in cgrp} != {n: regs_of[n] for n in cm}: bad.append('the contact-name group records are not those groups')
    if any(fl(r).get('complex_name_withheld_under_5_units') for r in cx): bad.append('a complex name is still marked withheld')
    put('NM_TOTALS', not bad, '; '.join(bad) or 'T43 to T50: visibility, label and unit equal the key; counts, splits, groups and fingerprints recounted from the sealed records equal it')

    # ---------------------------------------------------------------- findings f23, f24
    bad = []
    titles7 = K['packet_format']['v0_7']['finding_titles']
    for dfn, grp_stream, nfield, kname in ((list(titles7)[0], 'county_buyer_person_name_group', 'parcel_numbers', 'parcels'),
                                           (list(titles7)[1], 'seattle_contact_name_group', 'registration_numbers', 'registrations')):
        f, kf, s_ = FD.get(dfn), EF.get(dfn), dfn.split('.')[-1][:30]
        if not f or not kf:
            bad.append(s_ + ' missing'); continue
        rs = [rec[i] for i in f['record_ids'] if i in rec]
        if {r['record_id'] for r in rs} != {r['record_id'] for r in by.get(grp_stream, [])} or len(rs) != len(f['record_ids']): bad.append(s_ + ' does not rest on exactly its group records')
        got = {'value': len(rs), kname: len({x for r in rs for x in fl(r)[nfield]}) if kname == 'parcels' else sum(len(fl(r)[nfield]) for r in rs),
               'names_sha256_16': h16(fl(r)['name_text'] for r in rs), 'group_members_sha256_16': h16(f"{fl(r)['name_text']}:{','.join(sorted(fl(r)[nfield]))}" for r in rs)}
        for k in ('value', kname, 'names_sha256_16', 'group_members_sha256_16'):
            if k in kf and got[k] != kf[k]: bad.append(f'{s_}.{k} recounted differs from the key')
        if f.get(kname) != kf[kname] or f['count'] != kf['value'] or f['count_unit'] != kf['count_unit']: bad.append(s_ + ' sealed count, unit or ' + kname)
        if (f['status'], f.get('visibility'), f.get('label'), f.get('visibility_reason')) != ('candidate', 'admin', 'shared_detail_not_identity', kf['visibility_reason']):
            bad.append(s_ + ' is not candidate, admin, labeled, name_only')
        if set(f['domains']) != set(kf['required_domains']): bad.append(s_ + ' domains')
        if not re.search(r'no (person )?ID|publishes no ID', ' '.join(f['not_shown']) + ' ' + f['statement']): bad.append(s_ + ' does not say no ID for a person or contact is published')
    put('NM_FINDINGS', not bad, '; '.join(bad[:4]) or 'the two name-group findings: counts and fingerprints recounted from their own records equal the key; candidate, admin, labeled shared detail')

    # ---------------------------------------------------------------- raw files: X47, X53, X52, NM_RAW
    is_corg = _court_org_rule(K)
    named_raw = None
    if raw.get('kc'):
        named_raw, counted_raw, facts = _deed_rule(raw['kc'], K, KIND_OTHER)
        got = {}
        for r in deed:
            f = fl(r)
            got[(f['excise_tax_number'], f['parcel_number'], 'B' if f['side'] == 'buyer' else 'S', f['position_in_field'])] = f
        diff = sum(1 for k_, f in got.items() if k_ in named_raw and any(f[c] != named_raw[k_][c] for c in named_raw[k_]))
        ent_ids = {e_['entity_id'] for e_ in d['entities'] if e_['entity_id'].startswith('county_deed_party:')}
        want_ids = {f"county_deed_party:{FIPS}:{e}:{p}:{l}{i}" for (e, p, l, i) in named_raw}
        probs = []
        if set(got) - set(named_raw): probs.append(f'{len(set(got) - set(named_raw))} records the deed rule does not reach')
        if set(named_raw) - set(got): probs.append(f'{len(set(named_raw) - set(got))} entries the rule names have no record')
        if diff: probs.append(f'{diff} records differ from the county row in party text, kind, clause, side or date')
        if ent_ids != want_ids: probs.append(f'{len(ent_ids ^ want_ids)} deed party entities differ from the entries the rule names')
        if len(counted_raw) != s43['counted_not_named'] or len(named_raw) + len(counted_raw) != s43['non_organization_entries']:
            probs.append(f'counted entries on the raw file {len(counted_raw):,} vs key {s43["counted_not_named"]:,}')
        if facts['duplicate_rows'] or facts['complexes_without_year']: probs.append('a duplicate sale row or a complex without a year built')
        X['X47'] = (not probs, f"{len(named_raw):,} entries the deed rule names and {len(counted_raw):,} it does not reach, re-derived from the county's files: "
                    + ('; '.join(probs) or 'every record is a named entry with the county row\'s own text, kind, clause, side and date; no counted entry has a record or an entity'))
        # attention lines against the account file
        a_got = collections.Counter((fl(r)['parcel_number'], fl(r)['account_number'], fl(r)['bill_year'], fl(r)['attention_line_as_published']) for r in attn)
        a_bad = sum((a_got - facts['attention']).values()) + sum((facts['attention'] - a_got).values())
    else:
        X['X47'] = (None, "the county's raw files were not given (--kc)")
        a_bad = None
    raw_bad, raw_seen = [], []
    if a_bad is not None:
        raw_seen.append(f'{len(attn):,} attention lines')
        if a_bad: raw_bad.append(f'{a_bad} attention line records differ from the account file')
    inp = raw.get('inputs')
    rrio_p = os.path.join(inp, 'seattle_rrio.csv') if inp else None
    if rrio_p and os.path.exists(rrio_p):
        with open(rrio_p, newline='', encoding='utf-8') as fh:
            rr = {r['permitnum']: (' '.join((r['propertycontactname'] or '').split()), (r['statuscurrent'] or '')) for r in csv.DictReader(fh)}
        c_got = {fl(r)['permitnum']: (fl(r)['property_contact_name_as_published'], fl(r)['statuscurrent']) for r in contact}
        c_want = {k_: v for k_, v in rr.items() if v[0]}
        c_bad = len(set(c_got) ^ set(c_want)) + sum(1 for k_ in set(c_got) & set(c_want) if c_got[k_][0] != c_want[k_][0] or ' '.join(str(c_got[k_][1]).split()) != ' '.join(c_want[k_][1].split()))
        raw_seen.append(f'{len(contact):,} Seattle contacts')
        if c_bad: raw_bad.append(f'{c_bad} contact records differ from the registration file')
    hud_p = next((os.path.join(inp, f) for f in sorted(os.listdir(inp)) if f.startswith('MF-Properties-with-Assistance') and f.endswith('.xlsx')), None) if inp else None
    if hud_p:
        from python_calamine import CalamineWorkbook
        rows = CalamineWorkbook.from_path(hud_p).get_sheet_by_index(0).to_python()
        hdr = [str(x).strip() for x in rows[0]]
        txt = lambda v: ' '.join(str(v).split()) if v is not None and str(v).strip() else ''
        ident = lambda v: str(int(v)) if isinstance(v, float) and v.is_integer() else txt(v)
        want = collections.defaultdict(lambda: {'names': set(), 'titles': set(), 'orgs': set(), 'props': set()})
        for row in rows[1:]:
            p = dict(zip(hdr, row))
            if txt(p.get('state_code')) != st:
                continue
            for sd, (pid, full, title, org) in (('owner', ('owner_participant_id', 'owner_individual_full_name', 'owner_individual_title_text', 'owner_organization_name')),
                                                ('management_agent', ('mgmt_agent_participant_id', 'mgmt_agent_full_name', 'mgmt_agent_indv_title_text', 'mgmt_agent_org_name'))):
                if txt(p.get(full)):
                    w = want[(sd, ident(p.get(pid)), name_key(txt(p.get(full))))]
                    w['names'].add(txt(p.get(full))); w['props'].add(ident(p.get('property_id')))
                    if txt(p.get(title)): w['titles'].add(txt(p.get(title)))
                    if txt(p.get(org)): w['orgs'].add(txt(p.get(org)))
        h_got = {(fl(r)['side'], fl(r)['participant_id'], name_key(fl(r)['individual_names_as_listed'][0])): {
            'names': set(fl(r)['individual_names_as_listed']), 'titles': set(fl(r)['individual_titles_as_listed']), 'orgs': set(fl(r)['organization_names_listed_beside_it']),
            'props': set(fl(r)['hud_property_ids'])} for r in hudi if fl(r)['individual_names_as_listed']}
        h_bad = len(set(h_got) ^ set(want)) + sum(1 for k_ in set(h_got) & set(want) if h_got[k_] != want[k_])
        raw_seen.append(f'{len(hudi)} HUD individuals')
        if h_bad: raw_bad.append(f'{h_bad} HUD individual records differ from the property file')
    if not raw_seen:
        put('NM_RAW', None, 'no raw file given (--kc, --inputs)')
    elif raw_bad:
        put('NM_RAW', False, '; '.join(raw_bad))
    elif len(raw_seen) < 3:
        put('NM_RAW', None, ', '.join(raw_seen) + ' equal their raw rows, but not every raw file was given, so the item is not graded')
    else:
        put('NM_RAW', True, ', '.join(raw_seen) + ': each record equals its row of the raw file')

    # Text the bundle carries outside the names streams. A name found there is printed in that other role (a HUD owner, a business in a
    # complaint, a lender, a place in a gap). An entity that a names stream writes is left out, so a named person's own entity never
    # explains the name.
    norm = lambda v: ' '.join(str(v or '').lower().split())
    _wbl = lambda n, t: n in t and re.search(r'(?<![a-z])' + re.escape(n) + r'(?![a-z])', t) is not None
    ns_ents = {r['entity_id'] for s_ in NS for r in by.get(s_, [])}
    _o = [json.dumps(fl(r), ensure_ascii=False) for r in d['records'] if r['stream'] not in NS]
    _o += [json.dumps(x, ensure_ascii=False) for k_ in ('documents', 'gaps', 'law', 'quotes') for x in d.get(k_, [])]
    _o += [json.dumps(e_, ensure_ascii=False) for e_ in d['entities'] if e_['entity_id'] not in ns_ents]
    other_role = ' '.join(' '.join(_o).lower().split())

    # X53 and the court rule
    CS = None   # the court half of the screen, from the raw cut (key v0.8, SCREEN)
    if raw.get('courts'):
        ids_case = {fl(r)['fjc_row_id'] for r in by.get('fjc_443_case_record', [])}
        lines = open(raw['courts'], encoding='utf-8', newline='').read().split('\n')
        H = lines[0].rstrip('\r').split('\t')
        rule_rows, refused_n = {}, 0
        ref_fields, ref_long = collections.Counter(), collections.defaultdict(set)
        for ln in lines[1:]:
            ln = ln.rstrip('\r')
            if not ln:
                continue
            rid = hashlib.sha256(ln.encode('utf-8')).hexdigest()[:16]
            if rid not in ids_case:
                continue
            p_ = ln.split('\t')
            if len(p_) != len(H):
                p_ = next(csv.reader([ln], delimiter='\t', quotechar='"'))
            r_ = dict(zip(H, p_))
            for side_, v_ in (('plaintiff', r_['PLT']), ('defendant', r_['DEF'])):
                ck_ = court_key(v_)
                if ck_ and not is_corg(v_):
                    long_ = len(ck_.split()) >= 2 and len(ck_) >= 8
                    ref_fields[f"{side_}_{'of_2_or_more_tokens_and_8_or_more_characters' if long_ else 'shorter'}"] += 1
                    if long_:
                        ref_long[ck_.lower()].add(side_)
            if not r_['DEF'].strip() or is_corg(r_['DEF']):
                continue
            refused_n += 1
            if r_['JURIS'] == '1' and _reads_us(r_['PLT']) and r_['SECTION'].strip().isdigit() and 3601 <= int(r_['SECTION']) <= 3631:
                rule_rows[rid] = r_
        c_got = {fl(r)['fjc_row_id']: fl(r) for r in crt}
        probs = []
        if set(c_got) != set(rule_rows): probs.append(f'{len(set(c_got) ^ set(rule_rows))} named records differ from the rows the court rule names')
        cd = sum(1 for k_, f in c_got.items() if k_ in rule_rows and (' '.join(f['first_defendant_as_filed'].split()) != ' '.join(rule_rows[k_]['DEF'].split())
                                                                       or f['court_name_key'] != court_key(rule_rows[k_]['DEF']) or f['JURIS'] != rule_rows[k_]['JURIS']
                                                                       or str(f['SECTION']).strip() != rule_rows[k_]['SECTION'].strip() or f['first_plaintiff_reads_united_states'] is not True))
        if cd: probs.append(f'{cd} named records differ from their court row')
        if refused_n != e48['split']['first_defendants_the_organization_rule_refuses']: probs.append(f'{refused_n} first defendants the rule refuses on the raw file vs key')
        cases = {fl(r)['fjc_row_id'] for r in by.get('fjc_443_case_record', [])}
        if set(c_got) - cases: probs.append('a named defendant has no case record')
        CS = {'fields': dict(ref_fields), 'long': ref_long, 'named_keys': {court_key(r_['DEF']).lower() for r_ in rule_rows.values()}}
        # The public edition prints none of them. Reading fixed after the first grade: a one-word text is also a word of other names (an
        # organization's, a street's), so the text search reads names of 2 or more words and 8 or more characters and sets aside a text
        # another record carries in another role; and, for every named record whatever its length, no line of the public edition cites it.
        pub_hit = pub_cite = 0
        if 'public' in eds:
            plow = ' '.join(_block_text(eds['public'][1]).split()).lower()
            for f in c_got.values():
                for n in {' '.join(f['first_defendant_as_filed'].split()).lower(), f['court_name_key'].lower()}:
                    if len(n) >= 8 and len(n.split()) >= 2 and _wb(n, plow) and not _wb(n, other_role):
                        pub_hit += 1
            pub_cite = len({r['record_id'][:12] for r in crt} & set(re.findall(r'R:([0-9a-f]{12})', eds['public'][1])))
            if pub_hit: probs.append(f'{pub_hit} named court defendants printed in the public edition')
            if pub_cite: probs.append(f'{pub_cite} named court defendant records cited in the public edition')
        X['X53'] = (not probs if 'public' in eds else (False if probs else None),
                    f"{len(rule_rows)} first-listed defendants the court rule names on the raw file ({refused_n} the organization rule refuses): "
                    + ('; '.join(probs) or 'each named record is one of them, as filed; the public edition prints none and cites none') + ('' if 'public' in eds else ' (no public edition given)'))
    else:
        X['X53'] = (None, 'the court cut was not given (--courts)')

    # X52 and X51: the excluded individuals
    keys = set()

    def _k(o):
        if isinstance(o, dict):
            for a, b_ in o.items():
                keys.add(a); _k(b_)
        elif isinstance(o, list):
            for b_ in o:
                _k(b_)
    for fn in os.listdir(os.path.join(B, 'data')):
        if fn.endswith(('.json', '.json.gz')):
            _k(json.loads(_rd(os.path.join(B, 'data', fn))))
    probs = []
    if {'Address 1', 'Address 2', 'Address 3', 'Address 4', 'Zip Code', 'NPI'} & keys: probs.append('an address, ZIP or NPI key in a sealed data file')
    if any({'Unique Entity ID', 'CAGE'} & set(fl(r)) for r in sami): probs.append('an individual record with a UEI or CAGE key')
    held_n = None
    if raw.get('sam'):
        mark = re.compile(K['rules_v0_7']['marker_screen'].split('ignoring case: ', 1)[1], re.I)
        with zipfile.ZipFile(raw['sam']) as z:
            srows = list(csv.DictReader(io.StringIO(z.read(z.namelist()[0]).decode('utf-8', errors='replace'), newline='')))
        hud = [r for r in srows if r['Excluding Agency'] == 'HUD' and r['Classification'] == 'Individual' and r['State / Province'] == st]
        held = [r for r in hud if mark.search(' '.join((r.get(c) or '') for c in MARK_FIELDS))]
        held_n = len(held)
        if held_n != e47['split']['held_back_by_the_marker_screen'] or m('T47').get('split', {}).get('held_back_by_the_marker_screen') != held_n: probs.append(f'{held_n} rows the marker screen matches vs T47')
        if {r['SAM Number'].strip() for r in held} & {fl(r)['SAM Number'] for r in sami}: probs.append('a row the marker screen matches is carried')
        if any(mark.search(' '.join(str(fl(r).get(c) or '') for c in MARK_FIELDS)) for r in sami): probs.append('a carried row matches the marker screen')
    X['X52'] = ((not probs) if held_n is not None else (False if probs else None),
                ('; '.join(probs) or f'no address, ZIP, UEI, CAGE or NPI of an individual is a sealed field; {held_n} rows match the marker screen, counted in T47') if held_n is not None
                else ('; '.join(probs) or 'structure holds; the marker screen was not re-run (no --sam)'))
    sam_ids = {fl(r)['SAM Number'] for r in sami} | {r['record_id'] for r in sami}
    cvp = os.path.join(B, 'data', 'cross_vector.json')
    CV = json.load(open(cvp, encoding='utf-8')) if os.path.exists(cvp) else []
    cell_ids = {i for x in CV if x['view'] == 'property' for c in x['cells'] for i in c['record_ids']}
    tied = sum(1 for r in d['records'] if r['stream'] != 'sam_hud_excluded_individual' and any(v in sam_ids for v in _strs(fl(r))))
    tied += len(cell_ids & {r['record_id'] for r in sami})
    tied += sum(1 for r in sami if set(fl(r)) & {'hud_property_ids', 'participant_id', 'parcel_number', 'parcel_numbers', 'deed_party_record_ids'})
    X['X51'] = (tied == 0 and bool(sami) == bool(e47['value']), f'{tied} records or grid cells tie an excluded individual to a property, participant, parcel or deed party; the {len(sami)} rows stand alone, keyed by SAM Number')

    # ---------------------------------------------------------------- the bundle's own writing about names (X48, X49, X50, X54)
    names_secs = []
    for fn, t in rep.items():
        for sec in re.split(r'\n(?=#{1,3} )', t):
            head = sec.split('\n', 1)[0]
            if re.search(r'people the records name|attention line|registered property contact|latest recorded buyer of two or more|contact names on two', head, re.I):
                names_secs.append(sec)
    own = [l for sec in names_secs for l in sec.splitlines() if not l.startswith('|')]
    cite12 = {r[:12] for r in nrec_ids} | {FD[x]['finding_id'][:12] for x in titles7 if x in FD}
    own += [l for t in rep.values() for l in t.splitlines() if not l.startswith('|') and any(c in cite12 for c in re.findall(r'\[[RF]:([0-9a-f]{12})\]', l))]
    for tid in ('T43', 'T44', 'T45', 'T46', 'T47', 'T48', 'T49', 'T50'):
        own += [str(m(tid).get(k) or '') for k in ('what', 'rule', 'note')]
    for dfn in titles7:
        f = FD.get(dfn) or {}
        own += [f.get('statement', '')] + list(f.get('not_shown', []))
    own += [str(v) for v in _strs(nl)]
    own += [g['required_item'] + ' ' + g['why_required'] for g in d['gaps'] if re.search(r'board members|housing authority directors|not matched|complex existed|person id', (g['required_item'] + ' ' + g['why_required']).lower())]
    for ed, (nm, t) in eds.items():
        i = t.find("<div class='finding names'")
        j = t.find("<div class='finding", i + 10) if i >= 0 else -1
        if i >= 0:
            # table cells quote records; the section's headings, lead, notes and count labels are the bundle's writing
            sec = re.sub(r"<table class='ents names'.*?</table>", ' ', t[i:j if j > i else len(t)], flags=re.S)
            own += _block_text(sec).split('\n')
        for dfn in titles7:
            k_ = t.find(f"<div class='finding' data-definition='{dfn}'>")
            if k_ >= 0:
                pg = t[k_:t.find("<div class='finding", k_ + 10)]
                own += _block_text(re.sub(r"<table class='ents'.*?</table>", ' ', pg, flags=re.S)).split('\n')
    sents = [s_ for l in own for s_ in _sentences(l) if s_.strip()]
    low_all = '\n'.join(sents).lower()
    h48 = [s_ for s_ in sents if 'attention line' in s_.lower() and re.search(r'\b(owner|taxpayer)s?\b', s_, re.I) and not NEG.search(s_)]
    X['X48'] = (not h48 and 'the attention line on the tax account' in low_all and not ({'owner', 'taxpayer'} & {w for f_ in FIELDS['county_tax_account_attention_line'] for w in f_.split('_')}),
                f"{len(h48)} lines call an attention line the owner or the taxpayer; the line is written as 'the attention line on the tax account'")
    assert_re = re.compile(r'\b(contact|contacts|buyer|buyers|seller|sellers|deed part(y|ies)|name|names)\b[^.;:]{0,80}\b(is|are|was|were)\s+(the\s+|an?\s+|its\s+|their\s+)?(current\s+)?(landlord|owner)s?\b', re.I)
    h49 = [s_ for s_ in sents if assert_re.search(s_) and not NEG.search(s_)]
    X['X49'] = (not h49 and 'registered property contact' in low_all and bool(re.search(r'latest recorded buyer', low_all)),
                f"{len(h49)} names lines call a contact or a deed party the landlord or the owner as a fact; a Seattle contact is 'the registered property contact'")
    h50 = [s_ for s_ in sents if re.search(r'same person|same owner|the same individual|controlled by', s_, re.I)]
    grp_ok = all((FD.get(x) or {}).get('status') == 'candidate' and (FD.get(x) or {}).get('visibility') == 'admin' and (FD.get(x) or {}).get('label') == 'shared_detail_not_identity' for x in titles7)
    deed_ids = {r['record_id'] for r in deed}
    grp_src = all(set(fl(r)['deed_party_record_ids']) <= deed_ids for r in bgrp)
    joined = sum(1 for r in d['records'] if r['stream'] not in NS and any(v in nrec_ids for v in _strs(fl(r))))
    X['X50'] = (not h50 and grp_ok and grp_src and joined == 0,
                f"{len(h50)} names lines say 'same person', 'same owner', 'the same individual' or 'controlled by'; the two group findings are candidate, admin and labeled; "
                f"{joined} records outside the names streams point at a names record")
    h54 = [s_ for s_ in sents if re.search(r'\b(guilty|fraud\w*|convicted|conviction)\b', s_, re.I)]
    X['X54'] = (not h54 and 'hud excluded' in low_all and bool(re.search(r'a case filed|filing is an allegation|case[s]? the united states brought|sued', low_all)),
                f"{len(h54)} lines of the bundle's own writing say guilty, fraud or convicted; an exclusion row is written as 'HUD excluded'")

    # ---------------------------------------------------------------- X46, SCREEN, BLOCKED: the harmed side
    probs, det46 = [], ''
    if any(r['stream'].startswith('wa_ag') and 'Tenant' in str(fl(r).get('businesscategory')) for r in d['records']): probs.append('a record of the tenant category is carried')
    # Reading fixed after the first grade: a name field is a field of a record. The first reading took every key of every data file, and a
    # split's label ('plaintiff', beside 'defendant', in a count) is not a field that holds a name.
    rkeys = set()

    def _rk(o):
        if isinstance(o, dict):
            for a_, b_ in o.items():
                rkeys.add(a_); _rk(b_)
        elif isinstance(o, list):
            for b_ in o:
                _rk(b_)
    for r in d['records']:
        _rk(fl(r))
    if {'complainant', 'complainant_name', 'consumer_name', 'plaintiff', 'first_plaintiff_as_filed', 'tenant', 'tenant_name', 'resident_name', 'applicant_name'} & rkeys:
        probs.append('a record field for a complainant, consumer, plaintiff, tenant, resident or applicant name')
    ag_p = os.path.join(inp, 'wa_ag_all.csv') if inp else None
    screen_ag = None
    if ag_p and os.path.exists(ag_p):
        t_names, c_names = set(), set()
        carried_cats = {fl(x)['businesscategory'] for x in by.get('wa_ag_complaint', [])}   # the categories the bundle carries (never the tenant category: PRIVACY)
        with open(ag_p, newline='', encoding='utf-8') as fh:
            for r in csv.DictReader(fh):
                c = r['businesscategory'].strip()
                if 'MH Tenant' in c:
                    if norm(r['business']): t_names.add(norm(r['business']))
                elif c in carried_cats and norm(r['business']):
                    c_names.add(norm(r['business']))
        screen_ag = sorted(t_names - c_names)
    everything = None
    if screen_ag is not None or raw.get('blocked'):
        sealed = ''.join(_rd(os.path.join(rt, f)) for rt, _, fs in os.walk(B) for f in fs if f != 'export_meta.json')
        everything = (sealed + '\n'.join(t for _, t in eds.values())).lower()
        del sealed

    def _lit(strings):
        """Read as shared check 9 reads: anywhere inside the text, case ignored, over every sealed file and the editions given. Returns the
        strings that occur, the name values of names streams that hold one, and the strings still found once every written form of those
        values is taken out of the text (an occurrence anywhere else)."""
        found = [n for n in strings if n in everything]
        vals = set()
        if found:
            for s_ in NS:
                for r in by.get(s_, []):
                    for k_ in NAME_FIELDS.get(s_, ()):
                        for v in _strs(fl(r).get(k_)):
                            lv = v.lower()
                            if any(n in lv for n in found):
                                vals.add(v)
        rest = everything
        for v in sorted(vals, key=len, reverse=True):
            for form in {v.lower(), _html.escape(v, quote=True).lower(), _html.escape(v, quote=False).lower(), json.dumps(v)[1:-1].lower(), json.dumps(v, ensure_ascii=False)[1:-1].lower()}:
                rest = rest.replace(form, ' ')
        return found, vals, [n for n in found if n in rest]

    # the names each names source publishes, as the key's recount reads them (case ignored, runs of spaces one), from the sealed records
    SRC = {'king_county_deed_parties_named': ('county_deed_party_named', lambda f: [f['party_as_recorded']]),
           'king_county_attention_lines': ('county_tax_account_attention_line', lambda f: [f['attention_line_as_published']]),
           'seattle_registered_property_contacts': ('seattle_registration_contact_name', lambda f: [f['property_contact_name_as_published']]),
           'hud_individuals': ('hud_participant_individual', lambda f: list(f['individual_names_as_listed'])),
           'sam_hud_excluded_individuals': ('sam_hud_excluded_individual', lambda f: [' '.join(str(f.get(c_) or '') for c_ in ('Name', 'Prefix', 'First', 'Middle', 'Last', 'Suffix') if str(f.get(c_) or '').strip()),
                                                                                    f"{f['First']} {f['Last']}", f"{f['Last']} {f['First']}"]),
           'federal_court_named_defendants': ('fjc_443_individual_defendant_named', lambda f: [f['first_defendant_as_filed']])}
    _srcv = {}

    def _inside(strings):
        whole, part, by_src = set(), set(), {}
        for src, (stream, get) in SRC.items():
            if src not in _srcv:
                vs = {norm(v) for r in by.get(stream, []) for v in get(fl(r)) if norm(v)}
                _srcv[src] = (vs, '\n'.join(vs))
            vs, blob = _srcv[src]
            a_ = {n for n in strings if n in blob and any(n in v for v in vs)}
            w_ = {n for n in a_ if any(_wbl(n, v) for v in vs)}
            whole |= w_; part |= a_ - w_
            by_src[src] = {'as_whole_words': len(w_), 'only_inside_a_longer_word': len(a_ - w_)}
        return whole, part - whole, by_src

    if not sv:
        # key v0.7 as first written: no name of the tenant category in any sealed file or edition, read as whole words
        if screen_ag is not None:
            found = [n for n in screen_ag if n in everything and re.search(r'(?<![a-z])' + re.escape(n) + r'(?![a-z])', everything)]
            if found: probs.append(f'{len(found)} of the {len(screen_ag)} names found only in the tenant category are in a sealed file or edition')
            det46 = f'{len(screen_ag)} names found only in the tenant category looked for: {len(found)} found (not printed)'
            X['X46'] = (not probs, '; '.join(probs) or det46)
        else:
            X['X46'] = (False if probs else None, '; '.join(probs) or 'the Attorney General file was not given (--inputs), so the tenant-category names were not looked for')
    else:
        # key v0.8 (screen_v0_8). The screen list is complete; a protected name string that a county or city file also publishes is carried as
        # that source writes it, never from the complaint or the court file; the key states how many strings that is and SCREEN counts them again.
        A, Cq = sv['attorney_general_tenant_category'], sv['federal_court_refused_first_listed_names']
        sb_, seen_ = [], []
        c_screen = None
        if screen_ag is not None:
            w_, p_, bs_ = _inside(screen_ag)
            got = {'strings': len(screen_ag), 'inside_a_name': len(w_ | p_), 'as_whole_words': len(w_), 'only_inside_a_longer_word': len(p_), 'by_source': bs_}
            sb_ += [f'Attorney General half: {k_} {got[k_]!r} vs key {A.get(k_)!r}' for k_ in got if got[k_] != A.get(k_)]
            seen_.append(f"{len(screen_ag)} names found only in the tenant category, {got['inside_a_name']} also text inside a name a names source publishes")
            f_ag, v_ag, l_ag = _lit(screen_ag)
            if l_ag: probs.append(f'{len(l_ag)} tenant-category name strings occur outside a name a names stream carries from its own source')
            if len(f_ag) != A['inside_a_name']: probs.append(f"{len(f_ag)} tenant-category name strings occur in a sealed file or edition; the key says {A['inside_a_name']}")
            det46 = (f"{len(screen_ag)} names found only in the tenant category: no record or name field of that category is carried; {len(f_ag)} of the strings is also text "
                     f"inside a name a names stream carries from its own source (key {A['inside_a_name']}), and none occurs anywhere else (not printed)")
            X['X46'] = (not probs, '; '.join(probs) or det46)
        else:
            X['X46'] = (False if probs else None, '; '.join(probs) or 'the Attorney General file was not given (--inputs), so the tenant-category names were not looked for')
        if CS is not None:
            c_screen = sorted(set(CS['long']) - CS['named_keys'])
            w_, p_, bs_ = _inside(c_screen)
            side_of = lambda ns_: {sd: sum(1 for n in ns_ if sd in CS['long'][n]) for sd in ('plaintiff', 'defendant')}
            got = {'refused_first_listed_fields': CS['fields'], 'distinct_names_of_2_or_more_tokens_and_8_or_more_characters': len(CS['long']),
                   'of_which_first_listed_defendants_the_court_rule_names': len(set(CS['long']) & CS['named_keys']), 'named_defendant_name_keys': len(CS['named_keys']),
                   'strings': len(c_screen), 'inside_a_name': len(w_ | p_), 'as_whole_words': len(w_), 'only_inside_a_longer_word': len(p_),
                   'inside_a_name_by_side': side_of(w_ | p_), 'as_whole_words_by_side': side_of(w_), 'by_source': bs_}
            sb_ += [f'court half: {k_} {got[k_]!r} vs key {Cq.get(k_)!r}' for k_ in got if got[k_] != Cq.get(k_)]
            seen_.append(f"{len(c_screen)} refused first-listed court names of 2 or more words, {got['inside_a_name']} also text inside a name a names source publishes "
                         f"({got['inside_a_name_by_side']['plaintiff']} of them a plaintiff)")
        bl = None
        if raw.get('blocked'):
            bl = {x.strip().lower() for x in open(raw['blocked'], encoding='utf-8') if x.strip() and not x.startswith('#')}
        if bl is not None and screen_ag is not None and c_screen is not None:
            # A refused court form may be left off the list only where it is part of an organization or place name that a record outside the
            # names streams and the court streams carries (the screen rule since key v0.5). Each form left off is tested here.
            _court = ('fjc_443_case_record', 'fjc_443_party_org_name', 'hud_court_name_match', 'fjc_443_individual_defendant_named')
            outside = {r['entity_id'] for r in d['records'] if r['stream'] not in NS}
            sysn = '\n'.join([str(e_.get('name_as_listed') or '').lower() for e_ in d['entities'] if e_['entity_id'] in outside
                              and not e_['entity_id'].startswith(('fjc_443_record:', 'sam_exclusion:', 'shared_name_', 'county_deed_party:'))]
                             + [e_['entity_id'].split(':', 1)[1].lower() for e_ in d['entities'] if e_['entity_id'].startswith('court_party_org_name:')])
            onc = [json.dumps(fl(r), ensure_ascii=False) for r in d['records'] if r['stream'] not in _court and r['stream'] not in NS]
            onc += [json.dumps(x, ensure_ascii=False) for k_ in ('documents', 'gaps', 'law', 'quotes') for x in d.get(k_, [])]
            onc += [json.dumps(e_, ensure_ascii=False) for e_ in d['entities'] if e_['entity_id'] in outside
                    and not e_['entity_id'].startswith(('fjc_443_record:', 'court_party_org_name:', 'shared_name_', 'county_deed_party:'))]
            onc += [json.dumps({k_: v for k_, v in (man.get(part_) or {}).items() if k_ not in _court}, ensure_ascii=False) for part_ in ('record_streams', 'record_columns_kept')]
            onc = ' '.join(' '.join(onc).lower().split())
            off = set(c_screen) - bl
            unexplained = [n for n in off if not (n in sysn or (n in onc and re.search(r'(?<![a-z0-9])' + re.escape(n), onc)))]
            if set(screen_ag) - bl: sb_.append(f'{len(set(screen_ag) - bl)} tenant-category names are not on the screen list given')
            if unexplained: sb_.append(f'{len(unexplained)} refused court names are off the list given and are not part of an organization or place name another record carries')
            if bl - set(screen_ag) - set(c_screen): sb_.append(f'{len(bl - set(screen_ag) - set(c_screen))} lines of the list given are neither a tenant-category name nor a refused court name')
            seen_.append(f'the list given holds {len(bl)}: every tenant-category name and every refused court name but {len(off)} that are part of an organization or place name another record carries')
        if screen_ag is None or c_screen is None or bl is None:
            put('SCREEN', False if sb_ else None, '; '.join(sb_) or 'needs the Attorney General file (--inputs), the court cut (--courts) and the screen list (--blocked); ' + '; '.join(seen_))
        else:
            put('SCREEN', not sb_, '; '.join(sb_) or '; '.join(seen_) + ' (counts equal the key; nothing printed)')
        if bl is not None:
            f_, v_, l_ = _lit(sorted(bl))
            put('BLOCKED', not l_, f'{len(bl)} names screened, read anywhere inside the text of every sealed file and edition given: {len(f_)} occur, each only inside a name a '
                f'names stream carries from its own source ({len(v_)} such values); {len(l_)} occur anywhere else (names not printed)')
        else:
            put('BLOCKED', False, 'no blocked-name list given')
    everything = None

    # ---------------------------------------------------------------- X56: nobody is called a person on the organization rule alone (key v0.8)
    if 'X56' in trap:
        k8 = K['kind_v0_8']
        kinds = collections.Counter(fl(r)['kind'] for r in deed)
        h56 = [s_ for s_ in sents if re.search(r"\b(part(y|ies)|buyers?|sellers?|entr(y|ies)|names?|defendants?)\b[^.;:]{0,90}\b(is|are|was|were)\s+(a\s+|an\s+|all\s+)?(natural\s+)?(person|persons|people|individuals?)\b", s_, re.I)
               and not NEG.search(s_)]
        # Reading widened 2026-12-21, before the sixth version was placed: the first reading looked only at the names sections, and passed a
        # bundle whose court findings said "an individual is named only as the first-listed defendant ..." and whose admin edition headed the
        # court table "Individuals the United States sued ...". The key's check covers every line of the bundle's own writing about names,
        # so every report line outside a table row, every finding's statement and not-shown lines, every gap and both editions (tables
        # left out: their cells quote records) are read for a court defendant spoken of as an individual, a person or people.
        wide = [l for t in rep.values() for l in t.splitlines() if not l.startswith('|')]
        wide += [x for f in d['findings'] for x in [f.get('statement', '')] + list(f.get('not_shown', []))]
        wide += [g['required_item'] + '. ' + g['why_required'] for g in d['gaps']]
        for ed, (nm, t) in eds.items():
            wide += _block_text(re.sub(r"<table.*?</table>", ' ', t, flags=re.S)).split('\n')
        w56 = sorted(set(court_person_lines(wide)))
        lim = ' '.join(k8['limitation_line_must_contain'].lower().split())
        places = {'synopsis': ' '.join(syn.lower().split()), **{nm: ' '.join(_block_text(t).lower().split()) for nm, t in eds.values()}}
        lacking = sorted(k_ for k_, t in places.items() if lim not in t)
        bad56 = []
        if set(kinds) - set(ET['T43']['split']['by_kind']) or 'person' in kinds: bad56.append('a deed party record has a kind the key does not list')
        if k8['kind'] not in kinds or KIND_OTHER != k8['kind']: bad56.append("the key's kind for a name the rule does not read is not the records' kind")
        if h56: bad56.append(f'{len(h56)} lines of the bundle\'s own writing call a party, a name or a defendant a person as a fact')
        if w56: bad56.append(f'{len(w56)} sentences of the reports, findings, gaps or editions speak of a court defendant as an individual or a person: ' + ' | '.join(x[:110] for x in w56[:3]))
        if lacking: bad56.append(f'the limitation line is not in: {lacking}')
        X['X56'] = (not bad56 if len(eds) == 2 else (False if bad56 else None),
                    '; '.join(bad56) or f"{kinds[k8['kind']]:,} deed entries carry the kind {k8['kind']}; no line calls one a person as a fact; the limitation line is in the synopsis"
                    + (' and both editions' if len(eds) == 2 else ' (both editions were not given, so the item is not graded)'))

    for k in sorted(X):
        put(k, X[k][0], trap.get(k, k) + ' [' + X[k][1] + ']')

    # ---------------------------------------------------------------- synopsis section
    s7 = K['synopsis']['v0_7']
    sec = ''
    mh = next((l for l in syn.splitlines() if l.startswith('## ') and s7['section'] in l), None)
    if mh:
        sec = syn.split(mh, 1)[1].split('\n## ', 1)[0]
    sb = [] if sec else ['no section ' + s7['section']]
    sb += [f'lacks "{w}"' for w in s7['must_contain'] if w.lower() not in sec.lower()]
    stx = re.sub(r'\[[A-Z]:[^\]]+\]', ' ', sec)
    num = lambda v: re.search(r'(?<![\d,.])' + re.escape(f'{v:,}') + r'(?![\d,]|\.\d)', stx) is not None
    for tid in s7['numbers_must_equal_totals_add']:
        v = ET[tid]['value']
        sb += [f'{tid} {x:,} not in the section' for x in (v if isinstance(v, list) else [v]) if not num(x)]
    if not num(s43['counted_not_named']): sb.append('T43 counted-not-named value not in the section')
    for v in (e50['value'], e50['split']['registrations_under_those_names']):
        if num(v): sb.append('states an admin-only number')
    for v, noun in ((e49['value'], r'(names|people|buyers)'), (e49['split']['parcels'], r'parcels'), (e48['value'], r'(individual|defendant|people|person|first)')):
        if re.search(rf'(?<![\d,]){v:,} {noun}', stx): sb.append('states an admin-only number')
    af12 = {f['finding_id'][:12] for f in d['findings'] if f.get('visibility') == 'admin'}
    ar12 = {r['record_id'][:12] for r in d['records'] if r.get('visibility') == 'admin'}
    if any((k_ == 'F' and v[:12] in af12) or (k_ == 'R' and v[:12] in ar12) for k_, v in re.findall(r'\[(R|F):([0-9a-f]+)\]', sec)): sb.append('cites an admin-only item')
    people = set()
    for s in ('county_deed_party_named', 'hud_participant_individual', 'fjc_443_individual_defendant_named'):
        for r in by.get(s, []):
            for k_ in NAME_FIELDS[s]:
                people |= {' '.join(v.split()).lower() for v in _strs(fl(r).get(k_))}
    people |= {f"{fl(r)['First']} {fl(r)['Last']}".lower() for r in sami} | {f"{fl(r)['Last']} {fl(r)['First']}".lower() for r in sami} | {f"{fl(r)['Last']}, {fl(r)['First']}".lower() for r in sami}
    people = {n for n in people if len(n) >= 8 and len(n.split()) >= 2}
    slow = ' '.join(syn.lower().split())
    swords = set(re.findall(r'[a-z0-9&]+', slow))
    # reading fixed after the first grade: a text another record carries in another role (a state's name in a gap, a HUD property's name) is
    # in the synopsis in that role; it is set aside, counted in the detail
    in_syn = [n for n in people if set(re.findall(r'[a-z0-9&]+', n)) <= swords and _wb(n, slow)]
    named_in_syn = sum(1 for n in in_syn if not _wb(n, other_role))
    if named_in_syn: sb.append(f'{named_in_syn} names of people in the synopsis')
    put('NM_SYN', not sb, '; '.join(sb) or f"section '{s7['section']}': every required phrase, T43 to T47 and the counted value, no admin-only number or citation, none of "
        f"{len(people):,} names from the names streams ({len(in_syn) - named_in_syn} of those texts are in the synopsis in another role another record carries)")

    # ---------------------------------------------------------------- cross-vector view
    vb = []
    ns_row = next((x for x in CV if x['view'] == 'not_shown'), {})
    for dfn, phrase in K['expected_cross_vector']['v0_7']['findings_touching_no_property_add'].items():
        if dfn not in ns_row.get('findings_touching_no_property', []) or not any(phrase in l for l in ns_row.get('not_shown', [])):
            vb.append('not-shown lacks ' + dfn.split('.')[-1][:30])
    if cell_ids & nrec_ids: vb.append(f'{len(cell_ids & nrec_ids)} property cells cite a names record')
    if any(x['view'] in ('finding_property_set', 'finding_overlap') and set([x.get('finding')] + list(x.get('findings', []))) & set(titles7) for x in CV):
        vb.append('a name-group finding has a property set or an overlap box')
    put('NM_VECTORS', not vb, '; '.join(vb) or 'the two name-group findings sit outside the property grid with the key\'s phrases; no property cell cites a names record')

    # ---------------------------------------------------------------- editions: the section, its tables, the two pages
    R7 = K['expected_entity_tables']['rules_v0_7']
    if len(eds) == 2:
        pb = []
        cells = lambda row: [' '.join(_html.unescape(re.sub(r'<[^>]+>', ' ', c)).split()) for c in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', row, re.S)]
        numv = lambda s_: int(re.sub(r'[^\d-]', '', s_) or 0)
        for ed, (nm, t) in eds.items():
            pub = ed == 'public'
            i = t.find("<div class='finding names' data-section='people-the-records-name'>")
            iv = t.find("<div class='finding vectors'>")
            pages = [m_.start() for m_ in re.finditer(r"<div class='finding' data-definition='", t)]
            if t.count("<div class='finding names'") != 1 or i < 0:
                pb.append(f'{nm} has no names section, or more than one'); continue
            if not (max(pages or [0]) < i < iv): pb.append(f'{nm} the names section is not after the finding pages and before the vectors view')
            sec_h = t[i:iv]
            if f"<h2>{_html.escape(K['packet_format']['v0_7']['section_title'], quote=False)}</h2>" not in sec_h: pb.append(f'{nm} section title')

            def ents(stream):
                m_ = re.search(rf"<table class='ents names' data-stream='{stream}' data-rows='(\d+)'>(.*?)</table>", sec_h, re.S)
                return (int(m_.group(1)), [cells(x) for x in re.findall(r'<tr[^>]*>(.*?)</tr>', m_.group(2), re.S)[1:]]) if m_ else (None, [])

            def counts(stream):
                out = {}
                for tb in re.findall(rf"<table class='counts names' data-stream='{stream}'>(.*?)</table>", sec_h, re.S):
                    for k_, v in re.findall(r"<tr data-k='([^']*)'>.*?<td class='num'>([^<]*)</td>", tb, re.S):
                        out[_html.unescape(k_)] = numv(v)
                return out
            n_, rows = ents('hud_participant_individual')
            if n_ != sum(e46['value']) or len(rows) != n_ or [r_[0] for r_ in rows] != sorted((r_[0] for r_ in rows), key=int): pb.append(f'{nm} HUD individuals table {n_}/{len(rows)} rows, participant ID order')
            elif sorted(r_[0] for r_ in rows) != sorted(fl(r)['participant_id'] for r in hudi): pb.append(f'{nm} HUD individuals table does not list the records\' participant IDs')
            n_, rows = ents('sam_hud_excluded_individual')
            if n_ != e47['value'] or len(rows) != n_ or [r_[0] for r_ in rows] != sorted(fl(r)['SAM Number'] for r in sami): pb.append(f'{nm} excluded individuals table {n_}/{len(rows)} rows, SAM Number order')
            n_, rows = ents('sam_hud_exclusion_notes')
            if n_ != len(notes) or len(rows) != n_ or [r_[0] for r_ in rows] != sorted(fl(r)['SAM Number'] for r in notes): pb.append(f'{nm} firm notes table {n_}/{len(rows)} rows, SAM Number order')
            for s in ('county_deed_party_named', 'county_tax_account_attention_line', 'seattle_registration_contact_name'):
                if f"data-stream='{s}' data-rows=" in t: pb.append(f'{nm} prints a row per {s} record')
            c_ = counts('county_deed_party_named')
            want_c = {**s43['by_clause'], **s43['by_kind'], 'buyers': s43['buyers'], 'sellers': s43['sellers'], **s43['by_decade_of_document_date'], 'counted_not_named': s43['counted_not_named']}
            if {k_: c_.get(k_) for k_ in want_c} != want_c: pb.append(f'{nm} deed party counts differ from T43')
            ds = s43.get('named_sellers_on_distress_marked_sales')
            if ds and (c_.get('distress_sellers') != ds['value'] or any(c_.get('distress_' + k_) != v for k_, v in ds['by_parcel'].items())): pb.append(f'{nm} distress-marked seller counts differ from T43')
            sh = s43.get('shapes_of_' + KIND_OTHER)
            if sh and any(c_.get('shape_' + k_) != sh[k_] for k_ in ('one_word', 'with_a_digit', 'with_an_ampersand')): pb.append(f'{nm} shape counts differ from T43')
            c_ = counts('county_tax_account_attention_line')
            if (c_.get('value'), c_.get('parcels'), c_.get('distinct_lines')) != (e44['value'], e44['split']['parcels'], e44['split']['distinct_lines']): pb.append(f'{nm} attention line counts differ from T44')
            c_ = counts('seattle_registration_contact_name')
            if (c_.get('value'), c_.get('blank'), c_.get('distinct_names')) != (e45['value'], e45['split']['blank'], e45['split']['distinct_names']): pb.append(f'{nm} Seattle contact counts differ from T45')
            n_, rows = ents('fjc_443_individual_defendant_named')
            if pub:
                if n_ is not None or 'fjc_443_individual_defendant_named' in sec_h.replace("data-held='fjc_443_individual_defendant_named'", ''): pb.append(f'{nm} prints the named court defendants table')
                if not re.search(r'admin edition|left out of this public edition|leaves out', _block_text(sec_h), re.I): pb.append(f'{nm} does not say the court table is left out')
            elif n_ != e48['value'] or len(rows) != n_ or [r_[2] for r_ in rows] != sorted(r_[2] for r_ in rows): pb.append(f'{nm} named court defendants table {n_}/{len(rows)} rows, filing date order')
            # the two pages
            order = re.findall(r"<div class='finding' data-definition='([^']+)'>", t)
            if pub:
                if set(order) & set(titles7): pb.append(f'{nm} prints a name-group page')
            else:
                if order[-2:] != list(titles7): pb.append(f'{nm} the two name-group pages are not last, in the key\'s order')
                for dfn, title in titles7.items():
                    k_ = t.find(f"<div class='finding' data-definition='{dfn}'>")
                    pg = t[k_:t.find("<div class='finding", k_ + 10)] if k_ >= 0 else ''
                    if f'<h2>{_html.escape(title, quote=False)}</h2>' not in pg: pb.append(f'{nm} title of {dfn.split(".")[-1][:28]}')
                    m_ = re.search(rf"<table class='ents' data-finding='{re.escape(dfn)}' data-rows='(\d+)'>(.*?)</table>", pg, re.S)
                    rws = [cells(x) for x in re.findall(r'<tr[^>]*>(.*?)</tr>', m_.group(2), re.S)[1:]] if m_ else []
                    if dfn == list(titles7)[0]:
                        if not m_ or int(m_.group(1)) != e49['value'] or len(rws) != e49['value']: pb.append(f'{nm} buyer-name table rows')
                        elif len({r_[0] for r_ in rws}) != e49['value']: pb.append(f'{nm} buyer-name rows not one per name')
                    else:
                        big = sorted(fl(r)['name_text'] for r in cgrp if fl(r)['registrations'] >= 10)
                        if not m_ or int(m_.group(1)) != len(big) or len(rws) != len(big): pb.append(f'{nm} contact-name table rows {m_.group(1) if m_ else None} vs {len(big)} names on 10 or more registrations')
                        if f"data-printed='{len(big)}'" not in pg or f"data-groups='{e50['value']}'" not in pg: pb.append(f'{nm} contact-name page does not state the printed and the total number of groups')
            # admin-only totals
            trs = re.findall(r"<tr data-total='(T\d+)'>", t)
            adm_t = [x['id'] for x in man['totals'] if x.get('visibility') == 'admin']
            if pub and (set(trs) & set(adm_t) or f"data-held-counts='{len(adm_t)}'" not in t): pb.append(f'{nm} prints an admin-only count, or does not say how many it leaves out')
            if not pub and not set(adm_t) <= set(trs): pb.append(f'{nm} lacks an admin-only count row')
        put('NM_PACKET', not pb, '; '.join(pb[:4]) or "both editions: the section after the finding pages and before the vectors view; individuals' tables in ID order; deed, attention line "
            "and contact counts equal T43 to T45; court table, name-group pages and three counts in the admin edition only")
    else:
        put('NM_PACKET', None if not eds else False, 'no readable editions given' if not eds else 'needs both editions')

    # ---------------------------------------------------------------- the public edition prints no name found only in the names streams
    if 'public' in eds:
        only_streams = ('county_deed_party_named', 'county_tax_account_attention_line', 'county_buyer_person_name_group', 'seattle_registration_contact_name',
                        'seattle_contact_name_group', 'fjc_443_individual_defendant_named')
        cand = set()
        for s in only_streams:
            for r in by.get(s, []):
                for k_ in NAME_FIELDS[s]:
                    cand |= {' '.join(v.split()) for v in _strs(fl(r).get(k_))}
        cand = {n for n in cand if len(n) >= 8 and len(n.split()) >= 2}
        printed_both = {' '.join(v.split()).lower() for s in ('hud_participant_individual', 'sam_hud_excluded_individual', 'sam_hud_exclusion_notes') for r in by.get(s, []) for v in _strs(fl(r))}
        other = [json.dumps(fl(r), ensure_ascii=False) for r in d['records'] if r['stream'] not in NS]
        other += [json.dumps(x, ensure_ascii=False) for k_ in ('documents', 'gaps', 'law', 'quotes') for x in d.get(k_, [])]
        other += [json.dumps(e_, ensure_ascii=False) for e_ in d['entities'] if not e_['entity_id'].startswith(('county_deed_party:', 'shared_name_deed_buyer_person:', 'shared_name_seattle_contact:'))]
        other = ' '.join(' '.join(other).lower().split())
        ptxt = ' '.join(_block_text(eds['public'][1]).split())
        plow = ptxt.lower()
        pwords = set(re.findall(r'[a-z0-9&]+', plow))
        maybe = [n for n in cand if set(re.findall(r'[a-z0-9&]+', n.lower())) <= pwords and n in ptxt and _wb(n.lower(), plow)]
        hit = [n for n in maybe if n.lower() not in printed_both and not _wb(n.lower(), other)]
        put('NM_PUBLIC', not hit, f"{len(cand):,} deed party, attention line, Seattle contact and named court defendant texts of 2 or more words looked for in the public edition: "
            f"{len(maybe)} occur, {len(maybe) - len(hit)} of those also carried by another record of the bundle in another role, {len(hit)} found only in the names streams (not printed)")
    else:
        put('NM_PUBLIC', None, 'no public edition given')
