"""Screen list for one housing bundle built with the names layer (builder 0.8.0, key WA v0.8): the names shared check 9 and the
grader's BLOCKED item look for in every sealed file. Scratch only: the output holds names and is never placed, sealed or committed.

Usage: make_screen_080.py <bundle_dir> <wa_ag_csv> <nos443_tsv> <recount_courts_v2.py> <out> [<earlier AG screen, to compare>]

What is on the list (key WA v0.8, screen_v0_8). The list is complete: nothing is taken off because another file shares the text.
 1. Names found only in the Attorney General file's tenant category (complaints against manufactured-home tenants): the business text of
    that category's rows, less any text that is also the business of a row in a category the bundle carries. Taken from the raw file.
 2. First-listed court party names (plaintiff and defendant) on the bundle's own 443 rows that the organization rule refuses, of 2 or
    more tokens and 8 or more characters. Left off: the first-listed defendants the court rule names (United States plaintiff, Fair
    Housing Act section; stream fjc_443_individual_defendant_named), and, as in the earlier screen (make_screen_060.py), a refused form
    that is part of an organization or place name carried by a record outside the names streams.
 Not on the list any more: individuals HUD excluded. They are named by SAM Number (key v0.7, his 2026-12-21 rule); the grader's X26
 still looks for their street addresses and ID numbers, and for any row the marker screen holds back.

 A string of this list can also be text a names stream carries from its own source (a deed party, a registered contact): two government
 files share it, or it sits inside a longer, different name. The shared name check is therefore run with the names streams' name fields
 given as official system-side name fields (--system-name-streams, printed below as check9_system_name_streams): an occurrence is set
 aside only inside such a field's own value. The key states how many strings that is (screen_v0_8, from names/recount_names_v2.py); the
 grader's SCREEN item counts them again and X46 and X27 read each occurrence.
Prints counts only."""
import csv, hashlib, json, re, sys
B, AG, TSV, RC, OUT = sys.argv[1:6]
OLD = sys.argv[6] if len(sys.argv) > 6 else None
src = open(RC, encoding='utf-8').read()
ns = {'re': re, 'hashlib': hashlib}
exec(src[src.index('ORG_WORDS = '):src.index('fp = lambda')], ns)
recs = json.load(open(B + '/data/records.json'))
ents = json.load(open(B + '/data/entities.json'))
man = json.load(open(B + '/manifest.json'))
NS = ('county_deed_party_named', 'county_tax_account_attention_line', 'county_buyer_person_name_group', 'seattle_registration_contact_name',
      'seattle_contact_name_group', 'hud_participant_individual', 'sam_hud_excluded_individual', 'sam_hud_exclusion_notes', 'fjc_443_individual_defendant_named')
NAME_FIELDS = ('party_as_recorded', 'attention_line_as_published', 'name_text', 'names_as_recorded', 'property_contact_name_as_published', 'names_as_published',
               'individual_names_as_listed', 'Name', 'First', 'Middle', 'Last', 'first_defendant_as_filed', 'court_name_key')


def strs(v):
    if isinstance(v, str):
        yield v
    elif isinstance(v, list):
        for x in v:
            yield from strs(x)


norm = lambda v: ' '.join((v or '').lower().split())
wb = lambda n, t: n in t and re.search(r'(?<![a-z])' + re.escape(n) + r'(?![a-z])', t) is not None

# 1. the Attorney General file's tenant category
carried_cats = {r['fields']['businesscategory'] for r in recs if r['stream'] == 'wa_ag_complaint'}
t_names, c_names, t_rows = set(), set(), 0
with open(AG, newline='', encoding='utf-8') as fh:
    for r in csv.DictReader(fh):
        c = r['businesscategory'].strip()
        if 'MH Tenant' in c:
            t_rows += 1
            if norm(r['business']):
                t_names.add(norm(r['business']))
        elif c in carried_cats and norm(r['business']):
            c_names.add(norm(r['business']))
ag = t_names - c_names
ag_screen = ag

# 2. refused court names on the bundle's own rows
rowids = {r['fields']['fjc_row_id'] for r in recs if r['stream'] == 'fjc_443_case_record'}
named = {r['fields']['court_name_key'] for r in recs if r['stream'] == 'fjc_443_individual_defendant_named'}
named |= {ns['court_key'](r['fields']['first_defendant_as_filed']) for r in recs if r['stream'] == 'fjc_443_individual_defendant_named'}
lines = open(TSV, encoding='utf-8', newline='').read().split('\n')
hdr = lines[0].rstrip('\r').split('\t')
iP, iD = hdr.index('PLT'), hdr.index('DEF')
court, seen = set(), 0
for ln in lines[1:]:
    ln = ln.rstrip('\r')
    if not ln or hashlib.sha256(ln.encode('utf-8')).hexdigest()[:16] not in rowids:
        continue
    seen += 1
    f = ln.split('\t')
    if len(f) != len(hdr):
        f = next(csv.reader([ln], delimiter='\t'))
    for v in (f[iP], f[iD]):
        k = ns['court_key'](v)
        if k and not ns['is_org'](v) and len(k.split()) >= 2 and len(k) >= 8:
            court.add(k)
