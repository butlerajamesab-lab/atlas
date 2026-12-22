"""Grader checks for the names layer in a national housing slice (national key v0.8, builder 0.8.0).
Loaded by grade_housing_national.py when the key given holds 'names_v0_8'.

Why the layer exists: Alexander, 2026-12-21: system-side people a government record names are named, as the record writes the name.
Tenants, residents, complainants, applicants and reporters stay counts. A slice carries the national parts: the individual HUD lists
as or beside an owner or a management agent, individuals HUD excluded (by SAM Number), and first-listed defendants in cases the United
States brought under the Fair Housing Act (admin edition).

Written 2026-12-21, after national key v0.8 was committed (atlas 014d2b6, c62a088) and before any slice was built for sealing. Two
scratch builds (Alaska, Alabama) were read for field names only. No expected number is typed here: every one is read from the key.
The organization rule and the court rule are restated from the key's rule text and applied to the raw court file, sharing no code with
the builder. Washington's own names checks (export-format/tools/housing_names_checks.py) are not changed by this file.

run(B, d, rep, man, totals, readable, K, J, ST, raw, put) adds, through put():
  NM_RULEDOC  the rule document is a sealed document with the key's sha256, and the manifest says the layer is on
  NM_STREAMS  the four names streams: records, distinct entities, entity ID form, field names, visibility; no county or city names stream
  NM_TOTALS   T46 to T48: value, split, unit and visibility equal the key; fingerprints recounted from the sealed records equal the key's
  NM_RAW      (needs --courts; --props for HUD) the named court rows are exactly the rows the court rule names on the raw file, each
              record equals its row; each HUD individual record equals the property file's rows
  NM_SYN      the synopsis section: phrases, T46 and T47, no admin-only number, no person named, no admin record cited
  NM_PACKET   (needs both editions) the section, its tables and what the public edition leaves out
  NM_PUBLIC   (needs a public edition) no named court defendant is printed in the public edition
  SCREEN      (needs --courts and --blocked) the screen list given holds the Washington tenant screen and every refused first-listed court
              name the rule keeps on it, and nothing else; the counts recounted from the raw file equal the key's
  BLOCKED     every line of the screen list, read in every sealed file and edition: none occurs outside a name a names stream carries
and returns the results of traps NX34 to NX39, NX41 and NX42 (NX40 is put by the grader, which holds the earlier items).

Readings, fixed here
  * Field names of the streams (FIELDS) are this grader's reading of the key's names_v0_8.fields_kept, which is prose.
  * NM_SYN and NM_PUBLIC look for names of 2 or more words and 8 or more characters, as whole words. A text another record carries in
    another role (a HUD owner organization, a lender, a place) is set aside and counted in the detail.
  * BLOCKED: a screen string that is also text inside a name a names stream carries (the key says how many) may occur only inside that
    name; the name's own forms are taken out of the text first and the string must then be gone. Every other string is read as whole words.
  * NX39 and NX41 read the bundle's own writing about names: the synopsis section, the text of T46 to T48, the names gaps, the manifest's
    names block, and in an edition the names section. Text a record quotes from its source is not the bundle's writing.
Nothing found is ever printed by name: details give counts and places only.
"""
import collections, csv, hashlib, html as _html, json, os, re

def _rd(p):   # a sealed file's text; a compact .gz file is opened, so no screen passes it unread
    import gzip
    return (gzip.open(p, 'rt', encoding='utf-8', errors='replace') if p.endswith('.gz') else open(p, encoding='utf-8', errors='replace')).read()

csv.field_size_limit(1 << 30)
h16 = lambda xs: hashlib.sha256('\n'.join(sorted(xs)).encode('utf-8')).hexdigest()[:16]
norm = lambda v: ' '.join(str(v or '').lower().split())
txt = lambda v: ' '.join(str(v).split()) if v is not None and str(v).strip() else ''
ident = lambda v: str(int(v)) if isinstance(v, float) and v.is_integer() else txt(v)
wb = lambda n, t: n in t and re.search(r'(?<![a-z])' + re.escape(n) + r'(?![a-z])', t) is not None
FIELDS = {'hud_participant_individual': {'hud_property_ids', 'individual_names_as_listed', 'individual_titles_as_listed', 'organization_names_listed_beside_it',
                                         'participant_id', 'side'},
          'sam_hud_exclusion_notes': {'SAM Number', 'Cross-Reference', 'Additional Comments'},
          'fjc_443_individual_defendant_named': {'JURIS', 'SECTION', 'court_name_key', 'first_defendant_as_filed', 'first_plaintiff_reads_united_states', 'fjc_row_id'}}
