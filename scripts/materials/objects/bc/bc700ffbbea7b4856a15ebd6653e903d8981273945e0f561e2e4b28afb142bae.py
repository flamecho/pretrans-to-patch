"""在压缩 NCA 的 romfs 内扫描所有 bundle：只读前 256 KB，统计「（U+300C）与假名密度，找文本载体。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from neon_nca import Sec, BucketRomfs, parse_romfs
nca = sys.argv[1]
lo = int(sys.argv[2]) if len(sys.argv) > 2 else 50000
hi = int(sys.argv[3]) if len(sys.argv) > 3 else 3 << 20
CH = 256 << 10
sec = Sec(nca)
b = BucketRomfs(sec, 1)
b.sid = 1
files, fd = parse_romfs(b)
rows = []
n = 0
for name, o, s in files:
    if not name.endswith('.bundle') or not lo <= s <= hi:
        continue
    n += 1
    try:
        d = b.read(o, min(CH, s))
    except Exception:
        continue
    q = d.count(b'\xe3\x80\x8c')
    k = len(re.findall(b'[\\xe3][\\x81\\x82][\\x80-\\xbf]', d))
    if q or k > 50:
        rows.append((q, k, s, name))
rows.sort(reverse=True)
for q, k, s, name in rows[:20]:
    print('quote=%5d kana=%6d %10d %s' % (q, k, s, name))
print('scanned', n, 'candidates', len(rows))
