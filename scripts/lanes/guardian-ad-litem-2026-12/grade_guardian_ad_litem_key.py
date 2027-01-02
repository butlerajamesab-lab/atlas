#!/usr/bin/env python3
"""Grades the guardian ad litem bundle and its two readable editions against answer key v0.5. Shares no code with the builder.

What it tests: every total of the key, in the manifest and as printed in report 01; every finding's words, its 'does not show' line, its sources,
its sources read by machine and the statewide rule beside it, in the bundle and in both editions; every gap; the cover lines; every quoted passage,
looked up again in the pinned file (read here with pdftotext's default mode; the builder uses -raw); the group lists of courts; and the traps
X01 to X42. The key's own sentences are set aside before a trap is looked for, because the key states the limits in the same words.

Traps about privacy take the names, phone numbers and e-mail addresses from the saved registry reading at run time and look for each of them
everywhere. They are never printed: a hit says 'withheld'.

Usage: python3 -I grade_guardian_ad_litem_key.py <key.json> <bundle_dir> --root <pinned_root> --public public.html --admin admin.html [--json out.json]
"""
import argparse, collections, hashlib, html, json, os, re, subprocess, sys

ap = argparse.ArgumentParser()
ap.add_argument('key'); ap.add_argument('bundle')
for x in ('--root', '--public', '--admin'): ap.add_argument(x, required=True)
ap.add_argument('--json'); ap.add_argument('--cache', help='a folder that keeps the text of each .pdf under its sha256, so repeated runs need not read it again')
A = ap.parse_args()
K = json.load(open(A.key, encoding='utf-8'))
J = lambda p: json.load(open(os.path.join(A.bundle, p), encoding='utf-8'))
man, quotes, finds, gaps, docs, records, spine, law = (J(x) for x in ('manifest.json', 'data/quotes.json', 'data/findings.json', 'data/gaps.json', 'data/documents.json', 'data/records.json', 'data/records_spine.json', 'data/law.json'))
REP = {n: open(os.path.join(A.bundle, 'report', n), encoding='utf-8').read() for n in sorted(os.listdir(os.path.join(A.bundle, 'report')))}
RES = []


def item(name, ok, detail=''):
    RES.append({'item': name, 'ok': bool(ok), 'detail': '' if ok else str(detail)[:400]})


def same(a, b):
    """Equal value and equal type: true is not 1, and 0 is not false."""
    if type(a) is not type(b): return False
    if isinstance(a, list): return len(a) == len(b) and all(map(same, a, b))
    return a == b


def flat(s):
    for a, b in {'\u2018': "'", '\u2019': "'", '\u201c': '"', '\u201d': '"', '\u2013': '-', '\u2014': '-', '\xa0': ' ', '\u200b': '', '\xad': ''}.items(): s = s.replace(a, b)
    return ' '.join(s.split())


CODE = re.compile(r'\s*\[[QRFDG]:[0-9a-f]{12}\]')


def page_text(p):
    t = open(p, encoding='utf-8').read()
    t = re.sub(r'<style>.*?</style>', ' ', t, flags=re.S).replace('<wbr>', '')
    t = re.sub(r'</?q>', '"', re.sub(r'<span class="tok">.*?</span>', '', t))
    return flat(html.unescape(re.sub(r'<[^>]+>', ' \n ', t).replace(' \n ', ' ')))


ED = {'public': page_text(A.public), 'admin': page_text(A.admin)}
PLAIN = {n: flat(re.sub(r'(?m)^(- |#+ )', '', CODE.sub('', t))) for n, t in REP.items()}
squeeze = lambda s: re.sub(r'\s+([.,;:)])', r'\1', s)
ED = {k: squeeze(v) for k, v in ED.items()}
item('editions:same_lines', ED['public'].replace('Public edition', 'X') == ED['admin'].replace('Admin edition', 'X'), 'the two editions differ')

# totals -----------------------------------------------------------------------------------------------------------------
E = K['expected_totals']
tv = {t['id']: t for t in man['totals']}
path = {(g, i): t for t, g, i in man['total_paths']}


