raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
d = open(_ptp_config.value('input_916b489bda'), 'rb').read()
print('size', len(d))
print('head 128B:', d[:128].hex())
print('tail 128B:', d[-128:].hex())
import re

def try_runs(d):
    runs = []
    i = 0
    n = len(d)
    while i < n - 1:
        b = d[i]
        if 129 <= b <= 159 or 224 <= b <= 239:
            if i + 1 < n:
                two = d[i:i + 2]
                try:
                    ch = two.decode('cp932')
                    j = i + 2
                    out = [ch]
                    while j < n - 1:
                        b2 = d[j]
                        if 129 <= b2 <= 159 or 224 <= b2 <= 239:
                            try:
                                c2 = d[j:j + 2].decode('cp932')
                                out.append(c2)
                                j += 2
                                continue
                            except:
                                break
                        elif 32 <= b2 <= 126 or 161 <= b2 <= 223:
                            out.append(bytes([b2]).decode('cp932', 'replace'))
                            j += 1
                            continue
                        else:
                            break
                    if len(out) >= 3:
                        runs.append((i, j, ''.join(out)))
                    i = j if j > i else i + 1
                except:
                    i += 1
            else:
                i += 1
        else:
            i += 1
    return runs
runs = try_runs(d)
print('cp932 runs found:', len(runs))
for off, end, s in runs[:30]:
    print(f'  @{off:#06x}-{end:#06x}: {s[:60]!r}')
