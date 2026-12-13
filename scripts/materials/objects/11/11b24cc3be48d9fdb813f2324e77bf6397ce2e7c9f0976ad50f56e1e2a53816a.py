raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import glob
files = sorted(glob.glob(_ptp_config.value('input_09efbb55c9')))
segs = []
for fn in files[:20]:
    d = open(fn, 'rb').read()
    i = 0
    while len(segs) < 100:
        i = d.find(b'\x07\x18', i + 1)
        if i < 0 or i + 20 >= len(d):
            break
        j = i + 3
        b = bytearray()
        while j < len(d) and d[j] not in (0, 255) and (len(b) < 80):
            b.append(d[j])
            j += 1
        if len(b) >= 4:
            segs.append(bytes(b))

def jp_rate(s):
    c = sum((1 for ch in s if '\u3040' <= ch <= 'ヿ' or '一' <= ch <= '鿿' or ch in '、。！？'))
    return c / max(1, len(s))
best = None
bestsc = 0
for k in range(256):
    total = 0
    chars = 0
    for seg in segs:
        x = bytes((b ^ k for b in seg))
        try:
            s = x.decode('cp932')
            total += jp_rate(s) * len(s)
            chars += len(s)
        except:
            pass
    sc = total / max(1, chars)
    if sc > bestsc:
        bestsc = sc
        best = k
print('best key', hex(best), 'score', bestsc)
scores = []
for k in range(256):
    total = 0
    chars = 0
    for seg in segs:
        x = bytes((b ^ k for b in seg))
        try:
            s = x.decode('cp932')
            total += jp_rate(s) * len(s)
            chars += len(s)
        except:
            pass
    sc = total / max(1, chars)
    scores.append((sc, k))
for sc, k in sorted(scores, reverse=True)[:10]:
    print(f'key {k:#04x} score {sc:.3f}')
print('--- best decode samples ---')
for seg in segs[:8]:
    x = bytes((b ^ best for b in seg))
    try:
        s = x.decode('cp932')
        print(repr(s))
    except Exception as e:
        print('err', e)