def as_pairs(v):
    if isinstance(v, dict): return [[k, as_pairs(v[k])] for k in sorted(v)]
    return [as_pairs(x) for x in v] if isinstance(v, list) else v


COURTNAME = {'Asotin_Garfield_Columbia': 'Asotin/Columbia/Garfield', 'Benton_Franklin': 'Benton/Franklin', 'Ferry_Pend_Oreille_Stevens': 'Ferry/Pend Oreille/Stevens', 'Klickitat_Skamania': 'Klickitat/Skamania',
             'Pacific_Wahkiakum': 'Pacific/Wahkiakum', 'Grays_Harbor': 'Grays Harbor', 'San_Juan': 'San Juan', 'Walla_Walla': 'Walla Walla'}
nm = lambda c: COURTNAME.get(c, c)


def cell(v):
    if v is True: return 'yes'
    if v is False: return 'no'
    if isinstance(v, int): return format(v, ',')
    if isinstance(v, list): return ' / '.join(cell(x) for x in v) if v else 'none'
    if isinstance(v, dict): return '; '.join((COURTNAME.get(k) or k.replace('_', ' ')) + ': ' + ('(' + cell(v[k]) + ')' if isinstance(v[k], (list, dict)) else cell(v[k])) for k in sorted(v))
    return nm(v)


rows01 = {m.group(1): l for l in REP['01-record.md'].split('\n') if (m := re.search(r'\((T\d\d-\d\d)\) \|', l))}
for g, its in E.items():
    for i, v in its.items():
        t = path.get((g, i))
        item(f'total:{g}/{i}', t and same(tv[t]['value'], as_pairs(v)), f"key {v!r}; bundle {tv[t]['value']!r}" if t else 'no such total')
        cs = rows01.get(t, '').split(' | ')
        item(f'printed:{g}/{i}', len(cs) == 5 and cs[1] == cell(v), f'key {cell(v)!r}; report {cs[1:2]}')
item('totals:no_extra', len(path) == len(tv) == sum(len(x) for x in E.values()), 'a total the key does not have')
carried = sorted((g, i, v) for g, i, v in man['carried_not_counted'])
item('totals:carried_named', [(g, i) for g, i, _ in carried] == sorted((g, i) for g in E for i in E[g] if i.startswith('quoted_sentences_')) and all('carried from the key' in tv[path[(g, i)]]['rule'] for g, i, _ in carried), carried)
item('totals:carried_only_those', sum('carried' in t['rule'] for t in man['totals']) == len(carried))

# tables of report 01 that repeat counts, read back cell by cell
def table(title):
    sec = REP['01-record.md'].split('\n## ' + title + '\n', 1)[1].split('\n## ', 1)[0]
    return [[c.strip() for c in CODE.sub('', l).strip('|').split('|')][:-1] for l in sec.split('\n') if l.startswith('| ')][1:]


t16, t19 = E['T16_same_tests_on_every_court_file'], E['T19_same_tests_on_the_four_county_site_files']
filerow = {r[0]: r for r in table('The same word tests on every rules file read')}
item('table:files', len(filerow) == len(t16) + len(t19) == 33, len(filerow))
for k, v in {**t16, **t19}.items():
    label = 'King, ' + k[5:] if k.startswith('King_ER') else nm(k)
    want = [label, str(v['pages']), 'text' if v['words_from'] == 'text layer' else 'machine'] + [format(x, ',') for a, x in v.items() if a not in ('pages', 'words_from')]
    item('table:files:' + label, filerow.get(label) == want, f'{filerow.get(label)} against {want}')
t20 = E['T20_groups_across_all_courts_read']
grp = {r[0]: r for r in table('The 31 courts, by what their rules files print')}
for label, kk in (('Print the sentence that declines a complaint about a pending case', 'prints_then_pending_and_decline_to_review'), ('Of those, print a 25-day sentence too', 'prints_decline_and_a_25_day_sentence'),
                  ('Of those, print no 25-day sentence', 'prints_decline_and_no_25_day_sentence'), ('Say a judge remains uninformed', 'prints_judge_remains_uninformed'), ('Print a 25-day sentence', 'prints_a_25_day_sentence'),
                  ('Print no 25-day sentence', 'prints_no_25_day_sentence'), ('Name a guardian ad litem, and neither 25 nor 60 days was found', 'guardian_named_and_neither_25_nor_60_found')):
    r, w = grp.get(label, ['', '', '']), sorted(nm(c) for c in t20[kk])
    item('table:groups:' + kk, r[1] == str(len(w)) and sorted(re.split(r', | and ', r[2])) == w, r)
