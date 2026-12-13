raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, collections
sys.path.insert(0, _ptp_config.value('input_164668495d'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_61294f7c4a'))
hits = []
for i in range(c.count):
    try:
        raw = c.raw(i)
        if len(raw) < 16:
            continue
        data = zlib.decompress(raw) if raw[0] == 120 else raw
    except Exception:
        continue
    s = data.decode('utf-16-le', errors='ignore')
    best = 0
    bestpos = 0
    run = collections.Counter()
    n = len(s)
    for j, ch in enumerate(s):
        if '\ue000' <= ch <= '\ue2ff':
            run[ch] += 1
        if j >= 24:
            old = s[j - 24]
            if '\ue000' <= old <= '\ue2ff':
                run[old] -= 1
                if run[old] == 0:
                    del run[old]
        if len(run) > best:
            best = len(run)
            bestpos = max(0, j - 24)
    if best >= 8:
        hits.append((best, i, len(data), bestpos))
hits.sort(reverse=True)
print('entries with text-like PUA diversity:', len(hits))
for best, i, sz, pos in hits[:20]:
    print(f'entry {i}: {sz}B max-distinct-PUA {best} @ {pos:#x}')
