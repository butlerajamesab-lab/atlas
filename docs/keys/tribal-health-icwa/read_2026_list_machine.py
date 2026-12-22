#!/usr/bin/env python3
"""Two machine readings of the Northwest Region pages of 91 FR 30665, written as files that are then pinned by sha256.

  cells:  python3 -I read_2026_list_machine.py cells <fr_2026-10420.pdf> <work dir> <out.json>
          every table cell of PDF pages 32-37, one cell at a time, cut along the ruled grid, at the pictures' own 300 dpi
  pages:  python3 -I read_2026_list_machine.py pages <fr_2026-10420.pdf> <work dir> <out.json>
          the same six pages redrawn whole at 200 dpi (pdftoppm), read without the grid: text boxes with positions

Engine: RapidOCR (rapidocr-onnxruntime, its bundled models). Both readings use the same engine, so they are not two independent
readers: they differ in how the page is cut and at what size. Neither is checked by a person. The readings are inputs, not answers:
the key's own reading was typed by Claude from the pictures, and these files are what it is compared with.
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from read_2026_list_grid import FIRST_PAGE, LAST_PAGE, grid, page_images


def engine_version():
    try:
        from importlib.metadata import version
        return 'rapidocr-onnxruntime ' + version('rapidocr-onnxruntime') + ', onnxruntime ' + version('onnxruntime')
    except Exception:
        return 'rapidocr-onnxruntime (version not read)'


def cells(pdf, work, out):
    import numpy as np
    from PIL import Image, ImageOps
    from rapidocr_onnxruntime import RapidOCR
    eng = RapidOCR()
    pages = []
    for page, png in page_images(pdf, work).items():
        g, im, rows = grid(png), Image.open(png).convert('L'), []
        for band in g['bands']:
            if not band['table_row']:
                continue
            row = {'top': band['top'], 'bottom': band['bottom'], 'cells': []}
            for box in band['cell_boxes']:
                crop = ImageOps.expand(im.crop(tuple(box)), border=24, fill=255)
                res, _ = eng(np.array(crop.convert('RGB')))
                lines = sorted((min(p[1] for p in b), min(p[0] for p in b), t, float(s)) for b, t, s in (res or []))
                row['cells'].append({'box': box, 'lines': [{'y': round(y), 'x': round(x), 'text': t, 'score': round(s, 3)} for y, x, t, s in lines]})
            rows.append(row)
        pages.append({'pdf_page': page, 'width': g['width'], 'height': g['height'], 'table_rows': rows})
    json.dump({'what': 'machine reading, one table cell at a time, of PDF pages 32-37 of fr_2026-10420.pdf at 300 dpi', 'engine': engine_version(),
               'checked_by_a_person': False, 'pages': pages}, open(out, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    print('cells written:', sum(len(p['table_rows']) for p in pages), 'table rows')


def whole_pages(pdf, work, out):
    from rapidocr_onnxruntime import RapidOCR
    eng = RapidOCR()
    os.makedirs(work, exist_ok=True)
    subprocess.run(['pdftoppm', '-r', '200', '-gray', '-png', '-f', str(FIRST_PAGE), '-l', str(LAST_PAGE), pdf, os.path.join(work, 'p')], check=True)
    names = sorted(n for n in os.listdir(work) if n.startswith('p-') and n.endswith('.png'))
    assert len(names) == LAST_PAGE - FIRST_PAGE + 1, names
    pages = []
    for i, n in enumerate(names):
        res, _ = eng(os.path.join(work, n))
        boxes = [{'x0': round(min(p[0] for p in b)), 'y0': round(min(p[1] for p in b)), 'x1': round(max(p[0] for p in b)), 'y1': round(max(p[1] for p in b)),
                  'text': t, 'score': round(float(s), 3)} for b, t, s in (res or [])]
        pages.append({'pdf_page': FIRST_PAGE + i, 'boxes': sorted(boxes, key=lambda b: (b['y0'], b['x0']))})
    json.dump({'what': 'machine reading of PDF pages 32-37 of fr_2026-10420.pdf, each page redrawn whole at 200 dpi, no grid used', 'engine': engine_version(),
               'checked_by_a_person': False, 'pages': pages}, open(out, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    print('pages written:', sum(len(p['boxes']) for p in pages), 'text boxes')


if __name__ == '__main__':
    {'cells': cells, 'pages': whole_pages}[sys.argv[1]](*sys.argv[2:5])