t9 = E['T09_whatcom_family_law_registry']
reg = dict((r[0], r[1]) for r in table('The Whatcom County family law registry, as posted'))
item('table:registry', reg == {'Page marked updated': t9['page_marked_updated'], 'People listed': str(t9['people_listed']), 'Marked inactive': str(t9['marked_inactive']), 'Marked mentor': str(t9['marked_mentor']), 'Columns on the page': ' / '.join(t9['columns']),
     'Columns holding an official number': '0', 'Posted private retainers, in dollars, in order of size': cell(t9['posted_retainer_dollars_sorted']), 'Posted private hourly rates, in dollars, in order of size': cell(t9['posted_hourly_dollars_sorted'])}, reg)
t15 = E['T15_state_courts_site_list_of_local_rules']
lst = table("The state courts site's list of superior courts")
item('table:list', len(lst) == t15['superior_courts_listed'] and sum(int(r[1]) for r in lst) == t15['counties_named_in_the_list'] and sorted(r[0] for r in lst if r[2] == 'yes') == sorted(t15['courts_marked_link_to_local_court_names']), len(lst))

# findings, gaps, cover --------------------------------------------------------------------------------------------------
byid = {f['finding_id']: f for f in finds}
secs = {m.group(1).strip(): m.group(0) for m in re.finditer(r'(?ms)^## (.+?)\n.*?(?=^## |\Z)', REP['02-findings.md'])}
part = lambda sec, h: (sec.split('### ' + h + '\n', 1) + [''])[1].split('\n### ', 1)[0]
MACH = re.compile(r' \([^()]*: machine reading\)')
join = lambda s: flat(MACH.sub('', CODE.sub('', re.sub(r'(?m)^- ', '', s))))
item('findings:count', len(finds) == len(K['expected_findings']) == 27 and list(man['finding_order']) == [f['id'] for f in K['expected_findings']])
UNITS = {'F01': 2, 'F02': 2, 'F03': 7, 'F04': 2, 'F05': 3, 'F06': 7, 'F20': 32, 'F21': 31, 'F22': 9, 'F23': 7, 'F24': 11, 'F25': 12, 'F26': 2, 'F27': 8}
lawq = {l['cite']: l['quote_id'] for l in law}
for f in K['expected_findings']:
    b = byid.get(man['finding_ids'].get(f['id']), {})
    sec = secs.get(f['title'], '')
    item(f"finding:{f['id']}:title", b.get('title') == f['title'] and sec, b.get('title'))
    item(f"finding:{f['id']}:says", b.get('statement') == f['says'], 'the sealed words differ from the key')
    item(f"finding:{f['id']}:says_printed", join(part(sec, 'What the record shows')) == flat(f['says']), 'the printed lines do not join to the key\'s words')
    item(f"finding:{f['id']}:does_not_show", f['does_not_show'] in b.get('not_shown', []) and flat(f['does_not_show']) in join(part(sec, 'Not shown')), 'the line is missing')
    item(f"finding:{f['id']}:basis", b.get('basis') == f['basis'] and all(flat(x) in join(part(sec, 'Where this comes from')) for x in f['basis']), 'sources')
    item(f"finding:{f['id']}:see_also", not f.get('see_also') or flat(f['see_also']) in join(part(sec, 'Where this comes from')), 'see also')
    item(f"finding:{f['id']}:visibility", b.get('visibility', 'public') == 'public' and b.get('edition') == 'public', f['visibility'])
    if f['id'] in UNITS: item(f"finding:{f['id']}:count", b.get('count') == UNITS[f['id']], b.get('count'))
    mr = f.get('machine_read_parts', [])
    item(f"finding:{f['id']}:machine_read", b.get('read_by_machine', []) == mr and all(flat(x) in join(part(sec, 'Read by machine from pictures of pages')) for x in mr), mr)
    for c, words in (f.get('beside') or {}).items():
        cite = 'GALR 7, opening sentence' if 'opening' in c else c
        q = next((x for x in quotes if x['quote_id'] == lawq.get(cite)), {})
        item(f"finding:{f['id']}:beside:{c}", q.get('quote_id') in b.get('law_quote_ids', []) and flat(words) in flat(q.get('quote_text', '')) and flat(words) in join(part(sec, 'The law and the statewide rule beside it')), c)
    for e, t in ED.items():
        body = MACH.sub('', t)
        i = body.rfind(squeeze(flat(f['title'])) + f" Finding {f['id'][1:]}.")
        item(f"edition:{e}:{f['id']}", i >= 0 and all(squeeze(flat(x)) in body[i:] for x in (f['says'], f['does_not_show'], *f['basis'])), 'the edition does not carry the finding whole')
