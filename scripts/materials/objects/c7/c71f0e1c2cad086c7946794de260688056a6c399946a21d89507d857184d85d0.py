raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import glob, re

def extract_runs(d):
    runs = []
    i = 0
    while True:
        i = d.find(b'\x0c\xfe\x00', i)
        if i < 0:
            break
        j = i + 3
        buf = bytearray()
        while j + 1 < len(d):
            two = d[j:j + 2]
            if two == b'\n\x00':
                break
            buf += two
            j += 2
        if len(buf) >= 8:
            runs.append(bytes(buf))
        i = j
    return runs
allruns = []
for fn in sorted(glob.glob(_ptp_config.value('input_c249039523')))[:60]:
    d = open(fn, 'rb').read()
    rs = extract_runs(d)
    allruns.extend(rs)
print('runs collected:', len(allruns))

def jp_score(s):
    c = sum((1 for ch in s if '\u3040' <= ch <= 'ヿ'))
    k = sum((1 for ch in s if '一' <= ch <= '鿿'))
    return (c, k, len(s))
results = []
for k in range(256):
    tot_h = tot_k = tot_n = 0
    for r in allruns[:200]:
        x = bytes([r[i] << 0 for i in range(0)])
        b = bytearray()
        for i in range(0, len(r) - 1, 2):
            b.append(r[i])
            b.append(r[i + 1] ^ k)
        try:
            s = bytes(b).decode('cp932')
            h, kk, n = jp_score(s)
            tot_h += h
            tot_k += kk
            tot_n += n
        except:
            pass
    if tot_n:
        results.append((tot_h / tot_n, 'trailxor', k))
for k in range(256):
    tot_h = tot_n = 0
    for r in allruns[:200]:
        b = bytearray()
        for i in range(0, len(r) - 1, 2):
            b.append(r[i] ^ k)
            b.append(r[i + 1])
        try:
            s = bytes(b).decode('cp932')
            h, kk, n = jp_score(s)
            tot_h += h
            tot_n += n
        except:
            pass
    if tot_n:
        results.append((tot_h / tot_n, 'leadxor', k))
results.sort(reverse=True)
print('top transforms by hiragana density:')
for sc, kind, k in results[:15]:
    print(f'  {sc:.3f} {kind} {k:#04x}')
if results:
    sc, kind, k = results[0]
    print('--- sample decode', kind, hex(k))
    for r in allruns[:8]:
        b = bytearray()
        for i in range(0, len(r) - 1, 2):
            if kind == 'trailxor':
                b.append(r[i])
                b.append(r[i + 1] ^ k)
            else:
                b.append(r[i] ^ k)
                b.append(r[i + 1])
        try:
            print(' ', bytes(b).decode('cp932'))
        except Exception as e:
            print('  err')
