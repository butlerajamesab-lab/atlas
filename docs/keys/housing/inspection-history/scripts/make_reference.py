"""Every property's inspections as the second recount read them, for grade_history_layer.py: runs the reading part of recount_v2.py (its sha256 is in the key) and nothing of the builder.
usage: python3 -I make_reference.py <MF-Inspection-Report.xls> <pdftotext -raw text of the PDF> <out.json>"""
import hashlib, json, os, sys
here = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
src = open(os.path.join(here, 'recount_v2.py'), 'rb').read()
assert hashlib.sha256(src).hexdigest() == json.load(open(os.path.join(here, 'US_HOUSING_INSPECTION_HISTORY_KEY_v0.2.json')))['checks']['recount_v2']['script_sha256']
part = src.decode().split('\nwb = lambda f')[0]
out = sys.argv[3]; ns = {}
exec(compile(part, 'recount_v2.py', 'exec'), ns)
json.dump({'excel': ns['X'], 'excel_state': ns['XST'], 'pdf': ns['F'], 'pdf_state': ns['FST'], 'without_score_or_date': ns['blanks']}, open(out, 'w'))
print(len(ns['X']), len(ns['F']))
