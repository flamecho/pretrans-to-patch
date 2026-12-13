raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_232ad42367'))
from haruka_extract import decode_text
d = open(_ptp_config.value('input_a281637b64'), 'rb').read()
for xx, expect in [(23, '九郎さん'), (24, 'ヒノエくん'), (25, '弁慶さん'), (37, '経正さん')]:
    pat = bytes([91, xx, 0])
    i = 425984
    shown = 0
    while shown < 3:
        i = d.find(pat, i)
        if i < 0:
            break
        if d[i - 1] & 128:
            i += 1
            continue
        lo = max(0, i - 60)
        hi = min(len(d), i + 60)
        print(f'5b{xx:02x} (expect {expect}) @{i:#x}: …{decode_text(d[lo:hi])}…')
        shown += 1
        i += 1
    print()
