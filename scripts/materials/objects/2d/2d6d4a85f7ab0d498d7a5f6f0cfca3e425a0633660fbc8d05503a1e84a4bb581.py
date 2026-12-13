raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import glob

def is_lead(b):
    return 129 <= b <= 159 or 224 <= b <= 239

def text_runs(d, minlen=12):
    runs = []
    i = 0
    n = len(d)
    while i < n - 1:
        if is_lead(d[i]):
            j = i
            cnt = 0
            while j + 1 < n and is_lead(d[j]):
                j += 2
                cnt += 1
            if cnt * 2 >= minlen:
                runs.append((i, j))
            i = j
        else:
            i += 1
    return runs
files = sorted(glob.glob(_ptp_config.value('input_3d7194d776')))
stats = []
total = 0
for fn in files:
    d = open(fn, 'rb').read()
    rs = text_runs(d)
    vol = sum((e - s for s, e in rs))
    stats.append((vol, len(rs), fn))
    total += vol
stats.sort(reverse=True)
print('total text bytes approx:', total)
print('files with text:', sum((1 for v, _, _ in stats if v > 0)))
for v, c, fn in stats[:15]:
    print(f'  {v:6d}B {c:4d}runs {fn}')
print('median file:', stats[len(stats) // 2])
