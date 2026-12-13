raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
d = open(_ptp_config.value('input_beb49cfc38'), 'rb').read()
for w in ['聞こえない', '濡れ', '戦わなきゃ', 'やめて、誰か']:
    k = w.encode('cp932')
    i = 0
    n = 0
    while n < 3:
        i = d.find(k, i)
        if i < 0:
            break
        lo = max(0, i - 60)
        hi = min(len(d), i + 80)
        print(f'{w} @{i:#x}:', d[lo:hi].decode('cp932', errors='replace').replace('\n', '⏎'))
        n += 1
        i += 1
    if n == 0:
        print(w, 'NOT FOUND')
