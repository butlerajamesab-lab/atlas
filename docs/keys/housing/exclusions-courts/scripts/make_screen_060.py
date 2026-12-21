"""Screen list for one bundle: the earlier blocked names, plus the names that the exclusions and court layer must never print.
Usage: make_screen_060.py <bundle_dir> <sam_zip> <nos443_tsv> <recount_courts_v2.py> <old_screen> <out>
Adds: full names of individuals HUD excluded in the bundle's state (First Last, Last First, Last, First), and first-listed court
party names on the bundle's own 443 rows that the organization rule refuses (only names of 2+ tokens and 8+ characters, so a single
common word can't flag ordinary text). Scratch only: this file holds names and is never placed or sealed."""
import csv, hashlib, io, json, sys, zipfile
B, SAMZ, TSV, RC, OLD, OUT = sys.argv[1:7]
src = open(RC, encoding='utf-8').read()
ns = {'re': __import__('re'), 'hashlib': hashlib}
exec(src[src.index('ORG_WORDS = '):src.index('fp = lambda')], ns)
recs = json.load(open(B + '/data/records.json'))
recs = recs['records'] if isinstance(recs, dict) else recs
st = {r['fields']['state'] for r in recs if r['stream'] == 'fjc_443_case_record'} | {r['fields'].get('State / Province') for r in recs if r['stream'] == 'sam_hud_exclusion'}
st.discard(None)
man = json.load(open(B + '/manifest.json'))
ST = man['scope'] if isinstance(man['scope'], str) else man['scope'].get('state') or man['scope'].get('jurisdiction')
rowids = {r['fields']['fjc_row_id'] for r in recs if r['stream'] == 'fjc_443_case_record'}
names, persons = set(), set()
with zipfile.ZipFile(SAMZ) as z:
    rows = list(csv.DictReader(io.StringIO(z.read(z.namelist()[0]).decode('utf-8'), newline='')))
for r in rows:
    if r['Excluding Agency'] == 'HUD' and r['State / Province'] == ST and r['Classification'] == 'Individual':
        fi, la = r['First'].strip(), r['Last'].strip()
        if fi and la:
            names |= {f'{fi} {la}', f'{la} {fi}', f'{la}, {fi}'}; persons |= {f'{fi} {la}', f'{la} {fi}', f'{la}, {fi}'}
        elif r['Name'].strip():
            names.add(r['Name'].strip()); persons.add(r['Name'].strip())
lines = open(TSV, encoding='utf-8', newline='').read().split('\n')
hdr = lines[0].rstrip('\r').split('\t')
iP, iD = hdr.index('PLT'), hdr.index('DEF')
seen = 0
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
            names.add(k)
# A refused court name that is part of an organization name on another government record in the bundle (a HUD owner or agent, a tax-credit
# project, an AG respondent, a lender, a Seattle registration) is an organization the rule refused, not a person: it is left off the screen,
# and counted. Court party names are checked separately by the grader: the court streams carry no party name the rule refuses.
# Corrected 2026-12-21 on the first national pilot (Oregon): a refused form inside a court organization name the rule accepted ('SEARS ROEBUCK & CO'
# inside 'SEARS ROEBUCK & COMPANY', 'WOODCREEK VENTURE' inside 'WOODCREEK VENTURE LTD') is that organization's name, so accepted court
# organization names now count as organization names here too.
ents = json.load(open(B + '/data/entities.json'))
ents = ents['entities'] if isinstance(ents, dict) else ents
sysnames = [str(e.get('name_as_listed') or '').lower() for e in ents
            if not e['entity_id'].startswith(('fjc_443_record:', 'sam_exclusion:', 'shared_name_'))]
# corrected 2026-12-21 on the CT, DC, DE, GA and HI slices: the accepted court organization keys count as organization names too ('woodlawn trustees
# inco' inside the key 'woodlawn trustees incorporate'), and a refused form the bundle carries from a source other than the court file (a SAM firm's
# city 'west haven', a tax-credit address '2922 sherman avenue', the words 'attorney general' in a gap) did not come from the court file, so it is
# left off the screen too. What stays on the screen are refused court names found nowhere in the bundle but the court file could put them there.
sysnames += [e['entity_id'].split(':', 1)[1].lower() for e in ents if e['entity_id'].startswith('court_party_org_name:')]
blob = '\n'.join(sysnames)
_court = ('fjc_443_case_record', 'fjc_443_party_org_name', 'hud_court_name_match')
_other = [json.dumps(r['fields'], ensure_ascii=False) for r in recs if r['stream'] not in _court]
for _k in ('documents', 'gaps', 'law', 'quotes'):
    _o = json.load(open(B + f'/data/{_k}.json'))
    _other += [json.dumps(x, ensure_ascii=False) for x in (_o if isinstance(_o, list) else [_o])]
_other += [json.dumps(e, ensure_ascii=False) for e in ents if not e['entity_id'].startswith(('fjc_443_record:', 'court_party_org_name:', 'shared_name_'))]
# corrected 2026-12-21 on the Florida slice: the manifest's own description of a non-court stream ('... for all Florida records') is the builder's wording
_man = json.load(open(B + '/manifest.json'))
_other += [json.dumps({k: v for k, v in (_man.get(p) or {}).items() if k not in _court}, ensure_ascii=False) for p in ('record_streams', 'record_columns_kept')]
_other = ' '.join(' '.join(_other).lower().split())
_re = ns['re']
# corrected 2026-12-21 on the NV and OH slices: the court file cuts party names at 30 characters, so a refused form can end inside a word of the
# organization's full name on another record ('southern nevada regiona' in 'Southern Nevada Regional Housing Authority', a public housing agency's
# own name on HUD's score file). The form counts as found there when it starts at a word boundary, wherever it ends.
_wb = lambda n, t: n in t and _re.search(r'(?<![a-z0-9])' + _re.escape(n), t) is not None
dropped = sorted(n for n in names if n not in persons and (n.lower() in blob or _wb(n.lower(), _other)))
names -= set(dropped)
# corrected 2026-12-21 on the Illinois and Massachusetts slices: SAM lists some excluded firms under their owner's name (a law office filed as LAST, FIRST, LAW OFFICE OF)
# and excludes the owner as an individual too. The firm is printed as SAM lists it; the owner's name forms that occur inside a carried
# firm name are left off this screen (counted). The grader's X26 takes the firm names out of the text and still looks for them everywhere else.
_firms = [str(r['fields'].get('Name') or '').lower() for r in recs if r['stream'] == 'sam_hud_exclusion' and r['fields'].get('Classification') != 'Individual']
# corrected 2026-12-21 on the New Jersey slice: the same for a court organization name the rule accepted (a family company carrying a founder's name)
_firms += [str(e.get('name_as_listed') or '').lower() for e in ents if e['entity_id'].startswith('court_party_org_name:')]
_firms += [e['entity_id'].split(':', 1)[1].lower() for e in ents if e['entity_id'].startswith('court_party_org_name:')]
in_firm = sorted(n for n in names & persons if any(n.lower() in f for f in _firms))
names -= set(in_firm)
old = [n.rstrip('\n') for n in open(OLD, encoding='utf-8')]
open(OUT, 'w', encoding='utf-8').write('\n'.join(old + ['# exclusions and court layer (0.6.0)'] + sorted(names)) + '\n')
print(json.dumps({'state': ST, 'rows_matched': seen, 'rows_expected': len(rowids), 'names_added': len(names), 'refused_court_names_left_off_as_organizations_on_other_records': len(dropped), 'excluded_owner_name_forms_inside_firm_names': len(in_firm)}))
