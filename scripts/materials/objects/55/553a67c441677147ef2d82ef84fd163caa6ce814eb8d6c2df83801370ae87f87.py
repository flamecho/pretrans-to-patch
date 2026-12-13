"""全 .ks を復号して project-chou/ks に書き出し + 品質レポート"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, os, zlib
sys.path.insert(0, 'tools')
from xp3 import XP3
from chou_decrypt import CharModel, decode_file, fix_byte0
from chou_fix import apply_fix, apply_text_patch
MAIN = _ptp_config.value('input_dd156074ac')
TOKU = _ptp_config.value('input_1c3a4149b4')
OUT = _ptp_config.value('input_a493c2211b')

def raw(x, fn):
    b = b''
    for off, comp, orig in x.files[fn]:
        seg = x.data[off:off + comp]
        try:
            b += zlib.decompressobj().decompress(seg)
        except Exception:
            b += seg
    return b
xmain = XP3(MAIN)
xtoku = XP3(TOKU)
corpus = b''
b00 = raw(xmain, 'scenario/00.ks')
corpus += bytes((c ^ 84 for c in b00[:382])) + bytes((c ^ 108 for c in b00[382:]))
b01 = raw(xmain, 'scenario/01_0.ks')
corpus += bytes((c ^ 121 for c in b01[:643])) + bytes((c ^ 172 for c in b01[5000:95000]))
corpus += bytes((c ^ 216 for c in raw(xmain, 'scenario/start.ks')))
cm = CharModel(corpus)

def implausible(t):
    n = 0
    for ch in t:
        o = ord(ch)
        if o == 65533 or (o < 32 and ch not in '\r\n\t'):
            n += 1
    return n
os.makedirs(OUT, exist_ok=True)
rep = []
for tag, x in (('main', xmain), ('toku', xtoku)):
    for fn in sorted(x.files):
        if not fn.lower().endswith('.ks'):
            continue
        buf = raw(x, fn)
        out, segs = decode_file(buf, cm)
        out = fix_byte0(out)
        out = apply_fix(tag, fn, buf, out)
        t = out.decode('cp932', 'replace')
        t = apply_text_patch(tag, fn, t)
        base = '%s__%s' % (tag, fn.replace('/', '__'))
        with open(os.path.join(OUT, base), 'w', encoding='utf-8', newline='') as f:
            f.write(t)
        bad = implausible(t)
        rep.append((tag, fn, len(buf), [(s, e, k) for s, e, k in segs], bad, round(bad / max(1, len(t)) * 100, 2), t[:40].replace('\n', '|').replace('\r', '')))
print('%-6s %-34s %7s %-28s %6s %6s' % ('tag', 'file', 'len', 'segs', 'bad', '%'))
for tag, fn, ln, segs, bad, pct, head in rep:
    segstr = ' '.join(('%d:%02x' % (e - s, k) for s, e, k in segs))
    print('%-6s %-34s %7d %-28s %6d %6s  %s' % (tag, fn, ln, segstr, bad, pct, head))
