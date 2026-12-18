#!/usr/bin/env python3
"""OCR for scanned CMS-2567 pages (pharmacy lane). Cached, resumable.
mode 'left'  : summary-statement column (left 286/612 of the page), 200 dpi gray, full text.
mode 'strip' : the ID/prefix/tag column only (x 18-78 pt), to find tag lines cheaply.
The OCR engine's per-line scores are discarded: nothing here carries a confidence figure.
Usage: python3 ocr_run.py <jobs.json> <mode> <pdf_root> <cache_dir>
"""
import json, os, subprocess, sys, tempfile
from rapidocr_onnxruntime import RapidOCR

jobs, mode, root, cache = json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3], sys.argv[4]
os.makedirs(cache, exist_ok=True)
eng = RapidOCR()
DPI = 200; S = DPI / 72.0
crop = {'left': (0, 0, int(286 * S), int(792 * S)), 'strip': (int(18 * S), 0, int(60 * S), int(792 * S))}[mode]


def lines_of(result):
    if not result:
        return []
    items = sorted(((min(p[1] for p in box), min(p[0] for p in box), txt) for box, txt, _score in result))
    out, cur, cy = [], [], None
    for y, x, t in items:
        if cy is None or abs(y - cy) <= 12:
            cur.append((x, t)); cy = y if cy is None else cy
        else:
            out.append(' '.join(t for _, t in sorted(cur))); cur, cy = [(x, t)], y
    if cur:
        out.append(' '.join(t for _, t in sorted(cur)))
    return out


done = 0
for f, p in jobs:
    key = os.path.join(cache, f.replace('/', '__') + f'__{p}__{mode}.txt')
    if os.path.exists(key):
        continue
    with tempfile.TemporaryDirectory() as td:
        x, y, w, h = crop
        subprocess.run(['pdftoppm', '-r', str(DPI), '-gray', '-f', str(p), '-l', str(p), '-x', str(x), '-y', str(y), '-W', str(w), '-H', str(h),
                        '-png', os.path.join(root, f), os.path.join(td, 'pg')], check=True)
        img = [os.path.join(td, n) for n in os.listdir(td) if n.endswith('.png')][0]
        res, _ = eng(img)
    open(key + '.part', 'w').write('\n'.join(lines_of(res)))
    os.replace(key + '.part', key)
    done += 1
print(json.dumps({'mode': mode, 'new': done, 'jobs': len(jobs)}))