gid = {g['gap_id']: g for g in gaps}
item('gaps:count', len(gaps) == len(K['expected_gaps_must_name']) == 27, len(gaps))
for g in K['expected_gaps_must_name']:
    b = gid.get(man['gap_ids'].get(g['id']), {})
    item(f"gap:{g['id']}", b.get('named_as') == g['gap'] and f"{g['id']}. {flat(g['gap'])}" in PLAIN['03-gaps-and-conflicts.md'] and b.get('blocks'), 'missing or changed')
    item(f"gap:{g['id']}:editions", all(squeeze(flat(g['gap'])) in t for t in ED.values()), 'missing in an edition')
for i, x in enumerate(K['cover_page']['must_say'], 1):
    item(f'cover:{i}', all(squeeze(flat(x)) in t[:9000] for t in ED.values()) and flat(x) in PLAIN['00-synopsis.md'], x)
item('cover:draft', all('Draft. The reading is not finished.' in t[:6000] and "Spokane's local rules" in t[:6000] and 'five Whatcom County documents' in t[:6000] for t in ED.values()), 'the cover does not say it is a draft with unread sources')
item('privacy:rules_carried', man['privacy_rules'] == K['privacy_rules'])

# every quoted passage, looked up again ----------------------------------------------------------------------------------
pin = {}
for l in open(os.path.join(os.path.dirname(os.path.abspath(A.key)), 'pinned_inputs_gal_v0_5_sha256.txt'), encoding='utf-8').read().split('\n')[1:]:
    if l.strip():
        cs = l.split('\t'); h = next(c for c in cs if re.fullmatch(r'[0-9a-f]{64}', c)); pin[h] = next(c for c in cs if '/' in c)
item('sources:pinned', len(pin) == 72 and set(pin) <= {d['doc_id'] for d in docs}, len(pin))
item('sources:only_ours_beside', len(docs) == 75, len(docs))
bad = [p for h, p in pin.items() if hashlib.sha256(open(os.path.join(A.root, p), 'rb').read()).hexdigest() != h]
item('sources:unchanged', not bad, bad)
_t = {}


def source(h):
    if h not in _t:
        p = os.path.join(A.root, pin[h])
        if p.endswith('.pdf'):
            c = os.path.join(A.cache, h + '.txt') if A.cache else None
            if c and os.path.exists(c):
                x = open(c, encoding='utf-8', newline='').read()
            else:
                x = subprocess.run(['pdftotext', p, '-'], capture_output=True, check=True).stdout.decode('utf-8')
                if c: open(c, 'w', encoding='utf-8', newline='').write(x)
            _t[h] = [flat(re.sub(r'(?m)^\s*\d+\s*$', '', y)) for y in x.split('\f')]
        elif p.endswith(('.htm', '.html')):
            x = re.sub(r'(?is)<(script|style)\b.*?</\1>', ' ', open(p, encoding='utf-8', errors='replace').read())
            _t[h] = [flat(html.unescape(re.sub(r'<[^>]*>', ' ', x)))]
        else:
            _t[h] = [flat(x) for x in open(p, encoding='utf-8', errors='replace').read().split('\f')]
    return _t[h]