SIDES = {'owner': ('owner_participant_id', 'owner_individual_full_name', 'owner_individual_title_text', 'owner_organization_name'),
         'management_agent': ('mgmt_agent_participant_id', 'mgmt_agent_full_name', 'mgmt_agent_indv_title_text', 'mgmt_agent_org_name')}
MARK_FIELDS = ('Additional Comments', 'Cross-Reference', 'Exclusion Type', 'Exclusion Program')


_CP_DEF = re.compile(r'\b(defendants?|sued)\b', re.I)
_CP_PERSON = re.compile(r'\b(individuals?|persons?|people)\b', re.I)
_CP_OK = re.compile(r'called a person|person or (an )?(unrecognized )?organi|person_or_unrecognized', re.I)


def court_person_lines(lines):
    """Sentences of the bundle's own writing that speak of a court defendant, or of whom the United States sued, as an individual, a person or
    people (the same reading as housing_names_checks.court_person_lines, which grades Washington). The section title People the records name
    and the stream's own ID are not read as such wording."""
    out = []
    for l in lines:
        for s_ in re.split(r'(?<=[.;])\s+', l):
            s2 = re.sub(r'people the records name|fjc_443_individual_defendant_named', ' ', s_, flags=re.I)
            if _CP_DEF.search(s2) and _CP_PERSON.search(s2) and not _CP_OK.search(s2):
                out.append(s_)
    return out


def name_key(s):
    s = (s or '').strip().upper()
    s = re.sub(r'\b([A-Z])\.(?=[A-Z]\.)', r'\1', s)
    s = s.replace('.', ' ').replace(',', ' ')
    return ' '.join(s.split())


court_key = lambda s: re.sub(r'(^| )(ET AL|ETAL)( .*)?$', '', name_key(s)).strip()


def _court_rules(K):
    """The court organization rule and the United States reading, from the key's own rule text."""
    words = set(K['privacy_rules']['organization_rule'].split('Word list: ', 1)[1].split('. Words left out', 1)[0].split())

    def is_org(s):
        t = re.sub(r'[^A-Z0-9&]', ' ', court_key(s)).split()
        if not t:
            return False
        j = ' '.join(t)
        if j in {'US', 'U S', 'U S A', 'USA'} or 'UNITED STATES' in j or 'REAL ESTATE' in j or any(w in words for w in t):
            return True
        return len(t[-1]) >= 5 and any(w.startswith(t[-1]) and w != t[-1] for w in words)

    def reads_us(s):
        j = ' '.join(re.sub(r'[^A-Z0-9&]', ' ', court_key(s)).split())
        return j in {'US', 'U S', 'U S A', 'USA'} or j.startswith('USA ') or j.startswith('U S A ') or 'UNITED STATES' in j
    return is_org, reads_us


def _strs(v):
    if isinstance(v, str):
        yield v
    elif isinstance(v, list):
        for x in v:
            yield from _strs(x)


