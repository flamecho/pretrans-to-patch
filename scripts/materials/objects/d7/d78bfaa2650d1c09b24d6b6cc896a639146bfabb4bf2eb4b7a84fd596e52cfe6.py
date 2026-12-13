raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_8e39a6d5be'))
from haruka_extract import decode_text
d = open(_ptp_config.value('input_fb352e34e5'), 'rb').read()
for xx, expect in [(23, '九郎さん'), (24, 'ヒノエくん'), (25, '弁慶さん'), (26, '譲くん')]:
    pat = bytes([91, xx, 0])
    i = d.find(pat)
    while i >= 0 and i > 0 and d[i - 1] & 128:
        i = d.find(pat, i + 1)
    lo = max(0, i - 70)
    hi = min(len(d), i + 70)
    print(f'5b {xx:02x} 00 (expect {expect}) @{i:#x}: …{decode_text(d[lo:hi])}…')
