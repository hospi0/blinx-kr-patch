# -*- coding: utf-8 -*-
"""원본 xiso 사본에 work/kr/*_us.dds 를 제자리로 넣기(크기 같음) + .mit 묶음 속 사본도.
  python tools/build_iso.py          → 예행(원본만 읽어 자리·원본 바이트 검사)
  python tools/build_iso.py --write  → work/build/<이름>.iso (★하스피 허락 받고)"""
import os, sys, glob, shutil, hashlib, struct
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(R, 'tools')); import xfs
def lang_patch(d):
    """본체 언어와 상관없이 늘 1번(us = 한글 그림): 0xAFBA7 «ja 기본값(ebp=1)» → jmp. + .text 구획 해시 → [(파일 위치, 원본, 새)]"""
    B = struct.unpack_from('<I', d, 0x104)[0]; h = struct.unpack_from('<I', d, 0x120)[0] - B; va, vs, ra, rs = struct.unpack_from('<4I', d, h + 4)
    o = ra + 0xAFBA7 - va; assert d[o - 4:o + 2] == bytes.fromhex('4883f8047727'), '언어 분기 원본 바이트 다름'
    t = bytearray(d[ra:ra + rs]); t[o - ra] = 0xEB
    return [(o, d[o:o + 1], b'\xEB'), (h + 36, d[h + 36:h + 56], hashlib.sha1(struct.pack('<I', rs) + t).digest())]
def plan():
    f = open(xfs.ISO, 'rb'); F = {n: (s, z) for n, s, z in xfs.walk(f)}; mits = [(n, s, z) for n, (s, z) in F.items() if n.endswith('.mit')]; D = {}
    for n, s, z in mits: f.seek(s * 2048); D[n] = f.read(z)
    out = []
    for p in sorted(glob.glob(os.path.join(R, 'work', 'kr', '*_us.dds'))):
        b = os.path.basename(p); new = open(p, 'rb').read(); s, z = F['media/' + b]; f.seek(s * 2048); old = f.read(z); assert len(new) == z and new != old, b
        out.append((b, s * 2048, old, new)); k = 0
        for n, d in D.items():
            i = d.find(old)
            while i >= 0: out.append((n + ':' + b, F[n][0] * 2048 + i, old, new)); k += 1; i = d.find(old, i + 1)
        named = sum(b.encode() in d[:8192] for d in D.values()); assert named == k, (b, '묶음 이름 표와 사본 수 다름', named, k)
    s, z = F['default.xbe']; f.seek(s * 2048); out += [('default.xbe', s * 2048 + o, a, b) for o, a, b in lang_patch(f.read(z))]
    iv = sorted((o, o + len(x)) for _, o, x, _ in out); assert all(a[1] <= c[0] for a, c in zip(iv, iv[1:])); return out
if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); P = plan(); print('넣을 자리', len(P)); [print('  %s @0x%X %d B' % (n, o, len(x))) for n, o, x, _ in P]
    if '--write' in sys.argv:
        dst = os.path.join(R, 'work', 'build', os.path.basename(xfs.ISO)); os.makedirs(os.path.dirname(dst), exist_ok=True); shutil.copyfile(xfs.ISO, dst)
        with open(dst, 'r+b') as f:
            for n, o, x, y in P: f.seek(o); assert f.read(len(x)) == x, n; f.seek(o); f.write(y)
        # 바꾼 자리 밖은 원본과 같은지 전체 대조
        a, b = open(xfs.ISO, 'rb'), open(dst, 'rb'); pos = 0; h = hashlib.md5(); C = 1 << 24
        while True:
            u = bytearray(a.read(C)); v = b.read(C)
            if not u: break
            for n, o, x, y in P:
                s, e = max(o, pos), min(o + len(y), pos + len(u))
                if s < e: u[s - pos:e - pos] = y[s - o:e - o]
            assert u == v, hex(pos); h.update(v); pos += len(v)
        print('→', dst, pos, 'md5', h.hexdigest(), '· 바꾼 자리 밖 차이 0')
