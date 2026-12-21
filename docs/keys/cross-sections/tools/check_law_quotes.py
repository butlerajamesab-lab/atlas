"""Each law quote must appear word for word in its pinned eCFR file (tags removed, entities unescaped, whitespace collapsed).
Usage: python3 -I check_law_quotes.py <law-quotes.json> <law_dir>"""
import json, re, html, sys
law = json.load(open(sys.argv[1])); d = sys.argv[2]; bad = 0
for sp, cl in law.items():
    if sp.startswith('_'): continue  # notes, not quotes
    for x in cl:
        t = ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', open(f"{d}/{x['file']}", encoding='utf-8').read())).split())
        ok = ' '.join(x['quote'].split()) in t; bad += not ok
        print('OK ' if ok else 'MISSING', sp, x['cite'])
sys.exit(1 if bad else 0)
