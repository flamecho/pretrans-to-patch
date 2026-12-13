import struct, re
JP = re.compile('[\\u3040-\\u30ff\\u4e00-\\u9fff\\uff01-\\uff60]')

def U(d, o):
    return struct.unpack_from('<I', d, o)[0]

def walk(d, start=None):
    i = d.find(b'CODE_START_') if start is None else start
    o = i + 12 if start is None else start
    out = []
    while o + 16 <= len(d):
        ic, op, np_, ln = (U(d, o), U(d, o + 4), U(d, o + 8), U(d, o + 12))
        if ln < 16 or o + ln > len(d) or np_ > 16:
            break
        out.append((o, ic, op, np_, ln, [U(d, o + 16 + 12 * j) for j in range(np_)]))
        o += ln
    return out

def rec(d, p):
    if not 0 <= p < len(d) - 16:
        return None
    a, b, c, L = (U(d, p), U(d, p + 4), U(d, p + 8), U(d, p + 12))
    if a != 0 or c != 1 or L < 4 or (L > 4096) or (b != L // 4) or (p + 16 + L > len(d)):
        return None
    try:
        t = d[p + 16:p + 16 + L].decode('cp932')
    except:
        return None
    return t.rstrip('\x00')
