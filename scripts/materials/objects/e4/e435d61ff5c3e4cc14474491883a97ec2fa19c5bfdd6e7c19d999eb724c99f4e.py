"""幕末恋華・花柳剣士伝 (PS2 / SLPS_258.18 / Vridge) 本文抽出（草稿·探查用）"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys, os, re, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, _ptp_config.value('input_5b414ca8a3'), 'DATA', 'SC.AFS')

def parse_afs(d):
    assert d[:4] == b'AFS\x00'
    n = struct.unpack_from('<I', d, 4)[0]
    return [struct.unpack_from('<II', d, 8 + 8 * i) for i in range(n)]

def load_codes():
    TRAIL = list(range(64, 127)) + list(range(128, 253))
    L = []
    for lead in list(range(129, 160)) + list(range(224, 252)):
        for tr in TRAIL:
            try:
                ch = bytes([lead, tr]).decode('cp932')
            except Exception:
                continue
            if len(ch) == 1:
                L.append(ch)
    return L
CODES = load_codes()

def decode(code):
    if code == 0:
        return ''
    if code <= 207:
        i = code
    elif code <= 489:
        i = code + 1
    else:
        i = code + 116
    if 0 <= i < len(CODES):
        return CODES[i]
    return None

def decode_entry(b):
    n = len(b) // 2
    v = struct.unpack_from('<%dH' % n, b, 0)
    starts = [i for i, c in enumerate(v) if c == 65520]
    out = []
    for ri, a in enumerate(starts):
        e = starts[ri + 1] if ri + 1 < len(starts) else n
        j = -1
        for i in range(a, e):
            if v[i] == 65535:
                j = i
                break
        if j < 0:
            continue
        name = ''.join((decode(c) or '' for c in v[a + 1:j]))
        buf = []
        i = j + 1
        while i < e:
            c = v[i]
            if c == 65534:
                nxt = v[i + 1] if i + 1 < e else 0
                if nxt in (65531, 65533):
                    break
                i += 1
                continue
            if c == 65357:
                i += 2
                continue
            if c == 65356:
                i += 1
                continue
            if c >= 61440 or c == 16:
                i += 1
                continue
            ch = decode(c)
            if ch:
                buf.append(ch)
            i += 1
        t = ''.join(buf)
        out.append((name, t))
    return out
if __name__ == '__main__':
    d = open(SRC, 'rb').read()
    ents = parse_afs(d)
    total = 0
    for i, (o, s) in enumerate(ents):
        rs = decode_entry(d[o:o + s])
        total += len(rs)
        if i < 5 or i % 20 == 0:
            print('== entry', i, 'recs', len(rs))
            for nm, t in rs[:4]:
                print('   [%s] %s' % (nm, t[:60]))
    print('total recs', total)