n_named_off = len(court & named)
court -= named
outside = {r['entity_id'] for r in recs if r['stream'] not in NS}   # entities with a record outside the names streams
sysnames = [str(e.get('name_as_listed') or '').lower() for e in ents
            if e['entity_id'] in outside and not e['entity_id'].startswith(('fjc_443_record:', 'sam_exclusion:', 'shared_name_', 'county_deed_party:'))]
sysnames += [e['entity_id'].split(':', 1)[1].lower() for e in ents if e['entity_id'].startswith('court_party_org_name:')]
blob = '\n'.join(sysnames)
_court = ('fjc_443_case_record', 'fjc_443_party_org_name', 'hud_court_name_match', 'fjc_443_individual_defendant_named')
other = [json.dumps(r['fields'], ensure_ascii=False) for r in recs if r['stream'] not in _court and r['stream'] not in NS]
for k in ('documents', 'gaps', 'law', 'quotes'):
    other += [json.dumps(x, ensure_ascii=False) for x in json.load(open(B + f'/data/{k}.json'))]
other += [json.dumps(e, ensure_ascii=False) for e in ents
          if e['entity_id'] in outside and not e['entity_id'].startswith(('fjc_443_record:', 'court_party_org_name:', 'shared_name_', 'county_deed_party:'))]
other += [json.dumps({k: v for k, v in (man.get(p) or {}).items() if k not in _court}, ensure_ascii=False) for p in ('record_streams', 'record_columns_kept')]
other = ' '.join(' '.join(other).lower().split())
wb0 = lambda n, t: n in t and re.search(r'(?<![a-z0-9])' + re.escape(n), t) is not None
dropped = {n for n in court if n.lower() in blob or wb0(n.lower(), other)}
court -= dropped

out = ['# Attorney General tenant category: names found only there (screen_v0_8, part 1)'] + sorted(ag_screen)
out += ['# refused first-listed court party names on the bundle\'s rows (screen_v0_8, part 2)'] + sorted(court)
open(OUT, 'w', encoding='utf-8').write('\n'.join(out) + '\n')
# for information (the key's numbers come from the recount, the grader counts again): strings of the list inside a name a names stream carries
vals = {}
for r in recs:
    if r['stream'] in NS:
        for k in NAME_FIELDS:
            for v in strs(r['fields'].get(k)):
                if norm(v):
                    vals.setdefault(r['stream'], set()).add(norm(v))


def inside(strings):
    o = {}
    for st, vs in sorted(vals.items()):
        w = {n for n in strings if any(wb(n, v) for v in vs)}
        a_ = {n for n in strings if any(n in v for v in vs)}
        if a_:
            o[st] = {'as_whole_words': len(w), 'only_inside_a_longer_word': len(a_ - w)}
    return o


SYS = ('county_deed_party_named:party_as_recorded,county_tax_account_attention_line:attention_line_as_published,'
       'seattle_registration_contact_name:property_contact_name_as_published,county_buyer_person_name_group:name_text,'
       'seattle_contact_name_group:name_text,fjc_443_individual_defendant_named:first_defendant_as_filed,sam_hud_excluded_individual:First+Last')
res = {'tenant_category_rows': t_rows, 'names_found_only_there': len(ag), 'on_the_screen_from_that_category': len(ag_screen),
       'court_rows_matched': seen, 'court_rows_expected': len(rowids), 'refused_court_names_on_the_screen': len(court),
       'refused_court_names_left_off_named_under_the_court_rule': n_named_off,
       'refused_court_names_left_off_part_of_an_organization_or_place_name_outside_the_names_streams': len(dropped),
       'screen_strings_inside_a_name_a_names_stream_carries': {'attorney_general_tenant_category': inside(ag_screen), 'court': inside({c.lower() for c in court})},
       'check9_system_name_streams': SYS}
if OLD:
    old = {x.strip().lower() for x in open(OLD, encoding='utf-8') if x.strip() and not x.startswith('#')}
    res['earlier_screen_equals_the_names_found_only_there'] = old == ag
print(json.dumps(res))
