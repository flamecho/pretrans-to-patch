"""Scan a PS2 'LuaP' script file for [04][u32 len][cp932] string constants
and their neighbouring numeric constants (message ids).
Structural scan: const strings are self-delimiting records."""
import struct
import re
HIRA = re.compile('[\\u3040-\\u309f\\u30a0-\\u30ff\\u4e00-\\u9fff]')

def valid_cp932(b):
    try:
        t = b.decode('cp932')
    except UnicodeDecodeError:
        return None
    if '�' in t:
        return None
    return t

def scan(data):
    out = []
    p = 0
    n = len(data)
    while True:
        i = data.find(b'\x04', p)
        if i < 0 or i + 5 > n:
            break
        p = i + 1
        L = struct.unpack_from('<I', data, i + 1)[0]
        if not 2 <= L <= 2000 or i + 5 + L > n:
            continue
        raw = data[i + 5:i + 5 + L]
        if raw[-1] != 0:
            continue
        body = raw[:-1]
        if b'\x00' in body:
            continue
        t = valid_cp932(body)
        if not t or not HIRA.search(t):
            continue
        prev = None
        if i >= 8:
            pv = struct.unpack_from('<I', data, i - 4)[0]
            pt = data[i - 5]
            if pt == 3 and 0 < pv < 80000000:
                prev = struct.unpack_from('<f', data, i - 4)[0]
        out.append((i, t, prev))
        p = i + 5 + L
    return out
