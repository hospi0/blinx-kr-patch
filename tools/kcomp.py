# -*- coding: utf-8 -*-
r"""그림 위에 얹힌 글자 바꾸기 — 여섯 언어판에서 «글자가 없는 판»의 화소를 골라 바탕 복원 → 한글 (2026-12-16)
  python tools/kcomp.py bg   → work/bg/sheet.png 복원한 바탕만   · python tools/kcomp.py → work/kr/ 에 완성본"""
import os, sys
import numpy as np, cv2
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import kimg as K
LG = ('us', 'fr', 'ge', 'it', 'sp', 'jp'); W3 = np.ones((3, 3), np.uint8); G = lambda a, s: cv2.GaussianBlur(a, (0, 0), s)
def load(n, l): return np.asarray(Image.open(os.path.join(K.M, '%s_%s.dds' % (n, l))).convert('RGBA')).astype(np.float32)
def textness(a, mode):
    """글자일 만한 화소: item = 흰 몸통과 검은 테두리가 맞닿은 곳 / flat = 둘레보다 밝거나 어두운 잔획"""
    rgb, al = a[..., :3], a[..., 3]
    if mode == 'item':
        wh = ((rgb.min(2) > 205) & (al > 200)).astype(np.uint8); bk = ((rgb.max(2) < 60) & (al > 150)).astype(np.uint8)
        t = cv2.dilate(wh, np.ones((5, 5))) & cv2.dilate(bk, np.ones((5, 5))); return cv2.dilate(t, W3).astype(np.float32)
    g = rgb.mean(2); return np.clip((cv2.morphologyEx(g, cv2.MORPH_TOPHAT, np.ones((7, 7))) + cv2.morphologyEx(g, cv2.MORPH_BLACKHAT, np.ones((7, 7)))) / 40, 0, 1)
def background(n, boxes, mode):
    A = np.stack([load(n, l) for l in LG]); us = A[0].copy()
    if n == 'i_s_paid': return red_x(A), us
    T = np.stack([G(textness(a, mode), .8) for a in A]); pm = A.copy(); pm[..., :3] *= A[..., 3:] / 255
    D = np.abs(pm[:, None] - pm[None]).max(-1); sup = (np.exp(-D / 18) * (1 - T[None] * .9)).sum(1); sc = sup - T * 3; k = sc.argmax(0)
    bg = np.take_along_axis(A, k[None, ..., None], 0)[0]; t = np.take_along_axis(T, k[None], 0)[0]; bad = t > .55
    if mode == 'item':                                             # 글자는 투명도를 더하기만 함 → 가장 투명한 판 = 상품 밖, 그 색은 흰 후광
        am = A[..., 3].min(0); rg = np.zeros(am.shape, bool)
        for x0, y0, x1, y1 in boxes: rg[y0:y1, x0:x1] = True
        S = ((am >= 225) & ((T.min(0) < .35) | ~rg)).astype(np.uint8); c3 = bg[..., :3]; S[(c3.min(2) > 215) & (cv2.dilate((am < 225).astype(np.uint8), np.ones((7, 7))) > 0)] = 0      # 윤곽 바로 밖 흰 후광은 뺌
        S = cv2.morphologyEx(S, cv2.MORPH_OPEN, W3); S = cv2.morphologyEx(S, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8)); num, lb, st, _ = cv2.connectedComponentsWithStats(S)
        for i in range(1, num):
            if st[i, 4] < 60: S[lb == i] = 0
        dist = cv2.distanceTransform(1 - S, cv2.DIST_L2, 5); side = ~rg & (S == 0); side[92:] = False; f = [np.percentile(am[side & (dist > d - .5) & (dist <= d + .5)], 60) if (side & (dist > d - .5) & (dist <= d + .5)).sum() > 8 else 0 for d in range(0, 30)]
        f = np.minimum.accumulate(np.array(f[1:2] + f[1:], np.float32)); glow = np.interp(dist, np.arange(len(f)), f).astype(np.float32); o = rg & (S == 0); bg[o] = np.dstack([np.full(am.shape + (3,), 255, np.float32), np.minimum(glow, np.maximum(am, 0))])[o]
        q = (rg & (S > 0) & bad).astype(np.uint8); src = bg.copy(); src[S == 0] = 0
        if q.any():                                                # 상품 안쪽 글자 자리는 상품 화소만으로 메움
            w = ((S > 0) & ~bad).astype(np.float32) + 1e-4; B = lambda v: cv2.GaussianBlur(v, (0, 0), 2.2); f3 = np.dstack([B(src[..., i] * w) / B(w) for i in range(3)]); u = q > 0; bg[u, :3] = f3[u]; bg[u, 3] = 255
        tx = (textness(A[0], mode) > 0) & ((np.abs(pm[:1] - pm[1:]).max(-1) > 40).sum(0) >= 3) & rg; cc = np.nonzero(tx.sum(0) >= 4)[0]      # 영어 글자가 끝나는 열
        e = int(cc.max()) + 6 if len(cc) else 0; right = rg.copy(); right[:, :e] = False; bg[right] = us[right]
    else:                                                          # 판때기: 글자 아닌 화소만으로 부드럽게 메우고 잔결은 깨끗한 화소에서 뽑아 얹음
        z = np.clip(1 - t * 1.6, 0, 1) ** 2; w = z + 1e-3; sx, sy = 7, 1.2; B = lambda v: cv2.GaussianBlur(v, (0, 0), sx, sigmaY=sy); low = np.dstack([B(bg[..., i] * w) / B(w) for i in range(3)])
        res = bg[..., :3] - low; rng = np.random.default_rng(7)
        for x0, y0, x1, y1 in boxes:
            zz = z[y0:y1, x0:x1]; c = np.argwhere(zz >= np.quantile(zz, .8)); pick = c[rng.integers(0, len(c), (y1 - y0) * (x1 - x0))]; nz = res[y0 + pick[:, 0], x0 + pick[:, 1]].clip(-14, 14).mean(1).reshape(y1 - y0, x1 - x0); nz = G(nz.astype(np.float32), .6) * 1.2
            m = np.clip(t[y0:y1, x0:x1] * 2.2, 0, 1)[..., None]; bg[y0:y1, x0:x1, :3] = bg[y0:y1, x0:x1, :3] * (1 - m) + (low[y0:y1, x0:x1] + nz[..., None]) * m
    out = us.copy()
    for x0, y0, x1, y1 in boxes: out[y0:y1, x0:x1] = bg[y0:y1, x0:x1]
    return out, us
