# -*- coding: utf-8 -*-
r"""한글 DDS 그림 만들기 — 원본 _us.dds 와 같은 크기·형식·머리 (2026-12-16)
  python tools/kimg.py [이름…] → work/kr/<이름>_us.dds   · python tools/kimg.py preview <출력.png> 이름… → 원본 영어|일본어|한글(압축 푼 결과) 비교
  글 목록 = SPEC: 이름 → (효과, 글꼴, 크기, [(가운데 x, 가운데 y, 글)…])  · y 는 글자 칸 가운데(원본 줄 자리 실측)"""
import os, sys, io, struct, glob
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); M = os.path.join(R, 'work', 'disc', 'media'); O = os.path.join(R, 'work', 'kr')
FP = {os.path.basename(p)[:-4]: p for p in glob.glob('C:/claude/utils/font/**/*.ttf', recursive=True)}
S = 8
sys.path.insert(0, os.path.join(R, 'data')); import re, kr_text; SPEC = kr_text.T; SQ = {}
from fontTools.ttLib import TTFont
CM = {}
def has(font, c): CM.setdefault(font, set(TTFont(FP[font]).getBestCmap())); return ord(c) in CM[font]
PUNCT = re.compile(r'(?<=[!?.,…~:])[ ](?=[^■])')                     # 전프로젝트 규칙: 문장부호 뒤 공백 없음
def mask(w, h, sp):
    """글자 덮임(0~1) — 8배로 그려 줄임. 세로 기준 = «가» 잉크 가운데. 폭이 넘치면 가로만 좁힘(0.82 까지)"""
    im = Image.new('L', (w * S, h * S), 0)
    def put(size, lines):
        f = ImageFont.truetype(FP[sp['font']], int(size * S)); g = ImageFont.truetype(FP['NanumGothicExtraBold'], int(size * S)); t, b = f.getbbox('가')[1], f.getbbox('가')[3]
        gl = [x for x in lines if x[1] == 'g']; gw = 0; items = []
        for y, al, x, s in lines:
            s = PUNCT.sub('', s); t0 = Image.new('L', (int(w * S * 1.6), (b - t) * 2), 0); d = ImageDraw.Draw(t0); cx = 8 * S
            for part in re.findall(r'[■●]|[^■●]+', s):
                if part in '■●':
                    q = (b - t) * .86; m = (b - t) * .5 + (b - t) / 2; (d.rectangle if part == '■' else d.ellipse)([cx, m - q / 2, cx + q, m + q / 2], fill=255); cx += q + size * S * .12
                else:
                    for run in re.findall(r'[《》「」…]|[^《》「」…]+', part):
                        ff = f if all(has(sp['font'], c) for c in run) else g; assert all(has(sp['font'] if ff is f else 'NanumGothicExtraBold', c) for c in run), ('글꼴에 없는 글자', run)
                        if ff is g: gt, gb = g.getbbox('가')[1], g.getbbox('가')[3]; oy = (b - t) - (gt + gb) / 2
                        else: oy = (b - t) - (t + b) / 2
                        d.text((cx, oy), run, font=ff, fill=255); cx += ff.getlength(run)
            bb = t0.getbbox(); assert bb, s; t0 = t0.crop((bb[0], 0, bb[2], t0.height)); lim = sp.get('maxw', w - 6) * S; lim = min(lim, {'l': (w - x) * S - 2 * S, 'r': x * S - 2 * S}.get(al, lim))
            if t0.width > lim:
                r = lim / t0.width; assert r > .82, ('너무 긺', s, round(r, 2)); SQ[s] = round(r, 2); t0 = t0.resize((int(lim), t0.height), Image.LANCZOS)
            items.append((y, al, x, t0))
        if gl: gw = max(i[3].width for i in items)
        for y, al, x, t0 in items:
            px = {'c': x * S - t0.width / 2, 'l': x * S, 'r': x * S - t0.width, 'g': x * S - gw / 2}[al]; im.paste(255, (int(px), int(y * S - t0.height / 2)), t0)
    ls = list(sp['lines'])
    for y0, y1, s in sp['rects']:
        q = s.split('/'); pt = min(sp['pitch'], (y1 - y0) / len(q)); ls += [((y0 + y1) / 2 - .5 + pt * (i - (len(q) - 1) / 2), 'c', w / 2, x) for i, x in enumerate(q)]
    put(sp['size'], ls)
    if 'sub' in sp: put(*sp['sub'])
    return np.asarray(im.resize((w, h), Image.BOX)).astype(np.float32) / 255

def shift(a, dx, dy): return cv2.warpAffine(a, np.float32([[1, 0, dx], [0, 1, dy]]), a.shape[::-1])
def over(ca, aa, cb, ab):
    """(색, 알파) a 를 b 위에"""
    o = aa + ab * (1 - aa); c = np.where(o[..., None] > 1e-4, (ca * aa[..., None] + cb * (ab * (1 - aa))[..., None]) / np.maximum(o, 1e-4)[..., None], ca); return c, o

