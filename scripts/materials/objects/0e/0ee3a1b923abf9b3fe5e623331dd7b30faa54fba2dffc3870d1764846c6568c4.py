raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, collections
sys.path.insert(0, _ptp_config.value('input_30553c512b'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_ef93556eff'))
words = ['龍神', '中つ国', '一ノ姫', '那岐', '千尋', '八葉', '二ノ姫', '葦原']
kbs = {w: w.encode('cp932') for w in words}
hits = collections.defaultdict(list)
for i in range(c.count):
    o, d, s = c.entries[i]
    if s == 0 or s > 900000:
        continue
    c.f.seek(o)
    blob = c.f.read(s)
    if len(blob) >= 2 and blob[0] == 120:
        try:
            data = zlib.decompress(blob)
        except Exception:
            data = blob
    else:
        data = blob
    for w, kb in kbs.items():
        if kb in data:
            hits[w].append(i)
for w in words:
    print(w, len(hits[w]), hits[w][:25])
allh = collections.Counter()
for w in words:
    for i in hits[w]:
        allh[i] += 1
print('multi-keyword entries:', allh.most_common(12))
