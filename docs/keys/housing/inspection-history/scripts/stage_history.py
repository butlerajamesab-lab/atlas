#!/usr/bin/env python3
"""Stage one jurisdiction's pinned inputs for the version that adds HUD's inspection file of December 1, 2026: the inputs of the version before, unchanged, plus three files
(the Excel edition, the PDF edition and 77 FR 47708). Each file must have the sha256 the inspection history key names.
Usage: python3 -I stage_history.py <ST> <inputs folder of the version before> <its manifest-inputs.json> <out folder> <folder with the three files> <new version word, e.g. v5>"""
import hashlib, json, os, shutil, sys
ST, PRE, MAN, OUT, RAW, V = sys.argv[1:7]
KEY = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'US_HOUSING_INSPECTION_HISTORY_KEY_v0.2.json'), encoding='utf-8'))
SRC = KEY['sources']
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
ORD = {'v5': 'Fifth', 'v6': 'Sixth', 'v7': 'Seventh', 'v8': 'Eighth'}[V]
NEW = {'MF-Inspection-Report.xls': ('MF-Inspection-Report.xls', SRC['excel']['sha256'], SRC['excel']['url'], 'HUD multifamily physical inspection scores, up to three inspections per property, dated December 1, 2026, Excel edition'),
       'MF-Inspection-Report.pdf': ('MF-Inspection-Report.pdf', SRC['pdf']['sha256'], SRC['pdf']['url'], 'HUD multifamily physical inspection scores, up to three inspections per property, dated December 1, 2026, PDF edition'),
       'law/FR-2012-08-09_77FR47708.pdf': ('FR-2012-08-09_77FR47708.pdf', '07dcf8610cf54f3fc595a0b4d1ba18ea95ebadb7cbc8afbcad53cdd337603875', 'https://www.govinfo.gov/content/pkg/FR-2012-08-09/pdf/2012-19335.pdf',
                                          '77 FR 47708 (August 9, 2012), HUD Physical Condition Scoring Notice: what the letters and the asterisk beside a score mean')}
m = json.load(open(MAN, encoding='utf-8'))
if set(NEW) & set(m['files']) or os.path.exists(OUT):
    raise SystemExit('the files are in the list already, or the out folder exists')
shutil.copytree(PRE, OUT, symlinks=True)
law = os.path.join(OUT, 'law')
if os.path.islink(law):   # a folder that is itself a link would be written through, into the edition before: make it a folder of links
    src = os.path.realpath(law); os.unlink(law); os.mkdir(law)
    for f in os.listdir(src):
        os.symlink(os.path.join(src, f), os.path.join(law, f))
for name, (raw, want, url, what) in NEW.items():
    p = os.path.join(RAW, raw)
    if sha(p) != want:
        raise SystemExit(raw + ' is not the file the key names')
    os.symlink(os.path.abspath(p), os.path.join(OUT, name))
    m['files'][name] = {'bytes': os.path.getsize(p), 'retrieved': '2026-12-23', 'sha256': want, 'source': url, 'what': what}
if ST == 'WA':
    m['folder'] += ' and housing-lane/inspection-history-2026-12-23 (3 files)'
else:
    m['folder'] = f'housing-lane/national-2026-12-{V}/{ST.lower()}'
    m['note'] = m['note'].replace(m['note'].split(' national housing slice ')[1].split(' ')[0], V, 1)
m['note'] += f" {ORD} version: the 3 files added are HUD's inspection file dated December 1, 2026 (Excel and PDF editions) and the notice that explains its letters, read 2026-12-23; every other file is unchanged."
with open(os.path.join(OUT, 'manifest-inputs.json'), 'w', encoding='utf-8') as f:
    f.write(json.dumps(m, indent=1, ensure_ascii=False) + '\n')
print(json.dumps({'state': ST, 'files': len(m['files']), 'folder': m['folder']}))