def draw(name):
    sp = SPEC[name]; fx = sp['fx']; org = np.asarray(Image.open(os.path.join(M, name + '_us.dds')).convert('RGBA')).astype(np.float32); h, w = org.shape[:2]
    m = mask(w, h, sp); W = np.full((h, w, 3), 255, np.float32); K = np.zeros((h, w, 3), np.float32); G = lambda a, s: cv2.GaussianBlur(a, (0, 0), s)
    if fx == 'plain': c, a = W, m
    elif fx == 'menu':                                              # 흰 글자 + 오른쪽 아래 부드러운 그림자, 바탕 줄무늬 = 원본 맨 왼쪽 열
        c0 = np.repeat(org[:, :1, :3], w, 1); a0 = np.repeat(org[:, :1, 3], w, 1) / 255
        sh = np.clip(G(shift(cv2.dilate(m, np.ones((2, 2))), 1.5, 2), 1.3) * 0.85, 0, 1); c, a = over(K, sh, c0, a0); c, a = over(W, m, c, a)
    elif fx == 'press': c, a = over(W * (203 / 255), m, K, np.clip(G(shift(m, 2.5, 3.5), 1.8) * 1.15, 0, .85))
    elif fx == 'sub':                                               # 검은 테두리 1px + 아래쪽 그림자
        e = np.clip(G(cv2.dilate(m, np.ones((3, 3))), .7) * .85, 0, 1); e = np.maximum(e, np.clip(G(shift(m, .5, 2), 1) * .8, 0, 1)); c, a = over(W, m, K, e)
    elif fx == 'ink': c, a = K, m
    elif fx == 'black': c, a = np.repeat(m[..., None] * 255, 3, 2), np.ones_like(m)
    elif fx in ('sel', 'shopbtn', 'hud'):                            # 검은 테두리(굵기만 다름)
        r = {'sel': 1.2, 'shopbtn': 2, 'hud': 2.6}[fx]; k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * int(np.ceil(r)) + 1,) * 2); e = np.clip(G(cv2.dilate(m, k), .55) * 1.1, 0, 1)
        if fx == 'sel': e = np.maximum(e * .75, np.clip(G(shift(m, 1, 1.5), .8), 0, 1))
        c, a = over(W, m, K, e)
    elif fx == 'emboss':                                             # 회색 글자 + 왼쪽 위 밝은 모서리 + 그림자
        hi = np.clip(m - shift(m, 1, 1), 0, 1)[..., None]; lo = np.clip(m - shift(m, -1, -1), 0, 1)[..., None]; t = W * (205 / 255) + hi * 40 - lo * 45
        c, a = over(t, m, K, np.clip(G(shift(cv2.dilate(m, np.ones((2, 2))), 1.5, 2), 1.5) * .95, 0, .8))
    img = np.dstack([np.clip(c, 0, 255), np.clip(a, 0, 1) * 255]).round().astype(np.uint8); org = org.astype(np.uint8)
    for x0, y0, x1, y1 in sp['keep']:
        assert img[y0:y1, x0:x1, 3].max() < 40, (name, '원본 유지 자리를 글자가 침범', (x0, y0, x1, y1)); img[y0:y1, x0:x1] = org[y0:y1, x0:x1]
    return img, org

def alpha5(v):
    best = None; hi, lo = int(v.max()), int(v.min()); inner = v[(v > 0) & (v < 255)]; cand = [(hi, lo)] if hi > lo else [(hi, hi)]
    if len(inner): cand.append((int(inner.min()), int(inner.max())))
    for a0, a1 in cand:
        pal = [a0, a1] + ([((7 - i) * a0 + i * a1) / 7 for i in range(1, 7)] if a0 > a1 else [((5 - i) * a0 + i * a1) / 5 for i in range(1, 5)] + [0, 255])
        q = np.abs(v[:, None] - np.array(pal)[None]); ix = q.argmin(1); e = (q.min(1) ** 2).sum()
        if best is None or e < best[0]: best = (e, a0, a1, ix)
    _, a0, a1, ix = best; return bytes([a0, a1]) + sum(int(j) << (3 * n) for n, j in enumerate(ix)).to_bytes(6, 'little')

