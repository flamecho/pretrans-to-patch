raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
d = open(_ptp_config.value('input_bd50f230be'), 'rb').read()
print('size', len(d))
for w in ['聞こえない', '濡れ', '戦わなきゃ', 'やめて、誰か']:
    k = w.encode('cp932')
    i = d.find(k)
    print('===', w, '@', hex(i) if i >= 0 else 'NOT FOUND')
    if i >= 0:
        lo = max(0, i - 90)
        hi = min(len(d), i + 110)
        print('hex:', d[lo:hi].hex())
        print('dec:', d[lo:hi].decode('cp932', errors='replace').replace('\n', '⏎'))