def red_x(A):
    """품절 X = 맨 윗줄 빨간 구간 둘의 폭으로 대각선 띠 두 개를 새로 그림(색·투명도는 원본 가운데값)"""
    u = A[0]; red = (u[..., 0] > 140) & (u[..., 1] < 90) & (u[..., 2] < 100) & (u[..., 3] > 60); ys, xs = np.nonzero(red); y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max(); r = red[y0 + 2]; e = x0 + int(np.argmin(r[x0 + 2:])) + 2; w = e - x0
    col = np.median(u[red], 0); S = 8; v = np.zeros((u.shape[0] * S, u.shape[1] * S), np.uint8)
    for q in (((x0, y0), (x0 + w, y0), (x1 + 1, y1 + 1), (x1 + 1 - w, y1 + 1)), ((x1 + 1 - w, y0), (x1 + 1, y0), (x0 + w, y1 + 1), (x0, y1 + 1))): cv2.fillPoly(v, [np.array(q, np.int32) * S], 255)
    v = cv2.resize(v, u.shape[1::-1], interpolation=cv2.INTER_AREA).astype(np.float32) / 255; o = np.zeros_like(u); o[..., :3] = col[:3]; o[..., 3] = v * col[3]; print('X', x0, y0, x1, y1, '띠 폭', w, '색', col); return o
def paint(bg, m, fx):
    h, w = m.shape; c, a = bg[..., :3], bg[..., 3] / 255; Wh = np.full((h, w, 3), 255, np.float32); Bk = np.zeros((h, w, 3), np.float32); EL = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    if fx == 'item':
        c, a = K.over(Wh, np.clip(G(cv2.dilate(m, np.ones((7, 7))), 1.5) * .4, 0, 1), c, a); c, a = K.over(Bk, np.clip(G(cv2.dilate(m, EL), .55) * 1.1, 0, 1), c, a); c, a = K.over(Wh, m, c, a)
    elif fx == 'paid': c, a = K.over(Bk, np.clip(G(cv2.dilate(m, EL), .55) * 1.1, 0, 1), c, a); c, a = K.over(Wh, m, c, a)
    elif fx == 'white': c, a = K.over(Wh * .93, m, c, a)
    else:                                                          # 새김 글자: 밝은 몸통 + 오른쪽 아래 어두운 모서리
        col = dict(blue=(176, 198, 232), tan=(214, 196, 140), load=(150, 140, 112), grey=(205, 205, 205))[fx]; dk = dict(blue=(22, 42, 100), tan=(90, 30, 5), load=(18, 22, 45), grey=(0, 0, 0))[fx]
        c, a = K.over(Wh * 0 + dk, np.clip(G(K.shift(cv2.dilate(m, np.ones((2, 2))), 1, 1.3), .9) * .9, 0, .9), c, a); c, a = K.over(Wh * 0 + col, m * .95, c, a)
    return np.dstack([np.clip(c, 0, 255), np.clip(a, 0, 1) * 255]).round().astype(np.uint8)
# 이름 → (바탕 종류, 효과, 다시 칠할 사각형, 크기, [(y 가운데, 정렬, x, 글)…])
C = {}
def it(n, s, y1=32):
    q = s.split('/'); C['i_s_' + n] = ('item', 'item', (4, 6, 128, 10 + 18 * len(q) + 4 if y1 == 32 else y1), 17, [(20.5 + 14.5 * i, 'l', 13, x) for i, x in enumerate(q)])