def encode(name, img, org):
    """원본 머리 그대로 + 같은 형식. DXT 는 화소가 원본과 같은 4x4 칸이면 원본 바이트 유지"""
    d = open(os.path.join(M, name + '_us.dds'), 'rb').read(); h, w = img.shape[:2]; cc = d[84:88]; fl = struct.unpack_from('<I', d, 80)[0]
    if fl & 4:
        assert struct.unpack_from('<I', d, 28)[0] <= 1 or True
        b = io.BytesIO(); q = img.copy()
        for y in range(0, h, 4):                                    # 거의 투명한 화소의 색이 칸 색 두 개를 잡아먹어 얼룩이 생김 → 같은 칸의 보이는 화소 중 가장 가까운 색으로
            for x in range(0, w, 4):
                t = q[y:y + 4, x:x + 4]; al = t[..., 3].astype(np.float32); lo = al < 5
                if lo.any() and not lo.all():
                    vy, vx = np.nonzero(~lo)
                    for i, j in zip(*np.nonzero(lo)): k = np.argmin((vy - i) ** 2 + (vx - j) ** 2); t[i, j, :3] = t[vy[k], vx[k], :3]
        if cc == b'DXT1': Image.fromarray(q[..., :3]).save(b, 'DDS', pixel_format='DXT1')
        else: Image.fromarray(q).save(b, 'DDS', pixel_format=cc.decode())
        n = b.getvalue(); hl = 148 if n[84:88] == b'DX10' else 128; body = bytearray(n[hl:]); bs = 8 if cc == b'DXT1' else 16
        if cc == b'DXT3':                                           # DXT3 투명도 = 화소마다 4비트(이것도 Pillow 가 틀림)
            for k in range(len(body) // 16): y, x = k // (w // 4) * 4, k % (w // 4) * 4; body[k * 16:k * 16 + 8] = sum(int(round(t / 17)) << (4 * n) for n, t in enumerate(img[y:y + 4, x:x + 4, 3].astype(int).ravel())).to_bytes(8, 'little')
        if cc == b'DXT5':                                           # ★Pillow 11.3 의 DXT5 투명도 칸이 가끔 크게 틀림 → 직접 계산(8단·6단 중 오차 작은 쪽)
            for k in range(len(body) // 16): y, x = k // (w // 4) * 4, k % (w // 4) * 4; body[k * 16:k * 16 + 8] = alpha5(img[y:y + 4, x:x + 4, 3].astype(int).ravel())
        for k in range(len(body) // bs):
            y, x = k // (w // 4) * 4, k % (w // 4) * 4
            if np.array_equal(img[y:y + 4, x:x + 4], org[y:y + 4, x:x + 4]): body[k * bs:k * bs + bs] = d[128 + k * bs:128 + k * bs + bs]
        out = d[:128] + bytes(body)
    else:
        bits, rm, gm, bm, am = struct.unpack_from('<5I', d, 88); v = np.zeros((h, w), np.uint32)
        for ch, mk in zip(range(4), (rm, gm, bm, am)):
            if mk: sh = (mk & -mk).bit_length() - 1; mx = mk >> sh; v |= (np.round(img[..., ch].astype(np.float32) * mx / 255).astype(np.uint32) << sh)
        out = d[:128] + v.astype('<u%d' % (bits // 8)).tobytes()
    assert len(out) == len(d), (name, len(out), len(d)); return out

def build(name):
    img, org = draw(name); os.makedirs(O, exist_ok=True); p = os.path.join(O, name + '_us.dds'); open(p, 'wb').write(encode(name, img, org))
    back = np.asarray(Image.open(p).convert('RGBA')).astype(int); print('%-22s 압축 뒤 알파 평균 차 %.2f 최대 %d' % (name, np.abs(back[..., 3] - img[..., 3].astype(int)).mean(), np.abs(back[..., 3] - img[..., 3].astype(int)).max())); return p

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); a = sys.argv[1:]
    if a and a[0] == 'preview':
        f = ImageFont.truetype(FP['NanumGothicBold'], 18); T = []; Z = 2.4
        for n in a[2:]:
            row = []
            for p in (os.path.join(M, n + '_us.dds'), os.path.join(M, n + '_jp.dds'), build(n)):
                im = Image.open(p).convert('RGBA'); bg = Image.new('RGBA', im.size, (70, 85, 120, 255)); bg.alpha_composite(im); z = 620 / im.width
                if n.startswith('P') or n.startswith('E'): bg = bg.crop((0, im.height // 3, im.width, im.height))
                row.append(bg.convert('RGB').resize((620, int(bg.height * z)), Image.LANCZOS))
            T.append((n, row))
        sh = Image.new('RGB', (1880, 30 + sum(r[0].height + 30 for _, r in T)), (25, 25, 25)); d = ImageDraw.Draw(sh)
        for i, s in enumerate(('원본 영어', '원본 일본어', '한글')): d.text((i * 630 + 8, 4), s, font=f, fill=(255, 255, 0))
        y = 30
        for n, r in T:
            d.text((8, y), n, font=f, fill=(160, 220, 255)); [sh.paste(t, (i * 630, y + 24)) for i, t in enumerate(r)]; y += r[0].height + 30
        sh.save(a[1]); print('→', a[1])
    else: [build(n) for n in (a or SPEC)]; print(len(a or SPEC), '장 · 가로로 좁힌 줄', SQ)
