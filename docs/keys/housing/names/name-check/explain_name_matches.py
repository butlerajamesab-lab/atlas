#!/usr/bin/env python3
"""Explain every place a private-list name appears in one sealed housing bundle, by kind. Prints counts only: never a name, an offset or any text.

An occurrence is explained only if it lies wholly inside one of these printed values, each taken from the bundle's own records:
  excluded_person  the full name of a person in sam_hud_excluded_individual (First, Middle, Last, Suffix in the orders the bundle prints), or its own name field
  court_defendant  first_defendant_as_filed / court_name_key of fjc_443_individual_defendant_named
  address          a street address field of a HUD property, a HUD inspection or a tax-credit project
  place_name       the name of a property, a public housing development or a tax-credit project
Anything else is unexplained. Exit code 1 if any occurrence is unexplained.
Usage: python3 -I explain_name_matches.py <private list> <bundle folder or bundle.zip> [more bundles]"""
import collections, gzip, io, json, os, re, sys, zipfile
WHOLE = {'court_defendant': ['fjc_443_individual_defendant_named:first_defendant_as_filed', 'fjc_443_individual_defendant_named:court_name_key'],
         'address': ['hud_mf_property:address_line1_text', 'hud_mf_property:address_line2_text', 'hud_mf_inspection:ADDRESS', 'hud_ph_inspection:ADDRESS',
                     'lihtc_project:proj_add', 'lihtc_hud_address_match:address_text'],
         'place_name': ['hud_mf_property:property_name_text', 'hud_mf_contract:property_name_text', 'hud_mf_inspection:PROPERTY_NAME',
                        'hud_ph_inspection:DEVELOPMENT_NAME', 'lihtc_project:project']}
def members(path):
    if path.endswith('.zip'):
        z = zipfile.ZipFile(path); it = [(n, z.read(n)) for n in z.namelist() if not n.endswith('/')]
    else:
        it = [(os.path.join(r, f), open(os.path.join(r, f), 'rb').read()) for r, _, fs in os.walk(path) for f in fs]
    return [(n, (gzip.decompress(b) if n.endswith('.gz') else b).decode('utf-8', 'replace')) for n, b in it]
fold = lambda s: ' '.join(s.lower().split())
def main():
    names = [fold(l) for l in open(sys.argv[1], encoding='utf-8') if l.strip() and not l.startswith('#')]
    bad = 0
    for path in sys.argv[2:]:
        mem = members(path)
        d = json.loads(next(t for n, t in mem if n.endswith('data/records.json')))
        values = collections.defaultdict(set)
        for r in (d if isinstance(d, list) else d['records']):
            f = r['fields']
            for kind, sfs in WHOLE.items():
                for sf in sfs:
                    s, k = sf.split(':')
                    if r['stream'] == s and f.get(k): values[kind].add(fold(str(f[k])))
            if r['stream'] == 'sam_hud_excluded_individual':
                g = lambda k: fold(str(f.get(k) or ''))
                fi, mi, la, su = g('First'), g('Middle'), g('Last'), g('Suffix')
                for form in (f'{fi} {mi} {la} {su}', f'{fi} {mi} {la}', f'{fi} {la}', f'{la}, {fi} {mi}', f'{la}, {fi}', g('Name')):
                    if form.strip(' ,'): values['excluded_person'].add(fold(form))
                for k in ('First', 'Middle', 'Last'):
                    if g(k): values['excluded_person'].add(f'"{k.lower()}": "{g(k)}"'); values['excluded_person'].add(f'"{k.lower()}":"{g(k)}"')
        hit = {k: [v for v in vs if any(n in v for n in names)] for k, vs in values.items()}
        out = collections.Counter(); left = collections.Counter()
        for fn, t in mem:
            t = fold(t)
            for n in names:
                for m in re.finditer(re.escape(n), t):
                    kind = next((k for k in ('excluded_person', 'court_defendant', 'address', 'place_name')
                                 for v in hit.get(k, ()) for o in (x.start() for x in re.finditer(re.escape(n), v)) if m.start() >= o and t.startswith(v, m.start() - o)), None)
                    if kind: out[kind] += 1
                    else: left[re.sub(r'^.*?(data|report)/', r'\1/', fn)] += 1
        bad += sum(left.values())
        print(json.dumps(dict(bundle=os.path.basename(os.path.dirname(path)) if path.endswith('.zip') else path, explained=dict(out), unexplained=sum(left.values()), unexplained_by_file=dict(left))))
    sys.exit(1 if bad else 0)
main()
