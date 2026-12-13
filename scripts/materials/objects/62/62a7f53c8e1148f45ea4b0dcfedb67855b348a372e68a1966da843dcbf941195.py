"""バイト単位で半角カナ/PUA/FFFD の残存を全件列挙（正確なバイト位置つき）。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, re
sys.path.insert(0, 'tools')
from xp3 import XP3
from chou_decrypt import CharModel, decode_file, fix_byte0
from chou_fix import apply_fix
M = XP3(_ptp_config.value('input_a37f702247'))
T = XP3(_ptp_config.value('input_81f4826617'))

def raw(x, fn):
    off, a, b = x.files[fn][0]
    return zlib.decompress(x.data[off:off + b])

def spans(p):
    i = 0
    n = len(p)
    o = []
    while i < n:
        for L in (1, 2, 3):
            if i + L <= n:
                try:
                    ch = p[i:i + L].decode('cp932')
                    o.append((i, i + L, ch))
                    i += L
                    break
                except Exception:
                    pass
        else:
            o.append((i, i + 1, '�'))
            i += 1
    return o
b00 = raw(M, 'scenario/00.ks')
corpus = bytes((c ^ 84 for c in b00[:382])) + bytes((c ^ 108 for c in b00[382:]))
b01 = raw(M, 'scenario/01_0.ks')
corpus += bytes((c ^ 121 for c in b01[:643])) + bytes((c ^ 172 for c in b01[5000:95000]))
corpus += bytes((c ^ 216 for c in raw(M, 'scenario/start.ks')))
cm = CharModel(corpus)
total = 0
for tag, x in (('main', M), ('toku', T)):
    for fn in sorted(x.files):
        if not fn.lower().endswith('.ks'):
            continue
        buf = raw(x, fn)
        out, segs = decode_file(buf, cm)
        out = fix_byte0(out)
        out = apply_fix(tag, fn, buf, out)
        for a, b, ch in spans(out):
            o = ord(ch[0])
            bad = 65377 <= o <= 65439 or 57344 <= o <= 63743 or o == 65533 or (o < 32 and ch not in '\r\n\t')
            if bad:
                ls = out.rfind(b'\r\n', 0, a) + 2
                le = out.find(b'\r\n', a)
                if le < 0:
                    le = len(out)
                line = out[ls:le].decode('cp932', 'replace')
                print('%s:%s [%d,%d) %s %r | %r' % (tag, fn, a, b, out[a:b].hex(), ch, line[:100]))
                total += 1
print('TOTAL residual anomalies:', total)
