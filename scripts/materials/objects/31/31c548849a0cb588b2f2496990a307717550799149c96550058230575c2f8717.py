raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b6c2b3bce3 as _ptp_config
from pathlib import Path
import sys, collections
w = Path(_ptp_config.value('input_5cb5e24a9d'))
sys.path[:0] = [str(w), _ptp_config.value('input_9c9b9c417c')]
from garnet_font import Font, palette_from_pair
f = Font((w / 'font_samples_v4/B4_Medium_outline_terminal_aa.uf').read_bytes())
e = (w / 'EBOOT.elf').read_bytes()
pal = palette_from_pair(e[1062088:1062096])
total = 0
for c in '世界時間主名前私心愛':
    a = f.indices(c)
    h = len(a)
    width = len(a[0])
    seen = set()
    q = collections.deque(((x, y) for y in range(h) for x in range(width) if x in (0, width - 1) or y in (0, h - 1)))
    while q:
        x, y = q.popleft()
        if (x, y) in seen or not (0 <= x < width and 0 <= y < h) or pal[a[y][x]][3] == 255:
            continue
        seen.add((x, y))
        q.extend(((x + dx, y + dy) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dx or dy))
    partial = [(x, y) for x, y in seen if 0 < pal[a[y][x]][3] < 255]
    all_partial = sum((0 < pal[k][3] < 255 for row in a for k in row))
    print(c, {'outer_partial': len(partial), 'all_partial': all_partial, 'internal_partial_preserved': all_partial - len(partial)})
    total += len(partial)
print('TOTAL', total)
