# -*- coding: utf-8 -*-
"""엑스박스 xiso(XDVDFS) 읽기 — python tools/xfs.py list | dump <이름 일부…>  (원본은 읽기만)"""
import os, struct, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ISO = os.environ.get('BLINX_ISO') or r'D:\hospi\My Documents\한글패치\xbox\xbox\Blinx - The Time Sweeper (USA) (En,Ja) (Rev 1).xiso.iso'
def walk(f):
    f.seek(0x10000); h = f.read(0x800); assert h[:20] == b'MICROSOFT*XBOX*MEDIA' and h[-20:] == h[:20], 'xiso 아님'
    out = []
    def rec(l, s, pre):
        f.seek(l * 2048); d = f.read(s); st = [0]; seen = set()
        while st:
            p = st.pop()
            if p in seen or p + 14 > len(d): continue
            seen.add(p); L, R, sec, sz, a, k = struct.unpack_from('<HHIIBB', d, p)
            if L == 0xffff: continue
            nm = pre + d[p + 14:p + 14 + k].decode('latin1')
            if a & 16:
                if sz: rec(sec, sz, nm + '/')
            else: out.append((nm, sec, sz))
            st += [x * 4 for x in (L, R) if x]
    rec(*struct.unpack_from('<II', h, 20), ''); return sorted(out)
if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); f = open(ISO, 'rb')
    for n, s, z in walk(f):
        if sys.argv[1] == 'list': print('%-50s %8d %12d' % (n, s, z))
        elif any(k.lower() in n.lower() for k in sys.argv[2:]):
            p = os.path.join(ROOT, 'work', 'disc', n); os.makedirs(os.path.dirname(p), exist_ok=True); f.seek(s * 2048)
            with open(p, 'wb') as o:
                while z: b = f.read(min(z, 1 << 24)); o.write(b); z -= len(b)
            print('→', p)
