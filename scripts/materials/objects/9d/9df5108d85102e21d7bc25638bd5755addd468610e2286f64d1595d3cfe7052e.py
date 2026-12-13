raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_9670189f6d'))
from haruka_extract import decode_text
d = open(_ptp_config.value('input_dd6cbeb069'), 'rb').read()
print('file size', len(d))
target = '十二月十日'.encode('cp932')
idxs = []
i = d.find(target)
while i >= 0:
    idxs.append(i)
    i = d.find(target, i + 1)
print('occurrences of 十二月十日:', idxs)
for pos in idxs:
    lo = max(0, pos - 80)
    hi = min(len(d), pos + 160)
    ctx = d[lo:hi]
    print(f'=== ctx @ {pos:#x} (offset {pos})')
    print('hex:', ctx.hex())
    print('dec:', decode_text(ctx))
