raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import struct
from collections import Counter
from bws_ffu_font import read_uf, byte_order, utf8key
root = Path(__file__).resolve().parents[1]
paths = [root / _ptp_config.value('input_708c92d05c'), root / _ptp_config.value('input_25893673b9'), root / _ptp_config.value('input_cd34b470ca'), root / _ptp_config.value('input_351ce3cd92'), root / _ptp_config.value('input_11831460e2')] + list((root / _ptp_config.value('input_b95ee839c5')).rglob('*.ffu'))
for path in paths:
    raw = path.read_bytes()
    f = read_uf(raw)
    print('\nFONT', str(path.relative_to(root)), len(f.prefix), raw[:16].hex(), 'glyph', f.glyphs[0][:2])
    if not f.prefix:
        continue
    print('PREFIX', f.prefix[:8].hex(), 'BGRA', [tuple(f.prefix[8 + i * 4:12 + i * 4]) for i in range(16)])
    c = '国'
    idx = f.mapping.get(utf8key(c))
    if idx is not None:
        width, height, px = f.glyphs[idx]
        print('COUNTS', Counter((v for b in px for v in (b >> 4, b & 15))).most_common())
