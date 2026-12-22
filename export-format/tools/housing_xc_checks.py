"""Grader checks for the housing exclusions and federal-court layer (key WA v0.5, bundle builder 0.6.0), shared by the Washington
grader (grade_housing_key.py) and the national grader (grade_housing_national.py), the way housing_packet_checks.py is.

Written 2026-12-21, after key WA v0.5 was committed (atlas 0ef54a0) and after the first Washington v4 build; every expected value
is read from the key given, and the organization rule's word list is read from the key's own privacy rule text, so this file holds
no number of its own. The raw SAM extract and the court cut are optional: with them, X26 and X27 look for the people's names
themselves; without them those two items are graded on the record structure only, and say so.

run(B, d, rep, man, totals, readable, put, K, raw) adds items XC_*, X21-X31 to the grader's results through put().

Key WA v0.7 (people a government record names, 2026-12-21) restates X26 and X27 and one field of the exclusion finding. Where the key
given holds 'decided_names', those items are read as v0.7 writes them; with any earlier key every line below reads as it did. The v0.7
readings were written after the first sixth-version build, which the v0.5 readings could not grade: X26 failed because the people the key
now names were found, and X27 passed only because the named defendants' own stream counted as 'another source'.
  * exclusion finding: individuals_named and individuals_held_back_by_the_marker_screen as the key gives them, and no
    individuals_counted_not_named field.
  * X23: a name a names stream publishes (a Seattle contact, a deed party) is published text, not the bundle calling anything clean;
    such values are taken out of the text before the words are looked for, as entity names already are.
  * X26: an individual HUD excluded is carried only in sam_hud_excluded_individual; no Address 1 to 4, Zip Code or NPI key is in any
    sealed data file; no individual record carries a Unique Entity ID or CAGE key; First, Middle and Last are keys of that stream alone
    and Cross-Reference of that stream and sam_hud_exclusion_notes. With the raw extract: the records are exactly the HUD individual rows
    of the state the marker screen does not match, with the row's own values in every kept column; the SAM Number of a row the screen
    matches, and of an individual another agency excluded with that state, is in no sealed file or edition; and no such individual's
    Address 1 or Unique Entity ID (6 or more characters) is.
  * X27: the first-listed defendants the court rule names (stream fjc_443_individual_defendant_named) are taken out of the refused names
    looked for; that stream counts as a court stream, so it can no longer explain a refused name found elsewhere; and no other court
    record carries a refused name. Whether each named row meets the court rule on the raw file is X53's check (housing_names_checks.py).
"""
import collections, csv, hashlib, io, json, os, re, zipfile

def _rd(p):   # a sealed file's text; a compact .gz file is opened, so no screen passes it unread
    import gzip
    return (gzip.open(p, 'rt', encoding='utf-8', errors='replace') if p.endswith('.gz') else open(p, encoding='utf-8', errors='replace')).read()

fp = lambda xs: hashlib.sha256('|'.join(xs).encode()).hexdigest()[:16]


def name_key(s):
    s = (s or '').strip().upper()
    s = re.sub(r'\b([A-Z])\.(?=[A-Z]\.)', r'\1', s)
    s = s.replace('.', ' ').replace(',', ' ')
    return ' '.join(s.split())


def court_key(s):
    return re.sub(r'(^| )(ET AL|ETAL)( .*)?$', '', name_key(s)).strip()


def org_rule_from_key(K):
    txt = K['privacy_rules']['organization_rule']
    words = set(txt.split('Word list: ', 1)[1].split('. Words left out', 1)[0].split())
    gov = {'US', 'U S', 'U S A', 'USA'}

    def is_org(s):
        t = re.sub(r'[^A-Z0-9&]', ' ', court_key(s)).split()
        if not t:
            return False
        j = ' '.join(t)
        if j in gov or 'UNITED STATES' in j or 'REAL ESTATE' in j or any(w in words for w in t):
            return True
        return len(t[-1]) >= 5 and any(w.startswith(t[-1]) and w != t[-1] for w in words)
    return is_org


GROUP = {**{c: 'transferred_or_remanded' for c in ('0', '1', '10', '11')}, **{c: 'dismissal' for c in ('2', '3', '12', '13', '14')},
         **{c: 'judgment' for c in ('4', '5', '6', '7', '8', '9', '15', '16', '17', '18', '19', '20')}}


def _leaves(o):
    if isinstance(o, dict):
        for v in o.values():
            yield from _leaves(v)
    elif isinstance(o, list):
        for v in o:
            yield from _leaves(v)
    else:
        yield o


def _kv_leaves(o, key=None):
    """(field name, value) for every text or number at any depth; a value inside a list or dict keeps the name of the field that holds it."""
    if isinstance(o, dict):
        for k, v in o.items():
            yield from _kv_leaves(v, key if key is not None else k)
    elif isinstance(o, list):
        for v in o:
            yield from _kv_leaves(v, key)
    else:
        yield key, o


MARK_FIELDS = ('Additional Comments', 'Cross-Reference', 'Exclusion Type', 'Exclusion Program')


_REC_NO = re.compile(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}')
_REC_NO_MID = re.compile(r'-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-')


def _found(values, text):
    """The values that occur in the text as a plain substring: the same answer as {x for x in values if x in text}.
    A value with the shape of SAM.gov's record number (8-4-4-4-12 hexadecimal) can only begin 8 characters before a place where the text has that shape's
    three inner hyphens, so those values are looked up at each such place and the text is read once, not once per value. (Two such places cannot overlap
    for a value of that shape: the 8 characters before the later one would hold a hyphen of the earlier one.) Any other value is searched for directly."""
    values = set(values)
    shaped = {x for x in values if _REC_NO.fullmatch(x)}
    hit = {x for x in values - shaped if x in text}
    if shaped:
        for m in _REC_NO_MID.finditer(text):
            c = text[m.start() - 8:m.start() + 28] if m.start() >= 8 else ''
            if c in shaped:
                hit.add(c)
    return hit


