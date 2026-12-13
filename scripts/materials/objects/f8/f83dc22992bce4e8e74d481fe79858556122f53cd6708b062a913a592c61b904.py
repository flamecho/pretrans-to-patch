"""For each repeated block, print the lines that occur only once (character-specific)."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import io, sys
from collections import Counter
p = _ptp_config.value('input_dc6eda2d60')
lines = io.open(p, encoding='utf-8-sig').read().split('\n')
key = sys.argv[1] if len(sys.argv) > 1 else '今日は私の物忌み'
starts = [i for i, l in enumerate(lines) if key in l]
print('block starts:', starts)
blocks = []
for k, a in enumerate(starts):
    b = starts[k + 1] if k + 1 < len(starts) else min(len(lines), a + 60)
    blocks.append(lines[a:b])
allc = Counter((l for blk in blocks for l in blk if l.strip()))
for i, blk in enumerate(blocks):
    uniq = [l for l in blk if l.strip() and allc[l] == 1]
    print('=== block %d  (line %d, %d lines) ===' % (i, starts[i], len(blk)))
    for l in uniq[:14]:
        print('    ', l[:78])
