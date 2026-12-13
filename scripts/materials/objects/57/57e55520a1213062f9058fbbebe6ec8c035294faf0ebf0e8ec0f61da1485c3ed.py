raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, collections, struct
sys.path.insert(0, _ptp_config.value('input_3f49def9fc'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_3f0955064f'))
print('entries', c.count, flush=True)

def probe(blob, want=262144):
    if len(blob) >= 2 and blob[0] == 120:
        try:
            d = zlib.decompressobj()
            return d.decompress(blob, want)
        except Exception:
            return b''
    return blob[:want]
kinds = collections.Counter()
res = []
for i in range(c.count):
    o, d, s = c.entries[i]
    if s == 0:
        continue
    if s > 1500000:
        kinds['skip_big'] += 1
        continue
    c.f.seek(o)
    blob = c.f.read(s)
    data = probe(blob)
    if len(data) < 128:
        kinds['tiny'] += 1
        continue
    head = data[:4]
    if head[:3] == b'GXT':
        kinds['gxt'] += 1
        continue
    if head == b'CDAR':
        kinds['cdar_nested'] += 1
        continue
    n = len(data) // 2 * 2
    txt = data[:n].decode('utf-16-le', errors='replace')
    pua = sum((1 for ch in txt if 57344 <= ord(ch) <= 63743))
    hira = sum((1 for ch in txt if 12353 <= ord(ch) <= 12447))
    kanji = sum((1 for ch in txt if 19968 <= ord(ch) <= 40959))
    ascii_n = sum((1 for ch in txt if ord(ch) < 128))
    kinds['probed'] += 1
    if pua >= 100 or hira >= 100:
        res.append((pua, hira, i, d, len(txt), kanji, ascii_n, head.hex()))
res.sort(reverse=True)
print(kinds, flush=True)
print('candidates:', len(res), flush=True)
for r in res[:40]:
    print('pua=%-7d hira=%-6d entry=%-5d decomp=%-9d chars=%-7d kanji=%-6d ascii=%-6d head=%s' % r, flush=True)
