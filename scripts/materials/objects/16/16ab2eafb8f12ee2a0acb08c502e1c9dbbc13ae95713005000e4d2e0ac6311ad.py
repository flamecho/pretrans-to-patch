"""STCM2L 记录解析（Sullyland）。"""
import struct
A4 = lambda n: n + 3 & ~3
K_TEXT = 313
K_NAME = 387
K_NAME2 = 388
K_SURE = 385

def scan(path):
    """返回 [(off, L, text, cls, kind, seq, node, a1)]，文件顺序。
    cls: 'head' 字段头记录 / 'cont' 续行记录 / 'node' 消息节点记录
    """
    d = open(path, 'rb').read()
    n = len(d)
    out = []
    i = 0
    while i < n - 8:
        L = struct.unpack_from('<I', d, i)[0]
        if 4 <= L <= 65536 and L % 4 == 0 and (i + 32 <= n) and (i + 4 + L <= n):
            raw = d[i + 4:i + 4 + L]
            t = raw.rstrip(b'\x00')
            if t:
                try:
                    s = t.decode('utf-8')
                except Exception:
                    s = None
                if s and all((ord(c) >= 32 for c in s)) and (A4(len(t) + 1) == L):
                    h8 = struct.unpack_from('<8I', d, i - 32)
                    m4, m8, m12, m16 = struct.unpack_from('<4I', d, i - 16)
                    cls = None
                    kind = None
                    seq = None
                    node = None
                    if h8[0] == 1073741824 and h8[6] == L // 4 and (h8[7] == 1):
                        cls = 'head'
                        kind = h8[1]
                        seq = h8[3]
                    elif h8[0] == 0 and h8[1] == 1 and (h8[2] == 1) and (h8[3] == 4) and (h8[6] == L // 4) and (h8[7] == 1):
                        cls = 'node'
                        node = h8[4]
                    elif m16 == 1 and m12 == L // 4 and (m8 == 0):
                        cls = 'cont'
                    if cls:
                        out.append((i, L, s, cls, kind, seq, node))
        i += 4
    return out

def summary(path):
    return scan(path)
