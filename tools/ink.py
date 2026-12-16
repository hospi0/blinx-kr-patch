# -*- coding: utf-8 -*-
"""그림의 글자 줄 재기 — python tools/ink.py 이름… → 줄마다 (y0,y1): [x0-x1 덩어리(틈 12px 이상으로 나눔)]"""
import sys, os
import numpy as np
from PIL import Image
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def rows(n, th=110, gap=12):
    a = np.asarray(Image.open(os.path.join(R, 'work', 'disc', 'media', n + '.dds')).convert('RGBA')).astype(int)
    v = (a[..., 3] > th) & ((a[..., :3].max(2) > 150) if not n.startswith('i_s_') else True); out = []; s = None
    for y in range(len(v) + 1):
        on = y < len(v) and v[y].any()
        if on and s is None: s = y
        if not on and s is not None:
            x = np.nonzero(v[s:y].any(0))[0]; g = np.split(x, np.nonzero(np.diff(x) > gap)[0] + 1); out.append((s, y - 1, [(int(k[0]), int(k[-1])) for k in g])); s = None
    return a.shape[1], a.shape[0], out
if __name__ == '__main__':
    for n in sys.argv[1:]:
        w, h, o = rows(n); print(n, '%dx%d' % (w, h)); print('   ', ' | '.join('%d-%d %s' % (a, b, ' '.join('%d~%d' % k for k in c)) for a, b, c in o))