def _x26_v07(K, d, by, keys, everything, raw, st):
    """X26 as key v0.7 restates it. Returns (pass, detail). Nothing found is printed: counts only."""
    sam = by.get('sam_hud_exclusion', [])
    ind = by.get('sam_hud_excluded_individual', [])
    notes = by.get('sam_hud_exclusion_notes', [])
    kept = [c.strip() for c in K['streams_v0_7']['fields_kept']['sam_hud_excluded_individual'].split('. Left out')[0].replace(' and ', ', ').split(', ')]
    kept = [c for c in kept if c and c != 'as listed']   # the key's sentence ends '... and Additional Comments, as listed'
    probs = []
    if any(r['fields']['Classification'] == 'Individual' for r in sam):
        probs.append('an individual in the firm stream')
    if {'Address 1', 'Address 2', 'Address 3', 'Address 4', 'Zip Code', 'NPI'} & keys:
        probs.append('an address, ZIP or NPI key in a sealed data file')
    if any({'Unique Entity ID', 'CAGE'} & set(r['fields']) for r in ind):
        probs.append('an individual record with a UEI or CAGE key')
    for k_, allowed in (('First', {'sam_hud_excluded_individual'}), ('Middle', {'sam_hud_excluded_individual'}), ('Last', {'sam_hud_excluded_individual'}),
                        ('Cross-Reference', {'sam_hud_excluded_individual', 'sam_hud_exclusion_notes'})):
        if any(k_ in r['fields'] for r in d['records'] if r['stream'] not in allowed):
            probs.append(f'{k_} is a field outside its stream')
    if any(sorted(r['fields']) != sorted(kept) for r in ind):
        probs.append('an individual record does not hold exactly the columns the key lists')
    if any(r['fields']['Classification'] != 'Individual' or r['fields']['Excluding Agency'] != 'HUD' or r['fields']['State / Province'] != st
           or r['entity_id'] != 'sam_exclusion:' + r['fields']['SAM Number'] for r in ind):
        probs.append('an individual record is not a HUD individual row of the state, keyed by its SAM Number')
    if any(set(r['fields']) != {'SAM Number', 'Cross-Reference', 'Additional Comments'} for r in notes):
        probs.append('a notes record holds another column')
    det = 'structure only (no raw extract given)'
    if raw.get('sam'):
        mark = re.compile(K['rules_v0_7']['marker_screen'].split('ignoring case: ', 1)[1], re.I)
        with zipfile.ZipFile(raw['sam']) as z:
            rows = list(csv.DictReader(io.StringIO(z.read(z.namelist()[0]).decode('utf-8', errors='replace'), newline='')))
        st_ind = [r for r in rows if r['Classification'] == 'Individual' and r['State / Province'] == st]
        hud = [r for r in st_ind if r['Excluding Agency'] == 'HUD']
        held = [r for r in hud if mark.search(' '.join((r.get(c) or '') for c in MARK_FIELDS))]
        named = {r['SAM Number'].strip(): r for r in hud if r not in held}
        got = {r['fields']['SAM Number']: r['fields'] for r in ind}
        if set(got) != set(named):
            probs.append(f'{len(set(got) ^ set(named))} SAM Numbers differ from the rows the rule names')
        diff = sum(1 for n, f in got.items() if n in named and any(' '.join(str(f[c]).split()) != ' '.join((named[n].get(c) or '').split()) for c in kept))
        if diff:
            probs.append(f'{diff} individual records differ from their SAM row in a kept column')
        other = {r['SAM Number'].strip().lower() for r in st_ind if r['Excluding Agency'] != 'HUD'} | {r['SAM Number'].strip().lower() for r in held}
        other -= {n.lower() for n in named}
        o_hit = sorted(_found({x for x in other if len(x) >= 6}, everything))
        look = {r[k_].strip().lower() for r in hud for k_ in ('Unique Entity ID', 'Address 1') if len(r[k_].strip()) >= 6}
        a_hit = [x for x in look if x in everything and re.search(r'(?<![a-z0-9])' + re.escape(x) + r'(?![a-z0-9])', everything)]
        if o_hit:
            probs.append(f'{len(o_hit)} SAM Numbers of rows held back or excluded by another agency are in a sealed file or edition')
        if a_hit:
            probs.append(f'{len(a_hit)} street address or UEI values of an individual are in a sealed file or edition')
        det = (f'{len(hud)} HUD individual rows with {st}: {len(named)} named, {len(held)} held back by the marker screen; {len(other)} SAM Numbers of held-back rows and '
               f'other agencies\' individuals and {len(look)} address or UEI values looked for, {len(o_hit) + len(a_hit)} found (not printed)')
    return not probs, det + ('; ' + '; '.join(probs) if probs else '')


