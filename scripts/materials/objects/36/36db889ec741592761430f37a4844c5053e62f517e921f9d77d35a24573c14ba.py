raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
d = open(_ptp_config.value('input_f97cbdbebd'), 'rb').read()
for w in ['ずぶ濡れ', '聞こえないのかな', '止めて', '戦わなきゃ']:
    k = w.encode('cp932')
    i = d.find(k)
    print(w, '->', hex(i) if i >= 0 else 'NOT FOUND')
    if i >= 0:
        lo = max(0, i - 70)
        hi = min(len(d), i + 90)
        print('   hex:', d[lo:hi].hex())
        print('   dec:', d[lo:hi].decode('cp932', errors='replace'))
