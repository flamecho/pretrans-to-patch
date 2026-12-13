raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import glob, collections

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
for fn in sorted(glob.glob(_ptp_config.value('input_e07d790f33'))):
    d = open(fn, 'rb').read()
    allruns.extend(extract_runs(d))
print('total runs:', len(allruns))
ok = 0
for idx, r in enumerate(allruns):
    b = bytearray()
    for i in range(0, len(r) - 1, 2):
        b.append(r[i] ^ 3)
        b.append(r[i + 1])
    try:
        s = bytes(b).decode('cp932')
        print(f'[{idx}] {s!r}')
        ok += 1
    except Exception as e:
        print(f'[{idx}] ERR {e}')
print('decoded', ok, '/', len(allruns))
freq = collections.Counter()
for r in allruns:
    for i in range(0, len(r) - 1, 2):
        freq[r[i:i + 2]] += 1
print('top 30 raw codes:', [(c.hex(), n) for c, n in freq.most_common(30)])
print('distinct codes:', len(freq))
