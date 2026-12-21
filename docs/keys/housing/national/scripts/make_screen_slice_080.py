"""Screen list for one national housing slice built with the names layer (builder 0.8.0, national key v0.8): the names shared check 9
and the grader's BLOCKED item look for in every sealed file. Scratch only: the output holds names and is never placed, sealed or committed.

Usage: make_screen_slice_080.py <bundle_dir> <nos443_tsv> <recount_courts_v2.py> <washington tenant screen> <out>

What is on the list (national key v0.8, names_v0_8.screen):
 1. The Washington tenant screen, as given (names the Washington Attorney General lists only in its tenant category), so no Washington
    tenant name can reach another state's slice.
 2. First-listed court party names (plaintiff and defendant) on the bundle's own 443 rows that the organization rule refuses, of 2 or
    more tokens and 8 or more characters. Left off: the first-listed defendants the court rule names (stream
    fjc_443_individual_defendant_named), and a refused form that is part of an organization or place name carried by a record outside
    the names streams (the screen rule since Washington key v0.5).
 Not on the list: individuals HUD excluded. They are named by SAM Number (Alexander's 2026-12-21 rule).
Prints counts only."""
import csv, hashlib, json, re, sys
B, TSV, RC, BASE, OUT = sys.argv[1:6]
src = open(RC, encoding='utf-8').read()
ns = {'re': re, 'hashlib': hashlib}
exec(src[src.index('ORG_WORDS = '):src.index('fp = lambda')], ns)
recs = json.load(open(B + '/data/records.json'))
ents = json.load(open(B + '/data/entities.json'))
man = json.load(open(B + '/manifest.json'))
NS = ('hud_participant_individual', 'sam_hud_excluded_individual', 'sam_hud_exclusion_notes', 'fjc_443_individual_defendant_named')
base = sorted({x.strip().lower() for x in open(BASE, encoding='utf-8') if x.strip() and not x.startswith('#')})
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
n_all = len(court)
n_named_off = len(court & named)
court -= named
outside = {r['entity_id'] for r in recs if r['stream'] not in NS}
sysnames = [str(e.get('name_as_listed') or '').lower() for e in ents
            if e['entity_id'] in outside and not e['entity_id'].startswith(('fjc_443_record:', 'sam_exclusion:', 'shared_name_'))]
sysnames += [e['entity_id'].split(':', 1)[1].lower() for e in ents if e['entity_id'].startswith('court_party_org_name:')]
blob = '\n'.join(sysnames)
_court = ('fjc_443_case_record', 'fjc_443_party_org_name', 'hud_court_name_match', 'fjc_443_individual_defendant_named')
other = [json.dumps(r['fields'], ensure_ascii=False) for r in recs if r['stream'] not in _court and r['stream'] not in NS]
for k in ('documents', 'gaps', 'law', 'quotes'):
    other += [json.dumps(x, ensure_ascii=False) for x in json.load(open(B + f'/data/{k}.json'))]
other += [json.dumps(e, ensure_ascii=False) for e in ents
          if e['entity_id'] in outside and not e['entity_id'].startswith(('fjc_443_record:', 'court_party_org_name:', 'shared_name_'))]
other += [json.dumps({k: v for k, v in (man.get(p) or {}).items() if k not in _court}, ensure_ascii=False) for p in ('record_streams', 'record_columns_kept')]
other = ' '.join(' '.join(other).lower().split())
wb0 = lambda n, t: n in t and re.search(r'(?<![a-z0-9])' + re.escape(n), t) is not None
dropped = {n for n in court if n.lower() in blob or wb0(n.lower(), other)}
court -= dropped
out = ['# the Washington tenant screen, as given (part 1)'] + base
out += ["# refused first-listed court party names on the bundle's rows (part 2)"] + sorted(c.lower() for c in court)
open(OUT, 'w', encoding='utf-8').write('\n'.join(out) + '\n')
print(json.dumps({'washington_tenant_screen_lines': len(base), 'court_rows_matched': seen, 'court_rows_expected': len(rowids), 'refused_court_names_of_that_length': n_all,
                  'left_off_named_under_the_court_rule': n_named_off,
                  'left_off_part_of_an_organization_or_place_name_outside_the_names_streams': len(dropped), 'refused_court_names_on_the_screen': len(court),
                  'check9_system_name_streams': 'fjc_443_individual_defendant_named:first_defendant_as_filed,sam_hud_excluded_individual:First+Last'}))