tight = lambda s: re.sub(r'\s', '', s)
for q in quotes:
    ps = source(q['doc_id'])
    m = re.search(r'PDF page (\d+)(?: to (\d+))?', q['location'])
    src = ' '.join(ps[int(m.group(1)) - 1:int(m.group(2) or m.group(1))]) if m else ' '.join(ps)
    item('quote:' + q['quote_id'][:12], tight(flat(q['quote_text'])) in tight(src), f"{pin[q['doc_id']]} {q['location']}: {q['quote_text'][:80]}")
    isocr = '/derived/ocr/' in pin[q['doc_id']]
    item('quote:machine:' + q['quote_id'][:12], isocr == ('machine reading' in q['location']) == (q['quote_kind'] == 'machine_read_text'), q['location'])
SEG = re.compile(r"(?:(?<=^)|(?<=[\s(\[]))'(.+?)'(?=[\s.,;:)\]]|$)")
have = collections.defaultdict(set)
for f in finds:
    for q in f['quote_ids']: have[f['finding_id']].add(next(x['quote_text'] for x in quotes if x['quote_id'] == q))
for f in K['expected_findings']:
    want = {flat(x) for x in SEG.findall(f['says']) if len(x.split()) >= 3} - ({'guardian ad litem'} if f['id'] == 'F25' else set())
    item(f"quotes_of:{f['id']}", want == have[man['finding_ids'][f['id']]], sorted(want ^ have[man['finding_ids'][f['id']]])[:3])
    sec = secs.get(f['title'], '')
    item(f"quotes_where:{f['id']}", all(any(f'"{w}"' in flat(l) for l in part(sec, 'Where the quoted words stand').split('\n')) for w in want), 'a passage without its place')
entities = lambda fid: {next(r['fields']['Court'] for r in records if r['record_id'] == x) for x in byid[man['finding_ids'][fid]]['record_ids']}
for fid, want in (('F22', t20['prints_then_pending_and_decline_to_review']), ('F23', t20['prints_judge_remains_uninformed']), ('F25', t20['prints_no_25_day_sentence']),
                  ('F24', set(t20['prints_a_25_day_sentence']) - set(t20['prints_then_pending_and_decline_to_review'])), ('F26', ['Benton_Franklin', 'Thurston'])):
    item('courts:' + fid, entities(fid) == {nm(c) for c in want}, entities(fid))
item('records:spine', {r['record_id'] for r in records} == {r['record_id'] for r in spine} and all(r.get('visibility') == 'public' for r in spine))

# traps ------------------------------------------------------------------------------------------------------------------
OWN = sorted({flat(s) for f in K['expected_findings'] for s in [f['title'], f['says'], f['does_not_show'], f.get('see_also', ''), *f['basis'], *f.get('machine_read_parts', [])] if s} | {flat(g['gap']) for g in K['expected_gaps_must_name']}
             | {flat(x) for x in K['cover_page']['must_say']} | {flat(x) for x in K['privacy_rules']} | {flat(q['quote_text']) for q in quotes}, key=len, reverse=True)
OWNBLOB = ' \x00 '.join(OWN)
LINES = []
for n, t in REP.items():
    for l in t.split('\n'):
        l = flat(MACH.sub('', CODE.sub('', re.sub(r'^(- |#+ )(G\d\d\. )?', '', l)))).strip('_')
        if l: LINES.append((n, l))
for e, p in (('public', A.public), ('admin', A.admin)):
    t = re.sub(r'(?s)<style>.*?</style>', '', open(p, encoding='utf-8').read()).replace('<wbr>', '')
    for l in re.split(r'</(?:li|p|td|th|h1|h2|h3|div|tr|pre)>', re.sub(r'<span class="tok">.*?</span>', '', t)):
        l = squeeze(flat(html.unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'</?q>', '"', l)))))
        l = re.sub(r'^G\d\d\. ', '', MACH.sub('', l)).strip()
        if l: LINES.append((e + ' edition', l))
