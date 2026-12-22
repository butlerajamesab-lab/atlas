#!/usr/bin/env python3
"""The ruled table grid of the Northwest Region pages of the designated-agent list in force (91 FR 30665).

GPO's PDF holds each page of the list as one embedded picture (300 dpi, one bit per pixel). The table on those pictures has
ruled lines, so its rows and cells can be found by counting black pixels, with no reading of letters:
  - a horizontal rule is a run of pixel rows that are more than 90% black;
  - between two horizontal rules, a vertical rule is a run of pixel columns that are more than 97% black;
  - a band with exactly 7 vertical rules is a table row of 6 cells (tribe, agent, mailing address, phone, fax, e-mail).

Needs poppler's pdfimages, numpy and Pillow.  As a script:  python3 -I read_2026_list_grid.py <fr_2026-10420.pdf> <work dir>
prints the bands of PDF pages 32 to 37.
"""
import os
import subprocess
import sys

FIRST_PAGE, LAST_PAGE = 32, 37           # PDF pages; the Federal Register pages are 30696 to 30701
COLUMNS = ['tribe', 'agent', 'mailing_address', 'phone', 'fax', 'email']


def page_images(pdf, work):
    """Take the embedded pictures of PDF pages 32-37 out of the PDF, untouched. Returns {pdf_page: png path}."""
    os.makedirs(work, exist_ok=True)
    subprocess.run(['pdfimages', '-f', str(FIRST_PAGE), '-l', str(LAST_PAGE), '-png', pdf, os.path.join(work, 'g')], check=True)
    names = sorted(n for n in os.listdir(work) if n.startswith('g-') and n.endswith('.png'))
    assert len(names) == LAST_PAGE - FIRST_PAGE + 1, names        # one picture per page
    return {FIRST_PAGE + i: os.path.join(work, n) for i, n in enumerate(names)}


def _runs(idx):
    out, s, p = [], None, None
    for i in idx:
        if s is None:
            s = p = i
        elif i == p + 1:
            p = i
        else:
            out.append((s, p)); s = p = i
    if s is not None:
        out.append((s, p))
    return out


def grid(png):
    """Bands between horizontal rules, each with its vertical rules. Pixel positions in the picture's own grid."""
    import numpy as np
    from PIL import Image
    black = ~np.array(Image.open(png).convert('1'), dtype=bool)
    h, w = black.shape
    hrules = _runs([int(i) for i in np.where(black.sum(axis=1) > 0.9 * w)[0]])
    bands = []
    for (_, a1), (b0, _) in zip(hrules, hrules[1:]):
        top, bottom = a1 + 1, b0 - 1
        if bottom - top < 20:
            continue
        band = black[top:bottom + 1]
        vrules = _runs([int(i) for i in np.where(band.sum(axis=0) > 0.97 * band.shape[0])[0]])
        row = {'top': top, 'bottom': bottom, 'table_row': len(vrules) == 7}
        if row['table_row']:
            row['cell_boxes'] = [[l1 + 2, top + 1, r0 - 1, bottom] for (_, l1), (r0, _) in zip(vrules, vrules[1:])]
        bands.append(row)
    return {'width': w, 'height': h, 'bands': bands}


if __name__ == '__main__':
    for page, png in page_images(sys.argv[1], sys.argv[2]).items():
        g = grid(png)
        print('PDF page', page, g['width'], 'x', g['height'], '| bands', len(g['bands']), '| table rows', sum(b['table_row'] for b in g['bands']))
