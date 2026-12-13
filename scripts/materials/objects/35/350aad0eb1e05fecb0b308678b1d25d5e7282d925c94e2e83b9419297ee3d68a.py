"""STCM2L 扫描基础库（Sullyland Nursery Rhyme / Idea Factory Switch 版）。"""
import struct
A4 = lambda n: n + 3 & ~3
K_TEXT = 313
K_NAME = 387
K_NAME2 = 388
K_SPRITE = 291
K_SPRITE2 = 389
K_BG = 341
K_WINDOW = 294
K_SPRITE3 = 297
K_CHOICE = 304

def scan(path):
    """返回 [(offset, L, text, h8, node)]，文件顺序。"""
    d = open(path, 'rb').read()
    n = len(d)
    out = []
    i = 0
    while i < n - 8:
        L = struct.unpack_from('<I', d, i)[0]
        if 4 <= L <= 65536 and L % 4 == 0 and (i + 4 + L <= n):
            raw = d[i + 4:i + 4 + L]
            t = raw.rstrip(b'\x00')
            if t:
                try:
                    s = t.decode('utf-8')
                except Exception:
                    s = None
                if s and all((ord(c) >= 32 for c in s)) and (A4(len(t) + 1) == L):
                    h8 = struct.unpack_from('<8I', d, i - 32) if i >= 32 else None
                    node = None
                    if i >= 24:
                        h = struct.unpack_from('<6I', d, i - 24)
                        if h[0] == 1 and h[1] == 4 and (h[3] == 0) and (h[5] == 1):
                            node = h[2]
                    out.append((i, L, s, h8, node))
        i += 4
    return out

def kind_of(h8):
    if h8 and h8[0] == 1073741824:
        return h8[1]
    return None