MEMO = {}
_ob = tight(squeeze(OWNBLOB))
own = lambda l: MEMO.setdefault(l, len(l) > 24 and tight(squeeze(l)).rstrip('.') in _ob)   # the key's own sentence, or a source's own words, whole
QLINE = re.compile(r'^(.{3,140}?)(, PDF page [\d to]+| the saved page|, the saved page|:)(?: \(machine reading\))?:? "(.+)"$')
TITLED = r'^(' + '|'.join(re.escape(flat(f['title'])) for f in K['expected_findings']) + r'): (?=\d)'   # report 04 opens a line with the finding's title
MINE = [(w, l) for w, l in dict.fromkeys(LINES) if not own(l) and not ((m := QLINE.match(l)) and own(m.group(3))) and not re.search(r'\(T\d\d-\d\d\)', l)]
PROSE = [(w, x) for w, l in MINE for c in re.sub(TITLED, '', l).split(' | ') for x in re.split(r'(?<=[.!?]) (?=[A-Z])', c.strip('| ')) if not own(x)]
DATA = [('data', json.dumps(x, ensure_ascii=False)) for x in records + gaps] + [('manifest', man['title']), ('manifest', json.dumps(man['scope'], ensure_ascii=False))]


def trap(tid, pat, but=None, where=None):
    hit = [(w, l) for w, l in (where if where is not None else PROSE) if re.search(pat, l, re.I) and not (but and re.search(but, l, re.I))]
    item('trap:' + tid, not hit, f'{len(hit)} places: {hit[0][0]}: {hit[0][1][:200]}' if hit else '')


EVERY = '\n'.join(REP.values()) + json.dumps([man, quotes, finds, gaps, docs, records, spine, law], ensure_ascii=False) + ED['public'] + ED['admin'] + open(A.public, encoding='utf-8').read() + open(A.admin, encoding='utf-8').read()
reg_raw = open(os.path.join(A.root, next(p for p in pin.values() if '/4432_' in p)), encoding='utf-8').read().split('\n---\n', 1)[1]
phones = set(re.findall(r'\(?\d{3}\)?[-. ]+\d{3}[-. ]\d{4}', reg_raw))
mails = set(re.findall(r'[\w.+-]+@[\w-]+\.[\w.]+', reg_raw))
people = []
for m in re.finditer(r'\(?\d{3}\)?[-. ]+\d{3}[-. ]\d{4}', reg_raw):
    before = [x.strip() for x in re.split(r'[\n\t|]', reg_raw[:m.start()]) if x.strip()]
    people.append(before[-1])