for n, s in dict(army='아미', black='블랙', blue='블루', bright='브라이트', desert='사막', green='그린', orange='오렌지', red='레드', winter='산타', yellow='옐로', zebra='제브라').items(): it(n + '-set', s + ' 세트')
for n, s in dict(Bomb='폭탄', EXBomb='폭탄(대)', EXbomb3pcs='폭탄(대)/3개 세트', bomb3pcs='폭탄/3개 세트', spkbllt='가시 철구', spkbllt3pics='가시 철구/3개 세트', retrybowl='리트라이 보울', retryheart='리트라이 하트', timebowl_p='타임 보울', sweeperpack='청소기 팩 L').items(): it(n, s)
for n, s in {'TS-4000J': 'TS-4000 재규어', 'TS-4000S': 'TS-4000 스컬', 'TS-4000': 'TS-4000 스타', 'TS-4000w': 'TS-4000 스파이럴', 'ts-x7': 'TS-X7 레전드'}.items(): it(n, s, 27)
for n, s in {'TS-2000D': '알라딘', 'TS-2000F': '핫샷', 'TS-2000O': '프리즈'}.items(): C['i_s_' + n] = ('item', 'item', (4, 27, 100, 43), 17, [(35, 'l', 13, s)])
for n, s in dict(bullet='탄환', powup='파워 업', swear='의상', sweeper='청소기').items(): C['i_s_category' + n] = ('flat', 'blue', (14, 4, 114, 28), 23, [(15.5, 'c', 64, s)])
C['i_s_moneyframe'] = ('flat', 'white', [(12, 12, 222, 33), (12, 40, 222, 62)], 24, [(24, 'c', 84, '합계'), (50, 'c', 74, '지갑')])
C['i_s_statusframe'] = ('flat', 'white', (50, 40, 248, 64), 26, [(52, 'l', 54, '타임 보울')])
C['i_s_order'] = ('flat', 'tan', (24, 33, 112, 55), 23, [(44, 'c', 67, '주문')])
C['i_s_paid'] = ('item', 'paid', (8, 10, 132, 94), 40, [(51, 'c', 69, '품절')])
C['h_nowloading'] = ('flat', 'load', (8, 3, 248, 30), 23, [(16.5, 'c', 124, '불러오고 있어요~')])
C['h_select_round'] = ('flat', 'tan', (19, 64, 232, 256), 26, [(80 + 32 * i, 'c', 125, s) for i, s in enumerate(('게임 데이터', '라운드 선택', '스테이지 선택', '상점', '옵션', '컬렉션'))])
def make(n):
    mode, fx, box, size, lines = C[n]; bg, us = background(n, box if isinstance(box, list) else [box], mode); h, w = us.shape[:2]
    m = K.mask(w, h, dict(font=K.kr_text.JUA, size=size, lines=lines, rects=[], pitch=0, maxw=(112 if fx == 'item' else w - 6))); img = paint(bg, m, fx)
    if n == 'h_select_round':                                      # 위쪽 «Round» 는 투명 바탕
        t = K.mask(w, h, dict(font=K.kr_text.JUA, size=27, lines=[(13.5, 'l', 5, '라운드')], rects=[], pitch=0)); z = np.zeros((h, w, 4), np.float32); top = paint(z, t, 'grey'); img[:32, :90] = top[:32, :90]; img[32:64] = us[32:64].astype(np.uint8); img[:32, 90:] = us[:32, 90:].astype(np.uint8)
    return bg, img, us.astype(np.uint8)
if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); T = []; names = [a for a in sys.argv[1:] if a != 'bg'] or list(C)
    for n in names:
        bg, img, us = make(n); p = os.path.join(K.O, n + '_us.dds'); open(p, 'wb').write(K.encode(n, img, us)); T.append((n, us, bg.astype(np.uint8), np.asarray(Image.open(p).convert('RGBA'))))
    from PIL import ImageDraw
    Z = 200; cols = 2; rowh = [max(int(t[1].shape[0] * Z / t[1].shape[1]) for t in T[i:i + cols]) + 14 for i in range(0, len(T), cols)]; sh = Image.new('RGB', (cols * 630, sum(rowh)), (25, 25, 25)); d = ImageDraw.Draw(sh); y = 0
    for i, rh in enumerate(rowh):
        for c, t in enumerate(T[i * cols:i * cols + cols]):
            d.text((c * 630, y), t[0], fill=(255, 255, 0))
            for j, a in enumerate(t[1:]): im = Image.fromarray(a); g = Image.new('RGBA', im.size, (90, 100, 120, 255)); g.alpha_composite(im); sh.paste(g.convert('RGB').resize((Z, int(im.height * Z / im.width)), Image.LANCZOS), (c * 630 + j * 205, y + 12))
        y += rh
    sh.save(os.path.join(K.R, 'work', 'bg', 'sheet.png')); print(len(T), '장', sh.size)
