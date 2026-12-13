raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_3b288bebf7'))
from haruka_extract import decode_text
d = open(_ptp_config.value('input_f7ef116d97'), 'rb').read()
for word in ['チャイム', 'の割には']:
    k = word.encode('cp932')
    i = 0
    occ = []
    while True:
        i = d.find(k, i)
        if i < 0:
            break
        occ.append(i)
        i += 1
    print(word, 'occurrences:', [hex(x) for x in occ])
    for pos in occ[:2]:
        lo = max(0, pos - 120)
        hi = min(len(d), pos + 120)
        print(f'=== @{pos:#x}')
        print('hex:', d[lo:hi].hex())
        print('dec:', decode_text(d[lo:hi]))
        print()