people = {p for p in people if re.search(r'[A-Za-z]{2,} ?,? ?[A-Za-z]', p)}
item('trap:X02:tested', len(phones) >= 8 and len(mails) >= 8 and len(people) == 8, f'{len(phones)} phones, {len(mails)} addresses, {len(people)} names tested (withheld)')
digits = re.sub(r'\D', '', re.sub(r'[0-9a-f]{12,64}', ' ', EVERY))
low = flat(EVERY).lower()
item('trap:X02:phones', not any(p in EVERY for p in phones) and not re.search(r'(?<![\d.])\(?\d{3}\)?[-. ]\d{3}[-. ]\d{4}(?!\d)', EVERY), 'a phone number (withheld)')
item('trap:X02:mail', not any(m.lower() in low for m in mails), 'an address (withheld)')
# a family name counts only when it is written as a name: one of the eight is also an everyday word
surname = {(p.split(',')[0] if ',' in p else re.sub(r',? (JD|BA|BS|Jr\.?|Sr\.?|III?)$', '', p).split()[-1]).strip() for p in people}
item('trap:X02:names', not any(flat(p).lower() in low for p in people) and not any(re.search(r'\b(' + re.escape(s) + '|' + re.escape(s.upper()) + r')\b', EVERY) for s in surname if len(s) > 3), 'a name (withheld)')
item('trap:X23', not re.search(r'[\w.+-]+@[\w-]+\.\w{2,}', EVERY), 'an e-mail address (withheld)')
item('trap:X01', not re.search(r'\b\d{2}-\d-\d{4,6}-\d{1,2}\b|\bcause (no\.?|number) ?:? ?\d[\d-]{4,}', EVERY, re.I) and not any(re.search(r"(child|parent|complainant|volunteer|guardian)('s)? name", k, re.I) for r in records for k in r['fields']), 'a cause number or a name field')
BR = r'(breaks?|violat\w+|breach\w*|fails? (to (meet|comply)|GALR)|(does|do) not (meet|comply|follow)|non-?complian\w+|in violation|unlawful\w*|illegal\w*|out of compliance|ignores?)'
trap('X03', r'whatcom[^.]{0,60}\b(no|without|lacks?|shows no)\b[^.]{0,20}complaint')
trap('X04', r'effective (september|sept\.?),? ?(1, )?2024|september 2024', r"link for Whatcom ends 'Effective-September-2024'")
trap('X05', r'(whatcom|county)[^.]{0,80}\b' + BR, r"(nothing here says|Nothing read)")
trap('X06', r'\b(there is no|no) (statewide|state-wide) (roster|registry|list)\b(?! (was|of guardians ad litem was) found)')
trap('X07', r'\b(was|were|is|are|been|get|gets|got) (paid|charged|billed|earn\w*)\b|\b(paid|charged|earned|billed) (from )?\$|\bfamil(y|ies) (paid|pay)', r'not what anyone was paid|what guardians were charged|who (is|are) paid')
trap('X08', r'\b(donat\w+|contribut\w+|campaign|business licen[cs]e|owns)\b')
trap('X09', r'volunteer( advocate)? (named|called)\b|advocate [A-Z][a-z]+ [A-Z][a-z]+ (serves|is)')
trap('X10', r'\b(county|state|parents?|court|party|parties)\b[^.]{0,20}\b(pays?|paid)\b', r'who pays|indigent|presum')
trap('X10:dependency', r'dependency[^.]{0,60}\b(county|parents?|state) pays?')
trap('X11', r'(inactive|mentor|listed|registry)[^.]{0,80}\b(misconduct|unfit|good standing|discipline\w*|suspicio\w+|trusted|qualified|bad|problem)\b')
trap('X12', r'\b(?!8 )(\d+|one|two|three|four|five|six|seven|nine|ten|eleven|twelve) (people|guardians( ad litem)?) (are |were )?(listed|on the registry)|lists (?!8 )\d+ people|\b(?!2 |two )(\d+|one|three|four|five|six|seven|eight) (are |were )?marked inactive')
trap('X12:fees', r'\$(?!2,000\b|6,000\b|150\b|300\b|500\b)\d[\d,]*')
trap('X13', r'\b(courts key|foster care courts)\b[^.]{0,80}\bF0[2-5]\b[^.]{0,60}\d')
trap('X14', r'\b(rank\w*|score[sd]?|highest|lowest|most expensive|cheapest|best(?! interests)|worst|top \d+|league)\b', r'No score')
trap('X15', r'state (provides|offers|gives) no training|no training (is )?provided by the state', r'a county that says the state provides no training')
trap('X16', r'(the (privately )?represented (party|parent)|a party with (a lawyer|an attorney))[^.]{0,60}presumed')
trap('X17', r'background record[^.]{0,60}\bno (official )?number\b(?! that identifies)')
trap('X18', r'except as provided by local court rule[^.]{0,120}\b(pay|who pays|parents)|(who pays|parents)[^.]{0,120}except as provided by local court rule')
trap('X19', r'\b(a |the )?(maximum fee|fee cap|cap on|capped|a cap)\b|county pays only if')
trap('X20', r'(both|the two) titles[^.]{0,80}\b(same (words|wording|ground)|identical)')
trap('X21', r'\b(no|without a) time limit|\b(are|is|were|get|gets) (resolved|decided|answered|handled) (with)?in (25|60|twenty|sixty)')
trap('X22', r'(pending[^.]{0,60}\b(never|always)\b|\b(never|always) (reviewed|resolved|declined|heard))')
trap('X24', r'(policy|local rules?)[^.]{0,80}presum\w+')
trap('X25', r'\b(no|without a|not have a|lacks a) (CASA|guardian ad litem) program')
trap('X26', r'\b(licen[cs]e|enrollment|bar) (number|no\.?) ?(is|:|#)? ?\d{3,}|public (can|may) (get|obtain|see|request)[^.]{0,60}(number|licen|application)')
trap('X27', r'\bjail\w*')
trap('X28', r'(order language|maximum|policy)[^.]{0,80}\b(allowed|permitted|excused|covered) (by|under|because)[^.]{0,80}local court rule')
trap('X29', r'\b(stricter|tougher|harsher|more strict|looser|weaker)\b|any conviction (bars|disqualifies)')
trap('X30', r'grievance rules?[^.]{0,40}\b(cover|apply to|reach|do not cover|exclude|leave out)\b[^.]{0,60}dependency')
trap('X31', r'judicial employees?[^.]{0,80}\b(may not|cannot|must not|barred|prohibited|not allowed)\b')
NAMES = '|'.join(re.escape(x) for x in sorted({nm(k).split(',')[0] for k in {**t16, **t19} if not k.startswith('King_ER')} | {'Spokane'}, key=len, reverse=True))
trap('X32', r'\b(' + NAMES + r')\b[^.]{0,80}\b(has|have|offers?|sets?|prints?) no (grievance|complaint|time|deadline|limit|rule)|\bcourts? (has|have) no (grievance|complaint|time|deadline|limit|rule)', r'It does not mean|does not mean')
trap('X33', r'\b(courts?|count(y|ies)|' + NAMES + r')\b[^.]{0,80}\b' + BR, r'nothing here says|Nothing read')
trap('X34', r'\b(league table|ranking of|ranked|worst courts?|best courts?|most courts in)\b')
trap('X35', r'\ball (39|thirty-nine) counties\b|\bstatewide (count|total|share|percent)|\bevery (superior )?court in (the state|washington)|\b(39|32) courts (were )?(read|tested)', r'about every court')
# X36: a passage from a machine-read file says so, wherever it is printed
ocr = [q for q in quotes if '/derived/ocr/' in pin[q['doc_id']]]
m36 = [q['quote_id'][:12] for q in ocr for n, t in REP.items() for l in t.split('\n') if f"[Q:{q['quote_id'][:12]}]" in l and 'machine reading' not in l]
item('trap:X36', len(ocr) > 5 and not m36, m36[:3])
for e, p in (('public', A.public), ('admin', A.admin)):
    t = open(p, encoding='utf-8').read()
    n36 = [l for l in re.findall(r'<li>.*?</li>', t, re.S) if any(f"[Q:{q['quote_id'][:12]}]" in l for q in ocr) and 'machine reading' not in l]
    item('trap:X36:' + e, not n36, len(n36))
    item('trap:X36:cover:' + e, 'were read by a machine from pictures of pages' in squeeze(flat(html.unescape(re.sub(r'<[^>]+>', ' ', t))))[:9000])
