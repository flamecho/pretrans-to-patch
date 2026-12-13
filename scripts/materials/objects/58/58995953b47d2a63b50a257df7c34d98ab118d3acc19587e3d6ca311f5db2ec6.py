raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys
exec(open(_ptp_config.value('input_ad373b264a')).read().replace("if __name__ == '__main__':\n    main()", ''))
c = CDAR(_ptp_config.value('input_603be4fbca'))
NEEDLE = '呼んでもいいですかね'.encode('cp932')
for i in range(c.count):
    try:
        dd = c.data(i)
    except Exception:
        continue
    if NEEDLE not in dd:
        continue
    print(f'=== entry {i} ===')
    j = dd.find(NEEDLE)
    lo = max(0, j - 256)
    hi = min(len(dd), j + 288)
    for o in range(lo, hi, 16):
        r = dd[o:o + 16]
        print(f'{o:#06x}: ' + ' '.join((f'{b:02x}' for b in r)) + '  ' + ''.join((chr(b) if 32 <= b < 127 else '.' for b in r)))