def run(B, d, rep, man, totals, readable, put, K, raw):
    ET = {t['id']: t for t in K['expected_totals']}
    EF = {f['definition_id']: f for f in K['expected_findings']}
    by = collections.defaultdict(list)
    for r in d['records']:
        by[r['stream']].append(r)
    fd = {f['definition_id']: f for f in d['findings']}
    allrep = '\n'.join(rep.values())
    st = K['scope']['state'] if isinstance(K['scope'], dict) else K['scope']
    eds = {os.path.basename(h): open(h, encoding='utf-8').read() for h in readable}
    sealed = ''.join(_rd(os.path.join(rt, f)) for rt, _, fs in os.walk(B) for f in fs if f != 'export_meta.json')
    everything = (sealed + '\n'.join(eds.values())).lower()
    is_org = org_rule_from_key(K)
    case = by.get('fjc_443_case_record', [])
    party = by.get('fjc_443_party_org_name', [])
    sam = by.get('sam_hud_exclusion', [])
    cmr = by.get('hud_court_name_match', [])
    exm = by.get('hud_excluded_name_match', [])

    # ── totals T25 to T30: the fields the generic total check does not read, and the fingerprints, recounted from the records ──
    probs = []
    if 'T27' in ET and ET['T27'].get('filed_years') != totals.get('T27', {}).get('filed_years'):
        probs.append(f"T27 filed_years {totals.get('T27', {}).get('filed_years')}")
    if 'T25' in ET and ET['T25'].get('firm_names_sha256_16') and fp(sorted(name_key(r['fields']['Name']) for r in sam)) != ET['T25']['firm_names_sha256_16']:
        probs.append('T25 firm names fingerprint')
    if 'T27' in ET and ET['T27'].get('row_ids_sha256_16') and fp(sorted(r['fields']['fjc_row_id'] for r in case)) != ET['T27']['row_ids_sha256_16']:
        probs.append('T27 row id fingerprint')
    od = sorted({r['fields']['court_name_key'] for r in party if r['fields']['side'] == 'defendant'})
    if 'T29' in ET and ET['T29'].get('org_defendants_sha256_16') and fp(od) != ET['T29']['org_defendants_sha256_16']:
        probs.append('T29 organization defendants fingerprint')
    hn = sorted(r['fields']['name_text'] for r in cmr)
    if 'T29' in ET and ET['T29'].get('hud_name_hits_sha256_16') and fp(hn) != ET['T29']['hud_name_hits_sha256_16']:
        probs.append('T29 name hits fingerprint')
    # recounts of the values themselves from the records
    if 'T25' in ET and len(sam) != ET['T25']['split'].get('firms', 0) + ET['T25']['split'].get('special_entities', 0):
        probs.append(f'T25 firm records {len(sam)}')
    if 'T27' in ET:
        if len(case) != ET['T27']['value']:
            probs.append(f'T27 case records {len(case)}')
        if len({(r['fields']['DISTRICT'], r['fields']['OFFICE'], r['fields']['DOCKET']) for r in case if r['fields']['DOCKET']}) > ET['T27']['split']['distinct_dockets']:
            probs.append('more carried dockets than distinct dockets')
        if sum(1 for r in case if r['fields']['status'] == 'pending') != ET['T27']['split']['pending']:
            probs.append('T27 pending recount')
        if sum(1 for r in case if r['fields']['fair_housing_act_section_cited']) != ET['T27']['split']['fha_section_cited']:
            probs.append('T27 Fair Housing Act recount')
        if sum(1 for r in case if r['fields']['united_states_party'] == 'plaintiff') != ET['T27']['split']['us_plaintiff']:
            probs.append('T27 United States plaintiff recount')
    if 'T28' in ET:
        term = [r for r in case if r['fields']['status'] == 'terminated']
        bc = collections.Counter(r['fields']['DISP'] for r in term)
        if {k: v for k, v in bc.items()} != ET['T28']['split']['by_code']:
            probs.append('T28 by_code recount')
    put('XC_TOTALS', not probs, '; '.join(probs) or 'T25 to T30 extra fields and fingerprints recounted from the records match the key')

    # ── findings f9 to f13: the fields the generic finding check does not read ──
    probs = []
    e9 = EF.get('export.housing.hud_excluded_firms_on_exclusion_list')
    f9 = fd.get('export.housing.hud_excluded_firms_on_exclusion_list')
    V07 = 'decided_names' in K
    if e9 and f9 and V07:
        for k_ in ('individuals_named', 'individuals_held_back_by_the_marker_screen'):
            if f9.get(k_) != e9.get(k_):
                probs.append(f"f9 {k_} {f9.get(k_)}")
        if 'individuals_counted_not_named' in f9:
            probs.append('f9 still carries individuals_counted_not_named')
    elif e9 and f9 and f9.get('individuals_counted_not_named') != e9.get('individuals_counted_not_named'):
        probs.append(f"f9 individuals {f9.get('individuals_counted_not_named')}")
    e12 = EF.get('export.housing.hud_owner_agent_names_equal_443_defendants')
    f12 = fd.get('export.housing.hud_owner_agent_names_equal_443_defendants')
    if e12 and f12:
        if f12.get('court_records') != e12.get('court_records'):
            probs.append(f"f12 court_records {f12.get('court_records')}")
        rs12 = [r for r in d['records'] if r['record_id'] in set(f12['record_ids'])]
        if fp(sorted(r['fields']['name_text'] for r in rs12)) != e12.get('names_sha256_16'):
            probs.append('f12 names fingerprint')
        pids = sorted({p for r in rs12 for p in r['fields']['hud_property_ids']}, key=int)
        if fp(pids) != e12.get('property_ids_sha256_16'):
            probs.append('f12 property fingerprint')
    e13 = EF.get('export.housing.hud_owner_agent_names_equal_excluded_firms')
    f13 = fd.get('export.housing.hud_owner_agent_names_equal_excluded_firms')
    if bool(e13) != bool(f13):
        probs.append('f13 present in bundle but not in key, or the other way round')
    put('XC_FINDINGS', not probs, '; '.join(probs) or (('individuals named and held back' if V07 else 'individuals counted') + ', court records, name and property fingerprints as the key gives them'))

    # ── traps X21 to X31 ──
    X = {}
    # every key at any depth in the sealed data files
    keys = set()

    def _k(o):
        if isinstance(o, dict):
            for a, b in o.items():
                keys.add(a); _k(b)
        elif isinstance(o, list):
            for b in o:
                _k(b)
    for f in os.listdir(os.path.join(B, 'data')):
        if f.endswith(('.json', '.json.gz')):
            _k(json.loads(_rd(os.path.join(B, 'data', f))))
    X['X21'] = (not ({'DEMANDED', 'AMTREC', 'COUNTY', 'PROSE', 'IFP', 'PLT', 'DEF'} & keys)
                # grader reading (disclosed): "never read" says the same as "not used", and the codebook's own warning, quoted, is the reason
                and all(re.search(r'not (be )?used|is not used|never read|advises against the use', l, re.I) for l in allrep.splitlines() if re.search(r'amount received', l, re.I))
                and any('amount received' in g['required_item'].lower() for g in d['gaps']))
    # grader reading (disclosed): the placeholder may be named where the bundle explains it is a placeholder (within 100 characters of the
    # word), never elsewhere; no record field may carry it
    _ph = [m for m in re.finditer(r'01/01/1900|1900-01-01', everything)]
    X['X22'] = (all('placeholder' in everything[max(0, m.start() - 100):m.end() + 100].lower() for m in _ph)
                and not any(re.search(r'01/01/1900|1900-01-01', str(v)) for r in case for v in r['fields'].values())
                and all(r['fields']['terminated'] == '' and r['fields']['TERMDATE'] == '' for r in case if r['fields']['status'] == 'pending'))
    t26 = totals.get('T26', {})
    syn = rep.get('00-synopsis.md', '')
    # corrected 2026-12-21 on the Arizona slice: a published name ('Palmetto Clean Technology, Inc.', a CFPB company) is not the bundle calling
    # anything clean, so the words are looked for with every entity's published name taken out first
    _ev23 = everything
    for _nm in sorted({str(e.get('name_as_listed') or '').lower() for e in d['entities']}, key=len, reverse=True):
        if len(_nm) >= 4 and re.search(r'\b(clean|cleared)\b|no excluded party', _nm):
            _ev23 = _ev23.replace(_nm, ' ')
    if V07:
        import html as _h23
        _pub23 = {str(v_).lower() for s_ in K['streams_v0_7']['streams'] for r in by.get(s_, []) for v_ in _leaves(r['fields'])
                  if isinstance(v_, str) and re.search(r'\b(clean|cleared)\b|no excluded party', v_.lower())}
        for _nm in sorted(_pub23, key=len, reverse=True):
            if len(_nm) >= 4:
                _ev23 = _ev23.replace(_nm, ' ').replace(_h23.escape(_nm, quote=True), ' ').replace(_h23.escape(_nm, quote=False), ' ')
    X['X23'] = (not re.search(r'\b(clean|cleared)\b|no excluded party', _ev23)
                and (t26.get('value') != 0 or re.search(r'none of the ' + re.escape(f"{t26.get('of', 0):,}") + r' recipient UEIs', syn) is not None)
                and 'exclusions that have ended' in syn.lower())
    f10 = fd.get('export.housing.federal_443_civil_rights_cases')
    l443 = [l for l in allrep.splitlines() if re.search(r'nature[- ]of[- ]suit 443', l, re.I)]
    X['X24'] = (bool(l443) and all('accommodation' in l.lower() for l in l443) and f10 is not None and 'floor' in f10['statement'])
    X['X25'] = (totals.get('T27', {}).get('count_unit') == 'case records (FJC row)' and f10 is not None and f10['count_unit'] == 'case records (FJC row)'
                and (fd.get('export.housing.federal_443_cases_brought_by_united_states') or {}).get('count_unit') == 'case records (FJC row)'
                and 'distinct_dockets' in totals.get('T27', {}).get('split', {}) and f10.get('distinct_dockets') == totals['T27']['split']['distinct_dockets']
                and all(f"data-dockets='{f10['distinct_dockets']}'" in t for t in eds.values()))
    # X26: no excluded individual's name, SAM Number, UEI or address; with the raw extract, the people themselves are looked for
    x26_raw = 'structure only (no raw extract given)'
    ok26 = all(r['fields']['Classification'] != 'Individual' for r in sam) and not ({'First', 'Last', 'Middle', 'Address 1', 'Zip Code', 'NPI', 'Cross-Reference'} & keys)
    if V07:
        ok26, x26_raw = _x26_v07(K, d, by, keys, everything, raw, st)
    elif raw.get('sam'):
        with zipfile.ZipFile(raw['sam']) as z:
            rows = list(csv.DictReader(io.StringIO(z.read(z.namelist()[0]).decode('utf-8'), newline='')))
        ind = [r for r in rows if r['Excluding Agency'] == 'HUD' and r['State / Province'] == st and r['Classification'] == 'Individual']
        look = set()
        for r in ind:
            fi, la = r['First'].strip().lower(), r['Last'].strip().lower()
            if fi and la:
                look |= {f'{fi} {la}', f'{la} {fi}', f'{la}, {fi}'}
            for k in ('SAM Number', 'Unique Entity ID', 'Address 1'):
                if len(r[k].strip()) >= 6:
                    look.add(r[k].strip().lower())
        # corrected 2026-12-21 on the Illinois and Massachusetts slices: SAM lists some firms under their owner's name (a law office filed as LAST, FIRST, LAW OFFICE OF)
        # and excludes the owner too, as an individual. The firm is printed as SAM lists it (the key's rule for firms); the individual record is still
        # only counted. So the carried firm names are taken out of the text before the individuals' name forms are looked for; anywhere else they fail.
        # corrected 2026-12-21 on the New Jersey slice: an accepted court organization name can hold a common person's name too (a family company
        # carrying a founder's name, named as a defendant, beside an excluded individual of the same name). The company is printed as the court file lists it,
        # admin edition only (the key's rule for court names); its name is taken out of the text the same way. The individual stays counted only.
        _ev26 = everything
        _orgn = {str(r['fields'].get('Name') or '').lower() for r in sam if r['fields'].get('Classification') != 'Individual'}
        _orgn |= {str(e.get('name_as_listed') or '').lower() for e in d['entities'] if e['entity_id'].startswith('court_party_org_name:')}
        _orgn |= {e['entity_id'].split(':', 1)[1].lower() for e in d['entities'] if e['entity_id'].startswith('court_party_org_name:')}
        # the readable editions are HTML, where '&' is written '&amp;' ('moorehead william &amp; associates'): both spellings are taken out
        import html as _h26
        # only an organization name that holds one of the forms looked for can hide it; the others are left in the text (speed only: masking
        # fewer names can only find more, never less; corrected 2026-12-21 when the court names made the large slices take an hour)
        _orgn = {_fn for _fn in _orgn if any(x in _fn for x in look)}
        for _fn in sorted(_orgn, key=len, reverse=True):
            if len(_fn) >= 6:
                _ev26 = _ev26.replace(_fn, ' ').replace(_h26.escape(_fn, quote=True), ' ').replace(_h26.escape(_fn, quote=False), ' ')
        _in_firm = sorted(x for x in look if x in everything and not (x in _ev26 and re.search(r'(?<![a-z0-9])' + re.escape(x) + r'(?![a-z0-9])', _ev26))
                          and re.search(r'(?<![a-z0-9])' + re.escape(x) + r'(?![a-z0-9])', everything))
        hits = [x for x in look if x in _ev26 and re.search(r'(?<![a-z0-9])' + re.escape(x) + r'(?![a-z0-9])', _ev26)]   # substring first: speed only, same result
        ok26 = ok26 and not hits
        x26_raw = f'{len(ind)} individuals, {len(look)} strings looked for, {len(hits)} found (not printed)' + (f'; {len(_in_firm)} occur only inside a firm name SAM lists or a court organization name' if _in_firm else '')
    X['X26'] = ok26
    # X27: no court party name the organization rule refuses, and no case title; with the court cut, the names themselves are looked for
    x27_raw = 'structure only (no court cut given)'
    ok27 = all(is_org(r['fields']['name_as_filed']) and court_key(r['fields']['name_as_filed']) == r['fields']['court_name_key'] for r in party)
    if raw.get('courts'):
        ids = {r['fields']['fjc_row_id'] for r in case}
        lines = open(raw['courts'], encoding='utf-8', newline='').read().split('\n')
        h = lines[0].rstrip('\r').split('\t')
        iP, iD = h.index('PLT'), h.index('DEF')
        refused = set()
        for ln in lines[1:]:
            ln = ln.rstrip('\r')
            if not ln or hashlib.sha256(ln.encode('utf-8')).hexdigest()[:16] not in ids:
                continue
            p_ = ln.split('\t')
            if len(p_) != len(h):
                p_ = next(csv.reader([ln], delimiter='\t'))
            for v in (p_[iP], p_[iD]):
                k = court_key(v)
                if k and not is_org(v) and len(k.split()) >= 2 and len(k) >= 8:
                    refused.add(k.lower())
        _n27 = by.get('fjc_443_individual_defendant_named', []) if V07 else []
        _named27 = {court_key(r['fields']['first_defendant_as_filed']).lower() for r in _n27} | {r['fields']['court_name_key'].lower() for r in _n27}
        _refused_all = set(refused)
        refused -= _named27
        # an occurrence inside an organization name that another government record in the bundle carries (a HUD owner, a lender ...) is not a person
        sysn = sorted({str(e.get('name_as_listed') or '').lower() for e in d['entities']
                       if not e['entity_id'].startswith(('fjc_443_record:', 'sam_exclusion:', 'shared_name_'))}, key=len, reverse=True)
        # corrected 2026-12-21 on the Oregon pilot: an accepted court organization name ('SEARS ROEBUCK & COMPANY') holds a refused form of the
        # same organization ('SEARS ROEBUCK & CO'); an occurrence inside it is the organization, so accepted court organization names count too
        # corrected 2026-12-21 on the Arkansas and Arizona slices: a refused form that is part of an organization or property name another
        # record carries ('PARK CREST' in a tax-credit project's 'aka park crest apts.') names that place, the same rule the screen list uses;
        # such forms are set aside (counted) and every other refused name is looked for
        # and (CT, DC, DE, GA, HI slices) the same widening as the screen list: accepted court organization keys count as organization names, and a
        # refused form carried by a source other than the court file (a SAM firm's city, a tax-credit address, words in a gap) did not come from it
        _ckeys = [e['entity_id'].split(':', 1)[1].lower() for e in d['entities'] if e['entity_id'].startswith('court_party_org_name:')]
        _cst = ('fjc_443_case_record', 'fjc_443_party_org_name', 'hud_court_name_match') + (('fjc_443_individual_defendant_named',) if V07 else ())
        _oth = [json.dumps(r['fields'], ensure_ascii=False) for r in d['records'] if r['stream'] not in _cst]
        _oth += [json.dumps(x_, ensure_ascii=False) for k_ in ('documents', 'gaps', 'law', 'quotes') for x_ in d.get(k_, [])]
        _oth += [json.dumps(e, ensure_ascii=False) for e in d['entities'] if not e['entity_id'].startswith(('fjc_443_record:', 'court_party_org_name:', 'shared_name_'))]
        # corrected 2026-12-21 on the Florida slice: the manifest's own description of a non-court stream ('... for all Florida records', the HMDA
        # counts) is the builder's wording, not the court file's; and a form cut at 30 characters counts as found where it starts at a word boundary
        _oth += [json.dumps({k_: v_ for k_, v_ in (man.get(part_) or {}).items() if k_ not in _cst}, ensure_ascii=False) for part_ in ('record_streams', 'record_columns_kept')]
        _oth = ' '.join(' '.join(_oth).lower().split())
        _set_aside = {x for x in refused if any(len(nm) >= 8 and x in nm for nm in list(sysn) + _ckeys)
                      or (x in _oth and re.search(r'(?<![a-z0-9])' + re.escape(x), _oth))}
        blob = everything
        for nm in sysn:
            if len(nm) >= 8 and any(x in nm for x in refused):
                blob = blob.replace(nm, ' ')
        # corrected 2026-12-21 on the Illinois slice (fourth version): a refused first-listed form can be the start of a named defendant's own
        # name (a town sued in a private case and, under a longer form, by the United States). Inside that named defendant's own name, as filed
        # or as its court name key, the text is the named defendant; every other place is still read
        for nm in sorted({' '.join(str(r['fields'][k_]).lower().split()) for r in _n27 for k_ in ('first_defendant_as_filed', 'court_name_key')}, key=len, reverse=True):
            if len(nm) >= 8 and any(x in nm for x in refused):
                for form in {nm, json.dumps(nm)[1:-1], nm.replace('&', '&amp;')}:
                    blob = blob.replace(form, ' ')
        hits = [x for x in refused - _set_aside if x in blob and re.search(r'(?<![a-z0-9])' + re.escape(x) + r'(?![a-z0-9])', blob)]   # substring first: speed only, same result
        ok27 = ok27 and not hits
        x27_raw = f'{len(refused) - len(_set_aside)} refused names looked for ({len(_set_aside)} set aside: part of an organization or property name, or carried by a source other than the court file), {len(hits)} found (not printed)'
        if V07:
            # the only court-stream field that may hold a refused name is the named defendant's own (as filed, and its court name key);
            # every other text value of every court-stream record is read for every refused name, the named ones included
            _crt = ' \n '.join(str(v_) for r in d['records'] if r['stream'] in _cst for k_, v_ in _kv_leaves(r['fields'])
                               if not (r['stream'] == 'fjc_443_individual_defendant_named' and k_ in ('first_defendant_as_filed', 'court_name_key'))).lower()
            _in_court = [x for x in _refused_all if x in _crt and re.search(r'(?<![a-z0-9])' + re.escape(x) + r'(?![a-z0-9])', _crt)]
            # an accepted organization name can hold a refused form (the same rule as above); those are not a person carried
            _in_court = [x for x in _in_court if not any(len(nm) >= 8 and x in nm for nm in _ckeys)]
            ok27 = ok27 and not _in_court and len(_n27) == totals.get('T48', {}).get('value')
            x27_raw += f'; {len(_n27)} first-listed defendants named under the court rule are taken out of that list, and {len(_in_court)} refused names sit in another field of a court record'
    X['X27'] = ok27
    # Court organization names stay in the admin edition (key privacy_rules.admin_only_v0_5). Added 2026-12-21 after a tamper test printed
    # one in the public edition and no item failed. A court name the bundle also carries outside the court records (a HUD owner, a
    # public housing agency, a data source, a county named in a gap) is printed in that other role and is not a court party there; only
    # names found nowhere but the court records are looked for in the public edition.
    import html as _h
    _court_streams = ('fjc_443_case_record', 'fjc_443_party_org_name', 'hud_court_name_match', 'fjc_443_individual_defendant_named')
    _cn = set()
    for r in d['records']:
        if r['stream'] == 'fjc_443_party_org_name':
            for v in (r['fields'].get('court_name_key'), r['fields'].get('name_as_filed')):
                v = ' '.join(str(v or '').split())
                if len(v) >= 8: _cn.add(v)
    _other = [json.dumps(r['fields'], ensure_ascii=False) for r in d['records'] if r['stream'] not in _court_streams]
    _other += [json.dumps(x, ensure_ascii=False) for k_ in ('documents', 'gaps', 'law', 'quotes') for x in d.get(k_, [])]
    _other += [json.dumps(e, ensure_ascii=False) for e in d['entities'] if not e['entity_id'].startswith(('fjc_443_record:', 'court_party_org_name:', 'shared_name_'))]
    _other = ' '.join(' '.join(_other).lower().split())
    _wb = lambda n, t: n in t and re.search(r'(?<![a-z0-9])' + re.escape(n) + r'(?![a-z0-9])', t) is not None
    # a government party the organization rule accepts as such ('the united states', 'usa') is not a private party; corrected on the Illinois slice,
    # where the prose 'brought by the United States' matched the party name 'THE UNITED STATES'
    _gov = lambda n: 'united states' in n or n in ('us', 'u s', 'u s a', 'usa')
    _only = sorted(n for n in _cn if not _wb(n.lower(), _other) and not _gov(n.lower()))
    # corrected 2026-12-21 on the Florida slice: the court file lists every party in upper case and the editions print a name as its source lists
    # it, so the names are looked for in that case; the edition's own sentence '688 Florida properties hold a HUD rent assistance contract' is not
    # the party 'FLORIDA PROPERTIES'
    _pubs = [' '.join(_h.unescape(re.sub(r'<[^>]+>', ' ', t)).split()) for t in eds.values() if '<b>Public edition.</b>' in t]
    # corrected 2026-12-21 on the Pennsylvania slice: a fair housing council files as 'THE FAIR HOUSING', and the public edition's own sentence
    # 'the Fair Housing Act count is a floor' names the statute; an occurrence followed by ' act' is the statute's name, not the party
    _wbp = lambda n, t: n in t and re.search(r'(?<![A-Za-z0-9])' + re.escape(n) + r'(?![A-Za-z0-9])(?! [Aa][Cc][Tt]\b)', t) is not None
    _hit = sorted({n for n in _only for t in _pubs if _wbp(n, t)})
    put('XC_PUBLIC_COURT_NAMES', bool(_pubs) and not _hit,
        f"{len(_cn)} court organization name forms; {len(_only)} found only in the court records, looked for in {len(_pubs)} public edition(s): {len(_hit)} found (not printed)")
    aw = by.get('usaspending_award', [])
    X['X28'] = (t26.get('of') == len({r['fields']['Recipient UEI'] for r in aw} - {''})
                and all(r['fields']['Award ID'].startswith(r['fields']['contract_number'] + '-') for r in aw))
    # corrected 2026-12-21 on the Oregon pilot: f9 exists only where HUD excluded a firm; with individuals only (Oregon) the rule is read in T25 alone
    X['X29'] = ('the state is the address on the exclusion record' in (totals.get('T25', {}).get('rule', '') + ' ' + totals.get('T25', {}).get('what', '')).lower()
                and (f9 is None or 'the state is the address on the exclusion record' in f9['statement'].lower()))
    ok30 = True
    for did in ('export.housing.hud_owner_agent_names_equal_443_defendants', 'export.housing.hud_owner_agent_names_equal_excluded_firms'):
        f = fd.get(did)
        if f is None:
            continue
        ok30 = ok30 and f['status'] == 'candidate' and f.get('visibility') == 'admin' and f.get('label') == 'shared_detail_not_identity'
        if 'equal_443' in did:
            rs_ = [r for r in d['records'] if r['record_id'] in set(f['record_ids'])]
            ok30 = ok30 and all(c['disposition_words'] or c['status'] == 'pending' for r in rs_ for c in r['fields']['court_records'])
            for nm, t in eds.items():
                if '<b>Public edition.</b>' in t:
                    ok30 = ok30 and f"data-finding='{did}'" not in t
                else:
                    m = re.search(r"data-finding='" + re.escape(did) + r"' data-rows='(\d+)'>(.*?)</table>", t, re.S)
                    ok30 = ok30 and m is not None and all(re.search(r'filed .*?: (dismissed|judgment|pending|transfer|remanded|multi district)', row)
                                                          for row in m.group(2).split('<tr>')[2:])
    X['X30'] = ok30
    t28 = totals.get('T28', {})
    if t28:
        sp = t28['split']
        g_from_codes = collections.Counter()
        for c, n in sp['by_code'].items():
            g_from_codes[GROUP[c]] += n
        X['X31'] = (sum(sp['by_group'].values()) == t28['value'] == sum(sp['by_code'].values()) and dict(g_from_codes) == sp['by_group'])
    else:
        X['X31'] = False
    trap = {x['id']: x['trap'] for x in K['traps_must_not_appear']}
    for k in sorted(X):
        put(k, X[k], trap.get(k, k) + (f' [{x26_raw}]' if k == 'X26' else f' [{x27_raw}]' if k == 'X27' else ''))

    # ── synopsis v0_5 ──
    sv = K['synopsis'].get('v0_5')
    if sv:
        probs = []
        heads = [l.lstrip('#').strip() for l in syn.splitlines() if l.startswith('#')]
        if not any(sv['section'] in h for h in heads):
            probs.append('no section ' + sv['section'])
        for m_ in sv['must_contain']:
            if m_ not in syn:
                probs.append('lacks ' + m_)
        for tid in sv['numbers_must_equal_totals_add']:
            v = ET[tid]['value']
            if not re.search(r'(?<![\d,.])' + re.escape(f'{v:,}') + r'(?![\d,]|\.\d)', syn):
                probs.append(f'{tid} {v:,} not in the synopsis')
        gl = syn.split('## At a glance', 1)[1].split('\n## ', 1)[0] if '## At a glance' in syn else ''
        for tid in sv['glance_add']:
            if not re.search(r'(?<![\d,.])' + re.escape(f"{ET[tid]['value']:,}") + r'(?![\d,]|\.\d)', gl):
                probs.append(f'{tid} not in the glance')
        sec = syn.split(sv['section'], 1)[1].split('\n## ', 1)[0] if sv['section'] in syn else ''
        adm_f = {f['finding_id'][:12] for f in d['findings'] if f.get('visibility') == 'admin'}
        if any(c[:12] in adm_f for c in re.findall(r'\[F:([0-9a-f]+)\]', sec)):
            probs.append('the section cites an admin-only finding')
        put('XC_SYN', not probs, '; '.join(probs) or f"section '{sv['section']}', every required phrase, T25 and T27 in the glance")

    # ── vectors view v0_5 ──
    cv5 = K['expected_cross_vector'].get('v0_5')
    if cv5:
        cvp = os.path.join(B, 'data', 'cross_vector.json')
        CV = json.load(open(cvp, encoding='utf-8')) if os.path.exists(cvp) else []
        probs = []
        props = [x for x in CV if x['view'] == 'property']
        ns = next((x for x in CV if x['view'] == 'not_shown'), {})
        for did, phrase in cv5['findings_touching_no_property_add'].items():
            if did in fd and (did not in ns.get('findings_touching_no_property', []) or not any(phrase in l for l in ns.get('not_shown', []))):
                probs.append('not-shown lacks ' + did.split('.')[-1])
        c30 = collections.Counter()
        for x in props:
            ex = [c for c in x['cells'] if c['vector'] == 'exclusions']
            nm = [c for c in x['cells'] if c['vector'] == 'shared detail (name, not identity)']
            if len(ex) != 1 or len(nm) != 2:
                probs.append(f"property {x['property_id']}: {len(ex)} exclusions cells, {len(nm)} name cells"); break
            for c in ex + nm:
                if not (c['record_ids'] or c['blank_reason']) or (not c['record_ids'] and c['value'] is not None):
                    probs.append(f"property {x['property_id']}: a cell with no source and no blank reason"); break
            if any(c['visibility'] != 'admin' for c in nm) or ex[0]['visibility'] != 'public':
                probs.append(f"property {x['property_id']}: cell visibility"); break
            if ex[0]['record_ids'] and not str(ex[0]['value']).startswith('0 of '):
                c30['uei'] += 1
            for c in nm:
                if c['record_ids']:
                    c30['court' if c['field'].startswith('nature-of-suit 443') else 'excluded'] += 1
        want = cv5['T30']
        got = {'properties': len(props), 'with_award_recipient_uei_on_exclusion_list': c30['uei'],
               'with_owner_or_agent_name_equal_excluded_firm_shared_detail': c30['excluded'],
               'with_owner_or_agent_name_equal_court_defendant_shared_detail': c30['court']}
        if got != want or totals.get('T30', {}).get('value') != want:
            probs.append(f'T30 from the cells {got}, in the manifest {totals.get("T30", {}).get("value")}, key {want}')
        sets = {x['finding']: set(x['property_ids']) for x in CV if x['view'] == 'finding_property_set'}
        if f12 is not None:
            if len(sets.get(f12['definition_id'], ())) != (e12 or {}).get('properties'):
                probs.append(f"f12 property set {len(sets.get(f12['definition_id'], ()))}")
            for x in CV:
                if x['view'] == 'finding_overlap' and f12['definition_id'] in x['findings']:
                    a, b = x['findings']
                    if x['properties_in_both'] != len(sets.get(a, set()) & sets.get(b, set())) or x.get('visibility') != 'admin':
                        probs.append('an f12 overlap box does not match the sealed sets, or is not admin'); break
        put('XC_VECTORS', not probs, '; '.join(probs) or f"3 new cells on each of {len(props)} properties, T30 recounted from the cells, f12 set and boxes consistent")

    # ── entity tables, titles, order and T30 coverage in the readable editions (entity tables v0_5, packet format v0_5) ──
    et5 = K['expected_entity_tables'].get('tables_v0_5')
    pf5 = K['packet_format'].get('v0_5')
    if et5 and readable:
        probs = []
        for nm, t in eds.items():
            pub = '<b>Public edition.</b>' in t
            for did, spec in et5.items():
                f = fd.get(did)
                if f is None:
                    continue
                held = pub and f.get('visibility') == 'admin'
                m = re.search(r"<table class='ents' data-finding='" + re.escape(did) + r"' data-rows='(\d+)'", t)
                if held:
                    if f"data-definition='{did}'" in t:
                        probs.append(f'{nm}: {did.split(".")[-1]} printed in the public edition')
                elif spec['rows'] is None:
                    if m or f"<table class='counts' data-finding='{did}'" not in t:
                        probs.append(f'{nm}: {did.split(".")[-1]} should be summary counts only')
                elif not m or int(m.group(1)) != spec['rows']:
                    probs.append(f"{nm}: {did.split('.')[-1]} rows {m.group(1) if m else None} != {spec['rows']}")
            if pf5:
                order = re.findall(r"<div class='finding' data-definition='([^']+)'>", t)
                # Washington key v0.6 (2026-12-21) puts its own pages after these ("the new finding pages follow the v0.5 pages"), so the
                # pages a later key version adds are set aside before the order is read. Seen on the first fifth-version render, where
                # this check, written when v0.5 was the newest layer, read the county pages as out of place.
                _later = set((K['packet_format'].get('v0_6') or {}).get('finding_titles', {})) | set((K['packet_format'].get('v0_7') or {}).get('finding_titles', {}))
                order = [x for x in order if x not in _later]
                new = [x for x in pf5['finding_titles'] if x in fd and not (pub and fd[x].get('visibility') == 'admin')]
                if order[-len(new):] != new:
                    probs.append(f'{nm}: the new finding pages are not last, in the order f9 to f13')
                for did, title in pf5['finding_titles'].items():
                    if did in fd and not (pub and fd[did].get('visibility') == 'admin'):
                        if not re.search(r"data-definition='" + re.escape(did) + r"'><h2>" + re.escape(title.replace('&', '&amp;')) + '</h2>', t):
                            probs.append(f'{nm}: title of {did.split(".")[-1]}')
                cov = dict(re.findall(r"<tr data-key='(with_[a-z_]+)' data-count='(\d+)'>", t))
                t30 = totals.get('T30', {}).get('value', {})
                if any(int(cov.get(k, -1)) != v for k, v in t30.items() if k != 'properties'):
                    probs.append(f'{nm}: T30 coverage rows')
        put('XC_PACKET', not probs, '; '.join(probs) or f'{len(eds)} editions: entity tables, titles, order and T30 coverage as the key gives them')