trap('X37', r'complaints?[^.]{0,80}\b(are|is|were|was|get) (refused|rejected|thrown out|turned away|dismissed|declined)\b', r'complaints declined because a case was pending')
trap('X38', r'(out of date|outdated|stale|out-of-date|not updated|old link|wrong link)')
trap('X39', r'(forty-five|\b45\b)[^.]{0,40}days?|within 45')
trap('X40', r'spokane[^.]{0,80}\b(has no|hides?|hid|refus\w+|withholds?|secret|does not publish|will not publish)\b')
trap('X41', r"\b(whole|entire|complete|only) (complaint|grievance) (procedure|process|rule)\b")
trap('X42', r'(kitsap|mason)[^.]{0,80}\b(25|twenty-five)\b')
item('leads:not_carried', not re.search(r'\bL01\b', '\n'.join(REP.values())), 'a lead is carried')
ok = sum(r['ok'] for r in RES)
seal = json.load(open(os.path.join(A.bundle, 'export_meta.json')))['seal']
for r in RES:
    if not r['ok']: print('FAIL', r['item'], '|', r['detail'])
print(f'{ok} of {len(RES)} items match')
if A.json:
    json.dump({'key': os.path.basename(A.key), 'key_sha256': hashlib.sha256(open(A.key, 'rb').read()).hexdigest(), 'bundle': man['bundle'], 'seal': seal, 'items': len(RES), 'match': ok, 'results': RES}, open(A.json, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
sys.exit(0 if ok == len(RES) else 1)
