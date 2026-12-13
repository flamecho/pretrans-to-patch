"""在压缩 NCA 的 romfs 内做「不落盘」内容扫描：对匹配后缀的文件统计假名密度，找文本载体。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, os, re, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from neon_nca import Sec, BucketRomfs, parse_romfs
nca = sys.argv[1]
suffix = sys.argv[2] if len(sys.argv) > 2 else '.bundle'
minsz = int(sys.argv[3]) if len(sys.argv) > 3 else 1 << 20
sec = Sec(nca)
b = BucketRomfs(sec, 1)
b.sid = 1
files, fd = parse_romfs(b)
KANA = re.compile(b'(?:[\\xe3][\\x81\\x82\\x83][\\x80-\\xbf]){3,}')
rows = []
for n, o, s in files:
    if not n.endswith(suffix) or s < minsz:
        continue
    step = 1 << 20
    hits = 0
    for k in range(0, min(s, 8 << 20), step):
        try:
            d = b.read(o + k, min(step, s - k))
        except Exception:
            break
        hits += len(KANA.findall(d))
        if hits > 400:
            break
    rows.append((hits, s, n))
rows.sort(reverse=True)
for h, s, n in rows[:25]:
    print('%6d kana  %10d  %s' % (h, s, n))
print('scanned', len(rows))
