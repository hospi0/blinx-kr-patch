# -*- coding: utf-8 -*-
"""DDS 모아 보기 — python tools/sheet.py <출력.png> <칸폭> <열> <파일 glob…>  (work/disc/media 기준, 회색 바탕에 알파 합성)"""
import sys, glob, os
from PIL import Image, ImageDraw
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); out, W, C = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
fs = []
for g in sys.argv[4:]: fs += sorted(glob.glob(g if '/' in g else os.path.join(R, 'work', 'disc', 'media', g)))
ims = []
for p in fs:
    try: im = Image.open(p); im.load()
    except Exception as e: print('못 엶', os.path.basename(p), e); continue
    a = im.convert('RGBA'); s = min(W / a.width, W / a.height); t = a.resize((max(1, int(a.width * s)), max(1, int(a.height * s))), Image.LANCZOS)
    bg = Image.new('RGBA', t.size, (90, 100, 120, 255)); bg.alpha_composite(t); ims.append((os.path.basename(p)[:-4], im.size, bg.convert('RGB')))
H = [max(i[2].height for i in ims[k:k + C]) + 14 for k in range(0, len(ims), C)]
sh = Image.new('RGB', (C * (W + 4), sum(H)), (20, 20, 20)); d = ImageDraw.Draw(sh); y = 0
for r, h in enumerate(H):
    for c, (n, z, t) in enumerate(ims[r * C:r * C + C]): d.text((c * (W + 4), y), '%s %dx%d' % (n, *z), fill=(255, 255, 0)); sh.paste(t, (c * (W + 4), y + 12))
    y += h
sh.save(out); print(len(ims), '장 →', out, sh.size)