def run(B, d, rep, man, totals, readable, K, J, ST, raw, put):
    N = K['names_v0_8']
    ET = {t['id']: t for t in J['expected_totals']}
    by = collections.defaultdict(list)
    for r in d['records']:
        by[r['stream']].append(r)
    hudi, sami, notes, crt = (by.get(s, []) for s in ('hud_participant_individual', 'sam_hud_excluded_individual', 'sam_hud_exclusion_notes', 'fjc_443_individual_defendant_named'))
    NS = list(N['streams'])
    is_org, reads_us = _court_rules(K)
    eds = {}
    for h in readable:
        t = open(h, encoding='utf-8').read()
        eds['public' if '<b>Public edition.</b>' in t else 'admin'] = t
    plain = {e: ' '.join(_html.unescape(re.sub(r'<[^>]+>', ' ', t)).split()) for e, t in eds.items()}
    X = {}

    # ---------------------------------------------------------------- the rule document and the switch
    rd = N['rule_document']
    docs = [x for x in d['documents'] if rd['sha256'].startswith(x['doc_id']) or x['doc_id'].startswith(rd['sha256'])]
    nl = man.get('names_layer') or {}
    put('NM_RULEDOC', len(docs) == 1 and docs[0].get('doc_type') == rd['doc_type'] and nl.get('rule_document') == rd['file'],
        f"{len(docs)} sealed document with the rule document's sha256; manifest names_layer.rule_document {nl.get('rule_document')!r}")

    # ---------------------------------------------------------------- streams
    bad = []
    kept = [c.strip() for c in N['fields_kept']['sam_hud_excluded_individual'].split('. Left out')[0].replace(' and ', ', ').split(', ')]
    kept = {c for c in kept if c and c != 'as listed'}
    FL = dict(FIELDS, sam_hud_excluded_individual=kept)
    for s in NS:
        rs, e = by.get(s, []), J['expected_streams_v0_8'][s]
        if len(rs) != e['records'] or len({r['entity_id'] for r in rs}) != e['entities']:
            bad.append(f"{s}: {len(rs)} records, {len({r['entity_id'] for r in rs})} entities; key {e['records']}, {e['entities']}")
        if any(set(r['fields']) != FL[s] for r in rs):
            bad.append(f'{s}: a record holds other fields than the key lists')
        adm = s == 'fjc_443_individual_defendant_named'
        if any((r.get('visibility') == 'admin') != adm for r in rs) or (adm and any(r.get('visibility_reason') != 'single_record' for r in rs)):
            bad.append(f'{s}: visibility')
    if any(r['entity_id'] != 'hud_participant:' + r['fields']['participant_id'] or r['fields']['side'] not in SIDES for r in hudi):
        bad.append('a HUD individual record is not keyed by its participant ID, or has another side')
    if any(r['entity_id'] != 'sam_exclusion:' + r['fields']['SAM Number'] for r in sami + notes):
        bad.append('an exclusion record is not keyed by its SAM Number')
    if any(r['entity_id'] != 'fjc_443_record:' + r['fields']['fjc_row_id'] for r in crt):
        bad.append('a named court record is not keyed by its row fingerprint')
    props = {str(r['fields'].get('property_id')) for r in by.get('hud_mf_property', [])}
    if any(not set(map(str, r['fields']['hud_property_ids'])) <= props for r in hudi):
        bad.append('a HUD individual record lists a property the slice does not hold')
    never = [s for s in N['streams_never_in_a_slice'] if by.get(s)]
    if never:
        bad.append(f'county or city names streams in a slice: {never}')
    put('NM_STREAMS', not bad, '; '.join(bad[:4]) or f"{len(NS)} names streams: the key's records and entities, each keyed by its source's own ID, the key's fields, "
        'the court stream admin-only; no county or city names stream')

    # ---------------------------------------------------------------- totals T46 to T48
    bad = []
    TD = {t['id']: t for t in K['totals_defined_v0_8']}
    for tid in ('T46', 'T47', 'T48'):
        e, t = ET[tid], totals.get(tid)
        if t is None:
            bad.append(f'{tid} missing'); continue
        if t.get('value') != e['value'] or t.get('split') != e['split']:
            bad.append(f'{tid} value or split differs from the key')
        if t.get('count_unit') != TD[tid]['count_unit'] or t.get('visibility') != e.get('visibility'):
            bad.append(f'{tid} unit or visibility')
        if t.get('what') != TD[tid]['what'].replace('<ST>', ST):
            bad.append(f'{tid} is described in other words than the key')
    pairs = {sd: {f"{r['fields']['participant_id']}|{name_key(n)}" for r in hudi if r['fields']['side'] == sd for n in _strs(r['fields']['individual_names_as_listed'])} for sd in SIDES}
    e46 = ET['T46']
    if [len(pairs['owner']), len(pairs['management_agent'])] != e46['value'] or h16(pairs['owner']) != e46['owner_pairs_sha256_16'] \
            or h16(pairs['management_agent']) != e46['agent_pairs_sha256_16'] or len({r['fields']['participant_id'] for r in hudi}) != e46['distinct_participant_ids_both_sides']:
        bad.append('T46: the pairs recounted from the sealed records differ from the key')
    e47 = ET['T47']
    if len(sami) != e47['value'] or h16(r['fields']['SAM Number'] for r in sami) != e47['sam_numbers_sha256_16'] \
            or h16(r['fields']['SAM Number'] for r in notes) != e47['firm_notes_sam_numbers_sha256_16'] \
            or sum(1 for r in sami if txt(r['fields']['Cross-Reference'])) != e47['split']['with_a_cross_reference'] \
            or sum(1 for r in sami if txt(r['fields']['Additional Comments'])) != e47['split']['with_a_comment'] \
            or len(notes) != e47['split']['firm_rows_with_notes_carried']:
        bad.append('T47: the rows recounted from the sealed records differ from the key')
    e48 = ET['T48']
    if len(crt) != e48['value'] or h16(r['fields']['fjc_row_id'] for r in crt) != e48['named_row_ids_sha256_16']:
        bad.append('T48: the named rows recounted from the sealed records differ from the key')
    put('NM_TOTALS', not bad, '; '.join(bad[:4]) or 'T46 to T48: value, split, unit, wording and visibility equal the key; pairs, SAM Numbers and row fingerprints recounted '
        'from the sealed records equal the key')

    # ---------------------------------------------------------------- raw files
    raw_bad, raw_seen = [], []
    rowids = {r['fields']['fjc_row_id'] for r in by.get('fjc_443_case_record', [])}
    court_all, court_side = set(), collections.defaultdict(set)
    if raw.get('courts'):
        lines = open(raw['courts'], encoding='utf-8', newline='').read().split('\n')
        H = lines[0].rstrip('\r').split('\t')
        named_raw, seen = {}, 0
        for ln in lines[1:]:
            rw = ln.rstrip('\r')
            if not rw:
                continue
            rid = hashlib.sha256(rw.encode('utf-8')).hexdigest()[:16]
            if rid not in rowids:
                continue
            seen += 1
            p = rw.split('\t')
            if len(p) != len(H):
                p = next(csv.reader([rw], delimiter='\t', quotechar='"'))
            r = dict(zip(H, p))
            for side, v in (('plaintiff', r['PLT']), ('defendant', r['DEF'])):
                k = court_key(v)
                if k and not is_org(v) and len(k.split()) >= 2 and len(k) >= 8:
                    court_all.add(k.lower()); court_side[k.lower()].add(side)
            if r['DEF'].strip() and not is_org(r['DEF']) and r['JURIS'] == '1' and reads_us(r['PLT']) and r['SECTION'].strip().isdigit() and 3601 <= int(r['SECTION']) <= 3631:
                named_raw[rid] = r
        if seen != len(rowids):
            raw_bad.append(f'{seen} of the slice\'s {len(rowids)} court rows found in the court file given')
        got = {r['fields']['fjc_row_id']: r['fields'] for r in crt}
        if set(got) != set(named_raw):
            raw_bad.append(f'{len(set(got) ^ set(named_raw))} named court rows differ from the rows the court rule names')
        if any(f['first_defendant_as_filed'] != named_raw[i]['DEF'] or f['court_name_key'] != court_key(named_raw[i]['DEF']) or str(f['JURIS']) != '1'
               or str(f['SECTION']).strip() != named_raw[i]['SECTION'].strip() or f['first_plaintiff_reads_united_states'] is not True for i, f in got.items() if i in named_raw):
            raw_bad.append('a named court record differs from its row')
        raw_seen.append(f'{len(crt)} named court records')
    if raw.get('props'):
        from python_calamine import CalamineWorkbook
        rows = CalamineWorkbook.from_path(raw['props']).get_sheet_by_index(0).to_python()
        hdr = [str(x).strip() for x in rows[0]]
        sp = [p for p in (dict(zip(hdr, r)) for r in rows[1:]) if txt(p.get('state_code')) == ST]
        for sd, (pid, full, title, org) in SIDES.items():
            want = collections.defaultdict(lambda: {'props': set(), 'names': set(), 'titles': set(), 'orgs': set()})
            for p in sp:
                if txt(p.get(full)):
                    w = want[(ident(p.get(pid)), name_key(txt(p.get(full))))]
                    w['props'].add(ident(p.get('property_id'))); w['names'].add(txt(p.get(full)))
                    w['titles'] |= {txt(p.get(title))} - {''}; w['orgs'] |= {txt(p.get(org))} - {''}
            have = {}
            for r in hudi:
                f = r['fields']
                if f['side'] == sd:
                    for n in _strs(f['individual_names_as_listed']):
                        have[(f['participant_id'], name_key(n))] = f
            if set(have) != set(want):
                raw_bad.append(f'{sd}: {len(set(have) ^ set(want))} HUD individual pairs differ from the property file')
            elif any(set(map(str, f['hud_property_ids'])) != want[k_]['props'] or set(_strs(f['individual_names_as_listed'])) != want[k_]['names']
                     or set(_strs(f['individual_titles_as_listed'])) != want[k_]['titles'] or set(_strs(f['organization_names_listed_beside_it'])) != want[k_]['orgs']
                     for k_, f in have.items()):
                raw_bad.append(f'{sd}: a HUD individual record differs from its rows of the property file')
        raw_seen.append(f'{len(hudi)} HUD individual records')
    if raw_bad:
        put('NM_RAW', False, '; '.join(raw_bad))
    elif not raw_seen:
        put('NM_RAW', None, 'no raw file given (--courts, --props)')
    elif len(raw_seen) < 2:
        put('NM_RAW', None, ', '.join(raw_seen) + ' equal their raw rows, but not every raw file was given, so the item is not graded')
    else:
        put('NM_RAW', True, ', '.join(raw_seen) + ': each equals its rows of the raw file (the excluded individuals are read against the SAM extract by NX28)')

    # ---------------------------------------------------------------- name texts
    vals = {'hud_individuals': {norm(n) for r in hudi for n in _strs(r['fields']['individual_names_as_listed'])},
            'sam_hud_excluded_individuals': set(), 'federal_court_named_defendants': {norm(r['fields']['first_defendant_as_filed']) for r in crt}}
    sam_forms = set()
    ent_name = {e['entity_id']: norm(e.get('name_as_listed')) for e in d['entities']}
    for r in sami:
        f = r['fields']
        forms = {' '.join(v for v in (f['Name'], f['Prefix'], f['First'], f['Middle'], f['Last'], f['Suffix']) if str(v).strip()), f"{f['First']} {f['Last']}", f"{f['Last']} {f['First']}"}
        vals['sam_hud_excluded_individuals'] |= {norm(v) for v in forms if norm(v)}
        sam_forms |= {norm(v) for v in forms | {f"{f['First']} {f['Middle']} {f['Last']}", f"{f['Last']}, {f['First']}", f"{f['Last']}, {f['First']} {f['Middle']}",
                                               ent_name.get(r['entity_id'], '')} if norm(v)}
    vals = {k_: {v for v in vs if v} for k_, vs in vals.items()}
    names_ents = {r['entity_id'] for s in NS for r in by.get(s, [])}
    outside = {r['entity_id'] for r in d['records'] if r['stream'] not in NS}
    other_names = {ent_name[e] for e in outside - {r['entity_id'] for r in crt} if ent_name.get(e)}
    other_blob = '\n'.join(sorted(other_names))
    long_ = lambda n: len(n.split()) >= 2 and len(n) >= 8
    crt_names = {n for n in vals['federal_court_named_defendants'] | {norm(r['fields']['court_name_key']) for r in crt} if long_(n)}
    all_names = {n for vs in vals.values() for n in vs if long_(n)} | crt_names

    # ---------------------------------------------------------------- the synopsis section
    S8 = K['synopsis_v0_8']
    syn = rep.get(K['synopsis']['file'].split('/', 1)[1], '')
    m = re.search(r'^#+ .*' + re.escape(S8['section']) + r'.*$', syn, re.M)
    sec = ''
    if m:
        nx = re.search(r'^#+ ', syn[m.end():], re.M)
        sec = syn[m.end():m.end() + nx.start()] if nx else syn[m.end():]
    sb = []
    if not sec:
        sb.append('no section')
    low = sec.lower()
    sb += [f'lacks "{w}"' for w in S8['must_contain'] if w.lower() not in low]
    for v in ET['T46']['value'] + [ET['T47']['value'], ET['T47']['split']['rows']]:
        if not re.search(r'(?<![\d,])' + re.escape(f'{v:,}') + r'(?![\d,])', sec):
            sb.append(f'a value of T46 or T47 is not in the section')
            break
    if 'T48' in sec or (ET['T48']['value'] and any(re.search(r'(?<![\d,.])' + re.escape(f"{ET['T48']['value']:,}") + r'(?![\d,])', l) for l in sec.splitlines() if 'defendant' in l.lower()
                                                   and not re.search(r'36\d\d', l))):
        sb.append('the section states an admin-only number')
    cited = set(re.findall(r'\[R:([0-9a-f]{12})\]', syn))
    if cited & {r['record_id'][:12] for r in crt}:
        sb.append('the synopsis cites a named court record')
    syn_low = ' '.join(syn.lower().split())
    hit = {n for n in all_names if wb(n, syn_low)}
    aside = {n for n in hit if n in other_blob}
    if hit - aside:
        sb.append(f'{len(hit - aside)} names of people are in the synopsis')
    put('NM_SYN', not sb, '; '.join(sb) or f"section '{S8['section']}': every required phrase, T46 and T47, no admin-only number, no admin record cited, no person named "
        f'({len(aside)} texts another record carries in another role set aside)')

    # ---------------------------------------------------------------- the editions
    def section(t):
        i = t.rfind(K['packet_format_v0_8']['section_title'] + '</h')
        j = t.find('The vectors side by side</h', i)
        return t[i:j] if 0 <= i < j else ''
    lim = N['kind']['limitation_line_must_contain'].lower()
    heads = lambda s: [' '.join(_html.unescape(re.sub(r'<[^>]+>', '', h)).split()) for h in re.findall(r'<h[2-5][^>]*>(.*?)</h[2-5]>', s, re.S)]
    if len(eds) == 2:
        pb = []
        for e, t in eds.items():
            s = section(t)
            if not s:
                pb.append(f'{e}: no names section before the vectors view'); continue
            hs = heads(s)
            if lim not in ' '.join(_html.unescape(re.sub(r'<[^>]+>', ' ', s)).lower().split()):
                pb.append(f'{e}: the names section lacks the limitation line')
            if hudi and not any('HUD lists' in h and h.endswith(f'({len(hudi):,})') for h in hs):
                pb.append(f'{e}: no HUD individuals table of {len(hudi)}')
            if sami and not any('HUD excluded' in h and h.endswith(f'({len(sami):,})') for h in hs):
                pb.append(f'{e}: no excluded individuals table of {len(sami)}')
            ch = [h for h in hs if 'first-listed defendant' in h.lower()]
            rows48 = re.findall(r"<tr data-total='T48'>", t)
            if e == 'admin':
                if crt and not any('not read as organizations' in h.lower() and h.endswith(f'({len(crt):,})') for h in ch):
                    pb.append('admin: no table headed as first-listed defendants not read as organizations, with its count')
                if len(rows48) != 1:
                    pb.append('admin: T48 is not in the numbers table once')
            else:
                if ch or rows48:
                    pb.append('public: a court defendants table or the T48 row is printed')
                if not re.search(r'1 count is left out of this public edition \(T48\)', plain[e]):
                    pb.append('public: does not say it leaves T48 out')
                if crt and not re.search(r'first-listed defendants[^.]*left out of this public edition', plain[e]):
                    pb.append('public: does not say the table of first-listed defendants is left out')
        put('NM_PACKET', not pb, '; '.join(pb[:4]) or 'both editions: the section before the vectors view with the limitation line; HUD individuals and excluded '
            'individuals tables with their counts; the court table and T48 in the admin edition only, and the public edition says what it leaves out')
    else:
        put('NM_PACKET', None if not eds else False, 'no readable editions given' if not eds else 'needs both editions')
    if 'public' in eds:
        pl = plain['public'].lower()
        hit = {n for n in crt_names if wb(n, pl)}
        aside = {n for n in hit if n in other_blob or any(n in v for v in vals['hud_individuals'] | vals['sam_hud_excluded_individuals'])}
        cited_pub = sum(1 for r in crt if r['record_id'][:12] in eds['public'])
        put('NM_PUBLIC', not (hit - aside) and not cited_pub, f"{len(crt_names):,} named court defendant texts of 2 or more words looked for in the public edition: "
            f"{len(hit - aside)} found, {len(aside)} set aside (carried by another record in another role); {cited_pub} named records cited there")
    else:
        put('NM_PUBLIC', None, 'no public edition given')

    # ---------------------------------------------------------------- the screen list
    scr_ok = blk_ok = None
    if raw.get('courts') and raw.get('blocked'):
        E = J['screen_v0_8']
        given = {x.strip().lower() for x in open(raw['blocked'], encoding='utf-8') if x.strip() and not x.startswith('#')}
        base = {x.strip().lower() for x in open(raw['blocked_base'], encoding='utf-8') if x.strip() and not x.startswith('#')} if raw.get('blocked_base') else set()
        named_keys = {court_key(r['fields']['first_defendant_as_filed']).lower() for r in crt}
        screen = court_all - named_keys
        sbad = []
        if not raw.get('blocked_base'):
            sbad.append('the Washington tenant screen was not given (--blocked-base)')
        if (len(court_all), len(court_all & named_keys), len(named_keys), len(screen)) != (E['distinct_names_of_2_or_more_tokens_and_8_or_more_characters'],
                                                                                           E['of_which_first_listed_defendants_the_court_rule_names'],
                                                                                           E['named_defendant_name_keys'], E['strings']):
            sbad.append('the refused first-listed names recounted from the court file differ from the key')
        extra = given - screen - base
        if extra or not base <= given:
            sbad.append(f'{len(extra)} lines of the list are neither a refused court name nor a line of the Washington tenant screen; {len(base - given)} tenant screen lines missing')
        left = screen - given
        outside_txt = ' '.join(json.dumps([r['fields'] for r in d['records'] if r['stream'] not in NS and not r['stream'].startswith('fjc_443_') and r['stream'] != 'hud_court_name_match']
                                          + [e for e in d['entities'] if e['entity_id'] in outside and not e['entity_id'].startswith(('fjc_443_record:', 'shared_name_'))]
                                          + d['documents'] + d['gaps'] + d['law'] + d['quotes'], ensure_ascii=False).lower().split())
        # the builder's own description of each stream and its columns (manifest) is builder text, not a record: a refused form that is also a
        # phrase of that text (a truncated court entry that reads like ordinary words) cannot be screened without refusing the manifest
        # itself. It is left off only when it is there as whole words, and it is counted apart in the detail.
        _crt = ('fjc_443_case_record', 'fjc_443_party_org_name', 'hud_court_name_match', 'fjc_443_individual_defendant_named')
        man_txt = ' '.join(json.dumps([{k_: v_ for k_, v_ in (man.get(p_) or {}).items() if k_ not in _crt} for p_ in ('record_streams', 'record_columns_kept')],
                                      ensure_ascii=False).lower().split())
        in_builder_text = {n for n in left if n not in outside_txt and wb(n, man_txt)}
        unexplained = {n for n in left if n not in outside_txt} - in_builder_text
        if unexplained:
            sbad.append(f'{len(unexplained)} refused court names are off the list and are not part of a name another record carries')
        whole, part, bysrc = set(), set(), {}
        for s_, vs in vals.items():
            w = {n for n in screen if any(wb(n, v) for v in vs)}
            a = {n for n in screen if any(n in v for v in vs)}
            whole |= w; part |= a - w
            bysrc[s_] = {'as_whole_words': len(w), 'only_inside_a_longer_word': len(a - w)}
        part -= whole
        side_of = lambda ns_: {sd: sum(1 for n in ns_ if sd in court_side[n]) for sd in ('plaintiff', 'defendant')}
        if (len(whole | part), len(whole), len(part), bysrc, side_of(whole | part), side_of(whole)) != (
                E['inside_a_name'], E['as_whole_words'], E['only_inside_a_longer_word'], E['by_source'], E['inside_a_name_by_side'], E['as_whole_words_by_side']):
            sbad.append('the screen strings inside a carried name differ from the key')
        scr_ok = not sbad
        put('SCREEN', scr_ok, '; '.join(sbad) or f"{len(base)} tenant screen lines and {len(given - base)} refused court names on the list; {len(left)} left off, {len(left - in_builder_text)} each part of "
            f"a name another record carries and {len(in_builder_text)} a phrase of the builder's own stream descriptions in the manifest; {len(whole | part)} strings also inside a name the slice carries, as the key says (nothing printed)")
        # BLOCKED
        sealed = ''.join(_rd(os.path.join(rt, f)) for rt, _, fs in os.walk(B) for f in fs if f != 'export_meta.json')
        low_all = ' '.join((sealed + ' ' + ' '.join(eds.values())).lower().split())
        shared = (whole | part) & given
        masked = low_all
        if shared:
            # found on the Illinois slice: a named defendant's name is carried twice in its own record, as filed and as its court name key (the same
            # name without punctuation); a screen string inside that name is inside the key too, so the key is a carrier as well
            _keys = {norm(r['fields']['court_name_key']) for r in crt}
            carriers = sorted({v for vs in vals.values() for v in vs if any(n in v for n in shared)} | {v for v in sam_forms | _keys if any(n in v for n in shared)}, key=len, reverse=True)
            for v in carriers:
                for form in {v, _html.escape(v, quote=True), _html.escape(v, quote=False), json.dumps(v)[1:-1]}:
                    masked = masked.replace(form, ' ')
        hits = [n for n in sorted(given) if (n in shared and n in masked) or (n not in shared and wb(n, low_all))]
        blk_ok = not hits
        put('BLOCKED', blk_ok, f'{len(given)} names screened in every sealed file and the editions given; {len(shared)} are also text inside a name a names stream carries and '
            f'occur only there; {len(hits)} found elsewhere (names not printed)')
    else:
        put('SCREEN', None, 'needs the court file (--courts), the screen list (--blocked) and the Washington tenant screen (--blocked-base)')
        put('BLOCKED', False if not raw.get('blocked') else None, 'no names screen given' if not raw.get('blocked') else 'needs the court file to read the screen list')

    # ---------------------------------------------------------------- traps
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
    names_gaps = [g for g in d['gaps'] if any(all(w in (g['required_item'] + ' ' + g.get('why_required', '')).lower() for w in kw) for kw in N['gap_keywords']['keywords'])]
    own = [sec] + [str(totals.get(t, {}).get(k_, '')) for t in ('T46', 'T47', 'T48') for k_ in ('what', 'rule', 'note')] \
        + [g['required_item'] + ' ' + g.get('why_required', '') for g in names_gaps] + [json.dumps(nl, ensure_ascii=False)] \
        + [' '.join(_html.unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'<table.*?</table>', ' ', section(t), flags=re.S))).split()) for t in eds.values()]
    own_low = ' '.join(' '.join(own).lower().split())
    X['NX34'] = None if scr_ok is None else (scr_ok and blk_ok and not ({'PLT', 'DEF', 'Consumer complaint narrative', 'complainant', 'complainant_name', 'tenant_name'} & keys))
    X['NX35'] = not re.search(r'same person|same owner|the same individual|controlled by', own_low)
    sam_ids = {r['fields']['SAM Number'].lower() for r in sami if len(r['fields']['SAM Number']) >= 6}
    other_txt = json.dumps([r['fields'] for r in d['records'] if r['stream'] not in ('sam_hud_excluded_individual',)], ensure_ascii=False).lower()
    xv = open(os.path.join(B, 'data', 'cross_vector.json'), encoding='utf-8').read() if os.path.exists(os.path.join(B, 'data', 'cross_vector.json')) else ''
    X['NX36'] = not any(n in other_txt for n in sam_ids) and not any(r['record_id'] in xv or r['record_id'][:12] in xv for r in sami)
    mark = re.compile(N['rules']['marker_screen'].split('ignoring case: ', 1)[1], re.I)
    X['NX37'] = (not ({'Address 1', 'Address 2', 'Address 3', 'Address 4', 'Zip Code', 'NPI'} & keys) and not any({'Unique Entity ID', 'CAGE'} & set(r['fields']) for r in sami)
                 and not any(mark.search(' '.join(str(r['fields'].get(c) or '') for c in MARK_FIELDS)) for r in sami)
                 and ET['T47']['split']['held_back_by_the_marker_screen'] == totals.get('T47', {}).get('split', {}).get('held_back_by_the_marker_screen'))
    rule_ok = all(str(r['fields']['JURIS']) == '1' and str(r['fields']['SECTION']).strip().isdigit() and 3601 <= int(str(r['fields']['SECTION']).strip()) <= 3631
                  and r['fields']['first_plaintiff_reads_united_states'] is True and not is_org(r['fields']['first_defendant_as_filed'])
                  and r['fields']['fjc_row_id'] in rowids for r in crt)
    X['NX38'] = rule_ok and not ({'case_title', 'TITLE', 'title_of_case'} & keys) and ('public' not in eds or not {n for n in crt_names if wb(n, plain['public'].lower())}
                                                                                         - {n for n in crt_names if n in other_blob or any(n in v for v in vals['hud_individuals'] | vals['sam_hud_excluded_individuals'])})
    X['NX39'] = not re.search(r'\b(guilty|fraud\w*|convicted)\b', own_low)
    lim_ok = lim in ' '.join(sec.lower().split()) and all(lim in ' '.join(_html.unescape(re.sub(r'<[^>]+>', ' ', section(t))).lower().split()) for t in eds.values()) and len(eds) == 2
    # Reading widened 2026-12-21, before any fourth-version slice was sealed: every report line outside a table row, every finding's statement
    # and not-shown lines, every gap and both whole editions (tables left out) are read for a court defendant spoken of as an individual or a
    # person. The first reading looked at the names section only, and a trial slice whose court findings said "an individual is named" passed.
    wide = [l for t in rep.values() for l in t.splitlines() if not l.startswith('|')]
    wide += [x for f in d['findings'] for x in [f.get('statement', '')] + list(f.get('not_shown', []))]
    wide += [g['required_item'] + '. ' + g.get('why_required', '') for g in d['gaps']]
    for t in eds.values():
        wide += _html.unescape(re.sub(r'<[^>]+>', '\n', re.sub(r'<table.*?</table>', ' ', t, flags=re.S))).split('\n')
    w41 = sorted(set(court_person_lines(wide)))
    X['NX41'] = None if len(eds) != 2 else (lim_ok and not w41 and not re.search(r'individuals? the united states sued|defendants? (who|that) (is|are) (a |an )?(person|people|individuals?)\b', own_low)
                                            and not any(re.match(r'individuals? ', h.lower()) and 'defendant' in h.lower() for t in eds.values() for h in heads(section(t))))
    X['NX42'] = (not any(re.search(r'address|phone|fax|email', k_, re.I) for r in hudi for k_ in r['fields']) and not never)
    return X
