raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, collections
sys.path.insert(0, _ptp_config.value('input_6c9e7ebff0'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_fdc7bc9d03'))
print('entries', c.count, flush=True)

def stats(data):
    if len(data) < 64:
        return None
    n = len(data) // 2 * 2
    s = data[:n].decode('utf-16-le', errors='replace')
    pua = sum((1 for ch in s if 57344 <= ord(ch) <= 63743))
    hira = sum((1 for ch in s if 12353 <= ord(ch) <= 12447))
    kanji = sum((1 for ch in s if 19968 <= ord(ch) <= 40959))
    bad = s.count('�')
    return (pua, hira, kanji, bad, len(s))
res = []
for i in range(c.count):
    o, d, s = c.entries[i]
    if s == 0 or s > 3000000:
        continue
    c.f.seek(o)
    blob = c.f.read(s)
    if not (len(blob) >= 2 and blob[0] == 120):
        continue
    try:
        data = zlib.decompress(blob)
    except Exception:
        continue
    st = stats(data)
    if not st:
        continue
    pua, hira, kanji, bad, L = st
    if pua >= 200:
        res.append((pua, i, d, L, hira, kanji, bad))
res.sort(reverse=True)
print('entries with PUA>=200:', len(res), flush=True)
for r in res[:30]:
    print('PUA=%-7d entry=%-5d decomp=%-9d chars=%-7d hira=%-6d kanji=%-6d bad=%d' % r, flush=True)
